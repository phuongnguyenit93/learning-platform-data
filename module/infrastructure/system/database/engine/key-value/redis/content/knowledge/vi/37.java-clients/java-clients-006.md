# Cấu hình timeout, retry và xử lý kết quả chưa xác định

## Mục tiêu và tình huống

Trong chương **Java và máy khách**, bài này tập trung vào cách một ứng dụng Java giới hạn thời gian chờ Redis, thử lại có kiểm soát và xử lý trường hợp không biết chắc một thao tác ghi đã xảy ra hay chưa.

Tình huống mở đầu:

```text
Java gửi INCR inventory:reserved
Redis thực hiện tăng bộ đếm
Phản hồi bị mất trên đường về
Java nhận timeout
Java thử lại INCR
Bộ đếm tăng lần thứ hai
```

Timeout bảo vệ thời gian chờ của ứng dụng, nhưng không phải bằng chứng Redis chưa thực hiện lệnh. Retry giúp phục hồi lỗi tạm thời, nhưng cũng có thể lặp tác động và làm hệ thống quá tải.

Sau bài học, bạn có thể:

- Phân biệt timeout kết nối, timeout lệnh, timeout chờ kết quả và deadline đầu cuối.
- Cấu hình một Java client với giới hạn rõ ràng và hiểu phạm vi của từng tham số.
- Chọn thao tác được phép retry, giới hạn số lần, backoff và tổng ngân sách.
- Biểu diễn kết quả `UNKNOWN` và thiết kế request ID để đối soát.
- Thiết kế thử nghiệm lỗi và quan sát để điều chỉnh cấu hình dựa trên bằng chứng.

Ví dụ client dùng Java 17 trở lên và **Lettuce 7.9.0.RELEASE**. Đây là mốc API minh họa, không phải yêu cầu nâng mọi dự án lên phiên bản đó. Với client hoặc framework khác, cần đối chiếu đúng tham số và đơn vị; cùng tên “timeout” chưa chắc cùng phạm vi.

## 1. Bốn trạng thái cần phân biệt

Đừng chỉ dùng một biến boolean `success` cho mọi kết quả.

| Trạng thái | Ý nghĩa | Ví dụ |
|---|---|---|
| Thành công đã xác nhận | Có phản hồi theo hợp đồng lệnh | Nhận số mới từ INCR |
| Không có dữ liệu hoặc không đạt điều kiện | Kết quả hợp lệ của lệnh | GET thiếu key; SET NX không tạo vì đã có key |
| Thất bại đã xác định | Có bằng chứng thao tác mong muốn không được áp dụng | Bị từ chối trước khi dispatch; tham số lệnh đơn không hợp lệ |
| Chưa xác định | Không đủ bằng chứng để kết luận có hay chưa có tác động | Mất phản hồi sau khi gửi một thao tác ghi |

Phân loại cần dựa trên giai đoạn và semantics. Một exception không tự đồng nghĩa “không có tác động”. Một lỗi trong script hoặc một nhóm thao tác còn có thể xảy ra sau khi các bước trước đã ghi dữ liệu.

```mermaid
flowchart TD
    A[Gửi thao tác Redis] --> B{Có kết quả xác nhận?}
    B -->|Có| C{Kết quả theo hợp đồng?}
    C --> D[Thành công hoặc kết quả điều kiện]
    B -->|Không| E{Chứng minh chưa dispatch hoặc chưa áp dụng?}
    E -->|Có| F[Thất bại xác định]
    E -->|Không| G[UNKNOWN]
    G --> H[Tra kết quả theo requestId hoặc thử lại an toàn]
```

UNKNOWN là trạng thái của tri thức ở phía ứng dụng. Nó không nói rằng Redis đang “nửa chạy” một lệnh nguyên tử; có thể lệnh đã chạy hoàn toàn nhưng caller chưa nhận được bằng chứng.

## 2. Một request có nhiều pha chờ

```text
request vào ứng dụng
    -> chờ executor hoặc giới hạn đồng thời
    -> chờ mượn connection nếu dùng pool
    -> DNS / TCP / TLS / xác thực / kích hoạt connection
    -> xếp hàng command ở client
    -> gửi và chờ Redis xử lý
    -> nhận, decode và hoàn tất future
    -> callback và xử lý nghiệp vụ
    -> trả phản hồi
```

Không phải request nào cũng mở connection mới. Với client lâu dài, nhiều request dùng connection đã có. Nhưng các pha thiết lập xuất hiện lại khi khởi động hoặc reconnect.

| Thời hạn | Thường bảo vệ phần nào? | Không tự bảo vệ điều gì? |
|---|---|---|
| Chờ pool/executor | Thời gian đợi tài nguyên cục bộ | Thời gian lệnh chạy sau khi có tài nguyên |
| TCP connect timeout | Thiết lập kết nối socket | Toàn bộ request và mọi pha DNS/TLS theo mọi thư viện |
| Command timeout | Hoàn tất command theo cơ chế client | Tác động đã thực hiện tại server |
| `Future.get(timeout)` | Thời gian caller chờ future tại lời gọi đó | Hủy hoặc rollback lệnh một cách chắc chắn |
| Timeout reactive | Thời gian hoặc tín hiệu trong pipeline được bọc | Một transaction rollback ở Redis |
| Deadline request | Ngân sách đầu cuối của một thao tác nghiệp vụ | Tự truyền xuống mọi thư viện nếu ứng dụng không làm |
| Timeout của lệnh blocking | Thời gian Redis chờ điều kiện của lệnh | Giới hạn chung cho toàn request Java |

Các giai đoạn chi tiết phụ thuộc client, transport và cấu hình. Cần ghi rõ “500 ms tính từ đâu đến đâu” thay vì chỉ ghi “timeout 500”.

### Đơn vị cũng có thể khác nhau

`BLPOP` có timeout theo giây; `XREAD ... BLOCK` dùng mili giây. Java có `Duration`, `TimeUnit` và các API nhận số nguyên với đơn vị riêng. Một giá trị đúng ở nơi này có thể lệch hàng nghìn lần khi chép sang nơi khác. Xem [BLPOP](https://redis.io/docs/latest/commands/blpop/).

## 3. Chia ngân sách thời gian từ ngoài vào trong

### 3.1. Deadline đầu cuối

Giả sử một API có ngân sách 800 ms. Trong đó còn có xác thực, đọc database, Redis và tạo response. Không được cho mỗi phụ thuộc dùng toàn bộ 800 ms rồi cộng thêm retry.

Một công thức điều phối ở mức ý tưởng:

```text
remaining = deadline - thời gian hiện tại
attempt_timeout = min(giới hạn mỗi lần, remaining - biên trả kết quả)
```

Nếu ngân sách còn lại không đủ cho một lần thử có ích, không bắt đầu thêm. Backoff cũng tiêu tốn ngân sách. Deadline nên được tính bằng đồng hồ đơn điệu trong tiến trình, chẳng hạn `System.nanoTime()`, để đo khoảng thời gian thay vì phụ thuộc việc đồng hồ lịch được điều chỉnh.

### 3.2. Retry không được tạo deadline mới

Cách sai về ngân sách:

```text
request có hạn 800 ms
lần 1 dùng 500 ms
chờ 200 ms
lần 2 lại được 500 ms
```

Tổng đã có thể vượt hạn của request, chưa tính chi phí khác. Mỗi lần thử phải dùng phần ngân sách còn lại của cùng thao tác, không khởi động lại đồng hồ đầu cuối.

### 3.3. Timeout ngắn hơn không luôn tốt hơn

Timeout quá ngắn có thể tạo nhiều kết quả chưa rõ, reconnect và retry, làm tăng tải. Timeout quá dài giữ tài nguyên và kéo dài thời gian người dùng phải chờ.

Cần xem phân bố latency, đuôi trễ, mục tiêu của request, thời gian phục hồi và mức tải. Không lấy một con số từ môi trường local làm cấu hình vận hành chung cho mọi lệnh và mọi dịch vụ.

## 4. Cấu hình Lettuce với ý nghĩa rõ ràng

### 4.1. Một ví dụ được giới hạn phạm vi

Dependency Maven minh họa:

```xml
<dependency>
    <groupId>io.lettuce</groupId>
    <artifactId>lettuce-core</artifactId>
    <version>7.9.0.RELEASE</version>
</dependency>
```

Ví dụ cấu hình cho nhóm lệnh thông thường có kỳ vọng phản hồi ngắn, không dùng chung cho blocking worker:

```java
import io.lettuce.core.ClientOptions;
import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisURI;
import io.lettuce.core.SocketOptions;
import io.lettuce.core.TimeoutOptions;
import io.lettuce.core.api.StatefulRedisConnection;

import java.time.Duration;

public final class TimeoutConfigurationDemo {
    public static void main(String[] args) {
        RedisURI uri = RedisURI.Builder.redis("127.0.0.1", 6379)
            .withTimeout(Duration.ofMillis(300))
            .build();

        RedisClient client = RedisClient.create(uri);
        client.setOptions(ClientOptions.builder()
            .socketOptions(SocketOptions.builder()
                .connectTimeout(Duration.ofMillis(500))
                .build())
            .timeoutOptions(TimeoutOptions.enabled(Duration.ofMillis(300)))
            .requestQueueSize(256)
            .disconnectedBehavior(ClientOptions.DisconnectedBehavior.REJECT_COMMANDS)
            .autoReconnect(true)
            .build());

        try (StatefulRedisConnection<String, String> connection = client.connect()) {
            String value = connection.sync().get("demo:{timeouts}:name");
            System.out.println(value == null ? "<missing>" : value);
        } finally {
            client.shutdown();
        }
    }
}
```

Các con số 300 ms, 500 ms và 256 chỉ phục vụ giải thích. Đây là chương trình học trên Redis local không xác thực; hệ thống thật cần cấu hình địa chỉ, TLS, quyền và bí mật phù hợp môi trường.

### 4.2. Đọc từng lựa chọn

- `RedisURI.withTimeout` cung cấp thời hạn mặc định theo cơ chế connection/client, trong đó sync API dùng khi chờ command.
- `SocketOptions.connectTimeout` giới hạn pha thiết lập TCP theo transport, không phải ngân sách của toàn request.
- `TimeoutOptions.enabled(Duration)` bật cơ chế hết hạn command với một thời hạn cố định, bao gồm các API không đồng bộ theo phạm vi được thư viện mô tả.
- `requestQueueSize` giới hạn hàng đợi request của connection. Khi đầy, ứng dụng phải xử lý từ chối thay vì giả định enqueue nội bộ luôn thành công.
- `REJECT_COMMANDS` chọn từ chối lệnh mới khi connection ở trạng thái mất kết nối theo chính sách client.
- `autoReconnect(true)` cho phép phục hồi connection, đồng thời cần hiểu hành vi queue và replay command.

Nguồn mô tả: [Lettuce Client Options](https://redis.github.io/lettuce/advanced-usage/client-options/), [TimeoutOptions](https://raw.githubusercontent.com/redis/lettuce/7.9.0.RELEASE/src/main/java/io/lettuce/core/TimeoutOptions.java) và [SocketOptions](https://raw.githubusercontent.com/redis/lettuce/7.9.0.RELEASE/src/main/java/io/lettuce/core/SocketOptions.java).

Lettuce mô tả command timeout bắt đầu khi command được gửi tới transport hoặc được xếp hàng trong lúc connection inactive. Nó không tự bao phủ mọi khoảng đợi trước khi ứng dụng gọi client, chẳng hạn đợi một task trong executor.

### 4.3. Cấu hình phải có trước connection

Connection kế thừa options tại lúc tạo. Đổi options trên client không tự cập nhật các connection đang tồn tại. Vì vậy cần áp dụng cấu hình trong quá trình khởi tạo có kiểm soát. Xem [Client Options](https://redis.github.io/lettuce/advanced-usage/client-options/).

Trong ứng dụng server, client thường sống theo vòng đời ứng dụng, không được tạo cho từng GET. Nếu dùng framework hoặc pool, xác định lớp nào thực sự tạo connection và cấu hình lớp đó. Chỉ khai báo một bean hoặc một property nhưng connection thật không dùng nó sẽ không tạo ra bảo vệ.

### 4.4. Reconnect không tương đương retry nghiệp vụ

Từ chối command mới khi disconnected không thu hồi một command đã gửi. Auto reconnect có thể liên quan tới việc gửi lại command chưa hoàn tất theo chính sách client. Đây là một lớp khác với retry do ứng dụng hoặc framework thực hiện.

Lettuce có cơ chế như replay filter trong các phiên bản hỗ trợ để kiểm soát replay. Không coi việc lọc một loại lệnh là bằng chứng lệnh cũ chưa chạy. Cần đọc đúng API và đánh giá tác động từng nhóm lệnh; xem [Command Execution Reliability](https://redis.github.io/lettuce/advanced-usage/command-execution-reliability/).

## 5. Timeout của caller không phải timeout tại server

### 5.1. Future.get chỉ giới hạn một lần chờ

```java
RedisFuture<Long> future = connection.async()
    .incr("demo:{timeouts}:counter");

Long value = future.get(200, TimeUnit.MILLISECONDS);
```

Nếu `get` ném `TimeoutException`, caller đã chờ quá thời hạn đó. Không thể kết luận Redis chưa tăng counter. Command có thể vẫn đang đi, đã chạy hoặc phản hồi chưa được xử lý.

`Future.get(timeout)` và `cancel` có hợp đồng riêng của Java; không phải một giao thức rollback Redis. Xem [Future](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Future.html).

### 5.2. orTimeout và cancellation cũng không đảo ngược tác động

```java
future.toCompletableFuture()
    .orTimeout(200, TimeUnit.MILLISECONDS);
```

`orTimeout` làm future tương ứng hoàn tất đặc biệt nếu chưa xong theo điều kiện API. `CompletableFuture.cancel` cũng là một dạng hoàn tất đặc biệt, không có quyền tự hủy một thay đổi ở hệ thống từ xa. Xem [CompletableFuture](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/CompletableFuture.html).

Đóng connection sau timeout cũng không chứng minh một thao tác đã gửi chưa chạy. Việc đó có thể còn ảnh hưởng các request khác trên connection dùng chung.

### 5.3. Timeout blocking command phải được cấu hình riêng

Nếu `BLPOP` được phép chờ 5 giây nhưng command timeout Java là 300 ms, client có thể hết hạn trước khi Redis hoàn tất thời gian chờ hợp lệ. Worker sẽ liên tục gặp timeout dù queue đang rỗng đúng dự kiến.

Nên tách connection hoặc nhóm cấu hình cho các lệnh blocking; phối hợp server-side wait, client timeout, shutdown và thời gian phục hồi. Timeout của worker dài không phải lý do tăng timeout của toàn bộ request đọc cache.

## 6. Retry theo loại thao tác và loại lỗi

### 6.1. Hai câu hỏi trước mỗi lần thử lại

1. Lỗi có khả năng tạm thời và lần thử mới có khả năng cải thiện không?
2. Nếu lần trước đã thực hiện, lần thử mới có còn đúng nghiệp vụ không?

Cả hai phải được xem xét. Một lỗi mạng có thể tạm thời nhưng retry INCR vẫn làm sai dữ liệu nếu lần trước đã chạy.

| Trường hợp | Hướng xử lý |
|---|---|
| GET timeout do lỗi tạm thời | Có thể retry có giới hạn nếu ngân sách và tải cho phép |
| Sai thông tin xác thực hoặc thiếu quyền | Sửa cấu hình/quyền; retry nhanh thường không có ích |
| WRONGTYPE, cú pháp hoặc dữ liệu đầu vào sai | Sửa lỗi dữ liệu/mã; không retry mù |
| Hàng đợi client đầy | Giảm tải hoặc từ chối; retry ngay có thể làm đầy hơn |
| MOVED/ASK khi dùng Cluster | Để cluster-aware client xử lý theo cấu hình; tính cả số lần điều hướng |
| NOSCRIPT từ EVALSHA | Có thể có đường nạp/chạy script phù hợp; không coi mọi lỗi script là NOSCRIPT |
| Mất phản hồi thao tác ghi | Giữ UNKNOWN cho đến khi có bằng chứng hoặc đường thử lại an toàn |
| Caller đã hủy hoặc thread bị interrupt | Tôn trọng việc dừng; không tự tạo chuỗi retry mới |

Không dùng `catch (Exception) -> retry` cho mọi trường hợp. Với exception bị bọc trong `ExecutionException` hoặc `CompletionException`, phân loại nguyên nhân có chủ đích; một wrapper kết nối có thể che một lỗi cấu hình không nên lặp.

### 6.2. Mức an toàn của các thao tác ghi khác nhau

| Thao tác | Rủi ro khi thử lại sau kết quả chưa rõ |
|---|---|
| `INCR`, `HINCRBY` | Có thể tăng hai lần |
| `LPUSH`, `RPUSH` | Có thể thêm phần tử trùng |
| `XADD ... *` | Có thể tạo hai entry cho cùng sự kiện |
| `SET` cùng giá trị | Có thể ghi đè writer mới hoặc đặt lại TTL |
| `SET NX` để lấy khóa | Kết quả lần sau không tự cho biết ai đã tạo khóa lần trước |
| `DEL` | Có thể xóa một giá trị mới được tạo sau lần xóa đầu |
| Script | Phải xem toàn bộ tác động và cơ chế idempotency |

Không chỉ hỏi một lệnh có idempotent về toán học hay không. Cần xem thời gian, TTL và các writer đồng thời. Ví dụ đặt lại TTL mỗi lần retry có thể kéo dài thời gian tồn tại so với yêu cầu ban đầu; semantics hết hạn được mô tả tại [EXPIRE](https://redis.io/docs/latest/commands/expire/).

## 7. Ngân sách retry, backoff và jitter

### 7.1. Giới hạn số lần và tổng thời gian

Một chính sách cần công bố:

```text
maxAttempts: tính cả lần đầu hay chỉ số lần thử lại?
perAttemptTimeout: bao nhiêu, tính từ mốc nào?
totalDeadline: toàn bộ thao tác có bao nhiêu thời gian?
retryableErrors: loại lỗi nào được phép?
retryableOperations: thao tác nào được phép?
backoff: chờ bao lâu giữa các lần?
jitter: phân tán thời điểm thử lại thế nào?
```

Viết rõ “3 lần tổng cộng” hoặc “2 lần retry sau lần đầu”. Khác biệt nhỏ này có thể nhân tải khi nhiều lớp cùng thử lại.

### 7.2. Backoff làm giảm vòng lặp lỗi dồn dập

Một dạng exponential backoff có giới hạn:

```text
baseDelay(n) = min(maxDelay, initialDelay × 2^n)
actualDelay  = một giá trị được phân tán theo chính sách jitter
```

Jitter giúp nhiều instance không đồng loạt thử lại tại cùng một thời điểm. Nó không tạo thêm năng lực cho Redis; cần kết hợp giới hạn concurrency và cơ chế dừng nhận khi phụ thuộc không khỏe.

Nếu queue client đã đầy, retry ngay thường chỉ tạo thêm tác vụ đang chờ. Nếu toàn bộ Redis đang gián đoạn, một lượng lớn request retry có thể gây bão khi kết nối hồi phục.

### 7.3. Tránh nhân retry giữa các tầng

Giả sử HTTP client của người dùng thử ba lần, service thử Redis ba lần, và client lại replay command khi reconnect. Tổng số lần một tác động có thể được thực hiện không còn là ba.

Chọn một nơi sở hữu retry nghiệp vụ và ghi rõ các cơ chế khác. Circuit breaker có thể ngừng gọi trong một số giai đoạn, bulkhead giới hạn tài nguyên, rate limit giảm lượng vào; chúng không tự khử trùng một thao tác ghi đã được thực hiện.

## 8. Ví dụ reactive retry chỉ cho GET

Ví dụ dưới đây là một hàm đọc với Lettuce reactive API và Reactor. Dùng dependency Reactor tương thích với client/BOM của dự án. Các con số chỉ để minh họa cấu trúc: timeout từng lần, backoff có giới hạn, filter lỗi và timeout toàn chuỗi.

```java
import io.lettuce.core.RedisCommandTimeoutException;
import io.lettuce.core.api.reactive.RedisReactiveCommands;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

import java.time.Duration;
import java.util.concurrent.TimeoutException;

public final class BoundedRedisRead {
    private final RedisReactiveCommands<String, String> commands;

    public BoundedRedisRead(RedisReactiveCommands<String, String> commands) {
        this.commands = commands;
    }

    public Mono<String> get(String key) {
        return Mono.defer(() -> commands.get(key))
            .timeout(Duration.ofMillis(250))
            .retryWhen(Retry.backoff(2, Duration.ofMillis(40))
                .maxBackoff(Duration.ofMillis(120))
                .jitter(0.5)
                .filter(BoundedRedisRead::isRetryableReadFailure)
                .onRetryExhaustedThrow((spec, signal) -> signal.failure()))
            .timeout(Duration.ofMillis(800));
    }

    private static boolean isRetryableReadFailure(Throwable error) {
        return error instanceof RedisCommandTimeoutException
            || error instanceof TimeoutException;
    }
}
```

Ý nghĩa:

- `defer` tạo lần gọi theo mỗi subscription.
- Timeout 250 ms nằm trước retry, nên áp dụng cho từng lần subscribe upstream.
- `Retry.backoff(2, ...)` cho tối đa hai lần retry sau lần đầu, không phải hai lần tổng cộng.
- Filter minh họa chỉ cho hai loại timeout của thao tác đọc; không tự retry mọi exception kết nối.
- Timeout 800 ms ở ngoài giới hạn toàn chuỗi gồm các lần và thời gian chờ backoff.
- GET thiếu key vẫn hoàn tất rỗng; đó không phải lỗi để retry.

Semantics retry được mô tả trong [Reactor Retry](https://projectreactor.io/docs/core/release/api/reactor/util/retry/Retry.html). Trong ứng dụng thật, deadline còn lại của request cần được truyền vào thay cho một hằng số độc lập. Nếu ngân sách ngoài ngắn hơn, không được giả định hàm luôn có đủ 800 ms.

Không sao chép policy này sang `INCR` hoặc `XADD` chỉ bằng cách đổi tên hàm. Retry reactive là subscribe lại và có thể gửi lệnh mới. Cũng không dùng `Thread.sleep` trong callback Netty để thực hiện backoff; dùng cơ chế lập lịch phù hợp với mô hình async/reactive.

## 9. Thiết kế đường xử lý UNKNOWN cho thao tác ghi

### 9.1. Request ID phải ổn định

Khi cùng một ý định nghiệp vụ được thử lại, giữ cùng request ID:

```text
requestId = reserve-order-42-attempt-business-1
operation = chuyển trạng thái đặt chỗ của order-42
payloadHash = hash theo quy tắc chuẩn hóa đã định
```

ID này khác số thứ tự lần gọi mạng. Nếu mỗi timeout sinh một request ID mới, cơ chế chống trùng sẽ coi đó là yêu cầu mới.

Phạm vi thường gồm loại tác động/handler và request ID. Hai tác động nghiệp vụ độc lập không nên vô tình dùng một marker toàn cục khiến chúng chặn nhau.

### 9.2. Cần lưu cả kết quả hoặc bằng chứng hoàn tất

Một thiết kế có thể lưu:

```text
requestId
payloadHash
trạng thái: đang chờ / đã hoàn tất / thất bại đã xác định
kết quả đã được chấp nhận
phiên bản nghiệp vụ
thời điểm và thời hạn giữ
```

Sau timeout, ứng dụng tra cứu kết quả theo request ID từ nơi có thẩm quyền. Nếu đã hoàn tất và payload khớp, trả lại kết quả đã lưu. Nếu chưa có bằng chứng, vẫn có thể phải giữ UNKNOWN: việc “chưa thấy marker” trên một replica bị trễ không chứng minh thao tác chưa xảy ra.

Cùng request ID nhưng payload khác là xung đột hợp đồng, không phải duplicate hợp lệ để bỏ qua im lặng.

### 9.3. Marker và tác động phải được kết hợp phù hợp

Nếu tất cả dữ liệu nằm trong Redis, có thể thiết kế script hoặc Function để kiểm tra request ID, kiểm tra điều kiện, cập nhật dữ liệu và lưu kết quả trong phạm vi nguyên tử phù hợp. Cần tuân theo ràng buộc key/slot trong cluster và giữ script ngắn.

Atomic execution ngăn client khác xen vào, nhưng không đồng nghĩa mọi lỗi script sẽ rollback các lệnh đã ghi trước đó. Phải kiểm tra kiểu dữ liệu, đầu vào và các đường lỗi. Xem [Redis Lua scripting](https://redis.io/docs/latest/develop/programmability/eval-intro/).

Nếu tác động nằm trong một relational database, inbox và thay đổi nghiệp vụ có thể cần cùng transaction tại database đó. Nếu tác động là gọi HTTP, cần idempotency key hoặc cơ chế đối soát ở hệ thống nhận. Một marker Redis riêng lẻ không tự tạo transaction với database hay API bên ngoài.

### 9.4. Những cách xử lý UNKNOWN không an toàn

| Cách làm | Vấn đề |
|---|---|
| Timeout thì trả “chắc chắn thất bại” | Caller có thể thử lại và tạo tác động trùng |
| Timeout thì trả thành công để tránh retry | Có thể báo một tác động chưa hề xảy ra |
| Ghi marker trước, rồi mới tác động độc lập | Crash giữa hai bước có thể làm mất tác động |
| Tác động trước, ghi marker độc lập sau | Crash có thể để lần sau lặp tác động |
| Đọc giá trị hiện tại rồi đoán request đã chạy | Các writer khác hoặc replica trễ làm kết luận sai |
| Dùng một TTL marker tùy ý | Request cũ có thể quay lại sau khi marker hết hạn |

Một API nghiệp vụ có thể trả operation ID để caller tra trạng thái. Chỉ báo “đã tiếp nhận để xử lý tiếp” khi hệ thống thực sự đã lưu trách nhiệm đó một cách đủ bền; một entry trong bộ nhớ JVM chưa chắc đáp ứng hợp đồng này.

## 10. Lưu bền, replication và WAIT không phải rollback

Nhận được kết quả lệnh khác với đáp ứng mọi yêu cầu lưu bền sau sự cố. Cần đánh giá RDB/AOF, replication, failover và phục hồi theo hợp đồng dữ liệu.

`WAIT` có thể chờ một số replica xác nhận các ghi trước đó trên connection. Nếu số xác nhận không đạt mong muốn khi hết thời gian, thao tác ghi trước đó không bị tự hoàn tác. `WAIT` cũng không biến Redis thành một hệ thống strong consistency trong mọi tình huống failover. Xem [WAIT](https://redis.io/docs/latest/commands/wait/).

Do đó, quy trình `ghi -> WAIT timeout -> ghi lại vô điều kiện` có thể lặp tác động. Phải phân biệt:

- Đã thực hiện thao tác tại primary chưa?
- Đã nhận đủ bằng chứng replication theo yêu cầu chưa?
- Tác động còn tồn tại sau một lỗi cụ thể không?

Đây là các câu hỏi khác nhau. Việc không đạt một mức xác nhận không chứng minh mức trước đó chưa xảy ra.

## 11. Chẩn đoán trước khi tăng timeout

Một command timeout có thể bắt nguồn từ nhiều nơi:

| Nhóm nguyên nhân | Điều nên kiểm tra |
|---|---|
| Redis bận hoặc lệnh lớn | Thời gian lệnh, payload, key nóng và workload cùng chạy |
| Network hoặc kết nối | RTT, packet loss, reset, TLS, DNS và reconnect |
| Client quá tải | Command queue, in-flight, executor, GC và heap |
| Event loop bị chặn | Callback blocking, decode hoặc xử lý nặng trên luồng I/O |
| Pool cạn | Thời gian mượn, connection bị giữ lâu hoặc rò rỉ |
| Lệnh blocking dùng chung cấu hình | Thời gian chờ hợp lệ ở server so với deadline client |
| Retry quá nhiều tầng | Số lần gửi thực tế trên mỗi yêu cầu nghiệp vụ |

Tăng timeout có thể giảm số exception nhưng làm thời gian giữ tài nguyên dài hơn, che một nút thắt và khiến hàng đợi tăng. Cần đo trước khi điều chỉnh.

Các chỉ số ứng dụng nên gồm:

- Tổng deadline và thời gian còn lại lúc bắt đầu từng lần.
- Thời gian chờ tài nguyên, command latency và thời gian callback.
- Số lần thử và lý do retry theo loại thao tác.
- Số UNKNOWN, thời gian đối soát và số kết quả đã được xác minh.
- Queue depth, in-flight, queue rejection và reconnect.
- Số duplicate bị ngăn cùng xung đột request ID/payload.

Log nên có request ID, loại lệnh, số lần thử, deadline và loại lỗi. Không ghi password, token hoặc toàn bộ payload nhạy cảm chỉ để debug timeout. Cần phân biệt thao tác đọc, thao tác ghi và thao tác có đường đối soát.

## 12. Bài thực hành với lỗi có kiểm soát

Chỉ thực hiện trên môi trường thử nghiệm được phép; không cố tạo timeout bằng lệnh nặng trên Redis dùng chung.

### Thử nghiệm A: caller hết thời gian nhưng lệnh có thể hoàn tất

Gửi một thao tác ghi trên namespace thử nghiệm và tạo tình huống phản hồi về client bị trễ hoặc mất bằng công cụ mô phỏng network phù hợp. Quan sát exception ở Java rồi đối soát trạng thái từ một connection khác.

Mục tiêu: chứng minh timeout của caller không tương đương “chưa có tác động”. Không chỉ đo số exception.

### Thử nghiệm B: retry một phép tăng

Dùng một counter riêng, định danh yêu cầu và ghi số lần gửi thực tế. So sánh retry vô điều kiện với một thiết kế lưu bằng chứng kết quả theo request ID. Sau mỗi lỗi, kiểm tra trạng thái nghiệp vụ chứ không chỉ giá trị future.

Mục tiêu: một ý định nghiệp vụ được thử nhiều lần vẫn chỉ có một tác động đã chấp nhận theo hợp đồng.

### Thử nghiệm C: Redis không sẵn sàng

So sánh việc cho queue khi disconnected với từ chối lệnh mới, trong giới hạn cấu hình thử nghiệm. Quan sát heap, queue rejection, thời gian request và lượng tải dồn khi phục hồi.

Mục tiêu: hiểu đánh đổi giữa chờ phục hồi và bảo vệ tài nguyên. Queue trong client không phải một kho công việc bền qua JVM restart.

### Thử nghiệm D: timeout của worker blocking

Dùng queue rỗng với thời gian chờ hợp lệ ở Redis dài hơn cấu hình command timeout, quan sát lỗi. Sau đó tạo cấu hình riêng phù hợp cho worker và đường dừng.

Mục tiêu: không áp một timeout chung cho mọi loại thao tác.

### Hồ sơ cấu hình cần hoàn thành

```text
Nhóm thao tác:
Deadline đầu cuối:
Thời hạn connect / command / chờ caller:
Giới hạn queue và in-flight:
Số lần thử tối đa, tính cả lần đầu hay không:
Loại lỗi và thao tác được retry:
Backoff và jitter:
Ai sở hữu retry nghiệp vụ:
Cách xử lý UNKNOWN:
Nơi giữ kết quả theo requestId và thời gian giữ:
Chỉ số cảnh báo và thử lỗi đã thực hiện:
```

Cấu hình tốt phải làm rõ cả thời gian chờ và tính đúng của tác động. Khi mạng chỉ cho biết “chưa nhận được phản hồi”, ứng dụng cần một hợp đồng để đối soát hoặc thử lại an toàn, thay vì biến sự thiếu bằng chứng thành một kết luận sai.