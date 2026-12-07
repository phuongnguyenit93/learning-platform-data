# Kiểm thử nhiều lịch thực thi và mức độ song song

## Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích vì sao cùng một dataflow graph có thể cho kết quả khác nhau khi lịch thực thi thay đổi.
- Phân biệt kiểm thử logic tuần tự, concurrency correctness, parallel execution và performance.
- Dùng CountDownLatch, CyclicBarrier, Phaser, Semaphore và ExecutorService để điều khiển interleaving.
- Tạo test tái hiện race condition mà không phụ thuộc vào Thread.sleep.
- Kiểm tra invariant, atomicity, ordering và linearizability của stateful operator.
- Kết hợp deterministic tests với stress tests và schedule exploration.
- Nhận biết giới hạn của test lặp nhiều lần: không quan sát thấy lỗi không có nghĩa là không có race.
- Kiểm thử demand, cancellation, timeout và virtual time trong Reactive Streams.
- Thiết kế kiểm thử fault/replay cho dataflow phân tán.
- Phân biệt kiểm thử correctness với benchmark throughput, latency và mức sử dụng CPU.

Trong **Dataflow Programming**, graph mô tả dependency giữa các node, còn scheduler quyết định node nào được chạy, trên thread hoặc worker nào và vào thời điểm nào. Khi nhiều node độc lập cùng sẵn sàng, runtime có thể chạy chúng đồng thời. Khi state bị chia sẻ, side effect có thể hoàn tất không theo thứ tự đầu vào, hoặc task có thể bị retry, kết quả quan sát được phụ thuộc vào lịch thực thi.

Một test chạy thành công một lần chỉ chứng minh một lịch cụ thể đã cho kết quả mong đợi. Nó chưa chứng minh graph an toàn với các lịch khác. Muốn kiểm tra concurrency, cần chủ động tạo interleaving quan trọng, kiểm tra invariant qua nhiều lần chạy, và dùng công cụ chuyên biệt để khám phá các lịch khó xảy ra.

Bài học phân biệt ba câu hỏi:

1. **Correctness:** mọi lịch hợp lệ có giữ đúng kết quả và invariant không?
2. **Concurrency/parallelism:** các công việc có thể chồng lấp hoặc thực sự chạy đồng thời theo thiết kế không?
3. **Performance:** mức song song có cải thiện throughput/latency trong workload thực tế không?

Không một loại test đơn lẻ trả lời đầy đủ cả ba câu hỏi.

## 1. Vì sao cần kiểm thử nhiều lịch thực thi?

Giả sử hai nhánh cùng cập nhật tổng số đơn hàng đã xử lý:

```mermaid
flowchart TD
    INPUT["Order event"] --> FAN["Fan-out"]
    FAN --> A["Branch A"]
    FAN --> B["Branch B"]
    A --> STATE["Shared state"]
    B --> STATE
    STATE --> OUT["Aggregate result"]
```

Nếu A và B cập nhật cùng một biến mutable mà không đồng bộ, một lịch có thể chạy A xong rồi đến B và cho kết quả đúng. Một lịch khác có thể để cả hai đọc cùng giá trị cũ rồi ghi đè lẫn nhau.

### 1.1. Schedule là thứ tự xen kẽ các bước

Một operation thường gồm nhiều bước nhỏ:

1. Đọc state.
2. Tính giá trị mới.
3. Ghi state.

Hai thread có thể xen kẽ các bước theo nhiều cách. Ví dụ:

```text
Thread A: read(0) ---- calculate(1) ---- write(1)
Thread B:       read(0) ---- calculate(1) ---- write(1)
```

Kết quả cuối là 1 thay vì 2. Đây là lost update.

### 1.2. Một lịch chạy đúng không chứng minh mọi lịch đều đúng

Race condition có thể phụ thuộc vào:

- Thread được scheduler đánh thức.
- JIT compilation và tối ưu hóa.
- Số core và tải CPU.
- Garbage collection.
- Timing của I/O.
- Queue contention.
- Executor size và task submission order.

Test có thể chạy hàng nghìn lần mà không tái hiện lỗi nếu lịch nguy hiểm hiếm khi xảy ra.

### 1.3. Dataflow dependency không bảo vệ shared state

Nếu hai node không phụ thuộc nhau, scheduler có quyền cho chúng chạy đồng thời. Dependency graph không tự thêm lock, không làm biến mutable trở nên atomic và không xác định thứ tự completion giữa các nhánh.

## 2. Các lớp kiểm thử concurrency

| Loại kiểm thử | Mục tiêu | Công cụ/cách tiếp cận |
| --- | --- | --- |
| Unit test tuần tự | Kiểm tra transformation và invariant đơn lẻ | JUnit, assertions |
| Deterministic concurrency test | Tạo interleaving có chủ đích | Latch, barrier, phaser, controlled executor |
| Stress test | Tăng số lần và mức cạnh tranh để tìm lỗi hiếm | Repeated runs, nhiều thread, workload đa dạng |
| Schedule exploration | Khám phá thứ tự thực thi và kiểm tra history | JCStress, Lincheck hoặc công cụ tương ứng |
| Protocol test | Kiểm tra demand, signal, cancellation | Reactive Streams TCK, StepVerifier, TestSubscriber |
| Distributed failure test | Kiểm tra retry, duplicate, replay và partial failure | Fault injection, test broker/database |
| Performance benchmark | Đo throughput, latency, scalability | JMH, load test, profiler, metrics |

### 2.1. Deterministic test

Test điều khiển các điểm đồng bộ để tạo đúng lịch cần kiểm tra. Nó phù hợp để tái hiện một race đã hiểu hoặc chứng minh một invariant trong interleaving cụ thể.

### 2.2. Stress test

Stress test chạy operation nhiều lần với nhiều thread và dữ liệu khác nhau. Nó tăng cơ hội gặp lịch hiếm nhưng không bảo đảm khám phá hết mọi interleaving.

### 2.3. Schedule exploration

Một số công cụ chuyên biệt điều khiển hoặc quan sát lịch thực thi để khám phá nhiều thứ tự cạnh tranh hơn test thông thường. Chúng đặc biệt hữu ích cho concurrent data structure, atomic algorithm và state machine.

### 2.4. Performance benchmark

Benchmark đo thời gian và throughput dưới workload xác định. Một benchmark nhanh không chứng minh correctness; một test correctness pass cũng không chứng minh hệ thống scale tốt.

## 3. Dùng primitive đồng bộ để điều khiển lịch

Java cung cấp các primitive hữu ích cho test concurrency:

| Primitive | Cách dùng trong test |
| --- | --- |
| CountDownLatch | Chờ một hoặc nhiều task đến điểm đồng bộ; mở cổng khi điều kiện đủ |
| CyclicBarrier | Buộc một nhóm thread cùng đến barrier trước khi tiếp tục |
| Phaser | Điều phối nhiều phase và số participant thay đổi |
| Semaphore | Giới hạn số task được vào vùng tài nguyên |
| BlockingQueue | Trao đổi message và điều khiển thứ tự handoff |
| ExecutorService | Tạo và quản lý worker thực thi task |
| Future.get(timeout) | Chờ kết quả có giới hạn thời gian và tạo điểm đồng bộ |
| AtomicInteger/AtomicReference | Kiểm tra hoặc xây state update nguyên tử |

### 3.1. CountDownLatch

CountDownLatch có thể tạo một cổng: task báo đã đến điểm cần chờ bằng countDown(), sau đó await() cho đến khi test mở cổng.

Ví dụ:

```java
CountDownLatch ready = new CountDownLatch(2);
CountDownLatch release = new CountDownLatch(1);

Runnable task = () -> {
    ready.countDown();
    release.await();
    performStep();
};
```

Test chờ cả hai task đến ready rồi mới release. Điều này tạo được một interleaving có kiểm soát mà không cần đoán thời gian bằng sleep.

### 3.2. CyclicBarrier

CyclicBarrier hữu ích khi nhiều thread cần hoàn tất phase hiện tại trước khi chuyển sang phase tiếp theo. Barrier có thể tái sử dụng cho nhiều vòng lặp.

### 3.3. Phaser

Phaser phù hợp với test có nhiều phase hoặc participant đăng ký/hủy linh hoạt. Nó hữu ích khi mô hình hóa pipeline nhiều bước, nhưng cần quản lý termination và timeout cẩn thận.

### 3.4. Semaphore

Semaphore có thể kiểm tra giới hạn concurrency. Nếu semaphore có 4 permit, tối đa bốn task được vào vùng critical/resource-limited cùng lúc.

### 3.5. Timeout cho mọi điểm chờ

Mỗi await/get trong test nên có timeout. Nếu assertion trước đó thất bại hoặc task bị deadlock, test sẽ kết thúc với lỗi rõ ràng thay vì treo vô hạn.

## 4. Không dùng Thread.sleep để tạo thứ tự

Thread.sleep chỉ tạm dừng thread trong một khoảng thời gian tối thiểu gần đúng. Nó không tạo quan hệ happens-before và không bảo đảm thread khác đã chạy đến một điểm cụ thể.

Ví dụ không đáng tin:

```java
executor.submit(producer);
Thread.sleep(100);
assertEquals(1, receivedCount);
```

Test giả định producer sẽ hoàn tất trong 100 ms. Trên máy chậm hoặc dưới tải, giả định có thể sai; trên máy nhanh, sleep chỉ làm test chậm.

Thay bằng tín hiệu hoàn tất:

```java
CountDownLatch received = new CountDownLatch(1);

executor.submit(() -> {
    producer.run();
    received.countDown();
});

assertTrue(received.await(2, TimeUnit.SECONDS));
assertEquals(1, receivedCount.get());
```

### 4.1. Sleep không phải synchronization

Sleep không bảo đảm visibility của shared variable. Dùng latch, barrier, future completion, synchronized, volatile hoặc atomic primitive theo đúng semantics.

### 4.2. Timeout không phải thứ tự

Timeout giới hạn thời gian chờ và giúp test không treo. Nó không tự tạo ra thứ tự giữa các task. Cần dùng tín hiệu đồng bộ để điều khiển interleaving; timeout chỉ là giới hạn bảo vệ.

## 5. Tái hiện lost update một cách xác định

Ví dụ dưới đây cố ý tạo lịch nguy hiểm:

1. Hai task cùng đọc counter ban đầu.
2. Mỗi task báo đã đọc xong.
3. Test chỉ cho phép ghi sau khi cả hai đã đọc.
4. Cả hai ghi cùng giá trị mới dựa trên snapshot cũ.

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public class ControlledRaceDemo {
    private static int unsafeCounter;

    static void unsafeIncrement(
        CountDownLatch bothRead,
        CountDownLatch releaseWrites
    ) throws InterruptedException {
        int observed = unsafeCounter;
        bothRead.countDown();
        if (!releaseWrites.await(5, TimeUnit.SECONDS)) {
            throw new IllegalStateException("Test did not release writers");
        }
        unsafeCounter = observed + 1;
    }

    public static void main(String[] args) throws Exception {
        ExecutorService pool = Executors.newFixedThreadPool(2);
        CountDownLatch bothRead = new CountDownLatch(2);
        CountDownLatch releaseWrites = new CountDownLatch(1);

        try {
            Future<?> first = pool.submit(() -> {
                unsafeIncrement(bothRead, releaseWrites);
                return null;
            });
            Future<?> second = pool.submit(() -> {
                unsafeIncrement(bothRead, releaseWrites);
                return null;
            });

            if (!bothRead.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Both tasks did not reach read");
            }
            releaseWrites.countDown();
            first.get(5, TimeUnit.SECONDS);
            second.get(5, TimeUnit.SECONDS);

            System.out.println("Unsafe counter = " + unsafeCounter);

            AtomicInteger safeCounter = new AtomicInteger();
            Future<?> safeFirst = pool.submit(() -> {
                safeCounter.incrementAndGet();
            });
            Future<?> safeSecond = pool.submit(() -> {
                safeCounter.incrementAndGet();
            });
            safeFirst.get(5, TimeUnit.SECONDS);
            safeSecond.get(5, TimeUnit.SECONDS);

            System.out.println("Atomic counter = " + safeCounter.get());
        } finally {
            releaseWrites.countDown();
            pool.shutdownNow();
            pool.awaitTermination(5, TimeUnit.SECONDS);
        }
    }
}
```

Chạy với JDK 17 trở lên:

```bash
javac ControlledRaceDemo.java
java ControlledRaceDemo
```

Kết quả minh họa:

```text
Unsafe counter = 1
Atomic counter = 2
```

Hai task chắc chắn cùng đọc giá trị cũ trước khi được phép ghi nên ví dụ tái hiện lost update ổn định. AtomicInteger.incrementAndGet() thực hiện cập nhật nguyên tử nên cả hai lần tăng đều được ghi nhận.

**Giới hạn:** ví dụ này chứng minh một interleaving cụ thể gây lỗi. Nó không chứng minh mọi cách đồng bộ đều đúng, cũng không chứng minh một cấu trúc phức tạp là linearizable. Nếu cập nhật gồm nhiều field hoặc nhiều thao tác nghiệp vụ, AtomicInteger riêng lẻ có thể không đủ; cần lock, transaction hoặc state transition phù hợp.

## 6. Kiểm tra có concurrency thực sự

Một test có thể xác minh hai task được chồng lấp trong vùng thực thi bằng latch. Đây là kiểm tra concurrency, không phải benchmark tốc độ.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class ParallelExecutionTest {
    @Test
    void twoTasksCanOverlap() throws Exception {
        ExecutorService pool = Executors.newFixedThreadPool(2);
        CountDownLatch bothStarted = new CountDownLatch(2);
        CountDownLatch release = new CountDownLatch(1);
        AtomicInteger active = new AtomicInteger();
        AtomicInteger maxActive = new AtomicInteger();

        Runnable task = () -> {
            int now = active.incrementAndGet();
            maxActive.accumulateAndGet(now, Math::max);
            bothStarted.countDown();
            try {
                if (!release.await(2, TimeUnit.SECONDS)) {
                    throw new IllegalStateException("Timed out at gate");
                }
            } catch (InterruptedException error) {
                Thread.currentThread().interrupt();
                throw new RuntimeException(error);
            } finally {
                active.decrementAndGet();
            }
        };

        try {
            Future<?> a = pool.submit(task);
            Future<?> b = pool.submit(task);

            assertTrue(bothStarted.await(2, TimeUnit.SECONDS));
            release.countDown();
            a.get(2, TimeUnit.SECONDS);
            b.get(2, TimeUnit.SECONDS);

            assertEquals(2, maxActive.get());
        } finally {
            release.countDown();
            pool.shutdownNow();
            assertTrue(pool.awaitTermination(2, TimeUnit.SECONDS));
        }
    }
}
```

Test này chứng minh hai task cùng ở trong vùng hoạt động tại một thời điểm. Nó không chứng minh chúng thực thi CPU instructions đồng thời trên hai core. Muốn đo parallel speedup cần benchmark riêng; số worker, CPU quota và scheduler của hệ điều hành ảnh hưởng kết quả.

Nếu executor chỉ có một thread, test trên sẽ timeout tại bothStarted. Timeout làm lộ cấu hình không đáp ứng giả định concurrency thay vì treo vô hạn.

## 7. Kiểm tra invariant thay vì chỉ kiểm tra một output

Stateful dataflow thường có invariant cần giữ qua mọi lịch:

- Tổng số item đã nhận bằng số item đã xử lý cộng số item còn pending, nếu không có drop/reject.
- Không có hai kết quả commit cho cùng một idempotency key.
- Version của state không giảm.
- Số operation in-flight không vượt concurrency limit.
- Không phát onNext sau terminal signal.
- Mỗi input được commit đúng theo delivery contract.

### 7.1. Invariant của counter

Nếu N task mỗi task tăng counter đúng một lần, sau khi tất cả hoàn tất:

\[
counter=N
\]

Không chỉ kiểm tra một ví dụ N=2; hãy chạy nhiều kích thước, nhiều worker và nhiều vòng.

### 7.2. Invariant của bounded concurrency

Nếu limiter cho phép tối đa K operation:

\[
0 \leq active \leq K
\]

Theo dõi active count trong test và xác minh maxActive không vượt K.

### 7.3. Invariant của stream

Với subscriber đã request tổng cộng D item và chưa cancel, số onNext không được vượt D. Terminal signal phải xuất hiện tối đa một lần và không có item sau terminal.

### 7.4. Invariant nghiệp vụ

Ví dụ payment:

- Một order/version chỉ có một authorization outcome theo idempotency contract.
- Retry cùng command không tạo payment mới.
- Event OrderPaid chỉ được publish sau khi business state/outbox commit.

Kiểm tra cả state cuối lẫn số effect quan sát được; output đúng nhưng side effect bị lặp vẫn là lỗi.

## 8. Happens-before và visibility trong test

Một test concurrency phải tạo được quan hệ đồng bộ để biết thread đã nhìn thấy dữ liệu nào.

Các quan hệ hữu ích trong Java Memory Model:

- Hành động trước CountDownLatch.countDown() happens-before hành động sau await() thành công tương ứng.
- Hành động trước CyclicBarrier.await() happens-before barrier action và hành động sau khi các thread rời barrier theo hợp đồng barrier.
- Hành động trong task xảy ra trước khi kết quả được lấy thành công qua Future.get().
- Hành động trước khi submit task qua ExecutorService happens-before hành động bắt đầu thực thi task đó.
- Unlock monitor happens-before lần lock tiếp theo trên cùng monitor.
- Ghi volatile happens-before lần đọc volatile tương ứng theo thứ tự đồng bộ.

### 8.1. Đừng đọc shared field tùy tiện

Nếu test ghi biến trên worker rồi main thread đọc ngay mà không có synchronization, visibility không được bảo đảm. Hãy dùng Future.get, latch, atomic, volatile hoặc lock.

### 8.2. Không thêm volatile chỉ để test pass

volatile bảo đảm visibility và ordering cho thao tác đọc/ghi field, nhưng không làm read-modify-write như count++ trở thành atomic. Dùng AtomicInteger hoặc synchronization khi cần atomic update.

### 8.3. Test có thể vô tình che race

Nếu test thêm synchronized hoặc latch quanh chính vùng code cần kiểm tra, test có thể loại bỏ interleaving nguy hiểm. Đồng bộ nên điều khiển điểm test cần quan sát, không thay đổi semantics của production operation ngoài chủ đích.

## 9. Stress test và schedule exploration

Deterministic test kiểm tra một lịch có chủ đích. Stress test mở rộng số lần và mức cạnh tranh để tăng cơ hội phát hiện lỗi.

### 9.1. Repeated stress test

Một stress test có thể:

- Chạy nhiều worker.
- Dùng input đa dạng và có phân bố lệch.
- Lặp nhiều vòng.
- Thay đổi thứ tự submit.
- Gây contention trên key nóng.
- Tiêm lỗi hoặc cancellation tại boundary.
- Kiểm tra invariant sau khi tất cả task hoàn tất.

Stress test nên có seed và log đủ thông tin để tái hiện failure. Khi failure xảy ra, lưu input, seed, cấu hình executor và operation history.

### 9.2. Stress test không phải chứng minh

Không gặp lỗi sau một triệu lần chạy không có nghĩa mọi lịch đều đúng. Một interleaving hiếm vẫn có thể chưa xuất hiện. Stress test là cách tăng độ bao phủ thực nghiệm, không thay thế reasoning về synchronization hoặc công cụ schedule exploration.

### 9.3. JCStress

JCStress là harness của OpenJDK để kiểm tra hành vi concurrency và Java Memory Model bằng nhiều actor và outcome. Nó hữu ích khi kiểm tra:

- Visibility của field.
- Atomicity của operation.
- Reordering có thể quan sát.
- Các thuật toán lock-free/atomic.
- Tập outcome hợp lệ và outcome bị cấm.

JCStress không thay thế unit/integration test của ứng dụng; nó tập trung vào hành vi concurrency ở mức thấp.

### 9.4. Lincheck

Lincheck là công cụ kiểm thử concurrent algorithm/data structure trên JVM, thường dùng để khám phá lịch và kiểm tra history so với sequential specification. Nó phù hợp với queue, map, counter hoặc cấu trúc stateful có operation contract rõ.

Khi chọn công cụ, kiểm tra phiên bản, runtime và cách tích hợp với build/test stack của dự án.

### 9.5. Property-based testing

Property-based test sinh nhiều input và kiểm tra property thay vì chỉ một bộ ví dụ cố định. Với dataflow, property có thể là:

- Map rồi collect cho cùng tập giá trị như transformation tuần tự.
- Partition rồi merge không làm mất record.
- Tổng theo key không đổi khi thay đổi thứ tự input.
- Retry cùng idempotency key không làm tăng số effect.

Property-based input generation kết hợp stress/schedule exploration sẽ kiểm tra cả dữ liệu lẫn lịch chạy đa dạng hơn.

## 10. Kiểm thử ordering và linearizability

Không phải pipeline nào cũng cần output theo thứ tự toàn cục. Trước khi test ordering, cần xác định contract:

- Giữ thứ tự source toàn cục?
- Chỉ giữ thứ tự trong partition?
- Chỉ giữ thứ tự theo key?
- Không yêu cầu thứ tự, miễn kết quả cuối đúng?

### 10.1. Linearizability

Linearizability là thuộc tính trong đó mỗi operation concurrent có thể được xem như xảy ra tại một thời điểm duy nhất giữa invocation và response, đồng thời giữ thứ tự real-time giữa các operation không chồng lấp.

Ví dụ một concurrent map cần đảm bảo put/get/remove có thể được giải thích bằng một thứ tự tuần tự hợp lệ. Chỉ kiểm tra giá trị cuối có thể không phát hiện mọi lịch sử operation sai.

### 10.2. Operation history

Ghi lại:

- Invocation time/order.
- Response time/order.
- Input và output từng operation.
- Thread/actor thực hiện.
- State/version quan sát được.

So sánh history với sequential model hoặc specification. Với distributed system, cần phân biệt linearizability với eventual consistency và ordering theo partition.

### 10.3. Không khẳng định ordering từ log

Log từ nhiều thread có thể được flush hoặc ghi xen kẽ theo cách không phản ánh chính xác thứ tự thực thi. Dùng sequence number, event timestamp có semantics rõ và synchronization point khi cần kiểm tra thứ tự.

## 11. Kiểm thử CompletableFuture và Executor

### 11.1. Không join quá sớm

Nếu gọi join ngay sau khi tạo từng future, test vô tình tuần tự hóa pipeline:

```java
Result a = futureA.join();
Result b = futureB.join();
```

Để kiểm tra fan-out/fan-in, tạo cả hai future trước, sau đó kết hợp bằng thenCombine/allOf hoặc chờ chúng sau khi đã được submit.

### 11.2. Controlled executor

Một executor thủ công có thể giữ task trong queue để test quyết định khi nào chạy:

```java
import java.util.ArrayDeque;
import java.util.Queue;
import java.util.concurrent.Executor;

final class ManualExecutor implements Executor {
    private final Queue<Runnable> tasks = new ArrayDeque<>();

    @Override
    public void execute(Runnable command) {
        tasks.add(command);
    }

    void runNext() {
        Runnable task = tasks.poll();
        if (task == null) {
            throw new IllegalStateException("No queued task");
        }
        task.run();
    }

    void runAll() {
        while (!tasks.isEmpty()) {
            runNext();
        }
    }
}
```

ManualExecutor giúp test thứ tự continuation, exception mapping và graph dependency mà không cần thread thật. Nó không kiểm tra data race, memory visibility hoặc parallel execution vì task chạy tuần tự trong test thread.

### 11.3. Test executor rejection

Executor có thể reject task khi shutdown hoặc queue đầy. Kiểm tra graph xử lý RejectedExecutionException và giải phóng resource đúng cách.

### 11.4. Test cancellation

Kiểm tra:

- Cancel trước khi task bắt đầu.
- Cancel khi task đang chạy.
- Cancel aggregate future.
- Cancel source future.
- Adapter có truyền cancellation đến HTTP/client hay không.
- Side effect đã gửi có outcome unknown cần reconcile không.

Không giả định cancel(true) luôn interrupt hoặc rollback operation nền.

## 12. Kiểm thử Reactive Streams

Reactive pipeline có protocol riêng cần test:

- onSubscribe được gọi trước các signal khác.
- onNext không vượt demand.
- request(0) và request số âm dẫn đến onError.
- onError/onComplete là terminal và chỉ xuất hiện một lần.
- Không có onNext sau terminal signal.
- Cancel ngăn phát thêm item theo contract.
- Backpressure hoạt động qua operator chain.
- Buffer/overflow policy đúng khi downstream chậm.

### 12.1. Reactive Streams TCK

Nếu tự viết Publisher/Subscriber tương thích Reactive Streams, dùng Technology Compatibility Kit (TCK) để kiểm tra protocol. TCK giúp phát hiện vi phạm chuẩn, nhưng không kiểm tra logic nghiệp vụ, freshness, idempotency hay hiệu năng.

### 12.2. Reactor StepVerifier

StepVerifier cho phép mô tả kỳ vọng item, completion, error và demand trong Reactor pipeline. Có thể yêu cầu theo bước để kiểm tra backpressure thay vì luôn request không giới hạn.

### 12.3. Virtual time

Với timeout, retry delay, interval và window, virtual time giúp test thời gian logic mà không phải chờ thật. Nó làm test nhanh và ổn định hơn. Virtual time không kiểm tra race giữa các thread thật; vẫn cần concurrency tests riêng.

### 12.4. RxJava TestSubscriber

TestSubscriber/TestObserver cho phép kiểm tra item, error, completion, disposal và một số tình huống demand tùy abstraction. Cần chọn Flowable nếu muốn kiểm tra Reactive Streams backpressure; Observable có semantics khác.

## 13. Kiểm thử dataflow phân tán

Trong distributed execution, lịch thực thi còn bị ảnh hưởng bởi network, process failure, partition movement, retry và duplicate delivery.

### 13.1. Kiểm tra partition independence

Chạy cùng input với số partition khác nhau và xác minh kết quả nghiệp vụ không đổi nếu phép toán được định nghĩa là associative/commutative hoặc có bước merge đúng.

Không phải mọi phép toán đều bất biến theo partition/order. Ví dụ floating-point sum có thể sai khác nhỏ do thứ tự cộng; test cần tolerance hoặc semantics số học phù hợp.

### 13.2. Kiểm tra retry và duplicate

Gửi lại cùng event hoặc chạy lại task sau lỗi. Xác minh:

- State cuối đúng.
- Sink không tạo duplicate ngoài contract.
- Idempotency key ổn định.
- Offset/ack chỉ commit đúng thời điểm.
- Outbox/inbox hoặc transaction giữ consistency.

### 13.3. Fault injection

Tiêm lỗi tại các boundary:

1. Trước khi gửi request.
2. Sau khi server nhận request nhưng trước response.
3. Sau khi ghi database nhưng trước ack.
4. Sau khi publish event nhưng trước khi đánh dấu đã publish.
5. Khi executor/worker mất kết nối.
6. Khi một partition xử lý chậm hơn phần còn lại.

Kiểm tra recovery, replay, duplicate và unknown outcome.

### 13.4. Không giả định global ordering

Nhiều stream processor chỉ bảo đảm ordering trong partition/key. Test phải theo đúng contract. Nếu yêu cầu ordering toàn cục, cần sequence/coordination và chấp nhận chi phí tương ứng.

## 14. Kiểm thử concurrency khác benchmark song song

Test correctness thường nên dùng timeout rộng đủ để tránh treo, nhưng không nên assert “phải hoàn thành trong 20 ms”. Timing phụ thuộc máy, CI load, GC và scheduler.

Benchmark cần thiết kế riêng:

| Mục tiêu | Cách đo |
| --- | --- |
| Throughput | Operations hoặc records mỗi giây |
| Latency | p50, p95, p99 và max |
| Speedup | Thời gian tuần tự chia thời gian song song |
| Scalability | Thay worker/core và quan sát hiệu quả |
| Contention | Lock wait, queue wait, CAS retry |
| Resource | CPU, memory, allocation, GC, network và disk |

### 14.1. JMH

JMH là harness benchmark cho JVM, xử lý warmup, measurement iteration và một số vấn đề benchmark micro. Dùng JMH cho phép đo operation hoặc pipeline nhỏ có kiểm soát.

### 14.2. Load test

Load test đánh giá service/pipeline dưới traffic gần thực tế, bao gồm network, storage, serialization và backpressure. Nó bổ sung cho JMH chứ không thay thế.

### 14.3. Không dùng wall-clock assertion để chứng minh parallelism

Nếu hai task sleep 100 ms và tổng thời gian dưới 150 ms, điều đó vẫn không phải bằng chứng vững chắc về parallelism. Scheduler, timer và máy test có thể làm kết quả nhiễu. Dùng barrier để xác minh overlap; dùng benchmark lặp nhiều lần để đo performance.

## 15. Flaky tests và cách làm ổn định

Một test concurrency dễ flaky khi phụ thuộc timing hoặc trạng thái chia sẻ ngoài kiểm soát.

| Nguyên nhân | Cách giảm |
| --- | --- |
| Thread.sleep để đoán thứ tự | Latch, barrier, future hoặc queue |
| Không có timeout | Timeout cho await/get và cleanup trong finally |
| Dùng shared static state | Tạo fixture riêng cho mỗi test |
| Không shutdown executor | Shutdown và awaitTermination trong finally |
| Assert log order giữa nhiều thread | Dùng event/sequence có contract rõ |
| Dùng random không lưu seed | Ghi seed và input khi failure |
| Chạy test song song trên cùng port/file | Resource isolation hoặc unique fixture |
| Dựa vào machine speed | Assert invariant, không assert thời gian quá nhỏ |
| Nuốt exception trong worker | Lấy Future.get hoặc thu error về test thread |
| Không giải phóng latch khi test fail | Mở gate trong finally |
| Dùng quá ít iteration | Kết hợp deterministic test và stress/schedule tools |

### 15.1. Cleanup là một phần correctness của test

Nếu assertion fail trước khi latch được mở, worker có thể bị treo. Đặt release/countDown và shutdown trong finally. Dùng daemon thread không phải cách thay thế cho cleanup.

### 15.2. Thu exception từ worker

Exception trong Runnable submit qua ExecutorService được giữ trong Future. Nếu test không gọi get(), test có thể pass dù worker đã thất bại. Luôn quan sát Future hoặc chuyển exception vào test framework.

## 16. Quy trình kiểm thử nhiều lịch thực thi

1. **Xác định invariant:** kết quả, state, ordering, demand và side effect nào phải giữ?
2. **Vẽ các interleaving nguy hiểm:** read-modify-write, cancel-vs-complete, retry-vs-commit.
3. **Tách pure logic khỏi effect:** test transformation riêng và boundary riêng.
4. **Viết deterministic test:** dùng latch/barrier/phaser để tạo lịch cụ thể.
5. **Kiểm tra visibility:** dùng Future.get, atomic, volatile hoặc synchronization đúng.
6. **Kiểm tra concurrency limit:** đo active operations và max active.
7. **Thêm stress test:** nhiều worker, input đa dạng, repeated runs và seed.
8. **Dùng schedule tool:** JCStress/Lincheck cho algorithm phù hợp.
9. **Kiểm tra protocol:** TCK/StepVerifier/TestSubscriber cho reactive stream.
10. **Tiêm lỗi:** timeout, cancellation, duplicate, worker failure và partial commit.
11. **Kiểm tra distributed semantics:** partition, replay, idempotency và ordering.
12. **Benchmark riêng:** JMH/load test, throughput, latency và resource.
13. **Giữ failure reproducible:** lưu seed, operation history, config và trace.

## 17. Bài tập thực hành

### Bài 1: lost update

Hai thread cùng tăng một biến int dùng chung bằng count++.

1. Vì sao count++ không atomic?
2. Tạo interleaving nào làm mất update?
3. Dùng primitive nào để sửa nếu chỉ cần một counter?

### Bài 2: điều khiển lịch

Một test dùng Thread.sleep(100) để đợi worker hoàn thành.

1. Vì sao test có thể flaky?
2. Primitive nào phù hợp để chờ worker đến một điểm?
3. Vì sao vẫn cần timeout?

### Bài 3: concurrency overlap

Một executor có hai worker. Hai task cùng đếm active rồi chờ latch.

1. Điều kiện nào chứng minh hai task cùng nằm trong vùng hoạt động?
2. Điều đó có chứng minh hai task chạy CPU trên hai core cùng lúc không?
3. Benchmark nên được thực hiện như thế nào?

### Bài 4: invariant

N task mỗi task xử lý một event và tăng processedCount một lần.

1. Invariant cuối là gì?
2. Cần chờ gì trước khi assert?
3. Vì sao đọc biến thường từ main thread ngay sau submit không đủ?

### Bài 5: stress test

Một concurrent queue pass 10.000 lần test.

1. Có thể kết luận queue không có race không?
2. Công cụ nào có thể khám phá schedule tốt hơn?
3. Nên lưu thông tin gì khi test thất bại?

### Bài 6: reactive demand

Subscriber request 5 item rồi cancel sau item thứ ba.

1. Publisher được phép phát bao nhiêu item trước khi cancel được xử lý?
2. Cần kiểm tra terminal signal và onNext sau cancel như thế nào?
3. Công cụ nào kiểm tra Reactive Streams protocol?

### Bài 7: distributed retry

Worker ghi payment thành công nhưng chết trước khi ack event. Broker giao lại event.

1. Vì sao side effect có thể lặp?
2. Test cần kiểm tra invariant nào?
3. Cơ chế nào bảo vệ sink?

### Bài 8: benchmark

Một test assert pipeline song song phải hoàn tất trong 50 ms trên CI.

1. Vì sao assertion này không ổn định?
2. Dùng gì để chứng minh task overlap?
3. Dùng gì để đo speedup?

### Đáp án tham khảo

- **Bài 1:** count++ gồm read, add và write nên hai thread có thể cùng đọc giá trị cũ rồi ghi cùng giá trị mới. Dùng AtomicInteger.incrementAndGet hoặc lock phù hợp.
- **Bài 2:** Sleep chỉ tạm dừng và không bảo đảm worker đã chạy; tải CI và scheduler làm timing thay đổi. Dùng CountDownLatch/Future/BlockingQueue. Timeout giúp test không treo nếu worker không đến.
- **Bài 3:** Cả hai task phải tăng active và đợi ở gate; test chỉ mở gate khi cả hai đã tới. Điều đó chứng minh overlap, không chứng minh CPU instructions cùng lúc trên hai core. Dùng JMH/load test và đo resource để đánh giá speedup.
- **Bài 4:** processedCount phải bằng N sau khi mọi task hoàn tất. Chờ tất cả Future hoàn tất hoặc latch về 0. Đọc biến thường ngay sau submit không bảo đảm task đã chạy xong hoặc visibility.
- **Bài 5:** Không; stress không khám phá mọi lịch. Dùng JCStress cho JMM/low-level concurrency hoặc Lincheck cho concurrent data structure/history. Lưu seed, input, operation history, thread config và failure trace.
- **Bài 6:** Trước khi cancellation được xử lý, publisher có thể đã có item đang được dispatch; sau khi cancellation được xử lý không được tiếp tục phát theo contract. Kiểm tra signal sequence và không có onNext tiếp sau cancel acknowledgment/processing. Dùng Reactive Streams TCK hoặc test utility của thư viện.
- **Bài 7:** Worker có thể đã commit payment nhưng chưa ack nên broker giao lại. Invariant là một business intent chỉ tạo một payment effect quan sát được. Dùng idempotency key, unique constraint, transaction hoặc deduplicating sink.
- **Bài 8:** CI load, JIT, GC và scheduler làm wall-clock dao động. Dùng latch/barrier để chứng minh overlap. Dùng JMH hoặc load test lặp có warmup/measurement để đo speedup.

## Tổng kết

Kiểm thử nhiều lịch thực thi cần kết hợp deterministic concurrency tests, stress/schedule exploration, protocol tests và fault injection. Latch, barrier, phaser và future giúp điều khiển interleaving mà không dựa vào sleep; invariant và operation history giúp phát hiện lỗi state/order. Stress test tăng cơ hội gặp race nhưng không chứng minh mọi lịch đều đúng; JCStress và Lincheck hỗ trợ kiểm tra các lớp concurrency chuyên biệt. Với Reactive Streams, cần kiểm tra demand, signal, cancellation và backpressure bằng TCK hoặc test utility phù hợp. Với distributed dataflow, kiểm tra retry, duplicate, replay và partial commit. Cuối cùng, correctness và performance là hai mục tiêu riêng: dùng synchronization để chứng minh overlap, còn JMH/load test và metrics để đo throughput, latency, speedup và resource. Test ổn định phải có timeout, cleanup và thu exception từ worker để lỗi không bị che khuất.
