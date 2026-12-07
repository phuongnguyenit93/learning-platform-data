# Hàng đợi hữu hạn, hàng đợi không giới hạn và hậu quả tài nguyên

Trong **dataflow programming**, các nút của đồ thị thường chạy với tốc độ khác nhau. Một nguồn có thể phát 1.000 sự kiện mỗi giây trong khi bước ghi dữ liệu chỉ xử lý được 700 sự kiện mỗi giây. Hàng đợi giữa hai bước giúp hấp thụ chênh lệch tạm thời, nhưng nó cũng giữ dữ liệu trong bộ nhớ và làm tăng thời gian chờ. Khi tải đầu vào lớn hơn năng lực xử lý trong thời gian dài, hàng đợi sẽ tăng cho đến khi hệ thống phải chịu một hậu quả: producer bị chặn, dữ liệu bị từ chối hoặc loại bỏ, dữ liệu được lưu sang nơi khác, hay bộ nhớ cạn kiệt.

Hai kiểu hàng đợi thường gặp là **hàng đợi hữu hạn (bounded queue)** và **hàng đợi không giới hạn (unbounded queue)**. Chọn kiểu nào ảnh hưởng trực tiếp đến backpressure, latency, thông lượng, độ ổn định và khả năng phục hồi của pipeline.

Bài này giải thích cách hai kiểu hàng đợi hoạt động, mối liên hệ giữa tốc độ đến và tốc độ phục vụ, cách ước lượng dung lượng, các chính sách khi queue đầy và ví dụ Java với `ArrayBlockingQueue`, `LinkedBlockingQueue` và `ThreadPoolExecutor`.

## 1. Hàng đợi nằm ở đâu trong dataflow?

Một pipeline có thể được hình dung như sau:

```mermaid
flowchart LR
    S["Source"] --> P["Producer / Operator A"]
    P --> Q["Queue / Channel"]
    Q --> C["Consumer / Operator B"]
    C --> D["Downstream"]
```

Producer đưa phần tử vào queue; consumer lấy phần tử ra và xử lý. Queue tách thời điểm phát dữ liệu khỏi thời điểm xử lý, nhờ đó hai bước không nhất thiết phải chạy cùng tốc độ ở từng thời điểm.

Hàng đợi thường được dùng để:

- Hấp thụ burst ngắn khi nguồn phát nhanh hơn downstream.
- Tách producer và consumer để chúng chạy trên worker hoặc thread khác nhau.
- Điều phối task đang chờ thực thi.
- Giữ dữ liệu tạm thời trong khi một bước I/O hoặc dịch vụ ngoài chậm.
- Tạo ranh giới để áp dụng backpressure, giới hạn bộ nhớ hoặc chính sách từ chối.

Queue **không làm tăng năng lực xử lý lâu dài** của consumer. Nó chỉ chuyển phần chênh lệch tốc độ thành lượng dữ liệu đang chờ. Nếu producer luôn nhanh hơn consumer, queue sẽ tiếp tục tích lũy cho đến khi đạt giới hạn hoặc hết tài nguyên.

## 2. Hàng đợi hữu hạn (bounded queue)

Bounded queue có dung lượng tối đa được xác định trước. Nếu capacity là \(K\), số phần tử đang chờ không thể vượt quá \(K\).

```text
Capacity = 3

Queue: [A] [B] [C]   <- đầy
        ^
        Consumer lấy A

Sau khi lấy:
Queue: [B] [C] [_]   <- còn chỗ cho một phần tử
```

Khi queue đầy, thao tác ghi phải tuân theo chính sách cụ thể. Một số API có thể chờ producer, trả về kết quả thất bại, ném exception hoặc thực hiện một hành vi thay thế. Vì vậy, "bounded" chỉ nói về **giới hạn dung lượng**; nó chưa tự xác định hệ thống sẽ phản ứng ra sao khi đầy.

### Ưu điểm

- Giới hạn lượng phần tử đang chờ và giúp đặt ngân sách bộ nhớ.
- Tạo điểm áp dụng backpressure: producer có thể phải chờ hoặc giảm tốc.
- Giúp overload trở nên có thể quan sát và xử lý sớm.
- Hạn chế độ dài queue và tránh việc latency tăng không kiểm soát.
- Có thể bảo vệ downstream hoặc hệ thống ngoài khỏi lượng yêu cầu vượt khả năng.

### Đánh đổi

- Producer có thể bị block, kéo chậm các bước upstream.
- Nếu producer và consumer dùng chung một nhóm worker nhỏ, block không đúng chỗ có thể gây starvation hoặc deadlock.
- Nếu chính sách là reject/drop, dữ liệu có thể không được xử lý.
- Capacity quá nhỏ có thể gây dao động giữa đầy và rỗng, làm giảm throughput.
- Capacity quá lớn vẫn có thể giữ lượng dữ liệu đáng kể và tạo latency cao; hữu hạn không có nghĩa là nhỏ.

### Khi phù hợp

Bounded queue thường phù hợp khi hệ thống cần giới hạn memory, kiểm soát concurrency, bảo vệ API/DB downstream hoặc có hợp đồng rõ ràng về việc chờ, từ chối, retry hay lưu dữ liệu khi quá tải.

## 3. Hàng đợi không giới hạn (unbounded queue)

Unbounded queue không đặt một capacity vận hành nhỏ cố định; producer có thể tiếp tục enqueue trong khi consumer xử lý chậm. Queue chỉ dừng tăng khi producer giảm tốc, consumer bắt kịp, hoặc tài nguyên lưu trữ cạn kiệt.

```text
Producer: A B C D E F G H I ...
                  |
Queue:    [A][B][C][D][E][F][G][H]...
Consumer: lấy A, xử lý, lấy B, ...
```

### Ưu điểm

- Producer ít phải chờ vì queue còn chỗ.
- Có thể hấp thụ burst lớn trong ngắn hạn nếu bộ nhớ đủ.
- Tách rời tốc độ của các bước, giúp downstream xử lý phần backlog sau khi tải giảm.
- Đơn giản hóa một số pipeline khi tải đầu vào đã được kiểm soát ở nơi khác.

### Rủi ro

- Queue có thể tiếp tục tăng nếu tốc độ đến lâu dài lớn hơn tốc độ xử lý.
- Dữ liệu đang chờ giữ tham chiếu đến object và các object liên quan, làm heap tăng.
- Garbage collection có thể tốn thời gian hơn; cuối cùng có thể gặp `OutOfMemoryError`.
- Thời gian chờ tăng theo backlog, khiến dữ liệu cũ mất giá trị trước khi được xử lý.
- Khi restart, lượng công việc đang nằm trong RAM có thể mất nếu queue không bền vững.
- Một producer quá nhanh có thể chiếm phần lớn bộ nhớ và làm ảnh hưởng các luồng khác.

### "Unbounded" không có nghĩa là vô hạn thật sự

Trong Java, `new LinkedBlockingQueue<>()` dùng capacity mặc định là `Integer.MAX_VALUE`, không phải bộ nhớ vô hạn. Queue vẫn cần heap để lưu các node và phần tử. Với cấu hình mặc định, nó có thể tăng đến khi chạm giới hạn số node, giới hạn bộ nhớ hoặc gặp lỗi cấp phát.

Do đó, **unbounded là không có giới hạn nhỏ được cấu hình cho workload**, chứ không có nghĩa máy tính có thể lưu vô hạn dữ liệu.

## 4. So sánh hai kiểu hàng đợi

| Tiêu chí | Bounded queue | Unbounded queue |
| --- | --- | --- |
| Dung lượng | Có capacity tối đa rõ ràng | Không có capacity vận hành nhỏ; vẫn bị giới hạn bởi tài nguyên |
| Khi đầy | Block, reject, timeout, drop hoặc spill tùy API/chính sách | Tiếp tục nhận cho đến giới hạn thực tế |
| Memory | Có thể ước lượng theo capacity và kích thước phần tử | Có thể tăng theo backlog |
| Backpressure | Có thể tạo điểm điều tiết rõ | Thường không truyền backpressure chỉ bằng việc enqueue |
| Latency | Có thể kiểm soát backlog; producer có thể phải chờ | Có thể tăng dần khi backlog tích lũy |
| Burst | Hấp thụ đến capacity | Có thể hấp thụ burst lớn hơn nếu còn heap |
| Overload | Phải xử lý khi capacity đầy | Có thể trì hoãn biểu hiện overload đến khi cạn tài nguyên |
| Khả năng dự đoán | Dễ đặt ngân sách queue | Khó dự đoán thời điểm hết bộ nhớ nếu tải kéo dài |

Không có lựa chọn nào tự động làm pipeline đúng hoặc nhanh hơn. Bounded queue buộc hệ thống có quyết định rõ khi đầy; unbounded queue trì hoãn quyết định đó và chuyển rủi ro sang bộ nhớ, latency và khả năng phục hồi.

## 5. Tốc độ đến, tốc độ phục vụ và sự ổn định

Để hiểu queue tăng hay giảm, dùng hai đại lượng:

- \(\lambda\): tốc độ phần tử đến (arrival rate), ví dụ 1.000 sự kiện/giây.
- \(\mu\): tốc độ consumer xử lý (service rate), ví dụ 800 sự kiện/giây.

Trong mô hình đơn giản:

\[
\frac{dQ}{dt} \approx \lambda-\mu
\]

Khi \(\lambda>\mu\), backlog tăng trung bình. Khi \(\lambda<\mu\), consumer có khả năng xử lý nhanh hơn tốc độ đến và queue có thể giảm. Khi hai tốc độ xấp xỉ nhau, hệ thống rất nhạy với burst và biến động thời gian xử lý.

### Ví dụ quá tải kéo dài

Nguồn phát 1.200 sự kiện/giây, consumer xử lý 900 sự kiện/giây:

\[
\lambda-\mu=1.200-900=300\ \text{sự kiện/giây}.
\]

Nếu queue ban đầu rỗng và tốc độ không đổi, sau 60 giây backlog tăng khoảng:

\[
300\times60=18.000\ \text{sự kiện}.
\]

Nếu queue bounded có capacity 5.000, nó sẽ đầy sau khoảng:

\[
\frac{5.000}{300}\approx16{,}7\ \text{giây}.
\]

Nếu queue không giới hạn, nó tiếp tục tăng; hệ thống không tránh được quá tải, chỉ trì hoãn thời điểm phải đối mặt với nó.

### Tải đột biến và tải kéo dài khác nhau

- **Burst ngắn:** nguồn tăng tốc trong vài giây rồi trở lại mức thấp hơn \(\mu\). Queue có thể hấp thụ phần tăng tạm thời rồi consumer xử lý hết backlog.
- **Overload kéo dài:** tốc độ đến trung bình cao hơn tốc độ phục vụ. Queue tiếp tục tăng; cần giảm tốc nguồn, tăng năng lực xử lý, từ chối/loại bớt công việc hoặc chuyển sang storage có giới hạn và chính sách retention.

Tăng capacity chỉ giúp hấp thụ burst dài hơn. Nó không giải quyết chênh lệch tốc độ kéo dài.

## 6. Queue depth liên quan đến latency như thế nào?

Một phần tử trong queue phải đợi các phần tử trước nó được xử lý. Nếu consumer xử lý đều với tốc độ \(\mu\), queue có \(Q\) phần tử và không có ưu tiên, thời gian chờ trung bình thô có thể ước lượng:

\[
W_q \approx \frac{Q}{\mu}.
\]

Ví dụ queue có 400 phần tử, consumer xử lý 800 phần tử/giây:

\[
W_q \approx \frac{400}{800}=0{,}5\ \text{giây}.
\]

Đây là ước lượng đơn giản, không phải cam kết latency hay percentile. Nó giả định tốc độ phục vụ tương đối ổn định, không có batch lớn, retry, ưu tiên, nhiều consumer cạnh tranh hoặc thời gian xử lý lệch đáng kể.

### Little's Law

Trong hệ thống ổn định, quan hệ Little:

\[
L=\lambda W
\]

Trong đó \(L\) là số phần tử trung bình trong hệ thống, \(\lambda\) là thông lượng trung bình và \(W\) là thời gian trung bình một phần tử ở trong hệ thống. Nếu chỉ xét queue:

\[
L_q=\lambda W_q.
\]

Ví dụ throughput ổn định 500 phần tử/giây và thời gian chờ queue trung bình 0,2 giây:

\[
L_q=500\times0{,}2=100\ \text{phần tử}.
\]

Little's Law là quan hệ giữa các giá trị trung bình trong điều kiện phù hợp; nó không dự đoán trực tiếp p95/p99, không bảo đảm hệ thống ổn định và không áp dụng để che giấu backlog đang tăng vô hạn.

### Queue dài làm dữ liệu cũ đi

Một queue có thể chưa hết bộ nhớ nhưng đã gây vấn đề nghiệp vụ. Ví dụ cảnh báo gian lận cần được xử lý trong 2 giây; nếu queue tạo thời gian chờ 30 giây, kết quả dù chính xác cũng đến quá muộn. Vì vậy capacity nên được thiết kế theo cả **ngân sách memory và ngân sách latency**.

## 7. Hậu quả tài nguyên của queue lớn

Dung lượng queue không chỉ là số lượng con trỏ. Một phần tử có thể giữ tham chiếu đến payload lớn, object lồng nhau, buffer byte, ảnh, dữ liệu giải mã hoặc context của request.

Ước lượng sơ bộ:

\[
M_{\text{queue}}\approx K\times S_{\text{retained}},
\]

trong đó \(K\) là số phần tử đang chờ và \(S_{\text{retained}}\) là lượng bộ nhớ giữ lại trung bình của mỗi phần tử, gồm payload và phần overhead liên quan.

Ví dụ 50.000 phần tử, mỗi phần tử giữ lại trung bình 10 KiB:

\[
50.000\times10\ \text{KiB}\approx488{,}3\ \text{MiB}.
\]

Đây chỉ là ước lượng. Nếu mỗi phần tử tham chiếu đến một object graph lớn hoặc buffer dùng chung, lượng retained heap có thể khác đáng kể.

### Các tác động thường gặp

1. **Heap pressure:** queue giữ nhiều object sống lâu, làm heap tăng.
2. **Garbage collection:** nhiều object chờ và node queue có thể làm GC tốn công; pause có thể làm consumer chậm thêm.
3. **Latency:** backlog lớn làm phần tử chờ lâu, kể cả khi consumer vẫn hoạt động.
4. **CPU contention:** nhiều producer/consumer và thao tác queue có thể tranh chấp lock hoặc cache line tùy implementation.
5. **I/O và network:** queue giữ request chưa gửi, payload chưa serialize hoặc dữ liệu chờ ghi, làm tăng lượng tài nguyên in-flight.
6. **Failure blast radius:** một queue lớn trong cùng process có thể chiếm heap mà nhiều pipeline khác cùng dùng.
7. **Recovery cost:** nếu dữ liệu chỉ ở RAM, crash có thể làm mất backlog; nếu replay từ nguồn, thời gian phục hồi có thể dài.

## 8. Điều gì xảy ra khi bounded queue đầy?

Khi queue đầy, runtime hoặc ứng dụng phải chọn chính sách. Mỗi lựa chọn có ngữ nghĩa khác nhau:

| Chính sách | Hành vi | Phù hợp khi | Rủi ro |
| --- | --- | --- | --- |
| Block / wait | Producer chờ đến khi có chỗ | Có thể truyền áp lực ngược upstream | Deadlock/starvation nếu block sai worker |
| Timed offer | Chờ trong thời gian giới hạn rồi báo thất bại | Muốn giới hạn thời gian chờ | Cần xử lý timeout và retry |
| Reject | Từ chối công việc mới | Có thể trả lỗi hoặc yêu cầu client thử lại | Tải có thể dồn lại ở caller |
| Drop newest | Bỏ phần tử mới đến | Dữ liệu mới ít quan trọng hoặc có thể tái tạo | Mất cập nhật mới nhất |
| Drop oldest | Loại phần tử cũ nhất để nhận phần tử mới | Ưu tiên trạng thái mới hơn lịch sử | Mất sự kiện cũ chưa xử lý |
| Caller-runs | Thread gửi task tự chạy task khi queue đầy | Muốn làm chậm producer bằng công việc đồng bộ | Thread gửi có thể bị block lâu |
| Spill to disk/broker | Chuyển backlog sang storage | Cần giữ dữ liệu qua burst hoặc restart | Tốn I/O, cần retention và cơ chế replay |

Không nên dùng drop nếu nghiệp vụ yêu cầu không mất dữ liệu. Cũng không nên dùng block tùy tiện trong callback của event loop hoặc worker pool nhỏ: nếu tất cả worker đều bị block khi enqueue, consumer cần cùng pool có thể không còn worker để lấy dữ liệu.

## 9. Backpressure, rate limiting và load shedding

Ba cơ chế thường bị gọi chung là "điều tiết", nhưng chúng có mục tiêu khác nhau.

**Backpressure** truyền tín hiệu từ downstream về upstream để upstream giảm hoặc tạm ngừng phát dữ liệu. Trong Reactive Streams, subscriber dùng `Subscription.request(n)` để thể hiện nhu cầu; publisher tuân thủ giao thức không phát vượt quá demand còn lại.

**Rate limiting** giới hạn tốc độ phát hoặc xử lý, ví dụ tối đa 500 request/giây. Nó có thể bảo vệ API downstream ngay cả khi queue còn chỗ.

**Load shedding** chủ động loại bỏ hoặc từ chối một phần công việc khi hệ thống quá tải để giữ chất lượng dịch vụ cho phần còn lại. Đây là quyết định nghiệp vụ/vận hành, cần ghi nhận phần bị bỏ và lý do.

```mermaid
flowchart LR
    S["Upstream"] --> Q["Bounded queue"]
    Q --> C["Downstream"]
    C -. "Backpressure / demand" .-> S
    Q -->|"Queue full"| P{"Overflow policy"}
    P --> B["Block / wait"]
    P --> R["Reject"]
    P --> D["Drop by policy"]
    P --> X["Spill to durable storage"]
```

Một hệ thống có thể kết hợp cả ba: demand để kiểm soát luồng, rate limit để bảo vệ dịch vụ ngoài, và load shedding để giữ SLA khi tải vượt khả năng trong thời gian dài.

## 10. Chọn capacity như thế nào?

Không nên chọn capacity chỉ vì một con số tròn hoặc vì heap còn nhiều. Hãy xác định:

1. Tốc độ đến bình thường và tốc độ burst.
2. Tốc độ phục vụ thực tế của consumer, gồm biến động và thời gian downstream chậm.
3. Thời gian chờ tối đa mà nghiệp vụ chấp nhận.
4. Kích thước bộ nhớ giữ lại trung bình và cực đại của một phần tử.
5. Số queue đồng thời trong cùng process.
6. Chính sách khi queue đầy.
7. Khả năng replay hoặc lưu bền nếu không thể xử lý ngay.

### Ước lượng để hấp thụ burst

Nếu tốc độ đến trong burst là \(\lambda_b\), tốc độ xử lý là \(\mu\), thời gian burst là \(t\), và queue ban đầu có \(Q_0\) phần tử, dung lượng tối thiểu sơ bộ để hấp thụ burst là:

\[
K \geq Q_0 + \max(0,\lambda_b-\mu)\,t.
\]

Ví dụ nguồn tăng lên 1.200 sự kiện/giây trong 10 giây, consumer xử lý 900 sự kiện/giây, queue ban đầu rỗng:

\[
K\geq(1.200-900)\times10=3.000.
\]

Capacity 3.000 chỉ vừa hấp thụ burst lý tưởng đó, chưa có biên an toàn cho biến động, phần tử lớn hoặc consumer chậm đột ngột. Sau burst, consumer phải có thời gian và năng lực dư để xử lý backlog trước burst tiếp theo.

### Tính thêm ngân sách memory

Nếu mỗi phần tử giữ lại trung bình 8 KiB và capacity 3.000:

\[
M\approx3.000\times8\ \text{KiB}\approx23{,}4\ \text{MiB}.
\]

Nếu có 20 queue như vậy, phần memory giữ lại ước lượng có thể gần 468,8 MiB, chưa tính worker, cache, payload đang chạy và overhead khác. Cần tính **tổng ngân sách của tất cả queue**, không chỉ từng queue riêng lẻ.

## 11. Ví dụ Java: ArrayBlockingQueue và LinkedBlockingQueue

Java cung cấp các implementation khác nhau:

- `ArrayBlockingQueue<E>`: bounded queue dựa trên mảng, capacity bắt buộc được khai báo khi tạo.
- `LinkedBlockingQueue<E>`: queue liên kết; constructor không truyền capacity dùng giới hạn mặc định `Integer.MAX_VALUE`, còn constructor có capacity tạo queue bounded.

Ví dụ dưới đây chạy trên JDK 17+:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.LinkedBlockingQueue;

public class QueueCapacityDemo {
    public static void main(String[] args) throws InterruptedException {
        // Bounded queue: capacity = 2.
        ArrayBlockingQueue<Integer> bounded =
                new ArrayBlockingQueue<>(2);

        System.out.println(bounded.offer(10)); // true
        System.out.println(bounded.offer(20)); // true
        System.out.println(bounded.offer(30)); // false: queue đầy

        System.out.println("take=" + bounded.take()); // 10
        System.out.println(bounded.offer(30)); // true: đã có chỗ

        // LinkedBlockingQueue có capacity được giới hạn rõ ràng.
        LinkedBlockingQueue<Integer> limitedLinked =
                new LinkedBlockingQueue<>(100);

        // Constructor không truyền capacity dùng Integer.MAX_VALUE.
        // Đây không phải bộ nhớ vô hạn.
        LinkedBlockingQueue<Integer> practicallyUnbounded =
                new LinkedBlockingQueue<>();

        limitedLinked.offer(1);
        practicallyUnbounded.offer(1);

        System.out.println("bounded remaining="
                + bounded.remainingCapacity());
        System.out.println("limitedLinked remaining="
                + limitedLinked.remainingCapacity());
        System.out.println("unbounded configured remaining="
                + practicallyUnbounded.remainingCapacity());
    }
}
```

Lưu thành `QueueCapacityDemo.java`, biên dịch và chạy:

```text
javac QueueCapacityDemo.java
java QueueCapacityDemo
```

Đầu ra:

```text
true
true
false
take=10
true
bounded remaining=0
limitedLinked remaining=99
unbounded configured remaining=2147483646
```

Giá trị capacity còn lại của queue cuối phụ thuộc số phần tử đã đưa vào và giới hạn mặc định của implementation Java. Điểm cần hiểu là queue vẫn bị giới hạn bởi `Integer.MAX_VALUE` và heap; không nên dùng constructor không capacity như một cách thay thế cho quản lý tải.

### `put`, `offer` và `take`

Với `BlockingQueue`:

- `put(x)` chờ khi queue đầy cho đến khi có chỗ hoặc thread bị interrupt.
- `offer(x)` trả về `false` ngay nếu không thể thêm phần tử.
- `offer(x, timeout, unit)` chờ trong khoảng thời gian giới hạn rồi trả về kết quả.
- `take()` chờ khi queue rỗng cho đến khi có phần tử hoặc thread bị interrupt.
- `poll(timeout, unit)` chờ tối đa một khoảng thời gian để lấy phần tử.

Chọn API nào chính là chọn một phần của chính sách flow control. Nếu dùng `put`, hãy chắc rằng producer không block một worker cần thiết để consumer tiến triển.

## 12. Queue trong ThreadPoolExecutor

Hàng đợi cũng là một phần của scheduler cho thread pool. `ThreadPoolExecutor` thường xét theo thứ tự:

1. Nếu số worker hiện tại nhỏ hơn `corePoolSize`, cố gắng tạo worker mới.
2. Nếu đã đạt core size, thử đưa task vào work queue.
3. Nếu queue không nhận được task, cố gắng tạo worker đến `maximumPoolSize`.
4. Nếu không thể nhận task hoặc tạo worker, áp dụng rejection handler.

Điều này tạo khác biệt lớn giữa queue bounded và unbounded:

- Với **unbounded queue**, sau khi đạt core size, task thường tiếp tục được xếp hàng; pool ít có lý do tăng worker đến `maximumPoolSize`. Vì vậy `maximumPoolSize` thường không tạo tác dụng như mong đợi.
- Với **bounded queue**, khi queue đầy, pool có thể tạo thêm worker đến maximum size; nếu vẫn không nhận được task, rejection handler được gọi.

### Các rejection policy có sẵn

| Policy | Hành vi |
| --- | --- |
| `AbortPolicy` | Ném `RejectedExecutionException` |
| `CallerRunsPolicy` | Thread gọi `execute` tự chạy task nếu executor chưa shutdown |
| `DiscardPolicy` | Bỏ task mới bị từ chối |
| `DiscardOldestPolicy` | Bỏ task đầu queue rồi thử submit task mới |

Các policy bỏ task có thể làm mất dữ liệu. `CallerRunsPolicy` tạo dạng backpressure bằng cách buộc producer thực hiện công việc, nhưng có thể làm thread gọi bị chậm và cần lưu ý hành vi khi executor shutdown. `AbortPolicy` cho phép ứng dụng bắt lỗi và quyết định trả lỗi, retry hoặc ghi sang nơi khác.

### Ví dụ cấu hình bounded executor

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

public class BoundedExecutorDemo {
    public static void main(String[] args) {
        ThreadPoolExecutor executor = new ThreadPoolExecutor(
                4,                         // corePoolSize
                8,                         // maximumPoolSize
                30, TimeUnit.SECONDS,
                new ArrayBlockingQueue<>(200),
                new ThreadPoolExecutor.AbortPolicy()
        );

        try {
            for (int i = 0; i < 1_000; i++) {
                final int taskId = i;
                try {
                    executor.execute(() -> process(taskId));
                } catch (RejectedExecutionException rejected) {
                    // Ứng dụng phải quyết định: retry, trả lỗi,
                    // hoặc lưu công việc vào durable queue.
                    System.err.println("rejected task=" + taskId);
                }
            }
        } finally {
            executor.shutdown();
        }
    }

    private static void process(int taskId) {
        // Thay bằng công việc thực tế.
        System.out.println("processing=" + taskId);
    }
}
```

Ví dụ cho thấy queue có capacity 200 và pool có thể tăng từ 4 đến 8 worker trước khi từ chối task. Số task thực tế được chấp nhận tại một thời điểm còn phụ thuộc tốc độ worker hoàn tất; vì thế không nên kỳ vọng một con số reject cố định khi chạy.

Trong hệ thống xử lý dữ liệu, không nên chỉ log rồi bỏ task bị reject nếu dữ liệu bắt buộc phải được xử lý. Cần có hợp đồng với caller hoặc nguồn: giảm tốc, retry có backoff, lưu bền hoặc trả lỗi có thể phục hồi.

## 13. Deadlock và starvation khi queue đầy

Bounded queue có thể giúp giới hạn memory nhưng cũng có thể tạo deadlock nếu producer bị block trong khi consumer không có cơ hội chạy.

Ví dụ một thread pool chỉ có hai worker:

```text
Worker 1: producer -> put() vào queue đang đầy -> BLOCK
Worker 2: producer -> put() vào queue đang đầy -> BLOCK

Consumer task cũng đang chờ được chạy trong chính pool này.
Không còn worker rảnh để lấy phần tử khỏi queue.
```

Đây là tình huống nguy hiểm khi producer và consumer phụ thuộc vào cùng một pool nhỏ. Cách xử lý có thể gồm:

- Dùng executor riêng cho producer và consumer.
- Tránh blocking enqueue bên trong worker nếu consumer cần cùng pool.
- Dùng `offer` có timeout và xử lý kết quả thất bại.
- Dùng semaphore hoặc cơ chế demand để giới hạn công việc trước khi tạo task.
- Đảm bảo luôn có consumer đủ khả năng chạy để giải phóng queue.

**Starvation** cũng có thể xảy ra nếu một nguồn chiếm queue hoặc worker lâu hơn các nguồn khác. Queue FIFO chung không tự bảo đảm fairness giữa các tenant; có thể cần queue riêng, quota, weighted fair scheduling hoặc giới hạn theo nguồn.

## 14. Queue, ordering và head-of-line blocking

FIFO bảo toàn thứ tự enqueue trong phạm vi queue, nhưng cũng có thể tạo **head-of-line blocking**: một task đầu queue bị chậm hoặc không thể xử lý làm các task sau phải chờ, dù chúng có thể chạy độc lập.

Ví dụ:

```text
Queue: [Task A: cần API chậm] [Task B: tính toán nhanh] [Task C: tính toán nhanh]

Một consumer xử lý FIFO:
  A chờ lâu -> B và C cũng chờ
```

Giải pháp có thể là tách queue theo loại công việc, dùng worker pool riêng, cho phép scheduler chọn task đủ điều kiện hoặc phân vùng theo khóa. Nhưng nếu nghiệp vụ yêu cầu thứ tự FIFO, việc xử lý song song B/C có thể làm thay đổi thứ tự hoàn tất; cần xác định **thứ tự nhận**, **thứ tự thực thi** và **thứ tự phát kết quả** có phải cùng một bảo đảm hay không.

## 15. Queue trong pipeline phân tán và khả năng phục hồi

Queue trong RAM của một process thường không bền vững. Khi process chết, các phần tử chưa xử lý có thể mất. Với yêu cầu giữ dữ liệu qua restart, có thể cần durable queue hoặc message broker:

```mermaid
flowchart LR
    P["Producer"] --> B["Durable broker / log"]
    B --> C1["Consumer 1"]
    B --> C2["Consumer 2"]
    C1 --> A["Acknowledgement / offset"]
    C2 --> A
```

Durable queue giúp lưu backlog trên storage, hỗ trợ replay và tách producer/consumer qua ranh giới process hoặc máy. Tuy nhiên, nó vẫn có giới hạn: disk, retention, quota, network, tốc độ broker và dung lượng lưu trữ.

Các vấn đề cần định nghĩa:

- **Acknowledgement:** khi nào message được coi là đã xử lý?
- **Retry/redelivery:** consumer lỗi thì message có được phát lại không?
- **Duplicate:** xử lý lại có thể tạo tác dụng phụ trùng không?
- **Retention:** dữ liệu được giữ trong bao lâu?
- **Consumer lag:** backlog tính theo message hoặc offset tăng thế nào?
- **Ordering:** thứ tự được bảo đảm theo partition hay toàn topic?

Durable queue không tự bảo đảm exactly-once end-to-end. Nếu consumer thực hiện side effect rồi crash trước ACK, message có thể được phát lại. Sink cần idempotency key, transaction hoặc cơ chế đối soát nếu nghiệp vụ yêu cầu.

## 16. Quan sát và cảnh báo queue

Đừng chỉ quan sát số phần tử hiện tại. Cần xem cả xu hướng, tốc độ và thời gian chờ:

| Metric | Ý nghĩa |
| --- | --- |
| `queue_depth` | Số phần tử đang chờ |
| `queue_capacity` | Dung lượng tối đa nếu bounded |
| `queue_utilization` | Tỷ lệ dung lượng đã dùng |
| `enqueue_rate` | Tốc độ producer đưa dữ liệu vào |
| `dequeue_rate` | Tốc độ consumer lấy dữ liệu ra |
| `queue_wait_time` | Thời gian một phần tử nằm trong queue |
| `rejected_total` | Số task/message bị từ chối |
| `blocked_producer_time` | Thời gian producer bị block khi enqueue |
| `consumer_lag` | Độ trễ xử lý so với vị trí nguồn |
| `heap_used` / `allocation_rate` | Áp lực bộ nhớ do dữ liệu và object |

Một số tín hiệu cảnh báo:

- Queue utilization cao liên tục, không giảm sau burst.
- `enqueue_rate` cao hơn `dequeue_rate` trong thời gian dài.
- p95/p99 queue wait tăng vượt ngân sách latency.
- Rejection, timeout hoặc producer blocked tăng nhanh.
- Heap/GC tăng cùng lúc với queue depth.
- Một partition hoặc tenant có backlog cao bất thường so với các nhóm khác.

Nếu queue depth thấp nhưng latency vẫn cao, nguyên nhân có thể nằm trong thời gian xử lý consumer, network hoặc dịch vụ ngoài; không nên mặc định tăng capacity.

## 17. Bài tập áp dụng

### Bài 1 — Tính thời gian đầy queue

Nguồn phát 1.500 sự kiện/giây, consumer xử lý 1.100 sự kiện/giây. Queue bounded capacity 8.000, ban đầu rỗng. Nếu tốc độ không đổi, khoảng bao lâu queue đầy?

**Gợi ý:** backlog tăng \(1.500-1.100=400\) sự kiện/giây. Thời gian xấp xỉ \(8.000/400=20\) giây.

### Bài 2 — Ước lượng memory

Queue có 25.000 phần tử, mỗi phần tử giữ lại trung bình 12 KiB. Memory payload ước lượng khoảng bao nhiêu?

**Gợi ý:** \(25.000\times12\ \text{KiB}=300.000\ \text{KiB}\), xấp xỉ 293 MiB, chưa tính overhead và object graph.

### Bài 3 — Chọn chính sách overflow

Một pipeline xử lý telemetry; giá trị mới có thể thay thế giá trị cũ cho cùng sensor trong dashboard. Khi queue đầy, có nên luôn giữ tất cả phần tử không?

**Gợi ý:** Tùy hợp đồng. Nếu chỉ cần trạng thái mới nhất, coalesce theo sensor hoặc drop-oldest có thể phù hợp. Nếu dữ liệu phục vụ kiểm toán hoặc phân tích lịch sử, phải giữ đầy đủ bằng durable storage hoặc backpressure.

### Bài 4 — Executor không tăng worker

Một `ThreadPoolExecutor` có core size 4, maximum size 20 và unbounded queue. Vì sao số worker có thể vẫn quanh 4 khi task backlog lớn?

**Gợi ý:** Sau khi đạt core size, executor tiếp tục enqueue vì queue luôn nhận task; nó chỉ tạo worker vượt core khi không thể enqueue. Vì vậy maximum size thường không được sử dụng.

### Bài 5 — Queue rỗng nhưng pipeline chậm

Queue depth gần 0, nhưng p99 end-to-end latency cao. Nên kiểm tra gì?

**Gợi ý:** Thời gian xử lý consumer, I/O, lock, downstream service, scheduler wait, retry và network. Capacity lớn hơn không nhất thiết giúp cải thiện.

## 18. Checklist chọn và vận hành queue

Trước khi đưa queue vào pipeline, hãy xác định:

1. Producer và consumer có tốc độ bình thường, burst và giới hạn nào?
2. Queue cần hấp thụ burst trong bao lâu?
3. Ngân sách memory tổng cho tất cả queue là bao nhiêu?
4. Ngân sách queue wait/latency là bao nhiêu?
5. Queue bounded hay unbounded; capacity được cấu hình ở đâu?
6. Khi đầy, producer block, reject, drop, timeout hay spill?
7. Chính sách có làm mất dữ liệu hoặc đổi thứ tự không?
8. Producer và consumer có dùng chung executor không; có nguy cơ deadlock?
9. Cần fairness hoặc isolation giữa tenant/partition không?
10. Queue có cần bền vững qua restart không?
11. Retry, ACK, deduplication và idempotency được định nghĩa thế nào?
12. Metrics/cảnh báo nào phát hiện backlog tăng trước khi hết tài nguyên?

## 19. Tổng kết

**Bounded queue** giới hạn số phần tử đang chờ và buộc hệ thống có quyết định rõ khi đầy. **Unbounded queue** giúp producer ít phải chờ nhưng có thể chuyển overload thành backlog, latency, heap pressure và cuối cùng là cạn tài nguyên. Cả hai đều chỉ là cơ chế đệm; chúng không tự làm tăng năng lực xử lý lâu dài của consumer.

Hãy thiết kế capacity theo cả **tốc độ đến, tốc độ phục vụ, burst, ngân sách bộ nhớ và giới hạn latency**. Khi queue đầy, chọn rõ backpressure, block, reject, drop hoặc durable spill theo hợp đồng dữ liệu. Theo dõi queue depth cùng enqueue/dequeue rate, wait time, rejection và heap để nhận ra quá tải sớm.

Một pipeline dataflow ổn định không phải pipeline có queue thật lớn, mà là pipeline có **giới hạn tài nguyên rõ ràng và hành vi quá tải có thể dự đoán**.
