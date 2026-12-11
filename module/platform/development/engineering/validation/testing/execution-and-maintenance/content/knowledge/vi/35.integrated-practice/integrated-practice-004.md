# Sửa test bất đồng bộ đang phụ thuộc vào sleep cố định

Test bất đồng bộ thường kiểm tra một hành động được khởi chạy ở thread khác, worker nền, message broker, scheduler, database hoặc trình duyệt. Hành động và kết quả quan sát không nhất thiết xảy ra cùng thời điểm. Một test dùng `Thread.sleep(1000)` để chờ thường có vẻ ổn trên máy cá nhân, nhưng có thể fail khi CI chậm, runner bận hoặc dependency phản hồi lâu hơn dự kiến. Tăng sleep lên vài giây chỉ làm test chậm hơn và vẫn không bảo đảm điều kiện đã hoàn tất.

**Cách sửa bền vững là đồng bộ theo tín hiệu hoặc điều kiện có ý nghĩa, với timeout hữu hạn và bằng chứng chẩn đoán khi hết hạn.** Test cần đợi đúng sự kiện hoặc trạng thái mà nó đang xác minh: future hoàn tất, message xuất hiện, record đạt trạng thái mong đợi, element trở nên tương tác được hoặc worker phát tín hiệu hoàn thành. Khoảng chờ chỉ là giới hạn tối đa để test không treo; nó không phải giả định về thời điểm hệ thống chắc chắn xong.

Bài thực hành này hướng dẫn nhận diện sleep cố định, tìm tín hiệu đồng bộ phù hợp, sửa test theo từng loại bất đồng bộ, đặt timeout và polling hợp lý, giữ failure evidence, dọn dẹp worker/resource và xác minh kết quả trong CI. Ví dụ dùng Java và JUnit 5, nhưng nguyên tắc áp dụng cho nhiều framework.

## 1. Bối cảnh thực hành

Giả sử API nhận yêu cầu tạo đơn hàng. API trả về ngay sau khi ghi nhận công việc; worker nền xử lý thanh toán và cập nhật order status. Test hiện tại gửi yêu cầu, đợi một giây rồi đọc database:

~~~java
@Test
void marksOrderAsPaid() throws Exception {
    OrderId orderId = checkoutApi.submitOrder(validRequest());

    Thread.sleep(1_000);

    Order order = orderRepository.findById(orderId).orElseThrow();
    assertEquals(OrderStatus.PAID, order.status());
}
~~~

Test có hai vấn đề:

- Nó giả định worker luôn hoàn tất trong một giây.
- Nó chỉ đọc database một lần, dù trạng thái có thể chưa được cập nhật.

Nếu worker hoàn tất sau 100 ms, test đã lãng phí gần một giây. Nếu worker cần 1,2 giây, test fail dù hệ thống hoạt động đúng. Khi tăng sleep lên 5 giây, test vẫn có thể fail khi broker hoặc database chậm hơn, đồng thời toàn suite chạy lâu hơn.

Mục tiêu sửa là chờ order đạt trạng thái PAID trong một khoảng tối đa đã định, và nếu không đạt thì báo rõ order ID, trạng thái cuối, build và thời gian đã chờ.

## 2. Phân biệt delay với synchronization

`Thread.sleep(duration)` chỉ làm thread hiện tại tạm ngừng. Nó không chứng minh worker khác đã chạy, event đã được publish, transaction đã commit hay UI đã render.

Synchronization cần một điều kiện có quan hệ trực tiếp với kết quả:

| Cơ chế | Test chờ điều gì? | Trường hợp phù hợp |
|---|---|---|
| Future/CompletionStage | Tác vụ bất đồng bộ hoàn tất | API trả về future |
| CountDownLatch | Một hoặc nhiều bước phát tín hiệu hoàn thành | Worker/test harness có hook đồng bộ |
| BlockingQueue.poll(timeout) | Message/event xuất hiện | Consumer test nhận event |
| Awaitility/condition polling | Trạng thái quan sát đạt predicate | Database eventual consistency, service state |
| Explicit UI wait | Element/state đạt điều kiện | Selenium/browser automation |
| Test-controlled scheduler/clock | Thời gian logic được tiến lên có kiểm soát | Retry, expiry, scheduled job |

Chọn tín hiệu gần nhất với behavior cần xác minh. Không chờ một tín hiệu nội bộ không chứng minh được kết quả bên ngoài mà test đang quan tâm.

## 3. Vì sao fixed sleep tạo flaky test?

Fixed sleep tạo ra một giả định thời gian ẩn. Thời gian thực tế của một tác vụ có thể thay đổi do:

- CPU contention và scheduling của runner.
- Garbage collection hoặc JVM warm-up.
- Network latency và retry.
- Queue backlog hoặc consumer rebalance.
- Database lock, commit và replication lag.
- Container startup và readiness.
- Browser rendering, animation và asynchronous request.
- Parallel tests dùng chung resource.
- Clock/timezone hoặc scheduler behavior.

Sleep quá ngắn gây failure ngẫu nhiên. Sleep quá dài làm tăng runtime và che dấu hiệu suất suy giảm. Cả hai đều khiến test cung cấp tín hiệu chất lượng kém.

## 4. Tìm và phân loại các sleep trong test

Tìm các lời gọi có thể đang được dùng để đồng bộ:

~~~bash
rg -n "Thread\.sleep|sleep\(" src/test
~~~

Không phải mọi sleep đều có cùng ý nghĩa. Phân loại từng trường hợp:

- Chờ một worker hoặc future hoàn tất.
- Chờ message hoặc event được nhận.
- Chờ database/eventual consistency.
- Chờ UI render hoặc animation.
- Chờ scheduler chạy.
- Chờ một khoảng thời gian để xác minh không có event.
- Cố ý kiểm tra behavior phụ thuộc thời gian.

Các trường hợp đầu thường có thể thay bằng tín hiệu hoặc condition. Với behavior phụ thuộc thời gian, nên kiểm soát clock/scheduler. Với negative assertion, cần một observation window có giới hạn và cách chứng minh event không xuất hiện trong cửa sổ đó; không thể kết luận “không bao giờ xảy ra” chỉ bằng một lần kiểm tra tức thời.

## 5. Thu thập evidence trước khi sửa

Trước khi thay đổi test, giữ lại dữ liệu giúp hiểu failure:

- Test ID, suite, run ID và attempt.
- Commit SHA, build ID và dependency versions.
- Thời gian từ khi submit đến khi test quan sát kết quả.
- Trạng thái order hoặc resource ở từng thời điểm.
- Worker log, queue offset/message ID và correlation ID.
- Database transaction/commit reference nếu có.
- Runner, parallelism và resource metrics.
- Sleep duration hiện tại.
- Lần fail/pass và retry history.

Chạy lại test không đồng nghĩa đã tìm ra nguyên nhân. Giữ attempt fail ban đầu, vì retry pass có thể che race condition hoặc timing issue.

## 6. Xác định điều kiện thành công trước khi chọn cách chờ

Viết rõ oracle của test. Trong ví dụ này:

- Trigger: submit order hợp lệ.
- Expected behavior: worker xử lý và order chuyển sang PAID.
- Observable condition: repository trả về order có status PAID.
- Maximum wait: ví dụ 5 giây theo SLA của test environment.
- Failure evidence: order ID, status cuối, thời gian chờ và correlation ID.

Không dùng một điều kiện yếu như “worker thread đã bắt đầu” nếu điều test cần là “order đã được lưu trạng thái PAID”. Tín hiệu bắt đầu chỉ chứng minh worker được schedule, không chứng minh nghiệp vụ hoàn tất.

## 7. Sửa bằng Awaitility cho trạng thái eventual consistency

Nếu test quan sát được trạng thái qua repository nhưng không có future hoặc event trực tiếp, condition polling là lựa chọn phù hợp. Awaitility là thư viện Java phổ biến để đợi một điều kiện đạt trong thời gian giới hạn.

Dependency Gradle minh họa:

~~~kotlin
dependencies {
    testImplementation("org.awaitility:awaitility:4.2.2")
}
~~~

Dependency Maven minh họa:

~~~xml
<dependency>
    <group>org.awaitility</group>
    <artifactId>awaitility</artifactId>
    <version>4.2.2</version>
    <scope>test</scope>
</dependency>
~~~

Ví dụ sửa test:

~~~java
import static org.awaitility.Awaitility.await;
import static org.assertj.core.api.Assertions.assertThat;

@Test
void marksOrderAsPaid() {
    OrderId orderId = checkoutApi.submitOrder(validRequest());

    await()
        .alias("order should become PAID: " + orderId)
        .atMost(Duration.ofSeconds(5))
        .pollInterval(Duration.ofMillis(100))
        .untilAsserted(() -> {
            Order order = orderRepository.findById(orderId).orElseThrow();
            assertThat(order.status()).isEqualTo(OrderStatus.PAID);
        });
}
~~~

Test kết thúc ngay khi assertion đạt. Nếu hết năm giây, Awaitility báo timeout và giữ exception/assertion gần nhất làm nguyên nhân. Timeout là giới hạn trên; polling interval là tần suất kiểm tra, không phải thời gian chờ cố định trước khi assertion.

## 8. Chọn timeout theo SLA và môi trường

Không chọn timeout chỉ bằng cách tăng số cho test xanh. Dựa trên:

- SLA hoặc contract của thao tác.
- Phân bố latency trong environment test.
- Thời gian startup/warm-up.
- Queue backlog và consumer capacity.
- CI runner chậm nhất được hỗ trợ.
- Thời gian test suite được phép sử dụng.
- Mức độ quan trọng của failure.

Timeout cần đủ rộng để hấp thụ biến động bình thường nhưng đủ ngắn để phát hiện regression. Có thể dùng timeout riêng theo loại thao tác: unit-level async rất ngắn, integration với broker/database dài hơn, UI end-to-end có thể cần thời gian lớn hơn.

Không đặt timeout vô hạn. Không dùng cùng một timeout mặc định cho mọi hệ thống nếu SLA khác nhau.

## 9. Chọn polling interval

Polling interval quyết định mức độ thường xuyên condition được kiểm tra:

- Interval quá nhỏ tạo tải không cần thiết lên database hoặc service.
- Interval quá lớn làm tăng độ trễ phát hiện condition và kéo dài test.
- Interval cần cân bằng với chi phí đọc trạng thái và thời gian phản hồi mong muốn.

Ví dụ 50–200 ms có thể phù hợp cho một repository test local nhẹ; environment có API/database nặng có thể cần interval dài hơn. Đây là giá trị khởi đầu để đo, không phải chuẩn chung.

Nếu có event hoặc future trực tiếp, ưu tiên chờ tín hiệu thay vì polling liên tục.

## 10. Đặt alias và giữ failure diagnostics

Một condition wait nên có tên mô tả:

~~~java
await()
    .alias("payment event for order " + orderId)
    .atMost(Duration.ofSeconds(8))
    .until(() -> paymentEvents.containsKey(orderId));
~~~

Khi timeout, thông báo cần giúp người điều tra biết đang chờ gì và resource nào liên quan. Có thể bổ sung log/diagnostic sau timeout:

~~~java
try {
    await()
        .alias("order status PAID: " + orderId)
        .atMost(Duration.ofSeconds(5))
        .until(() -> orderRepository.statusOf(orderId) == OrderStatus.PAID);
} catch (ConditionTimeoutException timeout) {
    log.info("Order {} final status: {}", orderId,
        orderRepository.statusOf(orderId));
    log.info("Correlation ID: {}", correlationId);
    throw timeout;
}
~~~

Diagnostic không được che exception gốc. Nếu đọc trạng thái cuối cũng lỗi, ghi lỗi phụ và vẫn giữ timeout ban đầu làm failure chính. Tránh đưa secret, token hoặc dữ liệu nhạy cảm vào log.

## 11. Dùng Future khi API cung cấp completion signal

Nếu production API trả về `CompletableFuture` hoặc `CompletionStage`, chờ future trực tiếp:

~~~java
@Test
void calculatesPriceAsynchronously() throws Exception {
    CompletableFuture<Price> result =
        pricingService.calculateAsync(validCart());

    Price price = result.get(3, TimeUnit.SECONDS);

    assertEquals(new BigDecimal("120.00"), price.total());
}
~~~

`get(timeout, unit)` có giới hạn thời gian và ném `TimeoutException` nếu tác vụ không hoàn tất. Test không cần ngủ rồi kiểm tra một biến shared.

Nếu API trả `CompletionStage`, có thể dùng `toCompletableFuture()` khi implementation hỗ trợ semantics đó. Không gọi `join()` không giới hạn trong test vì nó có thể treo vô thời hạn nếu worker không hoàn tất.

## 12. Phân biệt task completion với business completion

Future có thể hoàn tất khi request được enqueue, không phải khi business workflow đã kết thúc. Xem contract của future:

- Future hoàn tất khi công việc được nhận?
- Khi worker xử lý xong?
- Khi database commit?
- Khi event được publish?
- Khi downstream consumer xử lý xong?

Test cần đợi đúng mốc mà nó xác minh. Nếu future chỉ xác nhận enqueue, sau `get()` vẫn có thể cần đợi trạng thái nghiệp vụ hoặc event consumer. Không suy diễn semantics từ tên method như `submitAsync`.

## 13. Dùng CountDownLatch khi test có completion hook

Khi test harness kiểm soát được callback hoặc listener, CountDownLatch cung cấp tín hiệu một lần:

~~~java
@Test
void invokesCompletionListener() throws Exception {
    CountDownLatch completed = new CountDownLatch(1);
    AtomicReference<Result> result = new AtomicReference<>();

    service.startAsync(input, value -> {
        result.set(value);
        completed.countDown();
    });

    assertTrue(completed.await(3, TimeUnit.SECONDS),
        "completion callback was not invoked");

    assertEquals(Result.SUCCESS, result.get());
}
~~~

`await(timeout, unit)` trả về false nếu hết hạn. Assertion cần nêu rõ callback không được gọi. `AtomicReference` giúp chia sẻ kết quả giữa thread callback và thread test với visibility phù hợp.

Không tạo latch rồi gọi `countDown()` ngay sau khi khởi chạy tác vụ; điều đó chỉ xác nhận test đã chạy đến dòng đó, không chứng minh worker hoàn tất.

## 14. Không dùng CountDownLatch để kiểm tra sai tầng

Nếu callback chỉ là chi tiết nội bộ nhưng behavior cần xác minh là dữ liệu đã persist hoặc event đã được consumer nhận, latch có thể là tín hiệu quá sớm. Đặt synchronization boundary gần nhất với oracle.

Ví dụ, callback “request accepted” không tương đương với “payment settled”. Test settlement nên chờ payment state/event có contract tương ứng. Nếu không có tín hiệu quan sát, hãy tạo test seam hoặc probe phù hợp thay vì thêm delay.

## 15. Dùng BlockingQueue để chờ message/event

Với message consumer trong test, queue có thể nhận event và đợi có timeout:

~~~java
@Test
void publishesOrderPaidEvent() throws Exception {
    BlockingQueue<OrderPaidEvent> received = new LinkedBlockingQueue<>();
    subscription = eventBus.subscribe(OrderPaidEvent.class, received::offer);

    OrderId orderId = checkoutApi.submitOrder(validRequest());

    OrderPaidEvent event = received.poll(5, TimeUnit.SECONDS);

    assertNotNull(event, "OrderPaidEvent was not received within 5 seconds");
    assertEquals(orderId, event.orderId());
}
~~~

`poll(timeout, unit)` vừa chờ vừa trả về null khi hết hạn. Nó phù hợp hơn việc sleep rồi đọc một list có thể chưa được cập nhật.

Đăng ký subscriber trước khi trigger để tránh bỏ lỡ event. Dùng correlation ID hoặc order ID để chọn đúng message, đặc biệt khi nhiều test chạy song song.

## 16. Lọc event theo correlation ID

Queue dùng chung có thể nhận event của test khác. Không lấy message đầu tiên rồi mặc định nó thuộc test hiện tại.

Có thể chờ đến khi nhận đúng correlation:

~~~java
OrderPaidEvent matching = await()
    .atMost(Duration.ofSeconds(5))
    .until(() -> receivedEvents.stream()
        .filter(event -> event.orderId().equals(orderId))
        .findFirst()
        .orElse(null), Objects::nonNull);
~~~

Trong hệ thống chạy song song, tốt hơn nên dùng queue/subscription riêng cho từng test hoặc một consumer phân phối event theo key. Xác định cách xóa event đã tiêu thụ và cách unsubscribe để không giữ listener giữa các test.

## 17. Chờ database eventual consistency

Một thao tác có thể commit ở primary nhưng test đọc replica hoặc projection được cập nhật sau. Nếu contract cho phép eventual consistency, test cần chờ trạng thái quan sát đạt condition.

~~~java
await()
    .alias("customer projection should contain the new email")
    .atMost(Duration.ofSeconds(6))
    .pollInterval(Duration.ofMillis(150))
    .untilAsserted(() -> {
        CustomerView view = customerReadModel.find(customerId);
        assertThat(view.email()).isEqualTo(expectedEmail);
    });
~~~

Đọc đúng read model mà consumer sử dụng. Không đọc trực tiếp primary để chứng minh projection đã cập nhật nếu test đang kiểm tra consistency của projection. Timeout nên dựa trên consistency target của hệ thống.

## 18. Không polling bằng điều kiện yếu hoặc không ổn định

Predicate nên kiểm tra đúng expected state và an toàn khi gọi nhiều lần. Tránh predicate có side effect:

~~~java
// Không tốt: mỗi lần polling lại tạo thêm một order.
await().until(() -> checkoutApi.submitOrder(request()) != null);
~~~

Thay vào đó, trigger một lần rồi polling resource đã tạo:

~~~java
OrderId orderId = checkoutApi.submitOrder(request());
await().until(() -> orderRepository.statusOf(orderId) == OrderStatus.PAID);
~~~

Predicate không nên mutate dữ liệu, gửi lại command, tăng counter hoặc consume message ngoài ý muốn. Nếu đọc có side effect như queue poll, hãy dùng cơ chế nhận message rõ ràng thay vì lặp cùng thao tác không kiểm soát.

## 19. Chờ nhiều điều kiện có quan hệ

Một workflow có thể cần nhiều điều kiện: order PAID và event đã được publish. Có thể chờ cả hai trong một assertion:

~~~java
await()
    .atMost(Duration.ofSeconds(8))
    .untilAsserted(() -> {
        assertThat(orderRepository.statusOf(orderId))
            .isEqualTo(OrderStatus.PAID);
        assertThat(eventStore.containsOrderPaid(orderId))
            .isTrue();
    });
~~~

Chỉ làm vậy nếu hai điều kiện cùng thuộc behavior test đang xác minh. Nếu một điều kiện phụ thuộc hệ thống khác và cần chẩn đoán riêng, tách thành hai waits có alias rõ để biết bước nào timeout.

Không làm một wait tổng quát che giấu điều kiện nào đã đạt và điều kiện nào chưa đạt.

## 20. Selenium: dùng explicit wait cho UI

UI test không nên sleep sau click để đoán lúc trang hoàn tất:

~~~java
driver.findElement(By.id("submit")).click();
Thread.sleep(2_000);
assertEquals("Completed", driver.findElement(By.id("status")).getText());
~~~

Dùng WebDriverWait với condition:

~~~java
driver.findElement(By.id("submit")).click();

WebDriverWait wait = new WebDriverWait(driver, Duration.ofSeconds(8));
WebElement status = wait.until(
    ExpectedConditions.visibilityOfElementLocated(By.id("status"))
);

assertEquals("Completed", status.getText());
~~~

Chọn condition phù hợp: visibility, clickability, text, URL, attribute hoặc stale element replacement. `visibility` không đảm bảo element đã tương tác được; nếu test cần click tiếp, chờ `elementToBeClickable`.

## 21. Tránh trộn implicit wait và explicit wait tùy tiện

Selenium implicit wait ảnh hưởng mọi lần tìm element; explicit wait chờ một condition cụ thể. Trộn hai cơ chế có thể làm tổng thời gian chờ khó dự đoán và timeout kéo dài hơn mong đợi.

Ưu tiên một policy nhất quán, thường là explicit wait cho các state transition. Giữ implicit wait ở mức không gây cộng dồn ngoài ý muốn theo hướng dẫn framework đang dùng. Không thêm sleep sau explicit wait vì condition đã chứng minh trạng thái mong muốn.

## 22. Chờ animation và network theo tín hiệu UI

Một UI có thể hiển thị element trước khi animation kết thúc hoặc request nền hoàn tất. Chọn condition phản ánh khả năng người dùng thực sự thao tác:

- Spinner biến mất.
- Button enabled.
- Modal đóng.
- Text/status đạt giá trị mong đợi.
- Loading state chuyển sang ready.
- Request quan trọng hoàn tất nếu framework hỗ trợ quan sát network.

Tránh chờ một thời lượng animation hard-code. Nếu ứng dụng có state attribute hoặc accessibility signal, dùng nó làm condition. Nếu animation là behavior cần test, dùng clock/scheduler có thể điều khiển trong test hoặc assert transition theo contract thay vì delay ngẫu nhiên.

## 23. Với scheduled job, điều khiển scheduler thay vì đợi thời gian thật

Nếu test cần kiểm tra job chạy sau một khoảng thời gian, việc sleep lâu trong test không cần thiết. Tách logic thời gian khỏi scheduler thật:

- Inject `Clock` để kiểm soát thời điểm hiện tại.
- Dùng scheduler test hoặc virtual time nếu framework hỗ trợ.
- Gọi trigger method trực tiếp khi mục tiêu là kiểm tra job behavior.
- Dùng integration test riêng để xác minh wiring/schedule thực tế.

Không giả lập thời gian cho test mà mục tiêu chính là xác minh cấu hình cron trong production nếu việc schedule thật là requirement. Khi đó cần một integration test có thời gian chạy giới hạn và evidence rõ.

## 24. Negative assertion: xác minh điều không xảy ra

Một test có thể cần chứng minh không có message hoặc side effect trong một khoảng quan sát. Không thể kết luận điều đó bằng cách kiểm tra ngay sau trigger, vì event có thể đến muộn.

Cách tiếp cận:

- Xác định observation window theo contract.
- Dùng queue/listener có timeout để quan sát event.
- Nếu có event trong cửa sổ, fail ngay.
- Nếu hết cửa sổ không có event, pass với phạm vi kết luận rõ.
- Dọn subscription sau assertion.

Ví dụ:

~~~java
OrderCancelledEvent event =
    cancellationEvents.poll(500, TimeUnit.MILLISECONDS);

assertNull(event, "No cancellation event should be published");
~~~

Câu kết luận chỉ áp dụng cho cửa sổ 500 ms và điều kiện môi trường đã chọn. Không viết thông điệp “event never occurs” nếu test chỉ quan sát một khoảng thời gian hữu hạn.

## 25. Đặt timeout ở đúng tầng

Có thể tồn tại nhiều timeout:

- Timeout của operation/future.
- Timeout của condition wait.
- Timeout của HTTP client hoặc database query.
- Timeout của test method.
- Timeout của test task/pipeline job.

Timeout ngoài cùng nên lớn hơn timeout nội bộ cộng thời gian cleanup/diagnostics hợp lý. Nếu test framework timeout ngắn hơn Awaitility, framework có thể ngắt test trước khi condition wait cung cấp thông báo hữu ích.

Đừng đặt timeout quá lớn ở mọi tầng. Ghi rõ timeout nào bảo vệ behavior nào và tránh retry lồng retry làm thời gian thực tế khó dự đoán.

## 26. Cleanup worker, listener và resource khi timeout

Test timeout không có nghĩa worker tự dừng. Khi test fail, worker có thể tiếp tục ghi database hoặc publish event và ảnh hưởng test kế tiếp.

Cleanup cần:

- Unsubscribe listener.
- Cancel future/task nếu API hỗ trợ và cancellation semantics an toàn.
- Shutdown executor do test tạo.
- Xóa fixture theo namespace của test.
- Đóng browser, client và container.
- Chờ worker dừng trong giới hạn.
- Giữ log/evidence trước khi xóa resource cần điều tra.

Dùng `try/finally`, JUnit extension hoặc resource abstraction để cleanup luôn chạy. Không gọi `shutdownNow()` một cách mù quáng nếu task đang giữ shared resource; hiểu interrupt handling của worker.

## 27. Ví dụ quản lý ExecutorService an toàn

~~~java
@Test
void backgroundTaskCompletes() throws Exception {
    ExecutorService executor = Executors.newSingleThreadExecutor();

    try {
        Future<String> future = executor.submit(() -> {
            return service.process(input());
        });

        String result = future.get(3, TimeUnit.SECONDS);

        assertEquals("DONE", result);
    } finally {
        executor.shutdown();
        if (!executor.awaitTermination(1, TimeUnit.SECONDS)) {
            executor.shutdownNow();
            assertTrue(executor.awaitTermination(1, TimeUnit.SECONDS),
                "Executor did not terminate");
        }
    }
}
~~~

Nếu executor là shared test fixture, không shutdown nó ở từng test; lifecycle owner phải đóng sau scope tương ứng. Không nuốt interruption. Nếu thread test bị interrupt, khôi phục interrupt flag và kết thúc phù hợp.

## 28. Phân biệt timeout với retry

Timeout là giới hạn chờ condition. Retry là thực hiện lại một operation hoặc test. Không thay timeout bằng cách gọi lại command nhiều lần.

Ví dụ nguy hiểm:

~~~java
await().until(() -> checkoutApi.submitOrder(request()).isAccepted());
~~~

Mỗi lần polling lại có thể tạo một order mới. Trigger operation một lần, giữ ID, sau đó chỉ poll trạng thái của cùng resource.

Chỉ retry command khi operation idempotent hoặc có idempotency key và retry policy được định nghĩa. Test không nên vô tình tạo side effect lặp chỉ để chờ kết quả.

## 29. Tránh biến retry thành cách che flaky test

Nếu test fail lần đầu rồi pass khi retry, giữ lại cả hai kết quả. Retry có thể hữu ích để chẩn đoán hoặc theo policy, nhưng không chứng minh race đã được sửa.

Khi test cần retry condition, condition phải là quan sát lặp lại an toàn. Không retry toàn test để che lỗi setup, shared state hoặc product race. Đo tần suất timeout và theo dõi xu hướng sau khi thay fixed sleep.

## 30. Viết helper wait có ý nghĩa

Nếu nhiều test lặp cùng condition, tạo helper theo domain:

~~~java
public final class OrderAwaiter {
    private final OrderRepository orders;

    public OrderAwaiter(OrderRepository orders) {
        this.orders = orders;
    }

    public Order waitUntilPaid(OrderId orderId) {
        AtomicReference<Order> observed = new AtomicReference<>();

        await()
            .alias("order " + orderId + " should become PAID")
            .atMost(Duration.ofSeconds(5))
            .until(() -> {
                Order order = orders.findById(orderId).orElse(null);
                observed.set(order);
                return order != null && order.status() == OrderStatus.PAID;
            });

        return observed.get();
    }
}
~~~

Helper cần làm rõ condition, timeout và failure diagnostics. Không tạo một `waitForEverything()` nhận lambda tùy ý rồi giấu timeout mặc định hoặc nuốt exception. Giữ timeout có thể cấu hình theo test nếu SLA khác nhau.

## 31. Polling exception: phân biệt trạng thái chưa sẵn sàng với lỗi thật

Trong polling, một số trạng thái trung gian là bình thường: record chưa tồn tại, projection chưa cập nhật. Nhưng lỗi kết nối database, permission denied hoặc schema mismatch có thể là failure thật.

Không bắt mọi exception rồi trả false. Làm vậy sẽ biến lỗi hạ tầng rõ ràng thành timeout khó chẩn đoán. Chỉ xem những trạng thái dự kiến là “chưa đạt” như null/not-found tạm thời; để exception không mong đợi fail ngay và giữ stacktrace.

Nếu thư viện polling có cấu hình ignore exception, chỉ ignore loại exception đã phân tích và có lý do cụ thể.

## 32. Không poll quá dày lên dependency thật

Polling database hoặc API liên tục có thể tạo tải phụ và làm chậm chính tác vụ đang chờ. Đặc biệt trong CI parallel, hàng trăm test cùng poll một service có thể tạo feedback loop.

Biện pháp:

- Chọn poll interval phù hợp.
- Poll đúng record/key, tránh query toàn bảng.
- Dùng event/webhook/future nếu có.
- Hạn chế số lần gọi remote.
- Thêm jitter/backoff nếu dependency có rate limit và thư viện hỗ trợ.
- Theo dõi poll count và wait duration.
- Không dùng production endpoint cho polling test nếu không được phép.

Polling là cơ chế quan sát, không nên trở thành tải chính của test suite.

## 33. Kiểm tra visibility và memory ordering

Khi thread worker cập nhật shared state, test cần dùng primitive có memory visibility đúng. Các biến plain không đồng bộ có thể khiến thread test không nhìn thấy update dù worker đã ghi.

Ưu tiên:

- `Future.get()` để nhận kết quả task.
- `CountDownLatch` hoặc semaphore có happens-before semantics.
- `BlockingQueue` cho handoff message.
- `AtomicReference`/`AtomicBoolean` khi chia sẻ trạng thái.
- Concurrent collection phù hợp.

Tránh dùng mutable ArrayList hoặc boolean thường được nhiều thread đọc/ghi mà không synchronization. Nếu state được đọc qua database/service, tuân theo consistency contract của nguồn đó.

## 34. Bảo đảm test isolation và correlation

Một test bất đồng bộ có thể để worker chạy muộn sau khi test đã fail. Điều này dễ gây cross-test contamination.

Dùng:

- Unique order/customer/test ID.
- Correlation ID riêng cho invocation.
- Queue/topic/subscription riêng hoặc filter theo key.
- Database namespace hoặc transaction isolation phù hợp.
- Temporary resource có owner.
- Cleanup chỉ xóa dữ liệu của test hiện tại.

Không dùng ID cố định dùng chung khi suite chạy song song. Nếu cần test deterministic, ID có thể được tạo từ test context hoặc injected generator.

## 35. Ví dụ thực hành đầy đủ: trước và sau

**Trước khi sửa**

~~~java
@Test
void orderIsPaidAfterSubmission() throws Exception {
    OrderId orderId = checkoutApi.submitOrder(validRequest());

    Thread.sleep(2_000);

    Order order = orderRepository.findById(orderId).orElseThrow();
    assertEquals(OrderStatus.PAID, order.status());
}
~~~

**Sau khi sửa**

~~~java
@Test
void orderIsPaidAfterSubmission() {
    String correlationId = UUID.randomUUID().toString();
    OrderId orderId = checkoutApi.submitOrder(
        validRequest().withCorrelationId(correlationId)
    );

    AtomicReference<Order> lastObserved = new AtomicReference<>();

    try {
        await()
            .alias("order " + orderId + " should become PAID")
            .atMost(Duration.ofSeconds(5))
            .pollInterval(Duration.ofMillis(100))
            .until(() -> {
                Order order = orderRepository.findById(orderId).orElse(null);
                lastObserved.set(order);
                return order != null && order.status() == OrderStatus.PAID;
            });
    } catch (ConditionTimeoutException timeout) {
        Order finalOrder = lastObserved.get();
        log.error("Timed out waiting for order {}. Last observed status: {}. Correlation: {}",
            orderId,
            finalOrder == null ? "NOT_FOUND" : finalOrder.status(),
            correlationId);
        throw timeout;
    }

    assertThat(orderRepository.findById(orderId).orElseThrow().status())
        .isEqualTo(OrderStatus.PAID);
}
~~~

Test trigger một lần, chờ condition trên cùng order và giữ trạng thái cuối khi timeout. Trong code thực tế, có thể trả object quan sát từ helper để tránh đọc repository thêm lần nữa. Đảm bảo diagnostic không che exception gốc.

## 36. Phân tích failure sau khi thay sleep

Nếu test vẫn timeout, không lập tức tăng timeout. Kiểm tra theo thứ tự:

1. Trigger có được gửi đúng một lần không?
2. Worker có nhận được job/message không?
3. Consumer có đang chạy và healthy không?
4. Có lỗi deserialize hoặc validation không?
5. Transaction có commit không?
6. Test đang đọc đúng database/schema/read model không?
7. Condition có kiểm tra đúng state không?
8. Correlation ID có trùng với resource không?
9. Worker có bị block bởi lock hoặc shared resource không?
10. Timeout có phù hợp với SLA và CI runner không?

Phân biệt test timeout do điều kiện chưa đạt với test timeout do query/poll call bị treo. Mỗi lần polling nên có timeout ở client layer nếu query remote có thể block.

## 37. Đo và chọn timeout bằng dữ liệu

Thu thập wait duration qua nhiều lần chạy:

- Median và percentile cao (ví dụ p95/p99).
- Timeout rate.
- Poll count.
- Thời gian trigger đến worker start.
- Thời gian worker start đến commit.
- Thời gian commit đến read model visibility.
- Khác biệt local/CI và theo runner class.

Dùng dữ liệu để đặt timeout có headroom phù hợp với môi trường và SLA. Nếu p99 tăng dần, điều đó có thể là performance regression hoặc queue backlog; đừng chỉ nới timeout để che xu hướng.

## 38. Tích hợp vào JUnit 5

JUnit 5 có thể đặt timeout ở test method như một lớp bảo vệ ngoài:

~~~java
@Test
@Timeout(value = 10, unit = TimeUnit.SECONDS)
void processesOrderWithinExpectedWindow() {
    // Trigger một lần và chờ condition có timeout riêng.
}
~~~

Timeout method nên lớn hơn condition timeout cộng thời gian assertion/cleanup hợp lý. Nếu method timeout cắt ngang trước condition timeout, diagnostics từ Awaitility có thể không được ghi. Cấu hình executor và cleanup để không để thread nền sống sau khi test kết thúc.

Không xem `@Timeout` là synchronization mechanism. Nó chỉ giới hạn tổng thời gian test method.

## 39. Kiểm tra test sau refactor

Sau khi thay sleep:

- Chạy test đơn lẻ nhiều lần.
- Chạy test trong suite liên quan.
- Chạy với parallelism giống CI.
- Chạy trên runner/environment hỗ trợ.
- Kiểm tra không còn fixed sleep dùng để chờ behavior đó.
- Kiểm tra timeout failure có thông tin hữu ích.
- Kiểm tra worker/listener/resource được cleanup.
- Kiểm tra test không tạo side effect lặp.
- So sánh runtime trước/sau.
- Giữ report và attempt history.

Không chỉ chạy một lần rồi kết luận đã hết flaky. Repeated runs và CI evidence mới giúp xác nhận test không còn phụ thuộc vào timing may rủi.

## 40. Tích hợp CI/CD và xử lý khi timeout

CI report nên giữ:

- Test ID và attempt.
- Commit/build/dependency version.
- Timeout limit và elapsed duration.
- Poll interval và số lần poll nếu có.
- Trigger/correlation/resource ID.
- Last observed state.
- Worker/consumer logs và exception.
- Runner, parallelism và environment.
- Cleanup result.

Nếu timeout là do product behavior chậm hơn SLA, xử lý như defect/performance issue. Nếu do test harness hoặc dependency môi trường, phân loại rõ và tạo action phù hợp. Không quarantine test chỉ vì đã timeout sau refactor; cần evidence để xác định root cause và đánh giá coverage risk.

## 41. Anti-pattern khi đồng bộ test bất đồng bộ

| Anti-pattern | Vì sao có vấn đề | Cách sửa |
|---|---|---|
| Sleep một khoảng cố định rồi assert | Đoán thời điểm hoàn tất | Chờ signal/condition |
| Tăng sleep để giảm failure | Chậm hơn nhưng vẫn flaky | Xác định SLA và observable state |
| Future không timeout | Có thể treo test vô hạn | `get(timeout, unit)` |
| Polling tạo lại command | Side effect lặp | Trigger một lần, poll cùng resource |
| Bắt mọi exception rồi trả false | Che lỗi thật thành timeout | Chỉ xử lý trạng thái trung gian dự kiến |
| Poll quá thường xuyên | Tạo tải lên service/database | Chọn interval hoặc event signal |
| Dùng event đầu tiên từ queue chung | Nhận nhầm event của test khác | Correlation ID và isolated subscription |
| Cleanup không dừng worker | Test sau bị nhiễm state | Cancel/close/unsubscribe có lifecycle |
| Retry test để pass | Che race và failure ban đầu | Giữ attempt, sửa synchronization |
| Timeout quá rộng | Kéo dài feedback và che regression | Dựa trên SLA/latency evidence |

## 42. Checklist sửa test fixed sleep

~~~markdown
# Async test synchronization checklist

## Understand the behavior
- [ ] Trigger và expected outcome được xác định rõ
- [ ] Observable condition/signal chứng minh đúng behavior
- [ ] Phân biệt task accepted với business operation completed
- [ ] Đã giữ failure evidence và attempt history

## Replace fixed delay
- [ ] Dùng Future/latch/queue/event/condition/explicit UI wait phù hợp
- [ ] Trigger operation đúng một lần
- [ ] Predicate không có side effect
- [ ] Event được lọc theo correlation/resource ID
- [ ] Không dùng sleep làm synchronization

## Timeout and diagnostics
- [ ] Có timeout hữu hạn theo SLA/environment
- [ ] Poll interval phù hợp với chi phí quan sát
- [ ] Timeout báo test/resource/condition đang chờ
- [ ] Last observed state và correlation ID được giữ
- [ ] Exception thật không bị nuốt thành timeout

## Isolation and cleanup
- [ ] Worker/future có cancellation/termination strategy
- [ ] Listener/subscription được đóng
- [ ] Test data và resource có namespace riêng
- [ ] Cleanup chạy khi assertion fail hoặc timeout
- [ ] Không để worker muộn ảnh hưởng test kế tiếp

## CI validation
- [ ] Chạy lặp lại test đơn lẻ và trong suite
- [ ] Kiểm tra parallel execution
- [ ] Kiểm tra runtime và timeout rate
- [ ] Evidence đủ để phân biệt product/test/infra failure
~~~

## 43. Nguyên tắc kết luận

Sửa test bất đồng bộ phụ thuộc vào sleep cố định bằng cách xác định đúng behavior cần chờ, rồi đồng bộ theo signal hoặc condition có thể quan sát. Dùng future khi task có completion contract, latch khi test có callback, queue khi chờ event, condition polling khi trạng thái eventual consistency cần được quan sát và explicit wait cho UI.

Mỗi wait cần timeout hữu hạn, alias/diagnostics rõ, predicate an toàn khi gọi nhiều lần và cleanup cho worker/resource. Trigger command chỉ thực hiện một lần; giữ correlation ID, last observed state và attempt history để phân tích timeout. Timeout là giới hạn tối đa, không phải dự đoán thời điểm hoàn tất. Với behavior phụ thuộc thời gian, điều khiển clock hoặc scheduler thay vì ngủ theo wall clock.

Chuỗi thực hành nên duy trì từ **trigger → observable signal/condition → bounded wait → assertion → diagnostic evidence on timeout → cleanup → repeated/CI validation**. Khi test chờ điều kiện thực sự cần kiểm tra, nó chạy nhanh khi hệ thống phản hồi nhanh, vẫn có giới hạn khi hệ thống chậm và cung cấp failure có thể điều tra.

