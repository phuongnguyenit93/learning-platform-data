# Awaitility hoặc cơ chế polling có giới hạn để chờ phục hồi

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích vì sao kiểm thử phục hồi cần chờ trạng thái cuối cùng thay vì giả định hệ thống sẵn sàng ngay sau một thao tác.
- Dùng Awaitility để chờ điều kiện bất đồng bộ với timeout, poll interval và thông tin chẩn đoán rõ ràng.
- Xây dựng cơ chế polling thay thế có deadline hữu hạn dựa trên monotonic clock.
- Chọn điều kiện phục hồi phản ánh luồng nghiệp vụ, dữ liệu và SLI/SLO thay vì chỉ kiểm tra health endpoint.
- Tránh retry side effect, bỏ qua exception quá rộng hoặc tạo tải polling làm trầm trọng sự cố.
- Đánh giá kết quả chờ theo timeout, RTO và tiêu chí ổn định sau phục hồi.

## 1. Vì sao cần chờ có giới hạn khi kiểm thử phục hồi

Trong hệ thống phân tán, một thao tác khôi phục thường không hoàn tất tức thì. Sau khi database failover, endpoint mới có thể đã nhận kết nối nhưng replica vẫn đang đồng bộ. Sau khi restart một service, readiness có thể chuyển sang healthy trước khi cache được làm nóng hoặc consumer xử lý hết backlog. Sau khi gỡ fault injection, một số request cũ vẫn đang retry hoặc queue còn dữ liệu tồn đọng.

Nếu kiểm thử gọi một lần rồi kiểm tra ngay, nó có thể thất bại do trạng thái trung gian hợp lệ. Nếu dùng `Thread.sleep()` cố định, test có thể chờ quá lâu khi hệ thống phục hồi nhanh hoặc vẫn kiểm tra quá sớm khi hệ thống phục hồi chậm. Một bài kiểm thử reliability cần đợi tới khi điều kiện mong muốn thực sự đúng, nhưng phải có giới hạn thời gian để không treo vô hạn.

Đó là vai trò của **polling có giới hạn**:

1. Thực hiện hành động gây ra chuyển đổi trạng thái một lần.
2. Đọc trạng thái quan sát được theo chu kỳ.
3. Kết thúc ngay khi điều kiện đạt.
4. Thất bại rõ ràng khi hết deadline.
5. Khi thất bại, cung cấp đủ dữ liệu để biết trạng thái nào chưa phục hồi.

Awaitility là thư viện Java hỗ trợ chờ điều kiện bất đồng bộ theo cách này. Có thể dùng một vòng polling tự viết nếu không thể thêm thư viện, nhưng vẫn cần giữ các nguyên tắc về deadline, interval, exception và chẩn đoán.

## 2. Phân biệt hành động, trạng thái trung gian và điều kiện phục hồi

Một lỗi thường gặp là lặp lại hành động trong mỗi vòng polling. Ví dụ, test gọi `restartDatabase()` mỗi lần kiểm tra database đã sẵn sàng hay chưa. Điều đó có thể khiến hệ thống không bao giờ ổn định.

Hãy tách ba phần:

- **Action:** thao tác bắt đầu quá trình phục hồi, chẳng hạn gỡ fault, promote replica hoặc restart instance. Thường chỉ thực hiện một lần.
- **Observation:** thao tác đọc trạng thái hiện tại, chẳng hạn lấy leader, đọc replication lag hoặc truy vấn transaction theo ID. Có thể lặp lại nếu an toàn.
- **Assertion:** điều kiện phải đúng trước khi test tiếp tục, chẳng hạn leader mới nhận ghi thành công và dữ liệu đã xác nhận vẫn tồn tại.

Ví dụ luồng failover:

```text
Ghi nhận transaction watermark
             |
             v
Kích hoạt failover một lần
             |
             v
Polling trạng thái topology / leader
             |
             v
Leader mới được xác nhận?
       |             |
      Chưa           Có
       |             |
       v             v
  Chờ lần sau    Kiểm tra ghi/đọc nghiệp vụ
                       |
                       v
              Replication và dữ liệu đúng?
                 |           |
                Chưa         Có
                 |           |
                 v           v
             Tiếp tục      Kết thúc PASS
              polling
```

Điều kiện phục hồi cần được định nghĩa theo hợp đồng của dịch vụ. “Process đang chạy”, “HTTP 200” hoặc “pod Ready” có thể là tín hiệu cần thiết, nhưng thường chưa đủ để chứng minh luồng nghiệp vụ hoạt động đúng.

## 3. Dùng Awaitility cho điều kiện bất đồng bộ

### 3.1 Cấu trúc cơ bản

Trong Java, Awaitility cho phép khai báo timeout tối đa, khoảng cách giữa các lần kiểm tra và điều kiện cần đạt. Ví dụ dưới đây dùng Awaitility 4.x cùng AssertJ:

```java
import static org.awaitility.Awaitility.await;
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;

await()
    .alias("database becomes ready after failover")
    .pollInterval(Duration.ofMillis(200))
    .atMost(Duration.ofSeconds(15))
    .untilAsserted(() ->
        assertThat(databaseClient.isReady()).isTrue()
    );
```

Test kiểm tra `databaseClient.isReady()` lặp lại mỗi khoảng polling cho đến khi assertion thành công hoặc hết 15 giây. Khi điều kiện đạt sớm, test tiếp tục ngay, không phải chờ hết toàn bộ timeout.

`alias` đặt tên cho điều kiện đang chờ, giúp thông báo timeout dễ nhận biết hơn. Timeout phải hữu hạn và phù hợp với thời gian phục hồi mà kịch bản cho phép.

### 3.2 `until` và `untilAsserted`

Hai dạng thường dùng:

- `until(...)` dùng khi có một biểu thức trả về boolean hoặc một giá trị có thể kiểm tra.
- `untilAsserted(...)` dùng khi muốn chạy assertion trong mỗi lần đánh giá; assertion thất bại thì tiếp tục chờ đến khi đạt hoặc hết timeout.

Ví dụ với điều kiện boolean:

```java
await()
    .atMost(Duration.ofSeconds(10))
    .pollInterval(Duration.ofMillis(250))
    .until(() -> healthClient.isServing());
```

Ví dụ kiểm tra dữ liệu đã được đồng bộ:

```java
await()
    .alias("replica catches up to recovery watermark")
    .atMost(Duration.ofSeconds(30))
    .pollInterval(Duration.ofMillis(500))
    .untilAsserted(() -> {
        long appliedPosition = replicaClient.lastAppliedPosition();
        assertThat(appliedPosition).isGreaterThanOrEqualTo(targetPosition);
    });
```

Nếu điều kiện trả về false hoặc assertion chưa đạt, polling tiếp tục. Khi viết condition, hãy giữ mỗi lần đánh giá ngắn và có timeout riêng cho lời gọi mạng hoặc truy vấn bên trong.

### 3.3 Chờ trạng thái duy trì ổn định

Một điều kiện chỉ đúng thoáng qua chưa chắc chứng minh hệ thống đã phục hồi. Ví dụ, readiness có thể bật rồi tắt khi dependency tiếp tục chập chờn. Có thể yêu cầu điều kiện duy trì đúng trong một khoảng thời gian:

```java
await()
    .alias("service remains healthy")
    .during(Duration.ofSeconds(3))
    .atMost(Duration.ofSeconds(20))
    .pollInterval(Duration.ofMillis(250))
    .until(() -> healthClient.isServing());
```

`during` hữu ích khi muốn xác minh trạng thái ổn định qua nhiều lần quan sát. Khoảng duy trì phải phù hợp với failure mode và không thay thế việc kiểm tra dữ liệu hoặc giao dịch thực tế.

## 4. Chọn timeout và poll interval

### 4.1 Timeout phải hữu hạn và có cơ sở

Timeout không nên là một con số tùy ý. Hãy xác định:

- RTO hoặc thời gian phục hồi mục tiêu của dịch vụ.
- Ngân sách thời gian còn lại của test sau các bước setup và fault injection.
- Thời gian tối đa của một lần gọi observation.
- Độ trễ thông thường và độ trễ có thể chấp nhận trong môi trường CI/test.
- Thời gian cần thiết để xác minh dữ liệu và side effect sau khi endpoint sẵn sàng.

Nếu RTO là 60 giây, không nên để riêng bước polling chờ 60 giây rồi mới bắt đầu kiểm tra nghiệp vụ; khi đó tổng thời gian thực tế sẽ vượt mục tiêu. Cần phân bổ ngân sách cho failover, readiness, data catch-up và business validation.

### 4.2 Poll interval là một lựa chọn tải

Poll quá dày làm tăng request kiểm tra và có thể gây thêm tải lên service đang phục hồi. Poll quá thưa làm chậm thời điểm nhận biết trạng thái đã đạt. Chọn interval theo độ trễ của quá trình cần quan sát và chi phí của mỗi lần kiểm tra.

| Loại điều kiện | Interval tham khảo để bắt đầu | Lưu ý |
| --- | --- | --- |
| Health/readiness nhẹ | 100–500 ms | Chỉ phù hợp khi endpoint nhẹ và số test đồng thời nhỏ. |
| Trạng thái topology/leader | 250 ms–1 s | Tránh gọi API quản trị quá dày. |
| Replication lag hoặc backlog | 500 ms–2 s | Metric có thể được cập nhật theo chu kỳ riêng. |
| Đối soát truy vấn nghiệp vụ tốn kém | 1–5 s hoặc lâu hơn | Dùng truy vấn nhỏ, index phù hợp và không quét toàn bộ dữ liệu mỗi lần. |

Các khoảng trên chỉ là điểm khởi đầu minh họa. Hãy đo chi phí observation, khả năng cập nhật metric và số test chạy đồng thời. Nếu nhiều test cùng polling một endpoint, có thể cần interval dài hơn hoặc jitter để tránh tạo đợt request đồng bộ.

### 4.3 Poll delay và thời điểm bắt đầu

Nếu hệ thống chắc chắn cần một khoảng khởi tạo trước khi có thể đạt điều kiện, có thể đặt poll delay. Tuy nhiên, không nên dùng delay cố định để thay thế polling. Nếu trạng thái có thể đạt sớm, polling sớm giúp giảm thời gian test; nếu trạng thái cần thời gian, timeout vẫn giới hạn tổng thời gian chờ.

## 5. Xử lý exception trong lúc polling

Trong giai đoạn phục hồi, một số lỗi tạm thời là bình thường: connection refused trong lúc service khởi động, replica chưa được promote, hoặc API trả trạng thái unavailable. Tuy nhiên, không nên bỏ qua mọi exception vì lỗi cấu hình, authentication hoặc dữ liệu sai có thể bị che khuất cho tới khi timeout.

Chỉ bỏ qua loại exception đã xác định là trạng thái chuyển tiếp có thể xảy ra. Ví dụ với một client có thể ném `TransientDataAccessException` trong khi database đang chuyển đổi:

```java
await()
    .alias("database accepts queries after restart")
    .ignoreException(TransientDataAccessException.class)
    .pollInterval(Duration.ofMillis(300))
    .atMost(Duration.ofSeconds(20))
    .until(() -> databaseClient.ping());
```

Tên exception và cách phân loại phải theo driver/framework thực tế. Không dùng `ignoreExceptions()` một cách rộng rãi nếu không có lý do rõ ràng. Các lỗi như access denied, schema mismatch hoặc assertion dữ liệu sai thường cần fail sớm thay vì bị coi là trạng thái chờ.

Nếu một exception không được bỏ qua, hãy để test thất bại với nguyên nhân gốc. Nếu exception được bỏ qua, ghi lại số lần xuất hiện hoặc thông tin cuối cùng để có thể biết hệ thống đã trải qua trạng thái nào trong thời gian phục hồi.

## 6. Điều kiện polling phải an toàn và có thể lặp lại

Polling có nghĩa là biểu thức được gọi nhiều lần. Vì vậy, phần condition nên chủ yếu đọc trạng thái. Không đặt thao tác có tác dụng phụ trong lambda polling.

**Không nên:**

```java
await().atMost(Duration.ofSeconds(10)).untilAsserted(() -> {
    orderService.createOrder(command); // Có thể tạo nhiều đơn
    assertThat(orderRepository.countByCustomer(customerId)).isEqualTo(1);
});
```

**Nên:** thực hiện hành động một lần, sau đó chờ kết quả theo ID:

```java
String orderId = orderService.createOrder(command); // Chỉ gọi một lần

await()
    .alias("created order becomes visible")
    .atMost(Duration.ofSeconds(10))
    .pollInterval(Duration.ofMillis(200))
    .untilAsserted(() -> {
        Order order = orderRepository.findById(orderId).orElseThrow();
        assertThat(order.getStatus()).isEqualTo(OrderStatus.CONFIRMED);
    });
```

Nếu lần đọc có thể tạm thời không tìm thấy bản ghi, có thể dùng một điều kiện boolean hoặc bỏ qua đúng exception “not yet visible” đã xác định. Tuy nhiên, không nên bỏ qua mọi lỗi truy vấn hoặc lỗi kết nối.

Với thao tác có thể retry, dùng idempotency key hoặc transaction ID để truy vấn cùng một kết quả logic. Đừng tạo một payment, order, message hoặc external side effect mới trong mỗi lần poll.

## 7. Xây dựng polling cho các điều kiện phục hồi reliability

Một test phục hồi nên kiểm tra nhiều lớp, thường theo thứ tự từ tín hiệu nhẹ đến assertion nghiệp vụ:

| Lớp | Điều kiện cần chờ | Ví dụ quan sát |
| --- | --- | --- |
| Process | Process/container tồn tại và không liên tục restart | Pod state, restart count, process health. |
| Readiness | Instance có thể nhận traffic theo hợp đồng | Readiness endpoint hoặc service registry. |
| Dependency | Database, broker hoặc dependency trả lời | Ping có timeout, connection acquisition, leader status. |
| Data convergence | Replica, cache hoặc consumer đã bắt kịp watermark | Applied LSN, replication lag, consumer offset. |
| Queue recovery | Backlog giảm về ngưỡng và oldest age hợp lệ | Queue depth, oldest message age, retry/DLQ count. |
| Business correctness | Giao dịch đã xác nhận tồn tại và có trạng thái đúng | Truy vấn theo transaction ID, đối soát bất biến. |
| Stability | SLI ổn định qua một khoảng quan sát | Error rate, latency percentile và success ratio. |

Không phải mọi test đều cần polling từng lớp tuần tự. Có thể gộp các điều kiện độc lập vào một assertion tổng hợp nếu observation rẻ và có chẩn đoán tốt. Tuy nhiên, khi fail, cần biết lớp nào chưa đạt.

### 7.1 Chờ database sau failover

```java
await()
    .alias("database leader is writable")
    .pollInterval(Duration.ofMillis(500))
    .atMost(Duration.ofSeconds(30))
    .untilAsserted(() -> {
        assertThat(databaseClient.currentRole()).isEqualTo("PRIMARY");
        assertThat(databaseClient.canCompleteReadOnlyProbe()).isTrue();
    });
```

Sau khi leader sẵn sàng, cần thêm assertion cho transaction đã xác nhận và khả năng ghi mới. Không dùng một write probe lặp lại nếu nó tạo dữ liệu không được dọn; có thể dùng transaction kiểm thử riêng với key duy nhất hoặc thao tác idempotent.

### 7.2 Chờ replica bắt kịp dữ liệu

```java
await()
    .alias("replica has applied the recovery watermark")
    .pollInterval(Duration.ofMillis(500))
    .atMost(Duration.ofSeconds(45))
    .untilAsserted(() ->
        assertThat(replicaClient.appliedPosition())
            .isGreaterThanOrEqualTo(recoveryWatermark)
    );
```

Watermark phải có semantics so sánh được trên cùng một log/partition. Không so sánh offset của hai partition độc lập hoặc timestamp của hai node như thể chúng tạo thành thứ tự toàn cục.

### 7.3 Chờ backlog được xử lý

```java
await()
    .alias("recovery queue drains")
    .pollInterval(Duration.ofSeconds(1))
    .atMost(Duration.ofMinutes(2))
    .untilAsserted(() -> {
        assertThat(queueMetrics.depth()).isZero();
        assertThat(queueMetrics.oldestMessageAge()).isLessThan(Duration.ofSeconds(5));
    });
```

Queue depth bằng zero có thể chỉ là một thời điểm thoáng qua. Nếu producer vẫn phát message, hãy kết hợp tốc độ đến, tốc độ xử lý và một khoảng ổn định. Đồng thời kiểm tra dead-letter queue và retry backlog; queue chính rỗng không có nghĩa mọi message đã xử lý thành công.

### 7.4 Chờ luồng nghiệp vụ hoàn tất

```java
await()
    .alias("confirmed payment is visible after recovery")
    .pollInterval(Duration.ofMillis(300))
    .atMost(Duration.ofSeconds(20))
    .untilAsserted(() -> {
        Payment payment = paymentClient.getByReference(paymentReference);
        assertThat(payment.status()).isEqualTo("CONFIRMED");
        assertThat(payment.amount()).isEqualByComparingTo(expectedAmount);
    });
```

Đây là assertion quan trọng hơn health check vì nó xác minh trạng thái nghiệp vụ. Nếu kết quả thanh toán có thể ở trạng thái unknown sau timeout, test phải đối soát theo reference/idempotency key trước khi kết luận hoặc retry.

## 8. Tự viết polling có giới hạn khi không dùng Awaitility

Nếu không thể thêm thư viện, có thể dùng `System.nanoTime()` để tạo deadline. Không dùng `System.currentTimeMillis()` cho elapsed time vì wall clock có thể được điều chỉnh.

Ví dụ helper đơn giản:

```java
import java.time.Duration;
import java.util.concurrent.TimeoutException;
import java.util.function.BooleanSupplier;

static void awaitCondition(
        String description,
        Duration timeout,
        Duration pollInterval,
        BooleanSupplier condition) throws TimeoutException, InterruptedException {

    long timeoutNanos = timeout.toNanos();
    long intervalNanos = pollInterval.toNanos();
    if (timeoutNanos <= 0 || intervalNanos <= 0) {
        throw new IllegalArgumentException("timeout and interval must be positive");
    }

    long deadline = System.nanoTime() + timeoutNanos;
    while (true) {
        if (condition.getAsBoolean()) {
            return;
        }

        long remaining = deadline - System.nanoTime();
        if (remaining <= 0) {
            throw new TimeoutException("Timed out waiting for: " + description);
        }

        long sleepNanos = Math.min(intervalNanos, remaining);
        long millis = sleepNanos / 1_000_000L;
        int nanos = (int) (sleepNanos % 1_000_000L);
        Thread.sleep(millis, nanos);
    }
}
```

Helper này chỉ xử lý điều kiện boolean và timeout cơ bản. Trong mã thực tế cần bổ sung:

- Chính sách exception rõ ràng: exception nào là transient, exception nào phải fail ngay.
- Thông tin lần kiểm tra cuối cùng, số lần poll và elapsed time trong thông báo timeout.
- Giới hạn thời gian của chính `condition.getAsBoolean()` để một lần đọc không vượt deadline quá lâu.
- Khôi phục interrupt đúng cách. Nếu bắt `InterruptedException`, phải truyền tiếp hoặc đặt lại interrupt flag trước khi kết thúc.
- Không để tràn số khi tính deadline với timeout không hợp lệ hoặc cực lớn.
- Metric/log phù hợp nếu helper được dùng rộng rãi.

Không nên biến helper đơn giản thành một framework retry phức tạp nếu Awaitility hoặc thư viện chuẩn đã đáp ứng nhu cầu.

## 9. Timeout lồng nhau và ngân sách thời gian

Polling có timeout tổng, nhưng mỗi lần condition có thể gọi HTTP, JDBC hoặc API quản trị. Nếu một lần gọi bị treo lâu hơn timeout tổng, test vẫn có thể kết thúc muộn. Vì vậy, timeout của observation phải nhỏ hơn phần ngân sách còn lại và có giới hạn riêng.

Ví dụ phân bổ ngân sách:

| Thành phần | Ngân sách minh họa |
| --- | ---: |
| Kích hoạt failover | 5 giây |
| Chờ leader sẵn sàng | 20 giây |
| Chờ replica bắt kịp | 25 giây |
| Đối soát nghiệp vụ | 10 giây |
| Tổng mục tiêu | 60 giây |

Các con số chỉ minh họa. Trong một bài test thực tế, các bước có thể chồng lấp hoặc phụ thuộc nhau. Điều quan trọng là tổng thời gian không vượt RTO mục tiêu và không cộng thêm nhiều timeout độc lập ngoài dự kiến.

Nên có ba lớp giới hạn:

1. **Operation timeout:** giới hạn từng lần gọi observation.
2. **Condition timeout:** giới hạn tổng thời gian polling một điều kiện.
3. **Test/experiment deadline:** giới hạn toàn bộ kịch bản, gồm setup, fault, cleanup và recovery.

Nếu test framework có timeout tổng, hãy đảm bảo nó đủ lớn để cleanup luôn có cơ hội chạy, nhưng không lớn tới mức che giấu một lần chờ không giới hạn.

## 10. Chẩn đoán khi polling timeout

Một timeout chỉ cho biết điều kiện chưa đạt trong thời gian cho phép. Nó không tự giải thích nguyên nhân. Thông báo lỗi nên trả lời:

- Điều kiện nào đang chờ và timeout được cấu hình bao lâu?
- Đã poll bao nhiêu lần và lần cuối lúc nào?
- Giá trị quan sát cuối cùng là gì?
- Service instance, endpoint, leader hoặc dependency nào đang được kiểm tra?
- Queue depth, replication lag, error rate hoặc trạng thái transaction cuối cùng ra sao?
- Có exception transient nào xuất hiện trong lúc chờ không?

Với Awaitility, có thể đặt alias và dùng listener/diagnostic hook phù hợp với phiên bản để ghi nhận mỗi lần đánh giá hoặc trạng thái cuối. Không nên log payload nhạy cảm hoặc ghi log quá dày trong mỗi poll. Có thể lưu snapshot metric khi timeout thay vì ghi toàn bộ dữ liệu ở mọi vòng.

Một mẫu chẩn đoán khi fail:

```text
Condition: replica applied recovery watermark
Timeout: 45 s
Elapsed: 45.1 s
Poll count: 91
Expected position: 840120
Last observed position: 839870
Replication lag: 250 records
Database role: REPLICA
Last transient error: connection reset at 12:04:18Z
```

Các giá trị chỉ minh họa. Chúng giúp phân biệt replica đang tiến triển nhưng chưa bắt kịp với replica bị kẹt hoàn toàn hoặc không kết nối được.

## 11. Các lỗi thường gặp khi dùng polling

| Lỗi | Hệ quả | Cách xử lý |
| --- | --- | --- |
| `Thread.sleep()` cố định rồi assert một lần | Test chậm khi phục hồi nhanh và flaky khi phục hồi chậm. | Poll điều kiện với timeout hữu hạn. |
| Poll không có timeout | Test treo vô hạn khi hệ thống không phục hồi. | Bắt buộc đặt deadline và timeout cho từng operation. |
| Poll quá dày | Tạo thêm tải lên service đang phục hồi hoặc làm metric bị nhiễu. | Chọn interval theo chi phí observation và concurrency. |
| Condition có side effect | Một hành động bị thực hiện nhiều lần, tạo dữ liệu hoặc giao dịch trùng. | Thực hiện action một lần; poll trạng thái theo ID. |
| Bỏ qua mọi exception | Che giấu lỗi cấu hình, quyền truy cập hoặc dữ liệu. | Chỉ ignore exception transient đã xác định. |
| Chỉ chờ health endpoint | Service có thể healthy nhưng dữ liệu chưa nhất quán. | Thêm assertion dependency, watermark và luồng nghiệp vụ. |
| Timeout của HTTP lớn hơn timeout polling | Một poll đơn lẻ vượt deadline. | Đặt operation timeout nhỏ hơn condition/test deadline. |
| Không ghi trạng thái cuối | Khó biết vì sao timeout và bước nào chưa phục hồi. | Ghi last observed value, elapsed, poll count và metric liên quan. |
| Chờ queue depth bằng zero một lần | Backlog có thể tăng lại ngay sau đó hoặc message đã vào DLQ. | Kết hợp oldest age, ingress/egress rate, DLQ và stability window. |

## 12. Checklist trước khi chấp nhận test phục hồi

- [ ] Action gây phục hồi được thực hiện một lần và tách khỏi condition polling.
- [ ] Điều kiện chờ phản ánh readiness, dependency, dữ liệu hoặc nghiệp vụ cần xác minh.
- [ ] Timeout hữu hạn dựa trên RTO/SLO và ngân sách toàn kịch bản.
- [ ] Poll interval phù hợp với chi phí observation và số test đồng thời.
- [ ] Mỗi operation bên trong condition có timeout riêng.
- [ ] Exception bị bỏ qua được giới hạn theo loại và có lý do.
- [ ] Condition an toàn khi gọi lặp lại và không tạo side effect.
- [ ] Có chẩn đoán khi timeout: last value, elapsed, poll count và metric.
- [ ] Dữ liệu, watermark, backlog và bất biến nghiệp vụ được xác minh sau khi service healthy.
- [ ] Có kiểm tra ổn định qua một khoảng thời gian nếu failure mode có thể tái xuất hiện.
- [ ] Cleanup và rollback vẫn chạy được khi polling thất bại.

## Kết luận

Awaitility và polling có giới hạn giúp kiểm thử trạng thái bất đồng bộ mà không phụ thuộc vào thời gian chờ cố định. Hãy thực hiện hành động một lần, poll các điều kiện đọc an toàn với timeout và interval phù hợp, chỉ bỏ qua lỗi chuyển tiếp đã biết, và thu thập trạng thái cuối khi hết hạn. Với kiểm thử reliability, điều kiện cuối phải chứng minh dependency, dữ liệu, backlog và luồng nghiệp vụ đã phục hồi trong ngân sách RTO/SLO, thay vì chỉ cho thấy process hoặc health endpoint đã hoạt động.
