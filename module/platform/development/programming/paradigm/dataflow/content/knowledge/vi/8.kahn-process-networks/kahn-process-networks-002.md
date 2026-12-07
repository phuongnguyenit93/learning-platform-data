# Đọc chặn và ghi không chặn theo mô hình lý thuyết

**Kahn Process Networks (KPN)** là mô hình tính toán dataflow trong đó các tiến trình xác định trao đổi dữ liệu qua những kênh FIFO. Hai quy tắc giao tiếp quan trọng tạo nên ngữ nghĩa của mô hình là: **đọc chặn (blocking read)** khi kênh chưa có token và **ghi không chặn (non-blocking write)** vì kênh lý thuyết có sức chứa không giới hạn.

Hai quy tắc này quyết định cách một tiến trình chờ dữ liệu, cách dữ liệu được xếp hàng và vì sao kết quả của một mạng KPN xác định dù các tiến trình có thể được lập lịch xen kẽ theo nhiều cách. Chúng cũng giải thích vì sao một mô hình KPN lý thuyết không thể được đồng nhất trực tiếp với một hệ thống dùng queue hữu hạn: queue hữu hạn có thể khiến thao tác ghi phải đợi, tạo thêm phụ thuộc vận hành và làm thay đổi khả năng tiến triển của mạng.

Bài này thuộc chương **Mạng tiến trình Kahn** của module `DATAFLOW_PROGRAMMING`. Chúng ta sẽ mô tả kênh FIFO, quy tắc `read`/`write`, tiến trình chờ và tiếp tục chạy, tính xác định, chu trình/deadlock, giới hạn khi hiện thực bằng bộ đệm hữu hạn và một ví dụ Java minh họa.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao `read()` chờ khi kênh rỗng và `write(token)` không chờ consumer trong mô hình KPN lý thuyết.
2. Mô phỏng trạng thái hàng đợi FIFO sau từng thao tác đọc/ghi.
3. Phân biệt tiến trình đang chờ dữ liệu với tiến trình đã kết thúc hoặc mạng bị deadlock.
4. Giải thích trực giác về tính xác định của KPN khi lịch chạy thay đổi nhưng các tiến trình vẫn xác định.
5. Nhận diện khác biệt giữa kênh không giới hạn của mô hình và queue hữu hạn trong hệ thống thực.
6. Đánh giá hệ quả đối với bộ nhớ, backpressure, thứ tự dữ liệu và xử lý lỗi.

## 1. KPN gồm tiến trình và kênh FIFO

Một mạng KPN gồm các **tiến trình** (*processes*) thực hiện phép tính và các **kênh có hướng** nối đầu ra của tiến trình này tới đầu vào của tiến trình khác. Tiến trình có thể chạy đồng thời về mặt mô hình, nhưng giao tiếp thông qua việc đọc/ghi token trên kênh.

```mermaid
flowchart LR
    S["Process S: tạo dữ liệu"] -->|"FIFO channel a"| T["Process T: biến đổi"]
    T -->|"FIFO channel b"| U["Process U: tiêu thụ"]
```

Trong mô hình KPN cổ điển, một kênh là luồng FIFO một chiều: token được đọc theo đúng thứ tự ghi. Ta thường giả định mỗi kênh có một writer và một reader để mô tả quan hệ producer-consumer rõ ràng. Nếu cần một giá trị đến nhiều nơi, có thể biểu diễn việc nhân bản bằng một tiến trình phân phối và các kênh riêng.

### Kênh là một chuỗi token

Kênh có thể được hình dung như một hàng đợi:

```text
writer  --write(4)-->  [4]
writer  --write(7)-->  [4, 7]
reader  --read()---->  nhận 4, còn [7]
reader  --read()---->  nhận 7, còn []
```

FIFO có nghĩa token được lấy theo thứ tự đã được ghi vào kênh. Một tiến trình không được tự ý đọc token thứ hai trước token thứ nhất trên cùng kênh. Trong mô hình trừu tượng, kênh có thể tích lũy số token tùy ý vì không đặt giới hạn sức chứa hữu hạn.

## 2. Đọc chặn: `read()` đợi token xuất hiện

Quy tắc đọc của KPN rất trực tiếp:

- Nếu kênh có ít nhất một token, `read()` lấy token đầu tiên và trả về cho tiến trình.
- Nếu kênh đang rỗng, tiến trình **bị chặn tại thao tác đọc** cho tới khi có token được ghi vào.
- Một lần đọc thành công tiêu thụ đúng token đã lấy khỏi đầu kênh.

Ví dụ tiến trình `Transform` cần đọc một số từ kênh `input`:

```text
input = []
Transform gọi read(input)
    => input rỗng, Transform chờ

Producer gọi write(input, 6)
    => input = [6], Transform có thể tiếp tục

Transform nhận 6, input = []
    => Transform thực hiện phép tính tiếp theo
```

Điểm quan trọng: tiến trình không nhận một giá trị giả như `0` chỉ vì kênh đang rỗng. Nó **không thể hoàn tất lần đọc đó** cho tới khi token thực sự xuất hiện. Cách này tránh phải liên tục kiểm tra queue bằng vòng lặp polling.

### Đọc chặn không có nghĩa toàn mạng dừng

Khi `Transform` chờ `input`, các tiến trình khác vẫn có thể chạy. `Producer` có thể tiếp tục tạo token và ghi vào các kênh khác; `Sink` có thể tiếp tục tiêu thụ dữ liệu đã có. Chỉ tiến trình đang thực hiện thao tác đọc trên kênh rỗng bị chặn theo ngữ nghĩa giao tiếp.

```mermaid
flowchart TD
    P["Producer: write(6)"] -->|"token 6"| Q["Channel input"]
    Q --> T["Transform: read(input)"]
    T -->|"khi token có sẵn"| R["Tiếp tục tính toán"]
    Q -.->|"khi rỗng"| W["Transform chờ tại read"]
```

Trong triển khai thực tế, thread thực hiện tiến trình có thể được park hoặc scheduler chuyển sang công việc khác. Mô hình chỉ quy định **tiến trình chưa thể tiếp tục**, không bắt buộc hệ điều hành phải giữ một thread đang tiêu tốn CPU để chờ.

### Không có `poll()` hay đọc thử trong KPN cơ bản

KPN cơ bản không dựa vào thao tác “kiểm tra xem có token không rồi mới quyết định đọc” như `poll()` không chặn. Tiến trình mô tả trình tự đọc rõ ràng; nếu gọi `read()` trên kênh rỗng, nó chờ. Cơ chế chọn tùy ý kênh nào đang sẵn dữ liệu (*select whichever channel is ready*) không thuộc giao tiếp cơ bản này và có thể đưa tính không xác định do lịch/arrival vào chương trình.

Với tiến trình có nhiều đầu vào, thứ tự đọc do logic của tiến trình quy định. Ví dụ:

```text
x = read(channelA)   // nếu A rỗng, tiến trình chờ ở đây
y = read(channelB)   // chỉ đọc B sau khi đã nhận được x
write(output, x + y)
```

Ngay cả khi `channelB` đã có token nhưng `channelA` rỗng, tiến trình vẫn chờ ở `read(channelA)`. Điều này có thể làm giảm khả năng tận dụng dữ liệu đang sẵn ở cổng khác, nhưng giữ trình tự xử lý xác định theo chương trình.

## 3. Ghi không chặn: `write(token)` nối thêm vào kênh

Trong KPN lý thuyết, kênh có **sức chứa không giới hạn**. Vì vậy, thao tác ghi:

- Thêm token mới vào cuối kênh FIFO.
- Không cần chờ reader tiêu thụ token cũ.
- Không bị chặn bởi điều kiện “buffer đầy”, vì mô hình không có giới hạn sức chứa hữu hạn.

Ví dụ:

```text
Ban đầu:              output = []
Producer write(10):   output = [10]       // ghi hoàn tất
Producer write(20):   output = [10, 20]   // ghi hoàn tất
Producer write(30):   output = [10, 20, 30]
Consumer read():      nhận 10, còn [20, 30]
```

Producer có thể ghi `20` và `30` ngay cả khi consumer chưa đọc `10`. Đây là ý nghĩa của **non-blocking write** trong KPN.

### Không chặn không có nghĩa là không tốn thời gian

`write()` vẫn phải thực hiện công việc ghi token vào kênh. Một hiện thực có thể cần đồng bộ bộ nhớ, cập nhật con trỏ queue, cấp phát đối tượng hoặc đánh thức tiến trình đang chờ. Các bước này có chi phí. “Không chặn” ở đây chỉ có nghĩa **không phải đợi consumer đọc hoặc đợi chỗ trống trong một buffer hữu hạn**.

Đây cũng không phải lời hứa rằng lệnh ghi trong mọi ngôn ngữ sẽ chạy trong thời gian bằng không, không thể ném lỗi cấp phát bộ nhớ hoặc không bao giờ bị hệ điều hành trì hoãn. Đó là ngữ nghĩa trừu tượng về phụ thuộc dữ liệu và sức chứa kênh.

## 4. Đọc chặn và ghi không chặn kết hợp như thế nào?

Hai quy tắc tạo ra một nhịp producer-consumer đơn giản:

| Tình trạng kênh | `read()` | `write(token)` |
| --- | --- | --- |
| Kênh rỗng | Chặn cho tới khi có token | Ghi token vào kênh và hoàn tất |
| Kênh có token | Lấy token đầu tiên và tiếp tục | Thêm token vào cuối kênh |
| Reader chậm | Token tiếp tục tích lũy | Không chờ reader trong mô hình lý thuyết |
| Writer chưa tạo dữ liệu | Reader tiếp tục chờ | Chưa có thao tác ghi |

Hãy xét chuỗi `Producer → Transform → Sink`:

```mermaid
sequenceDiagram
    participant P as Producer
    participant A as Channel A
    participant T as Transform
    participant B as Channel B
    participant S as Sink
    T->>A: read()
    Note over T,A: A rỗng, T bị chặn
    P->>A: write(3)
    A-->>T: read trả về 3
    T->>B: write(9)
    Note over T,B: Ghi không đợi Sink đọc
    T->>A: read()
    Note over T,A: T chờ token tiếp theo nếu A rỗng
    S->>B: read()
    B-->>S: nhận 9
```

Ở đây `Transform` có thể ghi `9` sang `B` trước khi `Sink` đọc nó. Sau đó `Transform` có thể tiếp tục chờ dữ liệu mới ở `A`, trong khi `Sink` độc lập lấy `9` ở `B`.

## 5. Vì sao KPN có tính xác định?

Một đặc tính nổi bật của KPN là với **các tiến trình xác định** và cùng chuỗi đầu vào, chuỗi đầu ra của mạng được xác định, không phụ thuộc cách scheduler xen kẽ thời gian chạy giữa các tiến trình.

Trực giác:

1. Mỗi tiến trình thực hiện một chương trình xác định: cùng các token đã đọc thì tạo ra cùng hành động đọc/ghi và cùng token đầu ra.
2. Kênh FIFO bảo toàn thứ tự token.
3. Đọc chặn chỉ làm tiến trình chờ khi token chưa có; nó không tự chọn một giá trị khác hoặc bỏ qua token.
4. Ghi không chặn nối token vào cuối chuỗi; nó không phụ thuộc reader đã chạy tới đâu.

Scheduler có thể chạy `Producer` trước, `Transform` trước hoặc `Sink` trước. Điều đó làm **thời điểm** token xuất hiện khác nhau, nhưng không làm thay đổi thứ tự token mà mỗi tiến trình đọc trên một kênh hay phép tính xác định của nó.

### Ví dụ hai lịch chạy

Giả sử `Producer` ghi `[2, 4]`, `Transform` bình phương mỗi số, `Sink` đọc kết quả:

```text
Lịch A:
  Producer: write(2), write(4)
  Transform: read(2), write(4), read(4), write(16)
  Sink:     read(4), read(16)

Lịch B:
  Transform: read() -> chờ
  Sink:      read() -> chờ
  Producer:  write(2), write(4)
  Transform: read(2), write(4), read(4), write(16)
  Sink:      read(4), read(16)
```

Hai lịch có thứ tự thời gian khác nhau nhưng cùng tạo chuỗi đầu ra `[4, 16]`. Một lịch có thể làm tiến trình chờ lâu hơn; nếu lịch không công bằng hoặc một tiến trình không bao giờ được chạy, tiến trình khác có thể không tiến triển dù ngữ nghĩa mạng là xác định.

### Góc nhìn hình thức

Ở mức lý thuyết, mỗi tiến trình có thể được xem là một hàm xác định biến các chuỗi đầu vào thành chuỗi đầu ra. Kênh FIFO nối các hàm ấy lại thành một hệ phương trình trên các chuỗi. Với các điều kiện phù hợp của mô hình Kahn, tính đơn điệu và liên tục theo **tiền tố hữu hạn** cho phép xác định nghiệm nhỏ nhất (*least fixed point*) của mạng.

Không cần dùng phép tính fixed point để lập trình một pipeline đơn giản, nhưng ý tưởng này giải thích vì sao KPN có thể có **ngữ nghĩa dữ liệu xác định** ngay cả khi lịch chạy thực tế không xác định. Các tác động ngoài mô hình như đọc đồng hồ, số ngẫu nhiên, truy vấn trạng thái thay đổi hoặc chọn kênh theo thời điểm sẵn sàng có thể phá vỡ giả định tiến trình xác định.

## 6. Chờ hợp lệ và deadlock

Một lần `read()` chờ trên kênh rỗng **chưa phải deadlock**. Producer có thể đang chạy và sẽ ghi token sau đó. Deadlock xuất hiện khi các tiến trình không thể tạo thêm tiến triển do phụ thuộc vòng tròn hoặc do không có nguồn nào có thể cung cấp token cần thiết.

### Chu trình không có token khởi tạo

```mermaid
flowchart LR
    A["Process A: read(B→A), write(A→B)"] -->|"channel A→B: rỗng"| B["Process B: read(A→B), write(B→A)"]
    B -->|"channel B→A: rỗng"| A
```

Nếu `A` bắt đầu bằng `read(B→A)` và `B` bắt đầu bằng `read(A→B)`, cả hai đều bị chặn. Không tiến trình nào tới được lệnh `write()` để tạo token mở khóa tiến trình kia. Đây là deadlock trong tình huống mô tả.

Nếu một cạnh được khởi tạo bằng token ban đầu, chu trình có thể tiến triển:

```text
Ban đầu: B→A = [seed], A→B = []

A: read(B→A) nhận seed; write(A→B, next)
B: read(A→B) nhận next; write(B→A, updated)
A: read(B→A) nhận updated; ...
```

Token khởi tạo (*initial token*) có thể giúp khởi động một vòng feedback, nhưng không tự bảo đảm mọi mạng có chu trình đều tiến triển vô hạn. Logic điều kiện, nguồn dừng, lỗi và thứ tự đọc vẫn có thể khiến tiến trình chờ.

### Phân biệt ba trạng thái

| Trạng thái | Dấu hiệu | Cách đánh giá |
| --- | --- | --- |
| **Chờ dữ liệu** | Một tiến trình đọc kênh rỗng, nhưng upstream còn khả năng ghi | Chờ là hành vi bình thường của KPN. |
| **Deadlock** | Không có tiến trình nào có thể thực hiện bước tiếp theo; các tiến trình liên quan đều chờ và không nguồn nào tạo được token cần thiết | Cần phân tích đồ thị phụ thuộc và token ban đầu. |
| **Starvation** | Một tiến trình có thể chạy nhưng liên tục không được scheduler cấp cơ hội/tài nguyên | Xem xét tính công bằng và ưu tiên scheduler. |

Một hệ thống quan sát thấy tất cả thread đang chờ trong một ảnh chụp thời gian chưa đủ để kết luận deadlock. Cần biết producer còn hoạt động không, nguồn ngoài có thể phát dữ liệu không, có timeout hay điều kiện dừng nào không và các kênh đang chứa token gì.

## 7. Tại sao giả định kênh không giới hạn quan trọng?

Kênh không giới hạn bảo đảm `write()` không phải chờ reader giải phóng chỗ. Nhờ đó, tốc độ tiến triển của writer không bị ràng buộc trực tiếp bởi tốc độ đọc downstream. Đây là một phần quan trọng trong lập luận tính xác định của KPN.

Nhưng giả định này có hệ quả vận hành rõ ràng: nếu producer liên tục ghi nhanh hơn consumer đọc, số token chờ có thể tăng không giới hạn.

Giả sử:

\[
\lambda_{producer}=200\ \text{token/s},\qquad
\mu_{consumer}=150\ \text{token/s}
\]

Nếu hai tốc độ duy trì ổn định và không có điều tiết, backlog tăng gần:

\[
\Delta q=(200-150)\times 60=3000\ \text{token sau 60 giây}
\]

Trong mô hình lý thuyết, kênh có thể chứa lượng token đó. Trong máy tính thực, RAM và tài nguyên là hữu hạn; hệ thống có thể hết bộ nhớ trước khi hoàn thành.

### KPN lý thuyết và queue hữu hạn

| Thuộc tính | KPN lý thuyết | Kênh/queue hữu hạn thường gặp |
| --- | --- | --- |
| Sức chứa | Không giới hạn | Có capacity `K` |
| Đọc khi rỗng | Chặn | Thường chặn, trả rỗng hoặc timeout tùy API |
| Ghi khi đầy | Không có trạng thái đầy | Có thể chặn, từ chối, drop hoặc timeout |
| Writer nhanh hơn reader | Token tích lũy không bị chặn bởi capacity | Backpressure hoặc backlog bị giới hạn theo chính sách |
| Ngữ nghĩa liveness | Không có deadlock chỉ vì buffer đầy | Có thể xuất hiện deadlock do vòng chờ capacity |

**Không thể thay kênh KPN bằng bounded queue rồi khẳng định vẫn giữ nguyên mọi tính chất.** Nếu `write()` bị chặn khi queue đầy, một tiến trình có thể không chạy tới lệnh đọc cần thiết để giải phóng một queue khác. Khi đó việc cấp phát buffer và thứ tự thao tác ghi/đọc trở thành một phần của điều kiện tiến triển.

### Bounded buffer có thể tạo deadlock mới

Giả sử hai tiến trình `A` và `B` đều ghi một token sang kênh của nhau trước khi đọc. Nếu cả hai queue hữu hạn đã đầy, cả hai `write()` có thể bị chặn; không tiến trình nào đi tới lệnh đọc để giải phóng chỗ. Trong KPN lý thuyết, ghi không bị chặn bởi sức chứa nên tình huống deadlock do queue đầy này không xuất hiện.

Điều đó không có nghĩa bounded channel luôn sai. Nó chỉ có nghĩa khi chuyển sang queue hữu hạn, ta phải **phân tích lại thứ tự thao tác, capacity, scheduler và backpressure** thay vì dựa nguyên xi vào lập luận KPN.

## 8. Ghi không chặn không tự tạo backpressure

Trong KPN lý thuyết, writer không biết consumer đang chậm tới mức nào chỉ qua thao tác ghi; writer cứ nối token vào kênh. Vì vậy **KPN cơ bản không có backpressure do sức chứa kênh**. Nếu cần điều tiết tốc độ, phải mở rộng mô hình bằng cơ chế tín hiệu điều khiển, semaphore/credit, kênh acknowledgement, giới hạn phát hoặc một giao thức khác.

Ví dụ, một giao thức credit có thể yêu cầu consumer cấp trước một số credit; producer chỉ phát khi còn credit. Nhưng lúc đó producer đã có thêm một điều kiện đầu vào/điều khiển để quyết định ghi. Đây là một **mở rộng giao thức**, không phải quy tắc ghi không chặn thuần túy của KPN cơ bản.

| Cơ chế | Writer có thể phải chờ vì điều gì? | Quan hệ với KPN cơ bản |
| --- | --- | --- |
| Kênh KPN không giới hạn | Không phải chờ reader/capacity | Quy tắc gốc: write không chặn vì kênh không đầy. |
| Bounded blocking queue | Queue đầy | Khác mô hình KPN lý thuyết. |
| Credit-based flow control | Hết credit từ consumer | Giao thức mở rộng có tín hiệu điều khiển. |
| Reactive Streams `request(n)` | Chưa có demand cho phần tử tiếp theo | Mô hình streaming có điều tiết demand, không đồng nhất KPN cơ bản. |

## 9. Ví dụ Java: kênh FIFO có đọc chặn và ghi không đợi consumer

Ví dụ Java 17 sau mô phỏng một kênh không đặt capacity hữu hạn bằng `ArrayDeque`. `read()` đợi khi queue rỗng; `write()` nối token vào cuối queue và đánh thức reader. Mã dùng `synchronized` để bảo vệ trạng thái chia sẻ.

```java
import java.util.ArrayDeque;
import java.util.List;
import java.util.Objects;
import java.util.Queue;

record Signal<T>(T value, boolean end) {
    static <T> Signal<T> data(T value) {
        return new Signal<>(Objects.requireNonNull(value), false);
    }

    static <T> Signal<T> endOfStream() {
        return new Signal<>(null, true);
    }
}

final class KpnChannel<T> {
    private final Queue<T> tokens = new ArrayDeque<>();

    // Không đợi reader tiêu thụ token và không kiểm tra capacity hữu hạn.
    public synchronized void write(T token) {
        tokens.add(Objects.requireNonNull(token));
        notifyAll();
    }

    // Chỉ tiếp tục khi có token; removeFirst giữ thứ tự FIFO.
    public synchronized T read() throws InterruptedException {
        while (tokens.isEmpty()) {
            wait();
        }
        return tokens.remove();
    }
}

public class KpnReadWriteDemo {
    public static void main(String[] args) throws InterruptedException {
        KpnChannel<Signal<Integer>> input = new KpnChannel<>();
        KpnChannel<Signal<Integer>> output = new KpnChannel<>();

        Thread transform = new Thread(() -> {
            try {
                while (true) {
                    Signal<Integer> signal = input.read();
                    if (signal.end()) {
                        output.write(Signal.endOfStream());
                        return;
                    }
                    output.write(Signal.data(signal.value() * signal.value()));
                }
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
            }
        }, "transform");

        Thread sink = new Thread(() -> {
            try {
                while (true) {
                    Signal<Integer> signal = output.read();
                    if (signal.end()) return;
                    System.out.println(signal.value());
                }
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
            }
        }, "sink");

        transform.start();
        sink.start();

        // Main thread đóng vai producer.
        for (int value : List.of(2, 5, 7)) {
            input.write(Signal.data(value));
        }
        input.write(Signal.endOfStream());

        transform.join();
        sink.join();
    }
}
```

Kết quả đầu ra:

```text
4
25
49
```

Trong ví dụ:

- `input` và `output` là các kênh FIFO; mỗi `Signal.data(...)` là một token dữ liệu.
- `read()` dùng vòng `while` vì thread có thể thức dậy khi queue vẫn rỗng; chỉ lấy token sau khi điều kiện đã đúng.
- `write()` nối token vào queue và `notifyAll()`. Nó không đợi `sink` đọc token trước đó.
- `Signal.endOfStream()` là **quy ước kết thúc do ứng dụng tự định nghĩa**. Kênh KPN không tự biến trạng thái rỗng thành EOS; nếu reader tiếp tục `read()` sau token cuối, nó sẽ chờ.
- `synchronized` có thể làm thread chờ trong thời gian rất ngắn để lấy monitor. Điều này không phủ nhận ý nghĩa KPN: `write()` không chờ capacity hoặc việc tiêu thụ của downstream.

Đây là **mô phỏng giáo dục**, không phải thư viện KPN đầy đủ. `ArrayDeque` tăng theo số token và vẫn bị giới hạn bởi bộ nhớ máy; mã không có cancellation protocol, giám sát lỗi tiến trình, giới hạn tài nguyên hay backpressure. Nếu thêm capacity và làm `write()` chờ khi đầy, cần phân tích lại mạng theo ngữ nghĩa bounded channel.

## 10. So sánh với các cơ chế quen thuộc

| Cơ chế | Đọc | Ghi/gửi | Điểm khác biệt chính |
| --- | --- | --- | --- |
| **KPN lý thuyết** | Chặn khi không có token | Không chặn do sức chứa vô hạn | Mô hình FIFO và tiến trình xác định; không có capacity hữu hạn. |
| **Java `BlockingQueue` bounded** | `take()` chặn khi rỗng | `put()` chặn khi đầy | Cả hai chiều đều có thể chờ; capacity là một phần hành vi. |
| **Java `LinkedBlockingQueue` không truyền capacity** | `take()` chặn khi rỗng | `put()` vẫn có thể chặn khi đạt capacity thực tế của queue | Dung lượng mặc định rất lớn nhưng vẫn hữu hạn, không phải kênh toán học vô hạn. |
| **CSP rendezvous channel** | Receiver chờ sender | Sender thường chờ receiver gặp tại điểm trao đổi | Giao tiếp đồng bộ theo điểm rendezvous, khác non-blocking write của KPN. |
| **Reactive Streams** | Subscriber nhận theo tín hiệu và lịch phát | Publisher tuân theo `request(n)` | Demand/backpressure là phần của giao thức streaming. |

Không nên chọn một API chỉ vì tên có chữ “blocking” hoặc “async”. Cần hỏi cụ thể: **read có chờ khi rỗng không, write có chờ khi đầy không, queue có capacity bao nhiêu, và điều gì báo kết thúc luồng?**

## 11. Những giới hạn và giả định cần nhớ

KPN cơ bản dựa trên một số giả định có ảnh hưởng trực tiếp đến kết luận:

- **Tiến trình xác định:** hành vi phụ thuộc các token đã đọc, không phụ thuộc thời điểm ngẫu nhiên hoặc lịch chạy.
- **Kênh FIFO:** token được đọc theo thứ tự ghi.
- **Đọc chặn:** không thể lấy token khi kênh rỗng.
- **Ghi không chặn:** kênh không giới hạn, không có trạng thái đầy theo mô hình.
- **Không chọn input theo thời điểm sẵn sàng:** trình tự đọc thuộc logic tiến trình; không dùng một phép `select` tùy tiện để phá vỡ giả định.
- **Tài nguyên trừu tượng:** mô hình không tự mô tả RAM hữu hạn, network failure, disk full hoặc thời gian scheduler.

Khi hiện thực trên máy tính, phải đưa các giới hạn thực tế trở lại thiết kế: queue capacity, memory budget, giám sát tiến trình, timeout, lỗi serialization, retry, EOS, cancellation và backpressure. Một hiện thực có thể giữ **thứ tự token** như KPN nhưng vẫn thay đổi **khả năng tiến triển** do queue hữu hạn.

## 12. Bài tập tự kiểm tra

**Câu 1.** Kênh `A` đang rỗng. Process gọi `read(A)`. Điều gì xảy ra?

**Đáp án:** Process bị chặn tại thao tác đọc cho tới khi writer ghi một token vào `A`. Nó không nhận giá trị mặc định và không bỏ qua lần đọc.

**Câu 2.** Kênh `B` đang chứa `[4, 7]`. Writer gọi `write(B, 9)` trong KPN lý thuyết. Writer có phải chờ reader lấy `4` trước không?

**Đáp án:** **Không.** Kênh không giới hạn nên token `9` được nối vào cuối, thành `[4, 7, 9]`. Reader vẫn lấy theo thứ tự `4`, `7`, `9`.

**Câu 3.** Process `P` đọc `A` rồi đọc `B`. `A` rỗng nhưng `B` có token. `P` có thể đọc `B` trước không?

**Đáp án:** **Không theo trình tự chương trình đã nêu.** `P` chờ tại `read(A)` và chưa tới lệnh đọc `B`. KPN cơ bản không tự chọn cổng đang sẵn dữ liệu.

**Câu 4.** Hai process `A` và `B` đều bắt đầu bằng thao tác đọc từ kênh do process kia ghi; cả hai kênh ban đầu rỗng và không có producer khác. Điều gì có thể xảy ra?

**Đáp án:** Cả hai cùng bị chặn, không process nào tới được lệnh ghi để tạo token mở đầu. Đây là deadlock trong mạng mô tả. Một token khởi tạo hoặc thay đổi thứ tự giao tiếp có thể cần thiết.

**Câu 5.** Producer ghi 200 token/giây, consumer đọc 150 token/giây. Trong một phút, số token chờ tăng xấp xỉ bao nhiêu nếu tốc độ ổn định?

**Đáp án:** `(200 - 150) × 60 = 3000` token. KPN lý thuyết cho phép kênh tăng như vậy; hệ thống thực cần giới hạn bộ nhớ hoặc cơ chế điều tiết.

**Câu 6.** Có thể thay kênh KPN không giới hạn bằng queue hữu hạn và vẫn mặc định mọi lập luận về deadlock/liveness giữ nguyên không?

**Đáp án:** **Không.** Ghi có thể bị chặn khi queue đầy, tạo phụ thuộc capacity và các chu trình chờ mới. Cần phân tích lại lịch, thứ tự đọc/ghi và backpressure.

## Ghi nhớ

- **Blocking read:** `read()` chỉ trả token khi kênh có dữ liệu; nếu rỗng, tiến trình chờ.
- **Non-blocking write:** `write(token)` nối token vào cuối kênh và không đợi reader hoặc capacity trong mô hình lý thuyết.
- **FIFO:** reader lấy token theo đúng thứ tự writer đã ghi.
- **Tính xác định:** với tiến trình xác định và kênh FIFO, lịch xen kẽ có thể thay đổi thời điểm chạy nhưng không làm đổi chuỗi kết quả của mạng theo các giả định KPN.
- **Chờ không đồng nghĩa deadlock:** deadlock cần phân tích xem còn tiến trình/nguồn nào có thể tạo token cần thiết hay không.
- **Kênh không giới hạn không đồng nghĩa bộ nhớ vô hạn ngoài đời:** producer nhanh hơn consumer có thể làm backlog tăng không giới hạn.
- **Queue hữu hạn thay đổi ngữ nghĩa vận hành:** ghi có thể bị chặn, phát sinh backpressure hoặc deadlock do buffer đầy.

Khi đọc một mạng KPN, hãy theo dõi hai thao tác ở từng tiến trình: **nó đang chờ đọc token nào, và nó có thể ghi token tiếp theo mà không đợi ai tiêu thụ không**. Hai câu hỏi này thường đủ để lần theo tiến trình thực thi, phát hiện điểm chờ và hiểu giới hạn khi chuyển mô hình lý thuyết sang hệ thống thực.
