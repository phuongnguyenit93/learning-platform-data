# Nhánh chậm ảnh hưởng đến việc phát dữ liệu cho nhiều bên nhận

## 1. Bài toán nhiều bên nhận trong dataflow

Trong **DATAFLOW_PROGRAMMING**, một nguồn dữ liệu có thể phát cùng một sự kiện tới nhiều nút downstream. Ví dụ, một luồng đơn hàng được gửi đồng thời tới dịch vụ phân tích, dịch vụ thông báo và kho lưu trữ kiểm toán. Mỗi bên nhận có tốc độ xử lý, yêu cầu độ trễ và mức độ quan trọng khác nhau.

Vấn đề xuất hiện khi một nhánh xử lý chậm hơn các nhánh còn lại. Nếu hệ thống buộc mọi bên nhận phải tiến cùng tốc độ, nhánh chậm nhất sẽ giới hạn tốc độ phát chung. Nếu mỗi nhánh có buffer riêng, nhánh chậm có thể tích lũy backlog cho tới khi hết dung lượng. Nếu chọn drop hoặc coalesce để tránh backlog, một số bên nhận sẽ không thấy đầy đủ mọi sự kiện.

```mermaid
flowchart LR
    P["Publisher / nguồn"] --> F["Fan-out / multicast"]
    F --> Q1["Queue A"] --> A["Phân tích\nnhanh"]
    F --> Q2["Queue B"] --> B["Thông báo\ntrung bình"]
    F --> Q3["Queue C"] --> C["Audit\nchậm"]
```

Đây là bài toán **fan-out (phân phối một luồng tới nhiều bên nhận)** và **flow control (điều tiết luồng)**. Mỗi subscriber có thể có demand và tốc độ tiêu thụ riêng. Thiết kế phải quyết định cách một nhánh chậm tác động đến publisher và các nhánh còn lại.

Bài học thuộc chương **Điều tiết luồng** trong module **DATAFLOW_PROGRAMMING**. Sau bài này, bạn có thể:

- Phân biệt broadcast/multicast với queue chia tải giữa nhiều consumer.
- Giải thích head-of-line blocking và cách một subscriber chậm ảnh hưởng các subscriber khác.
- So sánh backpressure theo nhánh chậm nhất với buffer độc lập cho từng subscriber.
- Chọn chính sách khi một subscriber hết capacity: block, reject, drop, coalesce, disconnect hoặc lưu bền vững.
- Ước lượng thời gian buffer đầy và theo dõi độ trễ của từng nhánh.
- Thiết kế fan-out phù hợp với `CompletableFuture`, Reactive Streams và message broker.

## 2. Phân biệt broadcast với competing consumers

Hai kiểu phân phối thường bị nhầm lẫn:

| Kiểu | Cách giao dữ liệu | Mục đích |
|---|---|---|
| **Broadcast / multicast** | Mỗi sự kiện được gửi tới mọi subscriber đang đăng ký theo hợp đồng | Nhiều hệ thống cần cùng quan sát một sự kiện |
| **Competing consumers / work queue** | Mỗi sự kiện được một consumer trong nhóm lấy xử lý | Chia tải cho nhiều worker làm cùng một loại công việc |

Ví dụ, nếu ba consumer `analytics`, `notification`, `audit` đều cần nhận sự kiện `OrderCreated`, ta cần broadcast. Nếu ba worker cùng xử lý tác vụ gửi email và chỉ cần một worker gửi mỗi email, ta cần competing consumers.

```mermaid
flowchart TB
    subgraph Broadcast
        P1["Event"] --> F["Fan-out"]
        F --> A1["Analytics"]
        F --> N1["Notification"]
        F --> U1["Audit"]
    end
    subgraph WorkQueue
        P2["Task"] --> Q["Shared queue"]
        Q --> W1["Worker 1"]
        Q --> W2["Worker 2"]
        Q --> W3["Worker 3"]
    end
```

Trong broadcast, mỗi subscriber có tiến độ riêng. Trong work queue, consumer lấy task sẽ loại task đó khỏi queue chung, nên các consumer khác không nhận cùng task. Dùng một queue chung cho nhiều subscriber khi cần broadcast sẽ làm mất sự kiện đối với những subscriber không lấy được nó.

## 3. Nhánh chậm và head-of-line blocking

Giả sử publisher phát 1.000 sự kiện/giây tới ba subscriber:

| Subscriber | Khả năng xử lý | Vai trò |
|---|---:|---|
| `analytics` | 1.200 sự kiện/giây | Tổng hợp nhanh |
| `notification` | 800 sự kiện/giây | Gọi dịch vụ thông báo |
| `audit` | 250 sự kiện/giây | Ghi log và lưu trữ chậm |

Nếu fan-out đồng bộ gọi lần lượt `onNext` của từng subscriber trên cùng thread, một subscriber mất 40 ms xử lý có thể làm publisher chờ 40 ms trước khi chuyển sang bên nhận tiếp theo. Đây là **head-of-line blocking**: một phần tử hoặc một nhánh chậm chặn tiến độ của phần còn lại.

Ngay cả khi gọi từng subscriber tuần tự rất nhanh, nếu callback của subscriber thực hiện I/O đồng bộ hoặc xử lý nặng, thời gian phát cho tất cả nhánh có thể bị chi phối bởi nhánh chậm nhất.

### 3.1. Các kiểu ghép nối tiến độ

| Kiểu fan-out | Khi một subscriber chậm | Ảnh hưởng tới nhánh nhanh |
|---|---|---|
| **Synchronous sequential** | Lệnh phát chờ callback hiện tại kết thúc | Bị chậm trực tiếp; có head-of-line blocking |
| **Lockstep / slowest subscriber** | Publisher chỉ phát khi mọi subscriber còn đủ demand | Tốc độ chung bị giới hạn bởi subscriber chậm nhất |
| **Independent bounded buffers** | Mỗi subscriber có queue riêng | Nhánh nhanh tiếp tục tới khi queue nhánh chậm đầy |
| **Independent durable offsets** | Mỗi subscriber đọc log theo offset riêng | Nhánh nhanh độc lập; nhánh chậm tăng lag trên log |
| **Drop/coalesce per subscriber** | Nhánh chậm bỏ hoặc gộp dữ liệu theo chính sách | Nhánh nhanh không phải chờ, nhưng nhánh chậm mất một phần dữ liệu |

Không có một kiểu fan-out tối ưu cho mọi bài toán. Nếu tất cả subscriber phải nhận mọi sự kiện và không được mất dữ liệu, hệ thống phải có khả năng lưu backlog hoặc làm chậm nguồn. Nếu nguồn không thể bị làm chậm và bộ nhớ hữu hạn, phải có giới hạn retention, spill hoặc chính sách mất dữ liệu được chấp nhận.

## 4. Backpressure theo nhánh chậm nhất

Một chiến lược multicast là **ghép demand của các subscriber**. Publisher chỉ phát phần tử tiếp theo khi các subscriber bắt buộc đều có demand hoặc buffer còn chỗ theo hợp đồng. Với chiến lược lockstep đơn giản, tốc độ phát tối đa bị giới hạn bởi subscriber chậm nhất:

\[
\lambda_{publish}\le\min(\mu_1,\mu_2,\ldots,\mu_n),
\]

trong đó \(\mu_i\) là tốc độ tiêu thụ mà subscriber `i` có thể duy trì.

Với ví dụ ở trên, `audit` chỉ xử lý 250 sự kiện/giây, nên publisher phải giảm tốc độ về tối đa khoảng 250 sự kiện/giây nếu mọi bên nhận đều phải theo kịp và không có buffer backlog.

### 4.1. Ưu điểm và nhược điểm

**Ưu điểm:**

- Không cần giữ backlog riêng quá lớn cho từng subscriber.
- Giữ được thứ tự và đảm bảo mọi subscriber theo kịp cùng một dòng sự kiện.
- Tạo tín hiệu quá tải rõ ràng ngược về upstream.

**Nhược điểm:**

- Một subscriber chậm làm giảm throughput của toàn bộ nhóm.
- Nhánh nhanh có thể bị nhàn rỗi dù còn khả năng xử lý.
- Nếu subscriber chậm chờ một tác vụ upstream đang bị chính backpressure chặn, có thể tạo vòng chờ.
- Không phù hợp nếu các subscriber có SLA và khả năng phục vụ rất khác nhau.

Chiến lược này phù hợp khi tất cả subscriber là thành phần bắt buộc của một giao dịch hoặc cần quan sát cùng một tiến độ, ví dụ một pipeline cần xác nhận cả ba bản sao trước khi công bố sự kiện hoàn tất.

## 5. Buffer riêng cho từng subscriber

Một cách khác là cấp **queue riêng cho mỗi subscriber**. Publisher phát bản sao hoặc tham chiếu bất biến của sự kiện vào từng queue; mỗi subscriber tiêu thụ theo tốc độ riêng.

```mermaid
flowchart LR
    P["Publisher"] --> F["Fan-out"]
    F --> Q1["Queue A\ncapacity 100"] --> A["Subscriber A"]
    F --> Q2["Queue B\ncapacity 500"] --> B["Subscriber B"]
    F --> Q3["Queue C\ncapacity 1.000"] --> C["Subscriber C"]
```

Trong thiết kế này, subscriber nhanh có thể tiếp tục xử lý mà không cần chờ subscriber chậm, miễn là queue của nhánh chậm chưa đầy và chính sách publish cho phép. Tuy nhiên, mỗi queue có giới hạn; nếu tốc độ đến duy trì cao hơn tốc độ tiêu thụ, queue cuối cùng vẫn đầy.

### 5.1. Tính thời gian queue đầy

Với queue của subscriber `i`:

- \(K_i\): capacity tính theo token;
- \(B_i(0)\): số token đang chờ ban đầu;
- \(\lambda\): tốc độ publisher gửi tới subscriber;
- \(\mu_i\): tốc độ subscriber tiêu thụ.

Nếu \(\lambda>\mu_i\) và hai tốc độ gần như ổn định, thời gian xấp xỉ tới khi queue đầy là:

\[
t_{full,i}\approx\frac{K_i-B_i(0)}{\lambda-\mu_i}.
\]

Ví dụ publisher phát 1.000 sự kiện/giây, `audit` tiêu thụ 250 sự kiện/giây, queue capacity 5.000 và ban đầu rỗng:

\[
t_{full}\approx\frac{5.000}{1.000-250}=6,67\text{ giây}.
\]

Queue riêng giúp nhánh nhanh không bị chậm ngay lập tức, nhưng chỉ hấp thụ được chênh lệch tốc độ trong khoảng thời gian hữu hạn. Sau khoảng 6,67 giây, publisher phải áp dụng chính sách overflow cho `audit` hoặc điều tiết nguồn.

### 5.2. Bộ nhớ tổng

Nếu mỗi subscriber có buffer riêng, tổng số token có thể được giữ là:

\[
B_{total}=\sum_{i=1}^{n}B_i.
\]

Nếu mỗi token có kích thước trung bình \(S\) byte, bộ nhớ payload xấp xỉ:

\[
M\approx S\sum_i K_i+M_{metadata}+M_{overhead}.
\]

Một sự kiện được copy toàn bộ cho mỗi subscriber có thể nhân chi phí payload theo số nhánh. Dùng object immutable hoặc payload tham chiếu có thể giảm bản sao, nhưng cần quản lý vòng đời tham chiếu: không được tái sử dụng hoặc sửa object khi subscriber khác vẫn đang đọc.

## 6. Các chính sách khi một nhánh hết capacity

Khi queue của một subscriber đầy, hệ thống phải chọn hành vi cụ thể. Chính sách có thể khác nhau giữa các nhánh.

| Chính sách | Hành vi | Phù hợp khi | Hệ quả |
|---|---|---|---|
| **Block publisher** | Chờ tới khi subscriber có chỗ | Mọi sự kiện bắt buộc được giao | Có thể làm chậm tất cả subscriber |
| **Propagate backpressure** | Giảm hoặc dừng demand upstream | Nguồn có thể điều tiết | Nhánh chậm tác động ngược tới toàn pipeline |
| **Reject publish** | Báo không thể nhận sự kiện | Caller có thể retry hoặc trả lỗi | Cần xử lý rejection, không được bỏ qua |
| **Drop newest** | Bỏ sự kiện mới tới nhánh đầy | Dữ liệu mới không bắt buộc đầy đủ | Nhánh mất các cập nhật mới nhất |
| **Drop oldest** | Bỏ sự kiện cũ nhất đang chờ | Ưu tiên dữ liệu mới hơn lịch sử | Có thể mất chuỗi sự kiện cần audit |
| **Latest / coalesce** | Chỉ giữ trạng thái mới nhất hoặc gộp theo key | Telemetry trạng thái, cache invalidation | Không còn giữ mọi sự kiện trung gian |
| **Sample** | Chỉ chuyển một tỷ lệ sự kiện | Phân tích thống kê có thể lấy mẫu | Mất dữ liệu chi tiết, cần công bố sampling rate |
| **Disconnect subscriber** | Tách nhánh chậm khỏi publisher | Subscriber không đáp ứng SLA | Subscriber phải reconnect/replay nếu cần |
| **Spill / durable log** | Ghi backlog ra đĩa hoặc broker | Cần giữ mọi sự kiện trong thời gian dài | Tăng I/O, retention và vận hành |

Không nên áp dụng một chính sách chung cho mọi nhánh. Ví dụ, nhánh audit thường cần bảo toàn sự kiện; nhánh dashboard có thể chỉ cần trạng thái mới nhất; nhánh metrics có thể chấp nhận sampling. Hợp đồng của từng subscriber phải nêu rõ điều gì được phép mất, gộp hoặc phát lại.

### 6.1. Drop newest và drop oldest khác nhau

Giả sử queue đã chứa `[E1, E2, E3]` và sự kiện mới `E4` đến:

| Chính sách | Queue sau xử lý | Sự kiện bị bỏ |
|---|---|---|
| Drop newest | `[E1, E2, E3]` | `E4` |
| Drop oldest | `[E2, E3, E4]` | `E1` |
| Keep latest | `[E4]` (với buffer một slot) | `E1`, `E2`, `E3` |

Drop newest giữ lịch sử cũ; drop oldest ưu tiên dữ liệu mới; keep latest coi sự kiện như cập nhật trạng thái. Chúng không thể thay thế nhau nếu consumer cần xử lý mọi chuyển trạng thái theo đúng thứ tự.

## 7. Cô lập nhánh và bulkhead

**Bulkhead** chia tài nguyên thành các vùng độc lập để một nhánh chậm hoặc lỗi không chiếm hết tài nguyên của nhánh khác. Với fan-out, có thể cô lập theo subscriber bằng:

- queue riêng và capacity riêng;
- executor hoặc worker pool riêng;
- giới hạn concurrency riêng;
- timeout và circuit breaker riêng;
- quota bộ nhớ, số kết nối và retry riêng.

```mermaid
flowchart TB
    P["Publisher"] --> F["Fan-out"]
    F --> QA["Queue A"] --> EA["Executor A"] --> A["Analytics"]
    F --> QB["Queue B"] --> EB["Executor B"] --> B["Notifications"]
    F --> QC["Queue C"] --> EC["Executor C"] --> C["Audit"]
```

Nếu `Audit` chậm, queue/executor của audit có thể đầy mà không chiếm worker của `Analytics`. Tuy nhiên, nếu publisher vẫn chờ ghi vào queue audit, toàn bộ lệnh publish vẫn có thể bị block. Muốn cô lập thật sự, phải xác định hành vi khi queue audit đầy: ghi bền vững, reject hoặc điều tiết theo chính sách; chỉ tạo executor riêng là chưa đủ.

### 7.1. Cô lập không đồng nghĩa không có giới hạn chung

Ba queue riêng vẫn dùng chung RAM, CPU, network và disk. Nếu tổng capacity quá lớn, nhiều subscriber cùng chậm có thể làm cạn tài nguyên toàn hệ thống. Cần có cả quota per-subscriber lẫn ngân sách tổng, ví dụ:

\[
\sum_i memory(queue_i)\le M_{fanout,budget}.
\]

Có thể cấp quota khác nhau theo mức độ quan trọng, nhưng phải chừa headroom cho metadata, in-flight task, serialization buffer và các thành phần khác.

## 8. Multicast trong Reactive Streams

Reactive Streams định nghĩa giao thức `Publisher`, `Subscriber`, `Subscription` và `Processor`. Mỗi subscriber nhận một `Subscription` và gửi demand bằng `request(n)`. Publisher phải tôn trọng demand của subscription tương ứng, không phát `onNext` vượt quá số phần tử được yêu cầu.

Với một publisher multicast, có nhiều subscription độc lập. Tuy nhiên, **Reactive Streams không bắt buộc mọi implementation multicast phải dùng cùng một chính sách buffer hoặc backpressure**. Publisher/Processor cụ thể phải quy định subscriber chậm được xử lý thế nào.

### 8.1. Lockstep demand

Một multicast processor có thể chỉ phát phần tử tiếp theo khi mọi subscriber còn đăng ký đều có demand. Cách này bảo toàn việc mọi subscriber nhận đủ sự kiện, nhưng subscriber có demand thấp nhất làm giảm tiến độ chung.

### 8.2. Per-subscriber buffering

Một implementation khác duy trì queue riêng cho từng subscriber. Subscriber nhanh nhận dữ liệu liên tục; subscriber chậm tích lũy queue. Khi queue đầy, implementation phải block upstream, báo lỗi, drop, disconnect hoặc dùng cơ chế lưu trữ khác. Nếu queue riêng bị giới hạn, đây là một lựa chọn flow-control quan trọng chứ không phải chi tiết nội bộ có thể bỏ qua.

### 8.3. Demand và concurrency là hai giới hạn khác nhau

`request(n)` giới hạn số phần tử publisher được phép phát theo subscription. Nó không tự quyết định có bao nhiêu callback đang chạy đồng thời. Nếu subscriber nhận 100 phần tử rồi chuyển từng phần tử thành một `CompletableFuture`, có thể tạo 100 tác vụ in-flight dù chỉ có vài worker. Cần giới hạn concurrency và số task pending ở ranh giới xử lý bất đồng bộ.

Ví dụ logic điều tiết riêng cho subscriber:

```text
onSubscribe(subscription):
    keep subscription
    request(initialDemand)

onNext(item):
    enqueue item if local capacity is available
    process item
    when processing completes:
        request(1) more item

if local capacity is full:
    stop requesting, or apply the declared overflow policy
```

Pseudocode trên minh họa demand theo khả năng xử lý. Một implementation thực tế phải xử lý đồng thời, lỗi, hủy subscription và đảm bảo không gọi `request` sau khi đã kết thúc theo hợp đồng.

## 9. Message broker và consumer lag

Với hệ thống phân tán, broker có thể lưu một log hoặc các queue bền vững để mỗi consumer tiến theo offset riêng. Consumer nhanh có thể đọc gần cuối log; consumer chậm có **consumer lag** lớn nhưng không nhất thiết làm chậm consumer nhanh.

```mermaid
flowchart LR
    P["Producer"] --> L["Durable event log"]
    L -->|"offset A"| A["Consumer A\nlag thấp"]
    L -->|"offset B"| B["Consumer B\nlag trung bình"]
    L -->|"offset C"| C["Consumer C\nlag cao"]
```

Mỗi consumer duy trì offset hoặc vị trí đọc riêng. Điều này tạo sự cô lập tiến độ tốt hơn queue trong RAM, nhưng không làm dung lượng lưu trữ vô hạn. Khi consumer chậm quá retention, dữ liệu cũ có thể bị xóa trước khi consumer đọc tới.

Các quyết định cần có:

- **Retention theo thời gian/dung lượng:** log giữ dữ liệu bao lâu hoặc tối đa bao nhiêu byte.
- **Offset commit:** commit khi đã xử lý thành công hay trước khi xử lý; lựa chọn ảnh hưởng nguy cơ mất/trùng dữ liệu.
- **Replay:** consumer có được đọc lại từ offset cũ hay không.
- **Consumer group:** các consumer trong cùng group thường chia partition để chia tải; các group khác nhau có thể nhận cùng log độc lập.
- **Lag alert:** cảnh báo khi offset chậm hoặc tuổi sự kiện vượt SLA.

Một consumer group có nhiều worker thường là **competing consumers theo partition**, không phải mỗi worker nhận toàn bộ sự kiện. Muốn analytics, audit và notification đều nhận mọi sự kiện, chúng thường cần các subscription/group độc lập theo mô hình broker.

## 10. Thứ tự, lỗi và vòng đời subscriber

Khi phân phối cho nhiều bên nhận, cần định nghĩa thứ tự theo phạm vi nào:

- FIFO toàn cục của publisher;
- FIFO riêng từng subscriber;
- FIFO theo key/partition;
- hay chỉ bảo đảm thứ tự trong từng batch.

Nếu mỗi subscriber có worker pool riêng, kết quả hoàn tất có thể khác thứ tự phát ban đầu. Nếu consumer cần thứ tự, phải xử lý tuần tự theo key, gắn sequence number hoặc reorder trước khi commit. Không nên giả định queue FIFO bảo đảm thứ tự hoàn tất khi nhiều worker cùng lấy task.

### 10.1. Subscriber lỗi

Một subscriber có thể lỗi do timeout, kết nối đứt, lỗi giải mã hoặc exception trong callback. Fan-out cần quy định:

- lỗi một subscriber có làm hỏng publish cho các subscriber khác không;
- có retry riêng nhánh hay không;
- retry có giữ thứ tự và có giới hạn không;
- subscriber được reconnect và replay từ đâu;
- khi nào subscriber bị xem là unhealthy và bị disconnect.

Không nên để exception từ callback của một subscriber vô tình thoát khỏi vòng lặp fan-out và khiến các subscriber sau không nhận được sự kiện, trừ khi hợp đồng yêu cầu publish phải atomic trên tất cả nhánh. Nếu cần atomic delivery, phải dùng cơ chế lưu trữ/giao dịch phù hợp; một vòng lặp gọi callback không tạo được tính nguyên tử.

### 10.2. Hủy và đăng ký lại

Khi subscriber hủy, hệ thống cần giải phóng queue, permit, timer và state riêng. Nếu subscriber đăng ký lại, cần xác định nó nhận từ sự kiện mới nhất, offset đã commit hay replay từ một điểm trước đó. Không được giữ queue của subscriber đã hủy vô thời hạn.

## 11. Ví dụ Java 17: buffer riêng cho từng bên nhận

Ví dụ sau minh họa fan-out với một queue hữu hạn cho mỗi subscriber. Mỗi nhánh có overflow policy riêng. `analytics` dùng `DROP_OLDEST` để ưu tiên dữ liệu mới; `audit` dùng `REJECT` để báo rõ khi không thể nhận thêm. Publisher vẫn thử giao sự kiện cho các nhánh khác và trả kết quả riêng từng nhánh.

```java
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.concurrent.atomic.LongAdder;

public class FanOutBufferDemo {
    record Event(long id, String type) {}

    enum OverflowPolicy { REJECT, DROP_NEWEST, DROP_OLDEST }

    enum OfferResult {
        ENQUEUED,
        DROPPED_NEWEST,
        ENQUEUED_AFTER_DROPPING_OLDEST,
        REJECTED
    }

    static final class SubscriberBuffer<T> {
        private final String name;
        private final ArrayBlockingQueue<T> queue;
        private final OverflowPolicy policy;
        private final LongAdder dropped = new LongAdder();

        SubscriberBuffer(String name, int capacity, OverflowPolicy policy) {
            this.name = name;
            this.queue = new ArrayBlockingQueue<>(capacity);
            this.policy = policy;
        }

        synchronized OfferResult offer(T item) {
            if (queue.offer(item)) {
                return OfferResult.ENQUEUED;
            }

            return switch (policy) {
                case REJECT -> OfferResult.REJECTED;
                case DROP_NEWEST -> {
                    dropped.increment();
                    yield OfferResult.DROPPED_NEWEST;
                }
                case DROP_OLDEST -> {
                    T removed = queue.poll();
                    if (removed == null) {
                        // Consumer vừa lấy phần tử; thử enqueue lại.
                        yield queue.offer(item)
                                ? OfferResult.ENQUEUED : OfferResult.REJECTED;
                    }
                    dropped.increment();
                    yield queue.offer(item)
                            ? OfferResult.ENQUEUED_AFTER_DROPPING_OLDEST
                            : OfferResult.REJECTED;
                }
            };
        }

        T poll() { return queue.poll(); }
        int depth() { return queue.size(); }
        long droppedCount() { return dropped.sum(); }
        String name() { return name; }
    }

    static final class FanOutHub<T> {
        private final CopyOnWriteArrayList<SubscriberBuffer<T>> subscribers =
                new CopyOnWriteArrayList<>();

        void add(SubscriberBuffer<T> subscriber) {
            subscribers.add(subscriber);
        }

        Map<String, OfferResult> publish(T item) {
            Map<String, OfferResult> results = new LinkedHashMap<>();
            for (SubscriberBuffer<T> subscriber : subscribers) {
                results.put(subscriber.name(), subscriber.offer(item));
            }
            return results;
        }
    }

    public static void main(String[] args) {
        FanOutHub<Event> hub = new FanOutHub<>();
        var analytics = new SubscriberBuffer<Event>(
                "analytics", 4, OverflowPolicy.DROP_OLDEST);
        var audit = new SubscriberBuffer<Event>(
                "audit", 2, OverflowPolicy.REJECT);

        hub.add(analytics);
        hub.add(audit);

        for (long id = 1; id <= 3; id++) {
            System.out.println(hub.publish(new Event(id, "OrderUpdated")));
        }

        System.out.println("analytics depth=" + analytics.depth());
        System.out.println("audit depth=" + audit.depth());
        System.out.println("audit next=" + audit.poll());
    }
}
```

Lưu thành `FanOutBufferDemo.java`, biên dịch và chạy bằng JDK 17 trở lên:

```bash
javac FanOutBufferDemo.java
java FanOutBufferDemo
```

Với ba sự kiện:

- `analytics` có capacity 4 nên nhận cả ba sự kiện.
- `audit` có capacity 2 nên hai sự kiện đầu được xếp hàng; sự kiện thứ ba bị từ chối cho riêng nhánh audit.
- Việc audit từ chối không ngăn `analytics` nhận sự kiện thứ ba.
- Nếu audit là nhánh bắt buộc, caller phải kiểm tra kết quả `REJECTED` và lưu lại sự kiện vào durable log hoặc báo publish thất bại. Không được bỏ qua kết quả trả về.

Ví dụ minh họa queue và policy, chưa phải một `Flow.Publisher` hoàn chỉnh: nó chưa quản lý subscription demand, worker, shutdown, replay hoặc giao dịch nguyên tử. `ArrayBlockingQueue` bảo vệ cấu trúc queue; phương thức `offer` được đồng bộ để nhiều producer không cùng thực hiện chuỗi drop-oldest trên cùng subscriber một cách chồng lấn. Consumer có thể gọi `poll()` từ worker riêng.

## 12. Kiểm thử fan-out khi có subscriber chậm

Nên kiểm tra các tình huống sau:

1. **Tất cả subscriber nhanh:** mọi nhánh nhận đủ sự kiện và thứ tự đúng theo hợp đồng.
2. **Một subscriber chậm:** queue nhánh đó tăng; các nhánh nhanh vẫn tiến triển nếu dùng buffer độc lập.
3. **Queue nhánh chậm đầy:** policy thực tế được áp dụng và metric tương ứng tăng.
4. **Subscriber bị treo callback:** publisher không bị block ngoài dự kiến; nếu callback chạy đồng bộ, test phải phát hiện head-of-line blocking.
5. **Subscriber bị lỗi:** lỗi được cô lập hoặc lan truyền đúng theo hợp đồng.
6. **Subscriber hủy:** queue, permit và state được giải phóng.
7. **Subscriber reconnect:** dữ liệu được replay hoặc bắt đầu từ offset đúng quy tắc.
8. **Burst:** buffer không vượt capacity và tổng memory vẫn trong ngân sách.
9. **Nhiều subscriber cùng chậm:** quota tổng không bị vượt dù từng queue chưa chạm giới hạn riêng.
10. **Thứ tự:** với nhiều worker, kiểm tra FIFO phát và thứ tự hoàn tất theo phạm vi đã cam kết.

Các metric quan trọng nên được gắn theo subscriber:

| Metric | Câu hỏi cần trả lời |
|---|---|
| `subscriber_queue_depth` | Nhánh nào đang tích lũy backlog? |
| `subscriber_oldest_event_age` | Dữ liệu cũ nhất đã chờ bao lâu? |
| `subscriber_delivery_rate` | Tốc độ tiêu thụ thực tế của nhánh? |
| `subscriber_demand` | Còn bao nhiêu demand chưa sử dụng? |
| `subscriber_drop_count` | Có bao nhiêu sự kiện bị drop/coalesce? |
| `subscriber_reject_count` | Có bao nhiêu lần nhánh không nhận được sự kiện? |
| `subscriber_lag` | Consumer đang chậm bao xa so với publisher/log? |
| `fanout_publish_latency` | Thời gian phát một sự kiện tới các nhánh là bao lâu? |

Không chỉ quan sát tổng queue depth. Một nhánh audit có thể đang lag lớn trong khi tổng queue vẫn nhỏ do các nhánh khác rỗng. Cần alert theo từng subscriber và theo SLA riêng.

## 13. Quy trình chọn chiến lược fan-out

Trước khi chọn cơ chế, hãy trả lời các câu hỏi:

1. **Mọi bên nhận có bắt buộc nhận mọi sự kiện không?** Nếu có, drop/coalesce không phù hợp.
2. **Nguồn có thể bị làm chậm không?** Nếu có, backpressure có thể truyền ngược; nếu không, cần buffer bền vững hoặc chính sách overflow.
3. **Nhánh có SLA khác nhau không?** Nếu khác, queue/executor riêng thường giúp cô lập.
4. **Backlog tối đa có thể ước lượng không?** Dựa trên tốc độ đến, tốc độ xử lý, burst, kích thước payload và thời gian mất kết nối.
5. **Subscriber có cần replay không?** Nếu có, dùng durable log/offset thay vì chỉ queue trong RAM.
6. **Thứ tự cần bảo đảm ở phạm vi nào?** Toàn cục, theo subscriber hay theo key.
7. **Khi subscriber chậm quá lâu thì sao?** Chờ, reject, disconnect, spill hoặc đánh dấu unhealthy.

Một số gợi ý:

| Bài toán | Chiến lược thường phù hợp |
|---|---|
| Nhiều nhánh bắt buộc cùng hoàn tất trước khi commit | Backpressure/lockstep hoặc durable fan-out có xác nhận từng nhánh |
| Dashboard cần trạng thái mới nhất | Per-subscriber latest/coalesce |
| Audit cần mọi sự kiện và có thể replay | Durable log, offset riêng, retention đủ dài |
| Analytics có thể xử lý trễ | Queue/broker riêng, lag monitoring và replay |
| Notification gọi API bên ngoài chậm | Bulkhead, concurrency limit, bounded queue và retry có giới hạn |
| Telemetry tốc độ cao không thể làm chậm nguồn | Sampling/coalescing hoặc lưu bền vững theo ngân sách |

Không có cách nào vừa bảo đảm mọi subscriber nhận đủ mọi sự kiện, vừa giữ bộ nhớ hữu hạn, vừa không bao giờ làm chậm nguồn, vừa không từ chối hay loại dữ liệu khi một subscriber có thể ngừng vô thời hạn. Ít nhất một trong các điều kiện đó phải được nới lỏng hoặc thay bằng lưu trữ bền vững có retention hữu hạn.

## 14. Bài tập tự thực hành

**Bài 1 — Tính thời gian đầy queue.** Publisher phát 2.000 sự kiện/giây. Subscriber A xử lý 2.500/giây, B xử lý 1.500/giây, C xử lý 500/giây. Mỗi subscriber có queue riêng capacity 6.000, ban đầu rỗng. Nếu không có backpressure, nhánh nào đầy trước và sau bao lâu?

**Bài 2 — Chọn lockstep hay independent buffer.** Ba subscriber lần lượt là audit bắt buộc, dashboard trạng thái mới nhất và analytics có thể replay. Hãy chọn chiến lược riêng cho từng nhánh và giải thích vì sao một policy chung không phù hợp.

**Bài 3 — Broadcast hay competing consumers?** Có ba worker gửi email và ba hệ thống analytics, audit, notification đều cần nhận sự kiện `OrderCreated`. Hãy phân loại hai nhóm và giải thích vì sao dùng một queue chung cho cả sáu consumer sẽ sai mục tiêu.

**Bài 4 — Head-of-line blocking.** Publisher gọi `onNext` tuần tự. Subscriber A mất 2 ms, B mất 100 ms và C mất 3 ms. Nếu mỗi lần phát phải đợi callback kết thúc, thời gian tối thiểu cho một vòng phát là bao nhiêu? Cách cô lập nào giảm ảnh hưởng trực tiếp của B?

**Bài 5 — Demand và buffer.** Một multicast publisher chỉ phát khi cả ba subscriber có demand. Demand hiện tại lần lượt là 10, 3 và 0. Publisher có thể phát bao nhiêu phần tử theo lockstep trước khi cần thêm demand? Điều gì xảy ra với hai subscriber còn lại?

**Bài 6 — Overflow policy.** Queue đã chứa `[E1,E2,E3]`, sự kiện `E4` đến. Hãy mô tả kết quả của drop-newest, drop-oldest và keep-latest. Với audit cần lưu mọi sự kiện, policy nào không phù hợp?

### Gợi ý đáp án

- **Bài 1:** A không tích lũy vì tiêu thụ nhanh hơn tốc độ đến. B tăng `2.000-1.500=500` sự kiện/giây, đầy sau `6.000/500=12 giây`. C tăng `2.000-500=1.500` sự kiện/giây, đầy sau `6.000/1.500=4 giây`; C đầy trước.
- **Bài 2:** Audit nên dùng durable log hoặc backpressure/reject có xác nhận, không drop. Dashboard có thể dùng latest/coalesce vì chỉ cần trạng thái hiện tại. Analytics có thể dùng queue/log riêng với offset và replay; một consumer chậm không nên làm dashboard dừng.
- **Bài 3:** Ba worker gửi email là competing consumers, mỗi task chỉ cần một worker xử lý. Analytics, audit và notification là broadcast subscribers, mỗi hệ thống cần nhận cùng sự kiện. Một queue chung sẽ chia sự kiện cho sáu consumer thay vì gửi bản sao tới từng hệ thống.
- **Bài 4:** Một vòng phát tuần tự cần ít nhất `2+100+3=105 ms` nếu callback được gọi đồng bộ và không tính overhead. Queue/executor riêng cho mỗi subscriber giúp publisher enqueue nhanh, nhưng phải có overflow policy riêng cho B.
- **Bài 5:** Theo lockstep, demand nhỏ nhất là 0 nên publisher chưa được phát phần tử nào nếu cả ba subscriber đều bắt buộc. A và B không thể tiến thêm dù còn demand; C cần request hoặc bị loại khỏi nhóm theo chính sách.
- **Bài 6:** Drop-newest giữ `[E1,E2,E3]` và bỏ `E4`; drop-oldest tạo `[E2,E3,E4]`; keep-latest chỉ giữ `E4`. Với audit cần mọi sự kiện, cả ba policy đều không phù hợp nếu không có durable fallback.

## 15. Tổng kết

Khi một luồng được phân phối tới nhiều bên nhận, nhánh chậm có thể gây head-of-line blocking, giới hạn demand chung hoặc làm queue riêng của nhánh đó tăng tới capacity. **Backpressure lockstep** bảo toàn tiến độ chung nhưng throughput bị giới hạn bởi subscriber chậm nhất; **buffer độc lập** cô lập tốc độ nhưng cần chính sách overflow, giới hạn bộ nhớ và theo dõi lag cho từng nhánh.

Trong **DATAFLOW_PROGRAMMING**, hãy phân biệt broadcast với competing consumers, định nghĩa hợp đồng giao nhận riêng cho mỗi subscriber và chọn giữa block, reject, drop, coalesce, disconnect hoặc durable replay theo mức độ quan trọng của dữ liệu. Cô lập bằng queue/executor riêng cần đi cùng quota tổng và giám sát. Không có chiến lược nào vừa bảo toàn mọi sự kiện, vừa dùng bộ nhớ hữu hạn, vừa không điều tiết nguồn khi subscriber có thể chậm vô hạn; thiết kế phải thể hiện rõ sự đánh đổi đó.
