# Java Flow và mô hình yêu cầu dữ liệu theo nhu cầu

> **Chương:** Java bất đồng bộ  
> **Module:** `DATA_PROCESSING` — Thiết kế pipeline xử lý dữ liệu qua chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp bằng Java Collections và Stream API; phân biệt batch, streaming và xử lý phân tán, đồng thời giải quyết trạng thái, cửa sổ thời gian, điều tiết tải, lỗi và kiểm chứng kết quả.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích mô hình **push có điều tiết bằng demand**: Publisher chỉ giao `onNext` trong phạm vi yêu cầu tích lũy từ `Subscription.request(n)`, thay vì gửi không giới hạn theo tốc độ nguồn.
2. Phân biệt vai trò bốn interface trong `java.util.concurrent.Flow`: `Publisher<T>`, `Subscriber<T>`, `Subscription` và `Processor<T,R>`.
3. Mô tả vòng đời `onSubscribe → onNext* → onComplete/onError`; cách `cancel()`, lỗi protocol và việc không gọi `request` ảnh hưởng tiến độ.
4. Tính toán **outstanding demand**, nhu cầu cộng dồn, số phần tử đã giao, hàng đợi buffer và ranh giới backpressure; không nhầm `request(1)` với giới hạn tổng buffer chỉ có một phần tử.
5. Sử dụng `SubmissionPublisher` Java 17 để phát bất đồng bộ, phân biệt `submit`, `offer`, capacity, drop policy, `close` và `closeExceptionally`.
6. Viết chương trình Java 17 có `Flow.Subscriber<Payment>` tự `request(1)` sau mỗi `onNext`, đồng bộ kết thúc bằng `CountDownLatch`, đối chiếu `BigDecimal SUM/COUNT` từng khách với oracle Stream API.
7. Thiết kế `Processor`/pipeline nhiều chặng sao cho demand của downstream có ảnh hưởng đến upstream; không vô tình `request(Long.MAX_VALUE)` hoặc buffer vô hạn.
8. Phân biệt **Java Flow trong JVM** với streaming engine phân tán: offset, checkpoint, event-time window, replay, idempotent sink, retry và bảo đảm đầu ra không được Flow tự cung cấp.
9. Chọn metric, fault injection và test cases để kiểm tra demand, thứ tự, cancel, lỗi, tràn buffer, slow consumer, hot key và dữ liệu trùng.

## 2. Bài toán: nguồn nhanh hơn công đoạn xử lý

Giả sử dịch vụ đọc 6.000 thanh toán/giây nhưng bước làm giàu và lưu tổng doanh thu chỉ xử lý ổn định 2.000 thanh toán/giây. Nếu nguồn cứ gửi sang một queue không giới hạn:

\[
\Delta Q = 6.000-2.000=4.000\ \mathrm{record/giây}.
\]

Sau 30 giây, backlog có thể tăng thêm khoảng **120.000 record**, chưa tính dữ liệu tồn đọng ban đầu, retry và các biến động tốc độ. Nếu mỗi record cùng metadata tốn trung bình 500 byte:

\[
120.000\times500\approx60.000.000\ \mathrm{byte}\approx60\ \mathrm{MB}.
\]

Đây chỉ là minh họa; thực tế còn overhead object, queue, reference, key, GC, batch và state. Queue tăng không giới hạn có thể gây `OutOfMemoryError`, latency tăng mạnh, checkpoint chậm và retry storm.

**Bài toán không chỉ là chạy nhiều thread hơn.** Cần cơ chế thể hiện downstream **đang sẵn sàng nhận bao nhiêu phần tử** và đưa thông tin này ngược về phía nguồn. Java Flow cung cấp một *giao thức* cho nhu cầu đó.

```mermaid
flowchart LR
    SRC["Nguồn payment / upstream"] --> PUB["Flow.Publisher<Payment>"]
    PUB -->|onSubscribe(subscription)| SUB["Flow.Subscriber<Payment>"]
    SUB -->|"request(n): cấp nhu cầu"| PUB
    PUB -->|"onNext(payment): tối đa số được cấp"| SUB
    SUB --> PROC["Validate → filter → SUM/COUNT"]
    PROC --> SINK["Idempotent sink / report"]
```

Luồng dữ liệu đi **từ Publisher tới Subscriber** bằng `onNext`, còn luồng điều tiết (*demand signal*) đi **từ Subscriber tới Publisher** qua `request(n)`.

## 3. Demand-driven không phải “Subscriber tự kéo từng phần tử bằng next()”

Với `Iterator` hoặc Java `Stream` thông thường, bên tiêu thụ có thể gọi `next()`/terminal operation để kéo dữ liệu theo lượt. Với `Flow`:

- **Publisher** là bên phát tín hiệu `onNext(item)` tới Subscriber.
- **Subscriber** quyết định **giới hạn số tín hiệu `onNext` mới** mà nó sẵn sàng nhận thông qua `Subscription.request(n)`.
- Publisher có thể đọc, tính toán hoặc **buffer** dữ liệu bên trong theo implementation; demand chủ yếu kiểm soát việc **giao tới Subscriber**, không tự cam kết nguồn upstream đã dừng I/O đúng ngay tại số đó.
- `request(n)` **không trả về phần tử** như `Iterator.next()`; tín hiệu có thể xuất hiện bất đồng bộ sau đó.

### So sánh các cơ chế

| Cơ chế | Bên quyết định thời điểm nhận | Điều tiết tải | Lưu ý |
|---|---|---|---|
| `Iterator.next()` | Caller kéo phần tử | Giới hạn bởi vòng lặp caller | Không có chuẩn callback bất đồng bộ |
| `Stream.collect(...)` | Terminal operation kích hoạt pipeline | Có thể lazy/short-circuit | Không có `Flow.Subscription` demand |
| `BlockingQueue.take()` | Consumer chờ queue | Capacity/`put` có thể chặn producer | Không tự chuẩn hóa terminal/error protocol của Flow |
| `CompletableFuture<T>` | Kết quả bất đồng bộ đơn lẻ | Tự nó không có demand nhiều phần tử | Phù hợp một kết quả/chuỗi future |
| `Flow.Publisher<T>` | Publisher phát trong phạm vi demand | `Subscription.request(n)`, buffer tùy implementation | Một giao thức bất đồng bộ nhiều phần tử |
| Streaming engine phân tán | Source, network, operator và sink phối hợp | Backpressure + state/checkpoint/partition | Có thể cung cấp watermark, failover, connector |

Java Flow thích hợp để nối các **component bất đồng bộ trong ứng dụng**, nhưng không mặc định thay thế broker, database transaction hoặc streaming engine.

## 4. Bốn interface cốt lõi của java.util.concurrent.Flow

`Flow` xuất hiện trong Java 9 và hiện diện trong Java 17. Về mặt ý tưởng:

```java
import java.util.concurrent.Flow;

// Rút gọn chữ ký; KHÔNG viết lại interface của JDK.
interface Publisher<T> {
    void subscribe(Flow.Subscriber<? super T> subscriber);
}

interface Subscriber<T> {
    void onSubscribe(Flow.Subscription subscription);
    void onNext(T item);
    void onError(Throwable throwable);
    void onComplete();
}

interface Subscription {
    void request(long n);
    void cancel();
}

interface Processor<T, R>
        extends Flow.Subscriber<T>, Flow.Publisher<R> {
}
```

Trong chương trình thật, dùng trực tiếp `Flow.Publisher`, `Flow.Subscriber`, `Flow.Subscription` và `Flow.Processor` thay vì định nghĩa lại các interface minh họa ở trên.

| Thành phần | Vai trò | Trách nhiệm quan trọng |
|---|---|---|
| `Publisher<T>` | Nguồn phát phần tử T | Nhận `subscribe`, tạo Subscription, không giao quá demand |
| `Subscriber<T>` | Bên nhận và xử lý T | Giữ Subscription, yêu cầu nhu cầu, xử lý onNext và terminal |
| `Subscription` | Liên kết giữa một publisher và subscriber | `request(n)` tăng demand; `cancel()` ngừng quan tâm tới dữ liệu |
| `Processor<T,R>` | Vừa là Subscriber đầu vào T, vừa là Publisher đầu ra R | Biến đổi dữ liệu, chuyển tiếp demand/terminal/cancel một cách đúng đắn |

### Không nhầm Publisher với luồng dữ liệu có lưu trữ bền vững

`Publisher` là **giao diện phát dữ liệu**, không buộc implementation phải lưu bản ghi. `SubmissionPublisher` thông thường không phải replay log. Người subscribe sau khi một số phần tử đã được gửi **không được tự động đọc lại lịch sử** như consumer của một topic có retention.

Nếu cần phát lại, checkpoint và transactional sink, phải bổ sung nguồn và giao thức phù hợp ngoài `Flow`.

## 5. Vòng đời đúng: onSubscribe, onNext và terminal signal

Một Subscriber hợp lệ thường đi qua:

```mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Subscribed: onSubscribe(subscription)
    Subscribed --> Subscribed: request(n > 0)
    Subscribed --> Receiving: onNext(item) khi còn demand
    Receiving --> Receiving: onNext(item) khi còn demand
    Receiving --> Subscribed: request thêm / chờ dữ liệu
    Subscribed --> Completed: onComplete()
    Receiving --> Completed: onComplete()
    Subscribed --> Failed: onError(error)
    Receiving --> Failed: onError(error)
    Subscribed --> Cancelled: cancel()
    Receiving --> Cancelled: cancel()
    Completed --> [*]
    Failed --> [*]
    Cancelled --> [*]
```

Đây là **sơ đồ khái niệm**; có thể gọi `request` ngay trong `onSubscribe` và trong `onNext`. Các điểm quan trọng:

1. `onSubscribe(subscription)` được gọi **trước** các tín hiệu `onNext/onError/onComplete` của cùng Subscription.
2. `onNext(item)` chỉ được gửi trong phạm vi nhu cầu chưa sử dụng.
3. `onError(error)` và `onComplete()` là các tín hiệu **kết thúc loại trừ nhau**: sau khi đã terminal, không được phát thêm `onNext` cho Subscriber đó.
4. `cancel()` thể hiện Subscriber không muốn nhận tiếp. Cancellation **không bắt buộc** Publisher phải gọi `onComplete`; tín hiệu đã in-flight có thể còn được quan sát tùy implementation/timing.
5. Subscriber không yêu cầu thêm demand có thể khiến Publisher ngừng giao phần tử mới mà **không có lỗi**; đó là trạng thái chờ theo giao thức.
6. Signal tới một Subscriber phải được **tuần tự hóa theo giao thức**, không có hai lời gọi `onNext` đồng thời trên cùng Subscription từ Publisher tuân thủ chuẩn.

### Timeline thường gặp

```mermaid
sequenceDiagram
    participant P as Publisher
    participant S as Subscriber
    S->>P: subscribe(S)
    P->>S: onSubscribe(subscription)
    S->>P: subscription.request(2)
    P->>S: onNext(e-01)
    P->>S: onNext(e-02)
    Note over P,S: Demand đã tiêu hết; chưa phát e-03
    S->>P: subscription.request(1)
    P->>S: onNext(e-03)
    P->>S: onComplete()
```

Không có `onNext(e-03)` khi demand bằng 0. Tuy nhiên, một Publisher có buffer có thể **đã nạp e-03 vào hàng đợi nội bộ** trước khi được phép giao nó.

## 6. Toán học của demand: cấp tín dụng theo số phần tử

Gọi:

- `R` là tổng các giá trị `request(n)` hợp lệ từ lúc subscribe, tính với quy tắc cộng bão hòa.
- `E` là tổng số tín hiệu `onNext` đã được giao trên Subscription.
- `D` là **outstanding demand**, số tín hiệu mới tối đa được phép giao.

Mô hình đơn giản:

\[
D=\max(R-E,0),
\]

với lưu ý cộng nhu cầu theo số nguyên `long` có giới hạn `Long.MAX_VALUE`, không được tràn thành số âm.

Khi Subscriber gọi `request(3)`:

```text
Tại thời điểm đầu:
  requested = 0, emitted = 0, outstanding = 0

request(3):
  requested = 3, emitted = 0, outstanding = 3

onNext(A):
  requested = 3, emitted = 1, outstanding = 2

onNext(B):
  requested = 3, emitted = 2, outstanding = 1

request(2):
  requested = 5, emitted = 2, outstanding = 3

onNext(C), onNext(D), onNext(E):
  requested = 5, emitted = 5, outstanding = 0
```

### Lệnh request cộng dồn, không thay thế giá trị cũ

Nếu gọi `request(2)` rồi gọi `request(3)` trước khi nhận phần tử, tổng nhu cầu là **5**, không phải 3.

```text
request(2) + request(3)
  => có thể nhận tối đa 5 onNext cho đến khi cấp tiếp nhu cầu.
```

### request(Long.MAX_VALUE) là yêu cầu rất lớn

Nó thường được dùng để biểu đạt nhu cầu thực tế không giới hạn ở mức Subscription. Trong pipeline có upstream nhanh và downstream xử lý chậm, thao tác này có thể khiến ứng dụng mất cơ chế điều tiết theo từng phần tử. **Không yêu cầu vô hạn chỉ để làm cho ví dụ hết bị treo**; trước hết xác định một chiến lược demand phù hợp.

### request(0) và request âm là lỗi giao thức

`Subscription.request(n)` yêu cầu `n > 0`. Theo hợp đồng, nếu yêu cầu không dương thì Publisher phải báo lỗi `IllegalArgumentException` tới Subscriber qua `onError` (theo điều kiện xử lý lỗi/terminal của giao thức). Không xem `request(0)` như thao tác “pause an toàn”; muốn chưa nhận thêm thì **không gọi request mới** và để outstanding demand hết.

### Tránh overflow demand

Một Publisher tự cài Subscription phải dùng phép cộng **bão hòa** (*saturating addition*) hoặc cơ chế tương đương, thay vì:

```java
// SAI: có thể tràn long về số âm.
requested += n;
```

Ví dụ ý tưởng an toàn:

```java
static long saturatingAddPositive(long current, long increment) {
    // Giả định current >= 0, increment > 0.
    if (current >= Long.MAX_VALUE - increment) {
        return Long.MAX_VALUE;
    }
    return current + increment;
}
```

Hàm này chỉ minh họa phép số học demand; một Subscription đồng thời còn phải bảo vệ tính nguyên tử, visibility, cancellation, terminal và điều phối drain.

## 7. Backpressure bằng demand khác queue capacity

**Demand và capacity là hai “van” ở hai lớp khác nhau.**

- `request(n)` quy định số `onNext` mà Publisher có thể giao cho Subscriber.
- Buffer capacity quy định số bản ghi Publisher có thể lưu chờ trước khi đủ demand hoặc trước khi Subscriber xử lý kịp.
- Source rate và upstream queue quyết định lượng dữ liệu tiếp tục đi tới Publisher.
- Subscriber latency, số lượng worker và sink capacity quyết định tốc độ tiêu thụ thực tế.

```mermaid
flowchart LR
    U["Upstream 6k events/s"] --> Q["Publisher buffer giới hạn"]
    Q -->|"onNext theo demand"| S["Subscriber 2k events/s"]
    S -->|"request(1), request(batchSize)"| Q
    Q --> X{"Buffer đầy?"}
    X -->|submit| B["Producer có thể bị chặn"]
    X -->|offer với policy| O["Có thể drop/return trạng thái"]
    B --> U
    O --> U
```

Một Subscriber chỉ `request(1)` **không có nghĩa** Publisher tuyệt đối chỉ lưu một phần tử trong RAM. `SubmissionPublisher` có buffer nội bộ; producer có thể `submit` nhiều sự kiện trước khi callback `onNext` tiêu thụ, trong giới hạn capacity và cơ chế xử lý khi đầy.

### Những giới hạn cần theo dõi riêng

| Giới hạn | Ví dụ | Điều nó bảo vệ |
|---|---|---|
| Demand chưa dùng | `request(1)` | Số tín hiệu onNext được phép giao |
| Publisher buffer | `maxBufferCapacity` | Dữ liệu chờ giao trong một Subscription |
| Số task đồng thời | `maxInFlight=32` | CPU/thread/socket và độ trễ dependency |
| Bounded input queue | `ArrayBlockingQueue(1000)` | Bộ nhớ trước Publisher |
| HTTP rate limit | 100 request/giây | Dịch vụ làm giàu bên ngoài |
| Batch size | 500 events/batch | Kích thước xử lý và checkpoint |
| Sink throughput | 2.000 events/giây | Mức xử lý thực có hiệu lực |
| Retry budget | 3 lần/10 giây | Tránh khuếch đại quá tải |

**Đừng tăng buffer vô hạn để che sự mất cân đối tốc độ**. Chỉ thay vị trí lỗi từ downstream sang bộ nhớ upstream.

## 8. SubmissionPublisher: implementation tiện dụng trong JDK

`java.util.concurrent.SubmissionPublisher<T>` là một `Flow.Publisher<T>` có sẵn từ Java 9. Nó sử dụng executor để phát tín hiệu tới subscriber và duy trì buffer có giới hạn theo cấu hình.

Các API thông dụng:

```java
ExecutorService executor = Executors.newSingleThreadExecutor();

SubmissionPublisher<String> publisher =
    new SubmissionPublisher<>(executor, 8);

publisher.subscribe(subscriber);
publisher.submit("e-01");
publisher.submit("e-02");
publisher.close();
```

Đây là **đoạn minh họa không đầy đủ**: `subscriber` cần implement `Flow.Subscriber<String>`, application phải quản lý terminal, executor shutdown và các lỗi.

### Những điều đáng nhớ

1. `subscribe` đăng ký một Subscriber; giao thức callback có thể diễn ra bất đồng bộ qua executor.
2. `submit(item)` nhận phần tử và có thể **block** cho tới khi có không gian buffer theo contract khi tài nguyên đầy.
3. `offer(...)` cung cấp cách thử nạp với handling khi buffer đầy, bao gồm callback xử lý overflow theo overload.
4. `close()` báo kết thúc bình thường sau khi những phần tử đã chấp nhận được xử lý theo giao thức; terminal callback `onComplete` không nhất thiết chạy ngay trước khi `close` trả về.
5. `closeExceptionally(error)` đóng với lỗi, dùng `onError` cho Subscriber theo giao thức.
6. `SubmissionPublisher` là **fan-out publisher**: một item có thể được đưa tới nhiều subscriber, mỗi subscriber có demand/buffer riêng; không tự là work queue với một item chỉ cho một worker.
7. `SubmissionPublisher` **không phải durable message broker**; sau restart không có lịch sử retained để replay trừ khi ứng dụng thiết kế thêm lưu trữ nguồn.

### Không suy từ giá trị submit ra business ACK

`submit` trả về thông tin ước lượng về lag/buffer của subscribers (theo API), không phải xác nhận rằng mọi subscriber đã xử lý thành công, checkpoint đã bền vững hoặc database sink đã commit. **Một event đã vào buffer không đồng nghĩa payment được tính vào báo cáo cuối**.

## 9. Dữ liệu ví dụ: vừa kiểm demand vừa đối soát SUM/COUNT

Bài dùng bảy bản ghi đã chuẩn hóa:

| sourceOrdinal | eventId | customerId | status | amountUsd |
|---:|---|---|---|---:|
| 0 | e-04 | c-02 | PAID | 5.00 |
| 1 | e-01 | c-01 | PAID | 100.00 |
| 2 | e-05 | c-03 | PENDING | 999.00 |
| 3 | e-03 | c-02 | PAID | 40.00 |
| 4 | e-07 | c-03 | PAID | 7.50 |
| 5 | e-02 | c-01 | PAID | 20.50 |
| 6 | e-06 | c-03 | PAID | 12.50 |

Hợp đồng:

- Mọi event được validate; `PENDING` không tính vào doanh thu.
- Mỗi event trong source snapshot có `eventId` duy nhất.
- `BigDecimal` có scale đúng 2, amount không âm, `customerId` không rỗng.
- `Flow.Subscriber` gọi `request(1)` ban đầu; sau khi xử lý thành công một item mới gọi `request(1)` cho lượt kế tiếp.
- Sau `onComplete`, so kết quả với phép tính độc lập bằng Java Stream API.
- **Không có retry/duplicate** trong ví dụ này; vấn đề idempotent sink được phân tích riêng.

Oracle:

| customerId | SUM(amountUsd) | COUNT(PAID) |
|---|---:|---:|
| c-01 | 120.50 | 2 |
| c-02 | 45.00 | 2 |
| c-03 | 20.00 | 2 |
| **Tổng** | **185.50** | **6** |

Tổng `onNext` được giao = **7**. Số record PAID = **6**, PENDING = **1**. Đây là ba metric khác nhau: **delivered**, **eligible** và **filtered**.

## 10. Java 17 hoàn chỉnh: SubmissionPublisher và request từng phần tử

Mẫu này có một `SubmissionPublisher<Payment>` dùng executor một luồng để tín hiệu callback theo thứ tự dễ kiểm soát; một Subscriber tính toán `SUM/COUNT` và chỉ cấp demand **một phần tử mỗi lần**. `CountDownLatch` dùng để chờ `onComplete/onError` trước khi kiểm chứng.

Lưu thành `JavaFlowDemandExample.java`:

```java
import java.math.BigDecimal;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Flow;
import java.util.concurrent.SubmissionPublisher;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;
import java.util.stream.Collectors;

public class JavaFlowDemandExample {
    enum Status { PAID, PENDING }

    record Payment(
        String eventId,
        String customerId,
        Status status,
        BigDecimal amountUsd
    ) {}

    record Stats(BigDecimal sumUsd, long count) {
        Stats plus(Stats other) {
            return new Stats(
                sumUsd.add(other.sumUsd()),
                Math.addExact(count, other.count())
            );
        }
    }

    static void validate(Payment p) {
        if (p == null
                || p.eventId() == null || p.eventId().isBlank()
                || p.customerId() == null || p.customerId().isBlank()
                || p.status() == null
                || p.amountUsd() == null
                || p.amountUsd().signum() < 0
                || p.amountUsd().scale() != 2) {
            throw new IllegalArgumentException("INVALID_PAYMENT");
        }
    }

    static Payment p(
            String id, String customer, Status status, String amount) {
        return new Payment(
            id, customer, status, new BigDecimal(amount));
    }

    static final class RevenueSubscriber
            implements Flow.Subscriber<Payment> {

        private final CountDownLatch terminal = new CountDownLatch(1);
        private final AtomicReference<Throwable> failure =
            new AtomicReference<>();
        private final Map<String, Stats> totals = new HashMap<>();

        private Flow.Subscription subscription;
        private long received;
        private long paid;
        private long filtered;

        @Override
        public void onSubscribe(Flow.Subscription s) {
            if (subscription != null) {
                s.cancel(); // Không nhận hai subscription vào một state.
                return;
            }
            subscription = s;
            s.request(1);  // Chỉ cho phép 1 onNext mới ban đầu.
        }

        @Override
        public void onNext(Payment payment) {
            try {
                validate(payment);
                received = Math.addExact(received, 1);
                if (payment.status() == Status.PAID) {
                    totals.merge(
                        payment.customerId(),
                        new Stats(payment.amountUsd(), 1),
                        Stats::plus
                    );
                    paid = Math.addExact(paid, 1);
                } else {
                    filtered = Math.addExact(filtered, 1);
                }

                // Xử lý item xong mới cấp thêm một tín dụng.
                subscription.request(1);
            } catch (RuntimeException error) {
                failure.compareAndSet(null, error);
                subscription.cancel();
                terminal.countDown();
            }
        }

        @Override
        public void onError(Throwable error) {
            failure.compareAndSet(null, error);
            terminal.countDown();
        }

        @Override
        public void onComplete() {
            terminal.countDown();
        }

        boolean await(long timeout, TimeUnit unit)
                throws InterruptedException {
            return terminal.await(timeout, unit);
        }

        Throwable failure() { return failure.get(); }

        // Chỉ gọi sau khi terminal latch đã hoàn tất.
        Map<String, Stats> snapshot() { return Map.copyOf(totals); }
        long received() { return received; }
        long paid() { return paid; }
        long filtered() { return filtered; }
    }

    public static void main(String[] args)
            throws InterruptedException {

        List<Payment> source = List.of(
            p("e-04", "c-02", Status.PAID, "5.00"),
            p("e-01", "c-01", Status.PAID, "100.00"),
            p("e-05", "c-03", Status.PENDING, "999.00"),
            p("e-03", "c-02", Status.PAID, "40.00"),
            p("e-07", "c-03", Status.PAID, "7.50"),
            p("e-02", "c-01", Status.PAID, "20.50"),
            p("e-06", "c-03", Status.PAID, "12.50")
        );
        source.forEach(JavaFlowDemandExample::validate);

        // Oracle độc lập: chỉ dùng Collection/Stream API.
        Map<String, Stats> expected = source.stream()
            .filter(p -> p.status() == Status.PAID)
            .collect(Collectors.toMap(
                Payment::customerId,
                p -> new Stats(p.amountUsd(), 1),
                Stats::plus
            ));

        ExecutorService executor = Executors.newSingleThreadExecutor();
        RevenueSubscriber subscriber = new RevenueSubscriber();

        try (SubmissionPublisher<Payment> publisher =
                new SubmissionPublisher<>(executor, 8)) {
            publisher.subscribe(subscriber);

            // Bảy item ít hơn buffer cấu hình, nhưng producer
            // vẫn có thể buffer trước khi subscriber request.
            for (Payment payment : source) {
                publisher.submit(payment);
            }
            publisher.close(); // Phát terminal khi xử lý xong dữ liệu.

            if (!subscriber.await(10, TimeUnit.SECONDS)) {
                throw new IllegalStateException("FLOW_TIMEOUT");
            }
            if (subscriber.failure() != null) {
                throw new IllegalStateException(
                    "FLOW_SUBSCRIBER_FAILED",
                    subscriber.failure());
            }

            Map<String, Stats> actual = subscriber.snapshot();
            if (subscriber.received() != 7
                    || subscriber.paid() != 6
                    || subscriber.filtered() != 1
                    || !actual.equals(expected)
                    || !new Stats(new BigDecimal("120.50"), 2)
                        .equals(actual.get("c-01"))
                    || !new Stats(new BigDecimal("45.00"), 2)
                        .equals(actual.get("c-02"))
                    || !new Stats(new BigDecimal("20.00"), 2)
                        .equals(actual.get("c-03"))) {
                throw new AssertionError("FLOW_RECONCILIATION_FAILED");
            }

            System.out.println(
                "Received=" + subscriber.received()
                + " Paid=" + subscriber.paid()
                + " Filtered=" + subscriber.filtered());

            new TreeMap<>(actual).forEach((customer, stats) ->
                System.out.println(
                    customer
                    + " sum=" + stats.sumUsd().toPlainString()
                    + " count=" + stats.count()));

            System.out.println("Flow matches Stream oracle=true");
        } finally {
            executor.shutdownNow();
        }
    }
}
```

Kết quả dự kiến:

```text
Received=7 Paid=6 Filtered=1
c-01 sum=120.50 count=2
c-02 sum=45.00 count=2
c-03 sum=20.00 count=2
Flow matches Stream oracle=true
```

**Giới hạn cố ý:** ví dụ sử dụng `SubmissionPublisher` với buffer tối đa cấu hình 8 item và subscriber request từng item; nó **không** chứng minh trong mọi thời điểm publisher chỉ giữ một item, không mô phỏng nguồn vô hạn và không persist checkpoint. `CountDownLatch` chỉ đồng bộ việc đọc kết quả sau terminal trong cùng JVM; nó không phải ACK broker hay transaction commit ở sink.

### Vì sao chương trình chờ onComplete?

`SubmissionPublisher` phát callback bất đồng bộ; code thực hiện `submit` rồi gọi `close` không được lập tức đọc `totals` như thể subscriber đã xử lý xong. `terminal.await(...)` giúp xác nhận mọi callback trước terminal đã được quan sát theo giao thức.

### Vì sao không dùng `Thread.sleep(...)` để đoán kết thúc?

Sleep cố định không tạo quan hệ đồng bộ hoặc ràng buộc rằng `onComplete` đã xảy ra. Hệ chậm, GC hoặc tải CPU có thể làm sleep thiếu; hệ nhanh làm sleep thừa. `CountDownLatch` hoặc cơ chế completion/error phù hợp có ý nghĩa chính xác hơn. Timeout là **điều kiện kiểm soát lỗi**, không phải phương pháp hoàn tất bình thường.

### Vì sao code không dùng HashMap đồng thời?

Ví dụ dùng một subscriber nhận callback tuần tự theo contract và executor một luồng. Map chỉ bị sửa trong callback và chỉ được đọc sau latch; không có shared concurrent updates. Nếu nhiều subscriber cùng cập nhật một map chung hoặc callback của nhiều nguồn độc lập, phải thiết kế ownership/aggregation/thread safety riêng.

### Vì sao xử lý RuntimeException trong onNext?

Nếu validation/tổng hợp thất bại, subscriber ghi nhận lỗi, `cancel()` và giải phóng latch để main không đợi mãi. Không được coi record lỗi là payment hợp lệ hoặc tự tiếp tục `request(1)` sau lỗi chưa được xử lý. Đây là lựa chọn **fail-fast cho ví dụ**; production có thể chuyển record sang quarantine bền vững rồi mới quyết định ACK theo hợp đồng.

### Chú ý về subscriber terminal sau cancel

Trong ví dụ, `cancel()` không nhất thiết khiến Publisher gọi `onComplete`. Vì vậy lỗi bắt trong `onNext` **tự countDown latch**. Việc đợi duy nhất `onComplete` sau mọi cancellation có thể khiến ứng dụng bị treo.
## 11. Phân tích dòng chảy demand của ví dụ

Giả sử ban đầu Publisher đã `submit` bảy Payment vào buffer trong lúc Subscriber mới đăng ký. Sau khi `onSubscribe` được gọi, Subscriber `request(1)`:

```text
T0: Subscriber onSubscribe → request(1)
    outstanding demand = 1

T1: Publisher giao onNext(e-04)
    outstanding demand trước khi cấp thêm = 0
    Subscriber validate + aggregate c-02 += 5.00
    Subscriber request(1)

T2: Publisher giao onNext(e-01)
    Subscriber aggregate c-01 += 100.00
    Subscriber request(1)

T3: Publisher giao onNext(e-05 PENDING)
    Subscriber filtered += 1
    Subscriber request(1)

...
T7: Publisher giao onNext(e-06)
    Subscriber aggregate c-03 += 12.50
    Subscriber request(1)

T8: Publisher đã close và không còn item chờ → onComplete
    CountDownLatch được giải phóng
```

**Đây là dòng thời gian logic**, không phải bằng chứng rằng `submit` chỉ chạy một lần sau mỗi `request`. Producer có thể nạp trước vào buffer. Trong ví dụ `request(1)` được gọi khi xử lý xong **mỗi** item, kể cả PENDING đã bị filter: tín dụng demand đếm số item `onNext`, không chỉ item PAID.

### Tại sao request thêm sau khi xử lý?

Nếu request thêm ngay đầu `onNext` trong khi còn thực hiện I/O/ghi sink nặng, Publisher có thể coi downstream đã sẵn sàng nhận item mới dù worker chưa hoàn tất. Theo thiết kế cụ thể, điều đó làm tăng số công việc in-flight hoặc buffer ở tầng sau.

Tuy nhiên, gọi request sau khi xử lý **không** tự bảo đảm dữ liệu đã commit bền vững; ví dụ chỉ cộng Map trong RAM. Với sink thật, điều kiện request/ACK nên gắn với mức hoàn tất mong muốn và ngân sách concurrency; xem mục về checkpoint và effect.

### Tại sao có thể còn outstanding demand sau item cuối?

Mẫu `request(1)` sau mọi `onNext` cuối cùng sẽ cấp thêm một tín dụng dù nguồn không còn item. Publisher vẫn có thể gọi `onComplete()` mà **không phải gửi thêm một `onNext` để tiêu thụ tín dụng đó**. `request(n)` là giới hạn trên số phần tử có thể giao, không phải lời hứa có đúng n phần tử.

### Demand không phải checkpoint

`onNext(e-02)` được nhận và `request(1)` lần sau không đồng nghĩa broker đã ghi nhận `nextOffset=6`. Nếu sink commit nhưng source chưa ACK, event có thể bị phát lại; xử lý bằng idempotency hoặc transaction phù hợp.

## 12. Gửi từ producer: submit có thể chờ, offer có chính sách đầy buffer

`SubmissionPublisher.submit(item)` và `offer(item,...)` phục vụ mục tiêu khác nhau:

| API | Khi buffer chật | Giá trị trả về/ý nghĩa | Rủi ro |
|---|---|---|---|
| `submit(item)` | Có thể chặn caller để chờ có chỗ cho subscriber chậm | Thông tin ước lượng độ trễ/lag, **không phải ACK nghiệp vụ** | Caller thread bị chặn nếu downstream không request |
| `offer(item, onDrop)` | Có thể từ chối/drop item theo chính sách callback | Giá trị theo hợp đồng `offer`, có thể âm khi có drop | Mất dữ liệu nếu policy cho phép drop |
| `offer(item, timeout, unit, onDrop)` | Chờ trong thời hạn rồi xử lý overflow | Kết quả offer/lag hoặc drop theo API | Phải chọn phản ứng khi timeout |
| `close()` | Báo không nhận thêm, phát kết thúc bình thường | Chưa đồng nghĩa database sink đã commit | Gọi quá sớm gây thiếu event |
| `closeExceptionally(error)` | Đóng theo đường lỗi | Subscriber nhận tín hiệu lỗi theo protocol | Không tự rollback side effect đã xảy ra |

### Ví dụ dùng offer có đo drop

```java
AtomicInteger dropCallbacks = new AtomicInteger();

int result = publisher.offer(
    payment,
    (subscriber, item) -> {
        dropCallbacks.incrementAndGet();
        return false; // Không thử lại; cho phép drop.
    }
);

if (result < 0) {
    // Theo API, ít nhất một subscriber bị drop item.
    // Đây là mất dữ liệu với pipeline doanh thu nếu không có replay.
}
```

Đây là **đoạn minh họa**; cần import `java.util.concurrent.atomic.AtomicInteger` và có biến `publisher/payment` trong scope. `onDrop` có thể được gọi khi buffer không nhận được item; trả `true` để yêu cầu thử lại một lần theo cơ chế API, **không phải** giải pháp retry bền vững hoặc bảo đảm chắc chắn không mất.

Với dữ liệu doanh thu, không nên âm thầm chọn drop chỉ để giảm latency. Nếu business cho phép sampling/drop, phải định nghĩa điều kiện và metric rõ; nếu không cho phép mất event, dùng backpressure, bounded durable handoff hoặc source replay.

### Không block một executor đang cần để giải phóng buffer

Một lỗi thiết kế là để upstream `submit` chạy trong **cùng một single-thread executor** mà downstream cần để nhận `onNext` và gọi `request`. Khi buffer đầy, `submit` block; executor không còn thread để chạy callback downstream giải phóng buffer → có thể deadlock/starvation.

Khi dùng `SubmissionPublisher` trong pipeline nhiều stage:

- Xem xét executor riêng hoặc phân phối thread phù hợp cho các thao tác có thể block.
- Không thực hiện HTTP I/O blocking dài trong callback của một executor nhỏ mà không có quota.
- Cần timeout/cancellation và instrument queue/latency.
- Không gọi `submit` cho một pipeline tuần hoàn nếu không có kế hoạch tránh reentrant deadlock.
- Thử stress test với subscriber không request hoặc request rất chậm.

## 13. Mô hình điều tiết theo lô: request(batchSize)

Mẫu `request(1)` dễ hiểu và giới hạn tín dụng, nhưng chi phí per-item request và callback có thể không tối ưu cho throughput cao. Subscriber có thể cấp một **cửa sổ demand**:

```text
onSubscribe:
  request(32)
  outstanding = 32

onNext(item):
  xử lý item
  sau mỗi 16 item đã xử lý xong:
    request(16) để bù tín dụng

⇒ outstanding demand dao động, không tăng vô hạn
```

Đoạn trên là thuật toán khái niệm; khi xử lý async cần phân biệt **đã nhận** với **đã hoàn tất xử lý**. Chỉ refill khi đủ capacity thật ở downstream.

### Bù tín dụng theo hoàn tất khác bù theo nhận

Giả sử mỗi `onNext` chỉ đưa event vào queue để worker khác xử lý. Nếu Subscriber lập tức request thêm 1 sau khi enqueue, lượng queue có thể tăng vượt khả năng sink, trừ khi queue có capacity/backpressure phù hợp.

Một cơ chế đúng hơn cho async:

1. Có tối đa `maxInFlight` công việc tại downstream.
2. Khi `onNext` nhận item, **chiếm một slot**.
3. Chỉ khi completion (bao gồm policy thành công/lỗi) giải phóng slot mới phát `request(1)`.
4. Khi queue đầy, không cấp tín dụng mới; nếu đã cấp sẵn demand, cần giới hạn thêm buffer/trạng thái tương ứng.
5. Nếu pipeline bị dừng, `cancel` và xử lý nốt/rollback các item in-flight theo hợp đồng.

### Demand theo record không giới hạn byte/CPU

`request(32)` cho phép 32 tín hiệu `onNext`, nhưng một phần tử có thể chứa file 100 MB, danh sách 1 triệu child hoặc dữ liệu nén cần giải nén. Muốn bảo vệ RAM/CPU, cần thêm **quota theo byte, fan-out, time và bộ nhớ keyed state** ngoài request count.

### Adaptive demand

Một hệ có thể thay batchSize theo latency p95, queue depth, memory pressure và rate limit. Tuy nhiên cần tránh oscillation: tăng quá nhanh sau thời gian yên ắng, giảm quá chậm khi sink quá tải. Đây là thiết kế điều tiết tải riêng, không phải hành vi tự có của `Flow.request(n)`.

## 14. Processor: vừa nhận upstream, vừa phát downstream

`Flow.Processor<T,R>` mở rộng cả `Flow.Subscriber<T>` và `Flow.Publisher<R>`. Nó thường biểu diễn một stage:
- Nhận Payment từ Publisher nguồn.
- Validate/filter/normalize hoặc chuyển Payment sang Contribution.
- Phát Contribution tới Subscriber tiếp theo.
- Điều phối demand của subscriber cuối với upstream.
- Chuyển terminal/error/cancel phù hợp.

```mermaid
flowchart LR
    A["Publisher<RawPayment>"] --> B["Processor<RawPayment, Payment>"]
    B --> C["Processor<Payment, Contribution>"]
    C --> D["Subscriber<Contribution>"]
    D -->|"request(n)"| C
    C -->|"demand upstream phù hợp"| B
    B -->|"demand upstream phù hợp"| A
    A -->|"onNext(raw)"| B
    B -->|"onNext(payment)"| C
    C -->|"onNext(contribution)"| D
```

### Demand xuyên hai tầng không luôn 1:1

Một Processor filter có thể đọc 10 Payment nhưng chỉ phát 4 PAID; một Processor `flatMap` có thể nhận 1 Order và phát 100 OrderLines. Vì thế:

\[
\mathrm{upstreamDemand}\neq\mathrm{downstreamDemand}
\]

trong trường hợp tổng quát.

**Ví dụ filter:** Subscriber cuối request(3) contributions, Processor có thể phải request thêm hơn 3 Payment đầu vào nếu có PENDING. **Ví dụ fan-out:** Subscriber cuối request(3) dòng hàng; một Order upstream có thể tạo 100 dòng, nên Processor phải giữ phần chưa phát hoặc có chiến lược mở rộng lười có buffer giới hạn.

### Không đơn giản chuyển thẳng request(n) nếu cardinality đổi

```text
Downstream request(2)
Upstream cấp 2 Order
Order-1 có 1.000 dòng
Order-2 có 0 dòng
```

Nếu Processor phát cả 1.000 dòng ngay lập tức, nó **vi phạm** demand của downstream chỉ có 2. Nếu giữ 998 dòng trong bộ nhớ, lại cần kế hoạch capacity/backpressure/cancel. Nếu bỏ phần dư, mất dữ liệu. Thiết kế Processor phải thực sự quản lý output queue và outstanding demand.

### Naive Processor request vô hạn là mất backpressure

```java
// Pseudocode mang tính cảnh báo:
@Override
public void onSubscribe(Flow.Subscription upstream) {
    this.upstream = upstream;
    upstream.request(Long.MAX_VALUE);
}
```

Nó có thể làm upstream tiếp tục gửi dù downstream ngừng request. Một `Processor` production cần accounting hai chiều, bound queue, terminal/cancellation và cơ chế error/replay. Không chỉ implement bốn callback rồi coi đã có backpressure.

## 15. Async I/O và completion-order: demand không bảo đảm thứ tự nghiệp vụ

Trong `onNext` có thể gọi API enrich bất đồng bộ:

```java
CompletableFuture<EnrichedPayment> future =
    enrichAsync(payment);
```

Đây là pseudocode: `enrichAsync`, `EnrichedPayment` cần được định nghĩa theo dự án. Cần phân biệt:

- **Delivery order:** thứ tự Publisher gửi `onNext` trên Subscription.
- **Completion order:** thứ tự các `CompletableFuture` hoàn tất; có thể khác.
- **Business order:** event-time, sequence/revision theo paymentId, source partition/offset.
- **Publication order:** thứ tự các kết quả được commit/consumer đọc.

Ví dụ:

```text
Offset 40: bắt đầu enrich, hoàn tất sau 100ms
Offset 41: bắt đầu enrich, hoàn tất sau 5s
Offset 42: bắt đầu enrich, hoàn tất sau 20ms

Completion order: 42,40,41
Source order:     40,41,42
```

Không lấy `max(completedOffset)+1` làm checkpoint khi offset 41 còn pending. Source progress chỉ được vượt qua **dải đã hoàn tất liên tục** nếu không có durable handoff khác:

```text
40 committed
41 pending
42 committed

safe nextOffset = 41, KHÔNG phải 43
```

Sau 41 hoàn tất an toàn, coordinator có thể advance qua 42 tới 43. `Flow.request` điều tiết số item được giao, **không tự duy trì contiguous checkpoint** hoặc serialize hoàn tất async task.

### Bảo toàn thứ tự khi cần

Với CDC `(paymentId, revision)`, một version cũ hoàn tất muộn không được ghi đè version mới. Có thể:
- Giữ xử lý per-key tuần tự.
- Ghi với conditional version/fencing.
- Dùng reorder buffer có giới hạn.
- Tái cấu trúc để stage tiếp theo chỉ nhận các kết quả đã được xác nhận đúng thứ tự.

Các lựa chọn đó cần thiết kế state/checkpoint ngoài Flow.

## 16. Cách nhận biết lỗi Subscriber và trách nhiệm xử lý

`onError(Throwable)` là tín hiệu lỗi từ Publisher. Nhưng lỗi trong code của chính `Subscriber.onNext` là trách nhiệm của ứng dụng; không được mặc định Publisher sẽ bắt và thông báo lại `onError` theo cách mình muốn.

Trong ví dụ:
- `onNext` bọc logic bằng `try/catch(RuntimeException)`.
- Lỗi được ghi vào `failure`.
- Gọi `subscription.cancel()` để không muốn nhận tiếp.
- `CountDownLatch` được giải phóng ngay cho main.
- Main thấy lỗi và **không báo `Reconciled=true`**.

### Các lỗi cần phân loại

| Loại lỗi | Ví dụ | Hướng xử lý |
|---|---|---|
| Data validation | Amount sai scale, customerId null | Reject/quarantine hoặc fail theo policy |
| Business consistency | Duplicate event ID khác payload | Conflict, không cộng bừa |
| Transient I/O | HTTP 429/503 | Retry budget + backoff + jitter |
| Permanent I/O | 401, schema không hỗ trợ | Fail/quarantine/alert, không retry vô hạn |
| Publisher protocol | `request(0)`, onNext quá demand | Lỗi giao thức, dừng/fail |
| Callback exception | `Math.addExact` overflow, bug | Cancel, ghi lỗi, không coi đã xử lý đủ |
| Sink commit uncertain | Timeout sau gửi request | Query status hoặc retry cùng idempotency key |
| Resource exhaustion | Buffer/queue đầy | Backpressure, bounded state, giảm concurrency |
| Cancellation/shutdown | Job bị dừng | Quản lý in-flight và checkpoint/rollback rõ |
| Timeout chờ terminal | Subscriber không tiến triển | Chẩn đoán demand/callback/producer/terminal, không suy đoán hoàn thành |

### Signal sau terminal là bất hợp lệ

Khi `onComplete` hoặc `onError` đã xảy ra cho Subscriber đó, Publisher không được tiếp tục `onNext`. Một Subscriber tự viết có thể đánh dấu trạng thái terminal, kiểm thử rằng các tín hiệu không xuất hiện lặp và từ chối xử lý thêm business effect nếu implementation ngoại vi lỗi giao thức.

### Không nuốt exception rồi tiếp tục request

Một mẫu nguy hiểm:

```java
@Override
public void onNext(Payment p) {
    try {
        saveToDatabase(p);
    } catch (Exception ignored) {
        // Mất payment nhưng vẫn tiến độ?
    }
    subscription.request(1);
}
```

Đây là pseudocode; `saveToDatabase` phải định nghĩa. Nếu save thất bại mà vẫn ACK nguồn hoặc tiếp tục đóng góp không có durable handoff, dữ liệu có thể mất. Cần policy về retry/quarantine/fail và phân biệt request Flow (tiến hành nhận thêm) với ACK nguồn (xác nhận đã xử lý an toàn).

## 17. Cancellation: dừng tín dụng, nhưng việc đang làm vẫn cần giải quyết

Khi một Subscriber không còn muốn nhận dữ liệu, có thể gọi:

```java
subscription.cancel();
```

Ý nghĩa:
- Yêu cầu hủy Subscription, không nhận thêm item mới theo ý định.
- Có thể vẫn có tín hiệu đã được xếp lịch/in-flight trước khi hủy.
- Không tự bảo đảm `onComplete()` sẽ được gọi.
- Không tự dừng HTTP request đã gửi, transaction DB đang xử lý hoặc các task riêng mà callback đã tạo.
- Không tự tạo checkpoint hoặc khôi phục source.

### Shutdown cần hai lớp

1. **Luồng dữ liệu:** cancel subscription, đóng Publisher đúng giao thức, giải phóng executor/cursor/buffer.
2. **Công việc có hiệu lực:** đợi hoặc hủy task đang xử lý, rollback/commit theo policy, xác nhận sink state, giữ source position để replay.

Nếu chỉ gọi `cancel` rồi xóa ngay một queue chứa item đã ACK broker, có thể mất payment. Nếu đã commit sink nhưng offset chưa ACK, replay phải không làm cộng trùng.

### Không giả định cancel là “pause/resume”

`cancel()` thường kết thúc Subscription. Muốn tạm dừng nhận thêm trong Flow demand-driven, có thể **không phát request mới** khi outstanding về 0, rồi request tiếp trên Subscription đang hoạt động. Nếu đã request nhiều phần tử trước đó, phải xử lý/cất giữ lượng tín dụng đã cấp; không thể đơn giản “rút lại” demand đã grant bằng `request(-n)`.

## 18. Multiple subscribers: broadcast không phải queue chia việc

`SubmissionPublisher` hỗ trợ nhiều subscriber được đăng ký; một item mới được publish có thể được phân phối cho **mỗi Subscriber**, không phải chỉ một worker nhận item như work queue có cạnh tranh tiêu thụ.

```mermaid
flowchart TD
    P["SubmissionPublisher<Payment>"] --> A["Subscriber A: realtime dashboard"]
    P --> B["Subscriber B: analytics metrics"]
    P --> C["Subscriber C: audit"]
    A --> R["request(32)"]
    B --> S["request(1)"]
    C --> T["request(8)"]
```

**Hệ quả quan trọng:**
- A, B, C có demand và buffer độc lập.
- Một Subscriber chậm có thể ảnh hưởng `submit` nếu buffer của nó đầy.
- Nếu dùng `offer` với chính sách drop, có thể có Subscriber không nhận được item trong khi Subscriber khác đã nhận.
- `close`, error và cancellation được quan sát theo từng Subscription.
- Không có bảo đảm mọi Subscriber đã commit nghiệp vụ chỉ vì Publisher nhận `submit` thành công.

### Fan-out và exactly-once

Nếu cả A và B đều gọi `revenue += amount` vào **cùng** sink mà không phân vùng quyền sở hữu, một payment có thể được tính hai lần ngay cả khi mỗi Subscriber tự nhận đúng một lượt. Cần thiết kế mỗi subscriber có **nhiệm vụ/sink riêng** hoặc một coordinator có quyền ghi duy nhất theo business key. Broadcast không phải load balancing.

### Work queue khác broadcast

Nếu muốn N worker chia nhau xử lý mỗi payment một lần logic, có thể:
- Dùng bounded `BlockingQueue` với nhiều consumer.
- Dùng partitioned message broker/group consumer được thiết kế cho work sharing.
- Xây Publisher/Processor custom với phân phối có rõ ownership, ack/retry.

Không suy từ “có N Subscriber” rằng throughput tăng N lần hoặc mỗi event được xử lý đúng một lần toàn hệ.

## 19. Flow và phản ứng chậm: quan sát metric để điều tiết

Một hệ production cần đo ít nhất:

| Metric | Ý nghĩa |
|---|---|
| `submittedItems` | Item producer cố nạp vào publisher |
| `acceptedItems` | Item được publisher chấp nhận theo API |
| `droppedItems` | Item không được giao vì overflow/drop policy |
| `deliveredOnNext` | Số onNext đã được gọi |
| `validatedItems` | Số item qua validation |
| `filteredItems` | Số item bị loại theo business rule |
| `effectiveContributions` | Số effect mới được sink commit |
| `requestCalls` / `requestedItems` | Mẫu nhu cầu subscriber đã cấp |
| `outstandingDemand` | Nhu cầu còn lại, theo từng Subscription |
| `publisherLagEstimate` | Giá trị ước lượng của API, **không phải business ACK** |
| `bufferedBytes / queuedTasks` | Bộ nhớ/kích thước hàng đợi ở từng stage |
| `inFlightTasks` | Số xử lý chưa hoàn tất |
| `onNextLatencyP95` | Thời gian xử lý callback / event |
| `sinkCommitLatencyP95` | Thời gian commit hiệu lực |
| `retryAttempts` | Số lần xử lý/gửi lại |
| `sourceLag` | Phần backlog ở nguồn upstream |
| `checkpointSuccess/Failure` | Khả năng khôi phục của pipeline |
| `terminalCompletion/Error/Cancel` | Tín hiệu kết thúc và nguyên nhân |

### Giám sát lag không thay kiểm soát đúng kết quả

Một subscriber xử lý đủ 7 item nhưng tính sai tổng tiền vẫn là job sai. Cần đối soát:

\[
\mathrm{received}=\mathrm{paid}+\mathrm{filtered}
\]

nếu mọi item đã validate và chỉ có hai trạng thái theo hợp đồng mẫu.

\[
\sum_k\mathrm{groupCount}[k]=\mathrm{paid}
\]

\[
\sum_k\mathrm{groupSum}[k]
=\sum_{\mathrm{PAID\ input}}\mathrm{amountUsd}.
\]

Nếu có record lỗi, duplicate, CDC revision, late event và join một-nhiều, phải mở rộng các phương trình theo số đếm từng stage, không âm thầm gộp chúng vào filtered.

### Cardinality metric

Không gắn `eventId`, `customerId` hay toàn bộ payload vào label time series ở quy mô lớn. Giữ ID chi tiết trong audit/debug có kiểm soát truy cập; metric nên gắn stage, partition, outcome, error code, service version và một số chiều có cardinality giới hạn.
## 20. Flow, Stream, CompletableFuture và reactive engine: chọn đúng tầng

Ba API Java dễ được dùng cạnh nhau nhưng có contract khác nhau.

### Stream<T>

`java.util.stream.Stream<T>` mô tả pipeline biến đổi/tổng hợp dữ liệu:

```java
Map<String, Stats> result = payments.stream()
    .filter(p -> p.status() == Status.PAID)
    .collect(Collectors.toMap(
        Payment::customerId,
        p -> new Stats(p.amountUsd(), 1),
        Stats::plus
    ));
```

Đây là mẫu dùng các kiểu `Payment/Status/Stats` ở mục 10. `Stream` thuận tiện cho tập hữu hạn trong RAM hoặc nguồn có thể duyệt lười; nó không có interface `Subscription.request(n)`, `onNext` hoặc `onComplete` do Flow định nghĩa.

### CompletableFuture<T>

`CompletableFuture` biểu diễn một kết quả bất đồng bộ, có thể nối `thenApply`, `thenCompose`, `handle`. Khi mỗi payment cần enrich I/O:

```java
// Pseudocode:
CompletableFuture<EnrichedPayment> future =
    enrichAsync(payment);

future.thenAccept(this::handleEnriched);
```

Một chuỗi future tự nó không định nghĩa **số event có thể được phát tới downstream**. Nếu gọi `enrichAsync` không giới hạn trong vòng lặp, số request đồng thời vẫn có thể quá lớn; cần semaphore/queue/demand/limiter.

### Flow.Publisher<T>

Flow đặt **protocol** cho nhiều tín hiệu bất đồng bộ, có demand, completion, error và cancel. Nó thích hợp để nối các component cùng JVM hoặc adapter đã tuân thủ giao thức. Flow không cung cấp sẵn các phép biến đổi `map/filter/window/groupBy` ở mức thư viện chuẩn như Stream API; cần `Processor`, thư viện reactive tương thích hoặc code riêng.

### Streaming engine phân tán

Một hệ có Kafka source, keyed state, event-time windows, checkpoint và transactional sink giải quyết nhiều vấn đề không thuộc JDK Flow:
- Source replay/offset và checkpoint bền vững.
- Phân vùng operator, shuffle, rescale.
- Watermark, allowed lateness, timer.
- Fault tolerance và recovery đồng bộ state.
- Output commit/manifest/idempotent sink.

**Chọn công cụ theo hợp đồng:** Java Stream xử lý tập; CompletableFuture biểu diễn kết quả async; Flow điều tiết nhiều tín hiệu; engine phân tán đảm nhiệm state/recovery/network ở quy mô lớn.

## 21. Thiết kế stage có fan-out hoặc filter: demand phải tính theo output thật

Trong `DATA_PROCESSING`, một Payment PAID có thể biến thành một Contribution, còn PENDING thành không Contribution:

```text
Flow.Publisher<Payment>
  → Validate/Filter Processor<Payment, Contribution>
  → Flow.Subscriber<Contribution>
```

Nếu downstream request **3 Contribution**, upstream có thể phải cấp **hơn 3 Payment** để tìm đủ PAID. Ngược lại, một Order có 10 lines sẽ tạo 10 Contribution từ 1 input, nên upstream demand có thể **nhỏ hơn** downstream demand.

### Pseudocode state của Processor có bộ đệm hữu hạn

```text
state:
    upstreamSubscription
    downstreamDemand   // saturating long
    outputBuffer       // bounded
    upstreamInFlight   // giới hạn
    terminalStatus
    cancelled

onDownstreamRequest(n):
    validate n > 0
    addSaturating(downstreamDemand, n)
    drain outputBuffer khi còn demand
    request upstream thêm nếu còn capacity

onUpstreamNext(input):
    validate input
    produce 0..N outputs theo business rule
    nếu output không thể giao ngay:
        buffer có giới hạn hoặc chặn/điều phối nguồn
    drain theo downstreamDemand
    chỉ request upstream khi còn sức chứa

onUpstreamError / Complete:
    chuyển terminal đúng thời điểm theo contract
    không làm mất output đang được chấp nhận

onDownstreamCancel:
    cancel upstream nếu không còn subscriber cần nó
    giải phóng buffer/in-flight theo policy
```

Đây là **pseudocode thiết kế**, chưa phải một `Flow.Processor` chạy được. Hiện thực production cần serialization/atomic state, quản lý reentrant `request`, lỗi callback, nhiều subscribers, terminal chỉ một lần và chính sách không drop dữ liệu.

### Một input lớn hơn capacity

Nếu một Order có 1 triệu line nhưng outputBuffer chỉ chứa 100 phần tử, không nên flatten toàn bộ rồi yêu cầu Publisher giữ một triệu object. Có thể giữ **iterator/offset của child expansion** và phát theo downstream demand, với cancellation/retry và source snapshot được quy định.

### Trạng thái không tự bền vững

Một Processor giữ `outputBuffer` trong RAM có thể chết sau khi upstream ACK nhưng trước khi sink commit. Không vì có demand protocol mà nguồn tự phát lại. Phải có durable handoff hoặc gắn tiến độ với kết quả đã an toàn.

## 22. Batch hữu hạn: dùng Flow để điều phối, không thay thế chunk manifest

Trong batch xử lý file lớn, có thể dùng Publisher phát các **chunk** thay vì từng payment:
 
```mermaid
flowchart LR
    S[(Input snapshot)] --> C["Reader tạo bounded chunks"]
    C --> P["Publisher<Chunk>"]
    P -->|"onNext theo demand"| W["Subscriber/Worker"]
    W --> V["Validate + SUM/COUNT partial"]
    V --> K["Staging partial / transactional sink"]
    K --> M["Manifest & reconciliation"]
    M --> PUB["Publish report version"]
    W -->|"request thêm khi đủ capacity"| P
```

Một chunk có 500 payment và một tín hiệu `onNext(chunk)`: `request(1)` chỉ cấp **một chunk**, không phải một payment. Mỗi chunk có thể dài và chiếm bộ nhớ khác nhau, cần quota byte/số dòng riêng.

### Chunk khác event

- `sourceRange` hoặc `chunkId` định danh phạm vi.
- `attemptId` định danh một lần chạy có thể retry.
- `partialStats` gồm các số liệu tạm.
- `checksum`/`recordCount` dùng kiểm chứng output.
- `manifest` chỉ chọn một **winner/chunk** trước khi merge.

Nếu worker retry, có hai partial cho cùng chunk, không được gộp cả hai chỉ vì cả hai đã được Flow giao qua `onNext`. **Flow quyết định tín hiệu, còn coordinator/sink quyết định effect hợp lệ.**

### Khi nào ACK chunk?

Không đánh dấu chunk `COMPLETED` ngay sau khi `onNext(chunk)` được gọi hoặc item được enqueue vào RAM. Nên gắn completion với:
1. Validation/trạng thái lỗi đã được xử lý theo policy.
2. Partial output đã commit bền vững hoặc durable handoff.
3. Checksum/source coverage đã được xác minh.
4. Một winner được ghi vào manifest theo giao thức.
5. Tiến độ source/chunk state được ghi an toàn để restart.

Nếu response của sink mất sau khi commit, cần retry/idempotency theo `(jobId,chunkId,reportVersion)`; không tự tạo một effect mới.

## 23. Streaming với event time: request không phải watermark

Flow demand nói về **sức nhận phần tử**, không nói về tiến độ thời gian sự kiện. Một Stream payment từ broker có:
 
```text
offset 100 → eventTime=10:04
offset 101 → eventTime=10:01
offset 102 → eventTime=10:07
```

Dù Subscriber nhận đúng thứ tự offset, eventTime có thể không tăng. Với tumbling window 5 phút `[10:00,10:05)`, hai event đầu thuộc cùng window, event thứ ba thuộc `[10:05,10:10)`.

### Bốn tín hiệu tiến độ khác nhau

| Tiến độ | Ví dụ | Ai cung cấp/định nghĩa? |
|---|---|---|
| Flow demand | `subscription.request(32)` | Subscriber |
| Source progress | `partition-0,nextOffset=103` | Source connector/coordinator |
| Event-time watermark | `watermark=10:05` | Streaming engine/operator |
| Sink commit/publication | `reportVersion=v5` | Sink/transaction/manifest |

**Không thể suy watermark từ `requestedItems`**, không suy source ACK từ `receivedOnNext`, và không suy sink commit từ `publisher.submit`.

### Event đến muộn và correction

Giả sử doanh thu cửa sổ `[10:00,10:05)` đã xuất bản 100.00. Sau đó event có eventTime=10:04 đến muộn nhưng hợp lệ làm tổng thành 120.00.

Một pipeline có thể:
- Chờ allowed lateness rồi chỉ xuất final result.
- Xuất các **absolute upsert** với version tăng.
- Phát changelog/retraction khi một đóng góp bị chỉnh.

`Flow` có thể chuyên chở các event/window update đó, nhưng chính sách thời gian, keyed state và retraction phải được thiết kế riêng.

### Không thu thập vô hạn vào List

Một Publisher liên tục không có “xong toàn bộ” để gọi `toList()` theo kiểu một batch vô hạn. Khi cần tạo báo cáo, phải chốt window/micro-batch/snapshot có giới hạn, state retention và checkpoint; không chỉ tạo một queue nối dài vô hạn.

## 24. Source ACK, sink commit và exactly-once effect

Một lỗi phổ biến là đánh đồng ba bước:

```text
(A) Subscriber nhận Payment qua onNext
(B) Database sink commit đóng góp
(C) Source ACK/checkpoint offset đã xử lý
```

Để tránh mất dữ liệu, **(C) không được vượt qua việc chưa có durable handoff/effect an toàn**. Nếu (B) đã commit nhưng (C) chưa kịp chạy thì source có thể phát lại Payment: sink phải chống trùng hoặc dùng giao thức transaction/checkpoint phù hợp.

```mermaid
sequenceDiagram
    participant SRC as Source / broker
    participant F as Flow Subscriber
    participant DB as Idempotent sink
    SRC->>F: Delivery event e-01
    F->>DB: Commit contribution(e-01)
    DB-->>F: Commit success
    Note over F: Crash trước ACK nguồn
    SRC->>F: Redelivery e-01
    F->>DB: Retry với cùng idempotency key
    DB-->>F: Duplicate, không cộng lần hai
    F-->>SRC: ACK/checkpoint an toàn
```

### Java Flow không có source ACK method

`Flow.Subscription.request` và `Flow.Subscription.cancel` **không phải phương thức ACK broker**. Nếu muốn kết nối Flow với Kafka/JMS/HTTP paginated source, adapter phải có giao thức xác nhận nguồn riêng và ánh xạ chính xác:
- ID/offset/chunk source.
- Trạng thái xử lý/sink commit.
- Contiguous safe prefix per partition.
- Recovery/retention/replay horizon.
- Idempotency key và conflict policy.

### Exactly-once effect không có nghĩa onNext một lần

Một event có thể được gửi/nhận/handler thực thi lại sau crash. Bảo đảm quan trọng là **mỗi đóng góp nghiệp vụ được commit đúng một lần trong phạm vi sink đã định**, chứ không phải số callback `onNext` vật lý luôn bằng một.

### Transaction và outbox

Nếu sink và progress nằm trong cùng database hỗ trợ ACID, có thể commit processed-event marker, `SUM/COUNT` và source cursor nguyên tử. Nếu phải ghi sang broker khác, có thể dùng transactional outbox/inbox/idempotent consumer. Flow không tự gộp transaction giữa hai hệ.

### Một Subscription bị cancel không tự ACK hoặc rollback

Hủy subscription để dừng nhận thêm chỉ giải quyết tín hiệu dataflow. Những item đã tạo side effect hoặc còn in-flight phải được khôi phục theo giao thức sink/source, tránh vừa mất vừa nhân đôi kết quả.

## 25. Multi-threading, thread-safety và tài nguyên

### Không mặc định mọi Subscriber an toàn khi cập nhật shared Map

Flow đòi tín hiệu trên **một Subscription** được tuần tự hóa, nhưng:
- Nhiều Subscription/Subscriber có thể chạy song song.
- Async tasks được khởi tạo trong `onNext` có thể hoàn tất song song.
- Nhiều instance cùng ghi một database/key có thể race.
- Callback đến từ implementation khác có thread model khác `SubmissionPublisher` mẫu.

Nếu nhiều worker cùng dùng một `HashMap<String, Stats>` shared không đồng bộ, `SUM/COUNT` có thể bị mất update. Dùng phân vùng theo key, collector/partial merge, state store hoặc synchronization phù hợp. `ConcurrentHashMap.merge` bảo vệ một phép cập nhật trong map, nhưng **không tự** bảo vệ transaction nguồn+sink hoặc nhiều cập nhật business cần atomic chung.

### Không chặn các thread điều phối quan trọng

Nếu `onNext` gọi DB blocking trong một executor rất nhỏ, publisher/processor/callback terminal có thể không tiến triển. Với nhiều tác vụ I/O:
- Bounded thread pool với queue có giới hạn.
- Timeout và retry budget.
- Không gọi `Future.join()` trên thread duy nhất mà future cần chính thread đó để hoàn tất.
- Phân biệt CPU-bound và blocking I/O.
- Circuit breaker/rate limit phù hợp.
- Cancellation truyền tới I/O khi có thể.

### Quản lý ExecutorService đúng vòng đời

Trong ví dụ, publisher đóng và Subscriber terminal được chờ trước khi `executor.shutdownNow()`. Với production, thường nên shutdown có kiểm soát và chờ in-flight nếu nghiệp vụ yêu cầu, thay vì cưỡng bức dừng mọi task ngay khi có lỗi ngắn hạn.

Dùng `try-with-resources` để đóng `SubmissionPublisher`, đóng file/cursor/HTTP client theo contract của chúng, tránh leak subscription/executor khi job bị dừng.

### Đừng tự ý giữ tham chiếu Callback hoặc Subscription lâu vô hạn

Một Subscription có thể giữ hàng đợi, subscriber và tài nguyên. Khi hết nhu cầu sử dụng, hủy/đóng theo thiết kế; loại bỏ tham chiếu dài hạn để tránh memory leak. Nhưng chỉ GC object **không** có nghĩa upstream đã biết hủy nhu cầu hay đã ghi checkpoint.

## 26. Ma trận kiểm thử demand và kết quả

| Ca | Cách thử | Kỳ vọng |
|---|---|---|
| Không gọi request | Subscriber chỉ nhận onSubscribe | Không có `onNext` trước demand; publisher có thể buffer |
| `request(1)` | Source nhiều item | Không giao vượt outstanding demand |
| `request(2)` rồi `request(3)` | Gọi liên tiếp | Tổng demand tích lũy 5 |
| `request(0)` | Vi phạm protocol | `onError(IllegalArgumentException)` theo contract |
| `request(-1)` | Vi phạm protocol | Báo lỗi request không hợp lệ |
| `request(Long.MAX_VALUE)` | Nhu cầu rất lớn | Không để overflow demand |
| Hai `request` gần `Long.MAX_VALUE` | Test saturating addition | Không tràn thành số âm |
| Subscriber request từng item | Mẫu mục 10 | 7 received, 6 PAID, 1 PENDING |
| Subscriber chậm | Sleep/slow sink có kiểm soát | Buffer/producer phản ánh backpressure, không tăng vô hạn |
| Buffer đầy với `submit` | Publisher capacity nhỏ | Có thể block, không mặc định drop |
| Buffer đầy với `offer` | Policy trả false | Đếm drop và không tuyên bố dữ liệu đủ |
| Publisher `close()` | Đã submit dữ liệu | Chỉ một `onComplete` sau dữ liệu được chấp nhận |
| Publisher `closeExceptionally` | Có lỗi | `onError` với nguyên nhân, không báo success |
| Subscriber `cancel()` | Hủy giữa dòng | Không đợi `onComplete` như điều kiện tất yếu |
| Lỗi validation trong onNext | Payment sai scale | Ghi failure, cancel, giải phóng waiter |
| Throw trong onNext | RuntimeException | Không coi Publisher tự onError như ý muốn |
| Không terminal | Publisher không close/không lỗi | Await timeout, không in Reconciled |
| Hai Subscriber | A request1, B request8 | Demand độc lập; fan-out không phải work queue |
| Subscriber B chậm | B không request thêm | B có thể gây buffer đầy, ảnh hưởng submit |
| Sai cách dùng single executor | submit block trong callback cần executor | Test phát hiện nguy cơ deadlock |
| Processor filter | Nhiều PENDING | Input demand có thể lớn hơn output demand |
| Processor flatMap | Một Order nhiều lines | Không phát quá downstream demand |
| Async completion đảo thứ tự | Offset 40,41,42 | Checkpoint không bỏ qua gap 41 |
| Nhiều key nóng | Một customer chiếm phần lớn | Đo skew, bảo vệ keyed state |
| Duplicate payment sau replay | Cùng eventId | Sink chỉ commit một hiệu lực |
| Cùng eventId khác payload | Conflict | Không bỏ qua im lặng |
| Sink commit trước source ACK | Crash giữa hai mốc | Replay idempotent, không double-count |
| Error khi chỉ enqueue RAM | Crash trước commit | Không ACK nguồn như thành công |
| Streaming eventTime cũ | Event tới muộn | Routing theo watermark/allowed lateness, không theo processing time |
| Backfill thay ruleVersion | Chạy lại snapshot | Report version mới, không cộng dồn sai |
| Phân tán hai partition | Một partition chậm | Tiến độ per partition, không lấy global max |
| Java demo per-key | c-01/c-02/c-03 | SUM 120.50/45.00/20.00 và COUNT 2 mỗi nhóm |

### Kiểm thử “fake Subscription” cho Subscriber

Để kiểm chứng Subscriber phát `request(1)` khi nào mà không phụ thuộc lịch scheduler, có thể tạo một `Flow.Subscription` giả ghi lại các lần `request(n)`:

```java
// Pseudocode test: không thay thế Publisher protocol test.
class RecordingSubscription implements Flow.Subscription {
    List<Long> grants = new ArrayList<>();
    boolean cancelled;

    public void request(long n) { grants.add(n); }
    public void cancel() { cancelled = true; }
}
```

Sau `subscriber.onSubscribe(fake)`, kiểm `grants=[1]`. Sau mỗi `onNext` thành công, kiểm thêm một 1. Trường hợp onNext lỗi phải có cancel và **không** coi output đã hoàn tất. Với concurrency, recording stub cũng cần đồng bộ nếu bị gọi từ nhiều thread.

### Unit, stress và fault injection

**Unit:** các phép toán demand, trạng thái terminal, onNext fail/filtered, buffer accounting và tính chính xác `SUM/COUNT`.

**Stress:** nạp nhanh hơn xử lý, nhiều subscriber, buffer nhỏ, timeout, thread scheduling khác nhau, memory/GC, cancellation và resubscription.

**Fault injection:** sink commit nhưng ACK mất, Publisher bị closeExceptionally, worker chết khi đang in-flight, partition rescale, duplicate event, checkpoint thất bại. Đối soát trạng thái bền vững thay vì chỉ log “received”.

## 27. Quy trình thiết kế pipeline Java Flow

1. **Chốt đơn vị item:** một Payment, một batch 500 payment hay một Order có 1 triệu line? Demand đếm item, không đếm byte.
2. **Chốt nguồn sự thật:** List snapshot, file chunk, broker partition hay HTTP cursor; có replay được không?
3. **Chốt ranh giới API:** `Flow.Publisher<T>`, `Subscriber<T>`, `Processor<T,R>`, các kiểu dữ liệu và business key.
4. **Thiết kế nhu cầu ban đầu:** `request(1)` để đơn giản, hoặc batch request với `maxInFlight` và refill hợp lý.
5. **Giới hạn từng buffer:** source queue, publisher capacity, processor output buffer, task queue và sink in-flight.
6. **Không bỏ item để che tải:** `offer` drop chỉ nếu policy cho phép và có số liệu; với tiền tệ cần đường replay/quarantine.
7. **Xử lý terminal/cancel:** phân biệt success, error, cancellation; không đợi onComplete sau cancel.
8. **Giữ dữ liệu hợp lệ:** validate/normalize/filter trước SUM/COUNT; record lỗi có source locator.
9. **Điều phối async completion:** nếu xử lý lệch thứ tự, giữ source offset/sequence, gap và revision.
10. **Giữ state và precision:** `BigDecimal`/minor units, keyed accumulator đúng owner, version/reference snapshot.
11. **Tách demand khỏi ACK nguồn:** chỉ ACK/checkpoint sau durable handoff/effect an toàn.
12. **Thiết kế idempotency:** sink không cộng lại khi replay; xử lý conflict cùng ID khác payload.
13. **Đối soát:** accepted, rejected, delivered, filtered, effective, per-key `SUM/COUNT` và source coverage.
14. **Kiểm thử chậm/lỗi:** slow subscriber, buffer đầy, n<=0, cancel, terminal, deadlock, crash sau sink commit trước ACK.
15. **Triển khai quan sát:** metric queue, demand, lag, callback latency, sink commit, dropped/retry, checkpoint.
16. **Công bố kết quả:** report manifest/transaction/version nhất quán; không cho reader xem output nửa vời.

### Checklist kiến trúc trước production

| Câu hỏi | Câu trả lời cần kiểm chứng được |
|---|---|
| Subscriber không request thì sao? | Publisher không vượt demand, buffer được giới hạn |
| Khi downstream chậm 10 lần? | Backpressure, không tăng queue vô hạn |
| Khi buffer đầy? | Block/retry/drop có policy và metric |
| Khi `offer` làm mất record? | Được business chấp nhận hoặc có đường replay bền vững |
| Khi Subscriber lỗi trong onNext? | Báo lỗi/cancel đúng; không công bố số liệu thiếu |
| Khi cancel mà không có onComplete? | Waiter/cleanup không bị treo |
| Khi nhiều Subscriber cùng một sink? | Có ownership và idempotency, không cộng hai lần |
| Khi async completions đảo thứ tự? | Checkpoint contiguous safe prefix/version |
| Khi crash sau sink commit trước ACK? | Replay không làm trùng effect |
| Khi event-time late? | Có watermark/allowed lateness/correction theo policy |
| Khi source không replay được? | Chỉ ACK sau durable handoff hoặc nêu giới hạn bảo đảm |
| Khi có nhiều partition/chunk? | Source coverage, partition progress, winner/manifest rõ |
| Khi Java Flow báo complete? | Tách với report published; có reconciliation trước success |

## 28. Bài tập vận dụng

**Bài 1 — Dòng tín dụng.** Subscriber lần lượt gọi `request(3)`, nhận hai `onNext`, gọi `request(2)`, rồi nhận ba `onNext`. Tính outstanding demand sau mỗi mốc và giải thích vì sao `request` cộng dồn.

**Bài 2 — Sửa lỗi demand.** Một Subscriber trong `onSubscribe` gọi `request(0)` để “pause”. Phân tích lỗi protocol và sửa thành không request cho tới khi có capacity hoặc request lượng dương hợp lệ. Giải thích khác `cancel()`.

**Bài 3 — Java 17 chạy thực tế.** Chạy `JavaFlowDemandExample`. Thêm một Payment PAID `e-08,c-02,4.50`, cập nhật số received, paid, filter, `Stats` c-02 và oracle. Thử đổi buffer capacity và mô tả vì sao `request(1)` không đồng nghĩa publisher chỉ có một item chờ.

**Bài 4 — Request theo lô.** Thay `request(1)` bằng initial `request(8)`, sau mỗi 4 item hoàn tất lại request 4. Viết state/counter chặt chẽ và xác định nhu cầu đang còn sau 7 input. Không để callback tăng mãi demand nếu lỗi.

**Bài 5 — Submit và offer.** Cho producer 1.000 event/s, consumer 100 event/s và buffer nhỏ. So `submit` có thể block với `offer` có thể drop. Thiết kế metric để phân biệt `submitted`, `accepted`, `delivered`, `dropped` và `effective`.

**Bài 6 — Single-thread deadlock.** Producer gọi `submit` khi chạy ngay trên executor một luồng mà Publisher cần để chạy `onNext`. Mô tả cơ chế deadlock khi buffer đầy và đề xuất tổ chức executor/callback tránh vòng chờ.

**Bài 7 — Multiple subscribers.** Publisher có 2 Subscriber cùng cập nhật bảng `customer_totals`. Tại sao một Payment có thể bị cộng hai lần dù mỗi Subscription chỉ được giao một `onNext`? Thiết kế fan-out hợp lệ và quyền ghi sink.

**Bài 8 — Processor filter.** Subscriber cuối request 3 PAID contributions; upstream gửi PENDING, PENDING, PAID, PAID, PENDING, PAID. Tính số input cần nhận để phát 3 output; giải thích vì sao request(3) upstream một lần có thể không đủ.

**Bài 9 — Processor fan-out.** Một Order có 1.000 lines, downstream request 2 contributions. Thiết kế state iterator con, bounded output buffer và cách refill demand mà không phát quá 2 trước khi được yêu cầu thêm.

**Bài 10 — Async completion lệch thứ tự.** Offset 40 và 42 đã commit, 41 còn pending. Tính `nextOffset` được phép checkpoint; sau khi 41 thành công có thể checkpoint tới đâu? Phân biệt thứ tự giao `onNext` với thứ tự hoàn thành future.

**Bài 11 — Lỗi onNext và cancel.** Chèn Payment có amount sai scale vào ví dụ. Quan sát cách `RevenueSubscriber` ghi failure, hủy Subscription và countDown latch. Vì sao không chờ riêng `onComplete`, và vì sao không được coi báo cáo chưa đầy đủ là success?

**Bài 12 — Streaming window.** Event có eventTime=10:04 được xử lý lúc 10:08, trong khi watermark và allowed lateness thay đổi. Chọn window 5 phút đúng; mô tả việc late update/retraction và lý do Flow demand không tự quyết định watermark.

**Bài 13 — Retry và sink.** Worker nhận e-01, DB commit 100.00 nhưng crash trước broker ACK. Sau restart, source phát lại e-01. Thiết kế idempotent key/transaction/progress; chỉ rõ vì sao `Subscription.request(1)` không giải quyết double-count.

**Bài 14 — Tối ưu bộ nhớ.** Một item mang 10 MB dữ liệu, Subscriber initial `request(128)`, Publisher buffer 256 item. Tính giới hạn tiềm năng về byte ở hai lớp (theo giả định tất cả item 10 MB) và nêu lý do cần byte budget ngoài item-count demand.

**Bài 15 — So sánh API.** Cùng một List thanh toán, viết phép `SUM/COUNT` bằng Stream API và bằng `Flow.Subscriber`. Phân biệt lifetime, kiểu kết quả, xử lý exception, terminal signal, thread-safety và nhu cầu manual synchronization.

**Bài 16 — Kiến trúc hoàn chỉnh.** Thiết kế `source → Flow.Publisher → Processor(validate/enrich/filter) → Subscriber(aggregate/sink)` với `maxInFlight`, bounded queues, retry, error record, source offset, watermark, idempotent sink và output version. Vẽ hai timeline crash: trước sink commit và sau commit trước ACK; xác định bảo đảm có thể tuyên bố sau kiểm thử.

### Ghi nhớ

**Java `Flow` là một giao thức phát dữ liệu bất đồng bộ có điều tiết bằng nhu cầu: Subscriber cấp tín dụng qua `request(n)`, Publisher giao `onNext` trong phạm vi tín dụng, còn `onError/onComplete` kết thúc Subscription.** `SubmissionPublisher` hỗ trợ executor, buffer và chính sách `submit/offer`, nhưng buffer, demand và tính bền vững là ba vấn đề khác nhau. Trong `DATA_PROCESSING`, phải giữ đúng backpressure, giới hạn in-flight, kiểm soát lỗi/cancel, xác nhận state/sink trước checkpoint và đối soát `SUM/COUNT` theo khóa. **Flow giúp điều tiết dòng dữ liệu; nó không tự thay thế nguồn có replay, event-time watermark, transaction, idempotency hay công bố báo cáo an toàn.**
