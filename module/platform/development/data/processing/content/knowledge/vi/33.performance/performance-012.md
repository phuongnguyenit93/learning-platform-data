# Tránh tối ưu một công đoạn làm quá tải công đoạn tiếp theo

## 1. Một pipeline nhanh hơn ở giữa vẫn có thể chậm đi ở cuối

Trong **DATA_PROCESSING**, dữ liệu đi qua nhiều công đoạn: đọc nguồn, chuẩn hóa, lọc, biến đổi, join, gom nhóm, tổng hợp và ghi kết quả. Chúng có thể được triển khai bằng Java Collections, Stream API hoặc bằng hệ thống batch, streaming và phân tán. Mỗi công đoạn có năng lực xử lý và giới hạn tài nguyên riêng.

Một lỗi tối ưu hiệu năng phổ biến là làm công đoạn A nhanh gấp đôi nhưng không kiểm tra công đoạn B nhận đầu ra của A. Khi A đẩy nhiều dữ liệu hơn B có thể xử lý, hàng đợi tăng, độ trễ tăng, bộ nhớ bị chiếm, checkpoint kéo dài hoặc sink quá tải. Cải thiện tốc độ riêng của A có thể **không cải thiện throughput đầu-cuối** và còn làm hệ thống kém ổn định.

Ví dụ pipeline tính doanh thu:

```text
Nguồn sự kiện
     |
     v
[Đọc/parse] --> [Chuẩn hóa/lọc] --> [Join] --> [Group/Aggregate] --> [Ghi DB]
                   CPU            lookup         state/bộ nhớ      I/O
```

Giả sử nguồn phát 24.000 sự kiện/giây và năng lực từng công đoạn được quy đổi về **cùng đơn vị sự kiện đầu vào/giây** (mô hình minh họa, giả định không mất dữ liệu, không thay đổi số hàng trong join):

| Công đoạn | Năng lực trước tối ưu | Năng lực sau tối ưu join |
|---|---:|---:|
| Đọc/parse | 30.000/s | 30.000/s |
| Chuẩn hóa/lọc | 30.000/s | 30.000/s |
| Join | **12.000/s** | **28.000/s** |
| Group/Aggregate | 18.000/s | 18.000/s |
| Ghi đích, quy đổi theo input | 20.000/s | 20.000/s |
| **Throughput tối đa bền vững của pipeline** | **12.000/s** | **18.000/s** |

Sau khi tăng tốc join, giới hạn chung tăng từ 12.000 lên 18.000/s. Tuy nhiên, nguồn vẫn phát 24.000/s: công đoạn aggregate giờ là điểm nghẽn. Nếu join nhận và chuyển tiếp 24.000/s, hàng đợi trước aggregate tăng khoảng **6.000 sự kiện mỗi giây**. Hàng đợi có sức chứa 90.000 sự kiện có thể đầy trong khoảng **15 giây** nếu ban đầu rỗng và tốc độ không đổi. Bắt đầu từ đó phải điều tiết, giữ dữ liệu ở một nơi khác hoặc xử lý theo chính sách quá tải.

**Bài học:** đánh giá tối ưu dựa trên toàn đường đi và khả năng duy trì tốc độ trong thời gian dài, không chỉ dựa trên số nanosecond giảm được ở một hàm `map()`.

### Mục tiêu học tập

- Phân biệt **năng lực từng stage** với **throughput đầu-cuối**.
- Ước lượng sự tăng hàng đợi, nhận diện điểm nghẽn và xác định điểm nghẽn mới sau tối ưu.
- Chọn cơ chế điều tiết: bounded queue, backpressure, giới hạn đồng thời, rate limiting và batch phù hợp.
- Đo được tác động lên độ trễ, bộ nhớ, CPU, I/O, state, lỗi và tính đúng của dữ liệu.
- Thiết kế thử nghiệm Java và hệ thống batch/streaming/phân tán để tránh tối ưu cục bộ làm hại pipeline.

## 2. Hiểu đúng năng lực, lưu lượng và đơn vị đo

Các thuật ngữ quan trọng:

| Thuật ngữ | Ý nghĩa | Ví dụ |
|---|---|---|
| `arrival rate (\lambda)` | Tốc độ công việc đến một công đoạn | 24.000 sự kiện/s |
| `service capacity (\mu)` | Tốc độ tối đa công đoạn có thể hoàn thành bền vững trong điều kiện đo | 18.000 sự kiện/s |
| `throughput` | Tốc độ đầu ra **thực sự hoàn thành** | 17.600 sự kiện/s |
| `utilization (\rho)` | Tỷ lệ tải so với năng lực, với mô hình đơn giản `\lambda / \mu` | 0,9 tức 90% |
| `queue depth` | Số công việc đang chờ | 90.000 sự kiện |
| `queue wait` | Thời gian từ lúc vào hàng đợi đến lúc bắt đầu xử lý | 800 ms |
| `end-to-end latency` | Thời gian từ mốc nguồn quy định đến khi kết quả đích có hiệu lực | p95 = 2 s |
| `backpressure` | Cơ chế báo/áp lực để nguồn hoặc stage trước giảm tốc | `put()` bị chặn khi queue đầy |

Một pipeline gồm nhiều stage nối tiếp có năng lực gần đúng:

\[
T_{\text{pipeline}} \leq \min(T_1,T_2,\ldots,T_n)
\]

**Chỉ áp dụng trực tiếp khi các `T_i` được biểu diễn cùng đơn vị công việc và các stage không thay đổi số lượng công việc.** Đây là giả định quan trọng trong ví dụ đầu bài. Trên hệ thống thật:

- `filter` giảm số record.
- `flatMap` hoặc join một-nhiều có thể tăng số record.
- `groupBy` giảm nhiều event thành ít nhóm nhưng làm nhiều cập nhật state.
- Sink có thể được đo bằng transaction/s, byte/s hoặc group update/s thay vì raw event/s.

Do đó, phải đo **lưu lượng vào và ra của từng stage** cùng tỷ lệ biến đổi. Ví dụ một join có fan-out 3 tạo 30.000 dòng đầu ra từ 10.000 dòng đầu vào mỗi giây. Nếu aggregate chịu được 20.000 dòng sau join/s, nó đã quá tải dù stage upstream chỉ phát 10.000 input event/s.

### 2.1. Tính backlog bằng tay

Trong khoảng thời gian đầu vào gần như cố định, nếu `\lambda > \mu`, backlog tăng xấp xỉ:

\[
\Delta Q = (\lambda-\mu)\Delta t
\]

Ví dụ stage trước phát 15.000 dòng/s nhưng stage sau chỉ xử lý 10.000 dòng/s. Sau 20 giây, hàng đợi tăng:

\[
(15{,}000 - 10{,}000) \times 20 = 100{,}000 \text{ dòng}
\]

Nếu queue có giới hạn 50.000 dòng, ước lượng thời gian đầy khi khởi đầu rỗng là:

\[
t_{\text{fill}} \approx \frac{50{,}000}{15{,}000-10{,}000}
= 10 \text{ giây}
\]

Các công thức này chỉ là mô hình cân bằng lưu lượng, chưa tính burst, thay đổi tốc độ, retry và thời gian service không đều. Với queue hữu hạn, **không được mặc định producer tiếp tục đẩy mãi**: đến ngưỡng, hệ thống sẽ chặn, từ chối, ghi đè, lưu tràn hoặc mất dữ liệu tùy thiết kế.

### 2.2. Queue giữ tải tạm thời, không tạo thêm công suất

Tăng queue từ 50.000 lên 500.000 có thể giúp chịu một đợt burst ngắn, nhưng nếu đầu vào **luôn lớn hơn năng lực** thì hàng đợi cuối cùng vẫn đầy. Queue lớn còn có thể che giấu nghẽn trong một thời gian và làm p99 latency rất cao.

**Định luật Little** cho trạng thái ổn định:

\[
L = \lambda_{\text{effective}} \times W
\]

Trong đó `L` là số công việc trung bình đang ở hệ thống đo, `\lambda_{\text{effective}}` là thông lượng hoàn thành trung bình và `W` là thời gian lưu lại trung bình tương ứng. Không áp dụng công thức như một trạng thái ổn định khi backlog đang tăng vô hạn. Ví dụ, nếu hệ thống ổn định ở 5.000 sự kiện/s và trung bình có 10.000 sự kiện đang chờ/đang xử lý, thời gian ở phạm vi đo xấp xỉ 2 giây.

Khi `\rho` tiến sát 1, biến thiên thời gian xử lý và nhịp đến có thể làm hàng đợi tăng mạnh dù `\lambda < \mu`. Vì thế thông số công suất “vừa bằng” tải đỉnh không có đủ dư địa cho các đợt tăng ngắn, GC, checkpoint hoặc lỗi tạm thời.

## 3. Phát hiện tối ưu cục bộ đang đẩy tải đi đâu

Giả sử tối ưu `normalize()` từ 6 microsecond xuống 2 microsecond mỗi record. Kết quả benchmark hàm rất tốt, nhưng:

1. Normalizer phát thêm event đến join nhanh hơn.
2. Join lookup tham chiếu từ database hoặc state store phải làm việc nhiều hơn.
3. Số kết nối đồng thời và hàng đợi của database tăng.
4. Độ trễ end-to-end tăng dù CPU normalizer giảm.
5. Retry do timeout có thể tạo thêm tải lên database, khuếch đại vấn đề.

Đo một stage mà bỏ qua downstream sẽ không nhìn thấy chuỗi này.

### 3.1. Sơ đồ tác động của tối ưu cục bộ

```mermaid
flowchart LR
    A["Normalizer nhanh hơn"] --> B["Tốc độ đến Join tăng"]
    B --> C{"Join/Sink theo kịp?"}
    C -->|Có| D["Thông lượng đầu-cuối có thể tăng"]
    C -->|Không| E["Queue, lag và p99 tăng"]
    E --> F["Backpressure hoặc từ chối theo hợp đồng"]
    F --> G["Điều chỉnh tốc độ, concurrency hoặc năng lực downstream"]
```

Cần xem đồng thời **CPU, mức tải, queue và độ trễ** của stage trước và sau điểm vừa tối ưu. Nếu điểm nghẽn dịch chuyển từ A sang B, kết luận đúng là “đã cải thiện năng lực A; cần cân bằng B để đạt mục tiêu end-to-end”, chứ không mặc định tối ưu bị thất bại.

### 3.2. Các dấu hiệu thường gặp

| Quan sát sau thay đổi | Giả thuyết cần kiểm tra |
|---|---|
| Throughput stage A tăng, output cuối không đổi | Downstream đã là điểm nghẽn |
| Queue sau A tăng đều, độ trễ p99 tăng | Arrival rate vượt service capacity |
| CPU stage A giảm, CPU stage B đạt trần | Tải chuyển sang B |
| Database nhiều timeout hơn | Quá số connection hoặc I/O capacity, retry tăng |
| Heap tăng và GC pause dài hơn | Buffer, object hoặc state tích tụ |
| Output tổng hợp sai khi tăng concurrency | Race condition, update không nguyên tử, replay/trùng |
| Một partition lag, phần còn lại rảnh | Skew hoặc hot key |
| Input rate thấp do producer bị chặn | Backpressure đang hoạt động; đo output hoàn thành để đánh giá |
| Batch chạy nhanh hơn nhưng sink commit chậm | Batch/transaction quá lớn hoặc sink serial hóa |

Các dấu hiệu trên là hướng điều tra. Cần đo chúng trong cùng khoảng thời gian và cùng định nghĩa, không kết luận chỉ từ một biểu đồ.

## 4. Cân bằng giữa các công đoạn

### 4.1. Bắt đầu bằng dữ liệu và lưu lượng thực

Lập bảng cho từng stage:

| Công đoạn | Input rate | Output rate | Kích thước trung gian | Thời gian xử lý | Queue/lag | Giới hạn |
|---|---|---|---|---|---|---|
| Parse/normalize | events/s | events/s sau lọc | bytes/event | p50/p95/p99 | hàng đợi input | CPU/GC |
| Join | rows/s | rows/s sau join | fan-out, bytes/row | lookup time | pending lookup | connection/IO |
| Group/window | rows/s | updates/s | số khóa/state bytes | update latency | pending events | heap/state store |
| Sink | updates/s | committed/s | bytes/batch | commit latency | pending writes | TPS/IO/network |

Không so sánh trực tiếp `committed transactions/s` với `raw events/s` nếu một transaction ghi cả batch hoặc một output chứa nhiều sự kiện. Đối soát số dòng và byte tại các ranh giới, đồng thời ghi tỷ lệ `output/input`.

### 4.2. Điều chỉnh tốc độ thay vì chỉ tăng buffer

Những công cụ chính:

| Cơ chế | Tác dụng | Giới hạn hoặc rủi ro |
|---|---|---|
| **Bounded queue** | Chặn số công việc đang chờ, tránh tăng heap vô hạn | Phải định nghĩa hành vi khi đầy |
| **Backpressure** | Làm producer chậm theo tốc độ consumer | Có thể lan ngược đến nguồn, tạo lag ở upstream |
| **Rate limiting** | Giữ tốc độ đến trong giới hạn đo được | Ngưỡng cần tính cả burst và thay đổi năng lực |
| **Giới hạn concurrency** | Hạn chế số tác vụ/connection downstream đồng thời | Quá ít làm nhàn rỗi tài nguyên; quá nhiều gây contention |
| **Micro-batching** | Giảm chi phí cố định mỗi I/O hoặc commit | Batch lớn làm tăng latency, buffer và lỗi xử lý lại |
| **Pre-aggregation** | Giảm số bản ghi phải truyền/gửi | Chỉ dùng khi phép toán và ngữ nghĩa cho phép |
| **Load shedding** | Từ chối một phần công việc có ưu tiên thấp để bảo vệ lõi | Chỉ áp dụng nếu hợp đồng chấp nhận mất/từ chối và có đo đếm |
| **Retry có giới hạn** | Phục hồi lỗi tạm thời với backoff/jitter | Retry ồ ạt có thể làm downstream nghẽn nặng hơn |
| **Scale downstream** | Tăng năng lực stage bị nghẽn | Giới hạn bởi khóa nóng, DB, mạng, thứ tự và ngân sách |

**Không có một cơ chế đúng cho mọi nguồn.** Với HTTP producer có thể trả mã quá tải và yêu cầu retry; với broker có thể tạm ngừng consume để giữ backlog bền vững; với job batch có thể giảm song song hoặc chia nhỏ lô. Cần xác định rõ khi nguồn không thể giảm tốc thì dữ liệu được lưu ở đâu và giới hạn lưu trữ là gì.

### 4.3. Chọn kích thước hàng đợi theo mục tiêu cụ thể

Giả sử stage downstream xử lý tối đa 2.000 event/s, nhận burst 3.000 event/s trong 5 giây. Backlog tăng khoảng:

\[
(3{,}000 - 2{,}000) \times 5 = 5{,}000 \text{ event}
\]

Queue tối thiểu 5.000 record chỉ đủ chứa phần dư **trong mô hình lý tưởng** nếu ban đầu rỗng, còn cần cân nhắc độ lớn byte, dao động, thời gian checkpoint và sai lệch thực tế. Nếu doanh nghiệp giới hạn thời gian chờ ở 1 giây, queue chứa 5.000 record trước consumer 2.000/s đã có thể tạo độ trễ queue khoảng 2,5 giây cho sự kiện ở cuối hàng.

Vì vậy chọn queue dựa trên **cả bộ nhớ và latency**, không chỉ “đủ lớn để hết overflow”. Một hàng đợi 5.000 × 4 KB đã chứa khoảng 20 MB dữ liệu payload thô; object, metadata và overhead có thể đẩy heap cao hơn.

### 4.4. Tính đồng thời phù hợp với downstream

Giả sử sink dành khoảng 40 ms cho một request và phải xử lý 500 request/s. Theo quan hệ giữa số request đang xử lý, throughput và thời gian xử lý, số request đồng thời lý tưởng khoảng:

\[
500 \times 0.040 = 20
\]

Con số 20 là **ước lượng điểm bắt đầu** trong điều kiện ổn định; không tự bảo đảm đạt 500 request/s. Cần tính biến thiên độ trễ, connection pool, rate limit, p99 và thời gian chờ, rồi xác minh bằng load test. Đẩy lên 200 request đồng thời có thể làm sink chậm vì tranh connection, lock hoặc IO, khiến throughput hoàn thành giảm.

## 5. Ví dụ Java 17: hàng đợi hữu hạn tạo backpressure

Một lỗi triển khai phổ biến là đọc tất cả record, gọi `CompletableFuture.runAsync(...)` hoặc tạo vô số task ghi kết quả mà **không giới hạn số task đang chờ**. Khi downstream chậm, bộ nhớ giữ nhiều task, lambda và dữ liệu trung gian.

Ví dụ sau mô phỏng pipeline đơn giản: **parse dữ liệu rất nhanh → sink chậm**. `ThreadPoolExecutor` chỉ dùng 2 worker, hàng đợi 16 tác vụ. Chính sách `CallerRunsPolicy` chạy tác vụ trên thread gửi khi pool và queue đều đầy, khiến upstream tự chậm lại. Đây là một ví dụ **backpressure trong cùng JVM**, không phải chiến lược mặc định cho mọi hệ thống phân tán.

```java
import java.util.Locale;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;
import java.util.concurrent.atomic.AtomicReference;

public class BoundedStageDemo {
    record RawEvent(long id, String amountText) {}
    record NormalizedEvent(long id, long amountCents) {}

    static NormalizedEvent normalize(RawEvent raw) {
        long amount = Long.parseLong(raw.amountText().trim());
        if (amount < 0) {
            throw new IllegalArgumentException("Negative amount: " + raw.id());
        }
        return new NormalizedEvent(raw.id(), amount);
    }

    public static void main(String[] args) throws InterruptedException {
        final int inputCount = 200;
        AtomicLong committed = new AtomicLong();
        AtomicLong committedSumCents = new AtomicLong();
        AtomicReference<Throwable> firstFailure = new AtomicReference<>();

        ThreadPoolExecutor sinkPool = new ThreadPoolExecutor(
                2, 2,
                0L, TimeUnit.MILLISECONDS,
                new ArrayBlockingQueue<>(16),
                new ThreadPoolExecutor.CallerRunsPolicy());

        int submitted = 0;
        long start = System.nanoTime();

        try {
            for (int i = 0; i < inputCount; i++) {
                if (firstFailure.get() != null) {
                    break;
                }

                // Không tạo List lớn chứa toàn bộ 200 record từ trước.
                RawEvent raw = new RawEvent(i,
                        Long.toString(1 + (i % 10)));
                NormalizedEvent event = normalize(raw);

                // Khi pool và queue đã đầy, CallerRunsPolicy thực thi
                // công việc ngay ở thread gửi, làm vòng lặp gửi chậm lại.
                sinkPool.execute(() -> {
                    try {
                        // Mô phỏng I/O 5 ms, không phải benchmark DB.
                        Thread.sleep(5);
                        committedSumCents.accumulateAndGet(
                                event.amountCents(), Math::addExact);
                        committed.incrementAndGet();
                    } catch (InterruptedException ex) {
                        Thread.currentThread().interrupt();
                        firstFailure.compareAndSet(null, ex);
                    } catch (RuntimeException ex) {
                        firstFailure.compareAndSet(null, ex);
                    }
                });
                submitted++;
            }
        } finally {
            // Ngừng nhận tác vụ mới, xử lý nốt tác vụ đã được chấp nhận.
            sinkPool.shutdown();
        }

        try {
            if (!sinkPool.awaitTermination(30, TimeUnit.SECONDS)) {
                sinkPool.shutdownNow();
                throw new IllegalStateException("Sink did not finish");
            }
        } catch (InterruptedException ex) {
            sinkPool.shutdownNow();
            Thread.currentThread().interrupt();
            throw ex;
        }

        if (firstFailure.get() != null) {
            throw new IllegalStateException("Sink stage failed",
                    firstFailure.get());
        }

        // 20 chu kỳ giá trị 1..10: 20 * (1+...+10) = 1100.
        if (submitted != inputCount
                || committed.get() != 200
                || committedSumCents.get() != 1_100) {
            throw new AssertionError("Count or sum mismatch");
        }

        double seconds = (System.nanoTime() - start) / 1e9;
        System.out.printf(Locale.ROOT,
                "PASS committed=%d sum=%d elapsed=%.3fs%n",
                committed.get(), committedSumCents.get(), seconds);
    }
}
```

### Điều ví dụ thể hiện

1. `ArrayBlockingQueue<>(16)` đặt giới hạn rõ ràng cho công việc chờ trong executor.
2. Khi **2 worker đều bận và queue đầy**, `CallerRunsPolicy` buộc vòng lặp tạo record tự xử lý một tác vụ sink, nên tốc độ đẩy tiếp bị ghìm lại.
3. `shutdown()` và `awaitTermination()` bảo đảm chương trình đợi các tác vụ được chấp nhận hoàn thành trước khi so sánh count/sum.
4. Kiểm tra `committed == 200` và `sum == 1100` giúp phát hiện thiếu record hoặc tính sai, không chỉ đo thời gian chạy.
5. `firstFailure` đưa lỗi của worker về main. Trong pipeline thực tế còn phải ghi nhận event ID lỗi và xử lý retry, chống ghi trùng hoặc cách ly theo hợp đồng.
6. Tác vụ có thể chạy trên thread caller, vì thế số task đang thực thi thực tế không thể suy hoàn toàn từ `sinkPool.getActiveCount()`. Nếu đo tải, phải quan sát cả caller time.

**Giới hạn của ví dụ:**

- `Thread.sleep(5)` chỉ mô phỏng sink chậm; không đo năng lực database thật.
- `CallerRunsPolicy` **không phù hợp khi thread gửi không được phép bị chặn**, như event-loop yêu cầu phản hồi nhanh, hoặc khi producer đang giữ lock gây deadlock. Với các kiến trúc đó, chọn cơ chế điều tiết khác.
- Nếu executor đã `shutdown`, `CallerRunsPolicy` có thể không chạy tác vụ bị từ chối; không được dựa vào nó để bảo đảm nhận task sau shutdown. Ví dụ chỉ submit khi executor còn hoạt động.
- Ví dụ không có retry hay phát lại. Hệ thống thật phải xác định at-most-once, at-least-once hoặc exactly-once tại ranh giới có ý nghĩa, cũng như idempotency của sink.
- `AtomicLong` bảo vệ phép cập nhật đếm và tổng đơn giản trong ví dụ; không tự làm các side effect trên database thành một transaction nguyên tử.

Trong thực hành, có thể thay sink giả bằng adapter thực tế, rồi đo kích thước queue, thời gian chờ, tốc độ submit/commit và độ trễ đầu-cuối. Sau đó thử tăng `sinkPool` từ 2 lên 4 thread: throughput chỉ nên được coi là cải thiện khi **sink hoàn thành nhanh hơn và vẫn đạt ngưỡng lỗi/latency**.

## 6. Điều chỉnh đồng thời và Stream API mà không chuyển nghẽn

### 6.1. Batch pipeline với Java Collections/Streams

Một đoạn mã “dễ đọc” có thể tạo nhiều collection trung gian:

```java
List<Normalized> normalized = raw.stream()
        .map(this::normalize).toList();

List<Normalized> valid = normalized.stream()
        .filter(this::isValid).toList();

Map<String, Long> totals = valid.stream()
        .collect(Collectors.groupingBy(
                Normalized::customerId,
                Collectors.summingLong(Normalized::amountCents)));
```

Đây là **mã khái niệm**: `Normalized`, `raw` và các method được định nghĩa bởi ứng dụng. Nếu nguồn có hàng chục triệu record, hai danh sách `normalized` và `valid` giữ nhiều tham chiếu/object, trong khi `groupingBy` tiếp tục giữ trạng thái theo số khóa.

Có thể kết hợp các phép xử lý trong một luồng để giảm materialization:

```java
Map<String, Long> totals = raw.stream()
        .map(this::normalize)
        .filter(this::isValid)
        .collect(Collectors.groupingBy(
                Normalized::customerId,
                Collectors.summingLong(Normalized::amountCents)));
```

Tuy nhiên, **kết hợp Stream API không giải quyết mọi nghẽn**:

- `raw` vẫn có thể là một `List` lớn đã đọc vào heap.
- `groupingBy` có thể phải giữ trạng thái cho rất nhiều khóa.
- Lookup/join và sink chậm không tự nhanh hơn vì bỏ danh sách trung gian.
- Với dữ liệu phải xử lý theo lô liên tục, có thể cần iterator/chunk, spill, persistence và ràng buộc tài nguyên rõ ràng.

Chỉ chọn cách triển khai sau khi đo bộ nhớ, GC, throughput và xác minh tính đúng trên cùng fixture.

### 6.2. Cẩn thận khi chuyển sang `parallelStream()`

`parallelStream()` có thể tăng throughput cho tác vụ CPU-bound đủ lớn và độc lập; nó không tạo thêm năng lực cho downstream dùng chung. Nếu nhiều tác vụ cùng truy cập pool kết nối DB hữu hạn, parallelism có thể làm thời gian chờ tăng. Ngoài ra:

- Tránh side effect lên `HashMap` thường trong pipeline song song nếu không đồng bộ.
- Kiểm tra tính kết hợp của phép giảm (reduce) và ngữ nghĩa của `Collector`.
- Tách đo thời gian CPU transform khỏi thời gian block I/O.
- Đảm bảo không phụ thuộc thứ tự record khi phép xử lý được phép đổi thứ tự.
- Nếu dùng custom `ForkJoinPool` hoặc executor, kiểm soát số thread và tránh xung đột với công việc khác.

Ví dụ đúng về mặt throughput chỉ khi output toàn hệ thống tăng theo mục tiêu, còn p95/p99 và tỷ lệ lỗi không xấu đi ngoài ngân sách cho phép.

### 6.3. Join và fan-out có thể biến downstream thành bottleneck

Một nguồn gửi 10.000 order/s. Nếu mỗi order trung bình match 3 order line, join tạo 30.000 dòng/s. Nếu stage aggregate chỉ chịu 20.000 dòng/s, cần thay đổi công suất hoặc hình thức xử lý; tăng tốc join từ 15.000 lên 30.000 dòng/s mà không giải quyết aggregate sẽ làm queue tăng.

Giải pháp có thể gồm kiểm tra đúng khóa và cardinality, tiền tổng hợp theo order khi hợp lệ, batching, hoặc nâng năng lực aggregate. Nhưng giảm fan-out sai quy tắc (ví dụ xóa bớt dòng đơn hàng) sẽ làm **sai doanh thu**. Tối ưu phải giữ cùng semantic và độ hạt dữ liệu.

## 7. Streaming và xử lý phân tán: backpressure lan truyền thế nào?

### 7.1. Streaming: nguồn, broker, worker và sink

Một pipeline streaming thường có nhiều lớp đệm:

```text
Producer -> Broker/Log -> Consumer -> Window state -> Sink
                ^           ^            ^            ^
              retention    lag          state        commit
```

Nếu sink chậm hơn tốc độ event đi vào:

1. Hàng đợi ghi sink bắt đầu tăng.
2. Khi queue hữu hạn đầy, xử lý window có thể phải chờ.
3. Consumer nhận ít record hơn; broker lag tăng.
4. Producer chỉ thực sự chậm nếu có giới hạn/điều tiết ở nguồn hoặc broker; không tự suy rằng backpressure đã chặn producer bên ngoài.

Hệ thống có thể **ổn định về bộ nhớ** nhờ giữ backlog ở broker bền vững, nhưng vẫn vi phạm yêu cầu trễ đầu-cuối. Cần theo dõi lag, thời gian trễ, giới hạn retention và khả năng hồi phục sau burst.

**Ví dụ tính tay:** nguồn 12.000 event/s, sink cho phép 8.000 event/s trong 5 phút. Nếu không mất event, backlog tăng:

\[
(12{,}000-8{,}000)\times300=1{,}200{,}000\ \text{event}
\]

Khi nguồn giảm còn 4.000 event/s và năng lực sink giữ 8.000/s, tốc độ rút backlog thuần là 4.000/s. Thời gian lý thuyết để rút hết 1.200.000 event là **300 giây (5 phút)**, nếu giả định không có lỗi, không throttling khác và queue cho phép xử lý liên tục.

**Watermark và cửa sổ:** điều tiết consumer có thể làm event đến muộn theo đồng hồ xử lý, nhưng **event time** của dữ liệu không thay đổi. Phải kiểm thử kết quả cửa sổ với event đến muộn, cập nhật lại và chính sách watermark/retraction, tránh đánh đồng “tốc độ cao” với “đúng kết quả”.

### 7.2. Phân tán: tăng worker không tự giải quyết khóa nóng

Nếu 80% event thuộc một `customer_id`, phân vùng bằng hash khóa có thể dồn phần lớn tải vào một worker. Tăng số worker từ 4 lên 16 mà không thay đổi cách phân vùng vẫn không chia được khóa đơn nhất ấy.

Những hướng xử lý cần cân nhắc:

- **Local pre-aggregation:** tính subtotal trước khi shuffle nếu phép tổng hợp kết hợp được, giảm byte và số update.
- **Salting/hai tầng tổng hợp:** tách một khóa nóng thành các khóa phụ rồi hợp nhất; phải đảm bảo thứ tự và semantic.
- **Điều chỉnh partition và phân phối input:** giảm skew mà vẫn giữ các ràng buộc cần thiết về ordering.
- **Giới hạn state:** TTL hoặc cửa sổ được xác định theo nghiệp vụ, không xóa state tùy tiện để giảm heap.
- **Theo dõi từng worker:** input rate, CPU, queue, state bytes, spill và p99, không chỉ trung bình cluster.

Lưu ý `sum` và `count` (trên các phân hoạch không trùng) có thể merge bằng phép cộng; `average` cần lưu cả `(sum, count)`; `countDistinct` không thể cộng distinct count cục bộ nếu cùng ID có mặt ở nhiều phân hoạch. Bất kỳ tối ưu phân tán nào cũng phải được đối chiếu bằng phép tổng hợp chuẩn.

## 8. Retry, lỗi và dữ liệu trùng cũng tạo tải downstream

Khi sink quá tải, timeout tăng. Nếu mỗi request lỗi được retry ngay, downstream có thể nhận **tốc độ yêu cầu thực lớn hơn nguồn mới**.

Ví dụ nguồn 10.000 event/s và 20% request gặp timeout; nếu mỗi request lỗi được thử thêm đúng một lần, số attempt phát sinh có thể tăng tới khoảng 12.000/s trong mô hình đơn giản mà không có lỗi ở lần retry. Nếu retry tiếp tục lỗi, số attempt có thể còn cao hơn.

Các nguyên tắc thực hành:

- Có giới hạn số lần thử và tổng thời gian thử; dùng backoff có jitter để tránh cùng retry một lúc.
- Chỉ retry lỗi tạm thời được phân loại; dữ liệu sai schema nên đưa qua kênh lỗi/quarantine.
- Gắn định danh idempotency để sink không ghi đôi khi request ban đầu đã thành công nhưng phản hồi bị mất.
- Đo `attempts/s`, `unique_events/s`, `committed/s` và tỷ lệ retry riêng.
- Duy trì cơ chế xử lý lỗi khi batch quá lớn: một batch thất bại không được trở thành vòng lặp retry vô hạn.

Lựa chọn circuit breaker hay bulkhead có thể giúp cách ly downstream lỗi, nhưng vẫn cần quy tắc lưu, từ chối hoặc phục hồi sự kiện phù hợp với cam kết mất dữ liệu của hệ thống.

## 9. Đo thành công bằng SLO đầu-cuối và tính đúng

### 9.1. Metrics tối thiểu cho từng stage

| Lớp theo dõi | Số đo | Ý nghĩa |
|---|---|---|
| Nguồn | `input_events/s`, bytes/s, burst peak | Tải thật sự được phát |
| Mỗi stage | `in/s`, `out/s`, p95/p99 service time | Biết stage nào phát nhanh/nhận chậm |
| Hàng đợi | depth, oldest age, enqueue wait, drops | Phát hiện tồn đọng và trễ |
| Consumer/sink | committed/s, DB pool wait, transaction latency | Đánh giá năng lực xử lý hoàn thành |
| Tài nguyên | CPU, heap, GC, I/O, state, spill | Phân biệt nghẽn CPU/bộ nhớ/I/O |
| Chất lượng | record hợp lệ/bị loại, ID distinct, sum, join fan-out | Bảo vệ kết quả |
| Độ trễ | end-to-end p50/p95/p99, time-to-recover | Đo trải nghiệm và khả năng đáp ứng |
| Lỗi | timeout, retry, reject, dead-letter | Phát hiện tải khuếch đại và mất kết quả |

Phải chọn cùng khoảng thời gian đo, cùng phiên bản code và cùng workload khi so sánh trước/sau. Mốc đo end-to-end nên được ghi rõ: ví dụ từ thời điểm broker nhận event đến khi transaction ở sink được commit. Không dùng thời gian xử lý riêng stage để thay thế cho thời gian chờ ở các queue.

### 9.2. Ma trận thử nghiệm trước và sau tối ưu

| Kịch bản | Đầu vào và điều kiện | Điều phải chứng minh |
|---|---|---|
| Sanity | Dữ liệu nhỏ có đáp án tính tay | Không mất/trùng/sai sum và join |
| Baseline | Tốc độ thường, phân bố đại diện | SLO, queue và tài nguyên ổn định |
| Thay một stage | Chỉ tối ưu normalize/join | Biết điểm nghẽn có dịch chuyển không |
| Burst | Input tăng nhanh trong 30–60 giây | Queue hữu hạn, không OOM, hồi phục đúng |
| Skew | Một số khóa nhận phần lớn tải | Hot partition không kéo sập pipeline |
| Sink chậm | Chèn latency/giảm năng lực sink | Backpressure, retry và error policy hoạt động |
| Tải duy trì | Chạy nhiều chu kỳ tại tốc độ bình thường | State, lag, heap không tích tụ vô hạn |
| Restart/replay | Khởi động lại consumer hoặc phát lại event | Không cộng đôi nếu contract đòi dedup |
| Distributed merge | Chia nguồn thành các partition khác nhau | Tổng toàn cục vẫn đúng |

**Không tuyên bố cải thiện nếu chỉ có một chỉ số tốt lên.** Ví dụ tối ưu join từ 12.000 lên 28.000/s là cải thiện rõ ràng ở stage join; nhưng pipeline chỉ tăng từ 12.000 lên 18.000/s theo mô hình ban đầu. Nếu p99 vượt SLO và backlog tiếp tục tăng, thay đổi chưa đạt yêu cầu vận hành đầu-cuối.

### 9.3. Tiêu chí chấp nhận minh họa

Có thể viết mục tiêu cho một pipeline xử lý sự kiện như sau (giá trị **giả định**, phải điều chỉnh theo nghiệp vụ):

- Ở mức **15.000 event/s**, p99 end-to-end không quá 2 giây và backlog đạt trạng thái ổn định sau warm-up.
- Với burst **25.000 event/s trong 30 giây**, queue không vượt giới hạn cấu hình, không mất event và trở về lag bình thường trong tối đa 2 phút khi tải giảm.
- Không có lỗi ghi trùng hoặc sai tổng; mọi record bị loại phải có lý do ghi nhận.
- Heap/state dưới ngưỡng ngân sách vận hành, không có xu hướng tăng vô hạn khi chạy dài.
- Khi sink chậm, upstream phải giảm tốc hoặc giữ dữ liệu trong buffer bền vững theo chính sách; phát lại không làm nhân đôi tổng.

Muốn kiểm chứng các tiêu chí này, dùng workload có độ rộng record, cardinality, join fan-out, dữ liệu trễ, phân bố khóa và lỗi tương tự thực tế. Tải gồm toàn record đồng đều với một khóa đơn nhất sẽ không đại diện nếu hệ thống thật có cả hot key, wide row và khóa mới liên tục.

## 10. Quy trình tối ưu không làm nghẽn downstream

Một vòng cải tiến hiệu năng có thể thực hiện theo thứ tự:

1. **Xác định SLO đầu-cuối**: output hoàn thành, p95/p99 latency, deadline, chi phí và tính đúng.
2. **Vẽ đường đi dữ liệu** và đo số dòng/byte đi vào, đi ra mỗi stage; xác định chuyển đổi grain.
3. **Xác định điểm nghẽn hiện tại** bằng throughput, queue wait, sử dụng tài nguyên và profiling.
4. **Lập giả thuyết có thể kiểm chứng**: “Giảm parse CPU sẽ tăng input vào join; join còn tối đa bao nhiêu?”.
5. **Tối ưu có kiểm soát**, giữ nguyên dữ liệu/seed, tải nguồn và cấu hình bên ngoài nếu muốn so sánh.
6. **Đo lại tất cả downstream**, đặc biệt queue, p99, retries, state, sink commit.
7. **Giới hạn hoặc nâng công suất đoạn kế tiếp** nếu bottleneck đã dịch chuyển; không giải quyết bằng queue vô hạn.
8. **Đối soát tính đúng**, gồm số bản ghi, nhóm, tổng, duplicate, cửa sổ thời gian.
9. **Kiểm thử burst/soak/failure** rồi cân nhắc rollout khi đủ bằng chứng.
10. **Ghi lại trước/sau** với biểu đồ và quyết định: giữ thay đổi, chỉnh thêm công suất/điều tiết hoặc quay lại cấu hình an toàn.

Nếu một stage đã nhanh hơn nhưng pipeline không tăng throughput, vẫn có thể giữ tối ưu vì giảm chi phí CPU. Khi đó hãy báo lợi ích đúng là **giảm tài nguyên**, và đảm bảo không phát sinh chi phí downstream hoặc tăng độ trễ.

## 11. Tình huống tính tay: quyết định tối ưu nào có ích?

Một luồng gồm ba stage, đo trên cùng đơn vị record/s:

| Stage | Công suất hiện tại | Phương án A | Phương án B |
|---|---:|---:|---:|
| Parse | 20.000 | **40.000** | 20.000 |
| Join | 12.000 | 12.000 | **18.000** |
| Sink | 15.000 | 15.000 | 15.000 |

Nguồn có thể phát 18.000 record/s liên tục. Hãy tính:

1. Throughput tối đa bền vững trước thay đổi?
2. Sau phương án A (tăng gấp đôi Parse), throughput thay đổi không?
3. Sau phương án B (tăng Join), bottleneck chuyển đến đâu?
4. Nếu nguồn tiếp tục 18.000/s sau phương án B, backlog tăng ở đâu và bao nhiêu sau 60 giây?
5. Biện pháp nào cần thêm để pipeline giữ được 18.000/s?

**Đáp án:**

1. Trước thay đổi: `min(20.000,12.000,15.000)=12.000 record/s`, nghẽn ở Join.
2. Phương án A: `min(40.000,12.000,15.000)=12.000/s`; Parse nhanh hơn không tăng throughput chung.
3. Phương án B: `min(20.000,18.000,15.000)=15.000/s`; nghẽn chuyển sang Sink.
4. Nếu Join phát đủ 18.000/s và Sink nhận 15.000/s, queue trước Sink tăng `3.000/s`, sau 60 giây là `180.000 record`, nếu chưa có backpressure.
5. Cần nâng công suất Sink lên ít nhất 18.000/s **có dư địa cho burst**, hoặc điều tiết nguồn để không vượt mức Sink có thể xử lý liên tục; đo lại SLO và tránh nhân đôi khi retry.

**Câu hỏi mở rộng:** nếu Join có fan-out 2, lượng dòng đến Sink có thể gấp đôi lượng raw record. Hãy lập lại bảng công suất theo **số dòng sau join/s** thay vì so sánh sai đơn vị. Khi đổi grain, bài toán cần số đo về số hàng trung gian và chi phí mỗi hàng chứ không chỉ input raw.

## 12. Checklist trước khi xác nhận tối ưu

- [ ] Đã đo năng lực từng công đoạn và lưu lượng đầu-cuối bằng đơn vị có thể đối chiếu.
- [ ] Đã ghi rõ filter, join fan-out, group reduction và số dòng trung gian.
- [ ] Có queue hữu hạn, giới hạn concurrency hoặc cơ chế điều tiết phù hợp.
- [ ] Không dùng tăng buffer như giải pháp duy nhất khi arrival rate luôn vượt service rate.
- [ ] Đã đo p95/p99 end-to-end, queue wait, lag, throughput commit và retry.
- [ ] Đã xét heap, GC, state, connection pool, CPU và I/O ở stage kế tiếp.
- [ ] Khi nguồn không thể chậm lại, đã xác định nơi lưu backlog và giới hạn retention.
- [ ] Đã kiểm tra burst, skew, record lớn, dữ liệu muộn và sink chậm.
- [ ] Đã đối soát số lượng và kết quả sau lọc/join/aggregate, cả trong retry/replay.
- [ ] Kết luận phân biệt rõ lợi ích **CPU cục bộ**, **throughput chung** và **độ trễ chung**.

**Ghi nhớ:** Tối ưu một stage chỉ có giá trị vận hành khi pipeline vẫn **cân bằng năng lực và giữ đúng dữ liệu**. Mục tiêu không phải làm từng công đoạn chạy nhanh nhất bằng mọi giá, mà là tạo ra dòng xử lý đầu-cuối có thông lượng đủ, độ trễ kiểm soát được, hàng đợi hữu hạn, cơ chế backpressure rõ ràng và kết quả có thể kiểm chứng.

