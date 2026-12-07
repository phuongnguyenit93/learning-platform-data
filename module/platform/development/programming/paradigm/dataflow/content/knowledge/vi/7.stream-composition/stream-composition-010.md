# Giới hạn bộ nhớ khi kết hợp các luồng không giới hạn

Một luồng dữ liệu có thể tiếp tục phát phần tử trong suốt vòng đời của hệ thống. Khi kết hợp nhiều luồng, các toán tử như `merge`, `zip`, `join`, `groupBy` hoặc `combineLatest` thường cần giữ một phần dữ liệu đang chờ. Nếu một nhánh phát nhanh hơn nhánh còn lại, hoặc downstream xử lý chậm hơn nguồn, phần dữ liệu chờ có thể tăng liên tục và cuối cùng làm cạn bộ nhớ.

**Luồng không giới hạn (unbounded stream)** nghĩa là nguồn không có điểm kết thúc hữu hạn được biết trước. Nó không có nghĩa hệ thống được phép giữ mọi phần tử trong RAM. Để vận hành lâu dài, pipeline phải đặt giới hạn cho hàng đợi, số tác vụ đang chạy, batch và trạng thái của các phép kết hợp.

Có một nguyên tắc quan trọng: nếu dữ liệu đến lâu dài nhanh hơn khả năng xử lý, hệ thống không thể đồng thời **giữ mọi phần tử**, **chỉ dùng bộ nhớ hữu hạn** và **không điều tiết hoặc lưu trữ ở nơi khác**. Phải chọn ít nhất một cơ chế: backpressure để giảm tốc nguồn, lưu trữ bền vững/spill-to-disk, tăng năng lực xử lý, hoặc một chính sách bỏ/giảm dữ liệu được nghiệp vụ cho phép.

Bài học thuộc chương **Kết hợp luồng** của module `DATAFLOW_PROGRAMMING`. Mục tiêu là thiết kế fan-in và pipeline nhiều nguồn sao cho bộ nhớ có giới hạn, độ trễ có thể dự đoán và ngữ nghĩa dữ liệu vẫn đúng.

## 1. Vì sao kết hợp luồng làm bộ nhớ tăng?

Xét hai nguồn sự kiện được ghép bằng `zip`: mỗi lần kết hợp cần một phần tử từ A và một phần tử từ B.

```mermaid
flowchart LR
    A["Nguồn A<br/>Nhanh"] --> QA["Buffer A"]
    B["Nguồn B<br/>Chậm"] --> QB["Buffer B"]
    QA --> Z["Zip"]
    QB --> Z
    Z --> O["Downstream"]
```

Nếu A phát 1.000 phần tử/giây nhưng B chỉ phát 100 phần tử/giây, `zip` chỉ tạo được khoảng 100 cặp/giây (giả sử mỗi cặp cần một phần tử từ mỗi nguồn). Phần tử dư của A phải chờ. Nếu không có backpressure hoặc giới hạn buffer, hàng đợi A tăng khoảng 900 phần tử/giây.

Với `merge`, mỗi phần tử từ bất kỳ nguồn nào có thể đi tiếp, nhưng nếu downstream xử lý chậm hơn tổng tốc độ phát, queue phía sau merge vẫn tăng.

Với `join` theo khóa, toán tử có thể phải giữ event từ A để đợi event tương ứng từ B. Nếu khóa không bao giờ xuất hiện ở phía còn lại, state chờ có thể tồn tại lâu dài. Với `groupBy`, số lượng khóa khác nhau cũng có thể tăng liên tục.

Điểm chung là **kết hợp luồng tạo ra trạng thái chờ**. Muốn giới hạn bộ nhớ, phải biết trạng thái ấy nằm ở đâu và có điều kiện giải phóng nào.

## 2. Xác định tốc độ đến và tốc độ phục vụ

Gọi:

- `λ` (lambda) là tốc độ phần tử đến, tính bằng phần tử/giây.
- `μ` (mu) là tốc độ xử lý, tính bằng phần tử/giây.
- `Q(t)` là số phần tử đang chờ tại thời điểm `t`.
- `C` là dung lượng tối đa của buffer tính bằng phần tử.

Trong mô hình đơn giản, khi nguồn liên tục nhanh hơn consumer:

```text
Tốc độ tăng backlog ≈ max(0, λ - μ)
```

Nếu `λ > μ` kéo dài, queue tăng cho tới khi đầy. Với queue rỗng ban đầu và tốc độ không đổi:

```text
Thời gian đến lúc đầy ≈ C / (λ - μ)
```

Ví dụ nguồn phát 1.200 event/giây, consumer xử lý 900 event/giây, queue có sức chứa 6.000 event:

```text
Backlog tăng = 1.200 - 900 = 300 event/giây
Thời gian đầy ≈ 6.000 / 300 = 20 giây
```

Đây là ước lượng để lập kế hoạch, không phải cam kết thời gian thực. Trong thực tế, tốc độ biến động, queue có thể đã chứa dữ liệu, mỗi event có kích thước khác nhau và consumer có thể xử lý theo batch.

### Không chỉ đếm phần tử

Queue 1.000 phần tử có thể chiếm vài trăm KB hoặc hàng trăm MB tùy payload và object graph. Vì thế cần giới hạn cả **số phần tử** lẫn **số byte** nếu kích thước dữ liệu biến động.

Một ước lượng bộ nhớ:

```text
M_total ≈ Σ [capacity_i × (payloadSize_i + objectOverhead_i)]
          + stateBytes
          + inFlightBytes
          + batchBytes
          + runtimeHeadroom
```

Ví dụ 4 queue, mỗi queue tối đa 2.000 record, mỗi record trung bình 1,5 KiB chưa tính overhead:

```text
4 × 2.000 × 1,5 KiB = 12.000 KiB ≈ 11,72 MiB payload
```

Con số thực tế cao hơn vì queue node, object header, tham chiếu, metadata, buffer mạng, bản sao khi serialize và dữ liệu đang được worker xử lý. Nên dùng kích thước P95/P99 hoặc giới hạn byte tối đa, không chỉ dùng kích thước trung bình của một event nhỏ.

## 3. Phân biệt các toán tử kết hợp và trạng thái chúng giữ

Không phải mọi phép kết hợp đều có cùng dạng buffer.

| Toán tử | Ngữ nghĩa | Dữ liệu có thể phải giữ | Nguy cơ bộ nhớ |
|---|---|---|---|
| **Merge** | Phát phần tử từ bất kỳ nguồn nào | Queue đầu vào hoặc queue chung khi downstream chậm | Tổng tốc độ đầu vào vượt tốc độ tiêu thụ |
| **Zip** | Ghép phần tử theo vị trí, mỗi nguồn một phần tử | Phần tử của nhánh nhanh đang đợi nhánh chậm | Một nhánh nhanh tích lũy backlog |
| **Join theo khóa** | Ghép các event có cùng key | Event chưa tìm thấy đối tác | Key không khớp hoặc đến rất muộn |
| **Window aggregate** | Gom event theo cửa sổ thời gian/khóa | State và kết quả trung gian của window | Cardinality cao, window không đóng |
| **GroupBy** | Tách luồng theo khóa | State/queue cho từng nhóm | Số nhóm tăng không giới hạn |
| **CombineLatest** | Khi một nguồn phát, kết hợp với giá trị mới nhất của các nguồn khác | Thường giữ giá trị mới nhất của mỗi nguồn | Ít state hơn nếu chỉ giữ latest; không giữ toàn bộ lịch sử |

### 3.1. Merge: tổng tốc độ đầu vào

```mermaid
flowchart LR
    A["Stream A"] --> M["Merge"]
    B["Stream B"] --> M
    C["Stream C"] --> M
    M --> Q["Bounded queue"]
    Q --> O["Consumer"]
```

Nếu A, B và C lần lượt phát 300, 400 và 500 event/giây, tốc độ vào merge trung bình là 1.200 event/giây. Nếu consumer chỉ xử lý 1.000 event/giây, backlog tăng khoảng 200 event/giây nếu không có điều tiết.

Một queue chung có thể khiến nguồn phát nhanh chiếm phần lớn chỗ trống. Khi cần bảo đảm công bằng, có thể dùng queue riêng theo nguồn, scheduler round-robin hoặc quota theo nguồn. Cần định nghĩa rõ thứ tự toàn cục có được bảo đảm hay không; merge thường không tự tạo ra thứ tự toàn cục ổn định giữa các nguồn độc lập.

### 3.2. Zip: nhánh nhanh phải chờ nhánh chậm

```mermaid
flowchart LR
    A["A: 800/s"] --> QA["A buffer"]
    B["B: 200/s"] --> QB["B buffer"]
    QA --> Z["Zip: tối đa 200 cặp/s"]
    QB --> Z
```

Nếu mỗi cặp cần một event A và một event B, tốc độ ghép không thể vượt tốc độ của nhánh chậm (trong ví dụ là 200 cặp/giây). A có thể tạo dư 600 event/giây. Những event này phải được giữ, nguồn A phải bị giảm tốc, hoặc ứng dụng phải chấp nhận một chính sách khác như lấy mẫu hay chỉ giữ giá trị mới nhất.

Không được âm thầm thay `zip` bằng `combineLatest`: `zip` giữ quan hệ theo vị trí, còn `combineLatest` dùng giá trị mới nhất và có thể bỏ qua nhiều giá trị trung gian về mặt kết quả quan sát.

### 3.3. Join theo khóa: state chờ đối tác

```mermaid
flowchart LR
    A["Stream A"] --> SA["State theo key"]
    B["Stream B"] --> SA
    SA --> J["Join khi có đủ cặp"]
    J --> O["Output"]
    SA --> E["Expire / late policy"]
```

Nếu A gửi `orderId=42` nhưng B không bao giờ gửi thanh toán cho đơn 42, state của A có thể không được giải phóng nếu không có timeout, watermark hoặc chính sách hết hạn. Cần xác định thời gian tối đa chờ đối tác, cách xử lý event đến muộn và nơi chuyển các event không ghép được.

### 3.4. GroupBy và cardinality

`groupBy(customerId)` có thể tạo một nhóm cho mỗi khách hàng. Nếu luồng chứa hàng triệu ID duy nhất và state mỗi nhóm không được dọn, bộ nhớ tăng theo số lượng nhóm. Cần giới hạn số nhóm hoạt động, TTL, idle eviction, partition và chính sách khi vượt ngưỡng.

## 4. Đặt ngân sách bộ nhớ cho toàn pipeline

Không nên chỉ đặt capacity ở queue ngay sau merge. Các vị trí khác cũng có thể giữ dữ liệu:

- Buffer của từng nguồn trước khi merge.
- Queue sau toán tử zip/join.
- Các task bất đồng bộ đang chờ hoàn tất.
- Batch đang gom và batch đang gửi.
- State theo key/window/session.
- Buffer của serializer, socket, broker client.
- Retry queue, dead-letter queue và dữ liệu đang chờ commit.

Hãy lập ngân sách theo từng thành phần:

| Thành phần | Giới hạn cần đặt |
|---|---|
| Queue mỗi nguồn | Max item và/hoặc max bytes |
| Queue sau merge | Capacity, fairness, overflow behavior |
| Zip buffer | Max outstanding per input |
| Join state | Max keys, TTL, allowed lateness, max bytes |
| GroupBy | Max active groups và idle eviction |
| Batch | Max records, max bytes, max wait time |
| Async tasks | Max concurrency và max pending tasks |
| Retry | Số lần retry, thời hạn, queue capacity |
| Tổng runtime | Heap/container limit và headroom |

Một cách thực tế là dành ngân sách cho state và queue, rồi để lại phần headroom cho heap fragmentation, GC, thread stack, direct buffers và các thư viện. Không nên sử dụng 100% giới hạn heap cho payload queue.

**Giới hạn tổng** quan trọng hơn giới hạn từng queue riêng lẻ. Nếu 20 queue đều có capacity 10.000, tổng số phần tử có thể lên đến 200.000 trước khi xét state và in-flight task.

## 5. Các chiến lược giữ bộ nhớ hữu hạn

### 5.1. Backpressure: làm chậm upstream

Backpressure truyền tín hiệu từ downstream về upstream để nguồn chỉ phát khi pipeline có khả năng tiếp nhận. Với Reactive Streams, subscriber gọi `request(n)` để cấp demand; publisher không được phát vượt lượng demand còn lại.

```mermaid
flowchart LR
    S["Source"] --> P["Parse"]
    P --> J["Join"]
    J --> W["Write"]
    W -.->|"Demand / capacity"| J
    J -.->|"Backpressure"| P
    P -.->|"Backpressure"| S
```

Dữ liệu đi xuôi từ nguồn đến sink; tín hiệu điều tiết lan ngược về nguồn. Backpressure chỉ hữu ích khi từng operator và nguồn thực sự tôn trọng tín hiệu. Nếu một node nhận event rồi đẩy vào queue không giới hạn, nó chỉ chuyển nơi xảy ra quá tải.

Trong Java `Flow`, `request(100)` cấp quyền nhận tối đa 100 phần tử của kiểu `T`. Nếu `T` là một batch, demand tính theo **batch**, không theo số record hoặc byte. Do đó vẫn cần giới hạn kích thước batch và dung lượng bộ nhớ.

### 5.2. Queue có giới hạn và chặn producer

Với queue hữu hạn, producer có thể phải chờ khi queue đầy. Điều này truyền áp lực ngược tự nhiên nếu producer có thể chặn an toàn.

Ví dụ Java:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;

public class BoundedQueueDemo {
    record Event(int id, boolean end) {
        static Event data(int id) {
            return new Event(id, false);
        }
        static Event stop() {
            return new Event(-1, true);
        }
    }

    public static void main(String[] args) throws InterruptedException {
        // Chỉ giữ tối đa 4 phần tử đang chờ trong queue.
        BlockingQueue<Event> queue = new ArrayBlockingQueue<>(4);

        Thread producer = new Thread(() -> {
            try {
                for (int i = 1; i <= 12; i++) {
                    queue.put(Event.data(i)); // Chặn khi queue đầy.
                    System.out.println("Đã gửi " + i);
                }
                queue.put(Event.stop());
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
            }
        });

        Thread consumer = new Thread(() -> {
            try {
                while (true) {
                    Event event = queue.take(); // Chặn khi queue rỗng.
                    if (event.end()) {
                        break;
                    }
                    System.out.println("Xử lý " + event.id());
                    Thread.sleep(150); // Giả lập consumer chậm.
                }
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
            }
        });

        producer.start();
        consumer.start();
        producer.join();
        consumer.join();
    }
}
```

Lưu thành `BoundedQueueDemo.java`, chạy `javac BoundedQueueDemo.java` rồi `java BoundedQueueDemo` (Java 17 trở lên). Producer và consumer chạy đồng thời; khi queue chứa đủ bốn event, `put()` phải đợi consumer lấy bớt phần tử. Bộ nhớ queue vì vậy không tăng vượt capacity bốn phần tử (chưa tính một phần tử producer đang giữ và một phần tử consumer đang xử lý).

**Giới hạn:** `put()` chỉ phù hợp trên thread có thể chặn. Không gọi thao tác blocking lâu trên event loop hoặc thread điều phối nhạy với latency. Trong hệ thống thật, cần xử lý timeout, interrupt, hủy pipeline và lỗi của một phía; nếu consumer chết mà producer vẫn chờ `put()`, ứng dụng có thể treo.

Nếu không muốn chặn vô thời hạn, dùng `offer(item, timeout, unit)` để chờ có thời hạn rồi áp dụng chính sách khi hết thời gian: retry có giới hạn, từ chối, spill hoặc báo lỗi.

### 5.3. Giới hạn số tác vụ đang chạy

Một lỗi thường gặp là tạo một `CompletableFuture` cho mỗi event đến nhưng không giới hạn số future đang chờ. Dù mỗi future nhỏ, hàng triệu future cùng closure, kết quả và queue executor vẫn chiếm nhiều bộ nhớ.

Cần giới hạn:

- Số task đang chạy (concurrency).
- Số task đang chờ (pending capacity).
- Số request đang in-flight tới dịch vụ ngoài.
- Thời gian chờ và cách hủy task.
- Kích thước dữ liệu được capture trong lambda/closure.

`Executors.newFixedThreadPool(n)` giới hạn số thread nhưng executor mặc định sử dụng queue chờ không giới hạn. Nếu producer gửi nhanh hơn worker xử lý, queue task vẫn có thể tăng không giới hạn. Có thể dùng `ThreadPoolExecutor` với bounded work queue và rejection policy rõ ràng.

### 5.4. Spill-to-disk hoặc broker bền vững

Khi không thể giảm tốc nguồn và không được mất dữ liệu, có thể lưu phần dư ra disk, log bền vững hoặc broker. Điều này chuyển một phần áp lực từ RAM sang storage, nhưng không xóa giới hạn: dung lượng disk, tốc độ ghi/đọc, retention và backlog vẫn phải được giám sát.

Cần quy định khi nào message được xóa khỏi storage (sau ack/commit), cách phục hồi sau crash, và cách ngăn consumer đọc lại gây side effect lặp.

### 5.5. Drop, sample hoặc latest-only

Với telemetry hoặc trạng thái giao diện, nghiệp vụ đôi khi chấp nhận bỏ dữ liệu cũ:

- **Drop newest:** bỏ phần tử mới đến khi buffer đầy.
- **Drop oldest:** bỏ phần tử cũ nhất để giữ dữ liệu mới.
- **Latest-only:** chỉ giữ giá trị mới nhất.
- **Sampling:** chỉ lấy một tỷ lệ hoặc theo chu kỳ.
- **Coalescing:** gộp nhiều cập nhật thành một trạng thái tổng hợp.

Các chính sách này thay đổi ngữ nghĩa luồng. Không dùng cho lệnh thanh toán, audit log hoặc sự kiện phải bảo toàn đầy đủ nếu chưa có cơ chế lưu bền vững khác.

## 6. Giới hạn state của window và join

Queue chỉ là một phần. Một phép join/window có thể giữ state ngay cả khi queue luôn nhỏ.

### Window theo event time

Giả sử gom sự kiện theo cửa sổ 5 phút và chấp nhận sự kiện muộn thêm 2 phút. State cho một cửa sổ chỉ có thể được dọn sau khi watermark vượt qua thời điểm kết thúc cộng allowed lateness (theo ngữ nghĩa engine). Nếu watermark không tiến triển vì một partition im lặng hoặc nguồn bị kẹt, state có thể tồn tại lâu hơn dự kiến.

Cần xác định:

- Kích thước window và slide.
- Allowed lateness.
- Watermark strategy và idle partition handling.
- State tối đa theo key/window.
- Chính sách late event sau khi state đã đóng.
- Checkpoint và cách khôi phục state.

### Join theo khóa

Nếu join giữ một phía để đợi đối tác, cần TTL hoặc window rõ. Chỉ đặt TTL mà không hiểu event-time có thể xóa event hợp lệ đến muộn. Ngược lại, giữ state vô hạn để không bỏ sót event sẽ làm bộ nhớ tăng mãi.

### Cardinality và hot key

Một luồng có thể chỉ 100 event/giây nhưng hàng triệu khóa khác nhau, khiến state lớn. Ngược lại, một khóa nóng có thể giữ quá nhiều event trong cùng partition. Nên theo dõi cả **số lượng key**, **state bytes**, **state theo partition** và phân bố kích thước mỗi key, không chỉ tổng throughput.

## 7. Công bằng và cô lập giữa các nguồn

Khi merge nhiều nguồn, một nguồn phát cực nhanh có thể chiếm hết capacity chung, khiến nguồn khác không có chỗ để gửi. Có thể dùng:

- Queue riêng mỗi nguồn với capacity riêng.
- Round-robin hoặc weighted fair scheduling.
- Quota theo tenant hoặc producer.
- Giới hạn tốc độ (rate limit) theo nguồn.
- Circuit breaker hoặc tạm ngưng một nguồn có lỗi.
- Ưu tiên có trọng số nếu nghiệp vụ quy định.

Một queue chung đơn giản hơn nhưng có thể tạo **head-of-line blocking**: một nhóm event lớn hoặc chậm làm các event khác chờ phía sau. Queue riêng tăng số thành phần cần quản lý, nhưng cho phép quan sát và điều tiết công bằng hơn.

Cần định nghĩa điều gì được bảo đảm: công bằng theo số event, byte, thời gian CPU hay mức ưu tiên nghiệp vụ. Một event 10 MB và một event 1 KB không có cùng chi phí dù đều được tính là một phần tử.

## 8. Batch cũng phải có giới hạn count, byte và thời gian

Batch giúp giảm overhead gọi I/O, nhưng nếu chỉ flush khi đủ N phần tử thì nguồn ít dữ liệu có thể chờ vô hạn. Một batcher thực tế thường flush theo điều kiện đầu tiên xảy ra:

```text
flush when:
  recordCount >= maxRecords
  OR payloadBytes >= maxBytes
  OR oldestRecordAge >= maxWait
  OR upstream completes
```

| Giới hạn | Tác dụng |
|---|---|
| `maxRecords` | Tránh batch chứa quá nhiều record |
| `maxBytes` | Tránh payload lớn dù số record ít |
| `maxWait` | Giới hạn thời gian chờ gom lô |
| `maxInFlightBatches` | Giới hạn số batch đang ghi |
| Flush on completion | Không bỏ lô cuối chưa đủ kích thước |

Nếu downstream chỉ xác nhận batch khi ghi thành công, batch đang gửi cũng chiếm bộ nhớ. Cần tính cả batch đang gom, batch đang chờ gửi và batch đang in-flight.

## 9. Khi nào chọn chính sách nào?

| Điều kiện nghiệp vụ | Chiến lược phù hợp | Điều phải chấp nhận/kiểm tra |
|---|---|---|
| Không được mất bất kỳ event nào; nguồn có thể giảm tốc | Backpressure + bounded queue | Nguồn phải tuân thủ tín hiệu và có timeout |
| Không được mất; nguồn không thể dừng | Durable broker/log hoặc spill-to-disk | Storage có capacity và retention hữu hạn |
| Dữ liệu chỉ phản ánh trạng thái mới nhất | Latest-only/coalescing | Mất các trạng thái trung gian |
| Telemetry chấp nhận mất mẫu | Sampling/drop có kiểm soát | Đo tỷ lệ bỏ và ảnh hưởng phân tích |
| Nhiều nguồn có tốc độ khác nhau | Per-source buffer + fair scheduling | Ngân sách bộ nhớ tổng |
| Join cần event đến muộn | Window + watermark + allowed lateness | State lớn hơn và kết quả có thể cập nhật muộn |
| Xử lý I/O bất đồng bộ | Bounded concurrency + bounded pending | Từ chối/chờ khi đạt ngưỡng |
| Một partition có key nóng | Repartition, quota hoặc xử lý theo shard | Có thể tốn network và ảnh hưởng ordering |

Không có một cấu hình buffer duy nhất giải quyết mọi bài toán. Chọn chính sách dựa trên **giá trị dữ liệu, khả năng phát lại, yêu cầu latency và khả năng điều tiết nguồn**.

## 10. Quan sát và cảnh báo trước khi hết bộ nhớ

Nên thu thập ít nhất:

- Queue depth theo số phần tử và số byte.
- Tuổi của phần tử cũ nhất trong queue.
- Tốc độ vào/ra từng nguồn và từng operator.
- Số batch/task đang gom, chờ và in-flight.
- State bytes, active keys, windows mở và số key hết hạn.
- Số lần producer bị block, request demand, rejection và dropped events.
- Retry count, dead-letter count, thời gian chờ và lỗi downstream.
- Heap usage, allocation rate, GC pause và direct buffer usage.

Một cảnh báo hữu ích thường dựa trên **xu hướng**: queue tăng liên tục trong vài phút, tuổi event cũ nhất vượt SLA hoặc state bytes tiến gần ngân sách. Chỉ cảnh báo khi heap đạt 95% có thể đã quá muộn để hệ thống điều tiết an toàn.

Khi queue đầy, cần có log/metric nêu rõ nguồn nào bị chặn hoặc phần tử nào bị từ chối. Tránh chỉ log từng event khi quá tải vì chính việc ghi log đồng bộ có thể làm hệ thống chậm thêm.

## 11. Bài tập vận dụng

Một pipeline nhận ba luồng:

- A phát 700 event/giây.
- B phát 400 event/giây.
- C phát 300 event/giây.
- Downstream sau `merge` xử lý 1.000 event/giây.
- Queue chung có capacity 6.000 event và ban đầu rỗng.

Giả sử tốc độ ổn định, không có backpressure và không mất dữ liệu.

**Câu hỏi:**

1. Tổng tốc độ đến merge là bao nhiêu?
2. Backlog tăng bao nhiêu event/giây?
3. Queue dự kiến đầy sau khoảng bao lâu?
4. Nếu mỗi event có payload 2 KiB, payload trong queue lúc đầy chiếm khoảng bao nhiêu?
5. Nếu yêu cầu không mất dữ liệu và nguồn có thể bị điều tiết, nên chọn chiến lược nào?
6. Nếu C là telemetry chỉ cần trạng thái mới nhất, có thể chọn chính sách gì và thay đổi ngữ nghĩa ra sao?

**Đáp án gợi ý:**

1. `700 + 400 + 300 = 1.400 event/giây`.
2. `1.400 - 1.000 = 400 event/giây`.
3. `6.000 / 400 = 15 giây`.
4. `6.000 × 2 KiB = 12.000 KiB ≈ 11,72 MiB` payload, chưa tính overhead.
5. Bounded queue kết hợp backpressure để giảm tốc upstream, kèm timeout và giới hạn in-flight.
6. Có thể dùng latest-only/coalescing hoặc sampling; chấp nhận bỏ các trạng thái trung gian thay vì bảo toàn mọi event.

### Ghi nhớ

**Luồng không giới hạn cần trạng thái và hàng đợi có giới hạn.** Hãy đặt ngân sách cho mọi điểm giữ dữ liệu, bao gồm merge/zip/join, window state, batch, task bất đồng bộ và buffer mạng. Nếu tốc độ đến vượt tốc độ xử lý, chọn rõ backpressure, durable spill, tăng năng lực hoặc chính sách mất dữ liệu được cho phép. Đo queue theo cả số phần tử, byte và tuổi dữ liệu để phát hiện quá tải trước khi bộ nhớ cạn.
