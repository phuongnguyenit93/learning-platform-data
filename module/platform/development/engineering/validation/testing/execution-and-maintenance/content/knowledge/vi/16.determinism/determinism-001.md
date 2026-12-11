# Phân biệt kết quả không xác định với biến động môi trường

Một test có lúc pass, lúc fail dù không có thay đổi code thường được gọi là flaky test. Tuy nhiên, “flaky” chỉ mô tả hiện tượng kết quả không ổn định; nó chưa giải thích nguyên nhân. Có trường hợp bản thân test hoặc logic sản phẩm không xác định do race condition, random, thời gian hoặc trạng thái dùng chung. Có trường hợp test ổn định trong cùng môi trường nhưng kết quả thay đổi khi browser, database, hệ điều hành, cấu hình hoặc tải hệ thống khác nhau. Cũng có trường hợp biến động môi trường làm tăng xác suất một race condition xuất hiện.

Phân biệt được các nguyên nhân này giúp chọn đúng cách xử lý. Nếu lỗi xuất phát từ thứ tự thực thi không được kiểm soát, cần làm rõ synchronization hoặc loại bỏ shared state. Nếu lỗi chỉ xuất hiện trên một phiên bản browser hay cấu hình database, cần kiểm soát môi trường và xác minh tính tương thích. Nếu cả hai tương tác, cần tái hiện bằng thí nghiệm có kiểm soát để tìm yếu tố kích hoạt.

Mục tiêu của bài này là xây dựng cách điều tra dựa trên bằng chứng: giữ nguyên code và đầu vào, lặp lại trong cùng môi trường, thay đổi từng yếu tố môi trường, ghi nhận seed/thời gian/tài nguyên và so sánh kết quả. Không nên kết luận nguyên nhân chỉ từ một lần rerun thành công.

## 1. Hai khái niệm cần phân biệt

**Kết quả không xác định (nondeterministic result)** là kết quả có thể thay đổi giữa các lần thực thi dù các đầu vào và điều kiện được cho là giống nhau. Sự thay đổi thường đến từ yếu tố không được kiểm soát trong logic hoặc quá trình thực thi, chẳng hạn thứ tự thread, random seed, thời điểm hệ thống, thứ tự dữ liệu hoặc trạng thái dùng chung.

**Biến động môi trường (environmental variation)** là khác biệt giữa các lần chạy do điều kiện thực thi thay đổi: browser version, OS image, database engine, locale, timezone, cấu hình, tài nguyên CPU/RAM, network latency, service availability hoặc tải của runner.

Hai hiện tượng có thể cùng tồn tại. Ví dụ một test có race condition nhưng chỉ fail khi CI bị CPU contention. Race condition là điểm yếu trong test hoặc sản phẩm; tải CPU là yếu tố môi trường làm xác suất lỗi tăng lên.

| Tiêu chí | Kết quả không xác định | Biến động môi trường |
| --- | --- | --- |
| Điều thay đổi | Kết quả giữa các lần chạy với điều kiện được giữ cố định | Điều kiện chạy giữa các môi trường hoặc thời điểm |
| Nguồn thường gặp | Race, random, clock, thứ tự, shared state, async timing | OS, browser, DB version, config, network, resource quota |
| Dấu hiệu | Cùng runner/cấu hình nhưng lặp lại cho kết quả khác nhau | Kết quả tương quan với một runner, image, version hoặc cấu hình cụ thể |
| Thí nghiệm hữu ích | Lặp lại cùng test, giữ môi trường cố định, đổi seed/order có kiểm soát | Giữ code/test cố định và thay đúng một yếu tố môi trường |
| Hướng khắc phục | Làm rõ thứ tự, seed, clock, fixture, synchronization | Chuẩn hóa, pin version, sửa config hoặc xác định support matrix |

Không phải mọi lỗi chỉ xảy ra một lần đều là nondeterminism. Lỗi có thể phụ thuộc dữ liệu cụ thể, điều kiện môi trường hiếm hoặc defect luôn tồn tại nhưng chỉ được kích hoạt bởi một đầu vào. Cần ghi nhận đầu vào và điều kiện trước khi phân loại.

## 2. Tái lập và khả năng lặp lại

Hai khái niệm vận hành thường dùng:

- **Repeatability:** chạy lại cùng test trong điều kiện được kiểm soát và xem kết quả có ổn định không.
- **Reproducibility:** một người hoặc môi trường khác có thể tái tạo kết quả khi có đủ code, dữ liệu, cấu hình và hướng dẫn tương ứng.

Nhóm nên định nghĩa rõ các thuật ngữ này trong quy trình nội bộ. Điều quan trọng là biết những điều kiện nào phải giữ nguyên để phép so sánh có ý nghĩa.

Một lần chạy có thể được xem là cùng điều kiện khi tối thiểu đã kiểm soát:

- Cùng commit/build và dependency lock.
- Cùng test ID, tham số và dữ liệu ban đầu.
- Cùng browser/driver, runtime, OS/container image và database version.
- Cùng cấu hình, feature flag, locale và timezone.
- Cùng random seed hoặc ghi lại seed thực tế.
- Cùng mức parallelism hoặc ghi nhận worker/order.
- Cùng loại tài nguyên và giới hạn CPU/RAM/network quan trọng.

Nếu một trong các yếu tố trên thay đổi mà không được ghi nhận, kết luận “cùng môi trường” có thể không chính xác.

## 3. Nguồn nondeterminism bên trong test và sản phẩm

### Race condition và concurrency

Hai thread hoặc process truy cập trạng thái chung mà không có synchronization phù hợp có thể tạo kết quả khác nhau tùy thứ tự thực thi. Ví dụ hai test cùng sửa một record, hai worker cùng ghi một file hoặc một thread đọc trạng thái trước khi thread khác hoàn tất cập nhật.

Dấu hiệu thường gặp:

- Test pass khi chạy riêng nhưng fail khi chạy song song.
- Lỗi thay đổi theo số worker hoặc tải CPU.
- Stack trace và trạng thái dữ liệu khác nhau giữa các lần.
- Thêm `sleep()` làm lỗi ít xuất hiện nhưng không giải quyết triệt để.

### Random không được kiểm soát

Test hoặc sản phẩm dùng random để tạo ID, dữ liệu, thứ tự hoặc quyết định nhánh. Nếu không ghi seed, lần fail có thể không tái hiện được. Random không phải lúc nào cũng xấu; vấn đề là không thể truy lại đầu vào đã sinh.

### Thời gian và lịch hệ thống

Test dựa vào `now()`, thời gian hết hạn, lịch chạy, timezone hoặc chuyển ngày có thể fail gần ranh giới thời gian. Đồng hồ hệ thống có thể bị điều chỉnh; test cũng có thể phụ thuộc vào tốc độ scheduler.

### Thứ tự không được bảo đảm

Một số collection không đảm bảo iteration order; query SQL không có `ORDER BY` không đảm bảo thứ tự dòng; event consumer có thể xử lý song song. Test giả định một thứ tự cụ thể trong khi contract không đảm bảo thứ tự sẽ không ổn định.

### Shared state và dữ liệu tồn dư

Static field, singleton mutable, browser profile dùng chung, database record cố định hoặc file tạm trùng tên có thể khiến test ảnh hưởng lẫn nhau. Test chạy trước để lại trạng thái mà test sau vô tình sử dụng.

### Bất đồng bộ và eventual consistency

Một thao tác có thể trả về trước khi worker hoặc consumer hoàn tất. Test đọc dữ liệu ngay lập tức có thể thấy trạng thái cũ. Nếu dùng chờ cố định, test sẽ chậm khi hệ thống nhanh và vẫn fail khi hệ thống chậm hơn khoảng chờ.

## 4. Nguồn biến động môi trường

Biến động môi trường có thể đến từ nhiều lớp:

| Lớp | Yếu tố thay đổi | Ảnh hưởng có thể thấy |
| --- | --- | --- |
| Runner/host | CPU contention, RAM, disk I/O, process limit | Timeout, scheduler thay đổi, browser chậm |
| OS/container | Kernel, image, library, font, locale | Khác biệt runtime, rendering hoặc file behavior |
| Runtime | JDK, Node, Python, dependency version | Khác API, GC, scheduling hoặc serialization |
| Browser/device | Browser version, driver, DPR, viewport, GPU | Khác DOM behavior, layout, screenshot |
| Database | Engine/version, collation, isolation, pool config | Khác query plan, lock behavior, transaction |
| Network | DNS, latency, packet loss, proxy, TLS | Timeout, retry, kết nối chập chờn |
| Service ngoài | Availability, rate limit, dữ liệu sandbox | Response hoặc thời gian phản hồi thay đổi |
| Configuration | Feature flag, environment variable, secret reference | Khác đường xử lý hoặc quyền truy cập |
| Data | Seed, fixture version, dataset snapshot | Khác trạng thái ban đầu và kết quả nghiệp vụ |

Một môi trường “staging” không tự động đồng nghĩa với một cấu hình cố định. Image có thể được cập nhật, service có thể deploy giữa hai lần chạy, feature flag có thể thay đổi và database có thể chứa dữ liệu mới.

## 5. Nhận diện lỗi do nondeterminism hay do môi trường

Không có một dấu hiệu đơn lẻ nào đủ để phân loại. Cần dùng một chuỗi thí nghiệm có kiểm soát.

| Quan sát | Khả năng cần xem xét | Thí nghiệm tiếp theo |
| --- | --- | --- |
| Cùng runner, cùng commit, cùng data nhưng pass/fail xen kẽ | Nondeterminism, shared state hoặc async timing | Lặp lại cùng test, ghi seed/order và chạy riêng rồi chạy song song |
| Luôn pass local, luôn fail trên một CI image | Biến động môi trường hoặc cấu hình riêng | Chạy cùng image local/runner khác và so sánh manifest |
| Fail chỉ khi parallelism lớn | Race, data collision hoặc resource contention | Giảm worker, cô lập fixture và tăng dần parallelism |
| Fail chỉ ở browser version cụ thể | Tương thích browser/driver hoặc thay đổi rendering | Pin version, thử version liền kề và lưu capabilities |
| Fail gần nửa đêm hoặc ngày cuối tháng | Clock, timezone hoặc boundary logic | Cố định clock/timezone và test quanh boundary |
| Fail khi network chậm hoặc service quá tải | Timeout policy hoặc race do latency | Điều khiển latency và kiểm tra retry/timeout |
| Fail sau một test khác trong cùng suite | Test pollution hoặc shared state | Chạy test riêng, đổi thứ tự và kiểm tra cleanup |
| Rerun pass nhưng không có thay đổi cấu hình | Có thể flaky; chưa đủ kết luận nguyên nhân | Giữ log lần fail và lặp lại với cùng seed/runner |

Nếu thay đổi nhiều yếu tố cùng lúc, kết quả thí nghiệm khó diễn giải. Ví dụ đổi browser, tăng timeout và giảm parallelism trong cùng một lần thử không cho biết yếu tố nào làm test pass.

## 6. Quy trình thí nghiệm có kiểm soát

### Bước 1: Đóng băng baseline

Ghi lại commit, build, test ID, dữ liệu, cấu hình, dependency, môi trường, seed và cách chạy. Lưu log của lần fail ban đầu trước khi rerun.

### Bước 2: Lặp lại trong cùng điều kiện

Chạy lại cùng test trên cùng runner/image, cùng dữ liệu và cùng cấu hình. Ghi lại kết quả từng attempt, không chỉ kết quả cuối. Nếu lỗi không tái hiện, tăng số lần lặp hoặc chọn test có xác suất fail cao để thu thập thêm dữ liệu.

### Bước 3: Chạy riêng và chạy cùng suite

So sánh test chạy độc lập với test chạy trong toàn suite. Nếu chỉ fail khi chạy cùng suite, kiểm tra thứ tự, shared state, fixture cleanup và tài nguyên dùng chung.

### Bước 4: Thay đổi một yếu tố

Chọn một biến như browser version, timezone, worker count, database version hoặc network latency. Giữ các yếu tố còn lại cố định và so sánh kết quả.

### Bước 5: Thử lại ở môi trường đối chứng

Chạy cùng commit và test data trên một runner/image khác đã được mô tả. Nếu chỉ một môi trường gây lỗi ổn định, điều tra khác biệt môi trường. Nếu cả hai môi trường đều có pass/fail ngẫu nhiên, xem xét nondeterminism trong code/test.

### Bước 6: Xác minh giả thuyết

Tạo một test nhỏ hoặc instrumentation tập trung vào nguyên nhân nghi ngờ. Ví dụ thêm barrier để điều khiển thứ tự thread, fixed clock để kiểm tra boundary hoặc pin browser version để xác nhận tương quan.

### Bước 7: Sửa và chứng minh

Sau khi sửa, chạy test nhiều lần với cùng điều kiện, chạy suite liên quan và chạy ở môi trường đối chứng. Lưu bằng chứng cho thấy nguyên nhân đã được xử lý thay vì chỉ tạm thời làm lỗi biến mất.

## 7. Ma trận kiểm tra nguyên nhân

Ma trận dưới đây giúp tổ chức thí nghiệm mà không thay đổi quá nhiều yếu tố cùng lúc.

| Thí nghiệm | Code/data | Môi trường | Parallelism | Mục đích |
| --- | --- | --- | --- | --- |
| A. Baseline lặp lại | Giữ nguyên | Giữ nguyên | Giữ nguyên | Đo mức ổn định ban đầu |
| B. Chạy riêng | Giữ nguyên | Giữ nguyên | Một worker | Phát hiện phụ thuộc suite/concurrency |
| C. Chạy song song | Giữ nguyên | Giữ nguyên | Tăng có kiểm soát | Tìm race và data collision |
| D. Đổi runner image | Giữ nguyên | Chỉ đổi image/host | Giữ nguyên | Phát hiện phụ thuộc môi trường |
| E. Đổi browser/DB version | Giữ nguyên | Chỉ đổi version được chọn | Giữ nguyên | Kiểm tra compatibility |
| F. Cố định clock/seed | Giữ nguyên logic | Thay clock/seed có kiểm soát | Giữ nguyên | Kiểm tra yếu tố thời gian/random |
| G. Thay latency | Giữ nguyên | Chỉ thay network delay | Giữ nguyên | Kiểm tra timeout và async timing |

Không nhất thiết phải chạy tất cả hàng. Chọn thí nghiệm dựa trên triệu chứng và rủi ro, sau đó ghi rõ biến độc lập và biến được giữ cố định.

## 8. Ghi nhận bằng chứng cho mỗi attempt

Một kết quả pass/fail chỉ hữu ích khi có đủ ngữ cảnh. Mỗi attempt nên có một record riêng, kể cả attempt retry.

Các trường nên ghi:

- Run ID, attempt number, test ID và test class/method.
- Commit, build ID và dependency lock/version.
- Runner ID, OS/container image và resource limit.
- Browser/driver, database engine/version và service version nếu có.
- Locale, timezone, environment variables không nhạy cảm và feature flags.
- Random seed, clock source và test data/fixture identifiers.
- Test order, worker ID và parallelism.
- Start/end time, duration và timeout setting.
- Kết quả, exception, stack trace, assertion và retry reason.
- Screenshot, video, console log, application log, trace ID và query/report liên quan.

Ví dụ manifest:

```yaml
run_id: ci-2026-12-11-0842
test_id: ORDER-ASYNC-021
attempt: 2
commit: 7a91c2e
runner:
  image: test-runner:2026.12.1
  os: linux
  cpu_limit: "4"
  memory_limit: "8Gi"
runtime:
  jdk: "21.0.x"
  browser: "chrome-pinned-version"
  driver: "matching-driver-version"
  database: "postgres-pinned-version"
test:
  random_seed: 18427
  timezone: UTC
  locale: en-US
  parallel_workers: 4
  order: "randomized"
result:
  status: FAILED
  duration_ms: 12034
  error_category: TIMEOUT
```

Đây là cấu trúc minh họa. Chỉ lưu các giá trị cấu hình được phép; không ghi secret, token, password hoặc dữ liệu cá nhân vào manifest.

## 9. Kiểm soát random seed

Nếu test dùng random để tạo dữ liệu hoặc thứ tự, phải lưu seed để có thể tái hiện. Cùng seed chỉ bảo đảm cùng chuỗi random nếu thuật toán, phiên bản thư viện và thứ tự gọi random cũng giống nhau.

Ví dụ Java:

```java
long seed = 18427L;
Random random = new Random(seed);

int quantity = random.nextInt(5) + 1;
String reference = "test-" + random.nextInt(1_000_000);
```

Khi test fail, ghi seed vào report và cho phép chạy lại bằng seed đó. Trong CI, có thể chọn seed mới theo run nhưng phải lưu seed thực tế. Không dùng một seed cố định duy nhất cho mọi test nếu mục tiêu là khám phá nhiều tổ hợp dữ liệu; thay vào đó, lưu seed mỗi lần và cung cấp chế độ replay.

Randomized test order cũng cần ghi lại thứ tự hoặc seed tạo thứ tự. Nếu không, lỗi do test pollution có thể biến mất khi rerun với thứ tự mặc định.

## 10. Kiểm soát thời gian và timezone

Test không nên phụ thuộc trực tiếp vào đồng hồ hệ thống nếu cần kiểm tra boundary chính xác. Inject `Clock` hoặc abstraction thời gian để test có thể cố định thời điểm.

Ví dụ:

```java
final class SubscriptionService {
    private final Clock clock;

    SubscriptionService(Clock clock) {
        this.clock = clock;
    }

    boolean isExpired(Instant expiresAt) {
        return !clock.instant().isBefore(expiresAt);
    }
}

@Test
void expiresAtTheBoundaryInstant() {
    Clock fixed = Clock.fixed(
        Instant.parse("2026-12-11T03:00:00Z"),
        ZoneOffset.UTC
    );
    SubscriptionService service = new SubscriptionService(fixed);

    assertTrue(service.isExpired(Instant.parse("2026-12-11T03:00:00Z")));
}
```

Giữ riêng instant UTC và timezone hiển thị. Nếu test kiểm tra ngày nghiệp vụ theo timezone Việt Nam, đặt timezone rõ ràng và test cả thời điểm gần nửa đêm. Không đổi timezone toàn runner một cách ngầm định.

## 11. Loại bỏ phụ thuộc vào thứ tự không được bảo đảm

Một test nên chỉ dựa vào thứ tự nếu contract thực sự quy định thứ tự đó.

### SQL result order

SQL không bảo đảm thứ tự kết quả nếu không có `ORDER BY`. Nếu test cần thứ tự theo thời gian hoặc ID, chỉ định rõ:

```sql
SELECT id, created_at, status
FROM orders
WHERE customer_id = ?
ORDER BY created_at ASC, id ASC;
```

Thêm tie-breaker như `id` giúp thứ tự ổn định khi nhiều bản ghi có cùng `created_at`.

### Collection iteration

Không giả định `HashMap` hoặc collection không cam kết thứ tự sẽ luôn duyệt theo cùng thứ tự. Nếu kết quả cần ổn định, sort theo key hoặc dùng collection có contract về thứ tự.

### Event và async processing

Nếu consumer xử lý song song, thứ tự hoàn tất có thể khác thứ tự nhận. Nếu nghiệp vụ yêu cầu thứ tự theo aggregate, cần partition/keying hoặc sequence number phù hợp; test phải xác minh contract ordering thay vì dựa vào thời gian chạy tình cờ.

## 12. Kiểm soát concurrency mà không dùng sleep cố định

`Thread.sleep()` chỉ trì hoãn thread; nó không chứng minh một điều kiện đã xảy ra. Test có thể pass trên máy nhanh nhưng fail trên runner chậm, hoặc ngược lại.

Ưu tiên:

- `CountDownLatch`, `CyclicBarrier` hoặc `Phaser` để điều khiển thứ tự thread.
- Future/CompletionStage để chờ tác vụ hoàn tất.
- Condition-based polling với deadline rõ ràng cho hệ thống bất đồng bộ.
- Awaitility hoặc cơ chế tương đương để chờ điều kiện cuối cùng.
- Event/acknowledgment thực tế thay vì giả định một khoảng thời gian là đủ.

Ví dụ với latch:

```java
CountDownLatch bothReady = new CountDownLatch(2);
CountDownLatch startTogether = new CountDownLatch(1);

Runnable worker = () -> {
    bothReady.countDown();
    await(startTogether);
    performConcurrentOperation();
};

executor.submit(worker);
executor.submit(worker);

assertTrue(bothReady.await(5, TimeUnit.SECONDS));
startTogether.countDown();
```

Ví dụ cần bổ sung cleanup executor và xử lý timeout/interruption trong code thật. Mục tiêu là điều khiển điều kiện đồng thời một cách tường minh, không dựa vào scheduler tình cờ.

## 13. Kiểm soát test data và shared state

Test data phải có ownership rõ ràng. Một test không nên xóa hoặc sửa record mà test khác đang dùng. Khi chạy song song, dùng namespace theo run/worker/test hoặc database/schema riêng.

Các biện pháp:

- Tạo ID duy nhất hoặc ID có prefix theo run/worker.
- Tạo fixture trong setup và cleanup trong teardown bằng `finally`/resource lifecycle.
- Không chia sẻ static mutable object giữa test.
- Dùng browser profile và download directory riêng.
- Xác minh transaction rollback thực sự bao phủ thao tác cần rollback.
- Không phụ thuộc dữ liệu có sẵn trong môi trường dùng chung nếu không quản lý version.
- Giữ seed/reference data bất biến trong suốt suite.

Nếu test chỉ fail sau một test cụ thể, chạy test độc lập và đổi thứ tự. Nếu kết quả thay đổi theo thứ tự, kiểm tra resource không cleanup, singleton state, cache hoặc fixture bị dùng chung.

## 14. Kiểm soát biến động môi trường

Mục tiêu không phải làm mọi môi trường giống hệt nhau bằng mọi giá, mà là biết khác biệt nào được hỗ trợ và khác biệt nào cần loại bỏ khỏi phép thử.

### Pin version và image

- Khóa JDK/runtime và dependency bằng lockfile hoặc version catalog.
- Dùng container image có tag cố định; với môi trường quan trọng, ghi cả digest.
- Khóa browser và driver hoặc quản lý bằng công cụ có kiểm soát.
- Ghi database engine/version và migration version.
- Không để CI tự động lấy `latest` cho dependency quan trọng.

### Chuẩn hóa cấu hình

- Đặt timezone và locale rõ ràng.
- Quản lý feature flag theo test profile.
- Tách cấu hình test khỏi cấu hình developer machine.
- Lưu config revision/hash nhưng không lưu secret.
- Đặt timeout và retry theo contract của từng tầng.

### Quản lý tài nguyên

- Ghi CPU/RAM limit và parallel worker count.
- Tránh oversubscription làm browser hoặc database bị quá tải.
- Theo dõi disk space, file descriptor và connection pool.
- Dùng readiness check cho service phụ thuộc.
- Ghi network/proxy profile và latency khi điều tra lỗi liên quan kết nối.

### Dùng dependency test có kiểm soát

Với unit/component test, stub hoặc fake có thể loại bỏ biến động từ dịch vụ bên ngoài. Với integration test, dùng container/sandbox có version cố định và dữ liệu riêng. Không thay tất cả dependency bằng mock nếu mục tiêu là kiểm tra tích hợp thật.

## 15. Phân tích tải và tài nguyên như một yếu tố kích hoạt

Một test có thể ổn định khi chạy riêng nhưng fail khi CI chạy nhiều job. Điều đó không tự động chứng minh lỗi chỉ do hạ tầng. Tải có thể làm lộ race condition hoặc timeout policy vốn đã mong manh.

Đối chiếu:

- CPU utilization, load average và throttling.
- Memory pressure, garbage collection và process RSS.
- Disk I/O, temp directory và dung lượng còn lại.
- Browser session count và Grid queue.
- Database active/pending connection, lock wait và query latency.
- Network latency, DNS và service response time.
- Số worker, shard và test chạy đồng thời.

Nếu giảm parallelism làm test pass, hãy kiểm tra cả hai khả năng: resource contention thực sự vượt ngưỡng hỗ trợ, hoặc shared state/race bị che giấu khi chạy tuần tự. Chỉ giảm worker có thể là biện pháp tạm thời; cần xác định giới hạn vận hành được hỗ trợ và bảo vệ test khỏi ảnh hưởng chéo.

## 16. Đọc tỷ lệ fail qua nhiều lần chạy

Một lần pass không chứng minh test ổn định. Khi lặp lại, ghi số attempt, số fail, số pass và điều kiện mỗi attempt.

Ví dụ:

| Attempt | Môi trường | Seed | Parallelism | Kết quả |
| ---: | --- | ---: | ---: | --- |
| 1 | runner image A | 18427 | 4 | PASS |
| 2 | runner image A | 18427 | 4 | FAIL: timeout |
| 3 | runner image A | 18427 | 4 | PASS |
| 4 | runner image A | 18427 | 4 | PASS |
| 5 | runner image A | 18427 | 4 | FAIL: timeout |

Trong ví dụ, 2/5 attempt fail. Đây là tín hiệu không ổn định, nhưng chưa cho biết nguyên nhân. Cần kiểm tra timeout layer, tài nguyên, thread scheduling và log của hai attempt fail.

Khi tính failure rate, nêu rõ số lần chạy và điều kiện. Tỷ lệ từ số lần thử nhỏ có độ bất định lớn; không so sánh hai test nếu số attempt hoặc môi trường khác nhau mà không ghi chú. Không xóa attempt fail khỏi dữ liệu chỉ vì retry sau đó pass.

## 17. Chính sách retry và flaky test trong CI

Retry có thể giúp pipeline tiếp tục và thu thập thêm bằng chứng, nhưng không nên biến test flaky thành pass giả tạo.

Một chính sách có thể quy định:

- Lưu kết quả attempt đầu tiên và mọi attempt sau.
- Báo trạng thái `FLAKY` hoặc `PASSED_AFTER_RETRY` khi lần đầu fail nhưng retry pass.
- Không ghi nhận test đó như một pass sạch trong xu hướng chất lượng.
- Giới hạn retry để tránh kéo dài pipeline vô hạn.
- Gắn owner và defect cho test flaky.
- Đặt thời hạn xử lý và điều kiện gỡ quarantine.
- Không quarantine test quan trọng mà không có người chịu trách nhiệm và phương án coverage thay thế.

Nếu dùng retry để chẩn đoán, giữ seed, test order và môi trường của attempt đầu. Một retry chạy trên runner khác hoặc với dữ liệu khác không phải phép lặp tương đương.

### Quarantine có kiểm soát

Quarantine có thể giảm tác động của test đã được xác nhận flaky lên pipeline chính, nhưng cần ghi rõ lý do, owner, ngày xem xét và suite thay thế nếu có. Không nên để test bị quarantine vô thời hạn hoặc xóa hẳn khỏi report. Theo dõi tỷ lệ fail và tiến độ sửa để bảo đảm lỗi không bị che giấu.

## 18. Ví dụ điều tra: UI test lúc pass lúc fail trong CI

Giả sử test xác minh nút “Thanh toán” được bật sau khi form hợp lệ. Test pass trên laptop nhưng thỉnh thoảng timeout trong CI.

### Bằng chứng ban đầu

- Cùng commit và test data.
- Browser version trong CI được ghi lại.
- Lỗi xuất hiện khi chạy suite song song.
- Screenshot cho thấy spinner vẫn hiển thị.
- Browser log có request tới inventory service mất nhiều thời gian.

### Thí nghiệm

1. Chạy riêng test trên cùng runner image: lặp lại nhiều lần.
2. Chạy cùng test với parallelism tăng dần, không đổi image.
3. Đối chiếu service latency và Grid queue trong attempt fail.
4. Dùng mock server trong component test để xác minh UI xử lý loading/timeout đúng.
5. Chạy integration test với inventory service thật ở tải được kiểm soát.

### Diễn giải

Nếu lỗi chỉ xuất hiện khi Grid hoặc inventory service quá tải, có biến động môi trường liên quan. Nếu test bỏ qua trạng thái loading và chờ một khoảng cố định, test cũng có vấn đề về synchronization. Có thể cần sửa cả wait condition và giới hạn tài nguyên của runner. Chỉ tăng timeout có thể làm test chậm hơn nhưng không giải quyết nguyên nhân.

## 19. Ví dụ điều tra: test database fail theo thứ tự

Một test tạo order với ID cố định và test khác xóa order đó. Khi chạy riêng, cả hai pass; khi chạy suite, test sau đôi lúc không tìm thấy record.

Thí nghiệm:

1. Chạy từng test riêng.
2. Chạy hai test theo thứ tự A rồi B.
3. Chạy B rồi A.
4. Chạy song song với schema/namespace riêng.
5. Kiểm tra cleanup và transaction rollback.

Nếu kết quả phụ thuộc thứ tự, nguyên nhân nhiều khả năng là shared state hoặc fixture ownership. Nếu chỉ fail khi dùng một database version/collation cụ thể, cần xem thêm biến động môi trường. Tạo dữ liệu riêng theo test ID và cleanup đúng owner giúp loại bỏ phụ thuộc không mong muốn.

## 20. Ví dụ điều tra: test ngày hết hạn fail theo timezone

Một test kiểm tra subscription hết hạn vào ngày cuối tháng. Local chạy UTC, CI chạy timezone khác. Cùng một instant có thể hiển thị thành ngày lịch khác nhau.

Hãy ghi timestamp có timezone, cố định clock trong unit test và xác định nghiệp vụ dùng UTC instant hay ngày địa phương. Nếu yêu cầu là ngày địa phương, timezone phải là một phần của input test. Nếu yêu cầu là instant, so sánh `Instant` thay vì chuỗi ngày đã format.

Test cần bao phủ thời điểm ngay trước, đúng tại và ngay sau boundary. Không dùng `sleep()` để chờ qua ranh giới thời gian thật.

## 21. Những kết luận sai thường gặp

| Kết luận vội | Vì sao chưa đủ bằng chứng | Cách kiểm tra tốt hơn |
| --- | --- | --- |
| Rerun pass nên lỗi đã hết | Một lần pass không loại trừ lỗi hiếm | Lặp lại cùng điều kiện và giữ attempt history |
| Chỉ fail trên CI nên CI hỏng | CI có thể làm lộ race hoặc cấu hình sai | So sánh manifest và chạy cùng image ở môi trường khác |
| Giảm worker làm pass nên chỉ cần giảm parallelism | Có thể che shared state hoặc race | Kiểm tra fixture, lock và resource contention |
| Tăng timeout là sửa xong | Có thể chỉ kéo dài thời gian giữ resource | Đo thời gian ở từng lớp và tìm nguyên nhân chậm |
| Test dùng random nên cứ bỏ random | Random có thể hữu ích nếu seed được quản lý | Ghi seed và hỗ trợ replay |
| Mọi khác biệt giữa local và CI là môi trường | Test order, data và concurrency cũng có thể khác | Ghi lại các biến này trong run manifest |
| Retry pass thì báo PASS | Mất thông tin về attempt đầu fail | Báo flaky/passed-after-retry và theo dõi riêng |
| Test fail một lần là defect sản phẩm | Có thể là test setup hoặc hạ tầng | Phân loại bằng log, trace và controlled experiment |

## 22. Checklist phân biệt nondeterminism và biến động môi trường

Khi test cho kết quả không ổn định, hãy xác nhận:

- [ ] Đã lưu log, report và artifact của attempt fail đầu tiên.
- [ ] Đã ghi commit, build, test ID, dữ liệu và cấu hình.
- [ ] Đã ghi runner/image, runtime, browser/driver và database version.
- [ ] Đã ghi timezone, locale, random seed, test order và parallelism.
- [ ] Đã lặp lại test trong cùng điều kiện trước khi thay đổi cấu hình.
- [ ] Đã so sánh chạy riêng với chạy trong suite/song song.
- [ ] Mỗi thí nghiệm chỉ thay đổi một yếu tố chính.
- [ ] Đã kiểm tra race, shared state, cleanup và async wait condition.
- [ ] Đã kiểm tra resource metrics, network và dependency availability.
- [ ] Đã xác định timeout phát sinh ở lớp nào.
- [ ] Đã kiểm tra khác biệt browser/OS/DB/config có tương quan với lỗi không.
- [ ] Retry history được giữ và không che trạng thái flaky.
- [ ] Sau khi sửa, đã xác minh nhiều lần và trên môi trường đối chứng.
- [ ] Kết luận, bằng chứng và owner được ghi vào defect hoặc test maintenance record.

Phân biệt nondeterminism với biến động môi trường cần phép thử có kiểm soát và dữ liệu của từng attempt. Nếu giữ nguyên code, dữ liệu và môi trường mà kết quả vẫn thay đổi, hãy điều tra random, thời gian, thứ tự, concurrency và shared state. Nếu kết quả thay đổi có quy luật theo browser, runner, database, cấu hình hoặc tải, hãy kiểm tra khác biệt môi trường. Khi môi trường chỉ làm tăng xác suất race hoặc timeout, cần xử lý cả điểm yếu trong test/sản phẩm lẫn điều kiện vận hành. Cách tiếp cận này giúp giảm flaky test mà vẫn giữ được tín hiệu thực về chất lượng trong CI/CD.
