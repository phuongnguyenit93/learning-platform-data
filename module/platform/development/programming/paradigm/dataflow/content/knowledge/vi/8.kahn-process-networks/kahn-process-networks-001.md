# Tiến trình tuần tự và kênh FIFO trong mô hình KPN

**Kahn Process Networks (KPN)** là mô hình tính toán dataflow trong đó một hệ thống được cấu thành từ nhiều tiến trình tuần tự giao tiếp bằng các kênh FIFO. Mỗi tiến trình đọc dữ liệu từ đầu vào, thực hiện phép tính và ghi kết quả ra đầu ra. Một thao tác đọc sẽ chờ khi kênh chưa có phần tử; trong mô hình lý tưởng, thao tác ghi đưa phần tử vào kênh mà không cần chờ tiến trình nhận tiêu thụ nó.

Mô hình này giúp tách **logic xử lý của từng tiến trình** khỏi **lịch thực thi toàn mạng**. Các tiến trình có thể chạy đồng thời và nhanh chậm khác nhau, nhưng nếu chúng là các hàm xác định và tuân thủ quy tắc KPN, thứ tự lập lịch không làm thay đổi chuỗi kết quả quan sát được trên các kênh đầu ra.

Bài thuộc chương **Mạng tiến trình Kahn** của module **DATAFLOW_PROGRAMMING**, tập trung vào tiến trình tuần tự, kênh FIFO, thao tác đọc/ghi, tính xác định, deadlock và cách mô phỏng mô hình bằng Java.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô tả KPN bằng các tiến trình tuần tự và kênh FIFO một chiều.
2. Giải thích khác biệt giữa **blocking read** và **non-blocking write** trong mô hình kênh không giới hạn.
3. Đọc đồ thị KPN, xác định producer, consumer, luồng dữ liệu và ranh giới giữa các tiến trình.
4. Giải thích vì sao KPN có thể cho kết quả xác định dù các tiến trình chạy bất đồng bộ.
5. Phân tích deadlock trong chu trình, vai trò của dữ liệu khởi tạo và giới hạn của bộ đệm hữu hạn.
6. Phân biệt KPN lý tưởng với triển khai dùng queue/thread trong hệ thống thực tế.
7. Nhận diện trade-off giữa tính đơn giản của tiến trình tuần tự, bộ nhớ, backpressure và khả năng mở rộng.

## 2. Cấu trúc cơ bản của KPN

### 2.1. Tiến trình và kênh

Một mạng KPN gồm hai thành phần chính:

- **Tiến trình (process):** một đơn vị tính toán tuần tự. Nó đọc một hoặc nhiều luồng đầu vào, thực hiện logic và ghi các giá trị ra một hoặc nhiều luồng đầu ra.
- **Kênh (channel):** một luồng dữ liệu một chiều nối đầu ra của tiến trình gửi với đầu vào của tiến trình nhận. Kênh lưu các phần tử theo thứ tự FIFO.

Một tiến trình là một thành phần logic trong mô hình; khi triển khai, nó có thể được ánh xạ thành thread, actor, task hoặc một vòng lặp trong runtime. Không nên đồng nhất khái niệm process của KPN với một tiến trình hệ điều hành.

~~~mermaid
flowchart LR
    P1["Process A"] -->|"FIFO channel"| P2["Process B"]
    P2 -->|"FIFO channel"| P3["Process C"]
~~~

Mỗi cạnh biểu diễn một kênh có hướng. Dữ liệu được ghi ở đầu gửi sẽ trở thành dữ liệu có thể đọc ở đầu nhận. Trong KPN cổ điển, một kênh thường có **một writer và một reader**; nếu cần hợp nhất nhiều nguồn, ta biểu diễn bằng một tiến trình merge hoặc dùng một biến thể mạng có quy tắc nhiều writer rõ ràng.

### 2.2. Tiến trình chạy tuần tự

Bên trong một tiến trình, các lệnh được thực thi theo thứ tự chương trình. Ví dụ:

~~~text
process Double:
    while true:
        x = read(input)
        y = x * 2
        write(output, y)
~~~

Tiến trình này lần lượt:

1. Đọc một phần tử từ **input**.
2. Nhân phần tử đó với 2.
3. Ghi kết quả vào **output**.
4. Quay lại đọc phần tử tiếp theo.

Nó không xử lý phần tử thứ hai trước khi hoàn tất các lệnh của vòng lặp hiện tại. Tuy nhiên, một tiến trình khác trong mạng có thể chạy đồng thời trong lúc **Double** đang chờ dữ liệu hoặc tính toán.

**Tuần tự bên trong tiến trình không có nghĩa tuần tự toàn mạng.** Nhiều tiến trình độc lập có thể tiến triển song song.

## 3. Ngữ nghĩa đọc và ghi trên kênh FIFO

### 3.1. Blocking read

Thao tác đọc có ngữ nghĩa:

- Nếu kênh có phần tử, lấy phần tử đầu tiên ra và trả về cho tiến trình.
- Nếu kênh rỗng, tiến trình bị chặn cho đến khi có phần tử để đọc.

Ví dụ:

~~~text
x = read(channel)
~~~

Nếu producer chưa ghi dữ liệu, consumer không thể tự tạo ra một giá trị. Nó chờ dữ liệu xuất hiện. Khi có phần tử, thao tác đọc lấy phần tử theo thứ tự FIFO.

Đây là **blocking read**, khác với thao tác kiểm tra không chặn kiểu **tryRead()** trả về “chưa có dữ liệu”. Trong KPN cổ điển, tiến trình không được hỏi kênh “hiện tại có rỗng không?” rồi rẽ nhánh tùy theo kết quả. Việc cho phép quan sát trạng thái rỗng hoặc chọn đọc từ bất kỳ kênh nào đang sẵn sàng có thể làm thay đổi ngữ nghĩa xác định của mô hình.

### 3.2. Non-blocking write

Trong KPN lý tưởng, thao tác ghi:

~~~text
write(channel, value)
~~~

đưa giá trị vào cuối hàng đợi và hoàn tất mà không cần đợi consumer đọc giá trị đó. Kênh được giả định có dung lượng không giới hạn, vì vậy writer không bị chặn do kênh đầy.

Điều này **không có nghĩa** dữ liệu được consumer xử lý ngay hoặc đã được ghi bền vững. Nó chỉ có nghĩa phần tử được thêm vào luồng FIFO trong mô hình.

### 3.3. FIFO bảo toàn thứ tự trên từng kênh

Nếu tiến trình A ghi lần lượt **x1**, **x2**, **x3** vào kênh, tiến trình B đọc từ kênh đó sẽ nhận theo thứ tự:

~~~text
write: x1 → x2 → x3
read:  x1 → x2 → x3
~~~

FIFO bảo toàn thứ tự **trên một kênh**. Nếu tiến trình nhận dữ liệu từ hai kênh khác nhau, KPN không tự xác định một thứ tự toàn cục giữa các phần tử của hai kênh. Trình tự thực thi phụ thuộc lịch chạy, nhưng kết quả vẫn có thể xác định nếu logic của tiến trình chỉ dựa trên các phép đọc tuần tự đã được định nghĩa và không kiểm tra kênh nào sẵn sàng trước.

| Thuộc tính | Ý nghĩa |
| --- | --- |
| Hướng | Kênh truyền dữ liệu từ writer tới reader |
| FIFO | Giữ thứ tự ghi trên cùng kênh |
| Read | Chặn nếu kênh chưa có dữ liệu |
| Write | Không chặn do dung lượng trong mô hình kênh vô hạn |
| Tiêu thụ | Đọc lấy phần tử khỏi hàng đợi |
| Quan sát trạng thái rỗng | Không phải thao tác đọc chuẩn trong KPN cổ điển |

## 4. Ví dụ: pipeline ba tiến trình

Xét pipeline nhân đôi số nguyên:

- **Source** phát các số.
- **Double** đọc số và nhân đôi.
- **Sink** đọc kết quả và hiển thị.

~~~mermaid
flowchart LR
    S["Source"] -->|"x: FIFO"| D["Double"]
    D -->|"2x: FIFO"| K["Sink"]
~~~

Nếu nguồn phát **1, 2, 3, 4**, tiến trình **Double** tạo **2, 4, 6, 8**. **Sink** nhận chuỗi kết quả theo đúng thứ tự kênh.

~~~text
Source:
    write(input, 1)
    write(input, 2)
    write(input, 3)
    write(input, 4)

Double:
    while true:
        x = read(input)
        write(output, x * 2)

Sink:
    while true:
        y = read(output)
        print(y)
~~~

Ba tiến trình có thể chạy trên ba thread riêng. **Source** có thể phát xong bốn số trước khi **Sink** hiển thị hết; các phần tử chưa tiêu thụ vẫn nằm trong kênh. **Double** có thể tạm chờ nếu **Source** chưa phát số tiếp theo, hoặc tiếp tục ghi nếu đầu ra đang có dung lượng theo mô hình lý tưởng.

### 4.1. Diễn tiến minh họa

| Thời điểm | Source | Double | Sink |
| --- | --- | --- | --- |
| t1 | Ghi 1 | Chờ đọc | Chờ đọc |
| t2 | Ghi 2 | Đọc 1, tính 2 | Chờ đọc |
| t3 | Ghi 3 | Ghi 2, đọc 2 | Đọc 2 |
| t4 | Ghi 4 | Ghi 4, đọc 3 | Đọc 4 |
| t5 | Hoàn tất phát | Ghi 6, đọc 4 | Đọc 6 |
| t6 | — | Ghi 8 | Đọc 8 |

Bảng chỉ là một lịch chạy minh họa. Một lịch khác có thể cho **Source** phát nhiều phần tử trước, hoặc **Sink** được chạy sớm và chờ. Với cùng chuỗi đầu vào và các tiến trình xác định, chuỗi đầu ra trên kênh **Double → Sink** vẫn là **2, 4, 6, 8**.

## 5. Tính xác định của mạng KPN

### 5.1. Lịch chạy khác nhau nhưng chuỗi đầu ra giống nhau

Một đặc điểm quan trọng của KPN là **tính xác định theo dữ liệu** (*deterministic dataflow*). Nếu mỗi tiến trình là một phép tính xác định, kênh FIFO tuân thủ quy tắc và không có thao tác quan sát trạng thái sẵn sàng của kênh, thì thứ tự lập lịch các tiến trình không làm thay đổi chuỗi đầu ra logic.

Ví dụ, hai lịch sau đều hợp lệ:

~~~text
Lịch A:
Source ghi 1
Double đọc 1, ghi 2
Sink đọc 2
Source ghi 2
Double đọc 2, ghi 4
Sink đọc 4

Lịch B:
Source ghi 1, ghi 2
Double đọc 1, đọc 2, ghi 2, ghi 4
Sink đọc 2, đọc 4
~~~

Cả hai tạo chuỗi kết quả **[2, 4]**.

### 5.2. Vì sao không cần đồng bộ toàn mạng sau mỗi phần tử?

Các tiến trình không cần đợi toàn mạng cùng hoàn tất một bước. Kênh FIFO giữ dữ liệu và blocking read tự đồng bộ producer/consumer khi dữ liệu chưa sẵn sàng. Mỗi tiến trình có thể tiến triển độc lập miễn là có đầu vào cần thiết.

Đây là lợi thế của mô hình: logic mỗi tiến trình tương đối đơn giản, còn giao tiếp và đồng bộ được thể hiện bằng các kênh.

### 5.3. Điều kiện làm mất tính xác định

Tính xác định không tự có nếu tiến trình dùng nguồn không xác định hoặc có tác động phụ không được kiểm soát. Ví dụ:

- Đọc thời gian hệ thống hoặc số ngẫu nhiên mà không đưa chúng thành đầu vào tường minh.
- Chọn đọc từ “kênh nào có dữ liệu trước” bằng cơ chế select/race.
- Dùng biến trạng thái dùng chung bị cập nhật đồng thời ngoài mô hình kênh.
- Nhiều writer cùng ghi một kênh mà không có quy tắc thứ tự xác định.
- Gọi API bên ngoài trả kết quả khác nhau theo thời điểm hoặc trạng thái.

Khi có những yếu tố này, cùng chuỗi đầu vào logic vẫn có thể tạo kết quả khác nhau. Muốn giữ khả năng tái lập, cần đưa nguồn biến thiên vào dữ liệu đầu vào hoặc quy định thứ tự/đồng bộ cụ thể.

## 6. Đọc nhiều kênh trong một tiến trình

Một tiến trình KPN có thể đọc từ nhiều kênh. Điều quan trọng là **thứ tự đọc do chương trình quyết định**, không phải do tiến trình tự chọn kênh đang sẵn sàng.

Ví dụ:

~~~text
process Add:
    while true:
        a = read(channelA)
        b = read(channelB)
        write(output, a + b)
~~~

Tiến trình luôn đọc một giá trị từ A trước, sau đó đọc một giá trị từ B, rồi cộng chúng. Nếu B chưa có dữ liệu, tiến trình chờ tại **read(channelB)**, ngay cả khi A đã có thêm nhiều giá trị trong hàng đợi.

~~~mermaid
flowchart LR
    A["Channel A"] --> R["Process Add"]
    B["Channel B"] --> R
    R --> O["Output: a + b"]
~~~

Với A = **[1, 2, 3]** và B = **[10, 20, 30]**, chương trình tạo **[11, 22, 33]**, với điều kiện hai luồng có cùng quy ước ghép theo vị trí.

Nếu A phát nhanh hơn B, tiến trình có thể giữ nhiều phần tử A trong queue trong lúc chờ B. Nếu muốn ghép theo timestamp hoặc khóa, phải thiết kế quy tắc dữ liệu đó trong các tiến trình; FIFO chỉ đảm bảo thứ tự riêng trên từng kênh.

**KPN cổ điển không có thao tác đọc không chặn để chọn bất kỳ kênh nào đang sẵn sàng.** Đây là điểm khác biệt quan trọng với các mô hình actor/channel có **select**, **receiveAny** hoặc rendezvous.

## 7. Chu trình, dữ liệu khởi tạo và deadlock

### 7.1. Vòng phản hồi cần dữ liệu để bắt đầu tiến triển

KPN cho phép đồ thị có chu trình. Ví dụ một tiến trình tăng giá trị rồi gửi ngược về chính nó:

~~~mermaid
flowchart LR
    P["Process P"] -->|"next value"| Q["FIFO channel"]
    Q -->|"feedback"| P
~~~

Nếu **P** bắt đầu bằng thao tác **read(channel)** nhưng kênh chưa có phần tử nào, nó sẽ chờ. Nếu không có tiến trình khác ghi vào kênh, mạng không thể tiến triển.

Một cách khởi tạo vòng phản hồi là đưa **token ban đầu** vào kênh, hoặc thiết kế một tiến trình seed phát giá trị đầu tiên. Token khởi tạo giúp vòng lặp có dữ liệu để bắt đầu.

### 7.2. Deadlock do các tiến trình cùng chờ đọc

Ví dụ hai tiến trình:

~~~text
P:
    x = read(channelQP)
    write(channelPQ, x + 1)

Q:
    y = read(channelPQ)
    write(channelQP, y + 1)
~~~

Nếu cả hai kênh ban đầu rỗng, P chờ Q ghi vào **channelQP**; Q chờ P ghi vào **channelPQ**. Không tiến trình nào đi tới lệnh ghi.

~~~mermaid
flowchart LR
    P["P: read QP, then write PQ"] -->|"channelPQ (empty)"| Q["Q: read PQ, then write QP"]
    Q -->|"channelQP (empty)"| P
~~~

Đây là deadlock do chu trình phụ thuộc đọc. Có thể sửa bằng cách:

- Cấp token khởi tạo cho một kênh nếu phù hợp với thuật toán.
- Thay đổi thứ tự giao thức để một tiến trình có thể phát dữ liệu khởi đầu.
- Thiết kế một tiến trình nguồn/seed rõ ràng.
- Kiểm tra đồ thị phụ thuộc và điều kiện khởi động của mọi vòng feedback.

Không phải mọi tiến trình đang chờ đọc đều là deadlock. Một consumer chờ nguồn dữ liệu bên ngoài có thể chỉ đang idle hợp lệ. Deadlock xảy ra khi các tiến trình trong mạng chờ lẫn nhau hoặc không còn khả năng tạo dữ liệu để tiếp tục.

### 7.3. Deadlock và starvation là hai vấn đề khác nhau

- **Deadlock:** một nhóm tiến trình không thể tiến triển vì các điều kiện chờ phụ thuộc lẫn nhau.
- **Starvation:** một tiến trình có thể tiếp tục bị bỏ đói tài nguyên hoặc không được lập lịch đủ lâu dù mạng vẫn có tiến triển ở nơi khác.
- **Chờ đầu vào:** tiến trình chờ dữ liệu hợp lệ từ nguồn chưa phát; không nhất thiết là deadlock.

Một runtime cần có quan sát trạng thái chờ, queue và tiến trình để phân biệt các trường hợp này.

## 8. Kênh không giới hạn và vấn đề bộ nhớ

### 8.1. Giả định lý tưởng của KPN

Trong mô hình cổ điển, kênh có dung lượng **không giới hạn**. Writer không bị chặn vì queue đầy; chỉ reader bị chặn khi queue rỗng.

Giả định này giúp ngữ nghĩa mạng độc lập hơn với lịch chạy: producer có thể chạy trước consumer mà không bị thay đổi kết quả chỉ vì giới hạn buffer.

### 8.2. Triển khai thực tế có bộ nhớ hữu hạn

Nếu producer phát nhanh hơn consumer trong thời gian dài, queue sẽ tăng:

\[
\text{queue growth}
\approx
(\text{producer rate}-\text{consumer rate})\times\text{time}
\]

khi tốc độ producer lớn hơn consumer và các tốc độ được xem là ổn định trong khoảng thời gian đó.

Ví dụ producer phát 10.000 phần tử/giây, consumer chỉ xử lý 2.000 phần tử/giây. Queue tăng khoảng 8.000 phần tử mỗi giây. Nếu mỗi phần tử trung bình 1 KB, bộ nhớ chờ có thể tăng khoảng 8 MB/giây, chưa tính overhead đối tượng và queue.

### 8.3. Bounded channel và thay đổi ngữ nghĩa

Một triển khai có thể giới hạn queue ở 1.000 phần tử. Khi đầy, **write** sẽ chờ hoặc trả tín hiệu không thể ghi. Cách này tạo **backpressure** và giới hạn bộ nhớ, nhưng không còn đúng giả định non-blocking write của KPN lý tưởng.

Đặc biệt, bounded buffer có thể làm lộ ra deadlock mới trong một chu trình mà với queue vô hạn vẫn có thể tiến triển. Vì vậy, khi chuyển KPN lý tưởng sang hệ thống thực, phải kiểm tra lại:

- Dung lượng buffer trên từng cạnh.
- Thứ tự đọc/ghi của các tiến trình trong chu trình.
- Khả năng writer bị chặn khi queue đầy.
- Khả năng consumer bị chặn khi queue rỗng.
- Chính sách overflow, timeout, drop hoặc retry.

Backpressure là cần thiết để bảo vệ tài nguyên trong hệ thực, nhưng phải được thiết kế đồng bộ với cấu trúc vòng phản hồi.

## 9. Mô phỏng KPN bằng Java 17

Java không có API KPN chuyên biệt trong JDK, nhưng có thể mô phỏng tiến trình tuần tự bằng task/thread và kênh bằng hàng đợi FIFO. Ví dụ sau dùng **LinkedBlockingQueue** không truyền capacity, tức capacity thực tế rất lớn (**Integer.MAX_VALUE**), để gần với giả định kênh không giới hạn của mô hình.

~~~java
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.LinkedBlockingQueue;

public class KpnPipeline {
    record Item<T>(T value, boolean end) {
        static <T> Item<T> data(T value) {
            return new Item<>(value, false);
        }

        static <T> Item<T> endOfStream() {
            return new Item<>(null, true);
        }
    }

    static void put(
            BlockingQueue<Item<Integer>> channel,
            Item<Integer> item) {
        try {
            channel.put(item);
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new CompletionException(ex);
        }
    }

    static Item<Integer> take(
            BlockingQueue<Item<Integer>> channel) {
        try {
            return channel.take();
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new CompletionException(ex);
        }
    }

    public static void main(String[] args) {
        BlockingQueue<Item<Integer>> input = new LinkedBlockingQueue<>();
        BlockingQueue<Item<Integer>> output = new LinkedBlockingQueue<>();

        ExecutorService executor = Executors.newFixedThreadPool(3);

        CompletableFuture<Void> source = CompletableFuture.runAsync(() -> {
            for (int value = 1; value <= 5; value++) {
                put(input, Item.data(value));
            }
            put(input, Item.endOfStream());
        }, executor);

        CompletableFuture<Void> doubleProcess =
            CompletableFuture.runAsync(() -> {
                while (true) {
                    Item<Integer> item = take(input);
                    if (item.end()) {
                        put(output, Item.endOfStream());
                        return;
                    }
                    put(output, Item.data(item.value() * 2));
                }
            }, executor);

        CompletableFuture<Void> sink = CompletableFuture.runAsync(() -> {
            while (true) {
                Item<Integer> item = take(output);
                if (item.end()) {
                    return;
                }
                System.out.println(item.value());
            }
        }, executor);

        try {
            CompletableFuture.allOf(source, doubleProcess, sink).join();
        } catch (CompletionException ex) {
            executor.shutdownNow();
            throw ex;
        } finally {
            executor.shutdownNow();
        }
    }
}
~~~

Kết quả khi chạy thành công:

~~~text
2
4
6
8
10
~~~

### 9.1. Đọc mã theo các thành phần KPN

| Thành phần Java | Vai trò trong KPN |
| --- | --- |
| **source** future | Tiến trình nguồn phát dữ liệu |
| **doubleProcess** future | Tiến trình tuần tự đọc, tính và ghi |
| **sink** future | Tiến trình tiêu thụ kết quả |
| **input** | Kênh FIFO từ source tới double |
| **output** | Kênh FIFO từ double tới sink |
| **take()** | Blocking read |
| **put()** | Ghi vào queue; không chờ consumer đọc nếu queue chưa đầy |

**Item.endOfStream()** là quy ước kết thúc do ví dụ bổ sung, không phải một khái niệm bắt buộc trong KPN cổ điển. Nó giúp consumer biết nguồn hữu hạn đã phát xong. Trong một mạng chạy liên tục, nguồn có thể không bao giờ phát tín hiệu kết thúc.

**Giới hạn triển khai:** LinkedBlockingQueue vẫn có giới hạn capacity rất lớn và JVM có bộ nhớ hữu hạn; khi queue đầy hoặc hết bộ nhớ, hành vi không còn tương đương kênh vô hạn lý tưởng. Ví dụ cũng giả định các tiến trình không gặp lỗi nghiệp vụ; hệ thống thực cần truyền lỗi, hủy task, đóng kênh và xử lý shutdown để tránh consumer chờ vô hạn khi producer thất bại.

## 10. KPN và các mô hình giao tiếp khác

| Mô hình | Đọc | Ghi/gửi | Cách phối hợp |
| --- | --- | --- | --- |
| **KPN cổ điển** | Blocking khi FIFO rỗng | Non-blocking trong giả định FIFO vô hạn | Dữ liệu và lịch chạy độc lập |
| **CSP/rendezvous** | Có thể chờ bên gửi | Gửi có thể chờ bên nhận cùng tham gia | Giao tiếp đồng bộ qua rendezvous |
| **Actor model** | Nhận message theo mailbox/runtime | Gửi message thường bất đồng bộ | Actor có trạng thái riêng, giao tiếp bằng message |
| **Bounded channel** | Có thể block khi rỗng | Có thể block khi đầy | Buffer hữu hạn tạo backpressure |
| **Reactive Streams** | Subscriber nhận theo demand | Publisher tuân thủ request/cancel | Backpressure là một phần của giao thức |

Đây là so sánh khái quát; từng thư viện/runtime có thể bổ sung nhiều quy tắc khác. Điểm phân biệt cốt lõi của KPN là **tiến trình tuần tự + blocking read + FIFO không giới hạn + write không chặn theo giả định mô hình**.

KPN cũng khác một pipeline **CompletableFuture** thông thường: future thường đại diện cho một kết quả hoàn tất, còn kênh KPN biểu diễn chuỗi phần tử được đọc tuần tự. Có thể xây dựng KPN trên thread/queue hoặc dùng các thư viện stream, nhưng cần kiểm tra xem ngữ nghĩa queue, demand, lỗi và cancellation có còn phù hợp hay không.

## 11. Khi nào KPN phù hợp?

KPN hữu ích khi bài toán có thể chia thành các bước xử lý độc lập giao tiếp bằng luồng dữ liệu:

- Pipeline xử lý tín hiệu: đọc mẫu, lọc nhiễu, biến đổi và xuất kết quả.
- Xử lý ảnh/video: giải mã frame, biến đổi frame, mã hóa đầu ra.
- Bộ biên dịch: token hóa, phân tích cú pháp, kiểm tra và sinh mã.
- Pipeline ETL: đọc dữ liệu, chuẩn hóa, chuyển đổi và ghi.
- Hệ thống xử lý sự kiện: nhận, biến đổi, phân loại và chuyển tiếp dữ liệu.

KPN đặc biệt hữu ích khi muốn giữ logic của từng tiến trình đơn giản, tuần tự, trong khi khai thác đồng thời giữa các tiến trình.

KPN có thể không phải lựa chọn trực tiếp tốt nhất khi:

- Nghiệp vụ cần chọn ngẫu nhiên kênh nào đang sẵn sàng (**select/non-blocking read**).
- Cần điều tiết tải bằng buffer hữu hạn và giao thức demand cụ thể.
- Cần nhiều writer cạnh tranh trên cùng một channel mà không có quy tắc merge.
- Hệ thống yêu cầu giao dịch, lưu bền vững, retry và exactly-once cho side effect; các cơ chế này phải được bổ sung ở tầng triển khai.
- Dữ liệu cần ghép theo key/time thay vì FIFO vị trí.

## 12. Bài tập thực hành

**Tình huống:** xây dựng mạng KPN đọc các số đo từ cảm biến, chuyển đổi độ C sang độ F rồi ghi kết quả. Công thức:

\[
F=C\times\frac{9}{5}+32
\]

Yêu cầu:

1. Vẽ mạng gồm **Source**, **Convert** và **Sink**; ghi tên hai kênh FIFO.
2. Mô tả mã tuần tự của tiến trình **Convert** với thao tác đọc, chuyển đổi và ghi.
3. Nếu source phát **20, 25, 30**, xác định chuỗi output.
4. Nếu source phát nhanh hơn sink 5 lần, mô tả queue thay đổi ra sao trong KPN lý tưởng.
5. Nếu thay queue vô hạn bằng buffer capacity 2, điều gì xảy ra khi buffer đầy? Vì sao đây là thay đổi ngữ nghĩa?
6. Vẽ một chu trình feedback mà hai tiến trình đều đọc trước khi ghi. Giải thích deadlock và đề xuất token khởi tạo phù hợp.
7. Nếu **Convert** có thể đọc từ hai kênh, vì sao không nên cho nó chọn “kênh nào có dữ liệu trước” trong KPN cổ điển?

### Gợi ý đối chiếu

- Mạng có **Source → Convert** và **Convert → Sink**.
- **Convert** thực hiện tuần tự: đọc input, tính **y = x × 9 / 5 + 32**, ghi output.
- Output tương ứng là **68°F, 77°F, 86°F**.
- Với kênh vô hạn lý tưởng, queue tăng khi producer nhanh hơn consumer; trong máy thật, bộ nhớ hữu hạn nên đây là rủi ro vận hành.
- Với buffer capacity 2, writer bị chặn khi đầy; điều này tạo backpressure nhưng có thể làm chu trình deadlock.
- Nếu hai tiến trình đều chờ đọc kênh rỗng rồi mới ghi, không bên nào tạo token đầu tiên. Phải seed một kênh hoặc đổi giao thức.
- Chọn kênh đang sẵn sàng làm logic phụ thuộc lịch đến và có thể phá tính xác định; KPN quy định thứ tự đọc rõ trong chương trình.

## 13. Ghi nhớ

- **KPN** gồm các tiến trình tuần tự kết nối bằng các kênh FIFO có hướng.
- **Blocking read** chờ khi kênh rỗng; **non-blocking write** không chờ consumer trong mô hình kênh vô hạn.
- FIFO giữ thứ tự trên từng kênh; không tự tạo thứ tự toàn cục giữa nhiều kênh.
- Tiến trình có thể chạy bất đồng bộ; mạng vẫn có thể xác định nếu các process là xác định và tuân thủ quy tắc giao tiếp.
- Chu trình cần dữ liệu khởi tạo và giao thức tiến triển; các tiến trình chờ lẫn nhau có thể deadlock.
- Kênh vô hạn là giả định lý tưởng; queue hữu hạn tạo backpressure và có thể thay đổi khả năng tiến triển.
- Triển khai thực tế cần quản lý bộ nhớ, lỗi, hủy, kết thúc luồng, retry và side effect.

Khi thiết kế mạng KPN, hãy mô tả rõ **mỗi tiến trình đọc gì, ghi gì, theo thứ tự nào; mỗi kênh có ai ghi/đọc; và chu trình bắt đầu, tiến triển, kết thúc ra sao**. Đó là nền tảng để đánh giá tính xác định, deadlock và khả năng triển khai trên runtime thực tế.
