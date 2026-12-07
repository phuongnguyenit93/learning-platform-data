# Tạo Flow Processor và kiểm tra bên nhận chậm

Trong một pipeline reactive, tốc độ source có thể cao hơn tốc độ sink xử lý. Nếu processor nhận dữ liệu nhanh rồi giữ vô hạn trong heap, một subscriber chậm có thể làm queue tăng mãi, dẫn tới latency lớn, garbage collection liên tục và cuối cùng là **OutOfMemoryError**. Nếu processor phát **onNext** bất kể downstream đã yêu cầu bao nhiêu item, nó còn vi phạm backpressure contract.

Dự án này xây dựng một **Flow.Processor<Integer, Integer>** bằng Java 17. Processor biến đổi mỗi số, giữ dữ liệu trong một queue có capacity hữu hạn và chỉ phát item khi downstream có demand. Nó request một lượng nhỏ dữ liệu từ upstream, rồi request thêm khi một slot queue được giải phóng. Một subscriber cố ý xử lý chậm để ta quan sát queue đầy, demand cạn và áp lực được truyền ngược về source.

Bài thuộc chương **Dự án thực hành** của module **DATAFLOW_PROGRAMMING**. Mục tiêu là triển khai một processor có backpressure thực sự, chạy thử với **SubmissionPublisher**, đo thời gian **submit**, theo dõi queue depth và xác nhận không mất hoặc phát thừa item. Ví dụ chỉ dùng API **java.util.concurrent.Flow** có sẵn trong JDK 17, không cần thư viện Reactive Streams bên ngoài.

## 1. Mục tiêu và tiêu chí hoàn thành

Sau dự án, bạn có thể:
- Tạo class triển khai **Flow.Processor<T, R>**.
- Nhận **Flow.Subscription** từ upstream và quản lý demand từ downstream.
- Dùng bounded queue để giới hạn số item đang chờ.
- Không phát **onNext** khi downstream chưa request item.
- Không request vô hạn từ upstream.
- Chuyển completion/error theo đúng thứ tự sau khi xử lý dữ liệu đã nhận.
- Kiểm tra hành vi khi subscriber cố ý chậm.
- Đo producer submit duration, số item nhận được và queue depth cực đại.

**Acceptance criteria**

- 20 input được phát ra 20 output theo đúng thứ tự.
- Output bằng input nhân 10.
- Processor không giữ quá capacity item trong queue.
- Khi receiver chậm, processor ngừng request thêm sau khi buffer đầy.
- **onComplete** chỉ đến sau khi mọi item đã được chuyển tới receiver.
- Error và cancellation không bị biến thành completion bình thường.

## 2. Kiến trúc dự án

Graph trong bài có bốn thành phần:

~~~mermaid
flowchart LR
    S["SubmissionPublisher<br/>Source"] --> P["BoundedTransformProcessor<br/>capacity = 4"]
    P --> Q[["Bounded queue<br/>4 items"]]
    Q --> W["Single worker<br/>transform x 10"]
    W --> R["SlowReceiver<br/>request(1), delay"]
~~~

**SubmissionPublisher** là source hỗ trợ **Flow.Publisher**. **BoundedTransformProcessor** là node xử lý vừa nhận dữ liệu từ upstream, vừa phát kết quả tới downstream. **SlowReceiver** request từng item và cố ý mất thời gian xử lý trước khi request item tiếp theo.

Cấu trúc file:

~~~text
flow-slow-receiver/
└── src/
    └── main/
        └── java/
            └── demo/
                ├── BoundedTransformProcessor.java
                └── SlowReceiverDemo.java
~~~

Không cần Maven hoặc Gradle cho ví dụ này. Flow, SubmissionPublisher, ArrayBlockingQueue và executor đều thuộc JDK.

## 3. Hiểu contract của Flow trước khi viết code

**Flow.Processor<T, R>** đồng thời là:
- **Flow.Subscriber<T>**: nhận item, subscription, error và completion từ upstream.
- **Flow.Publisher<R>**: cung cấp subscription và phát item, error, completion cho downstream.

Các tín hiệu chính:

| Tín hiệu | Hướng | Ý nghĩa |
| --- | --- | --- |
| onSubscribe(subscription) | Publisher → Subscriber | Cung cấp subscription để subscriber request hoặc cancel |
| request(n) | Subscriber → Publisher | Yêu cầu phát tối đa thêm n item |
| onNext(item) | Publisher → Subscriber | Phát một item đã được request |
| onError(error) | Publisher → Subscriber | Kết thúc stream bằng lỗi |
| onComplete() | Publisher → Subscriber | Kết thúc bình thường |

### 3.1. Demand là số item downstream còn quyền nhận

Nếu subscriber gọi request(3), publisher được phép phát tối đa ba item theo demand đó. Khi subscriber xử lý xong và muốn nhận tiếp, nó request thêm.

Demand không phải queue capacity. Hai khái niệm có vai trò khác nhau:
- Demand giới hạn số item downstream cho phép phát.
- Queue capacity giới hạn số item processor giữ chờ trong memory.

Processor phải phối hợp cả hai để tránh phát vượt demand và tránh buffer không giới hạn.

### 3.2. Quy tắc của project

Ta dùng các quyết định triển khai sau:
1. Một processor chỉ nhận một downstream subscriber.
2. Queue là ArrayBlockingQueue có capacity cố định.
3. Processor prefetch tối đa capacity item từ upstream lúc bắt đầu.
4. Khi worker lấy một item khỏi queue, processor request thêm một item từ upstream để lấp slot vừa trống.
5. Worker chỉ lấy item khi downstream demand lớn hơn 0.
6. Một worker duy nhất thực hiện transform và gọi downstream callback, giữ thứ tự output.
7. Upstream onComplete được chuyển tiếp sau khi queue đã drain.
8. Upstream onError được chuyển tiếp sau các item đã nhận trong queue; lỗi transform là fail-fast và hủy upstream.

Với cách prefetch này, queue giữ tối đa capacity item và worker có thể có thêm một item đang xử lý/gửi. Mọi queue hoặc buffer ở source, processor và sink đều cần capacity riêng.

## 4. Cài đặt BoundedTransformProcessor

Tạo file BoundedTransformProcessor.java:

~~~java
package demo;

import java.util.Objects;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Flow;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Function;

public final class BoundedTransformProcessor<T, R>
        implements Flow.Processor<T, R>, AutoCloseable {

    private final ArrayBlockingQueue<T> buffer;
    private final int capacity;
    private final Function<? super T, ? extends R> transform;
    private final ExecutorService worker;
    private final Object lock = new Object();
    private final AtomicInteger maxObservedDepth = new AtomicInteger();

    private Flow.Subscription upstream;
    private Flow.Subscriber<? super R> downstream;

    private long downstreamDemand;
    private boolean downstreamReady;
    private boolean started;
    private boolean upstreamCompleted;
    private boolean cancelled;
    private boolean terminalSent;

    private Throwable upstreamFailure;
    private Throwable processingFailure;

    public BoundedTransformProcessor(
            int capacity,
            Function<? super T, ? extends R> transform) {
        if (capacity < 1) {
            throw new IllegalArgumentException("capacity must be positive");
        }

        this.capacity = capacity;
        this.buffer = new ArrayBlockingQueue<>(capacity);
        this.transform = Objects.requireNonNull(transform);

        this.worker = Executors.newSingleThreadExecutor(task -> {
            Thread thread = new Thread(task, "flow-processor-worker");
            thread.setDaemon(true);
            return thread;
        });
    }

    @Override
    public void subscribe(Flow.Subscriber<? super R> subscriber) {
        Objects.requireNonNull(subscriber, "subscriber");

        boolean reject;
        synchronized (lock) {
            reject = downstream != null || cancelled || terminalSent;
            if (!reject) {
                downstream = subscriber;
            }
        }

        if (reject) {
            subscriber.onSubscribe(new Flow.Subscription() {
                @Override
                public void request(long n) {
                    // This rejected subscription cannot emit items.
                }

                @Override
                public void cancel() {
                    // Nothing to cancel.
                }
            });
            subscriber.onError(
                new IllegalStateException(
                    "processor accepts only one downstream subscriber"
                )
            );
            return;
        }

        try {
            subscriber.onSubscribe(new DownstreamSubscription());
        } catch (RuntimeException callbackFailure) {
            cancelDownstream();
            return;
        }

        synchronized (lock) {
            downstreamReady = true;
            lock.notifyAll();
        }

        startIfReady();
    }

    @Override
    public void onSubscribe(Flow.Subscription subscription) {
        Objects.requireNonNull(subscription, "subscription");

        boolean reject;
        synchronized (lock) {
            reject = upstream != null || cancelled || terminalSent;
            if (!reject) {
                upstream = subscription;
            }
        }

        if (reject) {
            subscription.cancel();
            return;
        }

        startIfReady();
    }

    @Override
    public void onNext(T item) {
        if (item == null) {
            failProcessing(
                new NullPointerException("Flow does not permit null items")
            );
            return;
        }

        boolean protocolViolation;
        boolean overflow = false;

        synchronized (lock) {
            protocolViolation = cancelled
                || terminalSent
                || upstreamCompleted
                || upstreamFailure != null
                || !started;

            if (!protocolViolation && processingFailure == null) {
                overflow = !buffer.offer(item);

                if (!overflow) {
                    maxObservedDepth.accumulateAndGet(
                        buffer.size(),
                        Math::max
                    );
                    lock.notifyAll();
                }
            }
        }

        if (protocolViolation) {
            failProcessing(
                new IllegalStateException(
                    "upstream emitted outside the active subscription"
                )
            );
        } else if (overflow) {
            failProcessing(
                new IllegalStateException(
                    "upstream exceeded the processor prefetch capacity"
                )
            );
        }
    }

    @Override
    public void onError(Throwable error) {
        Throwable actual = error != null
            ? error
            : new NullPointerException("upstream error must not be null");

        synchronized (lock) {
            if (cancelled || terminalSent
                    || upstreamCompleted || upstreamFailure != null) {
                return;
            }

            upstreamFailure = actual;
            lock.notifyAll();
        }
    }

    @Override
    public void onComplete() {
        synchronized (lock) {
            if (cancelled || terminalSent
                    || upstreamCompleted || upstreamFailure != null) {
                return;
            }

            upstreamCompleted = true;
            lock.notifyAll();
        }
    }

    public int bufferedItems() {
        return buffer.size();
    }

    public int maxBufferedItems() {
        return maxObservedDepth.get();
    }

    private void startIfReady() {
        Flow.Subscription source;
        boolean requestInitial;

        synchronized (lock) {
            if (started || !downstreamReady || upstream == null
                    || cancelled || terminalSent) {
                return;
            }

            started = true;
            source = upstream;
            requestInitial = processingFailure == null
                && !upstreamCompleted
                && upstreamFailure == null;
        }

        try {
            worker.execute(this::drain);
        } catch (RejectedExecutionException error) {
            failProcessing(error);
            signalError(error);
            return;
        }

        if (requestInitial) {
            try {
                source.request(capacity);
            } catch (RuntimeException error) {
                failProcessing(error);
            }
        }
    }

    private void requestDownstream(long n) {
        if (n <= 0) {
            failProcessing(
                new IllegalArgumentException("request amount must be positive")
            );
            return;
        }

        synchronized (lock) {
            if (cancelled || terminalSent) {
                return;
            }

            downstreamDemand = addCap(downstreamDemand, n);
            lock.notifyAll();
        }
    }

    private static long addCap(long current, long increment) {
        long sum = current + increment;
        return sum < 0L ? Long.MAX_VALUE : sum;
    }

    private void requestUpstreamOne() {
        Flow.Subscription source;

        synchronized (lock) {
            if (cancelled || terminalSent || upstreamCompleted
                    || upstreamFailure != null || processingFailure != null) {
                return;
            }
            source = upstream;
        }

        if (source != null) {
            try {
                source.request(1);
            } catch (RuntimeException error) {
                failProcessing(error);
            }
        }
    }

    private void drain() {
        try {
            while (true) {
                T item = null;
                boolean complete = false;
                boolean replenish = false;
                Throwable terminalError = null;

                synchronized (lock) {
                    while (!cancelled
                            && processingFailure == null
                            && (buffer.isEmpty() || downstreamDemand == 0)
                            && !(buffer.isEmpty()
                                && (upstreamCompleted || upstreamFailure != null))) {
                        lock.wait();
                    }

                    if (cancelled) {
                        return;
                    }

                    if (processingFailure != null) {
                        terminalError = processingFailure;
                    } else if (buffer.isEmpty() && upstreamFailure != null) {
                        terminalError = upstreamFailure;
                    } else if (buffer.isEmpty() && upstreamCompleted) {
                        complete = true;
                    } else {
                        item = buffer.poll();

                        if (downstreamDemand != Long.MAX_VALUE) {
                            downstreamDemand--;
                        }

                        replenish = !upstreamCompleted && upstreamFailure == null;
                    }
                }

                if (terminalError != null) {
                    signalError(terminalError);
                    return;
                }

                if (complete) {
                    signalComplete();
                    return;
                }

                if (replenish) {
                    requestUpstreamOne();
                }

                R output;
                try {
                    output = transform.apply(item);
                    if (output == null) {
                        throw new NullPointerException(
                            "processor transform must not return null"
                        );
                    }
                } catch (RuntimeException error) {
                    failProcessing(error);
                    continue;
                }

                synchronized (lock) {
                    if (cancelled || processingFailure != null) {
                        continue;
                    }
                }

                try {
                    downstream.onNext(output);
                } catch (RuntimeException callbackFailure) {
                    failProcessing(callbackFailure);
                }
            }
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            cancelDownstream();
        } finally {
            worker.shutdown();
        }
    }

    private void failProcessing(Throwable error) {
        Flow.Subscription source;

        synchronized (lock) {
            if (cancelled || terminalSent || processingFailure != null) {
                return;
            }

            processingFailure = error;
            buffer.clear();
            source = upstream;
            lock.notifyAll();
        }

        if (source != null) {
            source.cancel();
        }
    }

    private void signalError(Throwable error) {
        Flow.Subscriber<? super R> target;

        synchronized (lock) {
            if (cancelled || terminalSent) {
                return;
            }

            terminalSent = true;
            target = downstream;
        }

        try {
            target.onError(error);
        } catch (RuntimeException ignored) {
            // A subscriber callback must not restart processor signaling.
        }
    }

    private void signalComplete() {
        Flow.Subscriber<? super R> target;

        synchronized (lock) {
            if (cancelled || terminalSent) {
                return;
            }

            terminalSent = true;
            target = downstream;
        }

        try {
            target.onComplete();
        } catch (RuntimeException ignored) {
            // The terminal signal has already been delivered.
        }
    }

    private void cancelDownstream() {
        Flow.Subscription source;

        synchronized (lock) {
            if (cancelled || terminalSent) {
                return;
            }

            cancelled = true;
            buffer.clear();
            source = upstream;
            lock.notifyAll();
        }

        if (source != null) {
            source.cancel();
        }
    }

    @Override
    public void close() {
        cancelDownstream();
        worker.shutdownNow();
    }

    private final class DownstreamSubscription implements Flow.Subscription {
        @Override
        public void request(long n) {
            requestDownstream(n);
        }

        @Override
        public void cancel() {
            cancelDownstream();
        }
    }
}
~~~

### 4.1. Cách processor khởi động

Processor chỉ bắt đầu worker sau khi có đủ hai phía:
- Downstream đã gọi subscribe và nhận onSubscribe.
- Upstream đã cung cấp subscription.

Cờ downstreamReady ngăn worker phát onNext trước khi downstream nhận subscription. Processor request ban đầu đúng bằng capacity, không request Long.MAX_VALUE.

### 4.2. Cách queue được giữ hữu hạn

Khi worker lấy một item khỏi queue, một slot được giải phóng. Processor gọi upstream.request(1) để cho phép source phát thêm tối đa một item.

Worker chỉ dequeue khi downstreamDemand lớn hơn 0. Nếu receiver chậm trong onNext, worker tạm ngừng; queue có thể đầy tới capacity. Khi đó processor không lấy thêm item và không phát thêm request upstream.

Đây là điểm tạo backpressure. Buffer có giới hạn khiến áp lực được truyền ngược về source thay vì làm heap tăng vô hạn.

### 4.3. Xử lý terminal signal

- onComplete đánh dấu upstream hoàn tất. Worker tiếp tục phát các item đã nhận rồi mới gọi downstream onComplete.
- onError được lưu lại. Worker drain các item đã nhận theo demand rồi mới gọi downstream onError.
- Lỗi transform là fail-fast: processor hủy upstream, xóa các item đang chờ và phát onError.
- Downstream cancel() hủy upstream, xóa buffer và dừng worker.
- close() là thao tác cleanup của ứng dụng; nó không giả làm natural completion.

Ví dụ này hỗ trợ một subscriber để giữ logic demand và terminal signal dễ quan sát. Nếu cần multicast, mỗi subscriber cần demand/buffer policy riêng.

## 5. Tạo slow receiver

Tạo file SlowReceiverDemo.java. Subscriber dưới đây chỉ request một item. Sau mỗi onNext, nó đợi 120 ms rồi mới request item tiếp theo.

~~~java
package demo;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Flow;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public final class SlowReceiverDemo {
    static final class SlowReceiver implements Flow.Subscriber<Integer> {
        private final CountDownLatch completed;
        private final AtomicInteger received = new AtomicInteger();

        private Flow.Subscription subscription;

        SlowReceiver(CountDownLatch completed) {
            this.completed = completed;
        }

        @Override
        public void onSubscribe(Flow.Subscription subscription) {
            this.subscription = subscription;
            subscription.request(1);
        }

        @Override
        public void onNext(Integer item) {
            try {
                // Deliberately slow: this is a test fixture.
                TimeUnit.MILLISECONDS.sleep(120);
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
                subscription.cancel();
                return;
            }

            int expected = (received.get() + 1) * 10;
            if (item != expected) {
                throw new IllegalStateException(
                    "expected output " + expected + " but received " + item
                );
            }

            int count = received.incrementAndGet();
            System.out.printf(
                "receiver item=%d received=%d%n",
                item,
                count
            );

            // Request the next item only after this one is handled.
            subscription.request(1);
        }

        @Override
        public void onError(Throwable error) {
            System.err.println("receiver failed: " + error);
            completed.countDown();
        }

        @Override
        public void onComplete() {
            System.out.println("receiver completed");
            completed.countDown();
        }

        int receivedCount() {
            return received.get();
        }
    }

    public static void main(String[] args) throws Exception {
        var publisherExecutor = java.util.concurrent.Executors
            .newFixedThreadPool(2);

        var source = new java.util.concurrent.SubmissionPublisher<Integer>(
            publisherExecutor,
            4
        );

        var processor = new BoundedTransformProcessor<Integer, Integer>(
            4,
            value -> value * 10
        );

        var completed = new CountDownLatch(1);
        var receiver = new SlowReceiver(completed);

        try {
            source.subscribe(processor);
            processor.subscribe(receiver);

            for (int value = 1; value <= 20; value++) {
                long started = System.nanoTime();
                int estimatedLag = source.submit(value);
                long elapsed = System.nanoTime() - started;

                System.out.printf(
                    "submit=%d elapsedMs=%.3f estimatedLag=%d%n",
                    value,
                    elapsed / 1_000_000.0,
                    estimatedLag
                );
            }

            source.close();

            if (!completed.await(30, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                    "receiver did not terminate before the deadline"
                );
            }

            if (receiver.receivedCount() != 20) {
                throw new AssertionError(
                    "expected 20 outputs but received "
                        + receiver.receivedCount()
                );
            }

            if (processor.maxBufferedItems() > 4) {
                throw new AssertionError(
                    "processor queue exceeded its capacity"
                );
            }

            System.out.println(
                "max processor queue depth="
                    + processor.maxBufferedItems()
            );
            System.out.println("all 20 outputs received");
        } finally {
            source.close();
            processor.close();

            publisherExecutor.shutdown();
            if (!publisherExecutor.awaitTermination(10, TimeUnit.SECONDS)) {
                publisherExecutor.shutdownNow();
            }
        }
    }
}
~~~

SubmissionPublisher có buffer riêng với capacity 4. Processor cũng có queue capacity 4. Slow receiver chỉ request một item mỗi lần và trì hoãn 120 ms trong callback, do đó processor không thể liên tục dequeue. Khi buffer processor đầy, nó ngừng request upstream; buffer của SubmissionPublisher có thể tích lũy và lời gọi submit có thể phải chờ.

Lưu ý: thời gian submit đo ở đây là thời gian của API submit trong toàn bộ scheduling/buffering path của SubmissionPublisher. Nó không phải phép đo thuần queue residence của processor. estimatedLag là số liệu ước lượng do publisher cung cấp, không phải số đo queue depth của processor.

## 6. Biên dịch và chạy

Từ thư mục flow-slow-receiver, dùng JDK 17:

~~~powershell
javac --release 17 -d out src/main/java/demo/BoundedTransformProcessor.java src/main/java/demo/SlowReceiverDemo.java
java -cp out demo.SlowReceiverDemo
~~~

Không cần dependency ngoài JDK.

Một phần output minh họa:

~~~text
submit=1 elapsedMs=0.4 estimatedLag=1
submit=2 elapsedMs=0.1 estimatedLag=2
submit=3 elapsedMs=0.1 estimatedLag=3
submit=4 elapsedMs=0.1 estimatedLag=4
receiver item=10 received=1
receiver item=20 received=2
...
receiver item=200 received=20
receiver completed
max processor queue depth=4
all 20 outputs received
~~~

Các con số thời gian và estimatedLag thay đổi theo máy, scheduler và thời điểm source được subscribe. Điều cần kiểm tra là:
- Receiver nhận đủ 20 item.
- Output theo thứ tự 10, 20, ..., 200.
- Queue depth cực đại không vượt quá 4.
- receiver completed xuất hiện sau item cuối.
- Khi receiver chậm, một số lệnh submit có thể mất thời gian lâu hơn do backpressure ở chuỗi publisher.

Không dùng một ngưỡng millisecond cố định để kết luận test pass/fail. Đây là demo quan sát flow control; hiệu năng cần benchmark riêng trong môi trường ổn định.

## 7. Đọc luồng backpressure theo từng bước

~~~mermaid
sequenceDiagram
    participant S as Source
    participant P as Processor
    participant Q as Bounded queue
    participant R as Slow receiver

    P->>S: request(4)
    S->>P: onNext(1..4)
    P->>Q: enqueue 4 items
    R->>P: request(1)
    P->>Q: dequeue item 1
    P->>S: request(1)
    S->>P: onNext(5)
    P->>Q: enqueue item 5
    P->>R: onNext(transformed 1)
    Note over P,R: Receiver xử lý chậm
    Note over Q: Queue đầy, worker chờ demand tiếp
    Note over P,S: Processor không request thêm
    R->>P: request(1)
    P->>Q: dequeue item tiếp theo
    P->>S: request(1)
~~~

Diễn biến:
1. Processor prefetch tối đa bốn item.
2. Downstream ban đầu chỉ có demand một item.
3. Worker dequeue một item và giải phóng một slot.
4. Processor request thêm một item từ upstream.
5. Worker transform và gọi downstream onNext.
6. Receiver mất 120 ms trước khi request tiếp.
7. Trong lúc receiver xử lý, worker không dequeue item tiếp theo. Queue có thể đầy lại.
8. Khi queue đầy, processor không tạo request upstream mới.
9. Khi receiver request thêm, worker tiếp tục dequeue và mở lại capacity.

Điểm quan trọng là processor không cần biết vì sao receiver chậm. Nó chỉ tuân thủ demand và capacity. Backpressure được truyền qua subscription contract.

## 8. Kiểm tra các kịch bản quan trọng

| Kịch bản | Cách thử | Kết quả mong đợi |
| --- | --- | --- |
| Receiver nhanh | Bỏ delay trong onNext | Queue thường thấp, source chạy nhanh hơn |
| Receiver chậm | Tăng delay lên 300 ms | Queue chạm capacity, submit có thể chờ |
| Demand bằng 0 | Không request item tiếp theo | Processor ngừng dequeue và dừng prefetch khi queue đầy |
| Capacity bằng 1 | Tạo processor với capacity 1 | Tối đa một item trong queue |
| Transform lỗi | Transform ném exception ở một input | Upstream bị cancel, downstream nhận onError |
| Source lỗi | Source gọi closeExceptionally | Item đã buffer được drain theo demand rồi phát onError |
| Source hoàn tất | Source gọi close | Buffer drain rồi downstream nhận onComplete |
| Receiver cancel | Gọi subscription.cancel() sau một số item | Processor hủy upstream và dừng phát |
| Request không hợp lệ | Gọi request(0) | Downstream nhận onError |
| Upstream gửi quá demand | Dùng publisher không tuân thủ Flow | Processor phát lỗi khi buffer overflow hoặc protocol bị vi phạm |

### 8.1. Kiểm tra capacity bằng 1

Thay:

~~~java
new BoundedTransformProcessor<Integer, Integer>(4, value -> value * 10)
~~~

bằng:

~~~java
new BoundedTransformProcessor<Integer, Integer>(1, value -> value * 10)
~~~

Với capacity 1, processor chỉ prefetch một item. Khi worker lấy item đó, nó request một item mới. Receiver chậm sẽ làm worker ngừng dequeue, vì thế queue giữ tối đa một item đang chờ.

Capacity nhỏ giảm memory và giới hạn lượng work-ahead, nhưng có thể giảm throughput nếu stage có latency dao động. Capacity lớn hấp thụ burst tốt hơn nhưng tăng memory và queueing latency. Cần chọn theo payload size, arrival rate, service rate và latency objective.

### 8.2. Kiểm tra transform failure

Thay transform bằng:

~~~java
value -> {
    if (value == 7) {
        throw new IllegalArgumentException("invalid value");
    }
    return value * 10;
}
~~~

Processor chuyển lỗi transform thành onError và cancel upstream. Ví dụ dùng fail-fast nên các item còn trong buffer bị xóa. Nếu ứng dụng cần retry hoặc dead-letter, hãy đưa policy đó vào một stage có contract riêng thay vì âm thầm bỏ qua exception.

### 8.3. Kiểm tra source failure

Có thể thay source.close() bằng:

~~~java
source.closeExceptionally(
    new IllegalStateException("simulated source failure")
);
~~~

SubmissionPublisher sẽ báo lỗi cho processor sau khi xử lý các tín hiệu đã được phát theo contract của nó. Processor giữ các item đã nhận trong queue và phát chúng theo downstream demand trước khi chuyển tiếp upstream error. Đây là lựa chọn của implementation trong bài; một processor khác có thể dùng fail-fast policy, nhưng phải mô tả rõ item nào có thể bị bỏ.

## 9. Quan sát và đo lường

Để hiểu vì sao processor chậm, không chỉ nhìn thời gian tổng.

| Metric | Nơi đo | Câu hỏi |
| --- | --- | --- |
| Source submit duration | Quanh source.submit | Producer mất bao lâu để submit? |
| Processor queue depth | bufferedItems() | Bao nhiêu item đang chờ? |
| Maximum queue depth | maxBufferedItems() | Buffer đã chạm capacity chưa? |
| Downstream demand | Trường demand nội bộ hoặc metric | Subscriber còn cho phép bao nhiêu item? |
| Transform duration | Quanh transform.apply | Logic processor có tốn CPU không? |
| Receiver processing duration | Trong onNext của receiver | Sink xử lý mỗi item mất bao lâu? |
| Output count | Receiver counter | Có item bị thiếu hoặc lặp không? |
| Terminal outcome | onComplete/onError | Stream kết thúc bình thường hay do lỗi? |

Trong production:
- Dùng histogram cho latency, không chỉ average.
- Dùng counter cho item accepted, emitted, dropped, failed và retried.
- Dùng gauge cho queue depth và in-flight.
- Không dùng event ID hoặc packet ID làm metric label.
- Dùng trace để nối source, processor và sink.
- Ghi rõ buffer capacity ở từng stage.

### 9.1. Tách queue wait khỏi processing time

Nếu cần đo queue residence, thêm timestamp vào envelope lúc enqueue và trừ khi dequeue. Đừng dùng thời gian submit làm queue residence: submit có thể chờ upstream publisher buffer, scheduling hoặc subscriber lag.

Tương tự, transform duration chỉ đo phần transform.apply. Nếu onNext của receiver block 120 ms, đó là downstream callback time; nó không phải compute time của transform.

### 9.2. Nhận biết bottleneck

- Queue luôn rỗng, CPU cao: transform có thể là bottleneck.
- Queue thường đầy, receiver chậm: downstream demand/service rate là bottleneck.
- Queue đầy nhưng receiver nhanh: xem worker scheduling, upstream burst hoặc contention.
- Submit duration tăng: áp lực đã truyền ngược tới source publisher; kiểm tra buffer và source API.
- P99 cao nhưng P50 thấp: kiểm tra burst, GC, lock, payload size và receiver tail latency.

Không tăng queue capacity ngay khi thấy queue đầy. Nếu sink xử lý chậm hơn source trong thời gian dài, queue lớn chỉ giữ thêm dữ liệu và tăng latency.

## 10. Những giới hạn và lựa chọn thiết kế

Processor trong bài là implementation học tập có các giới hạn được chủ ý giữ rõ:
- Chỉ hỗ trợ một downstream subscriber.
- Một worker tuần tự giữ thứ tự output.
- Transform và downstream onNext chạy trên cùng worker; receiver chậm sẽ giữ worker.
- Upstream prefetch tối đa capacity item, cộng tối đa một item đang được worker xử lý/gửi.
- Lỗi transform dùng fail-fast và loại bỏ buffer còn lại.
- Không có retry, persistence, checkpoint hoặc durable queue.
- close() hủy subscription và dừng worker; đây là cancellation/cleanup, không phải graceful completion.
- Không tự tạo scheduler cho retry hoặc reconnect.

Trong hệ thống production, có thể cần:
- Nhiều worker nhưng vẫn giữ ordering theo key/partition.
- Bounded executor riêng cho transform và sink.
- Per-subscriber demand/buffer nếu multicast.
- Retry budget, dead-letter và idempotency.
- Durable checkpoint và offset commit.
- Metrics/tracing với sampling.
- Graceful shutdown có deadline và drain.
- Resource quota theo tenant.

### 10.1. Vì sao không dùng queue vô hạn?

Queue vô hạn chỉ trì hoãn overload. Nếu source phát 10.000 item/giây nhưng receiver chỉ xử lý 2.000 item/giây, backlog tăng khoảng 8.000 item/giây. Sau một thời gian, heap bị tiêu thụ và latency tăng không giới hạn.

Bounded queue biến overload thành một tín hiệu có thể quản lý: upstream giảm tốc, producer bị block, hoặc policy reject/spill được kích hoạt.

### 10.2. Vì sao không request Long.MAX_VALUE?

Nếu processor request vô hạn từ upstream rồi chỉ dựa vào bounded queue, queue có thể overflow ngay khi source phát nhanh. Request phải gắn với khả năng buffer và khả năng downstream tiêu thụ. Trong bài, mỗi dequeue giải phóng một slot và tạo đúng một request mới.

## 11. Bài tập mở rộng

1. **Đo receiver delay:** Thử 0 ms, 50 ms, 120 ms và 300 ms. Ghi tổng thời gian, max queue depth và submit duration. Giải thích xu hướng.
2. **So sánh capacity:** Chạy với capacity 1, 4 và 32. So sánh throughput, queue depth và thời gian producer chờ.
3. **Demand theo batch:** Sửa receiver để request 5 item một lần sau mỗi batch. Kiểm tra thứ tự và giới hạn demand.
4. **Transform CPU-heavy:** Thêm phép tính CPU vào transform. Tách transform duration khỏi receiver delay.
5. **Transform failure:** Làm input thứ 7 gây lỗi. Xác nhận upstream bị cancel và downstream nhận đúng một terminal error.
6. **Source failure:** Dùng closeExceptionally. Xác nhận buffered items và error được chuyển theo policy.
7. **Cancellation:** Receiver cancel sau 5 item. Xác nhận source không tiếp tục phát vô hạn.
8. **Nhiều subscriber:** Thử đăng ký subscriber thứ hai. Giải thích vì sao implementation hiện tại từ chối và cần thay đổi gì để hỗ trợ multicast.
9. **Byte-based capacity:** Thay queue item limit bằng giới hạn tổng payload bytes. Kiểm tra packet lớn/nhỏ.
10. **Per-key ordering:** Thiết kế nhiều worker nhưng vẫn giữ thứ tự cho cùng key. Xác định partitioning và queue strategy.

## 12. Checklist nghiệm thu

**Flow contract**
- [ ] Downstream nhận onSubscribe trước onNext.
- [ ] request(n) với n <= 0 tạo onError.
- [ ] Processor không phát vượt demand.
- [ ] Processor chỉ request upstream theo prefetch/capacity.
- [ ] Cancel truyền ngược tới upstream.
- [ ] Terminal signal chỉ phát một lần.

**Buffer và thứ tự**
- [ ] Queue có capacity hữu hạn.
- [ ] Queue depth không vượt capacity.
- [ ] Worker tuần tự giữ thứ tự output.
- [ ] Source completion chỉ được phát sau khi buffer drain.
- [ ] Error policy cho item đã buffer được ghi rõ.

**Slow receiver**
- [ ] Receiver request từng item.
- [ ] Receiver cố ý chậm trong test fixture.
- [ ] Producer submit duration được ghi nhận.
- [ ] Receiver nhận đủ số item kỳ vọng.
- [ ] Output transform đúng.
- [ ] Không dùng một thời gian submit cố định làm assertion hiệu năng.

**Lifecycle**
- [ ] Executor được shutdown.
- [ ] Source được close.
- [ ] Cancellation không bị ghi thành natural completion.
- [ ] Timeout của demo làm test fail rõ ràng.
- [ ] Không còn worker thread chạy sau khi demo kết thúc.

## Kết luận

Bạn đã xây dựng một Flow.Processor có bounded queue, quản lý downstream demand và điều tiết upstream bằng prefetch hữu hạn. Slow receiver làm worker tạm dừng trong callback; queue đầy tới capacity; processor ngừng request upstream; áp lực tiếp tục truyền về source. Khi receiver request thêm, processor giải phóng slot và tiếp tục xử lý.

Dự án chứng minh ba điều: queue hữu hạn giới hạn memory, demand quyết định khi nào processor được phát item, và terminal signal chỉ nên được gửi sau khi các item đã nhận được xử lý theo contract. Khi áp dụng vào graph thực tế, hãy bổ sung metrics, retry/durability policy, resource quota và graceful shutdown phù hợp với yêu cầu của pipeline.
