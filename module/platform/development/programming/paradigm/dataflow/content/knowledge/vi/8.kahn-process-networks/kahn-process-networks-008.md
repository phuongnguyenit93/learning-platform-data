# Ảnh hưởng của việc thay kênh không giới hạn bằng hàng đợi hữu hạn

## Mục tiêu bài học

**Kahn Process Networks (KPN)** mô hình hóa chương trình như các tiến trình chạy đồng thời, giao tiếp bằng những kênh FIFO có thứ tự. Trong mô hình KPN kinh điển, thao tác đọc sẽ chờ khi kênh chưa có token, còn thao tác ghi không bị chặn bởi dung lượng kênh vì kênh được giả định là **không giới hạn (unbounded)**.

Triển khai thật luôn phải quản lý bộ nhớ. Một lựa chọn phổ biến là thay kênh không giới hạn bằng **hàng đợi có dung lượng hữu hạn (bounded queue)**. Thay đổi này giúp giới hạn RAM và tạo áp lực ngược, nhưng cũng có thể thay đổi khả năng tiến triển của mạng: tiến trình có thể bị chặn khi ghi, xuất hiện deadlock hoặc giảm throughput.

Sau bài học, người học có thể:

- Mô tả ngữ nghĩa đọc/ghi của kênh FIFO trong KPN và vai trò của giả định unbounded.
- Phân biệt tác động của **ghi bị chặn**, **ghi bị từ chối**, **drop** và **ghi đè** khi hàng đợi đầy.
- Phân tích vì sao bounded queue có thể gây deadlock trong mạng có chu trình.
- Tính occupancy theo số token đã sinh/đã tiêu thụ và xác định dung lượng cần thiết cho một lịch đã biết.
- Hiểu quan hệ giữa bounded queue, backpressure, fairness, thread starvation và throughput.
- Chọn chính sách hàng đợi phù hợp, quan sát backlog và kiểm thử khả năng tiến triển.
- Hiện thực kênh hữu hạn bằng Java `BlockingQueue` và nhận diện khác biệt với ngữ nghĩa KPN lý thuyết.

## 1. KPN và ngữ nghĩa của kênh FIFO không giới hạn

Một mạng KPN gồm các **process** (tiến trình) và **channel** (kênh) nối đầu ra của process này tới đầu vào của process khác:

~~~mermaid
flowchart LR
    S["Process P1<br/>Source"] -->|"FIFO channel"| T["Process P2<br/>Transform"]
    T -->|"FIFO channel"| K["Process P3<br/>Sink"]
~~~

Một process KPN thường được mô hình hóa như một chương trình tuần tự, có thể đọc token từ các kênh đầu vào, tính toán và ghi token ra các kênh đầu ra. Các process khác nhau có thể thực thi đồng thời.

Hai thao tác kênh cơ bản:

- **Read:** lấy token đầu tiên của FIFO. Nếu kênh rỗng, process bị chặn cho tới khi có token.
- **Write:** thêm token vào cuối FIFO. Trong KPN kinh điển, thao tác này không chờ dung lượng vì kênh không giới hạn.

Ví dụ:

~~~text
P1: read input -> transform -> write output
P2: read output -> aggregate -> write result
~~~

P1 có thể ghi nhiều token liên tiếp vào kênh ngay cả khi P2 chưa đọc kịp. FIFO giữ nguyên thứ tự token; P2 lấy chúng theo thứ tự được ghi.

### Những giả định quan trọng

Ngữ nghĩa KPN kinh điển thường dựa trên các giả định:

1. Mỗi process có hành vi xác định (deterministic) đối với các chuỗi input giống nhau.
2. Giao tiếp giữa process diễn ra qua các kênh FIFO, không dùng trạng thái chia sẻ ngoài mô hình.
3. Read là blocking khi thiếu token.
4. Write không bị chặn do dung lượng kênh.
5. Mỗi kênh bảo toàn thứ tự token.

Với các giả định thích hợp, KPN có tính **determinacy**: thứ tự xen kẽ giữa các process có thể khác nhau, nhưng chuỗi token kết quả của mạng vẫn như nhau. Process nhanh hay chậm có thể làm thay đổi thời điểm token xuất hiện và mức tồn đọng trong kênh, nhưng không tùy tiện thay đổi giá trị/thứ tự token được xác định bởi chương trình.

> **Unbounded là giả định ngữ nghĩa, không phải yêu cầu máy tính có RAM vô hạn.** Nó có nghĩa thao tác write không bị từ chối hay chờ vì giới hạn capacity. Một runtime KPN thực tế vẫn phải tìm cách quản lý bộ nhớ, lưu trữ trung gian hoặc giới hạn miền ứng dụng.

## 2. Điều gì thay đổi khi dùng bounded queue?

Với hàng đợi hữu hạn có capacity `C`, số token đang nằm trong queue (occupancy) không được vượt quá `C`. Khi queue đầy, runtime phải có chính sách cụ thể.

| Hành vi khi đầy | Process ghi gặp gì? | Tác động tới dữ liệu và tiến triển |
|---|---|---|
| **Blocking write** | Chờ tới khi có chỗ trống | Giữ token và thứ tự, nhưng có thể chặn process và gây deadlock |
| **Reject/try-write** | Nhận kết quả “không ghi được” | Process phải retry, chờ, route lỗi hoặc xử lý theo policy |
| **Drop newest** | Token mới bị bỏ | Mất dữ liệu mới; chuỗi output khác KPN |
| **Drop oldest** | Token cũ bị loại để nhường chỗ | Mất dữ liệu chưa xử lý; có thể sai thứ tự nghiệp vụ |
| **Overwrite latest** | Giá trị cũ bị thay thế | Hợp với một số trạng thái “giá trị mới nhất”, không phù hợp mọi event stream |
| **Spill to disk/broker** | Dữ liệu chuyển sang vùng lưu trữ khác | Giảm áp lực RAM, nhưng thêm I/O, độ trễ và contract khôi phục |

**Bounded blocking queue** là cách gần với KPN nhất nếu muốn bảo toàn mọi token: khi đầy, producer chờ cho tới khi consumer đọc. Nhưng nó thêm một quan hệ phụ thuộc về tài nguyên: producer chỉ tiếp tục khi có slot trống. KPN unbounded không có quan hệ này.

### Hàng đợi hữu hạn làm thay đổi điều gì?

- **Giá trị token:** nếu chỉ block và không drop/overwrite, process vẫn có thể sinh cùng chuỗi token như KPN nếu cuối cùng chạy hoàn tất.
- **Thứ tự token:** FIFO vẫn giữ thứ tự trong một kênh; nhiều kênh không có thứ tự toàn cục tự động.
- **Thời điểm thực thi:** producer có thể bị dừng do queue đầy.
- **Khả năng tiến triển (liveness):** một mạng vốn có thể tiến triển với unbounded channel có thể deadlock khi các write bị chặn.
- **Throughput và latency:** tốc độ producer bị ghìm theo tốc độ consumer và kích thước buffer.
- **Tính xác định của kết quả:** nếu chỉ block, bảo toàn token và mạng hoàn tất, chuỗi dữ liệu có thể giữ nguyên; nhưng bounded queue có thể khiến một lịch bị kẹt. Nếu drop, overwrite, timeout hoặc nhánh xử lý phụ thuộc thời điểm thì kết quả có thể thay đổi.

Vì vậy, thay queue không giới hạn bằng queue hữu hạn **không chỉ là thay một cấu trúc lưu trữ**. Nó bổ sung một quy tắc điều phối mới vào mạng.

## 3. Occupancy và điều kiện dung lượng

Trên một kênh FIFO `e`, số token sau một chuỗi firing được tính bằng:

~~~text
occupancy_e(t)
  = initial_e
  + produced_e(0..t)
  - consumed_e(0..t)
~~~

Trong đó:

- `initial_e`: số token có sẵn trên kênh lúc bắt đầu.
- `produced_e(0..t)`: tổng token đã được ghi vào kênh tới thời điểm `t`.
- `consumed_e(0..t)`: tổng token đã được đọc khỏi kênh tới thời điểm `t`.

Với queue hữu hạn capacity `C`, mọi thời điểm phải thỏa:

\[
0 \leq occupancy_e(t) \leq C
\]

Nếu có lịch thực thi xác định, dung lượng tối thiểu cho kênh theo lịch đó là:

\[
C_{\min} = \max_t occupancy_e(t)
\]

Đây là **đỉnh occupancy của lịch cụ thể**. Nếu runtime được phép lập lịch khác, cần xét mọi lịch được cho phép hoặc ràng buộc scheduler để bảo đảm capacity.

### Ví dụ producer nhanh hơn consumer trong một khoảng

Giả sử ban đầu queue rỗng:

| Thời điểm | Sự kiện | Occupancy |
|---:|---|---:|
| 0 | Bắt đầu | 0 |
| 1 | Producer ghi A | 1 |
| 2 | Producer ghi B | 2 |
| 3 | Producer ghi C | 3 |
| 4 | Consumer đọc A | 2 |
| 5 | Producer ghi D | 3 |
| 6 | Consumer đọc B | 2 |

Lịch này cần ít nhất 3 slot nếu không muốn producer bị chặn ở bước ghi C. Với capacity 2, producer sẽ phải đợi consumer đọc một token trước khi tiếp tục.

### Cân bằng tốc độ dài hạn không đảm bảo buffer nhỏ

Giả sử producer sinh trung bình 100 token/giây và consumer xử lý trung bình 100 token/giây. Điều đó chỉ nói tốc độ trung bình có thể cân bằng; nếu producer phát burst 1.000 token trong một giây còn consumer xử lý đều, queue vẫn cần chỗ chứa burst hoặc phải backpressure producer.

Nếu tốc độ sinh dài hạn lớn hơn tốc độ tiêu thụ:

\[
\lambda_{\text{producer}} > \mu_{\text{consumer}}
\]

thì backlog sẽ tăng theo thời gian nếu không có throttling, dropping hoặc mở rộng năng lực consumer. **Không có một capacity hữu hạn cố định nào giải quyết được chênh lệch tốc độ kéo dài** mà vẫn giữ mọi token và không điều tiết nguồn.

## 4. Deadlock do bounded write trong mạng có chu trình

Đây là rủi ro quan trọng nhất khi thay đổi ngữ nghĩa KPN. Trong KPN unbounded, write không chờ queue rỗng hay đầy. Với bounded queue, process có thể bị chặn ở write trước khi thực hiện read tiếp theo.

### Ví dụ vòng hai process

Có hai process và hai kênh FIFO:

~~~mermaid
flowchart LR
    P1["P1"] -->|"q12"| P2["P2"]
    P2 -->|"q21"| P1
~~~

Chương trình của chúng:

~~~text
P1:
  write(q12, x)
  read(q21)
  repeat

P2:
  write(q21, y)
  read(q12)
  repeat
~~~

Giả sử ban đầu mỗi kênh có một token và capacity của mỗi kênh là 1:

~~~text
q12 = [initial-12]    capacity = 1
q21 = [initial-21]    capacity = 1
~~~

Với **bounded blocking queue**, cả hai process đều bắt đầu bằng write:

1. P1 muốn ghi `x` vào q12, nhưng q12 đã đầy nên P1 chờ.
2. P2 muốn ghi `y` vào q21, nhưng q21 đã đầy nên P2 chờ.
3. P1 chỉ đọc q21 sau khi write x hoàn tất; P2 chỉ đọc q12 sau khi write y hoàn tất.
4. Không process nào có thể đi tới read để giải phóng slot.

**Kết quả: deadlock.**

| Process | Đang chờ | Ai có thể giải phóng? |
|---|---|---|
| P1 | Slot trống trên q12 | P2 phải đọc q12 |
| P2 | Slot trống trên q21 | P1 phải đọc q21 |

Hai điều kiện chờ phụ thuộc vòng tròn. Không có lịch chạy nào giúp tiến triển khi cả hai process đều đã block tại write.

Trong **KPN unbounded**, P1 và P2 đều ghi thêm token được; sau đó chúng đọc token cũ trong kênh. Write không bị capacity cản, nên trạng thái deadlock nói trên không xuất hiện.

### Điều gì giúp vòng chạy được?

Có thể thay đổi một trong các điều kiện:

- Tăng capacity đủ để các write cần thiết hoàn tất trước khi process phải đọc.
- Đổi thứ tự thao tác để process đọc token trước khi ghi token mới, nếu điều đó giữ nguyên ngữ nghĩa ứng dụng.
- Thiết kế scheduler/handshake có hiểu biết về chu trình và slot.
- Dùng lưu trữ trung gian hoặc cơ chế write không chặn có contract xử lý rõ ràng.

Với ví dụ này, nếu capacity là 2 cho mỗi kênh, mỗi process có thể ghi thêm một token rồi thực hiện read. Nhưng **capacity 2 chỉ giải quyết đúng trạng thái và chuỗi thao tác đang xét**, không chứng minh mọi mạng KPN tùy ý đều an toàn với capacity 2.

### Initial token và queue capacity là hai khái niệm khác nhau

Initial token (token ban đầu) là dữ liệu đã có trên kênh trước khi process chạy; nó có thể khởi động vòng phản hồi. Capacity là giới hạn tổng số token mà kênh có thể giữ, bao gồm token ban đầu chưa được tiêu thụ.

Không nên nhầm “thêm initial token” với “tăng capacity”: thêm token ban đầu có thể giúp một process đọc được dữ liệu sớm, nhưng cũng có thể làm queue đầy ngay lúc khởi động và chặn write đầu tiên.

## 5. Blocking write và thread starvation

Trong runtime đa luồng, bounded queue còn tương tác với executor. Một process bị chặn khi ghi có thể chiếm một worker thread trong lúc chờ consumer.

Ví dụ nguy hiểm:

1. Một executor có 2 worker.
2. Hai task producer chạy trên cả hai worker.
3. Cả hai producer block ở `put()` vì queue đầy.
4. Task consumer nằm trong hàng đợi của cùng executor và không có worker rảnh để chạy.

Queue có thể được giải phóng nếu consumer chạy, nhưng consumer không được cấp thread. Đây là **thread starvation deadlock**, khác với deadlock do chu trình dữ liệu nhưng có thể gây hậu quả tương tự.

Các hướng thiết kế:

- Tách executor cho tác vụ blocking I/O/queue và tác vụ xử lý CPU.
- Giới hạn số producer đang chạy và bảo đảm consumer luôn có tài nguyên.
- Dùng async signal/credit thay vì giữ worker thread trong lúc chờ slot.
- Với Java hiện đại, virtual thread có thể giảm chi phí giữ thread khi blocking, nhưng **không giải quyết deadlock logic** khi mọi process đang chờ nhau.
- Theo dõi số worker active, queue executor, thời gian block và queue occupancy cùng nhau.

## 6. Bounded queue và backpressure

**Backpressure** là cơ chế truyền thông tin về khả năng nhận dữ liệu từ downstream về upstream để nguồn điều chỉnh lượng dữ liệu phát ra. Bounded queue tạo ra một điểm giới hạn vật lý; khi đầy, producer phải block, chờ credit hoặc áp dụng một chính sách khác.

~~~mermaid
flowchart LR
    P["Producer"] --> Q["Bounded FIFO<br/>capacity C"]
    Q --> C["Consumer"]
    C -.->|"demand / credit"| P
~~~

Ba khái niệm liên quan nhưng không đồng nhất:

- **Bounded queue:** giới hạn số phần tử hoặc byte có thể lưu.
- **Blocking write:** producer bị chặn khi queue đầy.
- **Backpressure:** một giao thức/cơ chế phối hợp tốc độ upstream và downstream; có thể dùng bounded queue, demand, credit hoặc tín hiệu điều khiển khác.

Một hàng đợi hữu hạn với `put()` có thể tạo backpressure ngầm bằng blocking. Nhưng nếu producer chạy trên thread không thể block, cần cơ chế async rõ ràng. Ngược lại, `request(n)` của Reactive Streams là demand theo số phần tử; nó không tự động đảm bảo mọi buffer nội bộ, retry queue và sink bên ngoài đều có giới hạn byte.

### Khi nào dùng policy nào?

| Chính sách | Phù hợp khi | Rủi ro |
|---|---|---|
| Block producer | Mọi token đều quan trọng và upstream có thể chờ | Deadlock/starvation, latency lan ngược |
| Demand/credit async | Muốn điều tiết mà không giữ thread block | Cần quản lý demand và hủy đúng cách |
| Drop newest | Dữ liệu mới ít quan trọng khi quá tải | Mất event mới |
| Drop oldest | Chỉ cần trạng thái mới nhất | Mất lịch sử chưa xử lý |
| Spill-to-disk/broker | Cần hấp thụ burst lớn và giữ dữ liệu | I/O, chi phí, quản lý retention |
| Reject với error channel | Caller có thể xử lý lỗi ghi | Cần retry/route; không được bỏ im lặng |

Chính sách phải phù hợp với **ngữ nghĩa dữ liệu**. Ví dụ, drop oldest có thể chấp nhận với telemetry trạng thái nhiệt độ “latest value”, nhưng không phù hợp với giao dịch thanh toán cần đối soát đủ từng event.

## 7. Chọn capacity và phân tích backlog

### Capacity theo lịch thực thi

Nếu biết số token sinh/tiêu thụ ở từng bước của một lịch:

~~~text
q(t) = q(0) + cumulativeProduced(t) - cumulativeConsumed(t)
C_min(schedule) = max_t q(t)
~~~

Để bảo đảm lịch chạy mà không block do queue đầy, capacity phải ít nhất bằng đỉnh occupancy của lịch đó. Nếu scheduler có thể đổi thứ tự firing, phải phân tích các lịch được phép hoặc cố định thứ tự để chứng minh giới hạn.

### Capacity theo tốc độ và burst

Với một nguồn liên tục, cần ước lượng:

- Tốc độ vào trung bình và burst cực đại.
- Tốc độ tiêu thụ thực tế của consumer, bao gồm độ trễ I/O.
- Thời gian tối đa consumer có thể ngừng xử lý.
- Kích thước payload/token và overhead object.
- Số queue đồng thời và số partition/worker.

Ví dụ consumer tạm dừng 5 giây, producer vẫn phát 800 token/giây. Nếu muốn giữ tất cả token trong thời gian đó, cần tối thiểu khoảng:

~~~text
800 × 5 = 4.000 token
~~~

Đây mới là payload count lý tưởng, chưa có burst bổ sung, token ban đầu hoặc overhead. Nếu mỗi token trung bình 16 KiB, 4.000 token đã khoảng 62,5 MiB payload cho một queue; nhiều queue có thể nhân lượng RAM lên đáng kể.

### Dùng Little's Law đúng phạm vi

Trong hệ ổn định, định luật Little liên hệ số phần tử trung bình trong hệ thống `L`, throughput `λ` và thời gian lưu trung bình `W`:

\[
L = \lambda W
\]

Ví dụ throughput 500 token/giây và thời gian lưu trung bình 0,2 giây thì số token trung bình trong hệ thống xấp xỉ 100. Đây là **giá trị trung bình**, không phải capacity tối đa bảo đảm không đầy. Capacity cần tính thêm burst, độ biến động và mục tiêu xác suất tràn.

### Không thể dùng capacity để sửa lệch tốc độ kéo dài

Nếu producer liên tục tạo 1.000 token/giây còn consumer chỉ xử lý 700 token/giây, backlog tăng khoảng 300 token/giây. Queue 30.000 slot chỉ trì hoãn thời điểm đầy khoảng 100 giây nếu không có điều tiết. Muốn hệ thống ổn định phải giảm nguồn, tăng năng lực tiêu thụ, phân phối tải hoặc chấp nhận một policy loại bỏ dữ liệu đã được nghiệp vụ phê duyệt.

## 8. Java 17+: hiện thực bounded FIFO bằng BlockingQueue

`BlockingQueue` cung cấp giao diện truyền dữ liệu an toàn giữa các thread. `ArrayBlockingQueue` có capacity cố định; `put()` chờ nếu đầy và `take()` chờ nếu rỗng.

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;

public class BoundedChannelDemo {
    public static void main(String[] args) throws InterruptedException {
        BlockingQueue<Integer> channel = new ArrayBlockingQueue<>(2);

        Thread producer = new Thread(() -> {
            try {
                for (int value = 1; value <= 5; value++) {
                    channel.put(value);
                    System.out.println("Produced " + value
                        + ", size=" + channel.size());
                }
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
            }
        });

        Thread consumer = new Thread(() -> {
            try {
                for (int i = 0; i < 5; i++) {
                    Thread.sleep(300); // Giả lập consumer xử lý chậm.
                    int value = channel.take();
                    System.out.println("Consumed " + value
                        + ", size=" + channel.size());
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
~~~

Trong ví dụ:

- Producer có thể ghi hai phần tử đầu mà không cần consumer chạy.
- Khi queue đầy, `put()` sẽ chờ tới khi consumer gọi `take()`.
- FIFO giữ thứ tự 1, 2, 3, 4, 5.
- Consumer chậm làm producer chậm theo: đây là áp lực ngược thông qua blocking.

Thứ tự các dòng log `Produced` và `Consumed` có thể xen kẽ khác nhau giữa các lần chạy. Không nên dùng log order để suy ra producer đã chạy xong trước consumer.

### `put`, `offer` và `add` khác nhau

| API | Khi queue đầy | Dùng khi |
|---|---|---|
| `put(e)` | Chờ tới khi có slot hoặc thread bị interrupt | Chấp nhận blocking backpressure |
| `offer(e)` | Trả `false` ngay | Caller có policy xử lý reject ngay |
| `offer(e, timeout, unit)` | Chờ tối đa timeout, sau đó trả `false` | Có deadline cho việc chờ slot |
| `add(e)` | Ném `IllegalStateException` | Muốn lỗi ngay nếu không thêm được |

Nếu `offer()` trả `false`, dữ liệu chưa được enqueue. Caller phải retry, route sang một nơi khác hoặc báo lỗi. Bỏ qua giá trị trả về đồng nghĩa có thể làm mất token.

### Không phải queue Java nào cũng có cùng giới hạn

- `ArrayBlockingQueue(capacity)` có capacity cố định.
- `LinkedBlockingQueue(capacity)` có giới hạn theo capacity truyền vào.
- `LinkedBlockingQueue()` mặc định có capacity rất lớn (`Integer.MAX_VALUE`), nhưng vẫn tiêu thụ bộ nhớ heap hữu hạn; không nên coi đó là giải pháp an toàn cho tải không giới hạn.
- `SynchronousQueue` không lưu phần tử; mỗi lần handoff cần bên nhận sẵn sàng tương ứng.

Một queue được gọi là “unbounded” ở API vẫn không thể vượt qua giới hạn RAM/process. Nếu dữ liệu vào nhanh hơn dữ liệu ra, ứng dụng cuối cùng vẫn có thể gặp `OutOfMemoryError`.

## 9. Ví dụ deadlock với hai bounded channel

Mã giả sau mô tả hai process có chu trình. **Không chạy đoạn này trong một ứng dụng thật** với capacity và initial state như dưới, vì mục đích là minh họa tình trạng chờ vô hạn:

~~~java
// q12 và q21 đều là ArrayBlockingQueue capacity = 1.
// Mỗi queue đã chứa sẵn một token ban đầu.

void process1() throws InterruptedException {
    while (true) {
        q12.put("x"); // BLOCK: q12 đang đầy.
        String value = q21.take();
    }
}

void process2() throws InterruptedException {
    while (true) {
        q21.put("y"); // BLOCK: q21 đang đầy.
        String value = q12.take();
    }
}
~~~

Nếu hai process chạy cùng lúc, cả hai có thể bị chặn ngay ở `put()`. Không process nào đi đến `take()` để tạo slot trống cho process còn lại.

Trong thực tế, deadlock có thể khó tái hiện hơn do scheduler, timing và initial tokens. Cần kiểm tra trạng thái queue và stack thread khi điều tra; chỉ tăng số worker không sửa được một chu trình logic mà mọi process đều chờ nhau.

### Khác biệt giữa deadlock dữ liệu và thread starvation

| Hiện tượng | Nguyên nhân | Dấu hiệu |
|---|---|---|
| Deadlock do bounded channel | Các process chờ slot/token theo chu trình | Mỗi queue/process phụ thuộc vào process khác đang block |
| Thread starvation | Worker pool bị chiếm bởi task block, consumer chưa được cấp worker | Queue executor có task chờ, mọi worker đều bận |
| Consumer quá chậm | Năng lực tiêu thụ thấp hơn tốc độ đến | Queue occupancy tăng nhưng consumer vẫn tiến triển |
| Producer bị backpressure | Queue đầy, producer chờ slot | Occupancy thường gần capacity; consumer vẫn đọc |

Các hiện tượng có thể xảy ra cùng lúc. Cần phân biệt để chọn đúng giải pháp: sửa chu trình dữ liệu, tách executor, tăng năng lực sink hay điều tiết nguồn.

## 10. Bảo toàn ngữ nghĩa khi chuyển sang queue hữu hạn

Trước khi thay kênh KPN bằng bounded queue, hãy xác định rõ mục tiêu:

1. **Bảo toàn token:** không mất, không nhân đôi và giữ thứ tự FIFO.
2. **Bảo toàn kết quả:** nếu mạng chạy tới hoàn tất, output có giống mô hình KPN không?
3. **Bảo đảm liveness:** mọi process cần thiết có thể tiếp tục dưới scheduler và capacity đã chọn không?
4. **Giới hạn memory:** tổng byte của queue, object đang xử lý và retry state có nằm trong ngân sách không?
5. **Kiểm soát latency:** queue đầy có làm tăng thời gian chờ vượt SLA không?
6. **Phục hồi lỗi:** interrupt, process crash, retry và restart có làm mất hoặc nhân đôi token không?

### Những cách triển khai thường gặp

| Chiến lược | Bảo toàn dữ liệu? | Nguy cơ chính |
|---|---|---|
| Bounded blocking queue | Có thể, nếu không hủy/bỏ token và mạng tiếp tục tiến triển | Deadlock, starvation, latency |
| Bounded queue + durable spill | Có thể, nếu commit/ack được phối hợp | I/O, replay, quản lý dung lượng đĩa |
| Non-blocking reject + retry | Có thể, nếu retry bền vững và có giới hạn phù hợp | Retry storm, đổi thứ tự |
| Drop/overwrite | Không | Mất dữ liệu, thay đổi kết quả |
| Backpressure demand-based | Có thể, nếu mọi thành phần tuân thủ demand và không drop | Demand/buffer sai, thành phần ngoài giao thức |
| Unbounded in-memory queue | Có thể trong thời gian ngắn | Tăng RAM không giới hạn, OOM |

**Không có một policy tốt cho mọi loại dữ liệu.** Event tài chính thường cần bảo toàn từng token; telemetry có thể chấp nhận drop theo quy tắc; cache trạng thái mới nhất có thể dùng overwrite. Chính sách phải nằm trong contract của kênh.

## 11. Kiểm thử và quan sát bounded network

### Các tình huống cần kiểm thử

- Producer nhanh hơn consumer trong thời gian ngắn và kéo dài.
- Consumer dừng tạm thời rồi tiếp tục.
- Queue đạt capacity đúng lúc process cần ghi nhiều kênh.
- Chu trình có và không có initial tokens.
- Một process bị interrupt khi đang chờ `put()` hoặc `take()`.
- Worker pool chỉ có một hoặc hai thread, so sánh với executor đủ worker.
- Process lỗi sau khi đọc token nhưng trước khi ghi kết quả.
- Restart/replay khi một token đã ghi ra sink nhưng chưa được ACK.
- Thay đổi capacity giữa các môi trường hoặc phiên bản.

### Metrics nên theo dõi

| Metric | Ý nghĩa |
|---|---|
| Queue occupancy | Số phần tử hiện tại trong mỗi kênh |
| Queue capacity / utilization | Giới hạn và tỷ lệ sử dụng |
| Blocked write duration | Thời gian producer chờ slot |
| Blocked read duration | Thời gian consumer chờ token |
| Enqueue/dequeue rate | Tốc độ vào và ra |
| Oldest token age | Tuổi token chờ lâu nhất |
| Rejected/dropped count | Số token bị từ chối hoặc bỏ |
| Executor active/queued tasks | Phát hiện thread starvation |
| Retry/replay count | Phát hiện sự cố phục hồi và duplicate |

Với nhiều queue, cần gắn `channelId`, `processId`, partition hoặc stage. Tránh dùng eventId riêng lẻ làm label metric có cardinality cao; eventId phù hợp hơn trong log/tracing có kiểm soát.

### Quy trình chẩn đoán khi pipeline dừng

1. Xác định queue nào đang đầy, queue nào đang rỗng.
2. Xem process đang chờ `put`, `take`, I/O hay khóa dùng chung.
3. Kiểm tra quan hệ phụ thuộc: process chờ slot có cần process khác đọc một queue khác không?
4. Kiểm tra executor còn worker rảnh cho consumer không.
5. Đối chiếu tốc độ vào/ra và thời gian block.
6. Kiểm tra initial tokens, thứ tự thao tác và policy retry/drop.
7. Dùng trace theo token/batch để xác định nơi token bị giữ lại.

Đừng vội tăng capacity trước khi xác định nguyên nhân. Tăng buffer có thể trì hoãn deadlock hoặc làm sự cố khó phát hiện hơn, đồng thời tăng lượng bộ nhớ bị giữ.

## 12. Bài tập vận dụng

### Bài 1 — Tính dung lượng theo lịch

Một process producer ghi lần lượt 3 token, sau đó consumer đọc 2 token, producer ghi thêm 2 token, rồi consumer đọc 3 token. Queue ban đầu rỗng.

Hãy lập occupancy sau từng thao tác và tính capacity tối thiểu để không có write bị block theo lịch đó.

**Gợi ý:** occupancy lần lượt 3, 1, 3, 0. Capacity tối thiểu là **3 token**.

### Bài 2 — Nhận diện deadlock

Hai process P1/P2 và hai queue q12/q21 có capacity 1, mỗi queue chứa sẵn một token. P1 thực hiện `put(q12)` rồi `take(q21)`; P2 thực hiện `put(q21)` rồi `take(q12)`. Hãy mô tả vì sao cả hai có thể block trước khi đọc và đề xuất ít nhất hai cách thay đổi thiết kế.

**Gợi ý:** cả hai write đợi slot ở queue đã đầy; đổi thứ tự thao tác nếu đúng nghiệp vụ, tăng capacity đủ cho chuỗi thao tác hoặc thiết kế protocol/credit tránh vòng chờ.

### Bài 3 — Tốc độ dài hạn

Producer tạo 1.200 token/giây; consumer xử lý 900 token/giây. Queue có capacity 18.000, ban đầu rỗng. Nếu không có backpressure hoặc drop, ước tính thời gian queue đầy trong điều kiện tốc độ ổn định.

**Gợi ý:** backlog tăng 300 token/giây; 18.000 / 300 = **60 giây**. Đây là ước tính lý tưởng, chưa xét burst và thời gian xử lý biến động.

### Bài 4 — KPN hay bounded stream?

Một mạng có vòng phản hồi, mỗi process blocking read và write. Hãy phân tích những gì thay đổi khi write chuyển từ non-blocking unbounded sang blocking bounded. Phân biệt determinacy của chuỗi output với khả năng mạng có tiến triển.

### Bài 5 — Chọn chính sách đầy queue

Đề xuất policy khi queue đầy cho ba ứng dụng: (a) giao dịch thanh toán, (b) telemetry nhiệt độ mỗi giây chỉ cần giá trị mới nhất, (c) pipeline xử lý ảnh có thể lưu backlog xuống disk. Giải thích vì sao cùng một policy không phù hợp cho cả ba.

### Bài 6 — Thread starvation

Một fixed thread pool có 4 worker. Bốn producer cùng block trong `put()` vào các queue đầy; consumer cũng được submit vào chính executor này. Mô tả vì sao consumer không thể giải phóng queue và đề xuất cách phân bổ executor hoặc thiết kế async.

### Checklist trước khi triển khai

- Kênh có FIFO và bảo toàn thứ tự token như contract yêu cầu không?
- Khi queue đầy, hành vi chính xác là block, reject, drop, overwrite hay spill?
- Nếu block, có chu trình process–channel nào tạo vòng chờ slot không?
- Có initial token nào trong vòng phản hồi; capacity có tính cả chúng không?
- Capacity đã dựa trên đỉnh occupancy của lịch và burst, hay chỉ dựa trên tốc độ trung bình?
- Consumer có luôn được cấp worker; blocking write có gây thread starvation không?
- Tốc độ vào có thể vượt tốc độ ra lâu dài không; nếu có, nguồn được điều tiết thế nào?
- Nếu retry/restart, token đã đọc/ghi được checkpoint và ACK ở thời điểm nào?
- Metrics có thể chỉ ra queue đầy, process block, drop và backlog không?

Khi chuyển KPN sang bounded queue, mục tiêu không chỉ là đặt một con số capacity. Cần đánh giá **tính đúng của token, khả năng tiến triển, giới hạn bộ nhớ và chính sách quá tải** cùng nhau. Nếu chỉ block mà không mất token, kết quả dữ liệu có thể vẫn đúng khi mạng hoàn tất; nhưng muốn bảo đảm mạng thực sự chạy được, phải phân tích chu trình, lịch, tài nguyên và tốc độ của toàn bộ pipeline.
