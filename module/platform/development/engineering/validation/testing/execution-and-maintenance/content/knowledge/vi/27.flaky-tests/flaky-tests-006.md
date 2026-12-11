# Sửa đồng bộ hóa, dữ liệu và fixture thay vì tăng sleep tùy tiện

Một test có lúc pass, lúc fail dù code không thay đổi thường là dấu hiệu test phụ thuộc vào thời điểm, thứ tự thực thi hoặc trạng thái dùng chung. Ví dụ, test gửi lệnh tạo đơn rồi chờ cố định hai giây trước khi đọc trạng thái. Trên máy phát triển, worker xử lý xong trong một giây nên test pass; trên CI đang tải cao, worker cần ba giây nên test đọc quá sớm và fail. Tăng sleep lên năm giây có thể làm lỗi ít xuất hiện hơn, nhưng vẫn không chứng minh công việc đã hoàn tất và làm chậm mọi lần chạy.

Muốn sửa flaky test bền vững, cần đồng bộ theo **điều kiện hoàn tất thực tế**, kiểm soát **dữ liệu và trạng thái ban đầu**, đồng thời quản lý **vòng đời fixture và tài nguyên**. Test phải chờ tín hiệu có ý nghĩa, chỉ quan sát dữ liệu thuộc về chính nó và dọn dẹp sau khi các tác vụ liên quan đã dừng. Timeout vẫn cần thiết để test không chờ vô hạn, nhưng timeout là giới hạn an toàn chứ không phải cơ chế đồng bộ.

## 1. Nhận diện flaky test và phân biệt với lỗi sản phẩm

Flaky test là test có thể cho kết quả khác nhau khi đầu vào, phiên bản code và điều kiện được cho là tương đương. Tính không ổn định có thể đến từ test, môi trường, hạ tầng hoặc chính hành vi sản phẩm.

Các dấu hiệu thường gặp:

- Chạy riêng thì pass nhưng chạy cùng suite lại fail.
- Chạy lại ngay lập tức thì pass mà không thay đổi code.
- Test fail nhiều hơn khi CI chạy song song hoặc tải cao.
- Kết quả phụ thuộc thứ tự test, thời điểm chạy hoặc dữ liệu còn sót.
- Test đọc trạng thái trước khi background worker hoàn tất.
- Test dùng chung account, record, port, file, queue hoặc browser session.
- Cleanup chạy trong khi tác vụ bất đồng bộ vẫn đang sử dụng fixture.

Không phải mọi failure chỉ xuất hiện một lần đều là flaky. Nếu cùng input và điều kiện luôn tái hiện một regression, đó là lỗi ổn định của sản phẩm. Cần lưu attempt history, seed, worker, environment và evidence để phân loại thay vì tự động retry cho tới khi pass.

### 1.1. Phân loại nguyên nhân trước khi sửa

| Nhóm nguyên nhân | Dấu hiệu | Hướng xử lý chính |
|---|---|---|
| Đồng bộ hóa | Test kiểm tra quá sớm, race giữa producer và consumer. | Chờ event/condition/future hoàn tất. |
| Shared state | Test ảnh hưởng lẫn nhau khi chạy cùng suite. | Cô lập state và tránh mutable global. |
| Fixture/data | Record trùng, dữ liệu cũ hoặc thứ tự setup không ổn định. | Tạo dữ liệu riêng, seed rõ và cleanup theo owner. |
| Lifecycle/cleanup | Thread, browser hoặc container còn sống sau test. | Dừng tác vụ trước khi thu hồi fixture. |
| External dependency | Service, network, clock hoặc rate limit biến thiên. | Fake/stub có kiểm soát hoặc chờ trạng thái quan sát được. |
| Concurrency | Race condition, lock contention hoặc resource exhaustion. | Dùng primitive đồng bộ đúng và giới hạn tài nguyên. |
| Test harness | Timeout, retry hoặc listener cấu hình sai. | Kiểm tra runner, deadline và instrumentation. |

Một test có thể có nhiều nguyên nhân cùng lúc. Ví dụ, shared database row kết hợp với async worker khiến test phụ thuộc thứ tự và thời gian.

## 2. Vì sao `sleep` không phải cơ chế đồng bộ?

`Thread.sleep()` chỉ tạm dừng thread trong khoảng thời gian yêu cầu. Nó không xác nhận thread khác đã hoàn tất công việc, không bảo đảm dữ liệu đã commit và không tạo quan hệ đồng bộ giữa hai tác vụ.

Ví dụ dễ lỗi:

```java
orderService.submit(order);
Thread.sleep(2_000);

Order saved = orderRepository.findById(order.id()).orElseThrow();
assertEquals(OrderStatus.CONFIRMED, saved.status());
```

Đoạn code giả định worker luôn xử lý trong hai giây. Nếu worker chậm hơn, test fail; nếu worker hoàn tất sau 100 ms, test vẫn lãng phí gần hai giây. Nếu worker lỗi và không bao giờ cập nhật trạng thái, test chỉ phát hiện sau khi hết sleep rồi fail với thông báo ít hữu ích.

### 2.1. Sleep không tạo quan hệ happens-before

Trong lập trình đồng thời, việc một thread ngủ rồi thức dậy không chứng minh thread khác đã ghi dữ liệu hoặc các ghi đó đã được thread hiện tại nhìn thấy. Cần dùng cơ chế đồng bộ có memory visibility rõ ràng như `Future`, `CountDownLatch`, lock/condition, concurrent collection hoặc API chờ của framework.

### 2.2. Khi nào sleep có thể chấp nhận?

Sleep có thể hữu ích trong một số test chuyên biệt về timer, rate limiter hoặc backoff, khi chính thời gian trôi qua là biến đang được kiểm tra. Ngay cả trường hợp đó, ưu tiên fake clock/virtual time nếu framework hỗ trợ. Nếu phải dùng sleep thật, thời gian cần ngắn, có mục đích rõ và test phải kiểm tra điều kiện sau đó.

Không dùng sleep để chờ service readiness, database commit, message delivery, UI render hoặc background job hoàn tất.

## 3. Chờ theo điều kiện và deadline có giới hạn

Thay vì chờ một khoảng cố định, test nên chờ đến khi điều kiện cần thiết đúng. Chờ có điều kiện thường gồm:

1. Điều kiện quan sát được, gắn với kết quả nghiệp vụ.
2. Deadline tối đa để tránh chờ vô hạn.
3. Poll interval hoặc event notification phù hợp.
4. Thông báo lỗi chứa trạng thái cuối và context khi hết hạn.

Ví dụ điều kiện cần chờ là “đơn hàng có trạng thái `CONFIRMED`”, không phải “đã qua hai giây”.

### 3.1. Dùng Awaitility cho trạng thái bất đồng bộ

Với Java, Awaitility cho phép diễn đạt điều kiện cần đạt trong một khoảng thời gian:

```java
import static org.awaitility.Awaitility.await;
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;

@Test
void orderEventuallyBecomesConfirmed() {
    Order order = orderService.submit(validOrder());

    await()
        .atMost(Duration.ofSeconds(8))
        .pollInterval(Duration.ofMillis(100))
        .untilAsserted(() -> {
            assertThat(orderRepository.findById(order.id()))
                .hasValueSatisfying(current ->
                    assertThat(current.status()).isEqualTo(OrderStatus.CONFIRMED));
        });
}
```

Đoạn code là ví dụ; cần thêm dependency Awaitility/AssertJ và cấu hình repository/service theo dự án. `atMost` là deadline; `pollInterval` quyết định tần suất kiểm tra. Khi hết hạn, assertion trong lần poll cuối sẽ giúp report nêu điều kiện chưa đạt.

Điều kiện poll nên an toàn khi được đánh giá nhiều lần. Không đặt side effect như “tạo đơn”, “gửi payment” hoặc “publish message” bên trong `until`/`untilAsserted`, vì framework có thể thực thi callback nhiều lần. Tạo dữ liệu hoặc kích hoạt hành động một lần trước khi bắt đầu chờ.

### 3.2. Chọn điều kiện có ý nghĩa

Điều kiện tốt phản ánh trạng thái cần xác nhận:

- Job có trạng thái terminal `COMPLETED` hoặc `FAILED`.
- Message có mặt trong consumer result store.
- Record đã được commit và đọc được qua đúng API/transaction boundary.
- UI button đã enabled và dialog đã hiển thị.
- Service health/readiness endpoint trả trạng thái sẵn sàng.
- Callback/event có correlation ID của chính test.

Điều kiện yếu như “có ít nhất một row trong bảng” dễ đọc nhầm dữ liệu của test khác. Luôn lọc theo ID/namespace do test tạo.

### 3.3. Deadline phải bao trùm đúng công việc

Timeout của condition wait cần nhỏ hơn deadline test tổng để còn thời gian assertion, diagnostics và cleanup. Request poll riêng cũng cần timeout; nếu một lần poll có thể treo vô hạn thì tổng deadline không còn tác dụng.

Không đặt timeout quá sát với latency trung vị. Dựa trên percentile thực tế của CI, độ biến thiên và mức tải. Timeout quá rộng làm chậm phản hồi khi có lỗi; quá chặt tạo flaky failure giả.

## 4. Dùng primitive đồng bộ thay vì tự đoán thời gian

Khi test kiểm soát được producer/consumer hoặc task bất đồng bộ, dùng primitive phù hợp để đợi sự kiện hoàn tất.

### 4.1. `Future` và `CompletableFuture`

Nếu API trả về `Future`, đợi kết quả bằng timeout:

```java
Future<PaymentResult> future = paymentExecutor.submit(
    () -> paymentService.authorize(paymentRequest)
);

PaymentResult result = future.get(5, TimeUnit.SECONDS);
assertEquals(PaymentStatus.APPROVED, result.status());
```

`get(timeout, unit)` đợi kết quả hoặc ném `TimeoutException`. Nếu timeout, test cần yêu cầu cancellation khi phù hợp và dọn executor. `cancel(true)` chỉ gửi interrupt; tác vụ không hợp tác có thể tiếp tục chạy. Không bỏ mặc thread nền sau khi test kết thúc.

Với `CompletableFuture`, có thể kết hợp các bước bất đồng bộ rồi đợi ở ranh giới test:

```java
CompletableFuture<PaymentResult> resultFuture =
    paymentClient.authorizeAsync(paymentRequest);

PaymentResult result = resultFuture.get(5, TimeUnit.SECONDS);
assertEquals(PaymentStatus.APPROVED, result.status());
```

Không dùng `join()` không giới hạn trong test có nguy cơ treo. Chọn API có timeout hoặc bọc trong deadline của test runner.

### 4.2. `CountDownLatch` cho một tín hiệu hoàn tất

Khi test cần đợi callback, `CountDownLatch` tạo tín hiệu rõ ràng:

```java
CountDownLatch received = new CountDownLatch(1);
AtomicReference<InventoryEvent> observed = new AtomicReference<>();

Subscription subscription = eventBus.subscribe(event -> {
    if (event.correlationId().equals(testCorrelationId)) {
        observed.set(event);
        received.countDown();
    }
});

try {
    inventoryService.reserve(reservationCommand);

    assertTrue(received.await(5, TimeUnit.SECONDS),
        "Inventory event was not received before deadline");
    assertEquals(ReservationStatus.RESERVED, observed.get().status());
} finally {
    subscription.close();
}
```

Ví dụ cần import các kiểu Java tương ứng và khởi tạo `testCorrelationId` riêng cho test. `countDown()` phải được gọi khi callback thực sự nhận được event; không gọi ngay sau khi gửi command vì điều đó chỉ xác nhận producer đã gửi.

Hành động trước `countDown()` có quan hệ happens-before với hành động sau khi `await()` trả về thành công. Điều này giúp thread test quan sát giá trị đã ghi vào `AtomicReference` hoặc state được publish theo đúng cơ chế đồng bộ.

### 4.3. `Semaphore`, `BlockingQueue` và barrier

- `Semaphore` phù hợp khi test cần đợi một số lượng tín hiệu hoặc giới hạn số tác vụ đồng thời.
- `BlockingQueue.poll(timeout, unit)` phù hợp khi consumer đưa kết quả vào queue và test cần lấy một event có giới hạn.
- `CyclicBarrier`/`Phaser` phù hợp để đồng bộ nhiều worker tại một điểm trong test concurrency.

Chọn primitive đúng với quan hệ cần kiểm tra. Không dùng barrier chỉ để làm test “chạy cùng lúc” nếu không có assertion về race hoặc invariant đồng thời.

### 4.4. Không nuốt interrupt

Nếu thread bị interrupt, code test/helper nên dừng hoặc truyền interrupt tiếp. Không bắt `InterruptedException` rồi bỏ qua vì điều đó khiến cancellation và timeout không còn đáng tin.

```java
try {
    completed.await(5, TimeUnit.SECONDS);
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    throw new AssertionError("Test was interrupted", e);
}
```

## 5. Đồng bộ hóa UI theo trạng thái, không theo tốc độ máy

UI test thường flaky vì giả định animation, network hoặc rendering hoàn tất sau một khoảng cố định.

Ví dụ không ổn định:

```javascript
await page.click("button.save");
await page.waitForTimeout(2000);
expect(await page.locator(".toast").textContent()).toContain("Saved");
```

Thay bằng assertion/wait gắn với trạng thái mong đợi:

```javascript
await page.getByRole("button", { name: "Save" }).click();
await expect(page.getByRole("status")).toHaveText("Saved");
```

Playwright tự chờ các điều kiện actionability cho thao tác và retry assertion trong timeout. Chọn locator ổn định như role/label/test ID thay vì selector phụ thuộc DOM layout hoặc class CSS thay đổi.

### 5.1. Chờ đúng tín hiệu giao diện

Tùy luồng, có thể chờ:

- Dialog xuất hiện hoặc biến mất.
- Button enabled/disabled theo trạng thái.
- URL/navigation hoàn tất.
- Response API cụ thể đã hoàn thành.
- Nội dung status được cập nhật.
- Loading indicator biến mất và dữ liệu đích hiển thị.

Không chỉ chờ spinner biến mất nếu UI có thể bỏ spinner trước khi dữ liệu mới render. Assertion nên xác nhận trạng thái cuối có ý nghĩa.

### 5.2. Tránh locator mơ hồ

Nếu selector khớp nhiều element, test có thể click nhầm phần tử tùy thứ tự DOM. Dùng role, accessible name hoặc test ID duy nhất; nếu có nhiều row tương tự, scope locator theo record ID của test.

## 6. Cô lập dữ liệu giữa các test

Test dùng chung dữ liệu thường pass khi chạy riêng nhưng fail khi chạy song song hoặc sau một test khác. Các nguyên nhân phổ biến gồm record ID cố định, account dùng chung, cleanup không đầy đủ và test phụ thuộc dữ liệu do test trước tạo.

### 6.1. Mỗi test sở hữu namespace dữ liệu riêng

Tạo ID duy nhất theo test invocation, chẳng hạn UUID hoặc prefix từ run ID/test ID:

```java
String testNamespace = "it-" + UUID.randomUUID();
String customerId = testNamespace + "-customer";
String orderId = testNamespace + "-order";
```

Dùng namespace đó trong mọi record, message, object storage key, file và external resource có thể cô lập. Nếu cần test data dễ tái hiện, seed ngẫu nhiên phải được ghi vào report; tính duy nhất và khả năng tái tạo cần được cân bằng.

Không dùng ID cố định như `customer-1` hoặc `order-test` trên môi trường có nhiều worker. Hai test có thể ghi đè hoặc xóa dữ liệu của nhau.

### 6.2. Tạo fixture mới cho mỗi test

Fixture mutable nên được tạo mới trong lifecycle của từng test. Không chia sẻ cùng object builder, collection hoặc entity mutable giữa nhiều test.

Ví dụ:

```java
@BeforeEach
void setUp() {
    testData = new TestDataFactory(database, testNamespace);
    customer = testData.createCustomer();
    order = testData.createDraftOrder(customer.id());
}
```

`TestDataFactory` cần tạo dữ liệu thuộc namespace hiện tại và cung cấp cách cleanup tương ứng. Tránh fixture toàn cục có trạng thái thay đổi theo test đã chạy trước đó.

### 6.3. Dữ liệu baseline có thể dùng chung nếu bất biến

Một số reference data như country code hoặc product catalog snapshot có thể dùng chung nếu không bị sửa trong test. Phân biệt rõ:

- **Immutable baseline:** dùng chung an toàn, version hóa và không mutate.
- **Per-test mutable data:** tạo riêng và dọn dẹp sau test.
- **Shared external resource:** cần lease/lock hoặc namespace riêng.

Nếu test cần sửa baseline, copy vào namespace riêng trước khi thao tác.

### 6.4. Không phụ thuộc thứ tự test

Mỗi test phải tự tạo precondition của nó và không dựa vào test khác chạy trước. Không dùng `@Order` để che shared state nếu không thực sự kiểm thử một workflow có thứ tự. Nếu test cần chuỗi bước liên tiếp, gom thành một scenario có lifecycle rõ hoặc lưu trạng thái qua fixture chuyên dụng.

## 7. Cleanup phải theo đúng vòng đời tác vụ

Cleanup quá sớm cũng gây flaky như cleanup thiếu. Một test gửi message rồi xóa record ngay khi HTTP trả `202` có thể khiến worker đọc không thấy dữ liệu. Một test đóng browser context trong khi callback vẫn chạy có thể tạo lỗi ngẫu nhiên.

Thứ tự cleanup nên là:

1. Ngừng phát sinh công việc mới.
2. Đợi hoặc hủy các tác vụ nền trong deadline.
3. Xác nhận consumer/callback không còn sử dụng fixture.
4. Đóng subscription, executor, client và connection.
5. Xóa dữ liệu/resource thuộc test namespace.
6. Ghi nhận resource không thể thu hồi để janitor xử lý.

### 7.1. Dùng `try/finally` hoặc lifecycle hook có giới hạn

Đăng ký cleanup ngay sau khi tạo resource. Nếu bước setup tiếp theo thất bại, resource đã tạo vẫn phải được thu hồi.

```java
Resource resource = resourceFactory.create();
try {
    runAssertions(resource);
} finally {
    resource.close();
}
```

Với nhiều resource, dùng `try-with-resources` khi API hỗ trợ `AutoCloseable`. Cleanup cần timeout riêng nếu thao tác đóng có thể chờ network hoặc process khác.

### 7.2. Chờ worker trước khi xóa fixture

Nếu async worker xử lý dữ liệu của test, test cần biết job đã đạt terminal state hoặc worker đã được dừng trước khi xóa dữ liệu. Nếu worker vẫn đang chạy, cleanup có thể gây lỗi giả hoặc để lại side effect muộn.

### 7.3. Transaction rollback không bao phủ mọi thread

Một test framework có thể rollback transaction của test thread sau mỗi test. Nhưng nếu application worker xử lý message trên thread và transaction riêng, thay đổi của worker không thuộc transaction của test thread và không tự rollback cùng nó.

Với async integration test, dùng schema/tenant/namespace riêng và cleanup theo ID; hoặc cung cấp fixture/service quản lý lifecycle của worker. Đừng giả định `@Transactional` trên test sẽ xóa mọi side effect do background thread tạo ra.

### 7.4. Cleanup phải idempotent

Cleanup có thể được gọi khi setup thất bại một phần hoặc sau retry. Xóa resource theo test namespace/owner ID, xử lý trường hợp resource đã biến mất và ghi lại lỗi cleanup. Không chạy lệnh dọn dữ liệu toàn bảng hoặc toàn bucket dùng chung.

## 8. Quản lý fixture cho database, queue và external service

### 8.1. Database

- Tạo record với primary key riêng cho test.
- Seed các quan hệ cần thiết theo thứ tự rõ ràng.
- Tránh phụ thuộc vào row có sẵn trong shared staging database.
- Dùng transaction/rollback khi mọi thao tác nằm trong cùng transaction boundary.
- Với async worker, cleanup theo namespace sau khi worker hoàn tất.
- Kiểm tra isolation level và lock contention nếu test concurrency.

Nếu test chỉ cần xác nhận repository query, dùng database test fixture nhỏ. Nếu lỗi phụ thuộc DBMS-specific behavior, chạy trên cùng engine/version phù hợp thay vì thay bằng in-memory database không tương đương.

### 8.2. Message broker

- Dùng topic/queue hoặc consumer group riêng theo test/run nếu có thể.
- Gắn `correlation_id` và `test_id` vào message metadata.
- Chờ event có đúng ID, không chờ queue có bất kỳ message nào.
- Xác nhận delivery/terminal state trước khi xóa fixture.
- Dọn message/subscription chỉ trong namespace sở hữu.

### 8.3. HTTP service và external API

Với test nghiệp vụ cần tính xác định, dùng stub/fake server cho dependency không thuộc phạm vi đang kiểm tra. Cố định response, error, latency và clock behavior theo scenario. Với contract/integration test, gọi dependency thật trong môi trường kiểm soát và lưu version/health metadata.

Không dùng một account bên thứ ba dùng chung cho mọi worker nếu thao tác có thể thay đổi trạng thái account. Dùng sandbox account riêng hoặc fixture service có khả năng reset.

### 8.4. Browser, file và container

Tạo browser context/profile riêng cho test; không chia sẻ cookie/session. Dùng temp directory theo run/test ID. Container/test database nên có label/owner để cleanup chỉ thu hồi resource của test tương ứng.

## 9. Cô lập test khi chạy song song

Chạy song song giúp suite nhanh hơn nhưng làm lộ shared state và race condition.

Các biện pháp cần xem xét:

- Không dùng static mutable field cho test data hoặc kết quả callback.
- Không dùng port cố định; cấp port động hoặc lease.
- Không ghi chung file path hoặc object storage key.
- Không dùng chung account/record nếu test có thể mutate.
- Không chia sẻ browser profile hoặc session.
- Không để background thread sống qua test tiếp theo.
- Giới hạn concurrency theo khả năng database, browser grid và dependency.
- Ghi worker ID/test ID để xác định resource owner.

### 9.1. Kiểm tra test order independence

Chạy test theo thứ tự ngẫu nhiên hoặc đảo thứ tự có thể phát hiện phụ thuộc ngầm. Khi runner hỗ trợ, ghi seed sắp xếp để tái hiện. Nếu test chỉ fail khi chạy sau một test khác, tìm state không được cleanup thay vì cố định order.

### 9.2. Chạy lặp với concurrency có kiểm soát

Tái hiện trên cùng artifact với một worker, rồi tăng dần concurrency. Ghi resource metrics và test order. Nếu chỉ fail ở concurrency cao, xem xét shared resource, lock, connection pool và giới hạn môi trường; không vội tăng timeout.

### 9.3. Dùng lock khi tài nguyên thật sự không thể cô lập

Một số tài nguyên dùng chung không hỗ trợ namespace. Có thể dùng lease hoặc lock phân tán với owner và expiry để serialize test sử dụng tài nguyên đó. Lock phải có timeout và cleanup; lock toàn suite làm giảm concurrency và có thể che race trong sản phẩm nếu áp dụng quá rộng.

## 10. Kiểm soát clock, randomness và điều kiện môi trường

Không phải mọi flaky test đều do sleep. Time, random và external dependency cũng tạo ra biến thiên.

### 10.1. Fake clock cho logic thời gian

Nếu test kiểm tra expiration, billing window hoặc schedule, inject clock:

```java
Clock fixedClock = Clock.fixed(
    Instant.parse("2026-12-11T00:00:00Z"),
    ZoneOffset.UTC
);

ExpiryService service = new ExpiryService(fixedClock);
```

Clock cố định giúp test kiểm tra trạng thái tại một thời điểm xác định. Nếu cần tiến thời gian theo scenario, dùng controllable/mutable clock trong test. Với test tích hợp scheduler thật, dùng deadline và quan sát execution state; không giả định job sẽ chạy chính xác ở một millisecond cụ thể.

### 10.2. Ghi và cố định random seed

Nếu test sinh dữ liệu ngẫu nhiên, lưu seed và dùng generator có thể tái tạo. Seed cố định giúp debug; seed thay đổi có kiểm soát trong stress/property tests giúp mở rộng input coverage. Không dùng random để tạo ID duy nhất mà không ghi lại khi cần tái hiện.

### 10.3. Cô lập timezone và locale

Đặt timezone/locale rõ ràng cho test cần xác nhận format, rounding hoặc date boundary. Tránh phụ thuộc timezone mặc định của runner. Nếu mục tiêu là compatibility, chạy ma trận locale/timezone riêng và ghi cell đang kiểm tra.

## 11. Phân biệt chờ trạng thái với retry hành động

Polling condition chỉ nên đọc trạng thái. Retry action có thể tạo side effect lặp và làm test khó hiểu.

Ví dụ đúng:

```java
orderService.submit(command); // Gửi một lần.

await()
    .atMost(Duration.ofSeconds(8))
    .until(() -> orderRepository.statusOf(orderId)
        .filter(OrderStatus.CONFIRMED::equals)
        .isPresent());
```

Ví dụ nguy hiểm:

```java
await().until(() -> orderService.submit(command).isConfirmed());
```

Trong ví dụ thứ hai, mỗi lần poll có thể tạo thêm một đơn hàng. Nếu cần retry command, phải có idempotency key và policy riêng; không đặt side effect trong điều kiện chờ.

### 11.1. Eventual consistency cần chờ đúng read model

Nếu hệ thống dùng read replica hoặc projection bất đồng bộ, trạng thái có thể chưa xuất hiện ngay sau write. Test cần chờ điều kiện trên read model được công bố, với correlation/version để bảo đảm đang quan sát đúng update. Đừng tăng sleep vì độ trễ replica có thể biến thiên.

### 11.2. Không poll quá dày

Poll interval quá ngắn có thể gây tải không cần thiết lên database/service và làm tình trạng chậm nặng hơn. Chọn interval phù hợp với latency và chi phí query; dùng backoff nếu cần. Condition phải có deadline và query chỉ đọc phần dữ liệu liên quan.

## 12. Ví dụ hoàn chỉnh: test xử lý message bất đồng bộ

Giả sử API tạo shipment và phát `ShipmentRequested`; worker cập nhật trạng thái thành `SHIPPED`. Test cần chờ trạng thái của đúng shipment do test tạo.

```java
@Test
void shipmentIsMarkedShippedAfterWorkerProcessesEvent() {
    String testId = UUID.randomUUID().toString();
    Shipment shipment = shipmentFixtures.createPending(testId);

    shipmentService.requestShipment(
        shipment.id(),
        "test-" + testId
    );

    await()
        .alias("shipment " + shipment.id() + " to become SHIPPED")
        .atMost(Duration.ofSeconds(10))
        .pollInterval(Duration.ofMillis(150))
        .untilAsserted(() -> {
            assertEquals(
                Optional.of(ShipmentStatus.SHIPPED),
                shipmentRepository.findStatusById(shipment.id())
            );
        });
}
```

Đây là ví dụ minh họa; cần bảo đảm fixture tạo shipment riêng, command chỉ gửi một lần và worker xử lý message có correlation ID tương ứng. Trong teardown, đợi job terminal hoặc dừng worker fixture rồi mới xóa shipment. Nếu worker không hoàn tất, report cần giữ job/message ID và trạng thái cuối để phân tích.

## 13. Tìm nguyên nhân bằng evidence thay vì tăng sleep

Khi test fail không ổn định, thu thập dữ liệu đủ để xác định test đã chờ gì, dữ liệu nào được dùng và tài nguyên nào bị chia sẻ.

Nên lưu:

- Test ID, run ID, attempt ID, worker ID và test order seed.
- Fixture/data namespace và seed/random seed.
- Condition đã chờ, poll interval, deadline và số lần poll.
- Trạng thái quan sát được ở lần poll cuối.
- Job ID, message ID, correlation ID và trace ID nếu có.
- Thread dump hoặc active task khi timeout.
- Database connection/lock/transaction state khi liên quan.
- Browser console/network trace hoặc screenshot.
- Resource được tạo và trạng thái cleanup.

### 13.1. So sánh pass và fail

So sánh hai attempt trên cùng source/artifact:

- Test chạy ở worker nào và song song với test nào?
- Fixture ID/seed có giống nhau không?
- Điều kiện chờ mất bao lâu và trạng thái cuối khác nhau thế nào?
- Có message/job nào chưa hoàn tất không?
- Có cleanup chạy trước khi background task dừng không?
- Có resource contention hoặc connection pool exhaustion không?

Thay đổi một yếu tố mỗi lần để kiểm tra giả thuyết. Nếu đồng thời đổi timeout, fixture và concurrency, không thể biết thay đổi nào thực sự giải quyết lỗi.

### 13.2. Dùng repeated run để đo, không để che

Chạy lặp cùng test có thể giúp đo failure rate và phát hiện điều kiện hiếm. Ghi tổng số lần, pass/fail, seed, worker và cấu hình. Rerun pass không xóa failure ban đầu; nó là bằng chứng về tính không ổn định.

## 14. Chẩn đoán theo triệu chứng

| Triệu chứng | Nguyên nhân thường gặp | Cách xác minh |
|---|---|---|
| Fail ngay sau khi gửi request async | Đọc trạng thái trước khi worker hoàn tất. | Chờ terminal condition theo job/correlation ID. |
| Pass riêng, fail trong suite | Shared state, test order dependency hoặc cleanup thiếu. | Chạy đảo thứ tự, kiểm tra fixture owner và resource leak. |
| Fail khi CI tải cao | Timeout quá chặt, pool cạn hoặc contention. | Xem poll timeline, CPU/memory, DB pool và queue lag. |
| Test nhận record của test khác | ID cố định hoặc query thiếu filter. | Dùng namespace riêng và assert exact ID. |
| Test sau fail vì port/file đã tồn tại | Cleanup không chạy hoặc resource dùng chung. | Ghi owner, kiểm tra teardown và dùng port/temp path riêng. |
| Message xử lý hai lần | Redelivery hoặc test retry command không idempotent. | Kiểm tra message ID, delivery attempt và idempotency key. |
| `@Transactional` test vẫn để lại data | Worker chạy transaction trên thread khác. | Kiểm tra transaction boundary và cleanup theo namespace. |
| UI click trước khi button sẵn sàng | Chờ thời gian cố định hoặc locator mơ hồ. | Dùng locator ổn định và actionability/expect assertion. |
| Test timeout nhưng thread vẫn sống | Task bỏ qua interrupt hoặc executor không shutdown. | Thu thread dump và quản lý worker/process lifecycle. |
| Lỗi thay đổi theo timezone/ngày | Phụ thuộc clock/locale mặc định. | Inject clock và đặt timezone/locale rõ ràng. |

## 15. Anti-pattern cần tránh

| Anti-pattern | Hệ quả | Cách thay thế |
|---|---|---|
| Tăng `sleep` mỗi khi test fail | Test chậm hơn nhưng race vẫn tồn tại. | Chờ event/condition có deadline. |
| Poll bằng hành động tạo side effect | Tạo record/message/payment nhiều lần. | Thực hiện action một lần, poll read-only state. |
| Dùng record ID cố định | Test ghi đè hoặc đọc nhầm dữ liệu. | Namespace/UUID riêng cho invocation. |
| Chia sẻ mutable fixture | Test phụ thuộc thứ tự và chạy song song bị race. | Fixture mới hoặc immutable baseline. |
| Cleanup ngay sau HTTP 202 | Worker chưa đọc xong dữ liệu. | Đợi job terminal hoặc dừng worker trước cleanup. |
| Tin rằng test transaction rollback mọi thứ | Async worker commit transaction riêng. | Cleanup theo owner/namespace ở đúng boundary. |
| Dùng `Thread.sleep` để chờ UI | Phụ thuộc tốc độ máy và animation. | Locator assertion/actionability wait. |
| Nuốt `InterruptedException` | Task không dừng khi timeout/cancel. | Restore interrupt và kết thúc task. |
| Retry tới khi pass | Che flaky behavior và làm side effect trùng. | Retry có giới hạn, giữ attempt history. |
| Dùng lock toàn suite để né shared state | Mất concurrency và che lỗi thiết kế. | Cô lập resource; lock hẹp khi thật sự cần. |

## 16. Checklist sửa flaky test

### Đồng bộ hóa

- [ ] Test chờ điều kiện nghiệp vụ hoặc completion signal cụ thể.
- [ ] Mọi wait có deadline và timeout chẩn đoán được.
- [ ] Poll callback chỉ đọc state, không tạo side effect.
- [ ] Async task/future được await, cancel và shutdown đúng vòng đời.
- [ ] Interrupt không bị nuốt.
- [ ] UI test dùng locator/assertion chờ trạng thái thay vì sleep.

### Dữ liệu và fixture

- [ ] Mỗi invocation có namespace/ID riêng cho mutable data.
- [ ] Fixture tạo precondition đầy đủ, không phụ thuộc test trước.
- [ ] Shared baseline là immutable.
- [ ] Query lọc đúng ID/correlation của test.
- [ ] Transaction boundary được hiểu rõ, nhất là async worker.
- [ ] Cleanup chỉ xóa resource thuộc test và chạy sau khi task dừng.

### Concurrency và môi trường

- [ ] Không có static mutable state hoặc resource path/port dùng chung ngoài ý muốn.
- [ ] Test order/concurrency có thể tái hiện bằng seed.
- [ ] Clock, timezone, locale và random seed được kiểm soát.
- [ ] Dependency external được stub hoặc chạy trong sandbox phù hợp.
- [ ] Resource limit/pool phù hợp với số worker.

### Evidence và CI

- [ ] Report lưu attempt, worker, seed, fixture ID và trạng thái cuối.
- [ ] Khi timeout có last observed state và correlation IDs.
- [ ] Pass sau retry không xóa failure đầu tiên.
- [ ] Có số liệu flaky rate với denominator rõ.
- [ ] Quarantine có owner, issue, expiry và review.
- [ ] Test chạy riêng, theo suite và song song ở CI trước khi kết luận ổn định.

## 17. Duy trì tính ổn định trong CI/CD

Đưa helper chờ condition, fixture factory, data namespace và cleanup utility vào thư viện test dùng chung. Các helper phải có timeout mặc định hợp lý, thông báo lỗi nêu điều kiện chưa đạt và không tự retry side effect. Fixture factory cần ghi resource owner để cleanup có thể thu hồi chính xác.

Trong CI, theo dõi first-attempt pass rate, flaky rate, timeout phase, condition wait duration, retry count, test order seed, worker concurrency và cleanup failures. Khi test trở nên flaky, giữ raw attempt results và so sánh môi trường/fixture thay vì chỉ tăng timeout toàn suite.

Thực hiện chạy test song song và đảo thứ tự có kiểm soát để tìm shared state. Với test cần dependency thật, quản lý service/container theo lifecycle của run và chờ readiness bằng health condition. Khi test bị quarantine, vẫn chạy ở lane theo dõi nếu có thể và đặt owner/expiry; không để quarantine thành nơi chứa test lỗi vô thời hạn.

Một flaky test được sửa đúng khi nó chờ đúng tín hiệu, dùng dữ liệu thuộc về chính nó và kết thúc mọi tác vụ trước khi cleanup. Khi những điều kiện này được bảo đảm, tốc độ CI có thể thay đổi mà kết quả vẫn ổn định; timeout chỉ còn là hàng rào bảo vệ khi hệ thống thật sự không hoàn tất.
