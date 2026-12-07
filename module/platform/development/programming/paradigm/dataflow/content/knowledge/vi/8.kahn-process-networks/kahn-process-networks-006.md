# Biểu diễn mạng có phản hồi

Trong một đồ thị dataflow, các cạnh thường được vẽ theo hướng từ tác vụ tạo dữ liệu đến tác vụ tiêu thụ dữ liệu. Nếu mọi cạnh chỉ đi theo một chiều từ đầu vào tới đầu ra, đồ thị có thể là một DAG (đồ thị có hướng không chu trình). Nhưng nhiều phép tính cần **kết quả của vòng trước làm đầu vào cho vòng sau**: bộ đếm, bộ lọc có trạng thái, bộ điều khiển, thuật toán lặp, bộ tích lũy và xử lý chuỗi thời gian.

Khi đó, ta cần **mạng có phản hồi (feedback network)**: đầu ra của một phần mạng được nối trở lại đầu vào của phần mạng đó. Trong Mạng tiến trình Kahn (Kahn Process Networks, KPN), phản hồi được biểu diễn bằng các tiến trình tuần tự giao tiếp qua kênh FIFO. Một chu trình có thể hoạt động khi có dữ liệu khởi tạo phù hợp để tiến trình đầu tiên trong chu trình có thể bắt đầu.

Điểm cốt lõi là: **một cạnh phản hồi thể hiện phụ thuộc qua các vòng thực thi**. Nó không có nghĩa hai tác vụ phải đợi nhau vô hạn trong cùng một lượt. Muốn mạng khởi động và tiếp tục tiến triển, phải xác định rõ token ban đầu, quy tắc cập nhật trạng thái, thứ tự đọc/ghi và điều kiện kết thúc.

Bài học thuộc chương **Mạng tiến trình Kahn** của module `DATAFLOW_PROGRAMMING`. Nội dung tập trung vào cách biểu diễn chu trình, khởi tạo, ngữ nghĩa FIFO, tính xác định, deadlock, giới hạn buffer và hiện thực một vòng phản hồi bằng Java.

## 1. Đồ thị không chu trình và đồ thị có phản hồi

Một DAG biểu diễn các phụ thuộc theo một hướng:

```mermaid
flowchart LR
    A["Đọc dữ liệu"] --> B["Biến đổi"]
    B --> C["Tổng hợp"]
    C --> D["Ghi kết quả"]
```

Các nút có thể chạy khi đầu vào phụ thuộc đã sẵn sàng. Không có cạnh nào đưa kết quả trở lại một nút phía trước.

Với một thuật toán lặp, kết quả hiện tại có thể trở thành đầu vào của lần tính kế tiếp:

```mermaid
flowchart LR
    I["Đầu vào mới x(k)"] --> P["Process P"]
    P --> O["Đầu ra y(k)"]
    P --> D["Delay / State"]
    D -->|"Trạng thái vòng k+1"| P
```

Cạnh từ P qua Delay quay lại P tạo thành chu trình. Ta có thể mô tả phép tính:

[
y_k = f(x_k, y_{k-1})
]

Trong đó:

- (x_k) là dữ liệu mới ở vòng (k).
- (y_{k-1}) là trạng thái hoặc kết quả của vòng trước.
- (y_k) là kết quả hiện tại, đồng thời trở thành trạng thái cho vòng kế tiếp.
- (y_{-1}) hoặc (y_0) là giá trị khởi tạo, tùy quy ước đánh chỉ số.

Nếu không có trạng thái ban đầu, process không biết giá trị nào để dùng cho lần tính đầu tiên. Đó là lý do một chu trình phản hồi cần được **khởi tạo bằng token hoặc trạng thái ban đầu**.

## 2. Biểu diễn feedback bằng kênh FIFO trong KPN

Trong KPN cổ điển, mỗi process là một chương trình tuần tự xác định và các process giao tiếp qua các kênh FIFO có hướng. Đọc từ kênh rỗng sẽ chặn; ghi vào kênh là không chặn theo giả thiết kênh có dung lượng không giới hạn.

Một cách biểu diễn rõ ràng là dùng một process Delay để phát token khởi tạo trước, sau đó chuyển tiếp các giá trị được tạo ra từ vòng trước:

```mermaid
flowchart LR
    S["Source<br/>x(0), x(1), ..."] --> P["Process P<br/>y(k) = f(x(k), s(k))"]
    D["Delay<br/>seed = s(0)"] -->|"State channel"| P
    P --> O["Output<br/>y(0), y(1), ..."]
    P -->|"Feedback channel"| D
```

Mạng có bốn cạnh logic:

1. Source → P: cung cấp dữ liệu mới.
2. Delay → P: cung cấp trạng thái dùng cho vòng hiện tại.
3. P → Output: phát kết quả để downstream tiêu thụ.
4. P → Delay: gửi trạng thái mới để sử dụng ở vòng sau.

Process Delay có thể được mô tả:

```text
process Delay(seed, feedback, state):
    write(state, seed)       # Phát token khởi tạo trước

    loop:
        nextState = read(feedback)
        write(state, nextState)
```

Process P:

```text
process P(input, state, feedback, output):
    loop:
        x = read(input)
        previous = read(state)
        current = f(x, previous)
        write(output, current)
        write(feedback, current)
```

Với mỗi vòng, P lấy một dữ liệu mới và một trạng thái đã được Delay cung cấp. Sau khi tính xong, P phát kết quả và gửi nó ngược về Delay. Delay chuyển kết quả đó thành trạng thái cho vòng tiếp theo.

**Điểm quan trọng:** Delay phát seed trước khi chờ feedback. Nếu Delay cũng đợi đọc feedback trước khi ghi seed, P sẽ chờ state trong khi Delay chờ feedback; không ai tạo token đầu tiên và mạng bị deadlock ngay lúc khởi động.

## 3. Token khởi tạo phá vỡ vòng chờ như thế nào?

Xét chu trình đơn giản gồm P và Delay:

```mermaid
flowchart LR
    D["Delay"] -->|"State channel"| P["Process P"]
    P -->|"Feedback channel"| D
```

Nếu cả hai kênh đều rỗng và chương trình của mỗi process đọc trước khi ghi:

```text
P: state = read(stateChannel)
   write(feedbackChannel, transform(state))

Delay: value = read(feedbackChannel)
       write(stateChannel, value)
```

Ta có:

- P chờ token trên stateChannel.
- Delay chờ token trên feedbackChannel.
- Không có process nào có thể thực hiện lệnh ghi đầu tiên.

Đây là deadlock do thiếu token khởi tạo.

Khi Delay được khởi tạo bằng seed:

```text
stateChannel = [seed]
feedbackChannel = []
```

P có thể đọc seed, tính vòng đầu và ghi feedback. Delay nhận feedback rồi chuyển thành state tiếp theo. Chu trình bắt đầu vận hành.

### Một token có luôn đủ không?

Không. Một token khởi tạo đủ cho **mô hình một trạng thái được tiêu thụ mỗi vòng** ở ví dụ trên. Nếu process cần đọc hai token trước khi tạo đầu ra, hoặc chu trình có nhiều cạnh với quy tắc tiêu thụ khác nhau, số token và vị trí token ban đầu phải phù hợp với số lần đọc cần thiết.

Ví dụ một process cần hai giá trị state:

```text
a = read(channelA)
b = read(channelA)
write(output, combine(a, b))
```

Nếu channelA chỉ có một token và không có process nào khác có thể ghi token thứ hai trước khi process này tiếp tục, nó sẽ chờ. Vì vậy, khi thiết kế feedback, cần kiểm tra **toàn bộ thứ tự đọc/ghi và lượng token cần có**, không chỉ nhìn thấy một token ở đâu đó trên đồ thị.

## 4. Ví dụ: bộ tích lũy có phản hồi

Một bộ tích lũy cộng từng giá trị mới vào tổng trước đó:

[
s_k = s_{k-1} + x_k
]

Với seed (s_0 = 0) và đầu vào:

[
x = [3, 2, 5, 1]
]

Ta nhận được:

| Vòng | Input (x_k) | State trước (s_{k-1}) | Output/state mới (s_k) |
|---:|---:|---:|---:|
| 1 | 3 | 0 | 3 |
| 2 | 2 | 3 | 5 |
| 3 | 5 | 5 | 10 |
| 4 | 1 | 10 | 11 |

Đầu ra là ([3, 5, 10, 11]). Mỗi kết quả trở thành state của vòng kế tiếp.

```mermaid
flowchart TD
    X["Input: 3, 2, 5, 1"] --> P["Accumulator"]
    S["Seed: 0"] --> P
    P --> O["Output: 3, 5, 10, 11"]
    P --> F["Feedback state"]
    F -->|"Tổng vòng trước"| P
```

Một process tuần tự có thể giữ state bên trong biến cục bộ:

```text
process Accumulator(input, output):
    total = 0
    loop:
        x = read(input)
        total = total + x
        write(output, total)
```

Đây là cách hiện thực **state nội bộ**. Khi muốn thể hiện rõ feedback trong đồ thị, ta tách state thành kênh và process Delay như phần trước. Hai cách có thể cho cùng chuỗi kết quả; cách chọn phụ thuộc mục tiêu mô hình hóa và khả năng của runtime.

## 5. Ví dụ: trung bình trượt và số lượng token ban đầu

Không phải mọi trạng thái đều chỉ cần một giá trị. Trung bình trượt của ba phần tử cần giữ hai giá trị trước đó cùng giá trị mới:

[
m_k = rac{x_k + x_{k-1} + x_{k-2}}{3}
]

Để tính ngay từ đầu, cần xác định chính sách khởi tạo:

- **Seed lặp:** coi hai giá trị trước đầu tiên bằng một giá trị ban đầu.
- **Chờ đủ dữ liệu:** chỉ phát kết quả sau khi đã nhận đủ ba phần tử.
- **Window chưa đầy:** tính trung bình trên số phần tử hiện có, ví dụ vòng đầu chia cho 1, vòng hai chia cho 2.

Đây là những ngữ nghĩa khác nhau. Số token khởi tạo và thời điểm process được phép phát output phải phù hợp với chính sách đã chọn.

Ví dụ với chính sách chờ đủ ba phần tử, process có thể đọc ba token đầu rồi mới phát trung bình đầu tiên. Nếu mô hình feedback giữ lịch sử bằng hai state token, cần seed hai token ban đầu hoặc một process khởi tạo trạng thái tương đương.

## 6. Nhiều vòng phản hồi và các dạng trạng thái

Feedback có thể biểu diễn nhiều kiểu tính toán:

| Dạng | Công thức minh họa | Trạng thái cần giữ |
|---|---|---|
| Bộ đếm | (c_k = c_{k-1} + 1) | Một số nguyên |
| Tích lũy | (s_k = s_{k-1} + x_k) | Tổng hiện tại |
| Làm mượt EMA | (e_k = alpha x_k + (1-alpha)e_{k-1}) | Giá trị trung bình trước |
| Bộ điều khiển | (u_k = g(r_k, y_{k-1})) | Kết quả quan sát hoặc trạng thái bộ điều khiển |
| Thuật toán lặp | (z_{k+1} = F(z_k)) | Vector/trạng thái vòng trước |
| Parser giao thức | (state_k = transition(state_{k-1}, byte_k)) | Trạng thái máy hữu hạn |

Một mạng có thể có nhiều chu trình phản hồi. Mỗi chu trình phải có quy tắc khởi tạo và trao đổi token rõ ràng. Nếu hai vòng phụ thuộc lẫn nhau, cần phân tích chúng như một hệ thống tổng thể: token khởi tạo của vòng A có thể phụ thuộc vào kết quả vòng B, khiến cả mạng vẫn không khởi động.

### Feedback có điều kiện

Một process có thể chỉ phát feedback khi điều kiện thỏa mãn. Khi đó phải xác định điều gì xảy ra nếu không có token mới:

- Vòng tiếp theo có được phép tiếp tục không?
- Có phát một token giữ nguyên state không?
- Có phát tín hiệu kết thúc?
- Hay downstream phải chờ cho đến khi một sự kiện khác xuất hiện?

Nếu một process tiêu thụ một token từ mỗi vòng nhưng nhánh feedback chỉ phát token ở một số vòng, các process khác có thể bị lệch nhịp hoặc chờ vô hạn. Một giao thức token rõ ràng thường cần biểu diễn cả **giá trị**, **không có cập nhật**, và **kết thúc** nếu ba trạng thái này khác nhau về ngữ nghĩa.

## 7. Tính xác định của mạng có phản hồi

KPN có thể giữ tính xác định khi có chu trình nếu các process tuân theo ngữ nghĩa KPN: process tuần tự xác định, kênh FIFO, đọc chặn và ghi không chặn trong mô hình lý tưởng. Với cùng các luồng đầu vào và cùng token khởi tạo, các luồng output được xác định bởi logic process và thứ tự token, không phải bởi việc scheduler chạy process nào trước.

Ví dụ bộ tích lũy luôn cho ([3,5,10,11]) với cùng input và seed, dù process Source chạy nhanh hay chậm hơn Delay.

Tuy nhiên, cần phân biệt:

- **Determinism:** cùng đầu vào và seed cho cùng luồng kết quả.
- **Liveness/progress:** mạng có tiếp tục tạo kết quả hay bị chờ vô hạn.
- **Termination:** mạng có kết thúc hay tiếp tục chạy vô hạn.
- **Performance:** mạng đạt throughput/latency nào.

Một mạng có thể xác định nhưng deadlock; một mạng có thể tiến triển nhưng xử lý chậm; một mạng streaming có thể đúng và hoạt động mãi mà không có điểm kết thúc tự nhiên.

Tính xác định cũng có thể bị phá vỡ nếu process chọn nhánh theo thời điểm token đến, đọc đồng hồ hệ thống, random không được kiểm soát hoặc truy cập trạng thái chia sẻ có thứ tự phụ thuộc thread.

## 8. Phân tích deadlock và tiến triển trong chu trình

### 8.1. Deadlock do thiếu token khởi tạo

Như đã trình bày, nếu tất cả process trong chu trình đều chờ đọc trước khi ghi và không có token ban đầu, không ai khởi động được. Cách xử lý là xác định seed hoặc process khởi tạo tạo token đầu tiên.

### 8.2. Deadlock do thứ tự đọc

Một process có thể đọc kênh A trước rồi mới đọc kênh B. Nếu A không bao giờ có dữ liệu, process không thể tiếp tục để tiêu thụ dữ liệu ở B. Dữ liệu trong B có thể vẫn tích tụ.

Trong KPN, thứ tự đọc tuần tự là một phần ngữ nghĩa của process. Nếu muốn chọn bất kỳ đầu vào nào sẵn sàng, đó là một mô hình giao tiếp khác và cần đánh giá ảnh hưởng tới tính xác định.

### 8.3. Deadlock do buffer hữu hạn

KPN lý tưởng giả định kênh không giới hạn dung lượng, nên write không chặn. Khi hiện thực bằng queue có giới hạn, hai process trong chu trình có thể cùng ghi vào kênh đầy rồi chờ, không đi tới lệnh đọc để giải phóng chỗ trống.

Ví dụ:

```text
P:
    write(c, a)
    write(c, b)
    x = read(d)

Q:
    write(d, p)
    write(d, q)
    y = read(c)
```

Nếu c và d chỉ chứa được một token, P và Q có thể đều bị chặn ở lần write thứ hai. Đây là deadlock do thay đổi giả thiết buffer, không nhất thiết là deadlock của mạng KPN lý tưởng.

### 8.4. Scheduler thiếu công bằng

Một process có thể luôn sẵn sàng chạy nhưng scheduler không bao giờ cấp thời gian CPU cho nó. Mạng khi đó không tiến triển dù không có chu trình chờ dữ liệu trực tiếp. Cần phân biệt lỗi logic với chính sách lập lịch và giới hạn tài nguyên.

## 9. Kết thúc một mạng có phản hồi

Một mạng phản hồi thường được thiết kế để chạy vô hạn, ví dụ bộ điều khiển hoặc pipeline telemetry. Nhưng khi nguồn hữu hạn, phải quy định cách kết thúc.

Một cách đơn giản là dùng token kết thúc (end-of-stream) trong giao thức:

```text
Data(3), Data(2), Data(5), End
```

Khi process nhận End, nó có thể:

1. Phát End ra output để downstream biết luồng đã kết thúc.
2. Truyền End qua feedback nếu process Delay đang chờ thêm state.
3. Dừng vòng lặp theo thứ tự để không còn process chờ token không bao giờ đến.
4. Đảm bảo flush batch hoặc kết quả cuối nếu nghiệp vụ yêu cầu.

Cần cẩn thận với chu trình: nếu process đã kết thúc nhưng process khác vẫn chờ token feedback, thread có thể treo. Tín hiệu End phải được truyền qua đúng các cạnh, và mọi process phải có quy tắc xử lý nó.

Trong hệ thống thực tế, cancellation, timeout và lỗi cũng cần được truyền qua mạng. Nếu một process lỗi, các process upstream/downstream phải được đánh thức hoặc hủy; chỉ dừng một thread có thể khiến các thread khác chờ vô hạn.

## 10. Ví dụ Java 17: mạng feedback với process Delay

Ví dụ dưới đây mô phỏng bộ tích lũy:

[
s_k = s_{k-1} + x_k,quad s_{-1}=0
]

Các process chạy trên thread riêng và trao đổi qua FIFO. Process Delay phát seed trước rồi chuyển tiếp state mới cho vòng kế tiếp.

```java
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.LinkedBlockingQueue;

public class FeedbackNetworkDemo {
    record Token(long value, boolean end) {
        static Token data(long value) {
            return new Token(value, false);
        }

        static Token stop() {
            return new Token(0, true);
        }
    }

    public static void main(String[] args) throws InterruptedException {
        BlockingQueue<Token> sourceToProcess =
                new LinkedBlockingQueue<>();
        BlockingQueue<Token> stateToProcess =
                new LinkedBlockingQueue<>();
        BlockingQueue<Token> processToDelay =
                new LinkedBlockingQueue<>();
        BlockingQueue<Token> processToSink =
                new LinkedBlockingQueue<>();

        // Source: phát các giá trị mới rồi phát tín hiệu kết thúc.
        Thread source = new Thread(() -> {
            try {
                for (long value : new long[]{3, 2, 5, 1}) {
                    sourceToProcess.put(Token.data(value));
                }
                sourceToProcess.put(Token.stop());
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
            }
        }, "source");

        // Delay: phát seed trước khi chờ feedback từ Process.
        Thread delay = new Thread(() -> {
            try {
                stateToProcess.put(Token.data(0)); // Initial token.

                while (true) {
                    Token nextState = processToDelay.take();
                    stateToProcess.put(nextState);

                    if (nextState.end()) {
                        return;
                    }
                }
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
            }
        }, "delay");

        // Process: mỗi vòng đọc input và state trước đó.
        Thread process = new Thread(() -> {
            try {
                while (true) {
                    Token input = sourceToProcess.take();

                    if (input.end()) {
                        processToSink.put(Token.stop());
                        processToDelay.put(Token.stop());
                        return;
                    }

                    Token previous = stateToProcess.take();
                    long current = previous.value() + input.value();

                    processToSink.put(Token.data(current));
                    processToDelay.put(Token.data(current));
                }
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
            }
        }, "accumulator");

        source.start();
        delay.start();
        process.start();

        // Sink: đọc các kết quả theo thứ tự FIFO.
        while (true) {
            Token result = processToSink.take();
            if (result.end()) {
                break;
            }
            System.out.println(result.value());
        }

        source.join();
        process.join();
        delay.join();
    }
}
```

Lưu thành `FeedbackNetworkDemo.java`, sau đó chạy `javac FeedbackNetworkDemo.java` và `java FeedbackNetworkDemo` (Java 17 trở lên).

Kết quả dự kiến:

```text
3
5
10
11
```

**Đọc luồng thực thi:**

- Source phát các input 3, 2, 5, 1 rồi End.
- Delay ghi seed 0 vào stateToProcess ngay khi khởi động.
- Process đọc input 3 và state 0, tính 3, gửi kết quả ra Sink và gửi feedback 3.
- Delay đọc feedback 3 và chuyển thành state cho vòng kế tiếp.
- Các vòng sau lần lượt tính 5, 10 và 11.
- Khi Process nhận End, nó phát End ra Sink và Delay; Delay chuyển End sang state rồi kết thúc.

Các queue dùng `LinkedBlockingQueue` không đặt capacity tường minh, gần với giả thiết ghi không chặn của KPN trong ví dụ nhỏ. Chúng vẫn dùng bộ nhớ JVM hữu hạn, nên **không phải kênh vô hạn thật sự**. Ví dụ cũng giả định các process không gặp lỗi ngoài interrupt; hệ thống production cần truyền lỗi, cancellation, timeout và giám sát thread để tránh treo khi một process dừng bất thường.

## 11. Buffer và throughput trong mạng feedback

Trong KPN lý tưởng, ghi không chặn nên process có thể tiếp tục ghi state hoặc output. Trong hiện thực, queue có giới hạn có thể tạo backpressure. Với chu trình, backpressure có thể truyền ngược quanh vòng và ảnh hưởng toàn mạng.

Cần xem xét:

- **Số token ban đầu:** đủ để các process bắt đầu theo thứ tự đọc.
- **Số token đang lưu trong chu trình:** ảnh hưởng mức độ song song và khả năng tiến triển.
- **Capacity mỗi kênh:** tránh tăng bộ nhớ vô hạn nhưng không gây chặn sai vị trí.
- **Tốc độ process chậm nhất:** giới hạn throughput của vòng lặp.
- **Batching:** gom nhiều vòng có thể tăng throughput nhưng tăng latency và lượng state đang chờ.
- **Điểm quan sát:** queue depth, tuổi token, thời gian chờ đọc/ghi và số vòng hoàn tất.

Trong một vòng phản hồi có phụ thuộc tuần tự `s_k` vào `s_{k-1}`, các vòng không thể tính song song hoàn toàn nếu mỗi vòng cần kết quả ngay trước đó. Tuy nhiên, các nhánh độc lập khác trong cùng một vòng vẫn có thể chạy song song. Nếu thuật toán cho phép tính nhiều vòng độc lập theo block hoặc dùng kỹ thuật song song hóa khác, cần chứng minh rằng việc biến đổi không làm đổi ngữ nghĩa.

**Không nên tăng capacity vô hạn để né deadlock.** Hãy phân tích thứ tự đọc/ghi, số token khởi tạo và lượng token tối đa cần có để một chu trình tiếp tục. Nếu cần giới hạn buffer, có thể phải điều chỉnh topology, tách vòng, thêm stage lưu trữ hoặc thiết kế protocol điều tiết có chủ đích.

## 12. Phân biệt feedback state với cache và replay

Ba khái niệm này có thể cùng lưu dữ liệu nhưng mục đích khác nhau:

| Khái niệm | Mục đích | Ví dụ |
|---|---|---|
| **Feedback state** | Kết quả vòng trước làm đầu vào vòng sau | Tổng tích lũy hiện tại |
| **Cache** | Tái sử dụng kết quả đã tính để tránh tính lại | Cache thông tin khách hàng |
| **Replay log** | Phát lại sự kiện để khôi phục hoặc xử lý lại | Broker topic hoặc event log |

Feedback state là một phần của **ngữ nghĩa phép tính**: thay đổi seed hoặc state có thể làm thay đổi toàn bộ chuỗi output. Cache thường là tối ưu có thể tái tạo; replay log là nguồn lịch sử có thể phát lại. Không nên dùng cache hết hạn làm nguồn duy nhất cho trạng thái phản hồi cần chính xác.

Trong hệ thống phân tán, feedback state có thể cần checkpoint hoặc lưu bền vững. Khi phục hồi, phải khôi phục state và offset/input progress tương ứng để tránh dùng state vòng (k) với input vòng (k+1), hoặc xử lý lặp side effect.

## 13. Kiểm thử mạng có phản hồi

Một mạng feedback cần được kiểm thử cả giá trị đầu ra và khả năng tiến triển.

1. **Kiểm tra seed:** chạy với state khởi tạo khác nhau để xác nhận output đúng với công thức.
2. **Kiểm tra thứ tự:** làm chậm hoặc tăng tốc các process, bảo đảm FIFO và output không đổi.
3. **Kiểm tra thiếu token:** bỏ seed có chủ ý trong test timeout để xác nhận phát hiện deadlock.
4. **Kiểm tra nhiều token khởi tạo:** xác minh đúng chính sách khi thuật toán cần nhiều state ban đầu.
5. **Kiểm tra kết thúc:** input hữu hạn phải truyền End qua các process đang chờ.
6. **Kiểm tra lỗi:** dừng một process và xác nhận các process khác được hủy hoặc báo lỗi, không treo vô hạn.
7. **Kiểm tra buffer hữu hạn:** giảm capacity để phát hiện deadlock nhân tạo do thứ tự put/take.
8. **Kiểm tra phục hồi:** nếu có checkpoint, restart tại các điểm khác nhau và so sánh kết quả cuối.

Với phép tích lũy, một test cơ bản là kiểm tra input ([3,2,5,1]), seed 0 phải tạo ([3,5,10,11]). Sau đó thay đổi tốc độ thread và xác nhận chuỗi kết quả vẫn giữ nguyên.

## 14. Bài tập vận dụng

Một mạng KPN có Source phát dãy số (x=[2,4,1,3]), Process P tính:

[
y_k = 2x_k + y_{k-1}
]

và seed (y_{-1}=1). P gửi (y_k) ra output và gửi lại qua feedback để dùng cho vòng sau.

**Câu hỏi:**

1. Hãy tính chuỗi output.
2. Nếu không có token seed, điều gì xảy ra nếu P đọc state trước khi ghi feedback?
3. Nếu Delay phát seed hai lần nhưng P chỉ tiêu thụ một state mỗi vòng, chuyện gì có thể xảy ra?
4. Nếu queue feedback có capacity 1 và process Delay chậm, P có thể bị chặn ở đâu?
5. Vì sao thay `read(state)` bằng thao tác “lấy bất kỳ token nào sẵn sàng” có thể thay đổi tính xác định?
6. Nếu input kết thúc sau bốn phần tử, những process nào cần nhận tín hiệu End?

**Đáp án gợi ý:**

1. (y_0=2(2)+1=5); (y_1=2(4)+5=13); (y_2=2(1)+13=15); (y_3=2(3)+15=21). Output là ([5,13,15,21]).
2. P chờ state, Delay chờ feedback; không ai tạo token đầu tiên nên mạng deadlock.
3. Token dư có thể bị dùng lệch vòng, khiến state không còn tương ứng với input; cần số lượng token khởi tạo phù hợp giao thức.
4. P có thể chặn ở thao tác ghi feedback nếu queue đầy; khi đó nó không tiếp tục vòng kế tiếp. Đây là khác biệt so với ghi không chặn của KPN lý tưởng.
5. Lựa chọn theo thời điểm sẵn sàng làm thứ tự nhận phụ thuộc lịch chạy và thời gian đến, thay vì thứ tự đọc cố định của process.
6. Source kết thúc cần được truyền tới P; P phải phát End ra Sink và báo cho Delay để Delay không tiếp tục chờ feedback vô hạn.

### Ghi nhớ

**Mạng KPN có phản hồi dùng kết quả của vòng trước làm dữ liệu cho vòng sau.** Hãy biểu diễn chu trình bằng các cạnh FIFO, xác định process khởi tạo token và quy tắc cập nhật state. Token ban đầu giúp phá vòng chờ khi khởi động, nhưng chưa tự bảo đảm toàn mạng luôn tiến triển. Khi triển khai, phải kiểm tra thứ tự đọc/ghi, buffer hữu hạn, deadlock, tín hiệu kết thúc, lỗi và checkpoint để bảo toàn ngữ nghĩa của vòng phản hồi.
