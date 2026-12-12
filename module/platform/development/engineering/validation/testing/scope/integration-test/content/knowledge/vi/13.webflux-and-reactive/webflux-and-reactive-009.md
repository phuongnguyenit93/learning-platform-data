# Kiểm chứng streaming cùng giới hạn thời gian và số phần tử

## 1. Mục tiêu: chứng minh stream đúng nội dung **và** đúng giới hạn

Trong chương **WebFlux và reactive** của module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`, mục tiêu không chỉ là kiểm tra một endpoint trả HTTP `200`, mà là thiết kế kiểm thử tích hợp cho tương tác thật giữa API, service, database, messaging và các phụ thuộc bên ngoài. Với Spring WebFlux, kết quả thường là `Mono<T>` hoặc `Flux<T>`; nhiều endpoint trả về dữ liệu **theo thời gian**, không hoàn thành ngay như một JSON response thông thường.

Hãy tưởng tượng API `GET /api/orders/{id}/events` liên tục phát trạng thái đơn hàng dưới dạng Server-Sent Events (SSE):

```text
event: order-update
id: order-42:1
data: {"sequence":1,"status":"ACCEPTED"}

event: order-update
id: order-42:2
data: {"sequence":2,"status":"PROCESSING"}

event: order-update
id: order-42:3
data: {"sequence":3,"status":"READY"}
```

Một test kiểm tra status `200 OK` chỉ chứng minh bước bắt đầu HTTP thành công. Nó chưa chứng minh:

- Có ít nhất một sự kiện đến trong ngân sách thời gian đã định.
- Nội dung, thứ tự và ID của các phần tử đúng.
- Stream hữu hạn **hoàn thành** sau N phần tử hoặc stream vô hạn có thể **hủy** sau N phần tử.
- Không phát quá số phần tử cho phép trong một cửa sổ thời gian.
- Khi không có dữ liệu, timeout và lỗi được xử lý theo hợp đồng.
- Consumer chậm không làm tràn bộ nhớ, mất dữ liệu hoặc vô tình giữ tài nguyên mãi.

Trọng tâm bài học là cách xác định **giới hạn thời gian (temporal bound)**, **giới hạn số phần tử (cardinality bound)** và **điều kiện kết thúc/cancellation**, rồi kiểm chứng bằng Reactor `StepVerifier`, `WebTestClient` và các integration test có dependency thật. Cần đặc biệt phân biệt điều đã chứng minh trong JVM với điều đã chứng minh qua mạng và broker/database.

## 2. Nhận diện đúng loại luồng cần kiểm thử

Ba dạng luồng phổ biến có hợp đồng khác nhau:

| Dạng publisher | Ví dụ | Kết thúc kỳ vọng | Điều phải test |
| --- | --- | --- | --- |
| `Mono<T>` | Tìm một order theo ID | Tối đa một phần tử rồi complete hoặc error | Giá trị/empty/error và thời hạn phản hồi. |
| `Flux<T>` hữu hạn | Liệt kê 20 event đã lưu | Từ 0 đến N phần tử rồi complete hoặc error | Số phần tử, thứ tự, nội dung, complete và thời hạn. |
| `Flux<T>` kéo dài/không có điểm cuối cố định | SSE cập nhật trạng thái, message subscription | Thường không tự complete trong thời gian test | Nhận một số phần tử cần thiết, hủy subscription, giải phóng tài nguyên. |

**Không nên dùng `verifyComplete()` đối với stream được thiết kế chạy vô hạn.** Nếu test chờ complete, nó có thể treo đến khi bị timeout hoặc đến khi môi trường dừng stream vì nguyên nhân không nằm trong hợp đồng.

Ngược lại, một API hứa trả **chính xác N phần tử rồi kết thúc** không được kiểm thử bằng cách nhận N phần tử rồi `thenCancel()`: cách đó có thể che bug phát thừa phần tử hoặc không bao giờ phát terminal signal.

### 2.1. Hai trục giới hạn không thay thế nhau

- **Giới hạn số lượng:** “nhận đúng 5 event”, “nhận ít nhất 3 event”, “không quá 10 event trong 1 giây”.
- **Giới hạn thời gian:** “event đầu tiên đến trong 2 giây”, “5 event đầu đến trong 8 giây”, “khi không có event trong 3 giây thì fail”.

Một bộ test cần nêu rõ muốn khẳng định điều nào. `take(3)` cắt một stream thành 3 phần tử nhưng **không kiểm tra** upstream không có phần tử thứ tư; `verify(Duration.ofSeconds(5))` giới hạn thời gian chờ test nhưng **không kiểm tra** tổng số event nếu không có `expectNext...` phù hợp.

## 3. Mô hình tín hiệu Reactor và trách nhiệm của người kiểm thử

Một publisher tuân Reactive Streams có các loại tín hiệu chính:

```mermaid
flowchart TD
    A["Subscriber đăng ký"] --> B["onSubscribe(subscription)"]
    B --> C["request(n): cấp demand"]
    C --> D{"Publisher"}
    D -->|có dữ liệu| E["onNext(value)"]
    E --> C
    D -->|thành công| F["onComplete()"]
    D -->|lỗi| G["onError(error)"]
    C -->|không muốn nhận nữa| H["cancel()"]
    E -->|ngừng tiêu thụ| H
```

Trong một subscription, `onComplete` và `onError` là các tín hiệu terminal loại trừ nhau. Sau terminal, subscriber không được nhận `onNext` mới từ cùng subscription. `cancel()` là yêu cầu ngừng nhận, không phải một terminal event giống `onComplete`; tác động lên network, broker consumer hoặc resource cleanup còn tùy connector và độ trễ propagation.

**Một nguyên tắc cốt lõi của reactive:** publisher thông thường chỉ phát `onNext` theo **demand** mà subscriber đã request. Tuy nhiên, độ sâu prefetch/buffer bên trong operator có thể khác với demand mà downstream nhìn thấy. Test subscriber yêu cầu 3 phần tử **không chứng minh** upstream chỉ đọc đúng 3 record từ database hoặc broker.

### 3.1. Phân biệt số phát, số tiêu thụ và số đã xử lý

Giả sử:

```text
Broker Kafka ──► reactive adapter ──► buffer ──► WebFlux SSE ──► HTTP client
   10 event          8 event        6 event       3 event        3 event
```

Các số trên minh họa rằng **mỗi ranh giới có phép đo riêng**. HTTP test nhận 3 event chỉ chứng minh 3 event đã đến subscriber HTTP test; không tự chứng minh Kafka chỉ fetch 3 record, không có buffer tồn đọng, hay downstream nghiệp vụ đã commit đúng 3 tác dụng phụ.

Khi cần kiểm tra broker/DB, phải có assertion tương ứng tại **đúng ranh giới**.

## 4. `StepVerifier`: viết hợp đồng tín hiệu, không dùng sleep cố định

`StepVerifier` thuộc `reactor-test`, dùng để subscribe một publisher và kiểm tra thứ tự tín hiệu. API thường gặp:

| API | Điều kiện được kiểm chứng |
| --- | --- |
| `expectNext(value)` | Phần tử tiếp theo bằng giá trị mong muốn. |
| `expectNextMatches(predicate)` | Phần tử tiếp theo thỏa predicate. |
| `expectNextCount(n)` | Nhận đúng n phần tử ở vị trí này nhưng **không** kiểm tra nội dung của chúng. |
| `expectComplete()` | Stream gửi terminal complete sau các kỳ vọng trước. |
| `expectError(...)` | Stream kết thúc bằng lỗi phù hợp. |
| `thenRequest(n)` | Subscriber phát thêm demand ở thời điểm định trước. |
| `expectNoEvent(duration)` | Không có tín hiệu trong khoảng thời gian đã chỉ định; lưu ý subscription cũng là một event trong verifier. |
| `thenAwait(duration)` | Cho thời gian trôi qua, không khẳng định khoảng đó hoàn toàn không có event. |
| `thenCancel()` | Subscriber hủy subscription ở bước cuối; phù hợp stream vô hạn. |
| `verify(timeout)` | Kết thúc kiểm chứng trong thời gian tối đa; nếu không đáp ứng, thất bại do timeout. |

### 4.1. Đúng ba phần tử **và** phải complete

Với một Flux hữu hạn:

```java
import java.time.Duration;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

Flux<String> events = Flux.just(
        "ACCEPTED", "PROCESSING", "READY"
);

StepVerifier.create(events)
        .expectNext("ACCEPTED", "PROCESSING", "READY")
        .expectComplete()
        .verify(Duration.ofSeconds(2));
```

Bài test sẽ thất bại nếu:

- Phần tử sai giá trị hoặc sai thứ tự.
- Stream error trước khi phát đủ.
- Stream phát thêm một phần tử trước terminal.
- Stream không complete trong thời hạn 2 giây.

Nếu chỉ cần đếm, có thể dùng:

```java
StepVerifier.create(events)
        .expectNextCount(3)
        .expectComplete()
        .verify(Duration.ofSeconds(2));
```

Đoạn thứ hai kiểm tra số lượng và terminal, **không kiểm tra nội dung**. Đừng dùng nó làm test duy nhất khi event key, sequence, payload hoặc contract schema là mục tiêu của bài.

### 4.2. Nhận ba phần tử của stream vô hạn, sau đó chủ động cancel

```java
Flux<Long> ticks = Flux.interval(Duration.ofMillis(100));

StepVerifier.create(ticks)
        .expectNext(0L, 1L, 2L)
        .thenCancel()
        .verify(Duration.ofSeconds(5));
```

Ở đây, `Flux.interval` có thể tiếp tục vô hạn nếu không bị cancel. Test kiểm tra **ba tick đầu**, sau đó hủy subscription. Kết luận đúng là “subscriber nhận ba event đầu đúng thứ tự trong 5 giây và đã yêu cầu cancel”. Không được kết luận “publisher chỉ phát ba event trong toàn vòng đời”, vì stream đã bị hủy sau event thứ ba.

### 4.3. Giới hạn tổng thời gian của bài test

Một lỗi phổ biến:

```java
// Có thể chờ rất lâu nếu stream không complete:
StepVerifier.create(infiniteFlux)
        .expectNextCount(3)
        .verifyComplete();
```

Nó đợi completion của infinite stream. Thay vào đó:

```java
StepVerifier.create(infiniteFlux)
        .expectNextCount(3)
        .thenCancel()
        .verify(Duration.ofSeconds(8));
```

Nếu stream không phát đủ 3 phần tử trước 8 giây, test thất bại theo deadline. Lưu ý deadline này thuộc **StepVerifier**; nó không tự cài deadline ở server hoặc broker.

### 4.4. Thời hạn nhận event đầu tiên khác thời hạn cả stream

Giả sử contract là “event đầu phải có trong 1 giây, và tổng cộng 3 event phải nhận trong 5 giây”. Để kiểm tra tương đối trực tiếp trong unit/reactive component test:

```java
Flux<OrderEvent> source = orderEventService.stream(id);

StepVerifier.create(
        source.timeout(Duration.ofSeconds(1))
)
        .expectNextMatches(e -> e.sequence() == 0L)
        .expectNextMatches(e -> e.sequence() == 1L)
        .expectNextMatches(e -> e.sequence() == 2L)
        .thenCancel()
        .verify(Duration.ofSeconds(5));
```

**Cẩn thận:** overload `timeout(Duration)` của Reactor thông thường áp đặt **timeout giữa các signal `onNext` liên tiếp**, bao gồm thời gian chờ event đầu, chứ không chỉ riêng event đầu. Nếu contract chỉ giới hạn event đầu rồi cho phép khoảng cách lớn hơn giữa các event sau, cần thiết kế toán tử/test theo đúng hợp đồng, ví dụ timeout riêng cho giai đoạn đầu hoặc chia case kiểm thử. Ví dụ trên có ý nghĩa khi yêu cầu là “không có khoảng im lặng quá 1 giây” và toàn bộ ba event đến trong 5 giây.

Với HTTP integration test qua network, scheduler, serialization và tài nguyên CI có độ trễ thực. Đặt ngưỡng theo SLO/contract và chừa biên hợp lý để tránh kiểm tra chặt đến mức tạo flaky giả.

## 5. Kiểm tra “không có event” và ngưỡng **tối đa** N event

Hai yêu cầu này rất dễ bị hiểu sai:

1. **“Không có event trong 500 ms”** là assertion về **một khoảng thời gian quan sát**.
2. **“Không quá 3 event trong 1 giây”** là assertion vừa về **số lượng** vừa về **cửa sổ đo**.

### 5.1. `expectNoEvent` phải đặt sau `expectSubscription`

`StepVerifier` coi tín hiệu subscription là một sự kiện trong quá trình verify. Nếu muốn khẳng định không có data event trong khoảng đầu, viết:

```java
StepVerifier.create(
        Flux.just("late")
            .delayElements(Duration.ofSeconds(2))
)
        .expectSubscription()
        .expectNoEvent(Duration.ofMillis(500))
        .expectNext("late")
        .expectComplete()
        .verify(Duration.ofSeconds(4));
```

Ví dụ hoạt động với scheduler thực nên mất thời gian đợi. Không nên viết `expectNoEvent(...)` ngay ở đầu và bỏ qua subscription; test có thể thất bại vì chính tín hiệu `onSubscribe` chứ không vì dữ liệu đến sớm.

### 5.2. Cửa sổ có deadline cần đóng/quan sát rõ ràng

Nếu muốn kiểm tra “trong một giây không quá 3 event”, có thể đặt cửa sổ quan sát cho stream, gom các event trong cửa sổ và assert số lượng. Mẫu minh họa khi muốn phép đo **theo thời gian thực**, không kiểm tra chính xác tại mốc có race:

```java
Flux<OrderEvent> events = orderEventService.stream(id);

List<OrderEvent> observed = events
        .take(Duration.ofSeconds(1))
        .collectList()
        .block(Duration.ofSeconds(3));

assertThat(observed).isNotNull();
assertThat(observed.size()).isLessThanOrEqualTo(3);
```

Điều kiện `take(Duration)` tạo stream hữu hạn theo cửa sổ và khi kết thúc sẽ cancel upstream theo cơ chế operator phù hợp; `block` ở đây chỉ dành cho **test harness**, không phải lời khuyên dùng blocking trong handler WebFlux. Nếu tác vụ bị kẹt, timeout `block(Duration)` giới hạn thời gian chờ của test.

**Giới hạn:** scheduler, độ trễ subscribe/network và sự kiện sát ranh giới 1 giây có thể khiến số đo biến động. Với policy production, cần xác định cửa sổ đo bắt đầu từ lúc nào và có dung sai bao nhiêu. Nếu yêu cầu là **đúng 3 event theo logical time**, kiểm thử component bằng virtual time tốt hơn. Nếu yêu cầu throughput/load thật, nên dùng kiểm thử hiệu năng chuyên biệt thay vì kỳ vọng một test CI đơn giản là số đo chuẩn.

### 5.3. `take(N)` không chứng minh upstream không có phần tử thứ N+1

```java
Flux<Integer> source = Flux.range(1, 1000);

StepVerifier.create(source.take(3))
        .expectNext(1, 2, 3)
        .expectComplete()
        .verify(Duration.ofSeconds(1));
```

Đoạn test sẽ xanh dù `source` có tới 1.000 phần tử. Nó chỉ chứng minh **view được giới hạn bởi `take(3)`** trả ba phần tử rồi complete. Nếu contract của API là “backend không bao giờ trả hơn ba bản ghi”, phải kiểm tra **publisher gốc** kết thúc sau ba phần tử, hoặc assert tại DB/adapter theo đúng boundary. Đừng vô tình dùng operator cắt stream trong test để che lỗi phát dư.

## 6. Virtual time: kiểm thử timer nhanh và bớt flaky

Khi publisher dùng timer/delay của Reactor, `StepVerifier.withVirtualTime(...)` có thể điều khiển thời gian ảo thay vì ngủ đợi thật. Đây là công cụ hiệu quả cho những logic thuần reactive như retry delay, idle timeout và interval:

```java
import java.time.Duration;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

StepVerifier.withVirtualTime(
        () -> Flux.interval(Duration.ofSeconds(1)).take(3)
)
        .expectSubscription()
        .thenAwait(Duration.ofSeconds(3))
        .expectNext(0L, 1L, 2L)
        .expectComplete()
        .verify(Duration.ofSeconds(2));
```

Ba giây **logical time** được tiến nhanh nhờ virtual scheduler; timeout `verify(2 giây)` vẫn là giới hạn thời gian thực cho phép test hoàn tất. Kết quả xác minh thứ tự 0, 1, 2 và completion sau ba tick trên scheduler mà virtual time kiểm soát.

### 6.1. Vì sao phải tạo publisher **bên trong supplier**?

```java
// Dễ sai: publisher/timer được lắp ngoài phạm vi virtual scheduler.
Flux<Long> createdTooEarly =
        Flux.interval(Duration.ofSeconds(1));

StepVerifier.withVirtualTime(() -> createdTooEarly.take(3))
        // ...
        ;
```

Những operator tạo hoặc nắm giữ scheduler có thể đã được lắp trước khi virtual time được cài. Tạo publisher **trong lambda `() -> ...`** là quy tắc quan trọng để Reactor virtual time có thể điều khiển các timer dùng scheduler factory thích hợp.

Nếu source đã capture một scheduler tường minh không được virtual hóa hoặc logic sử dụng đồng hồ hệ thống/`Thread.sleep`/network thật, virtual time **không** tăng tốc được nó.

### 6.2. Kiểm tra timeout bằng virtual time

Giả sử stream đầu tiên chỉ phát sau 5 giây nhưng contract yêu cầu không im lặng quá 2 giây:

```java
StepVerifier.withVirtualTime(
        () -> Flux.interval(Duration.ofSeconds(5))
                .timeout(Duration.ofSeconds(2))
)
        .expectSubscription()
        .thenAwait(Duration.ofSeconds(2))
        .expectError(java.util.concurrent.TimeoutException.class)
        .verify(Duration.ofSeconds(2));
```

Test xác minh timeout được phát ở thời điểm logic mong đợi. Nếu trong application có `onErrorResume` chuyển lỗi timeout thành fallback event, cần assert **fallback theo hợp đồng**, không mặc định `expectError`.

### 6.3. Virtual time không thay cho tích hợp thực

Không dùng virtual time để tuyên bố đã chứng minh:

- Socket/TLS/HTTP streaming qua network thực.
- Kafka consumer nhận message trong độ trễ mục tiêu trên CI.
- R2DBC query đã thực thi trong PostgreSQL thật.
- Timeout TCP hoặc lỗi DNS của dịch vụ phụ trợ.

Virtual time xác minh **logic timer/scheduler mà nó điều khiển**. Integration test với dependency thật vẫn cần thời hạn thực, logs, health/readiness và kết quả ở ranh giới tương tác.

Do virtual scheduler có thể ảnh hưởng scheduler factory dùng chung trong lúc test, tránh chạy đồng thời các virtual-time test thao tác global scheduler với test khác nếu không cô lập được; đừng đặt việc thay scheduler thủ công ở trạng thái toàn cục sau test.

## 7. Backpressure: yêu cầu bao nhiêu không đồng nghĩa xử lý bao nhiêu

Reactive Streams có cơ chế `request(n)` để subscriber thông báo demand. `StepVerifier` cho phép kiểm tra một số hành vi backpressure với `initialRequest = 0`:

```java
import java.time.Duration;
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;

import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

List<Long> requests = new CopyOnWriteArrayList<>();

Flux<Integer> source = Flux.range(1, 5)
        .doOnRequest(requests::add);

StepVerifier.create(source, 0)
        .expectSubscription()
        .thenRequest(2)
        .expectNext(1, 2)
        .thenRequest(3)
        .expectNext(3, 4, 5)
        .expectComplete()
        .verify(Duration.ofSeconds(2));

assertThat(requests).containsExactly(2L, 3L);
```

Đoạn trên giả định AssertJ `assertThat` đã được import. Với `Flux.range` và operator `doOnRequest` đặt trực tiếp ở source như ví dụ, các request 2 rồi 3 có thể được quan sát rõ. Khi có `publishOn`, `flatMap`, `limitRate` hoặc operator prefetch, demand upstream có thể **khác** các request downstream; không được biến test minh họa thành giả định phổ quát về mọi pipeline.

### 7.1. Phân biệt `request(n)`, `take(n)` và `buffer(n)`

| Thao tác | Tác động chính | Không tự bảo đảm |
| --- | --- | --- |
| `request(n)` | Subscriber cấp quyền nhận thêm tối đa n phần tử trước khi yêu cầu mới, theo protocol demand | Không bắt upstream từ chối đọc trước/prefetch; không ép stream complete. |
| `take(n)` | Giới hạn số phần tử trong view, hoàn thành và hủy nguồn khi đủ n | Không chứng minh upstream nguyên thủy chỉ có n event. |
| `buffer(n)` | Nhóm phần tử thành list kích thước n (hoặc cuối stream có thể ít hơn) | Không làm finite stream vô hạn; có thể tăng memory và thay cách demand upstream. |
| `limitRate(...)` | Điều tiết request theo từng lô ở một phần pipeline | Không thay thế kiểm thử hiệu năng/giới hạn queue cuối cùng. |
| `timeout(d)` | Phát lỗi nếu không có tín hiệu đúng thời hạn quy định | Không bảo đảm event được xử lý chính xác, không tự dọn mọi phụ thuộc bên ngoài. |

Đối với nguồn nóng hoặc nguồn không tôn trọng backpressure, subscriber chậm có thể khiến drop, buffer, overflow error hoặc behavior khác theo operator/connector. Cần ghi rõ **chiến lược khi quá tải** (buffer bao nhiêu, drop gì, báo lỗi nào, có replay không) rồi viết test riêng cho chính sách ấy.

### 7.2. Kiểm tra hủy subscription và cleanup

Một publisher dài hạn phải có chiến lược đóng tài nguyên khi client hủy:

```java
import java.time.Duration;
import java.util.concurrent.atomic.AtomicBoolean;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

AtomicBoolean cancelled = new AtomicBoolean(false);

StepVerifier.withVirtualTime(
        () -> Flux.interval(Duration.ofSeconds(1))
                .doOnCancel(() -> cancelled.set(true))
)
        .expectSubscription()
        .thenAwait(Duration.ofSeconds(2))
        .expectNext(0L, 1L)
        .thenCancel()
        .verify(Duration.ofSeconds(2));

assertThat(cancelled).isTrue();
```

Đây là test **Reactor publisher trong JVM**, chứng minh callback hủy ở publisher test được gọi. Nó không chứng minh ngay lập tức rằng kết nối TCP đã đóng, Kafka offset đã commit hay consumer group đã giải phóng hết resource. Với các connector thật, cần bổ sung instrumentation/logs và assertion ở boundary bên ngoài.

## 8. Kiểm thử SSE qua WebFlux `WebTestClient`

`WebTestClient` hỗ trợ kiểm thử reactive HTTP. Có hai dạng sử dụng cần phân biệt:

- **Bind to application/controller/context:** xử lý request trong test process, không nhất thiết mở socket thật.
- **Bind to server qua base URL:** thực hiện HTTP qua network tới server thật, phù hợp khi muốn kiểm chứng cả transport, framing SSE và server runtime ở phạm vi local.

Trong chương này, ví dụ sau chọn **HTTP thật qua random port** để kiểm tra luồng SSE, nhưng vẫn là ứng dụng test local; nó chưa kiểm tra ingress/proxy/TLS production.

### 8.1. Controller SSE minh họa

Giả định Java 17+, Spring WebFlux và Reactor:

```java
import java.time.Duration;
import java.util.UUID;

import org.springframework.http.MediaType;
import org.springframework.http.codec.ServerSentEvent;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import reactor.core.publisher.Flux;

record OrderSignal(long sequence, String status) {}

@RestController
@RequestMapping("/api/orders")
class OrderStreamController {

    @GetMapping(
        path = "/{id}/events",
        produces = MediaType.TEXT_EVENT_STREAM_VALUE
    )
    Flux<ServerSentEvent<OrderSignal>> events(
            @PathVariable UUID id) {

        return Flux.interval(Duration.ofMillis(100))
                .map(seq -> ServerSentEvent
                        .<OrderSignal>builder()
                        .id(id + ":" + seq)
                        .event("order-update")
                        .data(new OrderSignal(seq, "PENDING"))
                        .build());
    }
}
```

Đây là **nguồn SSE mô phỏng theo timer**, không phải stream thật từ PostgreSQL hoặc Kafka; dùng để làm rõ HTTP SSE và subscription. Nguồn phát không có điểm cuối tự nhiên, vì vậy test phải giới hạn phần tử rồi cancel. Trong ứng dụng thật, nên lấy status từ reactive service/broker với ID/correlation rõ và có kiểm soát phân quyền đối với order ID.

### 8.2. Test thật qua socket: ba event đầu trong deadline

```java
import java.time.Duration;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.http.MediaType;
import org.springframework.http.codec.ServerSentEvent;
import org.springframework.test.web.reactive.server.FluxExchangeResult;
import org.springframework.test.web.reactive.server.WebTestClient;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class OrderSseHttpIT {

    @LocalServerPort int port;

    @Test
    void receivesThreeEventsAndCancelsWithinDeadline() {
        UUID id = UUID.randomUUID();

        WebTestClient client = WebTestClient.bindToServer()
                .baseUrl("http://localhost:" + port)
                .responseTimeout(Duration.ofSeconds(8))
                .build();

        FluxExchangeResult<ServerSentEvent<OrderSignal>> result =
                client.get()
                        .uri("/api/orders/{id}/events", id)
                        .accept(MediaType.TEXT_EVENT_STREAM)
                        .exchange()
                        .expectStatus().isOk()
                        .expectHeader().contentTypeCompatibleWith(
                                MediaType.TEXT_EVENT_STREAM)
                        .returnResult(
                                new ParameterizedTypeReference<
                                        ServerSentEvent<OrderSignal>>() {}
                        );

        Flux<ServerSentEvent<OrderSignal>> body =
                result.getResponseBody();

        StepVerifier.create(body)
                .assertNext(e -> {
                    assertThat(e.id()).isEqualTo(id + ":0");
                    assertThat(e.event()).isEqualTo("order-update");
                    assertThat(e.data().sequence()).isZero();
                })
                .assertNext(e -> {
                    assertThat(e.id()).isEqualTo(id + ":1");
                    assertThat(e.data().sequence()).isEqualTo(1);
                })
                .assertNext(e -> {
                    assertThat(e.id()).isEqualTo(id + ":2");
                    assertThat(e.data().sequence()).isEqualTo(2);
                })
                .thenCancel()
                .verify(Duration.ofSeconds(8));
    }
}
```

Ví dụ giả định ứng dụng được phát hiện như **Spring WebFlux server**, controller `OrderStreamController` được scan, Jackson có khả năng deserialize `OrderSignal`, và project có `spring-boot-starter-webflux`, `spring-boot-starter-test`, `reactor-test` và thư viện HTTP client tương thích. Nếu ứng dụng đồng thời có Spring MVC và WebFlux trên classpath, cần kiểm tra **web application type** được cấu hình; đừng giả định test chạy đúng Reactive stack chỉ vì dùng `Flux`.

Mẫu dùng `WebTestClient.bindToServer()` để tránh phụ thuộc vào việc phiên bản Spring Boot có auto-bind client cho random port hay không. `responseTimeout` kiểm soát hành vi client khi chờ response phù hợp với client connector; **deadline cuối cùng của cả quá trình nhận ba phần tử** được áp bởi `StepVerifier.verify(Duration)`. Hai timeout không phải một khái niệm.

**Bằng chứng nhận được:** HTTP server local trả status/content type SSE; client decode ba event có ID và sequence đúng trong ngân sách test, rồi yêu cầu cancel body subscription. **Chưa chứng minh:** order event đến từ DB/broker thật, delivery đúng khi mạng lỗi, hay server giải phóng resource ngay lập tức sau client cancel.

### 8.3. Vì sao không dùng `expectBodyList(...)` cho SSE vô hạn?

`expectBodyList` hoặc `collectList` muốn tiêu thụ đến lúc stream complete. Với endpoint không bao giờ complete, test có thể đợi vô hạn, tràn bộ nhớ hoặc đụng timeout mà không có thông tin về ba event đầu. Dùng `returnResult(...).getResponseBody()` để làm việc với `Flux` và `thenCancel()` sau khi đủ bằng chứng.

Đối với một endpoint trả **NDJSON** (`application/x-ndjson`), mỗi phần tử có thể decode thành DTO qua `bodyToFlux`/`returnResult(Dto.class)`. NDJSON và SSE có framing khác nhau: SSE có trường `event`, `id`, `data`; không thể dùng assertion của NDJSON rồi tuyên bố đã kiểm tra SSE framing.

## 9. Test hợp đồng thời gian và giới hạn số phần tử ở cấp API

Một yêu cầu streaming nên được diễn đạt thành contract có thể thực thi:

| Contract | Bài test phù hợp | Kết luận hợp lệ |
| --- | --- | --- |
| “API trả đúng 10 event rồi đóng” | Nhận 10 event, `expectComplete()`, `verify(timeout)` | Đúng số, đúng terminal trong thời hạn. |
| “SSE phát liên tục, 3 event đầu trong 5 giây” | `expectNext...` × 3, `thenCancel()`, `verify(5s)` | Ba event đầu tới đúng; client đã cancel. |
| “Không phát gì trong 200 ms đầu” | `expectSubscription().expectNoEvent(200ms)` | Không có signal trong cửa sổ quan sát. |
| “Idle trên 2 giây thì báo lỗi timeout” | `timeout(2s)` + virtual time/unit hoặc real integration test | Đúng quy tắc idle timeout ở tầng được kiểm tra. |
| “Không quá 100 event/s theo throttle” | Đếm event trong cửa sổ cố định với độ dung sai hoặc instrumentation thích hợp | Giới hạn rate tại ranh giới đo; không tự suy ra upstream throughput. |
| “Consumer yêu cầu theo lô 2 + 3” | `StepVerifier.create(..., 0).thenRequest...` | Demand và tín hiệu của pipeline xác định; không đủ để kết luận toàn broker. |
| “Khi client rời đi, resource được đóng” | Cancel test + instrumentation onCancel/dispose hoặc connector metrics | Đóng tại boundary được instrument; không khẳng định mọi tài nguyên tự dọn. |

### 9.1. Deadline tổng và deadline từng event

Ví dụ stream phát event ở mốc 0.1s, 0.2s, 4.9s:

- Rule **“3 event đầu trong 5 giây”** có thể đạt.
- Rule **“khoảng cách giữa hai event không quá 1 giây”** không đạt.
- Rule **“event đầu tiên trong 200 ms”** đạt.

Vì vậy, chỉ đặt `verify(Duration.ofSeconds(5))` cho ba event **không** chứng minh idle gap được giới hạn 1 giây. Muốn kiểm tra idle gap phải đưa timeout tương ứng vào pipeline hoặc thiết kế assertion theo từng khoảng với `expectNoEvent`/timer phù hợp.

### 9.2. Test không được “làm đẹp” tốc độ upstream

Nếu test đặt `take(3)` **trong service** để dữ liệu trông giống finite, nó có thể che một lỗi nguồn phát vô hạn. Nếu contract API đúng là “trả tối đa 3 update rồi đóng”, `take(3)` là **một phần implementation contract**, nhưng cần test rằng endpoint complete và nguồn subscription được giải phóng; nếu contract là SSE vô hạn, không ép endpoint complete chỉ để dễ test.

Nên đặt giới hạn quan sát **ở bên client test** khi cần làm việc an toàn với stream dài hạn. Đồng thời ghi rõ nó không chứng minh số phần tử toàn nguồn.

## 10. Database và messaging thật trong integration test reactive

Ví dụ HTTP timer ở phần 8 chưa đụng dependency thật. Trong module kiểm thử tích hợp, cần thêm những bài test chứng minh WebFlux phối hợp đúng với PostgreSQL, Kafka/Redis hoặc dịch vụ ngoài.

### 10.1. R2DBC khác JDBC: cấu hình kết nối và transaction khác nhau

Với Spring WebFlux + R2DBC PostgreSQL, query có thể trả `Flux<OrderRow>`. Đây là một publisher reactive; test phải **subscribe** để query chạy.

```java
Mono<Long> count = databaseClient
        .sql("select count(*) as total from orders where customer_id = :id")
        .bind("id", customerId)
        .map((row, metadata) ->
                ((Number) row.get("total")).longValue()
        )
        .one();

StepVerifier.create(count)
        .expectNext(3L)
        .expectComplete()
        .verify(Duration.ofSeconds(5));
```

Đây là ví dụ với `DatabaseClient` và bảng/query giả định. Nếu sử dụng `.block()` trong test harness để truy vấn kết quả, phải giới hạn timeout và **không** gọi blocking ở thread event-loop của WebFlux. R2DBC transaction cần reactive `ReactiveTransactionManager` và transaction context được giữ theo Reactor `Context`, không tự đồng nhất với transaction thread-local của JDBC.

### 10.2. Kết nối PostgreSQL Testcontainers đúng với R2DBC

`PostgreSQLContainer<?>` cung cấp JDBC URL cho các test JDBC truyền thống. Nếu ứng dụng dùng R2DBC, cần map sang URL `r2dbc:postgresql://...` phù hợp:

```java
@Container
static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

@DynamicPropertySource
static void reactiveDatabase(DynamicPropertyRegistry registry) {
    registry.add("spring.r2dbc.url", () ->
            "r2dbc:postgresql://"
            + postgres.getHost() + ":"
            + postgres.getMappedPort(5432) + "/"
            + postgres.getDatabaseName());
    registry.add("spring.r2dbc.username", postgres::getUsername);
    registry.add("spring.r2dbc.password", postgres::getPassword);
}
```

Ví dụ giả định đã dùng `@Testcontainers`, `@Container`, driver R2DBC PostgreSQL phù hợp, Testcontainers JUnit/PostgreSQL và Docker. `@DynamicPropertySource` cần được khai báo trên test class/nguồn hỗ trợ tương ứng; URL phải đúng host/port do Testcontainers cung cấp. Nếu ứng dụng dùng Flyway hoặc Liquibase qua JDBC để chạy migration, phải cấu hình **đường JDBC phục vụ migration** riêng theo phiên bản Spring Boot đang dùng; `spring.r2dbc.url` không tự đồng nghĩa đã chạy migration.

Đừng thay PostgreSQL bằng in-memory fake khi mục tiêu là kiểm tra reactive SQL, unique constraint, transaction isolation hoặc cách query phân trang thực. Ngược lại, một bài test chỉ kiểm tra `map`, `filter` và `timeout` của Flux thường nên dùng virtual time và nguồn giả định để chạy nhanh.

### 10.3. Broker stream và khả năng giao lại message

Khi SSE phản ánh sự kiện từ Kafka hoặc một broker khác:

```mermaid
flowchart LR
    P["Producer"] --> K[("Kafka broker")]
    K --> C["Reactive consumer/adapter"]
    C --> R["Flux<OrderEvent>"]
    R --> W["WebFlux SSE"]
    W --> H["HTTP client / StepVerifier"]
    C --> D[("Projection DB")]
```

Cần phân biệt nhiều bằng chứng:

1. **Publisher/broker test:** message có key, payload, schema và event ID đúng đã được broker chấp nhận.
2. **Consumer test:** adapter parse được message, retry/idempotency và offset/ack đúng.
3. **SSE HTTP test:** client nhận đúng event/frame, có timeout/cancel behavior.
4. **State integration test:** projection/database thể hiện tác dụng nghiệp vụ đã commit.

Việc test SSE nhận ba event không chứng minh broker chỉ gửi ba record. `take(3)` hoặc cancel body có thể ngừng subscription nhưng cơ chế consumer commit offset/close subscription còn phụ thuộc connector. Với Kafka cần kiểm tra consumer group, unique event IDs, startup assignment, retry/rebalance và redelivery khi thích hợp.

### 10.4. Subscription timing: hot stream có thể bỏ lỡ event

`Flux.interval` là cold publisher trong ví dụ, nhưng các stream dùng `Sinks.Many`, `share()` hoặc nguồn live có thể là hot. Event được phát **trước khi test subscribe** có thể không được nhận nếu không có replay buffer.

Khi integration test khởi tạo producer và consumer:

- Bảo đảm consumer/subscription đã sẵn sàng trước khi kích hoạt event.
- Dùng correlation ID và consumer group riêng cho test hoặc cô lập topic/data đúng chiến lược.
- Nếu yêu cầu replay, kiểm chứng replay theo contract, không giả định hot stream lưu lại mọi event.
- Không dùng `Thread.sleep` như cách duy nhất để “đợi consumer ready”; đợi điều kiện/assignment/readiness có thể quan sát.

## 11. Xử lý lỗi streaming mà không đánh tráo bằng chứng

Một stream có thể hoàn tất bằng ba cách từ góc nhìn test: **complete**, **error** hoặc **cancel của subscriber**. Với HTTP streaming, còn có client disconnect và lỗi transport.

| Tình huống | Điều cần test | Điều không nên kết luận |
| --- | --- | --- |
| Service trả `Flux.error` | Error type/HTTP mapping nếu chưa gửi body; signal/connection behavior sau khi stream bắt đầu | Không mặc định sẽ đổi được HTTP status sau khi response đã commit headers. |
| Không có event đủ lâu | Timeout ở tầng business/client theo contract | Chưa chắc upstream dead; có thể đơn giản là không có event hợp lệ. |
| DB reactive query lỗi | Reactor error + log SQL/driver, transaction rollback | Không suy ra request HTTP sẽ luôn trả cùng status nếu đã streaming body. |
| Client cancel | Publisher thấy cancel; resources ngừng theo connector | Không tự chứng minh broker đã ack hay toàn server resource dọn ngay. |
| Kafka redelivery | Consumer không ghi trùng projection theo event ID | Không gọi là exactly-once end-to-end nếu chưa có thiết kế/bằng chứng. |
| Server tiếp tục phát khi client chậm | Backpressure/drop/buffer/overflow theo policy | Không giả định “reactive” tự bảo đảm bộ nhớ luôn hữu hạn. |

### 11.1. Khi response đã bắt đầu, status code có thể không đổi được

Với SSE, server có thể đã gửi HTTP `200 OK` và một số event. Nếu event thứ tư gây lỗi, nhiều trường hợp **không thể thay header status thành `500`** sau khi header đã gửi. Client có thể quan sát stream bị lỗi/đóng bất thường thay vì nhận response HTTP `500` mới.

Vì thế, không viết test kỳ vọng mỗi lỗi bất kỳ trong Flux streaming đều biến thành HTTP `500`. Tách:

- Lỗi xảy ra **trước khi response được commit**: có thể ánh xạ thành HTTP status/error body theo framework/handler.
- Lỗi xảy ra **sau khi đã streaming một phần**: kiểm tra terminal behavior, protocol/transport và logs theo hợp đồng.

### 11.2. Retry có thể làm nhân đôi event

`retryWhen(...)` có thể resubscribe source sau lỗi. Nếu source đọc event bằng một cursor không có idempotency/replay semantics rõ, event trước lỗi có thể xuất hiện lại. Test nên gửi một `eventId` ổn định, cố ý làm source lỗi rồi quan sát:

```text
Source first subscription: E1, E2, ERROR
Source second subscription: E1, E2, E3, COMPLETE

Consumer thấy: E1, E2, E1, E2, E3
```

Đây là chuỗi **minh họa**. Nếu UI hoặc projection yêu cầu không lặp event, cần deduplicate theo event ID ở boundary thích hợp. Không coi `retryWhen` đồng nghĩa “đảm bảo gửi đúng một lần”.

## 12. Làm thế nào để giảm flaky do thời gian trong CI?

### 12.1. Dùng timeout đúng mục tiêu

- `StepVerifier.verify(Duration)`: bảo vệ test không treo vô hạn.
- Reactor `timeout(Duration)`: kiểm tra hoặc áp đặt **idle timeout giữa các tín hiệu** của publisher.
- `WebTestClient.responseTimeout(Duration)`: bảo vệ chờ HTTP response theo client/test connector, không tự thay cho toàn bộ deadline nhận N event.
- Socket/connect/read timeout: cấu hình ở HTTP client/transport khi yêu cầu kiểm tra tầng mạng thực.
- Timeout của broker/R2DBC: thuộc client/driver; có thể khiến Flux error trước deadline StepVerifier.

Ghi rõ trong test và báo cáo CI **timeout nào đã hết**. Một lỗi “TimeoutException” không đủ để biết stream thiếu event, Kafka consumer chưa assign hay network không kết nối.

### 12.2. Không cố định timeline quá sát

Ví dụ một Flux interval 100 ms trên CI có thể giao event tại 105, 140, 260 ms vì scheduler và máy chạy chung tài nguyên. Test contract “event đầu trong 100 ms chính xác” thường quá mong manh. Dùng ngưỡng thực tế có dung sai, đo latency của từng event nếu SLO là mục tiêu, và tách performance test khỏi chức năng.

**Không** dùng `Thread.sleep(1000)` rồi assert kích thước list như cơ chế đồng bộ chính: nếu scheduler chậm, assert có thể chạy trước dữ liệu; nếu scheduler nhanh, test mất thời gian không cần thiết. Dùng StepVerifier, Awaitility hoặc một điều kiện có thể quan sát với timeout hữu hạn.

### 12.3. Resource isolation và cleanup

- Mỗi test dùng `orderId`, `eventId` và correlation ID duy nhất.
- Không chia sẻ `Sinks.Many`/hot source toàn cục giữa test class nếu không reset/cô lập.
- Với Testcontainers, quản lý schema migration và dữ liệu PostgreSQL/Redis/Kafka rõ ràng.
- Stream mở vô hạn phải có điểm cancel/dispose trong test để không giữ connection/thread sau khi assertion.
- Kiểm tra `StepVerifier.thenCancel()` hoạt động theo thiết kế, và với dependency thật có bằng chứng tài nguyên đã đóng hoặc được giải phóng theo chính sách.
- Không rely vào một HTTP connection/body từ test trước vẫn đang mở.

## 13. Quy trình chẩn đoán khi streaming test thất bại

| Triệu chứng | Câu hỏi đầu tiên | Nguồn bằng chứng |
| --- | --- | --- |
| Test treo không kết thúc | Stream có được thiết kế vô hạn? Có `thenCancel`/`expectComplete` đúng không? | StepVerifier script, timeline tín hiệu. |
| Không nhận event đầu | Subscription đã sẵn sàng? Hot source đã phát trước? Có demand? | subscribe/request logs, consumer assignment, correlation ID. |
| Nhận thiếu N event trước deadline | Stream quá chậm, filtered, dropped hay backpressure? | Timestamp từng event, `doOnNext`/`doOnRequest`, server logs. |
| Event sai thứ tự/ID | Nguồn có bảo đảm ordering không? Có merge/parallel/retry? | Event ID, key/partition, `flatMap`/`concatMap`, broker metadata. |
| Test `expectComplete` fail | Stream vô hạn hay source đang chờ thêm input? | Contract finite/infinite, terminal logs. |
| Cancel rồi vẫn có tài nguyên chạy | Connector có propagate cancel? Worker có cleanup hook? | `doFinally`, connection metrics, consumer lifecycle. |
| Virtual time test không tiến | Publisher tạo ngoài supplier, scheduler tường minh không được virtual hóa, blocking call | Cách tạo Flux, scheduler/test harness. |
| HTTP status đúng nhưng event body lỗi | Headers đã gửi, codec/stream error sau đó | WebTestClient result, body error, server/codec logs. |
| CI chỉ thất bại khi chạy nhiều test | Shared sink/topic/ID, context caching, scheduler global, port conflicts | Test IDs, Docker logs, isolation strategy. |
| Database trả thiếu dữ liệu | Query có subscribe/commit chưa? Đọc đúng datasource? | R2DBC queries, transaction state, Testcontainers/migration logs. |

### 13.1. Ghi bằng chứng sao cho có thể tái hiện

Một báo cáo streaming failure nên gồm:

```text
Test:           OrderSseHttpIT.receivesThreeEventsAndCancelsWithinDeadline
Application:    commit / build version
Transport:      WebTestClient bindToServer; Spring WebFlux RANDOM_PORT
Endpoint:       GET /api/orders/{id}/events (id đã ẩn/giả lập an toàn)
Expected:       3 event đầu theo thứ tự trong 8 giây, sau đó cancel
Observed:       2 event; event thứ ba không đến trước deadline
Environment:    Java/Spring/Reactor versions, CI runner, profile
Dependencies:   PostgreSQL/Kafka image versions nếu test thực sự dùng chúng
Evidence:       timestamps, event IDs, server logs, StepVerifier failure,
                consumer readiness, resource metrics
```

Đây là **báo cáo minh họa**, không phải dữ liệu từ một CI run thực. Không ghi bearer token, mật khẩu, connection string chứa secret, dữ liệu cá nhân hoặc payload nhạy cảm vào log/artifact không kiểm soát.

Khi lỗi là **startup của container** thì phải xử lý Docker/Testcontainers readiness trước; khi HTTP connect thành công nhưng không có event, xem publisher/subscriber timeline; khi sự kiện đến nhưng projection sai, điều tra consumer/DB transaction. Không sửa mọi tình huống bằng tăng `verify(timeout)`.

## 14. Bài tập tình huống

### Tình huống A — Test chờ hoàn tất một SSE vô hạn

```java
StepVerifier.create(sseFlux)
        .expectNextCount(3)
        .verifyComplete();
```

**Câu hỏi:** vì sao bài test không dừng?

**Gợi ý:** contract SSE không có terminal completion. Sau khi nhận ba event, test vẫn chờ `onComplete`. Nếu mục tiêu chỉ là ba event đầu, dùng `thenCancel().verify(Duration.ofSeconds(...))`; nếu endpoint thật hứa complete sau ba event, test phải giữ `expectComplete` và lỗi là ở implementation.

### Tình huống B — `take(5)` khiến test xanh dù upstream phát 200 event

```java
StepVerifier.create(repository.stream().take(5))
        .expectNextCount(5)
        .verifyComplete();
```

**Câu hỏi:** đã chứng minh repository chỉ trả tối đa 5 record chưa?

**Gợi ý:** chưa. Test đã tự cắt kết quả ở năm phần tử. Nếu contract repository trả tối đa năm, phải kiểm tra publisher gốc complete đúng lúc hoặc kiểm chứng truy vấn pagination/limit thực ở database.

### Tình huống C — Không có event trong 200 ms đầu

```java
StepVerifier.create(delayedFlux)
        .expectNoEvent(Duration.ofMillis(200))
        .thenCancel()
        .verify();
```

**Câu hỏi:** tại sao verifier có thể báo lỗi ngay?

**Gợi ý:** `onSubscribe` cũng được tính là event. Đặt `expectSubscription()` trước `expectNoEvent`; với delay dựa trên Reactor scheduler, nên dùng virtual time để tránh sleep và kiểm tra cửa sổ rõ ràng.

### Tình huống D — Test WebFlux xanh nhưng SSE qua HTTP thật lỗi

`StepVerifier` trên service Flux chạy xanh, nhưng WebTestClient qua random port không parse được `event`/`data`.

**Gợi ý:** test service chỉ chứng minh tín hiệu Reactor, không chứng minh content type và SSE framing/codec. Dùng `WebTestClient.bindToServer()`, `Accept: text/event-stream` và `returnResult(ParameterizedTypeReference<ServerSentEvent<...>>)` để xác minh actual HTTP response.

### Tình huống E — Kafka event được gửi trước khi subscriber sẵn sàng

Một test kích hoạt producer trước, đợi 100 ms rồi mới subscribe hot Flux. Trên CI đôi lúc không nhận event và timeout.

**Gợi ý:** xác định hot/cold semantics và điểm subscribe/consumer assignment. Đợi readiness bằng tín hiệu có thể quan sát, dùng event ID riêng và test replay nếu hệ thống hứa replay; không dùng ngủ cố định để “ước lượng” thời điểm subscriber sẵn sàng.

### Tình huống F — Hủy SSE nhưng Kafka consumer vẫn giữ kết nối

HTTP client đã `thenCancel()`, nhưng server metrics cho thấy broker consumer chưa được giải phóng.

**Gợi ý:** phân biệt cancel ở HTTP body với lifecycle của adapter broker. Nếu adapter chia sẻ consumer giữa nhiều subscriber, việc giữ connection có thể là chủ đích; nếu mỗi subscriber sở hữu một resource riêng, kiểm tra `doFinally`/`usingWhen`/dispose/cancellation propagation và test resource state bằng instrumentation thay vì chỉ assert callback ở Flux giả.

### Bài tập tổng hợp

Hãy thiết kế ba test riêng cho một API SSE order:

1. **Reactor component test:** dùng `withVirtualTime` để xác minh 3 update cách nhau 1 giây logic rồi complete, hoặc cancel nếu stream không có terminal. Kiểm tra nội dung, sequence và deadline.
2. **Real HTTP streaming test:** dùng `@SpringBootTest(RANDOM_PORT)` và `WebTestClient.bindToServer()` để nhận ba SSE event trong 8 giây, kiểm tra ID/payload/content type rồi hủy.
3. **Integration với dependency thật:** dùng PostgreSQL R2DBC hoặc Kafka Testcontainers theo thiết kế ứng dụng; tạo fixture với event ID duy nhất, xác minh HTTP event đã phản ánh dữ liệu thực, rồi kiểm tra cleanup/cancel/redelivery tại boundary có thể quan sát.

Với mỗi bài, viết rõ **Given – When – Then**, publisher finite hay infinite, initial demand, giới hạn thời gian, điều kiện complete/cancel, nguồn dữ liệu nào là thật, và điều gì **chưa thể** kết luận từ kết quả xanh.

## 15. Checklist cho bài kiểm thử streaming trước khi đưa vào CI

- [ ] Đã phân biệt `Mono`, Flux hữu hạn và Flux không có terminal tự nhiên.
- [ ] Đã viết rõ số phần tử **đúng bằng**, **ít nhất** hay **nhiều nhất** trong một cửa sổ.
- [ ] Đã xác định deadline của event đầu, idle gap và deadline tổng; không trộn lẫn.
- [ ] Với stream vô hạn, có `thenCancel` hoặc cơ chế cleanup rõ, không chờ `verifyComplete` vô hạn.
- [ ] Với stream hữu hạn, kiểm tra terminal signal sau đúng số phần tử, không che phần tử thừa bằng `take(n)` trong test.
- [ ] Có assertion nội dung, ID/sequence và thứ tự khi contract yêu cầu, không chỉ `expectNextCount`.
- [ ] `expectNoEvent` xuất hiện sau `expectSubscription` khi cần xét khoảng trống dữ liệu đầu tiên.
- [ ] Các test timer thuần Reactor dùng virtual time đúng cách; publisher được tạo trong supplier.
- [ ] Không suy diễn virtual time thành bằng chứng độ trễ HTTP/DB/Kafka thực.
- [ ] Khi kiểm tra backpressure, đã phân biệt demand downstream với upstream prefetch/buffering.
- [ ] Với SSE HTTP, test đúng content type/framing bằng WebTestClient và xử lý body `Flux` có giới hạn.
- [ ] Các integration test với R2DBC/Kafka có container thật, migration/fixture phù hợp và event ID riêng.
- [ ] Dữ liệu, hot sources, consumer groups và tài nguyên dài hạn được cô lập hoặc cleanup khi cancel.
- [ ] CI có timeout hữu hạn, logs theo mốc thời gian và không để lộ secrets.
- [ ] Kết luận của test chỉ gắn với **ranh giới đã quan sát**, không nhầm `200 OK` với toàn bộ event flow đúng.

## Kết luận

Kiểm chứng streaming trong WebFlux không chỉ là xem publisher có phát dữ liệu hay không. Một test đáng tin phải chỉ rõ **bao nhiêu phần tử**, **trong bao lâu**, **theo thứ tự nào**, và **kết thúc hay hủy subscription ở đâu**. `StepVerifier` giúp kiểm tra tín hiệu Reactor, demand và terminal state; `withVirtualTime` giúp thử timer/timeout logic không phụ thuộc đồng hồ thật; `WebTestClient` qua HTTP server thật kiểm tra SSE framing và transport local; còn PostgreSQL R2DBC/Kafka Testcontainers cung cấp bằng chứng về dữ liệu và message thực. Khi hiểu đúng giới hạn của từng loại test, dùng deadline hữu hạn, tránh sleep cố định và cô lập dữ liệu/consumer, bộ kiểm thử tích hợp sẽ ổn định hơn trong CI mà không đánh đồng một vài event nhận được với toàn bộ hệ thống hoạt động chính xác.
