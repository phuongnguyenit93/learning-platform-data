# Nhận diện flaky test do thời gian chờ, môi trường hoặc công cụ

## Mục tiêu học tập

Sau bài học, người học có thể:

- Nhận biết flaky test và phân biệt lỗi sản phẩm có thể tái hiện với kết quả kiểm thử không ổn định.
- Phân loại nguyên nhân theo thời gian chờ, đồng bộ bất đồng bộ, môi trường, dữ liệu, cạnh tranh tài nguyên và công cụ kiểm thử.
- Thu thập bằng chứng đủ để tái dựng lần chạy thất bại, bao gồm seed, version, timestamp, log, trace và trạng thái môi trường.
- Dùng chạy lặp có kiểm soát và thống kê để định lượng độ không ổn định mà không che giấu regression.
- Thay sleep cố định bằng đồng bộ theo điều kiện có timeout và deadline rõ ràng.
- Cải thiện tính cô lập, tính xác định và khả năng quan sát của test environment và test harness.
- Quản lý quarantine, retry và tiêu chí đưa test trở lại pipeline một cách minh bạch.

## 1. Flaky test là gì?

Một flaky test là bài kiểm thử có thể cho kết quả khác nhau khi chạy lại trong điều kiện được cho là tương đương, dù không có thay đổi có chủ đích đối với code hoặc dữ liệu đầu vào. Cùng một commit có lúc pass, có lúc fail; chạy lại ngay có thể pass mà không có sửa đổi nào.

Flakiness không phải lúc nào cũng chỉ là lỗi của test. Một test có thể thất bại không ổn định vì:

- Test đồng bộ sai với tác vụ bất đồng bộ.
- Timeout quá ngắn hoặc phụ thuộc thời gian của máy.
- Dữ liệu, thứ tự chạy hoặc trạng thái dùng chung bị nhiễu.
- Môi trường CI thiếu tài nguyên hoặc có dependency không ổn định.
- Công cụ load generator, browser, container runtime hoặc clock có hành vi khác nhau giữa các lần chạy.
- Sản phẩm có race condition thật, chỉ xuất hiện dưới một số lịch thực thi.

Điểm quan trọng là không được mặc định mọi flaky test đều là “test viết kém”. Một lỗi concurrency trong sản phẩm có thể xuất hiện không thường xuyên và test lặp lại chính là bằng chứng phát hiện lỗi reliability. Cần điều tra trước khi phân loại là nhiễu kiểm thử.

Một test được xem là ổn định khi cùng một điều kiện thử nghiệm cho kết quả nhất quán trong phạm vi biến động đã hiểu rõ, và khi fail thì có thể giải thích bằng một lỗi hoặc điều kiện thực tế. Mục tiêu không phải làm cho test luôn pass; mục tiêu là kết quả phản ánh đúng hành vi hệ thống.

## 2. Phân biệt flaky test với lỗi sản phẩm không thường xuyên

Hai hiện tượng có thể trông giống nhau:

- **Test flakiness:** kết quả thay đổi do cách test chờ, fixture, môi trường hoặc công cụ không được kiểm soát.
- **Intermittent product defect:** sản phẩm có lỗi phụ thuộc lịch chạy, tải, timing hoặc trạng thái phân tán; test chỉ quan sát được lỗi không thường xuyên.

Ví dụ, test chờ một message xuất hiện trong 100 ms rồi fail có thể chỉ đặt timeout quá ngắn. Nhưng nếu message đôi khi không được consumer xử lý do race giữa commit và acknowledgment, đó là lỗi sản phẩm.

Không kết luận dựa trên việc “rerun pass”. Rerun chỉ cho biết lần tiếp theo không tái hiện lỗi; nó không chứng minh lần fail là false positive.

Hãy hỏi:

1. Lần fail có bằng chứng sản phẩm vi phạm invariant, contract hoặc SLO không?
2. Test có quan sát đúng đối tượng và đúng điều kiện hoàn tất không?
3. Timeout có dựa trên yêu cầu hay chỉ là con số tùy ý?
4. Môi trường có thay đổi về CPU, memory, network, dependency hoặc dữ liệu không?
5. Có thể tái hiện lỗi khi cố ý thay đổi lịch chạy, tải hoặc độ trễ không?
6. Có race hoặc eventual consistency hợp lệ cần được test chờ đúng cách không?

Nếu có khả năng mất dữ liệu, duplicate side effect, sai thứ tự event hoặc vi phạm SLO, hãy coi đó là tín hiệu sản phẩm cần điều tra cho tới khi có bằng chứng ngược lại.

## 3. Nhận diện theo dấu hiệu quan sát

Một số dấu hiệu thường gặp:

| Dấu hiệu | Nguyên nhân có thể có | Bằng chứng cần kiểm tra |
| --- | --- | --- |
| Fail ở CI nhưng pass trên máy cá nhân | Tài nguyên, OS, runtime, timezone hoặc dependency khác nhau | Runner image, CPU/memory, environment variables, tool versions. |
| Fail khi chạy cả suite nhưng pass khi chạy riêng | Shared state, thứ tự test, port/file/database dùng chung | Test order, fixture cleanup, namespace và resource ownership. |
| Fail sau một khoảng thời gian cố định | Timeout, TTL, lease, token expiry hoặc scheduled job | Deadline, timestamp, expiry và event timeline. |
| Fail ngẫu nhiên khi tải cao | Race, contention, queue buildup hoặc generator bottleneck | Concurrency, queue age, pool wait, resource pressure. |
| Assertion thấy dữ liệu cũ ngay sau write | Eventual consistency hoặc cache invalidation delay | Commit position, replica lag, cache version và polling condition. |
| Port đã được sử dụng hoặc file không tạo được | Resource leak hoặc test chạy song song dùng chung tài nguyên | Port allocation, process list, temp path và cleanup log. |
| Browser test đôi khi không tìm thấy element | UI chưa ổn định, animation, locator không duy nhất hoặc browser timing | Screenshot, DOM snapshot, network idle và locator strategy. |
| Test fail sau rerun với cùng input nhưng khác thứ tự | Random seed, concurrency hoặc nondeterministic iteration | Seed, execution order, map/set ordering và thread schedule. |
| Test chậm dần theo thời gian | Leak, backlog, cache growth hoặc runner suy giảm | Heap, thread, file descriptor, queue và runner health. |
| Test timeout nhưng service log cho thấy xử lý hoàn tất | Test harness mất response hoặc quan sát sai boundary | Correlation ID, request/response trace và client timeout. |

Ghi lại tỷ lệ fail theo test ID, commit, runner, thời điểm, shard và loại môi trường. Một test chỉ fail trên một nhóm runner có thể chỉ ra vấn đề image hoặc capacity; fail theo tải và thread count có thể chỉ ra race thật.

## 4. Nhóm nguyên nhân do thời gian chờ và đồng bộ

### 4.1 Sleep cố định không đồng nghĩa với đồng bộ

Một cách viết phổ biến là:

```java
startAsyncOperation();
Thread.sleep(500);
assertThat(resultRepository.find(id)).isPresent();
```

Đoạn test giả định thao tác luôn hoàn tất trong 500 ms. Khi CI chậm, database lag hoặc scheduler bị trì hoãn, assertion chạy quá sớm. Nếu tăng sleep lên 5 giây, test có thể ít fail hơn nhưng chậm và vẫn có thể thất bại khi hệ thống chậm hơn 5 giây.

Sleep chỉ phù hợp khi chủ đích kiểm tra một khoảng thời gian trôi qua, chẳng hạn xác minh TTL hoặc rate limit window. Đối với điều kiện bất đồng bộ, nên chờ trạng thái thực tế.

### 4.2 Polling theo điều kiện với timeout hữu hạn

Ví dụ dùng Awaitility:

```java
await()
    .alias("order becomes visible after commit")
    .pollInterval(Duration.ofMillis(200))
    .atMost(Duration.ofSeconds(10))
    .untilAsserted(() -> {
        Order order = repository.findById(orderId).orElseThrow();
        assertThat(order.status()).isEqualTo(OrderStatus.CONFIRMED);
    });
```

Test chờ đúng điều kiện nghiệp vụ, kết thúc ngay khi điều kiện đạt và fail rõ khi hết timeout. Cần chọn timeout theo yêu cầu và phân bố thời gian thực tế, không tăng vô hạn để làm test pass.

Condition được gọi nhiều lần nên phải an toàn khi lặp. Không tạo order, charge, message hoặc side effect mới trong lambda polling. Thực hiện action một lần, lưu ID, rồi poll trạng thái theo ID.

### 4.3 Timeout lồng nhau và deadline end-to-end

Một test có thể có nhiều timeout: client HTTP, database query, polling condition, test framework và toàn bộ job CI. Nếu operation bên trong có timeout dài hơn deadline tổng, test có thể kết thúc muộn hoặc cleanup không chạy.

Nên thiết kế ngân sách thời gian:

| Lớp | Vai trò |
| --- | --- |
| Operation timeout | Giới hạn một lần gọi HTTP/JDBC/broker. |
| Condition timeout | Giới hạn tổng thời gian chờ một trạng thái bất đồng bộ. |
| Scenario deadline | Giới hạn setup, fault, recovery và assertions của một kịch bản. |
| Test/job timeout | Giới hạn toàn bộ test process hoặc pipeline stage. |

Timeout phải phản ánh SLO hoặc contract cần kiểm tra. Nếu bài test đang xác minh RTO 60 giây, không nên cho riêng polling readiness chờ 60 giây rồi mới bắt đầu data validation.

### 4.4 Eventual consistency và chọn đúng điều kiện chờ

Một write có thể commit ở primary trước khi replica, cache, search index hoặc consumer nhìn thấy dữ liệu. Test đọc ngay từ một replica bất đồng bộ có thể thấy dữ liệu cũ trong một khoảng hợp lệ.

Hãy xác định consistency contract:

- Read-after-write có được bảo đảm không?
- Cần đọc từ primary hay có thể đọc replica?
- Có version/sequence/watermark để xác định đã hội tụ không?
- Bao lâu thì dữ liệu phải xuất hiện theo SLO?
- Điều kiện cuối là record tồn tại hay trạng thái nghiệp vụ đã hoàn tất?

Nếu contract yêu cầu read-after-write nhất quán mạnh nhưng test thấy dữ liệu cũ, đó có thể là lỗi sản phẩm. Nếu contract cho phép eventual consistency trong 2 giây, test cần chờ đúng watermark với timeout phù hợp và vẫn fail nếu vượt giới hạn.

### 4.5 Clock, timezone và lịch chạy

Test dựa vào `currentTimeMillis`, ngày địa phương hoặc sleep dài có thể không ổn định khi timezone, DST, clock adjustment hoặc NTP khác nhau. Để đo duration trong một process, dùng monotonic clock. Để ghi mốc sự kiện có thể đối chiếu, dùng UTC và lưu nguồn timestamp.

Với TTL, certificate expiry, lease hoặc scheduled job, nên tiêm clock abstraction hoặc dùng thời điểm cố định trong test khi có thể. Không giả định clock của test runner và service có cùng thời gian chính xác.

## 5. Nhóm nguyên nhân do môi trường

### 5.1 Tài nguyên runner không ổn định

CI runner có thể dùng chung CPU, memory, disk và network với job khác. Khi runner bị throttling hoặc thiếu RAM, test duration thay đổi, thread bị scheduler trì hoãn và timeout phát sinh. Disk chậm có thể làm database container startup hoặc artifact upload kéo dài.

Thu thập:

- CPU utilization theo core và throttling.
- Memory/RSS, swap, OOM event và GC.
- Disk I/O, filesystem space và inode.
- Network RTT, packet loss và DNS latency.
- Số process/thread và giới hạn file descriptor.
- Container quota, node pressure và runner queue time.

Không tăng timeout chỉ để che giấu runner thiếu capacity. Nếu test cần một mức tài nguyên tối thiểu, khai báo và kiểm tra điều kiện đó trước khi chạy.

### 5.2 Dependency ngoài kiểm soát

Test có thể phụ thuộc API bên ngoài, DNS, identity provider, package registry, cloud service hoặc sandbox của vendor. Latency và availability của dependency thay đổi theo thời gian.

Chọn chiến lược theo mục tiêu:

- Unit/contract test: dùng fake hoặc mock có contract rõ để cô lập logic.
- Integration test: dùng dependency thật hoặc container tương đương khi cần xác minh giao thức và persistence.
- Reliability/DR test: phải có kịch bản kiểm tra dependency failure thực tế trong môi trường được phép.
- End-to-end test: giữ một số dependency thật để kiểm tra luồng tổng thể, nhưng ghi rõ dependency và giới hạn của chúng.

Không mock mọi dependency rồi kết luận hệ thống chịu được dependency outage. Ngược lại, không để mọi test logic phụ thuộc dịch vụ internet bên ngoài nếu mục tiêu của test không phải kiểm tra dịch vụ đó.

### 5.3 Dữ liệu và trạng thái dùng chung

Flakiness thường xuất hiện khi nhiều test dùng chung database schema, tenant, queue, bucket, cache key, file hoặc port. Test A có thể xóa dữ liệu mà test B đang đọc; test song song có thể cùng tạo một business key.

Biện pháp:

- Tạo namespace/test run ID riêng cho dữ liệu và resource.
- Dùng fixture có setup/teardown rõ ràng.
- Không dựa vào thứ tự test nếu không có dependency được khai báo.
- Xóa resource theo owner ID, tránh cleanup rộng.
- Dùng unique key và idempotency key theo test run.
- Chờ background cleanup hoàn tất hoặc có TTL đủ rõ.
- Đảm bảo teardown chạy cả khi assertion hoặc setup thất bại.

### 5.4 Khác biệt cấu hình và phiên bản

Khác biệt giữa local, CI, staging và production-like environment có thể gây kết quả khác nhau:

- Runtime/JDK/browser/driver version.
- Locale, timezone, encoding và environment variable.
- CPU/memory quota, kernel và container runtime.
- Database/cache/broker version và parameter.
- TLS, certificate, DNS, proxy và network policy.
- Feature flag, secret, schema và migration state.

Ghi image digest, build ID, config revision và dependency version vào artifact test. Tránh dùng tag `latest` hoặc dependency không được pin nếu mục tiêu cần tái lập.

## 6. Nhóm nguyên nhân do công cụ kiểm thử

### 6.1 Load generator không phát đúng tải

Một load generator có thể bị CPU-bound, socket exhaustion hoặc giới hạn ephemeral port. Khi đó actual arrival rate thấp hơn cấu hình, latency đo có thể bao gồm queue ở generator hoặc kết quả không phản ánh hệ thống đích.

Theo dõi:

- Configured arrival rate so với actual arrival rate.
- CPU/memory và network của generator.
- Pending request, socket và connection pool của generator.
- Coordinated omission trong cách đo latency.
- Số client/worker thực tế và lỗi của chính generator.

Nếu generator không theo kịp lịch phát, đánh dấu lần chạy không hợp lệ cho capacity conclusion. Không ghi hệ thống đích “pass” chỉ vì generator không tạo đủ tải.

### 6.2 Browser automation và UI timing

Browser test có thể flaky do animation, rendering, network request chưa xong, locator không ổn định hoặc element bị thay thế trong DOM. `sleep(1000)` không bảo đảm UI đã sẵn sàng.

Nên:

- Dùng locator dựa trên role, label hoặc test ID ổn định.
- Chờ element visible/enabled hoặc trạng thái nghiệp vụ cụ thể.
- Tắt animation trong test mode nếu không kiểm tra animation.
- Chờ network/state cần thiết thay vì chờ toàn bộ network idle khi trang có polling liên tục.
- Thu screenshot, DOM snapshot và browser console khi fail.
- Tránh phụ thuộc vị trí tuyệt đối hoặc thứ tự ngẫu nhiên của element.

### 6.3 Container và test orchestration

Test harness có thể khởi động container nhưng chưa chờ health/readiness thật. Port mapping động, startup delay, cleanup và network alias cần được xác minh.

Không coi container process đang chạy là service đã sẵn sàng. Chờ health check hoặc một probe có timeout; ghi container image/version, startup log và exit code. Dọn container theo test run ID và không xóa resource của job khác.

### 6.4 Test framework và parallel execution

Một số test framework chạy song song, tái sử dụng fixture hoặc giữ static state giữa test. Nếu test phụ thuộc biến global, system property hoặc thứ tự thực thi, kết quả có thể thay đổi khi số worker khác nhau.

Kiểm tra:

- Parallelism level và shard assignment.
- Shared singleton, static mutable state và test extension lifecycle.
- Port, file path, schema và queue dùng chung.
- Setup/teardown có thread-safe không.
- Test order có deterministic hay không.
- Report/coverage agent có ảnh hưởng timing không.

Chạy riêng một test chỉ là bước chẩn đoán. Sau khi sửa, cần chạy lại trong suite và mức parallelism thực tế.

## 7. Phương pháp điều tra có hệ thống

### 7.1 Bảo toàn thông tin của lần fail

Mỗi lần chạy nên lưu:

- Commit SHA, branch, build ID và test ID.
- Scenario version, test data seed và random seed.
- Runner ID, OS, runtime, container image và tool version.
- Parallelism, shard, resource limit và environment variables không nhạy cảm.
- Start/end time UTC và duration monotonic nếu có.
- Log, trace, screenshot, browser console, service metric và exit code.
- Correlation ID, transaction ID và trạng thái dữ liệu.

Không chỉ lưu stack trace. Stack trace có thể chỉ cho thấy assertion timeout, trong khi metric/trace mới cho biết dependency thực sự chậm hoặc runner bị throttle.

### 7.2 Phân loại theo pattern

| Pattern | Hướng điều tra đầu tiên |
| --- | --- |
| Fail ở cùng assertion sau thời gian gần như cố định | Timeout/deadline hoặc contract sai. |
| Fail ở nhiều vị trí khác nhau trong cùng suite | Shared resource, environment pressure hoặc test order. |
| Fail chỉ khi parallelism tăng | Race, shared state, port/data collision hoặc capacity. |
| Fail chỉ trên một runner/image | Toolchain, OS, resource limit hoặc cấu hình. |
| Fail theo một seed hoặc input cụ thể | Data-dependent bug hoặc nondeterministic ordering. |
| Fail sau thời gian dài | Leak, TTL/expiry, queue growth hoặc scheduled job. |
| Fail khi dependency chậm | Timeout, retry, eventual consistency hoặc failure propagation. |
| Fail sau deploy/maintenance | Lifecycle handling, readiness, connection draining hoặc schema compatibility. |

Pattern chỉ giúp chọn giả thuyết ban đầu; cần xác minh bằng dữ liệu của lần fail.

### 7.3 Chạy lặp có kiểm soát

Chạy lặp giúp ước lượng tần suất fail và tìm điều kiện tái hiện. Ghi số lần chạy, số pass/fail, runner, seed, parallelism và thời gian. Thay đổi từng yếu tố một khi có thể.

Ví dụ:

1. Chạy 20 lần trên cùng runner, cùng seed, chạy tuần tự.
2. Chạy 20 lần trên runner khác với cùng image và seed.
3. Chạy 20 lần với parallelism như pipeline thực tế.
4. Thêm độ trễ dependency có kiểm soát.
5. So sánh tỷ lệ fail và bằng chứng runtime.

Nếu test chỉ fail khi chạy song song, điều đó gợi ý race/shared state. Nếu fail trên một runner, điều tra môi trường. Nếu fail khi thêm dependency latency, có thể timeout hoặc product resilience chưa đúng.

Đừng chạy vô hạn để chờ một lần pass. Hãy định nghĩa số lần và điều kiện dừng trước, rồi báo cáo xác suất quan sát cùng giới hạn mẫu.

## 8. Định lượng flakiness và đọc kết quả thống kê

Nếu một test fail `f` lần trong `n` lần chạy tương đương, tỷ lệ fail quan sát là:

\[
\hat{p}_{fail} = \frac{f}{n}
\]

Ví dụ 3 lần fail trong 100 lần chạy tương ứng tỷ lệ quan sát 3%. Đây là ước lượng, không phải xác suất thật được biết chính xác. Khi số lần chạy nhỏ, độ bất định lớn; cần báo cả count và sample size.

Nếu không quan sát thấy fail, không có nghĩa xác suất fail bằng zero. Với giả định các lần chạy độc lập và cùng điều kiện, quy tắc gần đúng 3/n cho cận trên 95% khi không thấy sự kiện:

\[
p_{upper} \approx \frac{3}{n}
\]

Ví dụ, 0 lần fail trong 30 lần chạy chỉ cho cận trên xấp xỉ 10% theo quy tắc gần đúng; chưa đủ để khẳng định test ổn định ở mức rất cao. Nếu các lần chạy dùng chung runner hoặc trạng thái, chúng có thể tương quan và cận trên này quá lạc quan.

Nên phân tầng kết quả theo:

- Runner/image và khu vực thực thi.
- Sequential/parallel và mức concurrency.
- Seed/test data cohort.
- Dependency latency hoặc fault condition.
- Commit/release và config revision.
- Thời điểm, tải nền và resource pressure.

Không gộp các nhóm khác điều kiện vào một tỷ lệ duy nhất nếu điều đó che khuất một nhóm runner hoặc workload có tỷ lệ fail cao.

## 9. Sửa test do timing và bất đồng bộ

Các nguyên tắc thực hành:

1. Chờ điều kiện cần thiết, không chờ một khoảng thời gian tùy ý.
2. Timeout hữu hạn và dựa trên contract/SLO.
3. Mỗi operation bên trong polling có timeout nhỏ hơn deadline tổng.
4. Condition phải an toàn khi lặp, không tạo side effect.
5. Chỉ ignore exception transient đã xác định; không bỏ qua mọi exception.
6. Ghi last observed value, poll count và elapsed time khi timeout.
7. Dùng monotonic clock cho duration và UTC cho event timeline.
8. Chờ watermark/version khi cần chứng minh eventual consistency.

Ví dụ polling tự viết đơn giản:

```java
long deadline = System.nanoTime() + timeout.toNanos();
while (System.nanoTime() < deadline) {
    if (conditionIsSatisfied()) {
        return;
    }
    Thread.sleep(pollInterval.toMillis());
}
throw new AssertionError("Condition was not satisfied before deadline");
```

Đoạn mã chỉ minh họa ý tưởng. Production test helper cần kiểm tra timeout/interval dương, xử lý interrupt đúng cách, giới hạn thời gian của từng lần gọi condition và đưa last observed state vào thông báo lỗi. Nếu dự án đã dùng Awaitility hoặc một thư viện tương đương, ưu tiên dùng pattern thống nhất thay vì tự tạo nhiều helper khác nhau.

## 10. Sửa test do môi trường và trạng thái dùng chung

### 10.1 Tạo môi trường có thể tái lập

- Pin runtime, browser, driver, container image và dependency version.
- Khai báo resource requirement và kiểm tra runner trước test.
- Dùng container/service fixture với readiness probe.
- Cấp namespace, port, schema, bucket và queue riêng theo test run.
- Dùng seed cố định cho test cần tái lập; lưu seed khi random.
- Kiểm tra timezone, locale, encoding và clock assumption.
- Làm sạch dữ liệu theo owner và có thể chạy cleanup nhiều lần an toàn.

### 10.2 Cô lập test song song

Test song song cần resource ownership rõ ràng. Dùng unique identifier có test run ID, transaction ID và namespace. Nếu một test cần singleton hoặc shared dependency, khai báo serialization/lock có phạm vi và timeout, không dựa vào thứ tự tình cờ.

Đừng dùng chung một account hoặc record có trạng thái thay đổi giữa nhiều test nếu không có cơ chế reset đáng tin cậy. Snapshot/fixture có thể giúp tạo trạng thái đầu vào nhất quán, nhưng cần xác minh version và schema.

### 10.3 Cleanup an toàn

Cleanup phải chạy cả khi test fail hoặc bị cancel. Tuy nhiên, cleanup không được xóa resource ngoài quyền sở hữu của test. Dùng tag/label theo run ID và xác minh resource owner trước khi xóa. Với message queue hoặc database, cleanup cần biết transaction nào đã commit và công việc nào còn in-flight.

## 11. Sửa vấn đề do công cụ

### 11.1 Load generator

- Kiểm tra actual arrival rate và generator resource.
- Tách thời gian queue ở generator khỏi response latency của service.
- Dùng histogram và percentile đúng cách, tránh chỉ lấy trung bình.
- Kiểm tra connection reuse, ephemeral port và socket state.
- Đảm bảo generator không tự giảm tải khi service chậm nếu mục tiêu là open workload.
- Pin tool version và lưu cấu hình phát tải.

### 11.2 Browser automation

- Dùng locator semantic/test ID ổn định.
- Chờ trạng thái element và business outcome.
- Thu screenshot, DOM và console/network log khi fail.
- Tắt animation hoặc đồng bộ với animation state khi không kiểm tra chuyển động.
- Cô lập browser profile, download directory và session.
- Ghi browser/driver version và viewport.

### 11.3 Container/test orchestration

- Chờ health/readiness thực, không chỉ process start.
- Dùng port mapping động và lấy port thực từ runtime.
- Ghi container logs, exit code và image digest.
- Đặt timeout cho startup và teardown.
- Không để cleanup của một job xóa container/network của job khác.

## 12. Retry, quarantine và quản lý flaky test

### 12.1 Retry có thể giúp chẩn đoán nhưng không chứng minh pass

Retry có thể dùng để thu thập thêm bằng chứng hoặc giảm gián đoạn pipeline trong khi điều tra. Nhưng nếu test fail lần đầu rồi pass ở lần retry, kết quả nên được ghi là flaky/retried, không phải pass sạch.

Không dùng retry nhiều lần để che giấu intermittent product defect. Với test kiểm tra data loss, duplicate payment, failover hoặc RTO/RPO, một lần fail có thể là bằng chứng quan trọng và cần được giữ lại.

### 12.2 Quarantine có kiểm soát

Nếu cần quarantine để bảo vệ pipeline, phải có:

- Lý do và bằng chứng flakiness.
- Owner chịu trách nhiệm điều tra.
- Ticket hoặc action item và thời hạn xem xét.
- Mức độ rủi ro của hành vi mà test đang bảo vệ.
- Cách chạy test ngoài pipeline chính trong thời gian quarantine.
- Điều kiện đưa test trở lại.

Không quarantine test quan trọng về correctness/data loss mà không có biện pháp kiểm soát thay thế. Quarantine không được biến thành trạng thái vĩnh viễn không owner.

### 12.3 Tiêu chí đưa test trở lại

Trước khi bỏ quarantine:

1. Nguyên nhân đã được xác định hoặc rủi ro còn lại được chấp nhận có owner.
2. Test đã được sửa hoặc môi trường/công cụ đã được ổn định.
3. Chạy lặp đủ số lần và trong mức parallelism thực tế.
4. Có bằng chứng không che giấu lỗi sản phẩm.
5. Test chạy trong suite chính và kết quả được theo dõi sau khi đưa lại.

## 13. Ví dụ: test failover database lúc có lúc không

Một reliability test gửi transaction, kích hoạt failover database rồi chờ API đọc lại transaction. Test dùng `Thread.sleep(2_000)` trước assertion. Trên máy cá nhân, test thường pass; trên CI, đôi khi query trả về dữ liệu cũ.

Điều tra cho thấy:

- Primary đã commit transaction và trả acknowledgment.
- Sau failover, replica mới được promote nhưng một số read vẫn được route qua endpoint replica khác.
- Test chỉ kiểm tra record tồn tại mà không kiểm tra version/commit position.
- CI runner có latency mạng cao hơn, làm cửa sổ replication lag kéo dài.

Không thể kết luận chỉ là test timing. Cần xem contract: nếu API phải bảo đảm read-after-write sau acknowledgment, việc trả dữ liệu cũ là lỗi sản phẩm. Nếu API cho phép eventual consistency, test phải xác định watermark và giới hạn hội tụ theo SLO.

Một phiên bản test tốt hơn:

1. Ghi transaction ID, idempotency key và commit position.
2. Xác minh failover đã chuyển writer và fencing đúng.
3. Poll API hoặc nguồn có thẩm quyền theo transaction ID/version.
4. Dùng timeout theo recovery objective và operation timeout ngắn.
5. Ghi last observed version, route/region và replication lag khi timeout.
6. Đối chiếu ledger để phát hiện missing, duplicate hoặc unknown transaction.
7. Chạy lặp ở nhiều runner và tải khác nhau để xác định ảnh hưởng môi trường.

Nếu test vẫn phát hiện read-after-write violation ngoài contract, giữ nó như một product defect, không quarantine chỉ vì tỷ lệ fail thấp.

## 14. Ví dụ: test UI flaky do công cụ và animation

Một browser test click nút “Submit” rồi sleep 1 giây và kiểm tra thông báo thành công. Trên máy nhanh test pass; trên runner chậm, animation và request API chưa hoàn tất nên assertion fail.

Hướng sửa:

- Dùng locator theo role/name hoặc test ID.
- Chờ nút enabled trước click.
- Chờ response API hoặc trạng thái đơn hàng cụ thể.
- Chờ success message visible với timeout hữu hạn.
- Thu screenshot, DOM và network trace khi timeout.
- Cô lập browser profile và dữ liệu test.

Nếu API trả lỗi thật hoặc đơn hàng không được tạo, test phải fail. Không dùng retry click hoặc sleep dài để che giấu lỗi backend.

## 15. Liên hệ flakiness với SLI/SLO và reliability engineering

Test flaky làm giảm độ tin cậy của tín hiệu kiểm thử. Khi đội ngũ thường xuyên thấy false alarm, họ có thể bỏ qua cảnh báo thật hoặc tăng retry/quarantine quá mức. Điều đó làm giảm khả năng phát hiện regression trước production.

Nên theo dõi chất lượng test suite như một hệ thống riêng:

- Flake rate theo test, suite, runner và release.
- First-attempt pass rate và retry pass rate.
- Median/p95 duration và timeout count.
- Tỷ lệ test bị quarantine và tuổi quarantine.
- Tỷ lệ test có artifact đầy đủ khi fail.
- Tỷ lệ flaky được xác định nguyên nhân và đóng action item.
- Tỷ lệ lỗi sản phẩm bị phát hiện bởi reliability scenario.

Không đặt mục tiêu flake rate bằng zero bằng cách xóa test khó hoặc nới threshold. Hãy phân biệt test instability với intermittent system behavior và ưu tiên test theo criticality.

Đối với SLI/SLO của dịch vụ, test phải giữ đúng measurement contract. Một test flake do polling sai không được tính thành lỗi availability của sản phẩm; nhưng một lỗi dữ liệu hoặc timeout thật cần được ghi nhận. Ghi rõ test harness failure và service-under-test failure trong report.

## 16. Checklist trước khi kết luận test đã ổn định

- [ ] Test có mục tiêu và assertion theo contract/SLO rõ ràng.
- [ ] Đã phân biệt test flakiness với intermittent product defect.
- [ ] Không dùng sleep cố định thay cho đồng bộ theo trạng thái bất đồng bộ.
- [ ] Polling có timeout hữu hạn, operation timeout và deadline tổng.
- [ ] Condition polling không tạo side effect và chỉ bỏ qua exception transient đã biết.
- [ ] Timestamp, clock, timezone và TTL được xử lý đúng.
- [ ] Runner resource, dependency, image và tool version được ghi lại.
- [ ] Test data, port, schema, queue và browser session được cô lập.
- [ ] Load generator actual rate và resource được xác minh.
- [ ] Artifact của lần fail có seed, version, log, trace và trạng thái môi trường.
- [ ] Chạy lặp có kiểm soát và báo count, sample size, tỷ lệ cùng giới hạn.
- [ ] Retry/quarantine có owner, thời hạn và điều kiện đưa lại.
- [ ] Test được chạy lại ở suite và mức parallelism thực tế.
- [ ] Không che giấu lỗi correctness, data loss, duplicate hoặc vi phạm SLO.

## Kết luận

Flaky test có thể bắt nguồn từ timing, môi trường, dữ liệu dùng chung, tài nguyên runner hoặc công cụ, nhưng cũng có thể là biểu hiện của lỗi concurrency và reliability thật trong sản phẩm. Hãy bảo toàn bằng chứng của lần fail, phân loại theo pattern, chạy lặp có kiểm soát và kiểm tra contract trước khi gọi đó là false positive. Đồng bộ theo điều kiện với timeout hữu hạn, cô lập trạng thái, pin môi trường, kiểm tra generator và quản lý retry/quarantine minh bạch sẽ làm tín hiệu kiểm thử đáng tin hơn mà không che giấu regression.
