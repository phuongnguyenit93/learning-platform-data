# Demand và cancellation trong Flow hoặc Reactive Streams

## 1. Vì sao demand và cancellation phải đi cùng nhau?

Một pipeline streaming có thể đọc dữ liệu nhanh hơn tốc độ consumer xử lý. Nếu producer cứ phát dữ liệu và consumer cứ nhận vào queue, số phần tử chờ sẽ tăng dần, kéo theo heap/direct memory, buffer, request context và thời gian chờ. Backpressure giải quyết vấn đề bằng cách để consumer báo trước lượng dữ liệu mà nó sẵn sàng nhận.

Trong Java, `java.util.concurrent.Flow` (từ JDK 9) cung cấp các interface `Publisher`, `Subscriber` và `Subscription`. Reactive Streams cung cấp các interface tương ứng trong package `org.reactivestreams`. Hai API dùng cùng mô hình demand: subscriber yêu cầu số phần tử, publisher chỉ phát trong phạm vi nhu cầu đã nhận. Các interface có cấu trúc và protocol tương ứng, nhưng kiểu Java thuộc hai package khác nhau nên không thể truyền trực tiếp một `Flow.Publisher` vào API đòi `org.reactivestreams.Publisher` nếu chưa có adapter. Khi tích hợp thư viện, kiểm tra API mà thư viện sử dụng và dùng adapter tương thích thay vì tự cast.

Demand kiểm soát tốc độ và số phần tử được phép phát. Cancellation cho phép subscriber báo rằng nó không cần nhận thêm dữ liệu. Publisher cần phản ứng bằng cách ngừng sản xuất, dừng upstream và thu hồi resource mà nó sở hữu. Nếu chỉ dừng chờ ở phía caller nhưng không cancel subscription, publisher có thể tiếp tục đọc file/socket, tạo buffer và giữ tài nguyên.

Đối với module quản lý tài nguyên runtime, điều cần quan sát là quan hệ giữa demand, số phần tử đang in-flight, queue/buffer bytes và vòng đời resource. Backpressure chỉ hiệu quả khi mọi tầng trong pipeline tôn trọng demand hoặc có giới hạn buffer rõ ràng.

## 2. Các thành phần trong Flow và Reactive Streams

Một luồng cơ bản có ba thành phần:

| Thành phần | Trách nhiệm |
|---|---|
| `Publisher<T>` | Phát các phần tử `T`, nhận đăng ký và quản lý nguồn dữ liệu |
| `Subscriber<T>` | Nhận tín hiệu, xử lý phần tử và quyết định lượng demand tiếp theo |
| `Subscription` | Đại diện cho một đăng ký; cung cấp `request(n)` và `cancel()` |

Vòng đời tín hiệu thông thường:

```mermaid
sequenceDiagram
    participant P as Publisher
    participant S as Subscriber
    S->>P: subscribe(subscriber)
    P->>S: onSubscribe(subscription)
    S->>P: request(4)
    P->>S: onNext(item 1)
    P->>S: onNext(item 2)
    P->>S: onNext(item 3)
    P->>S: onNext(item 4)
    S->>P: request(2)
    P->>S: onNext(item 5)
    S->>P: cancel()
    Note over P,S: Publisher dừng phát thêm và cleanup theo ownership
```

Các callback chính của `Subscriber`:

- `onSubscribe(subscription)`: nhận handle điều khiển demand và cancellation.
- `onNext(item)`: nhận một phần tử theo demand đã yêu cầu.
- `onError(error)`: nhận lỗi kết thúc luồng.
- `onComplete()`: nhận tín hiệu kết thúc bình thường.

`onError()` và `onComplete()` là terminal signal: sau đó không có `onNext()` hợp lệ nào nữa. Một subscriber chỉ nên có một subscription cho mỗi lần subscribe; nếu implementation gọi `onSubscribe()` nhiều lần ngoài contract, subscriber nên hủy subscription thừa. Publisher phải gửi `onSubscribe()` trước các signal khác. Với một subscription, các signal subscriber nhận phải được serialize theo protocol; không gọi `onNext()` đồng thời từ nhiều thread cho cùng subscriber. `request()` và `cancel()` có thể được gọi từ thread khác, nên implementation phải đồng bộ demand và trạng thái terminal/cancel an toàn.

## 3. Demand là số phần tử, không phải số byte

Lệnh `subscription.request(n)` biểu thị subscriber sẵn sàng nhận thêm tối đa `n` phần tử. Demand được cộng dồn với demand còn lại trước đó. Ví dụ:

- `request(5)` tạo demand 5.
- Publisher phát 2 phần tử, demand còn 3.
- Subscriber gọi `request(4)`, demand mới là 7.
- Publisher được phép phát tối đa 7 phần tử tiếp theo trước khi cần demand mới.

Demand không biểu diễn dung lượng byte. `request(10)` có thể nhận 10 object nhỏ hoặc 10 payload lớn. Nếu một phần tử có thể chứa 50 MiB, demand 10 có thể cho phép giữ tới 500 MiB payload, chưa tính overhead.

Vì vậy, với dữ liệu kích thước biến thiên, cần kết hợp demand với:

- Giới hạn byte tối đa của mỗi phần tử.
- Giới hạn tổng byte đang được xử lý hoặc chờ.
- Chunk size cố định khi streaming payload lớn.
- Giới hạn số task in-flight và queue capacity.
- Admission control/weighted byte budget trước khi cấp phát buffer lớn.

Không dùng demand count như một memory budget đầy đủ nếu kích thước item không đồng đều.

## 4. Quy tắc request(n)

`request(n)` yêu cầu thêm `n` phần tử. `n` phải lớn hơn 0. Theo protocol Reactive Streams, request với `n <= 0` là vi phạm và publisher phải kết thúc subscription bằng `onError(IllegalArgumentException)` theo quy tắc protocol, trừ các điều kiện terminal/cancel đã áp dụng.

Các điểm cần nhớ:

- Demand cộng dồn; request mới không thay thế phần demand chưa dùng.
- Publisher không được phát nhiều `onNext` hơn demand đã nhận.
- `request(Long.MAX_VALUE)` biểu thị demand rất lớn, thường được xem như unbounded demand.
- Không gọi `request(0)` để tạm dừng; hãy ngừng yêu cầu thêm phần tử.
- Muốn tiếp tục, gọi `request(n)` với `n > 0` khi consumer có capacity.

Unbounded demand loại bỏ cơ chế điều tiết từ subscriber. Chỉ dùng khi nguồn và toàn bộ các tầng sau có giới hạn độc lập đủ chặt, hoặc dữ liệu nhỏ và số lượng đã được giới hạn từ trước.

## 5. Publisher phải theo dõi outstanding demand

Publisher cần theo dõi số phần tử subscriber còn quyền nhận. Một mô hình đơn giản:

\[
outstandingDemand = requestedTotal - emittedTotal
\]

Trong đó hai bộ đếm không được overflow theo cách làm demand âm. Implementation thường dùng atomic counter và saturating addition: nếu cộng thêm `n` làm tràn số, demand được đặt thành `Long.MAX_VALUE`.

Pseudocode cập nhật demand:

```java
void addDemand(long n) {
    if (n <= 0) {
        signalError(new IllegalArgumentException("request must be positive"));
        return;
    }

    for (;;) {
        long current = requested.get();
        long next = current + n;
        if (next < 0L) {
            next = Long.MAX_VALUE; // Saturate thay vì overflow.
        }
        if (requested.compareAndSet(current, next)) {
            break;
        }
    }
    drain();
}
```

Đây là pseudocode cho demand accounting, chưa phải một Publisher hoàn chỉnh. `drain()` phải phối hợp nhiều caller gọi `request()` đồng thời, đảm bảo không phát vượt demand, không phát đồng thời sai protocol và không làm mất tín hiệu khi producer thêm item đúng lúc drain kết thúc.

## 6. Subscriber yêu cầu từng phần tử một

Với consumer xử lý nhanh và tuần tự, cách đơn giản nhất là yêu cầu một phần tử trong `onSubscribe()`, xử lý xong rồi mới yêu cầu phần tử tiếp theo:

```java
final class OneAtATimeSubscriber implements Flow.Subscriber<Event> {
    private volatile Flow.Subscription subscription;
    private volatile boolean stopped;

    @Override
    public void onSubscribe(Flow.Subscription incoming) {
        if (subscription != null) {
            incoming.cancel();
            return;
        }
        subscription = incoming;
        incoming.request(1);
    }

    @Override
    public void onNext(Event event) {
        if (stopped) {
            return;
        }
        try {
            process(event);
        } catch (Exception failure) {
            stop();
            reportFailure(failure);
            return;
        }

        Flow.Subscription current = subscription;
        if (!stopped && current != null) {
            current.request(1);
        }
    }

    @Override
    public void onError(Throwable failure) {
        stopped = true;
        reportFailure(failure);
    }

    @Override
    public void onComplete() {
        stopped = true;
        finish();
    }

    void cancel() {
        stop();
    }

    private void stop() {
        stopped = true;
        Flow.Subscription current = subscription;
        if (current != null) {
            current.cancel();
        }
    }
}
```

Ví dụ minh họa demand tuần tự và xử lý lỗi ở subscriber. `process`, `reportFailure` và `finish` là method của ứng dụng. Vì `process()` chạy ngay trong `onNext()`, nó không nên block lâu hoặc thực hiện I/O kéo dài trên signal thread. Với công việc chậm, hãy chuyển sang worker có giới hạn và chỉ bổ sung demand khi worker hoàn tất.

`stopped` là volatile để cancellation từ thread khác có thể được quan sát. Vẫn có race giữa kiểm tra `stopped` và gọi `request(1)`; subscription phải xử lý request/cancel đồng thời theo contract. Cancellation không thể thu hồi một phần tử đã được gửi tới `onNext()`.

## 7. Xử lý bất đồng bộ với cửa sổ in-flight hữu hạn

Nếu consumer cần xử lý song song, có thể yêu cầu một cửa sổ hữu hạn, ví dụ 8 phần tử. Mỗi khi một tác vụ hoàn tất, subscriber yêu cầu thêm một phần tử để giữ cửa sổ.

```text
Initial demand = 8
  -> tối đa 8 item được phát và giao cho worker
  -> một worker hoàn tất, release resource
  -> request(1)
  -> publisher có thể phát thêm 1 item
```

Mẫu code minh họa:

```java
final class BoundedAsyncSubscriber implements Flow.Subscriber<Payload> {
    private final Executor worker;
    private final AtomicBoolean cancelled = new AtomicBoolean();
    private final int window;
    private volatile Flow.Subscription subscription;

    BoundedAsyncSubscriber(Executor worker, int window) {
        if (window <= 0) throw new IllegalArgumentException("window must be positive");
        this.worker = worker;
        this.window = window;
    }

    @Override
    public void onSubscribe(Flow.Subscription incoming) {
        if (subscription != null) {
            incoming.cancel();
            return;
        }
        subscription = incoming;
        incoming.request(window);
    }

    @Override
    public void onNext(Payload payload) {
        if (cancelled.get()) {
            releaseIfOwned(payload);
            return;
        }

        try {
            worker.execute(() -> {
                try {
                    if (!cancelled.get()) {
                        process(payload, cancelled);
                    }
                } catch (Exception failure) {
                    cancelUpstream();
                    reportFailure(failure);
                } finally {
                    releaseIfOwned(payload);
                    Flow.Subscription current = subscription;
                    if (!cancelled.get() && current != null) {
                        current.request(1);
                    }
                }
            });
        } catch (RejectedExecutionException rejected) {
            releaseIfOwned(payload);
            cancelUpstream();
            reportFailure(rejected);
        }
    }

    @Override
    public void onError(Throwable failure) {
        cancelled.set(true);
        reportFailure(failure);
    }

    @Override
    public void onComplete() {
        finishAfterWorkers();
    }

    void cancelUpstream() {
        if (cancelled.compareAndSet(false, true)) {
            Flow.Subscription current = subscription;
            if (current != null) current.cancel();
        }
    }
}
```

Đây là khung minh họa, cần hoàn thiện theo resource contract của ứng dụng: `releaseIfOwned` chỉ release nếu subscriber đã nhận ownership; `process` cần kiểm tra cancellation token; `finishAfterWorkers` phải đợi các task đã được nhận hoàn tất trước khi đóng resource dùng chung. Executor phải có worker count và queue capacity tương thích với `window`; nếu executor có thể reject trong điều kiện bình thường, cần xử lý item hiện tại và mọi reservation đúng một lần.

Trong ví dụ, `onError()` đánh dấu cancellation để worker đang chạy có thể quan sát token, nhưng implementation thực tế còn phải hủy các child operation có thể hủy và chờ hoặc giới hạn cleanup của chúng trước khi kết thúc workflow. `onComplete()` cũng chỉ đánh dấu upstream đã hết dữ liệu; `finishAfterWorkers()` cần đợi in-flight count về 0. Các helper này là phần lifecycle của subscriber, không phải method có sẵn của Flow.

Publisher chỉ phát tối đa `window` item trước khi subscriber bổ sung demand, nhưng cancellation không tự hủy những task đã được submit vào executor. Subscriber phải quản lý chúng riêng, cancel hoặc yêu cầu dừng hợp tác, và chờ cleanup trước khi release buffer/lease.

## 8. Demand không phải là số worker đồng thời

Demand và concurrency liên quan nhưng khác nhau:

- Demand là số item publisher được phép phát thêm.
- In-flight là số item đã được giao nhưng consumer chưa xử lý xong.
- Worker count là số tác vụ có thể thực thi cùng lúc.
- Queue capacity là số tác vụ có thể chờ worker.

Ví dụ `request(100)` trong khi chỉ có 4 worker có thể khiến 96 item nằm trong queue hoặc buffer. Nếu mỗi item giữ 1 MiB, queue có thể giữ khoảng 96 MiB payload. Ngược lại, `request(4)` không đảm bảo chỉ có 4 worker nếu mỗi item sinh ra nhiều child task.

Hãy sizing cùng nhau:

\[
maxInFlight \le workerCapacity + queueCapacity
\]

Đây là giới hạn đơn giản khi mỗi item tạo đúng một task và queue không có tầng trung gian khác. Nếu mỗi item tạo nhiều task hoặc nhiều buffer, phải tính theo fan-out và memory budget thực tế.

## 9. Demand phải đi xuyên toàn pipeline

Một pipeline có thể gồm source, decode, transform, async boundary, batch và sink. Nếu mỗi operator tự prefetch hoặc giữ queue riêng, tổng buffer có thể lớn hơn nhiều so với demand của subscriber cuối.

```mermaid
flowchart LR
    A[Source] --> B[Decode / buffer]
    B --> C[Transform]
    C --> D[Async worker queue]
    D --> E[Batch / aggregate]
    E --> F[Subscriber]
    F -. request(n) .-> E
    E -. propagate demand .-> D
    D -. bounded demand .-> C
    C -. bounded demand .-> B
    B -. bounded demand .-> A
```

Mỗi stage cần biết:

- Bao nhiêu item đang được giữ.
- Bao nhiêu item đã được request upstream.
- Queue capacity và prefetch size.
- Tổng byte đang được giữ.
- Điều kiện khi nào request thêm upstream.
- Cách xử lý cancel/error ở upstream và downstream.

Một operator có thể request trước một batch để tăng throughput. Đây là prefetch. Prefetch hữu ích nhưng phải bounded và được tính vào memory budget. Không giả định demand ở subscriber cuối tự động làm mọi queue nội bộ bằng 0.

## 10. Backpressure không tự giới hạn byte

Với stream các `ByteBuffer`, demand được tính theo số `ByteBuffer`, không theo capacity. Một publisher có thể phát 8 buffer 64 MiB nếu subscriber request 8.

Để bảo vệ memory:

1. Giới hạn kích thước tối đa của mỗi chunk.
2. Dùng chunk size cố định hoặc một số size class.
3. Giới hạn số buffer in-flight.
4. Reserve byte budget trước khi cấp phát hoặc nhận payload lớn.
5. Release byte budget sau consumer cuối cùng.
6. Theo dõi retained bytes, không chỉ `remaining()`.

Nếu một item là object lớn, có thể dùng payload reference tới file/object storage thay vì nhúng toàn bộ byte array vào stream. Consumer tải chunk theo demand và đóng stream khi cancel.

## 11. Cancellation trong Subscription

`Subscription.cancel()` báo rằng subscriber không còn muốn nhận thêm tín hiệu. Publisher phải xem cancellation là terminal cho subscription và ngừng phát thêm dữ liệu theo contract. Cancellation phải idempotent: gọi nhiều lần không được làm resource release nhiều lần hoặc gây lỗi trạng thái. Theo protocol, `cancel()` phải trả về bình thường và có thể được gọi nhiều lần; publisher phải ngừng gửi signal trong thời gian phù hợp sau khi nhận cancel. Không nên diễn giải điều này thành bảo đảm rằng callback đang chạy, task đã giao cho executor hoặc I/O đang block sẽ dừng ngay tại thời điểm `cancel()` trả về.

Tuy nhiên, cancel không đồng nghĩa mọi thứ dừng ngay tại thời điểm method trả về:

- Một `onNext()` có thể đang thực thi.
- Một item có thể đã được lấy khỏi queue và đang chuyển qua callback.
- Worker async đã nhận item có thể vẫn chạy.
- I/O đang block có thể cần timeout, interrupt hoặc close resource.
- Cleanup native/client có thể mất thời gian.

Publisher cần ngừng lấy thêm dữ liệu từ source, ngừng enqueue item mới, dọn queue chưa giao, đóng file/socket/cursor do publisher sở hữu và release buffer chưa chuyển ownership. Nếu item đã được giao cho subscriber, publisher không được tự ý release resource mà subscriber vẫn đang sử dụng.

## 12. Ai sở hữu resource sau onNext?

Protocol định nghĩa tín hiệu và demand; ownership của payload/resource vẫn cần được quy định bởi ứng dụng hoặc thư viện.

Ví dụ:

| Item được phát | Ownership cần quy định |
|---|---|
| Immutable DTO | Subscriber có thể giữ reference; không cần close |
| `byte[]` | Subscriber giữ reference; publisher không tái sử dụng/mutate array sau khi phát |
| `ByteBuffer` heap/direct | Phải quy định buffer có immutable view, copy hay pool lease; không ghi đè khi consumer còn đọc |
| Netty `ByteBuf` | Tuân thủ reference counting; retain khi chuyển ownership qua boundary, release đúng một lần |
| `InputStream`/`FileChannel` | Xác định publisher hay subscriber đóng; tránh hai bên cùng close hoặc không bên nào close |
| Native handle | Cần lease/close API rõ ràng và owner cuối cùng |

Một nguyên tắc dễ áp dụng: publisher giữ resource nguồn và tài nguyên chưa phát; khi phát item có resource, ownership chuyển theo contract đã định. Subscriber phải release/close item được giao nếu contract quy định subscriber sở hữu. Không dùng GC làm thay cho việc trả lease hoặc reference count.

## 13. Publisher đọc file/socket cần dừng source khi cancel

Publisher đọc file theo chunk có thể hoạt động như sau:

1. Mở `FileChannel` khi có subscription hoặc khi demand đầu tiên xuất hiện.
2. Chỉ đọc chunk khi có outstanding demand và còn buffer capacity.
3. Phát chunk bằng `onNext()`.
4. Không đọc thêm nếu demand đã hết.
5. Khi cancel, ngừng đọc, đóng channel và release buffer chưa chuyển ownership.
6. Khi EOF, đóng channel rồi phát `onComplete()` đúng một lần.
7. Khi I/O lỗi, cleanup rồi phát `onError()` đúng một lần.

Với socket, nếu source là push-based, publisher có thể cần tạm dừng read interest (ví dụ NIO `OP_READ`) khi không còn demand hoặc queue đầy. Khi subscriber request thêm và buffer có capacity, source có thể tiếp tục đọc.

Không đọc trước toàn bộ file/socket stream vào một `List` rồi mới phát từng phần tử. Cách đó làm demand chỉ điều tiết output, trong khi memory đã tăng theo toàn bộ payload.

## 14. Khi source là push-based và không thể pause

Một số nguồn sự kiện đẩy dữ liệu theo callback và không hỗ trợ pause, ví dụ thư viện native, event listener hoặc thiết bị gửi liên tục. Flow demand không thể tự làm nguồn đó chậm lại nếu adapter không có cơ chế điều khiển.

Adapter cần một queue hữu hạn và overflow policy:

| Policy | Hành vi khi queue đầy | Phù hợp khi |
|---|---|---|
| Pause source | Tạm ngừng đọc/nhận event nếu API hỗ trợ | Socket/NIO source có thể điều khiển read interest |
| Reject upstream | Báo producer không nhận thêm | Producer có thể retry hoặc xử lý overload |
| Drop newest | Bỏ event mới đến | Telemetry/loss-tolerant signal, có metric drop |
| Drop oldest | Bỏ event cũ để giữ dữ liệu mới | Latest-state stream nếu nghiệp vụ cho phép |
| Coalesce | Gộp nhiều event thành state mới nhất | Metrics/state update có thể gộp |
| Persist overflow | Ghi durable queue/storage | Event không được phép mất và source có thể chờ/ack |

Không dùng queue vô hạn để giả vờ có backpressure. Nếu nguồn không thể pause và event không được phép mất, cần durable buffer hoặc cơ chế flow control ở protocol/producer.

## 15. Không gọi request(0) để pause

Một lỗi thường gặp là gọi `request(0)` khi queue đầy để yêu cầu publisher tạm dừng. Đây là demand không hợp lệ. Cách đúng là không phát thêm `request()` cho đến khi consumer có capacity.

Ví dụ subscriber xử lý theo batch 16:

```java
subscription.request(16);
// Xử lý đủ batch và giải phóng buffer.
subscription.request(16);
```

Nếu batch chưa hoàn tất, chưa request batch kế tiếp. Với async processing, chỉ request bù theo số task thực sự hoàn tất và resource đã được trả.

## 16. Cancellation và lỗi trong onNext

Nếu xử lý item trong `onNext()` phát sinh exception, subscriber nên:

1. Dừng nhận thêm demand.
2. Cancel subscription upstream.
3. Cleanup item hiện tại nếu subscriber đã nhận ownership.
4. Yêu cầu dừng các task con đã submit.
5. Ghi nhận lỗi và kết thúc workflow của ứng dụng.

Subscriber không tự gọi `onError()` trên chính nó; `onError()` là callback do publisher gửi. Không nên để exception thoát khỏi `onNext()` và dựa vào publisher tự đoán cách xử lý. Hãy catch lỗi ứng dụng, cancel và đưa lỗi vào cơ chế xử lý riêng.

Nếu một item lỗi nhưng nghiệp vụ cho phép bỏ qua, có thể ghi nhận lỗi item rồi request tiếp theo. Quyết định này là policy ứng dụng; không biến lỗi permanent thành vòng lặp retry không giới hạn.

## 17. onComplete/onError không đồng nghĩa async worker đã xong

Publisher có thể phát `onComplete()` sau khi đã phát hết các item được demand cho phép. Nếu subscriber đã chuyển các item sang executor, các worker có thể vẫn đang xử lý khi `onComplete()` tới.

Subscriber cần phân biệt:

- **Upstream terminal:** publisher không phát thêm item.
- **Downstream in-flight:** item đã nhận nhưng chưa xử lý xong.
- **Resource cleanup complete:** buffer, lease và resource liên quan đã được trả.

Chỉ báo workflow hoàn tất khi upstream đã terminal và số task in-flight bằng 0, đồng thời cleanup hoàn tất. Khi `onError()` tới, subscriber có thể cancel task còn lại theo policy; nếu cho phép drain các item đã nhận, phải có deadline/grace period và không nhận thêm item mới.

Không đóng executor dùng chung hoặc resource dùng chung ngay trong `onComplete()` nếu worker vẫn đang sử dụng chúng.

## 18. Cancellation race với onNext và request

Cancellation có thể xảy ra đồng thời với:

- Publisher chuẩn bị phát item.
- Subscriber đang xử lý `onNext()`.
- Worker hoàn tất và muốn gọi `request(1)`.
- Parent workflow hủy child subscription.
- Queue adapter đang chuyển item từ source vào subscriber.

Implementation cần:

- Một trạng thái cancelled/terminal được cập nhật thread-safe.
- `cancel()` idempotent.
- Không phát thêm item sau khi cancellation đã được quan sát theo protocol.
- Không release cùng lease hai lần.
- Không để item bị lấy khỏi queue rồi mất ownership giữa cancel và dispatch.
- Dọn callback/registration khi subscription kết thúc.

Một item đã được giao trước khi cancellation hoàn tất có thể vẫn đang được xử lý. Subscriber phải có cancellation token riêng để yêu cầu worker dừng; `Subscription.cancel()` chỉ điều khiển luồng upstream.

## 19. Fan-out và merge nhiều Publisher

Khi một subscriber nhận dữ liệu từ nhiều publisher qua merge/flatMap, demand downstream cần được phân bổ ngược về các upstream. Nếu mỗi upstream prefetch quá nhiều, tổng buffer tăng theo số nguồn.

Ví dụ 8 upstream, mỗi upstream prefetch 32 item:

\[
8 \times 32 = 256\ items
\]

Đây mới là phần prefetch, chưa tính worker in-flight và downstream queue. Nếu item trung bình 256 KiB, 256 item tương đương khoảng 64 MiB payload.

Khi thiết kế fan-out:

- Giới hạn số upstream subscription đồng thời.
- Giới hạn prefetch mỗi upstream.
- Chia demand downstream theo fairness hoặc priority.
- Giới hạn concurrency của inner publisher.
- Cancel các upstream còn lại khi parent bị cancel hoặc kết quả không còn cần thiết.
- Đóng resource của từng inner subscription khi terminal/cancel.

Không giả định một demand `request(10)` ở downstream đồng nghĩa chỉ có 10 item tồn tại trong toàn bộ graph nếu operator đã prefetch hoặc giữ item ở nhiều tầng.

## 20. Tách demand khỏi acknowledgement nghiệp vụ

Trong message broker, `request(n)` thường chỉ điều khiển số phần tử publisher được phép phát cho subscriber. Nó không nhất thiết là acknowledgement bền vững rằng message đã được xử lý thành công.

Nếu adapter nối broker với Flow:

- Demand có thể giới hạn số message được giao vào process.
- Ack/commit broker chỉ xảy ra sau khi xử lý thành công theo delivery semantics.
- Khi cancel, message chưa ack có thể được broker giao lại sau visibility timeout/lease.
- Consumer vẫn cần idempotency vì duplicate delivery có thể xảy ra.

Không ack message ngay khi `onNext()` được gọi nếu việc xử lý còn chạy bất đồng bộ và chưa hoàn tất. Ack phải gắn với completion của processing và resource cleanup cần thiết theo contract.

## 21. Ví dụ chuyển push source thành Publisher bounded

Một adapter cho callback source cần giữ queue bounded, demand counter và drain loop. Pseudocode:

```java
onSourceEvent(Item item) {
    if (cancelled) {
        releaseIfOwned(item);
        return;
    }

    if (!queue.offer(item)) {
        handleOverflow(item); // pause, reject, drop hoặc persist theo policy
        return;
    }
    drain();
}

drain() {
    while (!cancelled && outstandingDemand > 0) {
        Item item = queue.poll();
        if (item == null) return;
        decrementDemand();
        downstream.onNext(item);
    }
}

cancel() {
    if (markCancelledOnce()) {
        sourceRegistration.close();
        releaseAll(queue);
        closeSourceIfOwned();
    }
}
```

Đây là pseudocode, không phải implementation đầy đủ. `drain()` phải được serialize để nhiều callback không gọi `onNext()` đồng thời; demand counter cần saturating arithmetic; queue phải giới hạn cả item count và bytes; lỗi source phải phát `onError()` đúng một lần; complete phải chờ queue được drain hoặc xử lý theo policy. Nếu `downstream.onNext()` có thể block, cần cân nhắc executor và signal serialization.

Khi overflow policy là drop, ghi metric và làm rõ dữ liệu có thể mất. Với source bền vững, thường nên pause/ack có kiểm soát hoặc persist overflow thay vì âm thầm drop.

## 22. Giới hạn tài nguyên cho từng subscription

Một publisher có thể có nhiều subscriber. Mỗi subscriber có demand và queue riêng, nhưng source resource có thể được chia sẻ hoặc tạo riêng tùy implementation.

Phải quyết định:

- Một subscriber chậm có làm chậm tất cả subscriber không?
- Có queue riêng cho từng subscriber không, và mỗi queue bounded bao nhiêu?
- Một subscriber cancel có đóng shared source hay chỉ bỏ đăng ký của subscriber đó?
- Source chỉ được đóng khi subscriber cuối cùng cancel/complete hay khi publisher shutdown?
- Tổng memory của mọi subscriber có nằm trong budget không?

Với multicast, một subscriber chậm có thể gây retention nếu publisher phải giữ item cho đến khi mọi subscriber nhận. Có thể dùng per-subscriber bounded buffer, drop policy hoặc tách stream theo workload class. Không đóng resource shared source khi một subscriber đơn lẻ cancel nếu các subscriber khác vẫn cần nó.

## 23. Testing demand và cancellation

Một bộ test nên kiểm tra protocol và resource lifecycle:

1. Subscriber request 1 chỉ nhận tối đa một item trước demand tiếp theo.
2. Nhiều lần request được cộng dồn đúng.
3. `request(0)` và `request(-1)` tạo lỗi protocol.
4. Publisher không phát `onNext()` khi demand bằng 0.
5. Publisher không phát nhiều item hơn outstanding demand.
6. `request(Long.MAX_VALUE)` không làm counter overflow thành số âm.
7. `cancel()` nhiều lần chỉ cleanup một lần.
8. Cancel khi source đang đọc file/socket làm source dừng và resource được đóng.
9. Cancel khi `onNext()` đang chạy không release item trước consumer cuối.
10. Cancel khi task còn trong executor queue cleanup reservation đúng owner.
11. Executor reject không làm mất buffer hoặc permit.
12. `onComplete()` trong lúc worker còn active không báo workflow hoàn tất quá sớm.
13. `onError()` cancel upstream/child task theo policy.
14. Push source queue đầy thực hiện đúng overflow policy.
15. Byte budget không vượt giới hạn dù item size biến thiên.
16. Fan-out prefetch và tổng in-flight nằm trong budget.
17. Broker adapter chỉ ack sau processing thành công.
18. Soak test không làm tăng dần queue, thread, buffer hoặc resource sau nhiều lần cancel.

Dùng publisher/subscriber giả có thể điều khiển demand và thời điểm phát item bằng latch. Khi tự triển khai Reactive Streams `Publisher` hoặc `Subscription`, cân nhắc chạy Reactive Streams TCK để kiểm tra protocol. Integration test vẫn cần dùng source thực tế để xác minh cancel có đóng socket/file/client resource như mong đợi.

## 24. Metrics và quan sát backpressure

Theo dõi demand và resource ở từng stage:

| Metric | Ý nghĩa |
|---|---|
| `stream_requested_total` | Tổng số phần tử được request |
| `stream_emitted_total` | Tổng số phần tử được phát |
| `stream_outstanding_demand` | Demand còn lại nếu implementation expose |
| `stream_in_flight_items` | Item đã nhận nhưng chưa xử lý xong |
| `stream_queue_items` | Số item đang chờ trong queue |
| `stream_queue_bytes` | Tổng byte payload đang chờ |
| `stream_prefetch_items` | Số item được prefetch ở operator |
| `stream_cancel_requested_total` | Số lần subscriber yêu cầu cancel |
| `stream_cancel_cleanup_duration` | Thời gian từ cancel đến cleanup hoàn tất |
| `stream_cancel_cleanup_failure_total` | Số lỗi cleanup sau cancel |
| `stream_overflow_total` | Số lần queue đầy/drop/reject |
| `stream_on_error_total` | Số terminal error |
| `stream_processing_duration` | Thời gian xử lý mỗi item |
| `stream_resource_hold_duration` | Thời gian buffer/channel/lease được giữ |

Đối chiếu với heap/direct memory, buffer pool, worker thread count, executor queue, socket/FD, connection pool và source latency. Demand thấp có thể là consumer đang xử lý chậm; queue bytes tăng trong khi demand không tăng cho thấy producer/adapter chưa tôn trọng backpressure hoặc prefetch quá lớn.

Không dùng stream ID, message ID hoặc user ID làm metric label không giới hạn. Dùng publisher name, stage name, outcome và resource type có cardinality hữu hạn.

## 25. Những sai lầm thường gặp

- **Request `Long.MAX_VALUE` theo mặc định:** bỏ qua backpressure và có thể làm buffer tăng. Dùng demand window hữu hạn.
- **Coi request(n) là byte budget:** item size có thể khác nhau. Giới hạn chunk, count và bytes.
- **Request tiếp ngay trong onNext dù xử lý async chưa xong:** tạo backlog. Bổ sung demand khi worker hoàn tất.
- **Dùng request(0) để pause:** demand không hợp lệ. Ngừng request thêm.
- **Coi cancel là dừng tức thì:** worker/I/O có thể vẫn chạy. Cancel source, child task và cleanup theo owner.
- **Chỉ cancel subscription mà không cancel child future:** task đã submit vẫn tiếp tục. Quản lý child operation riêng.
- **Release buffer ngay khi cancel:** consumer đang chạy có thể vẫn đọc. Chờ ownership kết thúc.
- **Để publisher đọc toàn bộ source trước khi phát:** demand không giới hạn memory đã được cấp. Đọc theo demand và chunk bounded.
- **Nối push source bằng queue vô hạn:** adapter tích lũy dữ liệu khi subscriber chậm. Queue bounded và overflow policy.
- **Không tính prefetch ở operator:** tổng buffer cao hơn demand downstream. Đo từng stage.
- **Coi onComplete là worker async đã xong:** worker có thể còn in-flight. Đợi upstream terminal và worker count về 0.
- **Đóng shared source khi một subscriber cancel:** subscriber khác bị lỗi. Quản lý reference/registration cho shared source.
- **Coi demand là broker ack:** item đã phát chưa chắc đã xử lý bền vững. Ack sau processing theo contract.
- **Để exception thoát khỏi onNext:** publisher không có policy lỗi ứng dụng rõ ràng. Catch, cancel và xử lý lỗi.

## 26. Checklist thiết kế

- Subscriber có request hữu hạn thay vì unbounded demand không?
- Demand được tính theo item; đã có giới hạn byte/chunk riêng chưa?
- Publisher có bảo đảm không phát vượt outstanding demand không?
- `request(n)` có saturating arithmetic và xử lý `n <= 0` đúng không?
- Mỗi async stage có worker count, queue và prefetch bound không?
- Demand có được bổ sung sau khi consumer hoàn tất và release resource không?
- Cancellation có truyền tới source, child future và task queue không?
- Resource owner có cleanup file/socket/cursor/buffer đúng một lần không?
- Item đã giao có ownership contract rõ ràng không?
- Cancel/onNext/request race có được xử lý thread-safe không?
- Push source có pause/resume hoặc bounded overflow policy không?
- onComplete/onError có chờ hoặc hủy worker in-flight đúng policy không?
- Multicast có giới hạn queue từng subscriber và shared source lifecycle không?
- Broker ack có tách khỏi demand và gắn với processing completion không?
- Metrics có queue items/bytes, in-flight, prefetch, cancel cleanup và overflow không?
- Đã kiểm thử protocol, cancellation race, source cleanup và soak test chưa?

## 27. Kết luận

Trong Flow và Reactive Streams, demand là số phần tử subscriber cho phép publisher phát thêm; `request(n)` cộng dồn nhu cầu và `cancel()` báo rằng subscriber không muốn nhận thêm. Demand hữu hạn giúp điều tiết producer, nhưng nó không tự giới hạn byte, worker, prefetch hay queue nội bộ. Vì vậy cần kết hợp demand window với bounded executor, queue capacity, chunk size và byte budget.

Cancellation cũng không tự dừng mọi công việc ngay lập tức. Publisher phải dừng source và cleanup resource nó sở hữu; subscriber phải quản lý child task và item đã nhận; mỗi bên chỉ release buffer/lease sau khi consumer cuối cùng ngừng sử dụng. Với push source không thể pause, adapter cần queue bounded và overflow policy rõ ràng. Khi kiểm thử và vận hành, hãy đo outstanding demand, in-flight items, queue bytes, prefetch và thời gian cleanup sau cancel để xác nhận backpressure thực sự bảo vệ tài nguyên runtime.
