# Quản lý timeout toàn job cùng cleanup khi bị hủy

> **Chương:** CI và báo cáo  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`  
> **Định hướng:** Thiết kế kiểm thử tích hợp xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài; sử dụng JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để duy trì bộ test ổn định trong CI.

Một pipeline kiểm thử tích hợp khởi động ứng dụng Spring Boot, PostgreSQL, Kafka, các HTTP stub và hàng chục JUnit test. Đa số lượt chạy hoàn thành trong 12 phút, nhưng đôi khi một test chờ message vô hạn hoặc một kết nối database không được đóng. Sau 30 phút, CI hủy job. Lúc ấy, điều quan trọng không chỉ là job ngừng chạy: **các process, container, dữ liệu tạm, kết nối, báo cáo và trạng thái thất bại phải được xử lý có kiểm soát**. Nếu cleanup giữ quá lâu, job vẫn treo; nếu không có cleanup, runner dùng chung bị cạn tài nguyên, test sau thất bại dù code không có lỗi.

Bài học này phân biệt **timeout của toàn job**, timeout của từng bước/test/I/O, **cancellation** do người dùng hoặc CI, và **cleanup** với giới hạn thời gian riêng. Chúng ta sẽ thiết kế một “time budget” có chừa thời gian cho giải phóng tài nguyên và báo cáo; tích hợp với JUnit 5, Spring TestContext, Testcontainers, PostgreSQL và messaging; xây dựng ví dụ Bash/PowerShell cho runner, cấu hình CI và cách đo kết quả khi bị hủy.

**Nguyên tắc trung tâm:** Timeout toàn job là *hàng rào cuối cùng*, không phải cơ chế khôi phục duy nhất. Cleanup chạy theo tín hiệu hủy là **best effort**, không thể được bảo đảm nếu process bị `SIGKILL`, mất điện, runner chết hoặc máy bị thu hồi. Phải kết hợp timeout nhiều tầng, ownership rõ, cleanup có thể gọi lặp và cơ chế thu gom ngoài process.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt timeout workflow/job, step, test method, HTTP client, DB statement, message poll và shutdown.
2. Phân bổ tổng ngân sách thời gian để test, teardown, collect logs và upload artifact không tranh chấp một deadline.
3. Giải thích các mức hủy: graceful request, interruption/cancellation signal, process termination và force kill.
4. Thiết kế trình tự cleanup theo quyền sở hữu tài nguyên thay vì chạy lệnh xóa tài nguyên dùng chung.
5. Viết runner script Bash và PowerShell giữ exit status gốc và thực hiện cleanup trong `trap`/`finally`.
6. Dùng JUnit 5 `@Timeout`, `@AfterEach`, `@AfterAll`, try-with-resources và bounded waits đúng giới hạn.
7. Quản lý Spring application context, transaction, executor, HTTP clients và Testcontainers khi test bị lỗi/hủy.
8. Xử lý PostgreSQL/Kafka/Testcontainers với dynamic ports, unique IDs, container lifetime và không dựa vào GC.
9. Cấu hình job/step cleanup và báo cáo theo semantics thực của GitHub Actions, GitLab CI hoặc Jenkins.
10. Phân biệt test failure, timeout, manual cancellation, runner crash và lỗi cleanup trong kết quả báo cáo.
11. Thiết kế watchdog, heartbeat, leak metrics và test chaos cho cancellation khi runner còn sống.
12. Giới hạn quyền cleanup, bảo vệ dữ liệu/secret, duy trì ổn định khi nhiều jobs chạy song song.

## 1. Một job kiểm thử tích hợp có nhiều ranh giới thời gian

Hình dung đường chạy:

```mermaid
flowchart LR
    A["CI runner/job"] --> B["Setup/JDK/Docker"]
    B --> C["Start Testcontainers"]
    C --> D["Spring Context + Migration"]
    D --> E["JUnit Integration Tests"]
    E --> F["Teardown + Containers"]
    F --> G["JUnit XML/Logs/Artifacts"]
```

Mỗi bước có thể chặn việc kết thúc. Một JUnit test có thể bị kẹt trong `await()`; một REST client có thể chờ read timeout vô hạn; PostgreSQL transaction có thể bị lock; một Docker cleanup call có thể kẹt do daemon không phản hồi; cuối cùng CI job timeout ép toàn bộ việc thực thi dừng.

### Các loại deadline không đồng nghĩa

| Tầng | Quy định thời gian cho | Khi quá hạn thường xảy ra | Điều **không** tự được bảo đảm |
|---|---|---|---|
| **Workflow/pipeline** | Toàn workflow hoặc orchestration | Đánh dấu dừng/fail theo platform | Teardown mọi external resource |
| **Job** | Công việc trên một runner | CI yêu cầu hủy/terminate job | Mọi process/child/container đã dừng |
| **Step/process** | Lệnh build/test bên trong job | Lệnh bị dừng, step thất bại | Các step/report sau vẫn chạy |
| **Test method** | Một bài JUnit | Timeout failure/interruption theo JUnit mode | I/O/worker bị abort và resource close |
| **HTTP/database/broker** | Một call/query/poll | Exception/timeout của dependency | Business transaction phân tán đã rollback |
| **Cleanup** | Đóng resources, xóa fixture, thu log | Bỏ dở các bước dọn còn lại | Không còn orphan sau force kill |
| **Artifact/report** | Sinh và chuyển kết quả | Có thể thiếu/chưa upload | “0 tests” không bị hiểu nhầm là PASS |

Hãy viết rõ **thời gian được tính từ lúc nào**: nhiều CI platforms bắt đầu tính job timeout từ lúc job chạy trên runner, nhưng phần queue/waiting có thể có semantics khác. Mốc kết thúc của “test step” không nhất thiết trùng mốc kết thúc job. Kiểm tra version và giới hạn của nền tảng đang dùng khi cấu hình.

## 2. Timeout, cancellation và shutdown: ba trạng thái khác nhau

Một timeout là **điều kiện**: thời lượng đã vượt giới hạn. Cancellation là **yêu cầu thay đổi hành vi**: ngừng việc hiện tại. Shutdown là **quá trình** giải phóng tài nguyên và kết thúc.

```text
RUNNING
  ├─ tests completed ────────────> TEARDOWN ─> REPORT ─> SUCCESS/FAILED
  ├─ test/step timeout ──────────> CANCEL_REQUESTED
  ├─ manual CI cancellation ─────> CANCEL_REQUESTED
  └─ runner crash / hard kill ───> EXECUTION_LOST

CANCEL_REQUESTED
  └─ graceful stop ─> bounded cleanup ─> bounded report ─> CANCELLED/TIMED_OUT
       └─ grace exceeded ────────> FORCE_TERMINATED
```

Khi CI gửi tín hiệu hủy, không phải mọi thread, socket hoặc container đều hiểu tín hiệu. Java `Future.cancel(true)` có thể yêu cầu interrupt task, nhưng không chắc task hay JDBC driver lập tức dừng. Một Docker container có thể vẫn hoạt động nếu chạy detached mà không thuộc process tree của job.

### Các mức độ chấm dứt

1. **Cooperative:** test/poller nhận cancellation token hoặc interrupted flag rồi tự thoát và đóng resource.
2. **Graceful process termination:** OS/container gửi tín hiệu (thường `SIGTERM` trên Linux), runtime có cơ hội chạy shutdown hooks.
3. **Forced termination:** hết grace → `SIGKILL`/kill tree/runner bị thu hồi; cleanup trong process không thể tiếp tục.
4. **Recovery ngoài process:** TTL, lease expiry, external reaper và periodic cleanup sửa hậu quả khi không có graceful teardown.

**Không đưa ra lời hứa “`finally` luôn chạy”.** Java `finally` chạy khi luồng thực thi đi qua block trong cùng process, nhưng không chạy khi JVM bị kill cứng, host mất điện hoặc runtime sập. Shutdown hook cũng là best effort và có thể không chạy khi force kill.

## 3. Thiết kế “time budget” toàn job

Ví dụ một job có hard limit 30 phút. Nếu cho phần test chạy đủ 30 phút, cleanup và upload báo cáo sẽ không có thời gian.

### Ngân sách minh họa

| Giai đoạn | Mức tối đa dự kiến |
|---|---:|
| Checkout/setup/JDK | 3 phút |
| Start PostgreSQL/Kafka, migrations, readiness | 4 phút |
| JUnit integration test step | 17 phút |
| Teardown/stop child processes/Testcontainers | 2 phút |
| Collect/report/upload | 2 phút |
| Safety margin | 2 phút |
| **Tổng job** | **30 phút** |

Đây là **budget thiết kế**, không phải giới hạn kỹ thuật của bất kỳ CI provider nào. Một số giai đoạn có thể tiết kiệm thời gian cho giai đoạn khác, nhưng phải giữ **deadline tuyệt đối trước hard job timeout** cho cleanup/report.

### Bất đẳng thức vận hành

```text
T_setup + T_test + T_cleanup + T_report + T_margin
    <= T_job_hard_limit

T_test_step_deadline < remaining_job_time
T_cleanup_deadline < remaining_job_time_after_test
```

Với job 30 phút, test step có thể có timeout 24 phút tính từ đầu step nếu setup tối đa 4 phút; còn nếu setup thực tế dùng 8 phút, budget test phải giảm. **Một step timeout cố định có thể không đủ** nếu nó không nhìn thấy thời gian job đã tiêu thụ; một orchestrator nên theo dõi thời gian còn lại.

### Chọn deadline theo dữ liệu

- Lấy P50/P95/P99 của thời gian chạy suite từ nhiều CI runs.
- Phân biệt thời gian cold container pull và warm cache.
- Quan sát startup, context init, test execution, teardown, artifact upload riêng.
- Chừa budget cho tăng tải runner hoặc network jitter hợp lý; không tăng timeout vô hạn để che deadlock.
- Các test Critical có thể tách thành jobs độc lập khi một nhóm phụ thuộc Kafka chậm kéo toàn bộ suite.

## 4. Deadline truyền xuống phải dùng thời gian đơn điệu

`Clock.systemUTC()` và `Instant.now()` dùng để ghi timestamp, nhưng wall-clock có thể bị điều chỉnh bởi NTP. Đo **thời lượng còn lại trong một process** bằng monotonic clock (`System.nanoTime()` trong Java; clock monotonic tương ứng ở runtime khác).

```java
long startedNanos = System.nanoTime();
long budgetNanos = java.time.Duration
    .ofMinutes(20).toNanos();

// Sau một bước:
long elapsedNanos = System.nanoTime() - startedNanos;
long remainingNanos = Math.max(0L,
    budgetNanos - elapsedNanos);
```

Đừng lưu `System.nanoTime()` vào DB, gửi nó cho container khác hoặc so sánh giữa hosts. Nó là thước đo elapsed trong cùng runtime, không là thời điểm UTC.

### Deadline budget của từng call

Nếu cả HTTP request cần xong trong 2 giây, không cho ba downstream calls tuần tự **mỗi call 2 giây**. Tính remaining budget trước mỗi call; đặt timeout min giữa remaining và limit của dependency; cắt sớm khi không còn budget. Với test, đặt JUnit/poll timeout đủ lớn hơn deadline nghiệp vụ để có thời gian assert terminal state, nhưng nhỏ hơn step/job limit.

## 5. Cancellation không nhất thiết đồng nghĩa test failure

Người dùng nhấn Cancel vì một commit mới thay thế commit cũ: đây là **job cancellation**, không phải bằng chứng mã nguồn lỗi. Một test assertion thất bại là **test failure**. Runner mất kết nối là **infrastructure/unknown**. Một deadline hết hạn thường là **timeout failure**, cần phân loại nó riêng để đánh giá sự cố.

| Kết quả | Nguyên nhân | Báo cáo cần giữ |
|---|---|---|
| SUCCESS | Tất cả tests cần chạy đều pass, teardown/report hợp lệ | Tests executed, durations, artifact links |
| TEST_FAILED | Assertion hoặc app exception | JUnit failure/stack trace, logs |
| TEST_TIMED_OUT | Test method/async wait vượt deadline | Test name, thread dump, dependency state |
| STEP_TIMED_OUT | Test command vượt step budget | Process logs, elapsed time, container state |
| JOB_TIMED_OUT | Job hard limit | Last heartbeat, incomplete results |
| CANCELLED | Manual/superseded run | Cancellation initiator/reason nếu biết, partial results |
| INFRA_FAILED | Runner/daemon/network mất khả năng phục vụ | Infra diagnostics và affected jobs |
| CLEANUP_FAILED | Resource cleanup không thành công | Resource identifiers, retry/reaper action |

Không ép tất cả các loại này thành status “red = test regression”. Nhưng cũng không được biến timeout thành SUCCESS chỉ vì catch exception trong test runner. Nếu test report có 0 tests vì process bị dừng, job không được được hiểu là đã kiểm chứng thành công.

## 6. Kiểm kê quyền sở hữu tài nguyên trước khi viết cleanup

Lệnh cleanup chỉ an toàn khi biết **job nào đã tạo gì**. Một lệnh như `docker system prune -af --volumes` trên shared runner có thể xóa containers/images/volumes của các jobs khác. Tương tự, `TRUNCATE orders` trên database chung có thể phá dữ liệu của một test chạy song song.

### Bảng ownership

| Tài nguyên | Khóa nhận diện an toàn | Cơ chế cleanup khi bình thường | Khi runner chết |
|---|---|---|---|
| JUnit fixture rows | `testRunId`/tenant/UUID riêng | `DELETE WHERE test_run_id = ?` hoặc schema/test DB riêng | Scheduled stale-run reaper, TTL |
| PostgreSQL Testcontainer | Container ID + labels thuộc run | `container.stop()`/Testcontainers extension | Docker/Testcontainers resource reaper, TTL ngoại vi |
| Kafka test topic/group | Unique run prefix, topic/group owner | Delete/reset sau consumer terminal nếu được phép | Admin cleanup định kỳ có scope |
| HTTP stub server | Bound instance/port sở hữu bởi test | `close()`/`stop()` | OS giải phóng socket sau process exit |
| Java executor | Object/threads do test tạo | `shutdown` → bounded await → `shutdownNow` | OS process termination |
| Spring application context | TestContext lifecycle | Context close, managed bean destroy | JVM exit; không bảo đảm lifecycle hooks |
| Docker Compose stack | Unique project name theo run | `docker compose -p <run> down` | Reaper theo project label/TTL |
| Temporary files | Root riêng trong workspace/temp | `Files.deleteIfExists`, recursive dọn đúng root | Workspace cleanup/TTL |
| S3 test objects | Bucket/key prefix per run | Delete prefix đã tạo | Storage lifecycle/garbage collector |
| External provider sandbox | Test account + idempotency/run reference | Provider-specific cleanup/compensation | Expiry/reconciliation/manual action |
| Report artifacts | Path theo run ID | Upload trước khi runner mất | External artifact store; không dọn quá sớm |

### Resource manifest

Khi test tạo tài nguyên ngoài process (ví dụ topic, bucket, sandbox reservation), nên ghi vào một manifest theo run, hoặc có naming convention để reaper nhận ra chính xác:

```json
{
  "runId": "integration-4812-attempt-2",
  "owner": "integration-ci",
  "createdAt": "2026-12-12T02:00:00Z",
  "resources": [
    {"type": "kafka-topic", "name": "it-integration-4812-2-events"},
    {"type": "object-prefix", "name": "it/integration-4812-2/"},
    {"type": "db-schema", "name": "it_4812_2"}
  ]
}
```

Manifest là **công cụ điều phối**, không phải giấy phép xóa mọi thứ có tiền tố “test”. Reaper phải kiểm tra owner/age/allowlist, không dùng user-supplied arbitrary paths, và có cơ chế bảo vệ một job khác đang còn sống.

## 7. Trình tự cleanup khi nhận tín hiệu hủy

Khi nhận cancellation/timeout signal mà runner còn hoạt động, thứ tự thường hiệu quả là:

1. **Ngừng nhận công việc mới.** Đánh dấu test run đang stopping, dừng schedule/consumer polling và tạo thêm fixtures.
2. **Yêu cầu cancel hợp tác.** Gửi token/interruption/stop request tới tasks đang chạy; đặt timeout I/O thấp hơn shutdown budget.
3. **Chờ có giới hạn.** Đợi threads/tasks terminal theo latch/`awaitTermination`, không chờ vô hạn.
4. **Đóng client/streams/connection pools.** Với HTTP response body, Kafka consumer/producer, JDBC pool và file streams, gọi cleanup API phù hợp.
5. **Thu diagnostics nếu còn kịp.** JUnit XML hiện có, logs, thread dump, container exit code và resource inventory.
6. **Dừng dependency theo ownership.** Stop Testcontainers/Compose stack thuộc run; cleanup DB/queue/object resources đúng phạm vi.
7. **Ghi trạng thái/report.** Giữ lỗi gốc và ghi rõ cleanup đã làm gì, còn gì cần reaper.

Không bắt buộc mọi hệ thống phải dùng thứ tự này y hệt. Ví dụ HTTP stub cần được giữ sống cho tới khi service đã đóng để không tạo thêm lỗi giả; PostgreSQL cần sống tới khi test/teardown đã query xong. Điều bắt buộc là **dependency shutdown order hợp với lifecycle và oracle cần thu**.

### Grace period không phải một deadline vô hạn

```text
CI cancellation signal
  ├─ stop admission: <= 2 s
  ├─ cooperative worker stop: <= 15 s
  ├─ close/stop containers: <= 40 s
  ├─ collect report: <= 20 s
  └─ margin: 10 s

If phase exceeds its allotted budget:
  record partial cleanup; proceed or rely on external reaper.
```

**Mốc trên chỉ là ví dụ.** Không đưa timeout cleanup lớn hơn thời gian grace còn lại mà CI platform thực sự cho phép. Nếu platform chỉ dành một khoảng rất ngắn cho cancel, cần **pre-upload incremental artifacts** hoặc external monitor, vì một step “post” có thể không chạy kịp.

### Cleanup phải idempotent

Một resource cleanup có thể được gọi từ `@AfterEach`, `@AfterAll`, shutdown hook và runner `finally`. Hãy thiết kế để gọi lặp an toàn:

- `close()` lần hai không làm mất trạng thái đã dọn.
- Xóa theo key/ID cụ thể, chấp nhận “không tồn tại”.
- Dừng container đã stop được coi là không còn gì phải làm.
- Không reuse một project name/bucket prefix với job khác.
- Log lỗi cleanup nhưng tiếp tục thử dọn các resources độc lập.

## 8. Khi không có graceful cleanup: hard kill và orphan recovery

Các tình huống cleanup trong process có thể không chạy: kernel OOM killer, runner VM bị thu hồi, container bị force kill, daemon crash, CI mất kết nối hoặc máy mất điện. Vì vậy **test được hủy an toàn** phải dựa cả vào:

- **Lease/TTL:** test resource có hạn sử dụng hoặc gắn run status/last heartbeat.
- **External reaper:** dọn resource của runs đã kết thúc quá retention mà không còn owner sống.
- **Fencing/ownership:** job cũ không thể ghi khi job mới đã tiếp quản.
- **Idempotency:** reaper có thể retry và không xóa nhầm tài nguyên đang được dùng.
- **Quotas:** hạn chế số containers/topics/keys có thể rò khi nhiều runs bị cắt.

### Ví dụ kiểm tra stale-run an toàn

```text
For each resource with label owner=integration-ci:
  read run-id and created-at
  verify CI run is terminal OR heartbeat is stale beyond grace
  verify resource is older than retention policy
  verify no active owner/lease in coordinator
  delete only this resource, record audit event
```

Không xóa dựa **duy nhất** vào “resource được tạo hơn 30 phút” nếu có jobs hợp pháp chạy 45 phút. Cần cả thời điểm, owner lẫn trạng thái/lease. Với shared production-like environment, quyền delete nên được giới hạn và review.

## 9. Bash runner: giữ exit code gốc và dọn stack thuộc run

Trên Linux runner có GNU `timeout`, một wrapper có thể tạo project name riêng, chạy test với deadline nội bộ, rồi cleanup có giới hạn. Mẫu sau **chỉ dùng nếu CI job thực sự tạo Docker Compose stack riêng**, không dùng nó để dừng containers do Testcontainers hoặc job khác sở hữu.

```bash
#!/usr/bin/env bash
set -Eeuo pipefail

# Run ID phải đến từ CI metadata đáng tin và được chuẩn hóa.
RUN_ID="${CI_RUN_ID:-local-$$}-${CI_ATTEMPT:-1}"
RUN_ID="$(printf '%s' "$RUN_ID" | tr -cd '[:alnum:]_-')"
if [[ -z "$RUN_ID" ]]; then
  printf 'invalid run id: refusing cleanup setup\n' >&2
  exit 64
fi
export COMPOSE_PROJECT_NAME="it_$RUN_ID"

cleanup() {
  local original_rc="$1"
  trap - EXIT INT TERM
  set +e

  printf 'cleanup_begin run=%s original_rc=%s\n' \
    "$RUN_ID" "$original_rc"

  # Chỉ dừng stack Compose do chính wrapper tạo.
  timeout --signal=TERM --kill-after=5s 45s \
    docker compose -p "$COMPOSE_PROJECT_NAME" down \
      --remove-orphans
  local cleanup_rc="$?"

  if (( cleanup_rc != 0 )); then
    printf 'cleanup_failed rc=%s project=%s\n' \
      "$cleanup_rc" "$COMPOSE_PROJECT_NAME" >&2
    # Không biến một test failure thành success.
    if (( original_rc == 0 )); then
      original_rc=75
    fi
  fi

  printf 'cleanup_end run=%s exit=%s\n' \
    "$RUN_ID" "$original_rc"
  exit "$original_rc"
}

trap 'cleanup "$?"' EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

# Có thể không cần Compose khi test dùng Testcontainers riêng.
docker compose -p "$COMPOSE_PROJECT_NAME" up -d

# Giới hạn test step nhỏ hơn tổng job timeout.
timeout --signal=TERM --kill-after=10s 22m \
  ./gradlew --no-daemon integrationTest
```

### Phân tích wrapper

- `set -Eeuo pipefail` dừng luồng chính nếu test thất bại, nhưng vẫn gọi `EXIT trap`.
- `trap 'cleanup "$?"' EXIT` nhận exit code ban đầu; cleanup kết thúc bằng code đó, trừ khi run thành công nhưng cleanup thất bại (mẫu gán code 75 để job không bị đánh dấu PASS).
- `INT` và `TERM` traps tạo kết quả nonzero và đi vào `EXIT trap`. Trên Linux, `SIGKILL` không có trap.
- GNU `timeout` thường trả code đặc trưng khi command hết hạn (ví dụ 124, 137 tùy cơ chế kill), không nên suy ra cùng nghĩa trên mọi platform. Log reason/elapsed song song với code.
- `COMPOSE_PROJECT_NAME` theo run tránh `down` nhầm stack khác; vẫn cần CI cung cấp run ID khác nhau giữa reruns/attempts và tránh collision.
- `timeout 45s docker compose down` chỉ dọn Compose stack; Testcontainers/HTTP sandbox/DB fixtures khác cần cleanup riêng.

**Giới hạn:** shell traps là best effort. Nếu CI hủy cả process group hoặc cấp thời gian grace quá ít, `EXIT` không chắc chạy xong. Nếu `docker compose up` không tạo stack, một `down` theo đúng tên vẫn nên an toàn nhưng có thể trả lỗi do daemon unavailable. Không dùng script này để giả định bất kỳ CI runner nào cũng cài GNU `timeout`, Docker Compose hoặc chạy Gradle. Thay `./gradlew integrationTest` bằng command build thực tế của module.

### Không tạo report giả bằng `|| true`

```bash
# Sai: nuốt test failure.
./gradlew integrationTest || true

# Đúng: để shell giữ nonzero, cleanup chạy từ trap.
./gradlew integrationTest
```

Nếu cần chạy thêm thu log sau test failure, dùng `set +e` ở đoạn cần thiết và lưu return code riêng. Đừng đưa `exit 0` vào cleanup trap chỉ để artifact upload được chạy.

## 10. PowerShell runner trên Windows

Windows runners không có Unix signals và process group semantics giống Linux. Với PowerShell 5.1, dùng `try/finally` để dọn khi command kết thúc bình thường hoặc phát sinh exception:

```powershell
$ErrorActionPreference = 'Stop'
$runId = if ($env:CI_RUN_ID) {
    $env:CI_RUN_ID
} else {
    'local-' + [guid]::NewGuid().ToString('N')
}
$project = 'it_' + ($runId -replace '[^A-Za-z0-9_-]', '')
$originalCode = 0

try {
    docker compose -p $project up -d
    if ($LASTEXITCODE -ne 0) {
        throw 'Docker Compose setup failed'
    }

    # Step/job timeout phải được cấu hình ở CI runner.
    # Lệnh này là ví dụ, thay theo build tool của project.
    .\gradlew.bat integrationTest
    $originalCode = $LASTEXITCODE
} catch {
    Write-Warning ("Integration command failed: " + $_.Exception.Message)
    if ($originalCode -eq 0) { $originalCode = 1 }
} finally {
    Write-Output "cleanup_begin project=$project"
    try {
        docker compose -p $project down --remove-orphans
        if ($LASTEXITCODE -ne 0 -and $originalCode -eq 0) {
            $originalCode = 75
        }
    } catch {
        Write-Warning "Cleanup failed: $_"
        if ($originalCode -eq 0) { $originalCode = 75 }
    }
}
exit $originalCode
```

**Cảnh báo:** `finally` không bảo đảm chạy khi CI runner giết process tree cứng hoặc máy bị hủy. PowerShell `$LASTEXITCODE` chỉ đáng tin ngay sau native process cần đo; cmdlets và exceptions có semantics khác. Đối với cleanup có thể treo, hãy tạo một bounded process wrapper/CI step timeout tương ứng; ví dụ PowerShell trên không tự áp đặt 45-second timeout cho `docker compose down`. Trong Windows CI, job-level deadline, cancellation protocol và workspace cleanup vẫn phải được cấu hình riêng.

## 11. JUnit 5 `@Timeout`: hàng rào ở cấp test method

JUnit `@Timeout` giúp phát hiện test method bị kẹt, nhưng **không thể thay thế job timeout hoặc timeout của dependency**. Một test có thể bị đánh dấu timed out trong JUnit mà tác vụ nền/HTTP request vẫn còn chạy.

```java
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.Timeout;

class PricingIntegrationTest {
    @Test
    @Timeout(
        value = 45,
        unit = TimeUnit.SECONDS,
        threadMode = Timeout.ThreadMode.SAME_THREAD)
    void returnsResultWithinBound() throws Exception {
        // API call, assertions, bounded polling;
        // mọi network/DB operation bên dưới cũng cần timeout riêng.
    }
}
```

### `SAME_THREAD` và `SEPARATE_THREAD` có sự khác biệt

- Với `SAME_THREAD`, JUnit có thể yêu cầu interrupt test thread khi hết hạn; đoạn code chỉ dừng nhanh nếu những blocking calls hợp tác với interrupt hoặc có timeout riêng.
- Với `SEPARATE_THREAD`, JUnit có thể thực thi test method ở thread khác để timeout caller theo cơ chế preemptive. Điều này **có thể làm mất các ThreadLocal contexts** hoặc thay đổi transaction/security semantics của Spring TestContext.
- `@Timeout` được áp dụng cho test/lifecycle methods theo phạm vi và phiên bản JUnit. Dùng extension/config cụ thể của dự án và kiểm tra executed test report; không giả định `@Timeout` làm force-stop JVM.

### Tránh `assertTimeoutPreemptively` khi kiểm tra Spring transaction

```java
// Cần thận trọng nếu dùng với @Transactional test context:
assertTimeoutPreemptively(
    Duration.ofSeconds(5),
    () -> service.persistOrder(order));
```

Một preemptive timeout có thể chạy block trong **thread khác** thread test, không chia sẻ test-managed transaction. Service có thể commit thật trong thread phụ dù JUnit rollback test transaction ở thread chính. Kết quả là fixture leak/flaky và test không còn đo đúng ranh giới transaction. Ưu tiên `assertTimeout` không preemptive cho hàm nhanh, JUnit `@Timeout(SAME_THREAD)` khi phù hợp, hoặc timeout riêng ở JDBC/HTTP/worker cùng terminal-state probes.

### Giữ timeout test nhỏ hơn step budget

Không áp `@Timeout(30 MINUTES)` trên từng test nếu cả job chỉ có 30 phút. Một test kẹt sẽ chiếm trọn budget; ngay cả khi JUnit báo failure, phần teardown/report đã hết thời gian. Chọn per-test timeout theo latency hợp lệ, thường ngắn hơn nhiều so với tổng suite deadline.

## 12. Bounded wait cho asynchronous assertions

Kiểm thử Kafka listener, outbox worker, scheduled job hoặc HTTP async thường cần đợi **một trạng thái cuối**, không chỉ gọi method và ngay lập tức assert.

### Ví dụ Awaitility có giới hạn

```java
import static org.awaitility.Awaitility.await;
import static org.assertj.core.api.Assertions.assertThat;

@Test
@Timeout(
    value = 30,
    unit = TimeUnit.SECONDS,
    threadMode = Timeout.ThreadMode.SAME_THREAD)
void outboxEventEventuallyProcessed() {
    UUID orderId = createOrderForThisTest();
    try {
        await()
            .pollInterval(Duration.ofMillis(200))
            .atMost(Duration.ofSeconds(12))
            .untilAsserted(() -> {
                Integer processed = jdbc.queryForObject("""
                    SELECT COUNT(*) FROM processed_orders
                     WHERE order_id = ?
                    """, Integer.class, orderId);
                assertThat(processed).isEqualTo(1);
            });
    } finally {
        // Chỉ dọn dữ liệu do test này sở hữu, sau khi worker an toàn.
        releaseTestResources(orderId);
    }
}
```

Đây là **khung bài test**, các helper `createOrderForThisTest`, `releaseTestResources` và repository schema cần triển khai theo app. `await().atMost(12s)` là bound cho polling; `@Timeout(30s)` là bound ngoài; test step/job còn budget lớn hơn. Không dùng `Thread.sleep(12_000)` để giả định consumer đã xử lý xong.

### Phân biệt polling failure và resource shutdown

Nếu `await` hết hạn và ném exception, `finally` vẫn chạy khi JVM/test thread còn sống. Nhưng **không xóa order trước khi consumer đã dừng** nếu consumer có thể late-write: có thể phải signal/cancel worker, đợi terminal bằng latch hoặc cô lập toàn bộ schema/container theo test.

### Latch để chứng minh fault xảy ra đúng pha

Test cancel một job trước DB commit cần hai latch: `afterInsert` báo transaction đã thực sự insert, `releaseCommit` cho phép đi tiếp. Đợi `afterInsert` có timeout trước khi trigger cancel; trong `finally` luôn release gate. Nếu chỉ `sleep(100ms)` rồi cancel, test có thể chưa đến phase cần kiểm.

## 13. Timeout thực của HTTP, JDBC và message polling

Một test `@Timeout` bên ngoài không thay thế cấu hình timeout của các client thật.

| Phụ thuộc | Timeout nên có | Failure mode cần test |
|---|---|---|
| HTTP connect | Connect timeout | Host/port không nghe |
| HTTP response/read | Read/response timeout | Server nhận request nhưng không trả dữ liệu |
| HTTP connection pool | Acquire timeout | Pool bị cạn connection |
| Database connection pool | Connection acquisition timeout | Chờ quá lâu để lấy JDBC connection |
| JDBC statement/query | Query/statement timeout | Lock wait/slow query |
| PostgreSQL lock | `lock_timeout`/statement timeout theo transaction | Lock contention |
| Kafka consumer | `poll(Duration)` + overall await deadline | Không có record như mong đợi |
| Kafka producer | Delivery/max.block timeout theo client config | Broker/network không phản hồi |
| Testcontainers startup | Readiness/startup timeout | Container không healthy |
| Executor task | `Future.get(timeout)` và cooperative stop | Worker không terminal |

### Java HTTP client minh họa

```java
var client = java.net.http.HttpClient.newBuilder()
    .connectTimeout(Duration.ofSeconds(2))
    .build();

var request = java.net.http.HttpRequest.newBuilder()
    .uri(java.net.URI.create("http://127.0.0.1:12345/health"))
    .timeout(Duration.ofSeconds(5))
    .GET()
    .build();

var response = client.send(
    request,
    java.net.http.HttpResponse.BodyHandlers.ofString());
```

API Java HTTP client có connect timeout và per-request timeout, nhưng chúng không thay thế policy deadline của toàn job. Khi dùng Spring `RestClient`/`WebClient` hoặc Apache/OkHttp client, cần cấu hình theo đúng connector/transport/version — không giả định timeout mặc định là hữu hạn ở mọi tầng.

### PostgreSQL: statement và lock timeout

```sql
-- Chỉ trong transaction dành cho test này:
BEGIN;
SET LOCAL statement_timeout = '5s';
SET LOCAL lock_timeout = '2s';

SELECT * FROM orders WHERE id = '00000000-0000-0000-0000-000000000001'
FOR UPDATE;

COMMIT;
```

`SET LOCAL` có phạm vi transaction, tránh đổi timeout session của mọi test. Nếu test bị lock wait và timeout, transaction có thể vào trạng thái aborted, phải rollback/close đúng cách trước khi return connection vào pool. Trong Spring, có thể dùng `@Transactional(timeout = ...)` hoặc `JdbcTemplate.setQueryTimeout` tùy stack; kiểm chứng với PostgreSQL thật thay vì chỉ mock repository ném timeout.

### Kafka poll là một tầng, không phải toàn bộ pipeline

`consumer.poll(Duration.ofSeconds(1))` có thể trở về không có records. Nó **không** bảo đảm toàn bộ test sẽ dừng sau 1 giây nếu code vẫn lặp vô hạn. Bọc poll loop trong monotonic deadline/`Awaitility.atMost` và đóng consumer trong `finally`. Đừng để shutdown của consumer mất toàn bộ budget còn lại.

## 14. ExecutorService: hủy tasks và đợi hoàn tất có hạn

Một test tạo executor riêng nên sở hữu vòng đời executor đó. Mẫu Java 17:

```java
import java.time.Duration;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

void exerciseAsyncWork() throws Exception {
    ExecutorService pool = Executors.newFixedThreadPool(2);
    Future<?> future = pool.submit(() -> {
        // Work thực sự nên kiểm tra interrupt/cancellation token,
        // và có timeout trên mọi I/O.
        runApplicationWork();
    });
    try {
        future.get(5, TimeUnit.SECONDS);
    } finally {
        future.cancel(true); // Best effort: không đồng nghĩa task đã dừng.
        pool.shutdown();
        if (!pool.awaitTermination(3, TimeUnit.SECONDS)) {
            pool.shutdownNow();
            if (!pool.awaitTermination(2, TimeUnit.SECONDS)) {
                System.err.println(
                    "Worker still running; record leak/timeout");
            }
        }
    }
}
```

`ExecutorService.shutdownNow()` thường cố interrupt worker threads và trả danh sách tasks chưa bắt đầu; nó **không** bảo đảm task đã dừng khi thư viện không hỗ trợ interruption. Lần `awaitTermination` thứ hai là bằng chứng tốt hơn `future.isCancelled()`, nhưng nếu vẫn còn task, phải đánh dấu leak/report, cô lập process hoặc có recovery plan; không quay về PASS một cách im lặng.

### Nếu `awaitTermination` bị interrupt?

Khi cleanup thread cũng bị interrupt do CI cancellation, hãy có một quy tắc rõ: thử `shutdownNow` ngắn, ghi metric/log nếu không terminal, sau đó restore interrupted flag khi appropriate và để process thoát theo nonzero status. Không loop vô hạn để “dọn cho bằng được”; CI hard timeout vẫn đang đếm.

### Đừng chia sẻ executor giữa tests độc lập

Một test gọi `shutdownNow` trên singleton executor của application context có thể làm test khác fail ngẫu nhiên. Nếu cần stop global executor, quản lý nó bằng context/bean lifecycle và tắt parallel execution hoặc tạo context riêng. Với task per test, tạo pool per test để ownership rõ.

## 15. Spring TestContext, transaction và teardown

Spring test framework có lifecycle riêng: `@BeforeEach`, `@AfterEach`, `@BeforeAll`, `@AfterAll`, context cache và bean destruction. Những hook này hỗ trợ cleanup khi JUnit còn chạy; **chúng không được bảo đảm khi CI kill process**.

### Ví dụ test tự sở hữu fixture

```java
@SpringBootTest(webEnvironment =
    SpringBootTest.WebEnvironment.RANDOM_PORT)
class OrderHttpIntegrationIT {
    @Autowired JdbcTemplate jdbc;

    private final java.util.List<java.util.UUID> orderIds =
        new java.util.ArrayList<>();

    @Test
    void createsOrderViaRealHttp() {
        // HTTP call tới RANDOM_PORT: server xử lý ở thread riêng.
        // Ghi orderId vào orderIds sau khi nhận response.
    }

    @AfterEach
    void removeOwnedFixtures() {
        for (var id : orderIds) {
            jdbc.update(
                "DELETE FROM outbox_events WHERE aggregate_id = ?", id);
            jdbc.update(
                "DELETE FROM order_lines WHERE order_id = ?", id);
            jdbc.update(
                "DELETE FROM orders WHERE id = ?", id);
        }
        orderIds.clear();
    }
}
```

Đây là ví dụ minh họa, không phải teardown cho mọi hệ thống: nếu publisher/consumer còn chạy, việc xóa rows ngay có thể tạo race; cần dừng/đợi các workers terminal trước. Nếu test vừa nhận HTTP 201 rồi JUnit process bị kill trước khi `@AfterEach`, DB rows có thể còn. Vì vậy per-run IDs và external reaper là tuyến phòng vệ bổ sung.

### Test-managed transaction không bao trùm HTTP thread

`@Transactional` trên JUnit test method thường quản lý transaction ở thread JUnit. Khi dùng `RANDOM_PORT`, server xử lý request trong thread/transaction khác; JUnit rollback **không** hoàn tác writes đã commit của server. Với `MockMvc` (chạy request trong test thread ở nhiều cấu hình), semantics có thể khác. Khi cần chứng minh real commit hoặc cleanup, dùng query từ connection độc lập và fixture ownership tường minh.

### Context cache không đồng nghĩa database reset

`@DirtiesContext` yêu cầu Spring đóng/recreate context theo scope; nó không tự xóa PostgreSQL tables, Kafka topics hay S3 objects. Ngược lại, Testcontainers `@Container` có thể stop khi test class kết thúc trong khi cached Spring context vẫn giữ DataSource tới container cũ. Với tests có container per class, cân nhắc `@DirtiesContext(classMode = AFTER_CLASS)` hoặc một lifecycle/shared container được thiết kế đồng bộ, không “cứ @DirtiesContext cho sạch” ở mọi test.

## 16. Testcontainers: vòng đời container và hard cancellation

Testcontainers giúp JUnit khởi động database/broker có cấu hình gần production, dùng dynamic mapped ports và hỗ trợ cleanup theo lifecycle. Tuy vậy, **automatic resource cleanup không phải hợp đồng bất khả thất bại** khi JVM/daemon/runner bị cắt cứng.

### Per-class container

```java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@SpringBootTest
@DirtiesContext(classMode =
    DirtiesContext.ClassMode.AFTER_CLASS)
class RepositoryPostgresIT {
    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("integration")
            .withUsername("it")
            .withPassword("it");

    @DynamicPropertySource
    static void db(DynamicPropertyRegistry properties) {
        properties.add("spring.datasource.url",
            postgres::getJdbcUrl);
        properties.add("spring.datasource.username",
            postgres::getUsername);
        properties.add("spring.datasource.password",
            postgres::getPassword);
    }

    @Test
    void persistAndQuery() {
        // @Autowired repository + real PostgreSQL assertions.
    }
}
```

Đây là skeleton; project cần JDBC/JPA, schema migration và test dependency. Container là `static @Container` nên extension chịu trách nhiệm start/stop theo test class; `@DirtiesContext` giúp context không bị giữ lại sau khi container per-class stop. `@DynamicPropertySource` cung cấp host port động; không hard-code `localhost:5432`.

### Ryuk và cơ chế thu gom

Testcontainers sử dụng cơ chế resource reaper (thường gọi là Ryuk trong các môi trường hỗ trợ) để theo dõi tài nguyên do Testcontainers tạo. Hành vi có thể phụ thuộc phiên bản, cấu hình, container runtime/permissions và môi trường CI. Không coi reaper là bằng chứng rằng:

- Một container tự tạo bằng `docker run` ngoài Testcontainers chắc chắn được dọn.
- Kafka topics/S3 keys trong external shared service sẽ tự biến mất.
- Một container đặt reusable=true hoặc một resource tồn tại ngoài runtime test được xóa khi JVM chết.
- `@AfterAll` và custom close hooks chắc chắn chạy sau `SIGKILL`.

Tránh bật reusable containers trong shared CI nếu không có policy ownership/lifecycle rõ. Testcontainers có thể giữ resources sống giữa runs để tăng tốc ở môi trường dev, nhưng điều đó trái mục tiêu cleanup theo từng CI run nếu dùng bừa bãi.

### Startup timeout khác job timeout

Ví dụ:

```java
PostgreSQLContainer<?> postgres =
    new PostgreSQLContainer<>("postgres:16-alpine")
        .waitingFor(
            org.testcontainers.containers.wait.strategy
                .Wait.forListeningPort()
                .withStartupTimeout(Duration.ofSeconds(90)));
```

Container readiness phải có timeout hữu hạn, nhưng lắng nghe port không nhất thiết chứng minh schema migrated hoặc application-level readiness. Với database, có thể dùng SQL probe/correct startup wait strategy; với Kafka, kiểm tra client thực có thể produce/consume trước khi test bắt đầu. Tối ưu bằng Docker image caching nếu startup chậm; không tăng job timeout vô hạn.

### Dừng đúng dependency ownership

- Nếu `@Container` quản lý lifecycle, không tự gọi `stop()` giữa các test methods của cùng class.
- Nếu tự `start()` container trong helper, helper/test lifecycle phải có `try/finally`/`close()` rõ.
- Không gọi `docker kill $(docker ps -q)` để “dọn sạch CI”; đó là lệnh phá jobs khác trên shared daemon.
- Khi resource reaper không đủ, dùng cleanup labels/CI run IDs và external garbage collector có quyền hạn giới hạn.

## 17. PostgreSQL/Kafka: cleanup phải bảo toàn bằng chứng và tránh late writes

Một job bị hủy lúc JUnit đang test:

```text
Test thread: POST /api/orders -> HTTP 202
Worker:       INSERT orders -> COMMIT
Outbox:       waiting to publish Kafka event
CI:           cancel signal
JUnit:        @AfterEach starts deleting order
Worker:       resumes and writes an event after deletion
```

Nếu teardown xóa fixture trước khi background workers terminal, có thể để lại orphan event, vi phạm FK hoặc làm test tiếp theo thất bại. Cleanup nên là **coordinated shutdown**, không phải “truncate ngay trong finally”.

### Một trình tự có thể kiểm thử

1. Signal application worker không nhận thêm jobs mới.
2. Đợi worker hoàn tất/cancel tại safe point (deadline hữu hạn).
3. Với consumer, hoàn thành/abort transaction và close consumer theo client API.
4. Flush/close producer hoặc ghi rõ records còn pending; không mặc định close đồng nghĩa broker đã xử lý.
5. Query DB final state/emit diagnostics cho các operations thuộc test.
6. Xóa fixtures theo run ownership; không dọn records của suite khác.
7. Stop Spring context/containers sau khi DB/log oracle đã được thu.

### Kafka offsets và business state

Khi một consumer bị cancel giữa DB transaction và offset commit, broker có thể redeliver message. Cleanup không được sửa offset/tables chỉ để test “đẹp” mà làm mất khả năng phát hiện idempotency bug. Với consumer integration test, xác minh event được xử lý một lần **theo business invariant**, kể cả khi có redelivery, trước khi reset topic/group.

### Transaction rollback khi bị cancel

Spring `@Transactional` không tự bảo đảm rollback chỉ vì client disconnect hoặc CI cancel. Nếu transaction đã commit, cleanup của test chỉ có thể **xóa fixture test thuộc run** sau khi không còn writer, không làm lịch sử business như chưa từng có commit. Với test payment/external mutation, cần compensation/reconciliation thay vì xóa local database row rồi báo success.

## 18. GitHub Actions: job timeout, step timeout và báo cáo sau thất bại

Đây là **mẫu workflow tham khảo**, không được chạy trong workspace của bài học; điều chỉnh Java/Gradle task/report path theo dự án:

```yaml
name: Integration tests

on:
  pull_request:

jobs:
  integration:
    runs-on: ubuntu-latest
    timeout-minutes: 30

    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'

      - name: Run integration tests
        timeout-minutes: 24
        run: ./gradlew --no-daemon integrationTest

      - name: Upload JUnit XML and logs
        if: ${{ always() }}
        uses: actions/upload-artifact@v4
        with:
          name: integration-results-${{ github.run_id }}-${{ github.run_attempt }}
          path: |
            build/test-results/integrationTest/**
            build/reports/tests/integrationTest/**
            build/ci-logs/**
          if-no-files-found: warn
```

### Ý nghĩa thực tế

- `timeout-minutes` ở job đặt hàng rào tổng; ở step đặt hàng rào nhỏ hơn để các bước sau còn cơ hội chạy.
- `if: ${{ always() }}` giúp bước upload được xét cả khi bước test thất bại, theo semantics của GitHub Actions. Nó **không bảo đảm** upload được nếu runner mất, hard timeout/hard kill hoặc network tới artifact service bị cắt.
- Với Testcontainers chạy hoàn toàn trong test process, resource cleanup chủ yếu thuộc Testcontainers và runner infrastructure. Nếu workflow còn tự tạo external resources, phải có cleanup step riêng với owner IDs và điều kiện phù hợp — không dọn “mọi container” trên runner.
- Để phân biệt test thất bại với canceled, dùng job conclusions và logs; file JUnit XML có thể chưa được ghi đầy đủ nếu JVM chết cứng.

### Mối quan hệ giữa job và step timeout

Nếu step test chỉ khởi động sau 10 phút setup, `timeout-minutes: 24` có thể **chưa hết** trước job timeout 30 phút. Chọn step limit thấp hơn worst-case remaining budget, hoặc có wrapper deadline đo từ đầu job. Đừng dựa duy nhất vào con số 24 như một bảo đảm sẽ luôn còn 6 phút cho upload.

### Cleanup step với điều kiện

Một step `if: always()` gọi script cleanup của project có thể dọn external resource do workflow tạo. Tuy nhiên khi có manual cancellation, việc scheduler có chạy step tiếp theo, mức grace và thời điểm force terminate phụ thuộc platform. Nếu cleanup bắt buộc để không làm hỏng môi trường, cần **external reaper** độc lập với step.

## 19. GitLab CI: script, after_script và job deadline

Trong GitLab CI, job timeout có thể đến từ project/runner settings; một số phiên bản hỗ trợ cấu hình per-job timeout/runner timeout variables. Phải xác nhận **GitLab và Runner version** đang triển khai trước khi sao chép cấu hình.

Mẫu minh họa:

```yaml
integration_tests:
  stage: test
  image: eclipse-temurin:21-jdk
  variables:
    RUNNER_SCRIPT_TIMEOUT: 24m
    RUNNER_AFTER_SCRIPT_TIMEOUT: 3m
  script:
    - ./gradlew --no-daemon integrationTest
  after_script:
    - ./ci/cleanup-owned-integration-resources.sh
  artifacts:
    when: always
    expire_in: 7 days
    paths:
      - build/test-results/integrationTest/
      - build/ci-logs/
    reports:
      junit: build/test-results/integrationTest/*.xml
```

### Điều phải xác minh trong môi trường thật

- Runner/version có hỗ trợ các biến timeout và định dạng duration này không?
- Job timeout lớn hơn tổng budget `script + after_script + artifact upload` không?
- `after_script` có chạy khi job bị canceled hay runner chết ở phiên bản đang dùng không?
- Cleanup script có quyền dọn **đúng tài nguyên của run**, không có quyền xóa mọi resources project?
- Artifacts `when: always` có thực sự được tạo/upload khi job bị hủy, hay chỉ khi script failed?

`after_script` thường là bước phù hợp cho diagnostics/cleanup **khi runner còn hoạt động**, nhưng không bảo đảm rollback external effects nếu job bị force kill. Một số trạng thái cancel/hard timeout khiến scripts/upload không còn chạy. Đừng viết acceptance criteria “after_script luôn chạy” mà không kiểm tra platform.

## 20. Jenkins Pipeline: timeout ở một block và post cleanup

Với Jenkins Declarative Pipeline, có thể đặt timeout tại pipeline hoặc stage:

```groovy
pipeline {
  agent any

  options {
    timeout(time: 30, unit: 'MINUTES')
  }

  stages {
    stage('Integration tests') {
      steps {
        sh './gradlew --no-daemon integrationTest'
      }
    }
  }

  post {
    always {
      // Các bước sau chỉ chạy khi Jenkins agent còn thực thi.
      archiveArtifacts(
        artifacts: 'build/test-results/integrationTest/**/*.xml',
        allowEmptyArchive: true
      )
      junit(
        testResults: 'build/test-results/integrationTest/*.xml',
        allowEmptyResults: true
      )
    }
  }
}
```

`post { always { ... } }` là hook pipeline, nhưng agent/VM/connection bị mất vẫn có thể khiến bước report thất bại. Nếu `allowEmptyResults: true` được dùng để tránh report step che lỗi gốc, cần **thêm guard** không đánh dấu job xanh khi test count=0 hoặc khi test command không hoàn tất. Với cleanup external, dùng `post`/script riêng có bounded duration, báo cáo cleanup failure và external reaper.

### Không coi ba nền tảng là một

| Khái niệm | GitHub Actions | GitLab CI | Jenkins |
|---|---|---|---|
| Tổng job timeout | `jobs.<id>.timeout-minutes` | Project/runner hoặc job config theo version | `timeout` option/step |
| Giới hạn bước test | `steps[].timeout-minutes` | Runner script timeout/cấu hình liên quan | `timeout { ... }` quanh test stage |
| Bước sau thất bại | `if: always()` | `after_script`, `artifacts: when: always` | `post { always { ... } }` |
| Hard cancellation | Runner/platform-specific | Runner/platform-specific | Agent/executor-specific |
| Bảo đảm cleanup khi máy chết | Không | Không | Không |

**Yêu cầu quan trọng:** Đọc tài liệu của chính platform/version khi áp dụng, vì default limits, cancellation sequence và artifact behavior có thể thay đổi; ví dụ trên là patterns, không phải hợp đồng vendor bảo đảm mọi trường hợp.

## 21. Báo cáo JUnit XML và artifact khi job chưa chạy xong

Khi JVM hoặc CI job bị kill, JUnit engine có thể chưa ghi đủ XML. Một số build tools ghi report khi một test class/suite kết thúc, không phải từng assertion. Do đó **không có XML không đồng nghĩa không có lỗi**, và một XML với số test thấp hơn expected không chứng minh phần còn lại pass.

### Ba loại bằng chứng nên giữ

1. **Structured test results:** JUnit XML/HTML, test count, failures/errors/skipped, duration, test names.
2. **Execution diagnostics:** stdout/stderr của test step, container/app logs, last test started, thread dump khi có thể, CI run/job/attempt identifiers.
3. **Resource/teardown evidence:** containers còn sống, DB connections, Kafka consumers, cleanup actions, resource manifest và external reaper status.

### Một contract báo cáo tối thiểu

```json
{
  "runId": "integration-4812-attempt-2",
  "jobOutcome": "TEST_TIMED_OUT",
  "testCommandExitCode": 124,
  "testsExpected": 120,
  "testsReported": 87,
  "reportComplete": false,
  "lastTestStarted": "OrderKafkaIT.redeliveryDoesNotDuplicate",
  "cleanup": {
    "attempted": true,
    "complete": false,
    "outstandingResources": ["topic:it-integration-4812-2-events"]
  }
}
```

**Đây là schema minh họa**, không khẳng định build tool tự sinh đủ các fields này. `testsExpected` khó xác định chính xác khi tests được discover động/parameterized; có thể lưu số tests discovered ở thời điểm bắt đầu. Nếu không có nguồn đếm đáng tin, ghi `unknown`/`null` thay vì tự suy từ file XML.

### Không tin một kết quả xanh với 0 tests

Một lần chạy `./gradlew integrationTest` có thể không discover tests do source-set/filter/naming sai. Hãy kiểm tra JUnit executed test count, Gradle/Maven task outcomes, report freshness và sự tồn tại của files mới thuộc run. Không coi artifact XML tồn tại từ workspace cache của run trước là bằng chứng.

### Trình tự thu artifact có kiểm soát

```text
1. Run starts: create run metadata + logging sink
2. Each test phase: flush important logs/heartbeat if needed
3. Test returns/fails: write test report + diagnostics
4. Cleanup: record attempted/completed/partial
5. Upload: include report + logs + resource manifest
6. External monitor: mark incomplete if upload/report never arrived
```

Nếu hard job timeout xảy ra ở bước 3, không còn đủ thời gian upload. Với rủi ro thật sự cao, gửi **progress/heartbeat ra external store** trong khi run đang hoạt động, chứ không chỉ đợi một post-step upload duy nhất.

## 22. Thu logs và thread dump trước khi force kill

Khi bước test gần tới deadline, một watchdog còn sống có thể thu diagnostics **trước khi** runner cắt process. Điều này rất hữu ích cho deadlock, connection leak và consumer poll bị kẹt.

### Thứ tự thu thông tin khuyến nghị

| Diagnostic | Thông tin giúp ích | Lưu ý |
|---|---|---|
| Last test started + timestamp | Test nào đang chờ khi timeout | Không chứa token/PII |
| JVM thread dump | Deadlocks, blocked JDBC/HTTP, thread state | JVM phải còn sống; giới hạn dung lượng |
| Hikari active/idle/pending | Pool starvation/connection leak | Metric names theo instrumentation |
| Kafka consumer group assignment/lag | Poll, rebalance, uncommitted offsets | Broker/API cần quyền phù hợp |
| PostgreSQL `pg_stat_activity` | SQL đang chờ lock/transaction | Không log literal secrets |
| Docker/container status | Crash/OOM/restarts, logs | Chỉ truy vấn containers thuộc run |
| HTTP client leased connections | Response body chưa close/connection leak | Tùy client transport |
| OOM/process memory | Memory pressure và forced termination | Không dùng logs nhạy cảm làm artifact public |

### JVM thread dump minh họa

```bash
# Chỉ với PID của JVM test thuộc chính run, khi process còn sống.
jcmd "$TEST_JVM_PID" Thread.print > \
  "$CI_DIAGNOSTICS_DIR/thread-dump.txt"
```

`jcmd` cần JDK tương thích và quyền attach phù hợp; trong containers hoặc hardened CI, attach có thể bị hạn chế. Không dùng `kill -QUIT` một cách mù quáng với process chung vì nó có thể làm thay đổi behavior/logging ngoài phạm vi test. Chỉ thu theo quyền ownership.

### Bounded diagnostics

Một command thu log cũng có thể treo nếu Docker daemon/database không phản hồi. Hãy đặt mỗi diagnostic một timeout ngắn hơn remaining cleanup budget và không cho thất bại của bước thu log che mất exception/test failure ban đầu.

## 23. Watchdog, heartbeat và phát hiện job kẹt

Job-level timeout là tuyến bảo vệ cuối cùng, nhưng một watchdog có thể phát hiện “không có tiến triển” sớm hơn:

- Runner/test process ghi `last_progress_at` hoặc heartbeat có tên phase.
- Watchdog theo dõi monotonic duration kể từ lần tiến triển cuối.
- Khi quá ngưỡng, watchdog thu diagnostics và yêu cầu graceful stop.
- Nếu không terminal trong grace, để CI hard timeout/isolated process supervisor buộc dừng.

### Heartbeat không thay thế terminal-state oracle

Một worker có thể vẫn phát heartbeat trong khi DB transaction bị kẹt; “vẫn sống” không đồng nghĩa “đang tiến triển”. Bên cạnh heartbeat, đo số tests completed, số events processed, active threads/connections và thời gian phase đang chạy. Chỉ phát heartbeat ở vòng lặp vô hạn có thể **che deadlock logic**.

### Phân biệt no-progress và legitimately slow

Ví dụ migration database lớn có thể hợp lệ mất 8 phút nhưng không có JUnit test nào hoàn tất trong khoảng đó. Heartbeat cần phase-aware thresholds:

| Phase | Probe | Ví dụ cảnh báo |
|---|---|---|
| Docker image pull | Download/startup logs | Không đổi bytes/log trong nhiều phút |
| Spring context | Context startup status | Chưa ready sau startup deadline |
| JUnit execution | Last test started/completed | Một test vượt per-test budget |
| Kafka polling | Event lag/consumer state | Không nhận expected event trong await deadline |
| Cleanup | Remaining resource count | Không giảm sau cleanup budget |
| Upload | Artifact service progress | Upload không hoàn tất trước margin |

Threshold phải được điều chỉnh bằng latency thực tế. Nếu không, watchdog chỉ biến load bình thường của CI thành false cancellation.

### Watchdog cần chạy ở đâu?

Watchdog nằm **trong cùng JVM** có thể không chạy khi JVM deadlock toàn bộ threads hoặc bị OOM. Một process riêng trong cùng runner giúp quan sát tốt hơn nhưng vẫn mất khi runner chết. External CI monitoring có khả năng phát hiện job/heartbeat mất và kích hoạt reaper theo run metadata là lớp cuối cùng.

## 24. Cleanup và Kubernetes/containers: giới hạn orchestration

Nếu CI tạo Kubernetes Jobs/Pods tạm thay vì Testcontainers, cancellation semantics khác Docker local:

- Kubernetes có grace termination và `terminationGracePeriodSeconds` cho pod, sau đó có thể force kill.
- `preStop` hooks và application `SIGTERM` handlers là best effort, tiêu tốn cùng termination grace budget.
- Job TTL controller (khi được cấu hình, ví dụ `ttlSecondsAfterFinished`) có thể dọn Job/Pods sau khi Job ở trạng thái finished, **không** tự xóa database rows, bucket objects hoặc Kafka topics bên ngoài.
- Finalizers có thể ngăn xóa nếu controller chịu trách nhiệm không hoạt động; cleanup không được block vô hạn.

### Một policy ownership có scope

```yaml
metadata:
  labels:
    app.kubernetes.io/managed-by: integration-ci
    integration.example.com/run-id: "4812-2"
spec:
  ttlSecondsAfterFinished: 1800
```

Đoạn YAML chỉ mô tả nhãn và một field ví dụ của Kubernetes Job, **không phải manifest đầy đủ có thể apply**. Nếu runner tạo resource với namespace chung, cleanup nên dùng label selector kết hợp owner/namespace allowlist và kiểm tra run terminal. Không xóa toàn namespace chỉ vì một test bị hủy.

### Application shutdown và database

Một container Spring Boot nhận `SIGTERM` có thể thực hiện graceful web server shutdown, đóng executor/JDBC pool nếu cấu hình đúng; nhưng Kubernetes có thể cắt process khi hết grace. Với external mutations đã commit, cần durable operation state/reconciliation chứ không kỳ vọng termination callback rollback tất cả tác dụng phụ.

## 25. Quyền hạn và bảo mật của cleanup

Cleanup script có quyền xóa dữ liệu. Nó thường chạy với CI credentials, vì vậy lỗi scope cũng là **rủi ro bảo mật**.

### Những điều nên làm

1. Dùng CI run ID từ platform, chuẩn hóa thành project/topic/prefix an toàn; không nhận string tùy ý rồi nối vào lệnh xóa không quote.
2. Cấp quyền cho cleanup identity chỉ với test namespace/project/bucket prefix, không cấp production delete credentials.
3. Không chạy `docker system prune --volumes` trên daemon dùng chung.
4. Không chạy SQL `TRUNCATE`/`DROP DATABASE` trên shared DB, trừ khi database hoàn toàn thuộc run và quyền hạn được giới hạn.
5. Không upload raw secrets, Authorization headers, DB passwords hoặc provider tokens trong diagnostics.
6. Giữ audit trail cho external reaper (run ID, resource ID, reason, deletion time, result).
7. Định nghĩa retention cho artifacts chứa test data/PII và giới hạn người được xem.

### Fail closed đối với target không hợp lệ

Cleanup command phải từ chối nếu run ID rỗng, project name không đúng prefix hoặc target path nằm ngoài workspace đã được phân quyền. Với PowerShell/Linux, thao tác xóa dựa trên **đường dẫn đã xác thực**; không cho phép `..`/glob tùy ý do input không đáng tin. Một cleanup failure an toàn tốt hơn xóa nhầm dữ liệu thật.

### Đừng để diagnostics gây lộ bí mật

Thread dump/HTTP logs có thể chứa request bodies, JWT, idempotency keys, email hoặc stack traces chứa credentials. Áp dụng redaction/sampling và access-controlled artifact retention. Lưu mã lỗi/log context đủ để debug, không đưa toàn bộ dữ liệu khách hàng vào artifact công khai.

## 26. Ma trận kiểm thử toàn job timeout và cancellation

Các trường hợp này dùng để thiết kế smoke/chaos tests cho **runner và môi trường test**, không phải mọi case đều bắt buộc chạy trong PR. Kịch bản làm chết JVM/container nên chạy trên runner cô lập, không trên máy dùng chung nhiều công việc.

| ID | Given | Fault/stimulus | Oracle |
|---|---|---|---|
| `CI-01` | Suite hoàn thành bình thường | Không fault | Tests pass, cleanup complete, artifact đầy đủ |
| `CI-02` | Một assertion fail | Test returns nonzero | Cleanup vẫn thử, CI không bị xanh |
| `CI-03` | Một test JUnit treo | `@Timeout` fires | Failure được ghi, worker/resources không leak |
| `CI-04` | Awaitility đợi Kafka | Không có expected record | Await deadline fail, poll loop dừng |
| `CI-05` | HTTP stub không trả response | Read timeout | Client/body/connection released |
| `CI-06` | PostgreSQL lock wait | Statement/lock timeout | Transaction rollback, pool capacity phục hồi |
| `CI-07` | Container startup không ready | Startup timeout | Setup thất bại có diagnostics, không treo job |
| `CI-08` | Test step gần hết budget | Step timeout triggers | Job còn opportunity cleanup/report |
| `CI-09` | Test step đã hết budget | GNU timeout sends TERM | Exit code phản ánh timeout; trap attempt |
| `CI-10` | User cancel job | CI cancellation signal | Best-effort cleanup/report; final CANCELLED |
| `CI-11` | New commit supersedes old | Old run canceled | Tài nguyên old/new không bị dùng chung key |
| `CI-12` | JVM không xử lý SIGTERM | Force kill after grace | External reaper dọn orphan |
| `CI-13` | Java future cancel true | Task bỏ qua interrupt | Không ghi falsely terminal=true |
| `CI-14` | Runner mất VM/network | Không có cleanup hook | External monitoring nhận mất heartbeat |
| `CI-15` | Docker daemon không trả lời | Cleanup timeout | Job không chờ vô hạn, orphan được ghi |
| `CI-16` | Test failed, cleanup success | Exit code test !=0 | Exit code không bị overwrite thành 0 |
| `CI-17` | Test passed, cleanup failed | Cleanup rc !=0 | Job không bị coi PASS nếu cleanup là mandatory |
| `CI-18` | Test failed, cleanup failed | Hai lỗi | Giữ lỗi test gốc, ghi cleanup failure riêng |
| `CI-19` | JUnit XML chưa ghi | Hard kill JVM | Report incomplete, không coi 0 tests là pass |
| `CI-20` | XML tồn tại từ run trước | Workspace cache stale | Không báo success theo stale artifact |
| `CI-21` | Spring context cache | Container per-class stop | Không giữ datasource tới container chết |
| `CI-22` | `RANDOM_PORT` HTTP test | JUnit rollback | Committed server-side rows được cleanup riêng |
| `CI-23` | Background worker đang ghi | Teardown bắt đầu | Chờ terminal trước khi xóa fixture |
| `CI-24` | Consumer bị hủy khi DB commit | Kafka redelivery | Business effect idempotent |
| `CI-25` | Two CI jobs parallel | Cùng shared Docker daemon | Cleanup A không dừng container B |
| `CI-26` | Two test classes parallel | Shared PostgreSQL | Data cleanup A không xóa rows B |
| `CI-27` | Repeated cleanup request | Same run resources | Idempotent, không xóa ngoài scope |
| `CI-28` | External resources quá TTL | Stale reaper | Chỉ xóa resource không có active owner |
| `CI-29` | Test status canceled | Artifact step skipped by hard stop | External monitor đánh dấu incomplete |
| `CI-30` | 100 concurrent slow tests | Cancel 50 | Pool/thread count phục hồi hoặc báo outstanding |
| `CI-31` | Secret trong HTTP log | Upload diagnostics | Redaction/access controls đúng |
| `CI-32` | Report generated sau test | Upload interrupted | Result incomplete được phản ánh rõ |
| `CI-33` | Kubernetes Job finished | TTL cleanup | Job/Pods dọn theo policy, external data xử lý riêng |
| `CI-34` | Scheduler job rơi vào graceful shutdown | SIGTERM | Không bắt đầu job mới, in-flight work terminal/leased |
| `CI-35` | Không test nào được discover | Build command exit 0 | Guard fail vì executed count=0 |
| `CI-36` | Test suite có skipped tests | Test selection sai | Report skipped vs executed và regression gate |

### Khi nào test ở đâu?

- **PR/main CI thường xuyên:** `CI-01/02/03/04/05/06/07/16/17/21/22/35` (theo dependencies có dùng thật).
- **Dedicated CI infrastructure verification:** `CI-08/09/10/15/18/19/20/25/26/27/29/32`.
- **Isolated chaos/operations:** `CI-11/12/13/14/23/24/28/30/33/34/36`.

Không hủy một shared runner hoặc kill Docker daemon của môi trường dùng chung để “thử hard cancellation”. Dùng disposable VM/runner hoặc scripted process fixture trong một namespace/container cô lập.

## 27. Báo cáo rủi ro còn lại và tiêu chí nghiệm thu

Một pipeline được quản lý tốt không chỉ có green/red. Report cần cho biết **đã có cơ hội hoàn thành cleanup hay chưa**, và nếu chưa, ai/dịch vụ nào sẽ dọn orphan.

### Báo cáo mẫu

```text
Run: integration-4812-attempt-2
Trigger: pull_request
Service: VALIDATION_TESTING_SCOPE_INTEGRATION_TEST
CI platform: GitHub Actions, runner Ubuntu
Job budget: 30m
Setup: 3m10s
Test step: timeout at 24m
Cleanup budget: 2m
Report budget: 2m
Test result:
  Executed: 87
  Failures: 1
  Skipped: 0
  XML complete: false (step timeout)
Termination:
  Reason: TEST_STEP_TIMEOUT
  Cancellation observed: true
Cleanup:
  Spring/JVM teardown: partial
  PostgreSQL Testcontainer: stopped
  Kafka test topic: pending external reaper
  Temporary files: removed
Artifacts:
  JUnit XML: partial
  JVM thread dump: available
  Container logs: available
Residual:
  Kafka topic may remain until reaper confirms deletion
Owner:
  Integration CI maintainers
```

Đây là ví dụ nội dung báo cáo, không nói rằng GitHub Actions tự sinh mọi field. Trong thực tế, các status được tổng hợp từ CI metadata, test reports, runner logs và resource manifest.

### Acceptance criteria phải tách ba lớp

| Lớp | Tiêu chí PASS | Khi chưa đạt |
|---|---|---|
| **Test functionality** | Tất cả tests được chọn đã executed và pass | TEST_FAILED/TIMED_OUT/INCOMPLETE |
| **Cleanup safety** | Owned resources terminal hoặc đã có reaper verified | CLEANUP_FAILED/PARTIAL |
| **Reporting evidence** | Report phản ánh executed/skipped/errors và exit reason | REPORT_INCOMPLETE |

Một job có tests pass nhưng cleanup mandatory thất bại **không nên được đánh dấu green như không có vấn đề**. Ngược lại, một run bị manual cancel không thể được diễn giải như assertion failure chỉ vì CI UI cũng đánh dấu trạng thái không thành công.

### Khi nào được coi cleanup “hoàn thành”?

Không chỉ khi script in `cleanup_end`. Cần ít nhất một oracle thuộc boundary:

- Docker container ID thuộc run không còn running.
- JDBC pool/worker threads không còn leased khi JVM vẫn sống.
- DB fixtures của run không còn, trừ các rows cố ý giữ để debug theo retention.
- Kafka topic/group/consumer resources không còn hoặc đang được reaper theo status có thể truy vấn.
- External object prefixes được dọn hoặc có lifecycle/TTL được kiểm tra.

Không thể quan sát mọi resource sau hard kill từ chính process bị kill; dùng external observer.

## 28. Khi thay đổi pipeline, kiểm tra cả đường hủy

Mỗi sửa đổi về CI deadline hoặc teardown nên có một câu hỏi kiểm chứng:

| Thay đổi | Regression risk | Test/inspection cần có |
|---|---|---|
| Rút ngắn job timeout | Mất thời gian teardown | So sánh budget và worst-case setup |
| Đổi JUnit `@Timeout` | Thread context/transactions khác | Integration test rollback + worker termination |
| Thêm Kafka worker | Consumer còn running khi fixtures xóa | Stop/close/rebalance tests |
| Tăng parallelism | Shared clock/DB topics/ports collision | Multi-job isolation test |
| Đổi Testcontainers image/extension | Container lifecycle thay đổi | Start/stop, context cache, reaper behavior |
| Đổi artifact upload | XML không còn hoặc stale | Report freshness/count assertions |
| Đổi Docker Compose cleanup | Xóa nhầm stack shared | Unique project name + scope check |
| Đổi external reaper | Orphan tồn tại hoặc active resource bị xóa | Lease/owner/retention guard tests |
| Đổi host OS runner | Signal/PowerShell/Unix behavior khác | Platform-specific cancellation smoke |
| Đổi job step ordering | Report sau hard timeout | Test step deadline và margin |

### Review checklist ngắn

Một reviewer nên xác nhận: **job hard deadline lớn hơn test+cleanup+report budget không**, **hủy bằng tay có cơ hội cleanup không**, **khi force kill thì reaper nào xử lý**, **exit code bị lỗi cleanup ghi đè không**, và **có thể phân biệt incomplete reports với tests pass không**.

## 29. Bài thực hành có đáp án định hướng

**Bối cảnh chung:** Một dự án Spring Boot có ba nhóm test: `ApiPostgresIT` (database), `OutboxKafkaIT` (message) và `PartnerHttpIT` (HTTP stub). Job CI có hard timeout 30 phút, thường chạy 13 phút. Khi Kafka consumer không nhận expected event, một `while(true)` lặp vô hạn; người dùng hủy job giữa lúc worker vẫn có thể insert một row. Mục tiêu không chỉ “đặt timeout 30 phút” mà thiết kế chuỗi **phát hiện → hủy hợp tác → thu bằng chứng → dọn đúng resource → báo cáo đúng trạng thái**.

### Bài 1 — Phân biệt sáu deadline

Cho các cấu hình giả định:

```text
Job: 30 minutes
Test step: 26 minutes
JUnit @Timeout: 90 seconds
HTTP response timeout: 7 seconds
PostgreSQL statement_timeout: 5 seconds
Kafka Awaitility.atMost: 12 seconds
Cleanup/report: no explicit limit
```

Yêu cầu: nêu lớp nào có nguy cơ lấy hết budget và cách điều chỉnh. Nếu setup mất 7 phút, step bắt đầu sau đó, phần test tối đa 26 phút có phù hợp job 30 phút không?

**Đáp án định hướng:** Không: 7+26=33 phút, vượt job hard limit trước cleanup/report. Cần giới hạn step theo remaining overall budget hoặc đặt step limit thấp hơn worst-case remaining. Cleanup/report phải có bound riêng. Per-test 90s không bảo đảm I/O bên dưới tự dừng; HTTP/PostgreSQL/Kafka timeouts phải được cấu hình đúng.

### Bài 2 — Xử lý return code trong shell

Một script:

```bash
./gradlew integrationTest
docker compose down
exit 0
```

Đề xuất sửa để:

1. Không biến test failure thành success.
2. Cleanup được cố gắng ngay cả khi command thất bại.
3. Cleanup chỉ dừng Compose project do run sở hữu.
4. Cleanup không block vô hạn.
5. Manual TERM có thể ghi trạng thái nonzero.

**Đáp án định hướng:** Dùng `set -Eeuo pipefail`, `trap EXIT/INT/TERM`, lưu `$?`, unique project name và GNU `timeout` cho cleanup nếu runner hỗ trợ. Khi hard kill/runner loss, vẫn cần external reaper.

### Bài 3 — JUnit timeout và transaction

Một test dùng:

```java
@Test
@Transactional
void createOrder() {
    assertTimeoutPreemptively(
        Duration.ofSeconds(5),
        () -> service.createOrder(request));
}
```

Tại sao có thể để lại committed row dù test-managed transaction rollback?

**Đáp án định hướng:** Preemptive assertion có thể thực thi block ở thread khác, không mang thread-bound Spring test transaction. Service có thể khởi động và commit transaction độc lập. Dùng non-preemptive timeout/cooperative I/O bounds và kiểm tra DB committed state; không dùng @Transactional test method làm bằng chứng cho HTTP thread.

### Bài 4 — Kafka polling có deadline

Đoạn code lỗi:

```java
while (true) {
    var records = consumer.poll(Duration.ofSeconds(1));
    if (containsExpectedEvent(records, eventId)) break;
}
```

Yêu cầu: làm sao dừng sau 12 giây tổng cộng, đóng consumer và log event ID nếu timeout?

**Đáp án định hướng:** Bọc loop bằng monotonic elapsed budget hoặc Awaitility `atMost(12s)`. Đặt `consumer.close` trong `finally`, dùng unique group/event IDs, giữ last poll status. `poll(1s)` chỉ giới hạn mỗi lần poll, không giới hạn tổng vòng lặp.

### Bài 5 — PostgreSQL lock làm test treo

Transaction A giữ row lock; Transaction B chạy `SELECT ... FOR UPDATE` và bị block. Chọn:

- `lock_timeout`/`statement_timeout`.
- Bound cho test method.
- Cách release connection/rollback.
- Phương pháp chứng minh Hikari pool active count phục hồi.

**Đáp án định hướng:** Test trên PostgreSQL Testcontainers thật, dùng hai transactions/threads được điều phối bằng latch, cả hai có timeouts; trong `finally` release A và rollback B. Không dùng mock repository ném `TimeoutException` rồi gọi đó là kiểm thử JDBC lock cancellation.

### Bài 6 — Spring RANDOM_PORT và test-managed rollback

JUnit method có `@Transactional`, dùng HTTP client gọi server trên `RANDOM_PORT`. Request trả HTTP 201 và DB row đã commit. Sau test JUnit rollback, row còn tồn tại.

**Đáp án định hướng:** HTTP server chạy transaction khác thread test; rollback của test không áp dụng cho committed request. Test cần unique IDs, cleanup bằng query/operation ownership, chờ worker terminal trước dọn. Dùng Testcontainers schema/container riêng nếu cần isolation mạnh.

### Bài 7 — Container lifecycle bị lệch với Spring context cache

`RepositoryPostgresIT` dùng `static @Container` per class; lớp tiếp theo reuse cached Spring context/DataSource sau khi container lớp trước stop.

**Đáp án định hướng:** Đồng bộ lifecycle context/container, ví dụ `@DirtiesContext(AFTER_CLASS)` cho per-class container hoặc một shared container có lifetime thật sự bao phủ cached contexts. Không chỉ tăng connection timeout để che lỗi stale DataSource.

### Bài 8 — Worker bỏ qua interrupt

Tạo một test-only worker đang chờ latch nhưng cố tình nuốt `InterruptedException`. JUnit gọi `future.cancel(true)` và thấy `isCancelled() == true`.

Yêu cầu: chứng minh worker chưa terminal bằng một `workerFinished` latch; sau đó release gate từ `finally` và đợi với deadline. Nêu vì sao không dùng infinite loop vô hạn trong CI.

**Đáp án định hướng:** Future canceled chỉ là trạng thái handle. Cần completion latch/active worker metric, timeout của I/O và shutdown resource. Luôn có release gate trong `finally` để không treo runner trong bài test hỏng.

### Bài 9 — Manual cancellation và trạng thái báo cáo

Một PR mới khiến CI hủy run cũ sau 3 trong số 100 tests. Runner có đủ thời gian upload 3 XML results nhưng 97 tests chưa chạy.

**Đáp án định hướng:** Job là CANCELLED/INCOMPLETE, không phải TEST_FAILED hay PASS. Báo cáo số tests observed, reason superseded run, cleanup state, resource IDs và external reaper nếu cần. Không tính 97 tests “skipped theo assertion”; phân biệt **chưa được thực thi** với JUnit `@Disabled`/skipped thực sự.

### Bài 10 — Cleanup A không xóa resources B

Hai CI runs A/B chạy song song trên cùng Docker daemon và PostgreSQL. Cả hai tạo orders, Kafka topics và Compose stacks.

**Đáp án định hướng:** Dùng run IDs + ownership labels, unique Compose project, topic/group prefix, test tenant/order IDs hoặc schema/container riêng. Test cleanup A assert B vẫn hoạt động và dữ liệu B không đổi. Không chạy Docker daemon-wide prune hoặc TRUNCATE shared tables.

### Bài 11 — Force kill JVM

Trên một disposable runner/VM, khởi động test process tạo một container/temporary external resource, rồi kill cứng để giả lập không có `finally`.

Yêu cầu: xác minh `@AfterAll`/shutdown hook không phải thành phần duy nhất chịu trách nhiệm dọn; mô tả reaper với owner/lease/retention. Không thực hiện thử nghiệm trên shared runner.

**Đáp án định hướng:** Hard kill sẽ bỏ qua logic trong JVM. External observer có thể xác định run terminal/missing heartbeat, tìm đúng resource labels/prefix và dọn sau grace. Nếu reaper không hoạt động, báo orphan/cleanup failure thay vì tuyên bố test PASS.

### Bài 12 — Mất báo cáo JUnit XML khi timeout

Job chạy 120 test cases. Khi gần timeout, chỉ có 87 test results được ghi ra XML; shell script vẫn cố upload artifacts. Làm sao phân biệt chưa chạy với skipped và không làm mất stack trace của test thất bại?

**Đáp án định hướng:** Giữ run metadata/tests discovered/last-started, log file + XML partial, label reportComplete=false, exit reason. Phải xác minh report freshness/run ID và không chấp nhận test count=0 như success.

### Bài 13 — Cleanup có lỗi sau khi test đã fail

JUnit trả exit code nonzero vì test assertion, sau đó `docker compose down` trả 1 vì Docker daemon bị mất.

**Đáp án định hướng:** Không đổi kết quả thành 0. Giữ primary test failure và ghi `CLEANUP_FAILED` phụ; audit outstanding containers/DB topics để reaper xử lý. Nếu test PASS nhưng cleanup mandatory FAIL, phải đánh dấu job non-success hoặc infrastructure failure theo policy.

### Bài 14 — Thiết kế CI timeout budgets

Một suite gồm setup 4 phút, database migration 2 phút, JUnit thường 13 phút/P99 17 phút, cleanup P99 1 phút, report upload P99 2 phút. Hard job limit 25 phút.

Hãy đề xuất step budgets và margin. Có nên đặt test step 22 phút không?

**Đáp án định hướng:** 4+2+17+1+2=26 phút P99, đã vượt 25 phút. Cần giảm startup/parallelize/split jobs hoặc tăng job limit nếu được phê duyệt. Chỉ đặt 22 phút cho test step sẽ làm mất cleanup/upload sau setup; không giải quyết rủi ro.

### Bài 15 — Viết báo cáo phạm vi kiểm chứng

Hoàn thiện mẫu:

```text
Requirement: CI-CANCEL-009
Test: IntegrationJobCancellationSmokeIT
Real:
  CI runner cancellation, JUnit process,
  Spring TestContext, PostgreSQL Testcontainers
Test-only:
  Controlled long-running worker; run-specific resource labels
Stimulus:
  Graceful cancel during active integration test
Evidence:
  Nonzero terminal status; executor close; containers stopped;
  partial JUnit report labeled incomplete; no cross-run deletion
Excluded:
  SIGKILL cleanup, host power loss, external S3 sandbox side effects
Residual:
  Orphaned resources after hard kill handled by external reaper
```

**Tiêu chí đạt:** reviewer phân biệt được cancellation theo ý muốn, deadline hết hạn và hard kill. Bài test chỉ có `Future.isCancelled()` và không nhìn resource state là **chưa đủ**.

## 30. Checklist nghiệm thu toàn job timeout và cleanup

### A. Ngân sách và loại deadline

- [ ] Đã xác định timeout toàn workflow/job và đối tượng chịu trách nhiệm enforce.
- [ ] Đã phân biệt job timeout, test step timeout, JUnit timeout, I/O timeout và cleanup timeout.
- [ ] Job time budget có chừa setup, cleanup, artifact/report và safety margin.
- [ ] Step/test deadline nhỏ hơn thời gian còn lại trước hard job deadline.
- [ ] Không cho một test có `@Timeout` bằng toàn bộ job limit.
- [ ] Các poll loop có overall bounded deadline, không chỉ poll timeout mỗi vòng.
- [ ] JDBC lock/query, HTTP connect/read/acquire, Kafka poll/delivery có timeout phù hợp.
- [ ] Testcontainers startup/readiness có bound; failure không treo cả CI.
- [ ] Deadline elapsed trong process dùng monotonic time, không lấy wall-clock có thể nhảy.
- [ ] Runtime/test durations được đo riêng: setup, test, teardown và upload.
- [ ] Timeout được chọn từ latency/CI history và failure mode, không tăng vô hạn cho hết flaky.

### B. Cancellation và process lifecycle

- [ ] Có kế hoạch cho normal success, test failure, timeout, manual cancel và runner loss.
- [ ] Cancellation signal ngăn nhận công việc mới trước khi dọn.
- [ ] Worker/executor nhận cooperative cancel/interruption ở safe points.
- [ ] `Future.cancel(true)` không bị coi là bằng chứng thread đã terminal.
- [ ] `shutdownNow()` không bị coi là bảo đảm mọi task đã kết thúc.
- [ ] `awaitTermination` có timeout hữu hạn và ghi lại outstanding worker.
- [ ] HTTP response streams, JDBC resources và Kafka clients được đóng/abort phù hợp.
- [ ] Server-side transactions đã commit không bị hiểu là rollback chỉ vì client/CI cancel.
- [ ] Có grace period giới hạn; khi vượt grace báo partial cleanup và cho runner kết thúc.
- [ ] Không tin `finally`/shutdown hook sẽ chạy sau force kill, OOM killer hoặc runner mất.
- [ ] Không dùng `Thread.stop()` hoặc kill toàn bộ processes trên shared runner.

### C. Spring, JUnit và Testcontainers

- [ ] JUnit `@Timeout` semantics/threadMode phù hợp với Spring TestContext.
- [ ] Tránh `assertTimeoutPreemptively` làm mất Spring transaction/ThreadLocal khi không chủ đích.
- [ ] Test-managed `@Transactional` không bị dùng để giả cleanup HTTP `RANDOM_PORT`.
- [ ] `@AfterEach`/`@AfterAll` chỉ dọn fixtures do test sở hữu.
- [ ] Context cache không giữ datasource tới Testcontainer đã stop.
- [ ] Container lifecycle `@Container` và `@DirtiesContext` phù hợp với nhau.
- [ ] Không tắt shared Testcontainer giữa các test methods đang dùng nó.
- [ ] Dynamic ports được inject bằng `@DynamicPropertySource`/cơ chế tương đương.
- [ ] Không bật reusable containers trên shared CI nếu không có owner/lifecycle policy.
- [ ] Không mặc định Ryuk/reaper sẽ xóa resources nằm ngoài Testcontainers.
- [ ] Cleanup không xóa DB rows khi background worker còn có thể late-write.
- [ ] Latch/fixture asynchronous có `finally` release và bounded waits.
- [ ] PostgreSQL/Kafka tests xác minh committed state/consumer effect thay vì chỉ logs.

### D. Scope và an toàn tài nguyên

- [ ] Mỗi CI run/attempt có unique, valid resource naming key.
- [ ] Docker Compose project name/bucket prefix/topic/group được scope theo run.
- [ ] Không chạy `docker system prune --volumes` trên daemon chung.
- [ ] Không TRUNCATE/DROP database dùng chung ngoài resource ownership.
- [ ] Cleanup có thể gọi lặp (idempotent), chấp nhận resource đã mất.
- [ ] Resource manifest/labels chỉ ra owner và resource IDs.
- [ ] External reaper xác minh run terminal hoặc lease expired với grace trước khi delete.
- [ ] Active owner/lease ngăn reaper dọn resource còn dùng.
- [ ] Cleanup identity có least-privilege; không có production delete privileges.
- [ ] Không dùng user-provided arbitrary paths/globs trong destructive commands.
- [ ] Thu diagnostics và artifact không làm lộ secret/PII/authorization headers.
- [ ] Cleanup failure được log và có action owner/alert khi outstanding resources còn lại.

### E. CI provider và báo cáo

- [ ] Runner/platform version đã được đối chiếu với semantics timeout/cancellation đang dùng.
- [ ] Mẫu `always()`/`after_script`/`post { always }` không được xem là bảo đảm sau hard kill.
- [ ] Test failure exit code được giữ qua cleanup, không bị `exit 0` ghi đè.
- [ ] Nếu cleanup mandatory thất bại sau test pass, CI không báo xanh sai.
- [ ] Test FAILED, TIMEOUT, CANCELLED, INFRA_FAILED được phân loại rõ.
- [ ] JUnit XML được upload trên normal failure nếu runner còn sống.
- [ ] Không có JUnit XML/0 executed tests không được coi là PASS.
- [ ] Report freshness và run/attempt identifiers được kiểm chứng.
- [ ] Partial XML được đánh dấu incomplete, không trộn với JUnit skipped tests.
- [ ] Có last test/phase heartbeat hoặc cách truy vết task bị kẹt.
- [ ] Diagnostic commands có timeout và không che primary failure.
- [ ] External monitor có thể đánh dấu job mất heartbeat/report là incomplete.
- [ ] Artifact retention và access controls phù hợp dữ liệu trong logs.
- [ ] Đã thử cancellation trên isolated runner cho từng platform thật được hỗ trợ.
- [ ] Regression tests kiểm tra cleanup của run A không tác động run B.
- [ ] Báo cáo cuối ghi các resource chưa dọn, nguyên nhân và external owner.

## 31. Tổng kết

**Quản lý timeout toàn job cùng cleanup khi bị hủy** là thiết kế **một giao thức kết thúc có giới hạn** cho toàn bộ pipeline kiểm thử tích hợp, chứ không chỉ thêm một con số `timeout-minutes` vào CI YAML.

Một bộ test tin cậy có nhiều hàng rào: deadline của HTTP/JDBC/Kafka để không chờ vô hạn, `@Timeout`/Awaitility để phát hiện test kẹt, timeout của test step để giữ lại thời gian teardown và job hard limit để bảo vệ runner. Mỗi giai đoạn có time budget rõ; tổng setup, tests, cleanup và báo cáo không được vượt hard limit. Trong một process, dùng monotonic time để đo elapsed; với timestamps dùng wall-clock có ý nghĩa lịch.

Khi test thất bại hoặc CI yêu cầu hủy, hãy **stop admission → cancel tasks hợp tác → đợi terminal có hạn → đóng resources → thu diagnostics → dọn tài nguyên theo run ownership → ghi báo cáo**. Không gọi lệnh dọn chung toàn daemon/database. Đừng kỳ vọng `finally`, JUnit `@AfterEach`, Testcontainers reaper hay CI `always/after_script/post` chắc chắn chạy sau `SIGKILL` hoặc runner crash: TTL, external reaper, lease/fencing và resource manifest là lớp phòng vệ cuối cùng.

Cuối cùng, phân biệt **test assertion failure**, **test/step/job timeout**, **manual cancellation**, **infrastructure failure** và **partial cleanup/report**. Một job có 0 tests hoặc XML chưa đủ không thể được tuyên bố PASS. Một job bị cancel không phải mặc nhiên là lỗi code. Dữ liệu quan trọng nhất để duy trì CI ổn định là **mốc thời gian, trạng thái cuối quan sát được, phạm vi tài nguyên đã dọn và bằng chứng còn thiếu**.

**Câu hỏi tự đánh giá:** Nếu job hard timeout là 30 phút, JUnit test step được phép chạy 30 phút không? Nếu `future.cancel(true)` trả true mà worker vẫn giữ JDBC connection, cleanup đã hoàn tất chưa? Nếu runner mất và `finally` không chạy, ai sẽ dọn Kafka topic? Nếu JUnit XML có 87 kết quả từ bộ 120 tests, đó có phải 87 pass và 33 skipped không? Một kế hoạch cancellation tốt phải trả lời bằng **budget, ownership, terminal-state oracle, residual risk và reporting**, không bằng hy vọng rằng CI post-step luôn chạy.
