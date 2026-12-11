# Điều tra một test chỉ thất bại trên CI bằng bằng chứng đầy đủ

Một test pass nhiều lần trên máy phát triển nhưng fail trên CI là một tình huống điều tra, không phải lý do để lập tức tăng timeout hoặc chạy lại cho tới khi xanh. CI có thể dùng runtime, timezone, dữ liệu, dependency, cấu hình, resource limit và mức song song khác máy local. Test cũng có thể phụ thuộc thứ tự chạy, trạng thái dùng chung hoặc timing của background worker. Nếu không giữ lại bằng chứng của lần fail đầu tiên, mỗi lần rerun có thể làm mất dấu điều kiện đã gây lỗi.

Mục tiêu của cuộc điều tra là nối được **một failure cụ thể** với đúng source revision, artifact, test invocation, môi trường, dữ liệu và trạng thái dependency; từ đó kiểm tra giả thuyết bằng thí nghiệm có kiểm soát. Kết luận cuối phải phân biệt được lỗi sản phẩm, lỗi test, flaky behavior, lỗi hạ tầng và sai khác artifact/configuration. Sau khi sửa, cần chứng minh test tái hiện đúng tình huống cũ, pass trên artifact mới và không làm hỏng hành vi liên quan.

## 1. Tình huống thực hành và mục tiêu điều tra

Giả sử test `checkout.expired-voucher.rejects-at-midnight` pass trên máy developer nhưng fail trong CI. CI report ghi:

```text
Test: checkout.expired-voucher.rejects-at-midnight
Expected: VOUCHER_EXPIRED
Actual:   CHECKOUT_ACCEPTED
Run:      ci-2026-1211-1842
Attempt:  1
Commit:   8f1a2d7c4e...
```

Test kiểm tra voucher hết hạn vào ngày hiện tại. Máy developer chạy timezone `Asia/Ho_Chi_Minh`; runner CI chạy UTC. Code production gọi `LocalDate.now()` mà không truyền `Clock` hoặc `ZoneId`. Nếu thời điểm thực thi nằm quanh nửa đêm UTC, hai môi trường có thể nhìn thấy hai ngày lịch khác nhau. Tuy nhiên, đây mới là giả thuyết. Cần thu evidence về timestamp, timezone, input fixture, commit và runtime trước khi kết luận.

Cuộc điều tra cần trả lời:

1. CI đã chạy đúng commit và artifact dự kiến chưa?
2. Test nào, invocation nào và assertion nào fail?
3. Điều kiện đầu vào và dữ liệu của lần fail là gì?
4. Môi trường CI khác local ở điểm nào có liên quan?
5. Failure có tái hiện ổn định, chỉ xuất hiện khi chạy song song hay phụ thuộc thời điểm?
6. Giả thuyết nào được evidence ủng hộ hoặc bác bỏ?
7. Sau fix, có thể xác nhận đúng tình huống lỗi và phạm vi hồi quy không?

## 2. Nguyên tắc điều tra: giữ bằng chứng trước khi rerun

Lần fail đầu tiên thường là bằng chứng có giá trị nhất. Rerun có thể chạy trên worker khác, dữ liệu đã đổi, cache đã nóng, dependency đã hồi phục hoặc thời điểm đã qua. Vì vậy:

- Lưu nguyên CI run, raw test report, stdout/stderr và artifact trước khi rerun.
- Ghi run ID, job ID, test case ID, invocation ID, attempt ID và timestamp.
- Ghi source commit, build ID, package/image digest và deployment revision nếu có.
- Lưu environment manifest, config revision, feature flags và dependency versions; loại bỏ secret.
- Ghi fixture/seed, test order, worker ID, concurrency và dữ liệu quan sát được.
- Tạo rerun riêng có ID mới và liên kết với lần fail ban đầu.

Không ghi đè report cũ bằng report của rerun. Không thay đổi đồng thời timeout, fixture, concurrency và code rồi dựa vào kết quả pass để tuyên bố đã tìm ra nguyên nhân.

## 3. Phân loại failure trước khi chọn cách sửa

Một test fail trên CI có thể thuộc một trong các nhóm sau:

| Nhóm | Dấu hiệu điển hình | Evidence cần có |
|---|---|---|
| Product regression | Assertion nhận actual vi phạm requirement/contract. | Expected có nguồn, actual, source/artifact identity và trace/log. |
| Test defect | Fixture, assertion, selector hoặc setup sai. | Test design, test data, stack trace và contract. |
| Flaky behavior | Cùng điều kiện nhưng kết quả khác nhau giữa attempt. | Attempt history, seed, timing, worker và trạng thái dependency. |
| Environment mismatch | Runtime, timezone, locale, OS hoặc resource khác local. | Environment manifest và so sánh có kiểm soát. |
| Infrastructure failure | Worker mất, service không sẵn sàng, network hoặc storage lỗi. | Runner/infra logs, health checks, resource metrics. |
| Artifact/config mismatch | CI chạy nhầm build, dependency hoặc flag. | Commit, build ID, digest, lockfile và config revision. |
| Test selection/reporting defect | Test bị filter, chạy hai lần hoặc kết quả không được thu thập. | Planned manifest, executed list và raw report. |

Không kết luận “CI flaky” chỉ vì local pass. Nếu CI luôn fail với cùng input và artifact, đó có thể là một regression ổn định do môi trường kích hoạt. Nếu test fail rồi pass khi chạy lại cùng điều kiện, cần điều tra tính không xác định và giữ first-attempt result.

## 4. Xác định chính xác test và lần chạy bị lỗi

Trước tiên, định vị failure ở mức test invocation, không chỉ dựa vào tổng kết pipeline.

Thu thập tối thiểu:

- Test case ID ổn định và framework test ID/node ID.
- Test name, class/module, file path và parameterized data case.
- CI run ID, workflow/job/step ID, worker/shard ID.
- Invocation ID và attempt ID; đánh dấu first attempt hay retry.
- Test start/end timestamp, duration và timeout phase.
- Kết quả raw: failed assertion, error, timeout, cancelled, skipped hoặc not-run.
- Stack trace, expected/actual và assertion location.
- Test selection/filter expression và danh sách test dự kiến chạy.

Nếu test parameterized, ghi input case cụ thể. Nếu test chạy qua shard, ghi shard assignment. Nếu report chỉ có tên method, truy xuất raw runner report để xác định invocation chính xác.

### 4.1. Đối chiếu planned và executed test

Pipeline có thể báo suite fail nhưng test cần điều tra chưa từng chạy; hoặc test bị chạy hai lần do retry orchestration. Đối chiếu test manifest với report thực tế:

- Test nào được chọn?
- Test nào bắt đầu và kết thúc?
- Test nào skipped, filtered, cancelled hoặc không có result?
- Có test nào được retry? Retry bởi runner hay bởi workflow?
- Report aggregator có gộp attempt sai không?

`NOT_RUN` hoặc `MISSING_RESULT` không phải `PASSED`. Chưa có kết quả hợp lệ thì chưa có bằng chứng test đã được xác nhận.

## 5. Khóa đúng source, build và artifact

Một test report chỉ có ý nghĩa khi biết code nào thực sự được chạy.

Ghi lại:

| Identity | Ví dụ | Cách dùng |
|---|---|---|
| Source revision | Git commit SHA | Xác định code nguồn. |
| Change reference | PR/merge request/issue ID | Liên kết thay đổi với defect. |
| Build ID | CI build UUID/number | Xác định pipeline tạo artifact. |
| Package version | `2.18.0-rc.3` | Nhận diện package được publish. |
| Artifact digest | SHA-256/container digest | Nhận diện nội dung artifact bất biến. |
| Dependency lock | Lockfile checksum/SBOM | Xác định dependency được resolve. |
| Deployment ID | Release/deploy revision | Xác định artifact được triển khai. |
| Config revision | Config/flag version | Xác định cấu hình tác động tới behavior. |

Không dùng branch name hoặc tag mutable như `latest` làm bằng chứng duy nhất. Branch có thể di chuyển; tag có thể trỏ sang image khác. Nếu local chạy source tree còn CI chạy package đã build, hai nơi có thể không chạy cùng nội dung.

### 5.1. Xác minh build provenance

Kiểm tra commit thực tế của checkout, build log, dependency lockfile, compiler/runtime và digest của artifact. Xác nhận cache không trả về package cũ và build không lấy nhầm artifact từ job trước.

Nếu test chạy trên container, ghi image digest và base image version. Nếu test chạy trên package, lưu checksum của package. Rerun phải được ghi là run mới và nêu rõ nó dùng artifact nào.

### 5.2. Kiểm tra config và feature flag

Hai runner cùng image digest vẫn có thể chạy behavior khác nhau do environment variables, feature flags, secrets scope, endpoint hoặc config map. Lưu key/value cần thiết đã được làm sạch, config revision và flag state. Không ghi secret, token hoặc credential vào evidence bundle.

## 6. Thu thập evidence từ CI

Một evidence bundle nên có đủ dữ liệu để người khác tái dựng failure mà không phải dựa vào trí nhớ của người điều tra.

| Evidence | Nội dung | Câu hỏi trả lời |
|---|---|---|
| Test report | Raw JUnit XML/JSON, status, duration, assertion, parameter | Test nào fail và fail ở đâu? |
| Runner log | Command, filters, worker, setup/teardown, stdout/stderr | Test thực sự chạy như thế nào? |
| Application log | Correlation ID, error, state transition | Ứng dụng đã làm gì? |
| Distributed trace | Span, service, latency, dependency | Request bị chậm hoặc lỗi ở service nào? |
| Environment manifest | OS, runtime, timezone, locale, CPU/memory | CI khác local ở điểm nào? |
| Artifact metadata | Commit, build, digest, lockfile | Đúng phiên bản chưa? |
| Test data manifest | Fixture ID, seed, schema, namespace | Test dùng dữ liệu nào? |
| Infrastructure telemetry | Worker health, disk, memory, network, queue | Runner/dependency có vấn đề không? |
| Screenshot/video | UI state, browser console/network | UI đã hiển thị gì tại thời điểm fail? |
| Rerun record | Attempt mới, thay đổi điều kiện và kết quả | Failure có ổn định không? |

### 6.1. Giữ raw evidence và metadata

Lưu report gốc trước khi aggregator biến đổi status. Ghi checksum, artifact URI, timestamp và retention policy. Nếu report được tổng hợp, giữ liên kết tới raw report của từng shard/attempt.

### 6.2. Log phải có correlation

Gắn test case ID, run ID, invocation ID, attempt ID và correlation ID vào log context khi phù hợp. Với async job hoặc message consumer, lưu job ID/message ID và trace ID. Nếu không có correlation, log từ test khác có thể bị nhầm là nguyên nhân của failure.

### 6.3. Chụp trạng thái trước cleanup

Nếu failure liên quan database, queue, filesystem hoặc container, thu trạng thái cần thiết trước khi teardown xóa fixture. Chỉ lấy dữ liệu tối thiểu, đã làm sạch và tuân theo quyền truy cập của môi trường.

## 7. So sánh môi trường CI và local

Không giả định “cùng code” nghĩa là “cùng môi trường”. Tạo manifest và so sánh theo từng nhóm.

| Nhóm | Thông tin cần so sánh |
|---|---|
| OS/architecture | Linux/Windows, kernel, CPU architecture, container base image. |
| Runtime/toolchain | JDK/Node/Python, compiler, test runner, browser/driver. |
| Time | UTC offset, timezone database, system clock, locale. |
| Dependency | Lockfile, resolved versions, plugin, native library. |
| Resource | CPU/memory quota, disk, file descriptors, thread/process limits. |
| Data | Database engine/version, schema migration, seed, collation, isolation. |
| Network | DNS, proxy, TLS, service endpoint, rate limit, firewall. |
| Config | Environment variables, feature flags, config revision. |
| Execution | Test command, filter, sharding, parallelism, retry, worker count. |

Đừng so sánh bằng một câu “local dùng Windows, CI dùng Linux” rồi kết luận OS là nguyên nhân. Cần xác định khác biệt nào giải thích được actual result và kiểm tra bằng thí nghiệm có kiểm soát.

### 7.1. Timezone và locale

Các test về ngày hết hạn, lịch, định dạng số, tiền tệ và chuỗi có thể phụ thuộc timezone/locale mặc định. Ghi timestamp có timezone rõ ràng và system zone của runner. Với logic nghiệp vụ, ưu tiên inject `Clock`/`ZoneId` và fixture xác định thay vì phụ thuộc đồng hồ máy.

### 7.2. Runtime và dependency

Runtime mới có thể thay đổi behavior về encoding, TLS, reflection, garbage collection hoặc scheduling. Dependency không được khóa version có thể resolve khác giữa local và CI. So sánh lockfile, plugin version và runtime thực tế, không chỉ file khai báo dependency.

### 7.3. Resource limit và concurrency

Runner CI có thể bị giới hạn CPU/memory, chia sẻ host hoặc chạy nhiều shard. Điều này có thể làm lộ timeout quá chặt, race condition, lock contention, pool exhaustion và cleanup thiếu. Thu resource metrics và worker concurrency trong cùng run.

## 8. Kiểm tra dữ liệu, fixture và trạng thái dùng chung

Một test có thể pass local vì database sạch nhưng fail CI vì dữ liệu từ run trước hoặc worker khác còn tồn tại.

Kiểm tra:

- Test tạo dữ liệu riêng hay dựa vào record có sẵn?
- ID có cố định và bị nhiều worker dùng chung không?
- Query có lọc đúng test namespace/correlation ID không?
- Fixture có phụ thuộc test khác chạy trước không?
- Cleanup có chạy đầy đủ khi assertion fail không?
- Async worker có còn đọc fixture sau khi teardown xóa dữ liệu không?
- Transaction rollback có bao phủ thread/connection của worker không?
- Test có phụ thuộc thứ tự hoặc shared static state không?

### 8.1. Tạo namespace riêng

Mỗi invocation nên sở hữu namespace hoặc ID riêng cho customer, order, message, file và object storage key. Nếu dùng random seed, ghi seed vào report. Không dùng ID cố định trên shared CI database khi test chạy song song.

### 8.2. Cleanup đúng thứ tự

Ngừng phát sinh task mới, đợi hoặc hủy task đang chạy trong deadline, đóng subscription/connection, rồi mới xóa dữ liệu thuộc test. Cleanup phải chỉ xóa resource do test sở hữu và nên idempotent.

### 8.3. Kiểm tra transaction boundary

Transaction rollback của test thread không tự rollback transaction được mở bởi background worker. Nếu test gửi message và worker ghi database, dùng fixture namespace và cleanup rõ ràng cho cả hai phía.

## 9. Điều tra timing, async và race condition

Test chỉ fail khi CI tải cao thường khiến người ta muốn tăng timeout. Trước tiên cần biết test đang chờ điều gì và task nào chưa hoàn tất.

Thu thập:

- Thời điểm bắt đầu/kết thúc từng phase: setup, action, wait, assertion, teardown.
- Condition được chờ, deadline, poll interval và trạng thái cuối.
- Job/message ID, attempt, queue lag và worker status.
- Thread dump hoặc active task khi timeout.
- CPU, memory, connection pool, lock wait và disk I/O.
- Test order và concurrency level.

Thay `sleep` cố định bằng condition wait hoặc completion signal. Poll chỉ nên đọc trạng thái; không đặt side effect trong callback có thể chạy nhiều lần. Timeout cần đủ lớn theo SLO/latency thực tế nhưng vẫn có giới hạn và diagnostic hữu ích.

### 9.1. Thử chạy tuần tự và song song

Chạy cùng test trên cùng artifact và fixture:

1. Chạy riêng một worker.
2. Chạy trong suite nhưng tắt parallelism.
3. Chạy với concurrency CI thông thường.
4. Tăng concurrency có kiểm soát nếu cần tái hiện.

Nếu chỉ fail khi chạy song song, ưu tiên kiểm tra shared data, static mutable state, port/file dùng chung, lock và resource contention. Không mặc định serialize toàn suite là fix; cần xác định resource hoặc state gây xung đột.

### 9.2. Chạy lặp có ghi attempt

Lặp cùng test để đo tính ổn định, nhưng mỗi attempt phải có ID riêng. Giữ first failure, seed, worker và điều kiện. Nếu lần đầu fail và lần sau pass, ghi flaky signal; không xóa failure ban đầu khỏi report.

## 10. Kiểm tra external dependency và network

CI có thể chạy trong network segment khác local. Một test gọi service bên ngoài có thể gặp DNS chậm, TLS certificate khác, proxy, rate limit hoặc sandbox không ổn định.

Kiểm tra:

- Endpoint và DNS resolution thực tế.
- TLS/certificate chain và thời gian hệ thống.
- Proxy/firewall/network policy.
- Service health/readiness và dependency version.
- Rate limit, quota, sandbox account và dữ liệu account.
- Request/response metadata, latency và correlation ID.
- Timeout ở client, proxy, gateway và server.

Nếu dependency không thuộc phạm vi test, dùng fake/stub có kiểm soát để giảm biến thiên. Nếu mục tiêu là integration/contract test, giữ dependency thật nhưng dùng sandbox ổn định, dữ liệu cô lập và ghi version. Không biến integration test thành unit test chỉ để pipeline xanh.

## 11. Quy trình điều tra có kiểm soát

Thực hiện theo các bước dưới đây. Mỗi bước cần tạo ra evidence hoặc quyết định rõ.

### Bước 1: Bảo toàn failure đầu tiên

Tải raw report, logs, traces, environment metadata và artifact references. Ghi test/run/invocation/attempt ID. Không rerun trước khi lưu bằng chứng.

### Bước 2: Xác nhận đúng đối tượng

Đối chiếu source SHA, build ID, artifact digest, dependency lockfile, deployment/config revision và test selector. Xác nhận test thực sự đã chạy trên artifact dự kiến.

### Bước 3: Xác định failure phase

Phân biệt setup, test action, assertion, wait/timeout, teardown, runner và report aggregation. Đọc raw stack trace và last observed state.

### Bước 4: So sánh CI/local

Tạo environment diff. Ưu tiên các khác biệt có liên hệ với failure: timezone cho date test, locale cho formatting, concurrency cho race, runtime/dependency cho behavior, resource/network cho timeout.

### Bước 5: Viết giả thuyết có thể bác bỏ

Mỗi giả thuyết cần nêu:

- Quan sát nào khiến giả thuyết hợp lý?
- Nếu đúng, kết quả nào sẽ xuất hiện?
- Nếu sai, kết quả nào sẽ bác bỏ?
- Thí nghiệm tối thiểu nào phân biệt được giả thuyết với nguyên nhân khác?

### Bước 6: Tái hiện trong môi trường tương đương

Dùng cùng commit, artifact/container digest, dependency, fixture, config và command. Nếu không thể tạo môi trường hoàn toàn giống CI, ghi rõ sai khác còn lại.

### Bước 7: Thay đổi một biến mỗi lần

Thử lần lượt timezone, parallelism, seed, resource limit hoặc dependency. Không đổi đồng thời nhiều yếu tố vì sẽ mất khả năng quy nguyên nhân.

### Bước 8: Xác định root cause và phân loại

Phải có evidence giải thích failure, không chỉ có một workaround làm test pass. Ghi root cause, contributing factors và phần chưa xác định.

### Bước 9: Sửa và tạo regression protection

Sửa code/test/infra tại đúng boundary. Thêm regression test tái hiện tình huống, bảo đảm test fail trên trạng thái lỗi nếu có thể và pass sau fix.

### Bước 10: Xác minh fix và đóng điều tra

Chạy test riêng, trong suite, với concurrency phù hợp và trên artifact mới. Chạy regression theo blast radius, kiểm tra report identity và lưu evidence. Đóng defect khi tiêu chí verification đạt.

## 12. Ma trận thí nghiệm để phân biệt giả thuyết

Thay đổi một yếu tố có chủ đích và ghi kết quả. Ví dụ:

| Thí nghiệm | Điều kiện giữ nguyên | Biến thay đổi | Kết quả có ý nghĩa |
|---|---|---|---|
| A. Baseline | Commit, artifact, fixture, config | Chạy đúng CI environment | Xác nhận failure có tái hiện. |
| B. Serial | Cùng artifact và fixture | Parallelism = 1 | Pass gợi ý shared state/race/resource contention. |
| C. Timezone | Cùng artifact, data, command | CI zone so với zone local | Kết quả khác nhau ủng hộ giả thuyết time zone. |
| D. Fixed clock | Cùng test scenario | Inject clock/instant cố định | Ổn định kết quả cho thấy test phụ thuộc system clock. |
| E. Resource | Cùng artifact và workload | Resource quota khác nhau | Chênh lệch hỗ trợ giả thuyết resource pressure. |
| F. Dependency | Cùng artifact và test input | Dependency version/endpoint đã khóa | Xác định ảnh hưởng dependency/network. |
| G. Repeat | Cùng điều kiện | Nhiều attempt có ID riêng | Đo failure variability và flaky behavior. |

Không cần chạy mọi thí nghiệm. Chọn phép thử có khả năng phân biệt cao nhất dựa trên evidence ban đầu. Dừng khi root cause được chứng minh đủ và fix đã được xác minh.

## 13. Ví dụ điều tra hoàn chỉnh: timezone làm thay đổi ngày hết hạn

### 13.1. Evidence ban đầu

CI fail ở test voucher hết hạn. Raw report cho biết expected `VOUCHER_EXPIRED`, actual `CHECKOUT_ACCEPTED`. Test chạy lúc `2026-12-11T00:30:00+07:00`, tương đương `2026-12-10T17:30:00Z`. Fixture đặt `expiresOn = 2026-12-10` theo quy tắc ngày hết hạn của business timezone `Asia/Ho_Chi_Minh`.

Environment manifest:

| Thuộc tính | Local | CI |
|---|---|---|
| Commit | `8f1a2d7c4e...` | `8f1a2d7c4e...` |
| JDK | 21 | 21 |
| Default timezone | `Asia/Ho_Chi_Minh` | `UTC` |
| Locale | `vi_VN` | `en_US` |
| Database schema | 117 | 117 |
| Test data | Fixture `voucher-exp-10` | Fixture `voucher-exp-10` |
| Test command | Surefire selected test | Surefire selected test |

Commit, runtime, schema và fixture trùng nhau; timezone khác nhau. Đây là bằng chứng làm giả thuyết timezone đáng kiểm tra, nhưng vẫn cần xác nhận code dùng default timezone.

### 13.2. Kiểm tra code và contract

Code đang dùng:

```java
LocalDate today = LocalDate.now();
boolean expired = voucher.expiresOn().isBefore(today);
```

Business rule quy định ngày hết hạn được tính theo timezone của thị trường bán hàng. Việc dùng default timezone của host khiến cùng một instant có thể tạo `today` khác nhau. Test đang vô tình phụ thuộc timezone máy chạy.

### 13.3. Thí nghiệm xác nhận

Chạy cùng test và fixture trong cùng container/artifact:

- Đặt timezone `Asia/Ho_Chi_Minh`: test pass.
- Đặt timezone `UTC`: test fail tại thời điểm nêu trên.
- Inject instant cố định và business zone vào service: kết quả ổn định theo business rule.

Thí nghiệm thay một biến và cùng artifact/data. Kết quả ủng hộ giả thuyết timezone; root cause là logic dùng timezone mặc định của host thay vì business timezone đã định nghĩa.

### 13.4. Sửa đúng boundary

Inject `Clock` đã cấu hình zone theo business rule:

```java
public final class VoucherExpiryService {
    private final Clock clock;

    public VoucherExpiryService(Clock clock) {
        this.clock = clock;
    }

    public boolean isExpired(Voucher voucher) {
        LocalDate businessToday = LocalDate.now(clock);
        return voucher.expiresOn().isBefore(businessToday);
    }
}
```

Khởi tạo production clock với zone được cấu hình rõ:

```java
Clock businessClock = Clock.system(ZoneId.of("Asia/Ho_Chi_Minh"));
```

Trong test, dùng clock cố định:

```java
Clock fixedClock = Clock.fixed(
    Instant.parse("2026-12-10T17:30:00Z"),
    ZoneId.of("Asia/Ho_Chi_Minh")
);
```

Test nên kiểm tra boundary trước, đúng ngày và sau ngày hết hạn. Quy tắc inclusive/exclusive phải lấy từ requirement; ví dụ trên dùng `isBefore`, tức voucher vẫn có hiệu lực trong toàn bộ ngày `expiresOn` và hết hạn từ ngày kế tiếp. Nếu business rule định nghĩa khác, expected và implementation phải cùng phản ánh rule đó.

### 13.5. Xác minh sau fix

- Chạy regression test với fixed clock trên bản lỗi và xác nhận test phát hiện behavior sai nếu baseline có thể chạy.
- Chạy trên artifact mới và xác nhận kết quả theo business timezone.
- Chạy cùng test với default timezone UTC và `Asia/Ho_Chi_Minh`; kết quả nghiệp vụ không được phụ thuộc timezone host.
- Chạy các test ngày trước/ngày hết hạn/ngày sau, timezone boundary và API checkout liên quan.
- Xác nhận artifact digest và CI report đúng phiên bản.
- Lưu evidence cùng commit, build, fixture, instant và zone.

## 14. Ví dụ thứ hai: test chỉ fail khi chạy song song

Một test tạo customer với email `ci-test@example.test`, sau đó kiểm tra đăng ký thành công. Local chạy riêng nên pass; CI chạy nhiều worker và đôi khi nhận `EMAIL_ALREADY_EXISTS`.

Evidence cho thấy hai invocation trên worker khác nhau dùng cùng email và cùng shared database. Cleanup của một test xóa customer trong khi test khác đang đọc. Đây là shared test data và cleanup race, không phải lý do để retry registration.

Cách xác minh:

1. Lưu invocation ID, worker ID, email fixture và database record timestamp.
2. Chạy tuần tự: failure biến mất.
3. Chạy song song: hai invocation cùng tạo email và tái hiện conflict.
4. Đổi email theo test namespace/UUID: test ổn định khi chạy song song.
5. Kiểm tra cleanup chỉ xóa record do invocation sở hữu.

Fix là tạo fixture cô lập, truy vấn theo ID của invocation và cleanup theo owner. Nếu email uniqueness là business invariant, giữ assertion kiểm tra uniqueness; không đổi expected thành “registration có thể thất bại ngẫu nhiên”.

## 15. Lệnh và cách chạy lại có kiểm soát

Lệnh thực tế phụ thuộc build tool và CI config. Với Maven Surefire, ví dụ chạy một test:

```bash
./mvnw -B -Dtest=VoucherExpiryServiceTest#rejectsExpiredVoucher test
```

Chạy suite/module liên quan:

```bash
./mvnw -B -pl checkout-service -am verify
```

Lưu ý:

- Dùng đúng checkout/commit và JDK như CI.
- Dùng đúng profile/config đã được làm sạch.
- Nếu CI dùng container, chạy cùng image digest hoặc image đã pin version.
- Không thêm `-DskipTests`, không đổi filter ngoài mục đích thí nghiệm.
- Lưu command, exit code, stdout/stderr và report.
- Mỗi rerun phải có run/attempt ID mới và ghi rõ biến thay đổi.

Để kiểm tra timezone trên môi trường Unix-like, có thể đặt biến cho một tiến trình chạy test:

```bash
TZ=UTC ./mvnw -B -Dtest=VoucherExpiryServiceTest test
TZ=Asia/Ho_Chi_Minh ./mvnw -B -Dtest=VoucherExpiryServiceTest test
```

Không giả định mọi JVM/library đều lấy timezone theo biến `TZ` giống nhau trong mọi container. Ghi lại `ZoneId.systemDefault()` từ chính tiến trình test và kiểm tra runtime image. Trong production code, inject `Clock`/`ZoneId` để behavior không phụ thuộc thiết lập ngầm.

## 16. Evidence bundle và mẫu báo cáo điều tra

Một bundle có thể tổ chức theo run ID:

```text
evidence/ci-2026-1211-1842/
  manifest.yml
  test-results/
    raw-junit.xml
    selected-tests.txt
  logs/
    runner.log
    application.log
  traces/
    trace-reference.json
  environment/
    ci-manifest.json
    local-manifest.json
  data/
    fixture-manifest.json
  experiments/
    timezone-utc.json
    timezone-business-zone.json
  screenshots/
    failure-state.png
```

Ví dụ manifest:

```yaml
investigation_id: QA-1842
initial_failure:
  run_id: ci-2026-1211-1842
  job_id: checkout-regression-linux
  test_case_id: checkout.expired-voucher.rejects-at-midnight
  invocation_id: inv-1842-01
  attempt_id: attempt-1
  status: FAILED
source:
  revision: 8f1a2d7c4e...
  build_id: ci-build-1842
  artifact_digest: sha256:<full-digest>
environment:
  os_image: ubuntu-24.04
  jdk: 21
  timezone: UTC
  locale: en_US
  config_revision: cfg-117
test_data:
  fixture_id: voucher-exp-10
  seed: 1842
evidence:
  test_report: test-results/raw-junit.xml
  runner_log: logs/runner.log
  environment_manifest: environment/ci-manifest.json
  local_manifest: environment/local-manifest.json
hypothesis:
  name: host-default-timezone
  status: CONFIRMED
  supporting_experiment: experiments/timezone-business-zone.json
root_cause: Application used host default timezone instead of business timezone.
fix:
  change_reference: PR-1842
  verification_run: ci-2026-1211-1907
  result: PASSED
```

Các giá trị là minh họa. Dùng digest đầy đủ và URI/checksum thực tế trong report. Không ghi credential hoặc payload nhạy cảm. Nếu chưa xác nhận root cause, dùng trạng thái `UNCONFIRMED` và ghi evidence còn thiếu.

### 16.1. Báo cáo điều tra nên có cấu trúc

- **Impact:** test/gate/release nào bị ảnh hưởng?
- **Observed failure:** expected, actual, thời điểm và lần chạy.
- **Identity:** source, build, artifact, environment và test IDs.
- **Evidence:** report/log/trace/data/resource metadata.
- **Hypotheses:** từng giả thuyết, evidence ủng hộ/bác bỏ.
- **Root cause:** nguyên nhân đã được chứng minh và contributing factors.
- **Fix:** thay đổi code/test/infra và lý do.
- **Verification:** test fail-before-fix nếu có, pass-after-fix, regression scope.
- **Limitations:** phần chưa tái hiện hoặc chưa kiểm tra.
- **Follow-up:** owner, defect, action và thời hạn.

## 17. Phân biệt workaround với root-cause fix

Một thay đổi làm pipeline pass không nhất thiết xử lý nguyên nhân.

| Workaround thường gặp | Vì sao chưa đủ | Fix bền vững cần hướng tới |
|---|---|---|
| Tăng sleep/timeout | Có thể che race hoặc service không hoàn tất. | Chờ condition/event, kiểm tra dependency và deadline. |
| Chạy test tuần tự toàn bộ | Che shared state và làm mất concurrency. | Cô lập fixture/resource; chỉ serialize tài nguyên không thể cô lập. |
| Retry nhiều lần | Che flaky và first failure. | Giữ attempt history, tìm nguyên nhân biến thiên. |
| Bỏ test khỏi suite | Mất bằng chứng và risk coverage. | Sửa test/hạ tầng; quarantine tạm thời có owner/expiry nếu cần. |
| Đổi expected cho khớp actual | Có thể hợp thức hóa product regression. | Xác minh contract và sửa đúng implementation/test. |
| Tăng resource toàn runner | Có thể che leak hoặc contention. | Đo resource, tìm leak/parallelism và giới hạn đúng. |
| Pin timezone của runner | Có thể che logic phụ thuộc default zone. | Inject business clock/zone và test nhiều timezone. |

Workaround có thể dùng để giảm ảnh hưởng trong thời gian điều tra, nhưng cần ghi rõ risk còn lại, owner và thời hạn xử lý. Không báo root cause fixed nếu chỉ có workaround.

## 18. Khi nào cần mở defect sản phẩm, test defect hoặc infra issue?

Tạo record phù hợp với nguyên nhân và ownership:

- **Product defect:** actual vi phạm requirement/contract; liên kết test evidence và source/artifact.
- **Test defect:** fixture, assertion, synchronization, selector hoặc cleanup không đúng; giữ test ID và lịch sử failure.
- **Infrastructure issue:** runner, network, service dependency, storage hoặc resource không đáp ứng; đính kèm run/worker/infra evidence.
- **Build/config issue:** artifact, dependency, feature flag hoặc deployment không đúng dự kiến.
- **Flaky investigation:** cùng điều kiện cho kết quả không ổn định; lưu attempts và trạng thái quarantine nếu áp dụng.

Một investigation có thể tạo nhiều issue liên quan nếu vừa có product defect vừa có test harness defect. Tránh gom tất cả vào một ticket “CI flaky” không có owner rõ.

## 19. Tiêu chí xác nhận đã điều tra xong

Chỉ đóng investigation khi có đủ bằng chứng tương ứng:

- [ ] Đã lưu failure đầu tiên và raw evidence.
- [ ] Xác định đúng test, invocation, attempt và failure phase.
- [ ] Source revision, build ID và artifact digest đã được xác minh.
- [ ] Environment/config/dependency/data khác biệt được ghi nhận.
- [ ] Các giả thuyết quan trọng đã được kiểm tra hoặc ghi rõ chưa xác định.
- [ ] Root cause có evidence hỗ trợ, không chỉ là workaround.
- [ ] Fix có owner/change reference và regression test phù hợp.
- [ ] Test chạy trên đúng artifact mới và report được liên kết.
- [ ] Regression scope theo blast radius đã chạy hoặc có ngoại lệ được chấp thuận.
- [ ] Skip, retry, infra error và missing result được báo cáo riêng.
- [ ] Evidence bundle có URI/checksum và không chứa secret.
- [ ] Giới hạn còn lại và follow-up được ghi rõ.

Nếu không thể tái hiện trên bản lỗi, ghi `BASELINE_NOT_REPRODUCED`; nếu evidence không đủ, ghi `INCONCLUSIVE`. Không chuyển các trạng thái này thành `VERIFIED` chỉ vì một rerun pass.

## 20. Anti-pattern cần tránh

| Anti-pattern | Hệ quả | Cách làm phù hợp |
|---|---|---|
| Rerun trước khi lưu evidence | Mất trạng thái và log của failure đầu tiên. | Bảo toàn report/log/trace trước rerun. |
| Chỉ xem summary pipeline | Không biết invocation/attempt nào fail. | Mở raw test report và selected-test manifest. |
| Dựa vào branch name | Không xác định được source thực tế. | Lưu commit SHA/build ID/digest. |
| So sánh local và CI bằng cảm giác | Thay đổi không có giả thuyết kiểm chứng. | Tạo environment manifest/diff. |
| Đổi nhiều biến trong một rerun | Không biết thay đổi nào tác động. | Thay một yếu tố mỗi thí nghiệm. |
| Tăng sleep để làm xanh | Che timing/race, tăng runtime. | Condition wait hoặc completion signal. |
| Chạy serial rồi kết luận đã sửa | Có thể chỉ né shared-state bug. | Xác minh lại concurrency và cô lập dữ liệu. |
| Retry tới khi pass | Che flaky hoặc infra failure. | Giữ first attempt và phân loại từng attempt. |
| Đưa secret vào log bundle | Tạo rủi ro bảo mật. | Redact và dùng credential-safe metadata. |
| Đóng investigation khi chỉ có workaround | Root cause còn tồn tại. | Ghi residual risk, owner và follow-up. |

## 21. Checklist thực hành cho một CI-only failure

### Bảo toàn và định danh

- [ ] Lưu raw report, stdout/stderr, logs và traces của lần fail đầu.
- [ ] Ghi test case ID, framework ID, invocation ID, attempt ID và worker.
- [ ] Ghi run/job/step ID, timestamp, test command và filter.
- [ ] Ghi commit SHA, build ID, package/image digest và dependency lock.

### Môi trường và dữ liệu

- [ ] Lưu OS/runtime/toolchain, timezone, locale và resource limits.
- [ ] Lưu config/feature flags đã redacted và config revision.
- [ ] Lưu fixture ID, seed, namespace, schema và dependency versions.
- [ ] So sánh local/CI bằng manifest, không dựa vào phỏng đoán.
- [ ] Kiểm tra test order, parallelism, shared state và cleanup.

### Điều tra và xác minh

- [ ] Xác định failure phase và expected/actual.
- [ ] Viết giả thuyết có thể bác bỏ.
- [ ] Chạy thí nghiệm có kiểm soát, thay một biến mỗi lần.
- [ ] Giữ riêng kết quả rerun/attempt.
- [ ] Xác định root cause hoặc ghi rõ `INCONCLUSIVE`.
- [ ] Tạo regression test và xác nhận trên artifact chứa fix.
- [ ] Chạy regression scope và lưu evidence bundle.

## 22. Duy trì quy trình điều tra trong CI/CD

Chuẩn hóa evidence bundle trong pipeline để mọi failure đều có raw test report, run/attempt IDs, commit/build/artifact identity, environment manifest và log references. Reporter nên phát stable test case ID cùng framework ID, invocation và attempt. Orchestrator cần giữ planned/executed test list, retry history và worker/shard assignment.

Với suite quan trọng, lưu environment manifest theo từng run và ghi config/feature flag revision. Thu thập resource metrics và trace correlation cho test tích hợp/asynchronous. Thiết lập retention phù hợp để evidence còn sẵn khi defect được phát hiện muộn; áp dụng redaction trước khi lưu artifact.

Theo dõi các chỉ số như CI-only failure rate, first-attempt pass rate, flaky invocation rate, missing-result rate, triage time, time-to-root-cause và tỷ lệ investigation có evidence đầy đủ. Không dùng các chỉ số này để quy trách nhiệm cá nhân; dùng chúng để tìm điểm yếu trong test design, environment, observability và orchestration.

Một cuộc điều tra tốt kết thúc bằng một lời giải thích có thể kiểm chứng: test nào fail, trên artifact nào, trong điều kiện nào, vì sao điều kiện đó tạo ra failure và bằng chứng nào xác nhận fix. Khi evidence được thu thập có hệ thống, CI-only failure trở thành cơ hội cải thiện tính xác định và khả năng truy vết của toàn bộ quy trình kiểm thử.
