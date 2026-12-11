# Giữ khả năng chạy lặp lại cùng một đầu vào

Một test đáng tin cậy cần cho kết quả ổn định khi được chạy lại với cùng đầu vào và cùng điều kiện đã định nghĩa. Nếu cùng một commit, dữ liệu, cấu hình và môi trường nhưng test lúc PASS, lúc FAIL, nhóm khó biết thay đổi code có thực sự gây lỗi hay kết quả chỉ bị ảnh hưởng bởi thời gian, dữ liệu dùng chung, thứ tự thực thi hoặc trạng thái bên ngoài.

Tính xác định (determinism) mô tả việc một phép thực thi cho cùng kết quả khi các đầu vào và điều kiện liên quan được giữ cố định. Khả năng chạy lặp lại (repeatability) mô tả việc thực hiện lại một test trong cùng phạm vi điều kiện và nhận được kết quả nhất quán. Khả năng tái lập (reproducibility) thường đòi hỏi một nhóm khác hoặc môi trường khác có thể tái tạo kết quả từ cùng mã nguồn, dữ liệu, cấu hình và hướng dẫn. Các nhóm có thể dùng thuật ngữ hơi khác nhau; điều quan trọng là nêu rõ điều kiện nào được giữ cố định và mức bằng chứng cần đạt.

Bài này trình bày cách nhận diện nguồn gây nondeterminism, kiểm soát clock, random, thứ tự, concurrency, dữ liệu và môi trường; cô lập test; tạo seed có thể phát lại; và lưu bằng chứng để một lần chạy có thể được điều tra hoặc tái tạo.

## 1. Tính xác định, repeatability và reproducibility

Ba khái niệm liên quan nhưng trả lời những câu hỏi khác nhau:

| Khái niệm | Câu hỏi | Điều kiện thường được giữ |
|---|---|---|
| Determinism | Cùng đầu vào và trạng thái có cho cùng kết quả không? | Đầu vào, trạng thái, thuật toán và điều kiện liên quan |
| Repeatability | Chạy lại test trong cùng điều kiện có cho kết quả nhất quán không? | Cùng máy/worker, build, dữ liệu và cấu hình |
| Reproducibility | Người khác hoặc môi trường khác có tái tạo được kết quả không? | Cùng source, dependency, dữ liệu, cấu hình và quy trình đã ghi |

Một test deterministic vẫn có thể không reproducible nếu không ghi lại dependency version hoặc môi trường. Một test có thể repeatable trên máy developer nhưng thất bại trên CI vì timezone, locale, filesystem hoặc concurrency khác nhau.

Mục tiêu thực tế là tạo test có đầu vào được kiểm soát, hạn chế phụ thuộc ẩn và lưu đủ thông tin để tái tạo lần chạy. Không phải mọi hệ thống phân tán đều có thể tạo kết quả giống hệt ở mọi khía cạnh; khi đó cần xác định phần nào phải deterministic và phần nào được đánh giá bằng invariant, khoảng giá trị hoặc tiêu chí thống kê.

## 2. Đầu vào của một lần chạy test gồm những gì?

Không chỉ tham số của test method mới là đầu vào. Kết quả còn phụ thuộc vào trạng thái và điều kiện môi trường.

Một test run có thể phụ thuộc vào:

- Source code, commit và build artifact.
- Phiên bản JDK, runtime, compiler và test framework.
- Dependency và plugin version.
- Test data, fixture, seed và database state.
- Environment variables, system properties và feature flags.
- Clock, timezone, locale và encoding.
- Random seed và thuật toán sinh dữ liệu.
- Thứ tự test, thứ tự collection và lịch thực thi thread.
- Network response, service availability và latency.
- Filesystem, working directory và quyền truy cập.
- CPU, memory, thread scheduling và giới hạn tài nguyên.
- Browser, operating system, container image và architecture.

Nếu một yếu tố có thể làm thay đổi kết quả mà test không khai báo hoặc không kiểm soát, đó là một phụ thuộc ẩn. Phụ thuộc ẩn là nguồn phổ biến của flaky test và lỗi khó tái hiện.

## 3. Nhận diện dấu hiệu test không deterministic

Các dấu hiệu thường gặp:

- Cùng commit, test lúc PASS lúc FAIL mà không có thay đổi code.
- Chạy riêng test thì PASS, chạy cả suite thì FAIL.
- Chạy lại ngay lập tức thì lỗi biến mất.
- Test chỉ fail trên CI hoặc một loại worker.
- Kết quả phụ thuộc vào giờ trong ngày, ngày trong tháng hoặc timezone.
- Test phụ thuộc thứ tự chạy trước đó.
- Chạy song song mới gặp lỗi.
- Dữ liệu trùng lặp hoặc ID thay đổi làm assertion thất bại.
- Test dùng sleep cố định và đôi khi timeout.
- Test gọi API ngoài hoặc database dùng chung.
- Assertion so sánh collection không có thứ tự ổn định.
- Lỗi xuất hiện sau một số lần chạy do state tích lũy.

Không phải mọi failure ngẫu nhiên đều do test. Một defect thực tế trong hệ thống cạnh tranh hoặc phụ thuộc bên ngoài cũng có thể chỉ xuất hiện ở một số lần chạy. Cần giữ lại seed, môi trường, event và log để phân biệt test không ổn định với defect sản phẩm.

## 4. Lập danh sách nguồn nondeterminism

Có thể bắt đầu bằng bảng kiểm kê sau:

| Nguồn biến thiên | Ví dụ | Cách kiểm soát |
|---|---|---|
| Thời gian | now(), ngày hết hạn, timeout | Inject clock, fixed clock |
| Random | UUID, số ngẫu nhiên, dữ liệu fuzz | Seed tường minh, lưu seed |
| Thứ tự | Hash map, query không ORDER BY | Sắp xếp theo khóa ổn định |
| Concurrency | Race condition, shared mutable state | Isolation, synchronization |
| Async | Chờ bằng sleep, callback đến trễ | Await condition với deadline |
| External service | Response, latency, rate limit | Stub có contract hoặc sandbox có kiểm soát |
| Database | Dữ liệu còn từ run trước | Fixture riêng, rollback hoặc cleanup |
| Environment | Locale, timezone, env var | Pin cấu hình và ghi manifest |
| Filesystem | Path, thứ tự file, line ending | Temp directory riêng, normalize |
| Resource | CPU, memory, thread pool | Giới hạn rõ và theo dõi saturation |

Không cần cố định mọi thứ một cách máy móc. Hãy xác định yếu tố nào ảnh hưởng kết quả của test, sau đó đưa yếu tố đó thành input rõ ràng hoặc cô lập khỏi test.

## 5. Kiểm soát thời gian bằng Clock injection

Một test dùng trực tiếp thời gian hệ thống thường thay đổi theo lúc chạy:

~~~java
public boolean isExpired(Instant expiresAt) {
    return Instant.now().isAfter(expiresAt);
}
~~~

Test có thể pass hoặc fail tùy thời điểm thực thi, đặc biệt khi dữ liệu fixture nằm sát ranh giới hết hạn.

Giải pháp là đưa Clock vào thành dependency:

~~~java
public final class ExpiryService {
    private final Clock clock;

    public ExpiryService(Clock clock) {
        this.clock = clock;
    }

    public boolean isExpired(Instant expiresAt) {
        return clock.instant().isAfter(expiresAt);
    }
}
~~~

Test sử dụng fixed clock:

~~~java
@Test
void marksResourceExpiredAtExpectedInstant() {
    Instant now = Instant.parse("2026-12-11T04:00:00Z");
    Clock fixedClock = Clock.fixed(now, ZoneOffset.UTC);

    ExpiryService service = new ExpiryService(fixedClock);

    assertTrue(service.isExpired(
        Instant.parse("2026-12-11T03:59:59Z")
    ));
}
~~~

Test có thể xác định rõ thời điểm và kiểm tra chính xác boundary. Với logic cần thời gian tiến lên, dùng clock giả có thể điều khiển thay vì chờ đồng hồ thật.

Tránh thay đổi clock toàn cục cho toàn bộ process nếu test chạy song song. Dependency clock riêng cho từng test an toàn hơn.

## 6. Kiểm tra boundary của thời gian

Các lỗi thời gian thường nằm ở biên:

- Thời điểm bằng chính hạn hết hạn.
- Chuyển ngày lúc nửa đêm.
- Cuối tháng, cuối năm và năm nhuận.
- Chuyển daylight saving time.
- Timestamp có hoặc không có timezone.
- Độ chính xác millisecond, microsecond hoặc nanosecond.
- Clock skew giữa service.
- Thời gian lưu trong database và thời gian của JVM.

Định nghĩa rõ phép so sánh là isBefore, isAfter hay bao gồm boundary. Ví dụ, “hết hạn tại hoặc sau thời điểm expiresAt” khác với “chỉ hết hạn sau thời điểm expiresAt”.

Dùng Instant cho mốc thời gian tuyệt đối và ZoneId khi quy tắc nghiệp vụ gắn với múi giờ địa phương. Không dựa vào timezone mặc định của máy chạy test.

## 7. Kiểm soát random bằng seed tường minh

Random giúp tạo nhiều dữ liệu và khám phá edge case, nhưng không lưu seed sẽ khiến failure khó phát lại.

Ví dụ dùng seed xác định:

~~~java
long seed = 4815162342L;
Random random = new Random(seed);

int quantity = random.nextInt(100);
String suffix = Integer.toString(random.nextInt(1_000_000));
~~~

Với cùng thuật toán và seed, chuỗi số sinh ra có thể được tái tạo. Khi test fail, ghi seed vào output hoặc test report.

Không dùng new Random() không seed trong test nếu cần phát lại chính xác. Cũng cần lưu phiên bản thuật toán hoặc thư viện sinh dữ liệu nếu việc tái tạo phụ thuộc vào implementation cụ thể.

Với UUID ngẫu nhiên, có thể inject ID generator hoặc dùng ID cố định trong test. Không dựa vào giá trị UUID cụ thể nếu mục tiêu chỉ là xác minh cấu trúc hoặc uniqueness.

## 8. Property-based testing và replay seed

Property-based testing tạo nhiều đầu vào để kiểm tra một thuộc tính tổng quát thay vì chỉ một ví dụ. Ví dụ, với mọi danh sách số, hàm sort phải tạo danh sách không giảm và giữ nguyên phần tử.

Cần ghi lại:

- Seed của generator.
- Số lượng case hoặc iteration.
- Kích thước dữ liệu.
- Shrinking path hoặc minimized counterexample nếu framework cung cấp.
- Phiên bản framework và generator.
- Các tham số cấu hình.

Khi failure xảy ra, chạy lại bằng seed đã ghi. Nếu framework có shrinking, lưu counterexample cuối cùng vì nó thường dễ đọc và tái tạo hơn toàn bộ chuỗi random.

Seed giúp tái tạo chuỗi sinh dữ liệu, nhưng không kiểm soát được nondeterminism khác như thời gian thật, network, thread scheduling hoặc shared database. Replay cần cùng những điều kiện liên quan khác.

## 9. Không phụ thuộc thứ tự collection

Một số collection không cam kết thứ tự iteration. Query database cũng không bảo đảm thứ tự nếu không có ORDER BY.

Assertion như sau có thể flaky:

~~~java
assertEquals(List.of("alpha", "beta", "gamma"),
             new ArrayList<>(resultSet));
~~~

Nếu thứ tự không phải một phần của contract, so sánh theo tập hợp:

~~~java
assertEquals(
    Set.of("alpha", "beta", "gamma"),
    new HashSet<>(resultSet)
);
~~~

Nếu thứ tự là yêu cầu nghiệp vụ, hãy xác định thứ tự rõ trong code hoặc query:

~~~sql
SELECT id, created_at
FROM orders
WHERE run_id = :run_id
ORDER BY created_at ASC, id ASC;
~~~

Dùng thêm khóa phụ duy nhất để kết quả ổn định khi nhiều bản ghi có cùng created_at. Không chỉ dựa vào thứ tự insertion hoặc thứ tự tình cờ của database engine.

## 10. Cô lập test data và shared state

Test có thể phụ thuộc vào dữ liệu do test trước tạo ra hoặc xóa. Khi suite chạy theo thứ tự khác, kết quả thay đổi.

Các biện pháp:

- Mỗi test hoặc test run có namespace/tenant riêng.
- Tạo fixture rõ ràng trước khi test.
- Không dựa vào dữ liệu còn sót từ lần chạy trước.
- Dùng transaction rollback khi toàn bộ thao tác nằm trong cùng database transaction.
- Dùng cleanup theo Run ID và quan hệ khóa ngoại khi rollback không phù hợp.
- Tránh ID cố định trong database dùng chung.
- Không để test tự sửa reference data chung.
- Reset cache hoặc stateful dependency khi cần.
- Ghi rõ resource nào được chia sẻ và resource nào thuộc riêng test.

Một test độc lập phải có thể chạy riêng, chạy cùng suite hoặc chạy sau test khác mà vẫn đáp ứng cùng acceptance criteria.

## 11. Transaction rollback không phải giải pháp cho mọi test

Transaction rollback rất hữu ích với test database nếu mọi thay đổi đều diễn ra trong cùng connection/transaction. Tuy nhiên, nó không tự rollback:

- Transaction mở trên connection khác.
- Message đã publish ra broker.
- Email hoặc webhook đã gửi.
- File đã ghi vào object storage.
- Side effect ở service ngoài.
- Background worker xử lý sau khi test transaction kết thúc.

Với các trường hợp này, dùng namespace riêng, fake dependency, outbox test harness hoặc cleanup có ownership. Không giả định test kết thúc là mọi side effect đã biến mất.

Khi dùng transaction-scoped fixture, bảo đảm code ứng dụng và test cùng tham gia transaction theo cách framework hỗ trợ. Nếu service mở connection độc lập, transaction của test có thể không bao phủ thao tác đó.

## 12. Kiểm soát test chạy song song

Parallel execution làm tăng tốc nhưng có thể phơi bày shared state và race condition.

Nguồn xung đột thường gặp:

- Hai test dùng cùng username hoặc business key.
- Hai test xóa cùng một fixture.
- Static mutable variable dùng chung.
- Cùng ghi một file.
- Cùng sửa system property hoặc default timezone.
- Cùng dùng một queue/topic hoặc database schema.
- Một test thay đổi dữ liệu trong khi test khác đang đọc.

Cách xử lý:

- Dùng dữ liệu và namespace riêng theo test/run.
- Dùng temp directory riêng.
- Tránh mutable static state.
- Khôi phục system property trong finally.
- Dùng lock khi tài nguyên bắt buộc phải chia sẻ.
- Xác định test nào không an toàn để chạy song song.
- Kiểm tra cả parallel mode và serial mode.

Không tắt parallel cho toàn bộ suite chỉ để che lỗi. Nếu một test thật sự cần tài nguyên độc quyền, khai báo rõ resource lock hoặc nhóm chạy riêng và ghi lý do.

## 13. Đồng bộ bất đồng bộ bằng condition thay vì sleep

Test dùng sleep cố định thường có hai vấn đề: chờ lâu không cần thiết khi tác vụ hoàn thành sớm, và vẫn không đủ lâu khi CI chậm.

Ví dụ dễ flaky:

~~~java
startBackgroundJob();
Thread.sleep(1000);
assertTrue(job.isCompleted());
~~~

Thay vào đó, chờ điều kiện với deadline:

~~~java
await()
    .atMost(Duration.ofSeconds(10))
    .pollInterval(Duration.ofMillis(100))
    .until(job::isCompleted);
~~~

Đây là ví dụ theo phong cách Awaitility. Có thể dùng cơ chế tương đương của framework hiện tại. Deadline phải phản ánh SLA test; khi hết thời gian, report cần ghi trạng thái cuối, số lần poll và thông tin job.

Không chờ bằng vòng lặp bận (busy loop) hoặc polling quá dày làm tăng tải. Đồng bộ bằng latch, future, event hoặc condition khi có thể; dùng polling có deadline khi không có tín hiệu đồng bộ trực tiếp.

## 14. Kiểm soát concurrency trong test

Test concurrency cần kiểm tra hành vi cạnh tranh, nhưng không nên phụ thuộc vào một lịch thread tình cờ.

Dùng CountDownLatch, CyclicBarrier, Phaser hoặc công cụ tương đương để điều khiển điểm bắt đầu và điểm đồng bộ.

Ví dụ:

~~~java
CountDownLatch ready = new CountDownLatch(2);
CountDownLatch start = new CountDownLatch(1);
ExecutorService pool = Executors.newFixedThreadPool(2);

try {
    Future<?> first = pool.submit(() -> {
        ready.countDown();
        start.await();
        performConcurrentOperation();
        return null;
    });
    Future<?> second = pool.submit(() -> {
        ready.countDown();
        start.await();
        performConcurrentOperation();
        return null;
    });

    boolean bothReady = ready.await(5, TimeUnit.SECONDS);
    start.countDown();
    assertTrue(bothReady, "Workers did not reach the barrier");

    first.get(5, TimeUnit.SECONDS);
    second.get(5, TimeUnit.SECONDS);
} finally {
    start.countDown();
    pool.shutdownNow();
    assertTrue(pool.awaitTermination(5, TimeUnit.SECONDS));
}
~~~

Ví dụ này đồng bộ hai worker trước khi cùng thực hiện thao tác. §Future.get§ giúp đưa exception từ worker về test thread; §finally§ giải phóng barrier và dọn executor ngay cả khi assertion hoặc một worker thất bại. Trong test thực tế, chọn deadline phù hợp và bảo đảm thao tác cleanup không che mất exception gốc.

Một test concurrency tốt xác định invariant cần giữ, ví dụ chỉ một giao dịch được tạo hoặc tổng số cập nhật không mất dữ liệu. Nó không nên yêu cầu thread A luôn chạy trước thread B trừ khi thứ tự đó là điều đang được kiểm tra.

## 15. Kiểm soát external dependency

Dịch vụ ngoài có thể thay đổi response, dữ liệu, quota và độ trễ. Để test logic ổn định:

- Dùng stub/mock có response được version hóa.
- Kiểm tra stub với contract hoặc schema.
- Không gọi production endpoint trong unit test.
- Dùng sandbox cho một số integration test có mục tiêu.
- Ghi endpoint environment và provider version.
- Tạo dữ liệu thử nghiệm riêng.
- Kiểm soát retry và timeout.
- Không dùng một API công cộng không có SLA làm dependency của test bắt buộc.

Test với mock chỉ xác nhận consumer xử lý phản hồi giả lập. Với luồng quan trọng, bổ sung contract verification hoặc integration test để kiểm tra tương thích với provider.

Không giả lập mọi thứ trong test end-to-end. Chọn dependency thật ở ranh giới cần xác minh và giả lập phần không thuộc phạm vi test.

## 16. Pin môi trường và dependency

Một test có thể chạy khác nhau giữa máy developer và CI vì phiên bản runtime hoặc dependency khác nhau.

Cần ghi và kiểm soát:

- JDK/runtime version.
- Build tool và plugin version.
- Dependency lock hoặc version catalog.
- Container image digest.
- Database và broker version.
- Browser và driver version.
- Operating system/architecture nếu ảnh hưởng kết quả.
- Locale, timezone và charset.
- Environment variables và feature flags không chứa secret.

Ưu tiên version cố định hoặc lockfile thay cho version range không kiểm soát. Với container, tag có thể bị thay đổi; digest giúp định danh chính xác image. Không đưa secret vào manifest; chỉ ghi tên biến hoặc fingerprint an toàn.

## 17. Chuẩn hóa locale, timezone và encoding

Các test xử lý văn bản, ngày tháng và số có thể phụ thuộc thiết lập mặc định của máy.

Ví dụ:

- Số thập phân dùng dấu chấm hoặc dấu phẩy.
- Ngày 03/04/2026 có thể được hiểu là 3 tháng 4 hoặc 4 tháng 3.
- Sort text phụ thuộc collation.
- Unicode normalization làm hai chuỗi nhìn giống nhau nhưng khác byte.
- File dùng CRLF hoặc LF.
- Charset mặc định khác UTF-8.

Trong test, đặt locale và timezone tường minh. Dùng format có quy ước rõ như ISO-8601 cho timestamp và UTF-8 cho file. Khi test quy tắc locale, truyền locale cụ thể thay vì dựa vào cấu hình hệ điều hành.

Không thay đổi default locale/timezone toàn cục trong test song song nếu các test khác có thể bị ảnh hưởng. Ưu tiên truyền cấu hình vào thành phần cần kiểm tra.

## 18. Làm test hermetic

Hermetic test là test có các dependency cần thiết được kiểm soát và không phụ thuộc vào trạng thái ngoài không khai báo. Mục tiêu là khi input không đổi, test có thể chạy ổn định và không cần một dịch vụ bên ngoài không liên quan.

Một test gần hermetic có thể:

- Dùng fixture nằm trong repository hoặc artifact được version hóa.
- Dùng database/container được tạo riêng.
- Dùng fake clock và seeded random.
- Dùng local server hoặc stub cho dependency.
- Không truy cập Internet.
- Dùng temp directory và cleanup.
- Không dựa vào file hoặc process tồn tại trên máy.
- Khai báo cấu hình cần thiết ngay trong test setup.

Hermetic không có nghĩa là chỉ test mock. Integration test có thể dùng container thật nhưng được tạo từ image đã pin và dữ liệu được kiểm soát. Một số test cần sandbox hoặc môi trường thật; hãy phân loại chúng thành suite riêng và lưu điều kiện vận hành.

## 19. Tránh phụ thuộc vào test order

Test suite không nên yêu cầu test A chạy trước test B để chuẩn bị state ngầm. Nếu thứ tự là một phần của scenario, hãy biểu diễn nó trong cùng một test hoặc fixture được quản lý rõ ràng.

Dấu hiệu phụ thuộc thứ tự:

- Chạy class riêng thì pass, chạy suite thì fail.
- Test fail chỉ khi đứng sau một test cụ thể.
- Chạy lại sau khi suite kết thúc thì pass.
- Có static cache hoặc singleton giữ state.
- Dữ liệu test trước không được cleanup.
- Test dùng ID hoặc port cố định.

Cách tìm:

1. Chạy test fail độc lập.
2. Chạy test class hoặc package liên quan.
3. Chạy suite theo thứ tự ban đầu.
4. Thử thứ tự ngược hoặc shuffle nếu framework hỗ trợ.
5. Ghi lại seed/thứ tự và tìm test gây rò state.
6. Kiểm tra setup/teardown và tài nguyên dùng chung.

Sửa nguyên nhân bằng cách cô lập fixture và state. Đừng chỉ khóa thứ tự test để che phụ thuộc ẩn, trừ khi thứ tự là yêu cầu rõ của một workflow test.

## 20. Seed và dữ liệu test phải có thể truy vết

Mỗi lần chạy có thể ghi một manifest:

~~~yaml
test_run:
  run_id: RUN-2026-042
  commit: 4a81d9c
  runtime: "JDK 21.0.x"
  build_tool: "Gradle 8.x"
  timezone: UTC
  locale: en-US
  random_seed: 4815162342
  dataset_version: orders-fixture-v7
  database_image: postgres@sha256:example-digest
  parallelism: 4
~~~

Đây là cấu trúc minh họa; dùng version và digest thực tế. Không ghi credential, token hoặc dữ liệu cá nhân. Có thể ghi tên profile, version và reference ID thay vì giá trị nhạy cảm.

Manifest cần được liên kết với test report, log và artifact. Khi test fail, nhóm có thể lấy cùng commit, seed, dataset và dependency version để chạy lại.

## 21. Test retry không thay thế tính xác định

Retry có thể giúp phát hiện lỗi không ổn định, nhưng nếu chỉ lấy kết quả cuối cùng thì có thể che defect.

Ví dụ, một test fail lần đầu và pass lần retry. Báo cáo chỉ ghi PASS sẽ làm mất thông tin rằng lần chạy đầu đã thất bại.

Nếu dùng retry:

- Lưu kết quả từng attempt.
- Ghi seed, environment và thời gian mỗi attempt.
- Phân biệt retry do infrastructure với retry do assertion fail.
- Đặt giới hạn retry rõ ràng.
- Không đổi input giữa các attempt trừ khi đó là mục tiêu test.
- Theo dõi tỷ lệ flaky và tạo defect khi vượt ngưỡng.
- Không dùng retry để biến test không ổn định thành test đáng tin cậy.

Một test chỉ PASS sau retry vẫn cần điều tra. Retry là công cụ chẩn đoán hoặc giảm gián đoạn tạm thời, không phải cách sửa nguyên nhân nondeterminism.

## 22. Phân biệt flaky test với defect cạnh tranh thực tế

Flaky test là test có kết quả không ổn định trong điều kiện được cho là tương đương. Tuy nhiên, một lỗi concurrency thật có thể cũng chỉ xuất hiện thỉnh thoảng.

Cần kiểm tra:

- Có race condition trong sản phẩm không?
- Test có shared state hoặc fixture dùng chung không?
- Dependency có thay đổi response hoặc dữ liệu không?
- Thời gian chờ có quá ngắn không?
- Có request hoặc event đến sai thứ tự không?
- Có tài nguyên bị giới hạn trên CI không?
- Lỗi có tái hiện khi chạy với seed hoặc schedule khác không?

Nếu lỗi là race condition trong code sản phẩm, không được phân loại thành flaky test chỉ vì khó tái hiện. Giữ log, trace và concurrency evidence để điều tra.

## 23. Kiểm tra tính độc lập của test

Một bộ test tốt cần đáp ứng các phép kiểm tra:

- Chạy riêng từng test.
- Chạy toàn bộ class.
- Chạy toàn bộ suite.
- Chạy với parallelism khác nhau.
- Chạy lặp nhiều lần trong cùng build.
- Chạy trên worker sạch.
- Chạy với cùng manifest và seed.
- Chạy trên môi trường được hỗ trợ khác nếu mục tiêu là reproducibility.

Kết quả không nhất thiết giống byte-for-byte nếu output có timestamp hoặc ID ngẫu nhiên được cho phép. Khi đó cần chuẩn hóa output hoặc so sánh invariant đã định nghĩa. Không bỏ qua khác biệt có ý nghĩa nghiệp vụ.

## 24. Ví dụ quy trình điều tra test flaky

Giả sử OrderExpiryTest thỉnh thoảng fail trên CI:

~~~text
Expected: EXPIRED
Actual:   ACTIVE
~~~

Quy trình:

1. Lưu commit, Run ID, worker, timezone và timestamp.
2. Kiểm tra test dùng Instant.now() trực tiếp hay không.
3. Kiểm tra fixture expiresAt có sát thời điểm chạy không.
4. Chạy lại với fixed clock.
5. Chạy test độc lập và trong suite.
6. Kiểm tra parallel execution và shared database row.
7. Ghi lại test order và random seed nếu có.
8. Thêm regression test cho boundary đã xác định.
9. Chạy lại suite với cùng điều kiện và worker sạch.

Nếu fixed clock làm test ổn định, nguyên nhân có thể là phụ thuộc thời gian. Nếu chỉ fail khi parallel, điều tra shared state hoặc race. Nếu vẫn fail trên một worker với cùng manifest, kiểm tra runtime, filesystem, resource pressure và dữ liệu ngoài.

## 25. Checklist giữ khả năng chạy lặp lại

~~~markdown
# Deterministic and repeatable test checklist

## Inputs and environment
- [ ] Commit và build artifact được định danh
- [ ] Runtime, dependency và plugin version được pin
- [ ] Dataset và fixture có version
- [ ] Environment variables và feature flags được ghi
- [ ] Locale, timezone và encoding được đặt rõ
- [ ] Container/image version hoặc digest được ghi

## Sources of nondeterminism
- [ ] Clock được inject hoặc kiểm soát
- [ ] Random seed được khai báo và lưu
- [ ] ID generation có thể kiểm soát khi cần
- [ ] Collection/query order được xác định
- [ ] External dependencies được kiểm soát
- [ ] Async test chờ condition với deadline
- [ ] Concurrency và shared state được kiểm tra

## Isolation
- [ ] Mỗi test có fixture và namespace riêng
- [ ] Không dựa vào test chạy trước
- [ ] Cleanup/rollback bao phủ đúng side effect
- [ ] Temp file, port, queue và database không xung đột
- [ ] Parallel mode không làm lộ shared state

## Evidence and replay
- [ ] Run ID, seed và environment manifest được lưu
- [ ] Attempt history được giữ nếu có retry
- [ ] Failure log/trace liên kết với test case
- [ ] Có thể phát lại cùng seed và dataset
- [ ] CI có phép chạy lặp và worker sạch phù hợp
~~~

Checklist cần điều chỉnh theo loại test: unit, integration, browser, load hoặc distributed workflow có nguồn biến thiên khác nhau.

## 26. Tích hợp kiểm tra repeatability vào CI/CD

Có thể xây dựng các lớp kiểm tra:

- Unit test chạy thường xuyên với fixed clock, seeded random và fixture riêng.
- Một nhóm test quan trọng chạy lặp nhiều lần để phát hiện nondeterminism.
- Test suite chạy cả serial và parallel ở lịch phù hợp.
- Integration test dùng dependency được pin hoặc container riêng.
- Nightly suite chạy trên worker sạch để kiểm tra reproducibility.
- Property-based test lưu seed và counterexample.
- Test report lưu manifest, attempt history và environment fingerprint.

Không cần chạy toàn bộ suite hàng chục lần ở mọi pull request. Chọn test có lịch sử flaky hoặc rủi ro concurrency để chạy lặp; suite đầy đủ có thể chạy định kỳ. Khi phát hiện test không ổn định, pipeline nên giữ log và đánh dấu rõ, không tự động xóa failure bằng retry.

Theo dõi các chỉ số:

- Tỷ lệ test pass/fail theo attempt.
- Số flaky test mới và đang mở.
- Tỷ lệ test chạy được trên worker sạch.
- Tỷ lệ test độc lập khi chạy riêng và chạy suite.
- Số failure liên quan clock, random, order, concurrency hoặc external dependency.
- Thời gian từ khi phát hiện flaky test đến khi xử lý nguyên nhân.

## 27. Nguyên tắc kết luận

Giữ khả năng chạy lặp lại bắt đầu từ việc làm rõ đầu vào và loại bỏ phụ thuộc ẩn. Clock, random, dữ liệu, thứ tự, concurrency, external service và môi trường cần được kiểm soát hoặc ghi nhận. Test phải tự chuẩn bị dữ liệu, cô lập state, đồng bộ bất đồng bộ bằng condition có deadline và lưu đủ manifest để replay.

Repeatability không chỉ là chạy lại lệnh và thấy PASS. Cần biết lần chạy có cùng commit, seed, dataset, dependency, timezone và điều kiện tài nguyên hay không. Reproducibility còn đòi hỏi người khác hoặc worker sạch có thể tái tạo kết quả từ những thông tin đã lưu.

Chuỗi truy vết nên duy trì từ **test input → environment manifest → clock/random seed → fixture/state → execution order/concurrency → test result → attempt history → replay evidence**. Khi các yếu tố này rõ ràng, nhóm có thể phân biệt lỗi sản phẩm với test không ổn định và tin cậy hơn vào kết quả regression trong CI/CD.

