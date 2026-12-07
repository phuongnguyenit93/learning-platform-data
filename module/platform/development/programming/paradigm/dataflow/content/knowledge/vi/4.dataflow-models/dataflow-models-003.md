# Mạng tiến trình Kahn (KPN)

**Mạng tiến trình Kahn (Kahn Process Networks, viết tắt KPN)** là một mô hình lập trình dataflow trong đó chương trình được tổ chức thành **các tiến trình tuần tự** giao tiếp thông qua **các kênh FIFO có hướng**. Mỗi tiến trình có thể chạy độc lập và truyền chuỗi dữ liệu cho các tiến trình khác; việc thực thi được quyết định bởi dữ liệu mà tiến trình cần đọc, thay vì một thứ tự câu lệnh toàn cục.

Điểm nổi bật của KPN là **tính xác định của các luồng kết quả**: với cùng các luồng đầu vào, mạng gồm các tiến trình xác định sẽ tạo ra cùng các luồng đầu ra về **giá trị và thứ tự**, bất kể scheduler xen kẽ các tiến trình như thế nào, miễn là các điều kiện của mô hình được giữ đúng. Điều này đặc biệt hữu ích khi thiết kế pipeline và xử lý đồng thời: ta có thể thay đổi cách lập lịch mà không phải định nghĩa lại kết quả nghiệp vụ.

Bài học nằm trong chương **Các mô hình dataflow** của module `DATAFLOW_PROGRAMMING`. KPN là một nền tảng lý thuyết quan trọng khi học đồ thị phụ thuộc, pipeline, ghép luồng, lập lịch, xử lý phân tán và so sánh cách hiện thực bằng `CompletableFuture` hoặc Reactive Streams.

## 1. Cấu trúc cơ bản của một KPN

Một mạng KPN thường được mô tả bằng đồ thị có hướng `G = (P, C)`, trong đó:

- **`P`** là tập các *process* (tiến trình): những chương trình tuần tự nhận đầu vào, thực hiện tính toán và ghi đầu ra.
- **`C`** là tập các *channel* (kênh): mỗi kênh truyền một **luồng token có thứ tự** từ đúng một producer tới đúng một consumer theo mô hình KPN cổ điển.
- **Token** là một giá trị trên kênh, ví dụ số nguyên, bản ghi, thông điệp hoặc cấu trúc dữ liệu.
- **Scheduler** quyết định khi nào và ở đâu các tiến trình được thực thi, nhưng không được thay đổi các quy tắc đọc/ghi của chúng.

Ví dụ mạng xử lý một dãy số:

```mermaid
flowchart LR
    S["Source<br/>1, 2, 3, …"] --> F["Fork"]
    F --> D["Double<br/>x × 2"]
    F --> Q["Square<br/>x × x"]
    D --> Z["Zip + Sum"]
    Q --> Z
    Z --> O["Sink<br/>3, 8, 15, …"]
```

**Cách đọc đồ thị:**

1. `Source` phát các số nguyên theo thứ tự.
2. `Fork` đọc từng số và **ghi bản sao** sang hai kênh độc lập. Vì một kênh cổ điển chỉ có một consumer, muốn hai nhánh cùng nhận mọi số phải có tiến trình nhân bản.
3. `Double` và `Square` xử lý hai luồng mà không phải chờ nhau ở từng phép tính.
4. `Zip + Sum` đọc một token từ nhánh `Double` và một token từ nhánh `Square` để tạo `2x + x²`.
5. `Sink` quan sát kết quả theo thứ tự `3, 8, 15, 24, 35, …`.

Nếu `Square` chậm hơn `Double`, các token ở kênh từ `Double` tới `Zip + Sum` có thể tích lại, nhưng **token thứ nhất luôn đi trước token thứ hai trong cùng kênh**.

## 2. Ba quy tắc tạo nên ngữ nghĩa KPN

### 2.1. Mỗi tiến trình là chương trình tuần tự xác định

Bên trong một process có thể dùng `if`, `while`, tính toán và trạng thái cục bộ. Với cùng chuỗi dữ liệu đọc từ các đầu vào, process phải cho ra cùng chuỗi dữ liệu ghi ra đầu ra. Process không được âm thầm dựa vào các yếu tố ngẫu nhiên hoặc thời điểm scheduler chạy để thay đổi thứ tự phát dữ liệu.

Các tiến trình có thể chạy đồng thời, nhưng không chia sẻ trạng thái thay đổi tùy ý ngoài các kênh được mô hình hóa. Nếu cần trạng thái, mỗi tiến trình có thể giữ **trạng thái riêng**, biến đổi nó theo các token nhận được và gửi kết quả qua kênh.

### 2.2. Đọc kênh khi rỗng sẽ chặn

Thao tác `read(channel)` lấy token **đầu hàng đợi**. Nếu kênh trống, process chờ cho đến khi có token; nó không tự bỏ qua phép đọc để chạy bước phụ thuộc tiếp theo.

```text
process Sum(a, b, out):
    loop:
        x = read(a)         # Nếu a rỗng: chờ
        y = read(b)         # Nếu b rỗng: chờ
        write(out, x + y)
```

Ở ví dụ này, process **chủ động đọc `a` trước `b`** theo thứ tự chương trình đã viết. Nó không tự chọn “kênh nào đến trước thì lấy kênh đó”. Việc lựa chọn theo mức độ sẵn sàng có thể khiến kết quả phụ thuộc thời điểm và cần ngữ nghĩa khác với KPN xác định cổ điển.

### 2.3. Ghi kênh không chặn trong mô hình lý tưởng

Mỗi kênh là một FIFO có khả năng chứa **không giới hạn số token theo giả thiết lý thuyết**. Vì thế `write(channel, token)` không phải đợi consumer đọc bớt token. Tiến trình có thể tiếp tục tính toán sau khi đã ghi.

```text
process Double(input, output):
    loop:
        x = read(input)      # Có thể chặn
        write(output, 2*x)   # Lý tưởng: không chặn
```

Cần phân biệt **quy tắc lý thuyết** với **thực tế triển khai**: bộ nhớ vật lý luôn hữu hạn. Một hàng đợi Java không đặt capacity tường minh cũng không phải FIFO vô hạn đúng nghĩa toán học. Khi thêm buffer giới hạn, ta đã thay đổi một phần ngữ nghĩa vận hành và có thể phát sinh chặn khi ghi.

| Thao tác | KPN lý tưởng | Ý nghĩa |
|---|---|---|
| `read(c)` khi có token | Lấy token cũ nhất trong `c` | Giữ đúng thứ tự FIFO |
| `read(c)` khi `c` rỗng | **Chặn** process đang đọc | Chờ dữ liệu, không đọc giá trị giả |
| `write(c, x)` | Ghi `x` rồi tiếp tục, **không chặn** | Giả định kênh có dung lượng vô hạn |
| Đọc từ nhiều kênh | Theo **thứ tự lệnh đọc** của process | Không tự chọn kênh đến nhanh hơn |
| Giao tiếp process với process | Qua các kênh điểm–điểm | Không cần bộ nhớ chia sẻ tùy ý |

## 3. Vì sao KPN có kết quả xác định dù chạy song song?

Xét hai lịch chạy hợp lệ của mạng `Fork → Double/Square → Zip`:

```text
Lịch 1: Fork(1), Double(1), Square(1), Zip(1),
        Fork(2), Double(2), Square(2), Zip(2), ...

Lịch 2: Fork(1), Fork(2), Square(1), Square(2),
        Double(1), Double(2), Zip(1), Zip(2), ...
```

Cả hai lịch, nếu các tiến trình có cơ hội thực thi và không thất bại, đều tạo:

```text
Double: 2, 4, 6, 8, 10, ...
Square: 1, 4, 9, 16, 25, ...
Zip:    3, 8, 15, 24, 35, ...
```

Lý do:

- Mỗi process đọc đúng **thứ tự FIFO** của từng kênh.
- Mỗi process có logic xác định, nên cùng input sẽ tạo cùng output.
- Tốc độ chạy chỉ làm thay đổi **lúc nào** một token xuất hiện, không làm đổi **token nào** đứng trước token nào trong kênh.
- Process dùng thứ tự đọc do chương trình định nghĩa; không dùng thời điểm đến để quyết định chọn nhánh.

Kết quả này là dạng trực giác của **nguyên lý xác định Kahn**. Về mặt toán học, mỗi process có thể được mô tả như một hàm biến đổi các luồng đầu vào thành các luồng đầu ra, có tính **đơn điệu và liên tục theo thứ tự tiền tố luồng**. Khi các hàm được nối thành mạng, ngữ nghĩa của mạng được xác định bởi **điểm bất động bé nhất** của hệ phương trình luồng.

Có thể hiểu “tiền tố” đơn giản như sau: luồng `[1, 2]` là tiền tố của `[1, 2, 3]`. Một process KPN đúng nghĩa không được dựa vào thông tin về những token **chưa xuất hiện trong tiền tố** để sửa lại token đã phát ra. Điều đó giúp bảo toàn kết quả khi các phần của luồng đến ở các thời điểm khác nhau.

**Giới hạn của phát biểu:** Tính xác định chỉ nói về **các luồng kết quả**, không bảo đảm chương trình luôn kết thúc, luôn đủ bộ nhớ hoặc luôn đạt thông lượng mong muốn. Scheduler thiếu công bằng có thể khiến một process mãi không được chạy. Các side effect bên ngoài (ghi log nhiều thread, gọi dịch vụ ngoài, thời gian hệ thống) cũng không tự trở nên xác định chỉ vì đồ thị được vẽ theo kiểu KPN.

## 4. Ghép luồng, thứ tự đọc và tính xác định

Một bài toán thường gặp là kết hợp hai nguồn dữ liệu. Với KPN, process có thể định nghĩa quy tắc đọc theo chương trình:

```text
process Zip(a, b, out):
    loop:
        x = read(a)
        y = read(b)
        write(out, (x, y))
```

Nếu các luồng là:

```text
a: 10, 20, 30, ...
b:  1,  2,  3, ...
```

thì output là `(10,1), (20,2), (30,3), …`, bất kể một kênh đến nhanh hơn kênh kia. Nếu `b` chậm, process `Zip` chờ; nó không hoán đổi cặp dữ liệu.

Đối chiếu với mô hình `merge whichever arrives first`:

```text
if a has data before b:
    output next token from a
else:
    output next token from b
```

Nếu chọn kênh theo **thời điểm token đến**, thứ tự đầu ra có thể phụ thuộc lịch chạy. Đây là một phép **merge không xác định** trong trường hợp tổng quát, không giữ nguyên giả thiết về process xác định của KPN cổ điển. Muốn vẫn có đầu ra xác định, cần định nghĩa quy tắc hoàn toàn dựa trên dữ liệu, chẳng hạn ghép theo khóa, số thứ tự hoặc timestamp có chính sách tie-break rõ ràng và bảo đảm đủ thông tin trước khi ra quyết định.

### Nối nhánh và nhân bản dữ liệu

```mermaid
flowchart LR
    S["Source"] --> F["Fork"]
    F --> A["Process A"]
    F --> B["Process B"]
```

`Fork` là process đọc từng token rồi viết vào hai kênh riêng biệt. Nó khác với việc cho hai consumer cạnh tranh `take()` trên cùng một queue: nếu chia chung một hàng đợi, mỗi token có thể chỉ đến **một trong hai** consumer, làm thay đổi ngữ nghĩa thành phân phối công việc.

KPN cổ điển dùng kênh **một writer, một reader** để tránh nhập nhằng quyền đọc và thứ tự; fan-out phải được mô hình hóa bằng node `Fork`, còn fan-in bằng node ghép có quy tắc đọc rõ ràng.

## 5. Mạng KPN có thể có vòng phản hồi

KPN không bắt buộc toàn bộ đồ thị phải là DAG. Có thể có **chu trình** để biểu diễn trạng thái hoặc phép tính lặp.

```mermaid
flowchart LR
    I["Seed<br/>token khởi tạo"] --> A["Update"]
    A -->|"Giá trị mới"| F["Delay / feedback"]
    F -->|"Giá trị vòng sau"| A
    A --> O["Output"]
```

Ví dụ: một process cập nhật bộ đếm từ giá trị hiện tại và gửi giá trị tiếp theo vào kênh phản hồi. Để bắt đầu, mạng cần có **token khởi tạo** hoặc process tạo giá trị ban đầu. Nếu mọi process trong chu trình đều đòi `read()` trước khi bất kỳ process nào `write()`, mạng sẽ chờ vĩnh viễn.

```text
# Không có token ban đầu:
P: x = read(from_Q); write(to_Q, x + 1)
Q: y = read(from_P); write(to_P, y)

# P đợi Q; Q đợi P => deadlock.
```

Một sơ đồ có chu trình **không tự động là sai**. Điều quyết định là có khả năng phát token khởi tạo, quy tắc cập nhật trạng thái và lịch chạy có thể tiến triển hay không. Cần phân biệt deadlock do logic (không tiến trình nào có thể tạo token cần thiết) với trạng thái chờ hợp lệ của một pipeline đang đợi dữ liệu bên ngoài.

## 6. Hai loại deadlock phải phân biệt

### 6.1. Deadlock do thiếu dữ liệu thực sự

Trong ví dụ `P` và `Q` đều đọc trước khi ghi, hai kênh ban đầu rỗng. Kể cả khi kênh có dung lượng vô hạn, không ai viết token đầu tiên. Đây là **deadlock theo phụ thuộc dữ liệu**.

### 6.2. Deadlock nhân tạo do giới hạn buffer

Xét hai process sau với các kênh `c` và `d` ban đầu rỗng:

```text
P:
    write(c, 1)
    write(c, 2)
    x = read(d)

Q:
    write(d, 10)
    write(d, 20)
    y = read(c)
```

Trong **KPN lý tưởng** (ghi không chặn), P và Q có thể ghi đủ hai token rồi đọc từ kênh kia: không có vòng chờ chỉ vì bộ đệm đầy.

Nếu hiện thực `c` và `d` bằng queue **dung lượng 1** và `write` bằng `put` có thể chặn, thứ tự xảy ra có thể là:

1. P ghi `1` vào `c`, Q ghi `10` vào `d`.
2. P thử ghi token thứ hai vào `c` và chờ vì `c` đầy.
3. Q thử ghi token thứ hai vào `d` và chờ vì `d` đầy.
4. Không process nào đi tới lệnh `read` để giải phóng chỗ trống.

Kết quả là **deadlock do buffer hữu hạn**, dù mạng theo giả thiết KPN với FIFO vô hạn có thể tiếp tục. Đây là lý do một kỹ thuật hiện thực hóa queue hữu hạn thông thường **không tự động giữ được mọi thuộc tính tiến triển của KPN lý thuyết**.

```mermaid
flowchart LR
    P["P"] -->|"c: đầy, P chờ ghi"| Q["Q"]
    Q -->|"d: đầy, Q chờ ghi"| P
```

Thực tế có thể cần phân tích lịch thực thi, cấp phát buffer hợp lý, cơ chế phát hiện deadlock hoặc quy tắc thiết kế mạng để bảo đảm tiến triển. Không nên mặc định “chỉ cần tăng buffer” luôn giải quyết được mọi trường hợp.

## 7. KPN khác gì backpressure trong Reactive Streams?

Quy tắc cơ bản của KPN lý thuyết là **đọc chặn, ghi không chặn**. Vì kênh có sức chứa vô hạn theo mô hình, không có cơ chế backpressure bắt buộc làm producer chậm lại khi consumer chậm. Nếu producer tạo nhanh hơn consumer trong thời gian dài, số token đang chờ có thể tăng không giới hạn về mặt mô hình.

Reactive Streams lại định nghĩa **demand**: `Subscriber` cấp quyền nhận thông qua `Subscription.request(n)`; `Publisher` chỉ được phát `onNext` trong giới hạn demand còn lại. Đây là cơ chế phối hợp tốc độ theo downstream.

| Khía cạnh | KPN cổ điển | Reactive Streams |
|---|---|---|
| Mục tiêu mô hình | Diễn đạt mạng process xác định trên các luồng FIFO | Giao thức truyền phần tử bất đồng bộ với backpressure |
| Kênh | FIFO điểm–điểm, lý tưởng dung lượng vô hạn | Quan hệ Publisher–Subscriber với demand |
| Khi không có dữ liệu để đọc | `read` chặn process | Publisher có thể chưa phát; subscriber nhận tín hiệu sau |
| Khi consumer chậm | Producer có thể tiếp tục ghi, backlog tăng | Demand có thể giới hạn việc phát đến subscriber |
| Cơ chế phát | Process `write` vào kênh | Publisher gọi `onNext` theo demand |
| Tính xác định | Có theo các điều kiện KPN | Giao thức **không tự bảo đảm** kết quả xác định giữa nhiều nguồn |
| Vòng phản hồi | Có thể mô hình hóa với trạng thái và khởi tạo phù hợp | Phụ thuộc toán tử và cách xử lý demand/vòng lặp |

`CompletableFuture` lại là công cụ biểu diễn **một kết quả tương lai** và quan hệ phụ thuộc giữa các tác vụ. Nó tiện cho DAG tác vụ hữu hạn nhưng **không phải** hiện thực đầy đủ của KPN: không có sẵn kênh FIFO token vô hạn, thao tác đọc chặn chuyên biệt hay quy tắc process stream của KPN.

Có thể kết hợp các kỹ thuật: dùng các process logic gần với KPN, dùng hàng đợi hữu hạn để quản lý bộ nhớ và sử dụng backpressure để ổn định hệ thống. Khi đó cần nói rõ **đã thay đổi giả thiết lý thuyết nào**, nhất là nếu xét tính tiến triển và điều kiện xảy ra deadlock.

## 8. Ví dụ Java: mô phỏng mạng KPN bằng FIFO

Ví dụ dưới đây hiện thực mạng **Source → Fork → Double/Square → Zip+Sum → Sink** bằng Java 17+. Mỗi process chạy trên một thread, các kênh dùng `LinkedBlockingQueue`.

**Lưu ý quan trọng:** `LinkedBlockingQueue` không truyền capacity vào constructor có giới hạn mặc định rất lớn (`Integer.MAX_VALUE`), nhưng bộ nhớ thực tế vẫn hữu hạn. Đây là **bản mô phỏng phục vụ học tập**, không phải chứng minh rằng Java có kênh FIFO vô hạn hay rằng chương trình không bao giờ bị giới hạn tài nguyên.

```java
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.LinkedBlockingQueue;
import java.util.function.IntUnaryOperator;

public class KahnNetworkDemo {
    // Dùng token riêng cho tín hiệu kết thúc, tránh trùng với dữ liệu số.
    record Token(int value, boolean end) {
        static Token data(int value) { return new Token(value, false); }
        static Token done() { return new Token(0, true); }
    }

    @FunctionalInterface
    interface ProcessBody {
        void run() throws InterruptedException;
    }

    static Thread process(String name, ProcessBody body) {
        Thread thread = new Thread(() -> {
            try {
                body.run();
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
            }
        }, name);
        thread.start();
        return thread;
    }

    static Thread map(String name,
                      BlockingQueue<Token> input,
                      BlockingQueue<Token> output,
                      IntUnaryOperator operation) {
        return process(name, () -> {
            while (true) {
                Token token = input.take();       // Đọc chặn khi kênh rỗng.
                if (token.end()) {
                    output.put(Token.done());     // Truyền tín hiệu kết thúc.
                    return;
                }
                output.put(Token.data(operation.applyAsInt(token.value())));
            }
        });
    }

    public static void main(String[] args) throws InterruptedException {
        BlockingQueue<Token> sourceToFork = new LinkedBlockingQueue<>();
        BlockingQueue<Token> forkToDouble = new LinkedBlockingQueue<>();
        BlockingQueue<Token> forkToSquare = new LinkedBlockingQueue<>();
        BlockingQueue<Token> doubleToZip = new LinkedBlockingQueue<>();
        BlockingQueue<Token> squareToZip = new LinkedBlockingQueue<>();
        BlockingQueue<Token> zipToSink = new LinkedBlockingQueue<>();

        Thread source = process("source", () -> {
            for (int i = 1; i <= 5; i++) {
                sourceToFork.put(Token.data(i));
            }
            sourceToFork.put(Token.done());
        });

        Thread fork = process("fork", () -> {
            while (true) {
                Token token = sourceToFork.take();
                forkToDouble.put(token); // Mỗi nhánh có kênh riêng.
                forkToSquare.put(token);
                if (token.end()) return;
            }
        });

        Thread doubleWorker = map(
                "double", forkToDouble, doubleToZip, x -> x * 2);
        Thread squareWorker = map(
                "square", forkToSquare, squareToZip, x -> x * x);

        Thread zip = process("zip", () -> {
            while (true) {
                // Đọc theo thứ tự cố định, không chọn nhánh đến sớm nhất.
                Token a = doubleToZip.take();
                Token b = squareToZip.take();

                if (a.end() || b.end()) {
                    if (a.end() != b.end()) {
                        throw new IllegalStateException(
                                "Hai luồng có số phần tử không khớp");
                    }
                    zipToSink.put(Token.done());
                    return;
                }
                zipToSink.put(Token.data(a.value() + b.value()));
            }
        });

        // Main thread đóng vai trò Sink, đọc tuần tự từ kênh cuối.
        while (true) {
            Token token = zipToSink.take();
            if (token.end()) break;
            System.out.println(token.value());
        }

        source.join();
        fork.join();
        doubleWorker.join();
        squareWorker.join();
        zip.join();
    }
}
```

Lưu thành `KahnNetworkDemo.java`, sau đó chạy:

```bash
javac KahnNetworkDemo.java
java KahnNetworkDemo
```

Kết quả dự kiến:

```text
3
8
15
24
35
```

**Phân tích các thành phần:**

- Mỗi `process(...)` là một worker tuần tự, độc lập với thứ tự scheduler chạy các worker còn lại.
- `sourceToFork`, `forkToDouble`, `forkToSquare`, `doubleToZip`, `squareToZip`, `zipToSink` đều là các kênh FIFO **một producer, một consumer**.
- `take()` chặn khi kênh rỗng và tương ứng với thao tác **blocking read** của KPN.
- `put()` trên `LinkedBlockingQueue` không đặt capacity tường minh gần với **non-blocking write** trong bài tập hữu hạn này, nhưng không đạt được giả thiết vô hạn của KPN toán học.
- `Fork` nhân bản token sang hai kênh. `Zip` đọc theo thứ tự cố định của chương trình nên kết quả ghép không phụ thuộc nhánh nào nhanh hơn.
- `Token.done()` là **quy ước kết thúc** bổ sung của ví dụ. KPN lý thuyết thường nói về luồng hữu hạn hoặc vô hạn; việc đóng kênh và báo lỗi cần được đặc tả cụ thể trong hệ thống hiện thực.

Trong ví dụ học tập, lỗi không được truyền đầy đủ giữa các thread và việc xử lý hủy chưa hoàn chỉnh. Một hệ thống production cần kênh lỗi, timeout/cancellation, giới hạn memory, chính sách giám sát và cách dừng toàn mạng khi một process thất bại. Nếu thiếu các cơ chế đó, `Sink` có thể chờ vô hạn sau khi một process chết trước khi gửi token kết thúc.

## 9. Điểm mạnh và giới hạn của KPN

### 9.1. Điểm mạnh

**Tách logic khỏi lịch chạy.** Vì output xác định theo các giả thiết, ta có thể thay đổi số thread hoặc vị trí chạy process để cải thiện tài nguyên mà vẫn giữ logic dữ liệu.

**Dễ cấu trúc pipeline.** Một process có thể tập trung vào phép biến đổi rõ ràng, giao tiếp chỉ qua FIFO. Sơ đồ giúp phát hiện các nhánh độc lập và vị trí fan-in/fan-out.

**Tự nhiên cho streaming và phép tính lặp.** Một process có thể đọc, tính toán rồi ghi dần mà không chờ hoàn thành toàn bộ luồng; mạng có thể dùng feedback được khởi tạo đúng.

**Có cơ sở hình thức để suy luận.** Khái niệm hàm trên luồng và tính xác định giúp phân biệt lỗi logic với sự khác biệt chỉ do lịch chạy.

### 9.2. Giới hạn

**Bộ nhớ vô hạn là giả thiết trừu tượng.** Trong triển khai thực tế, producer chạy nhanh có thể khiến backlog tăng đến cạn bộ nhớ. Giới hạn buffer có thể gây deadlock nhân tạo nếu không thiết kế cẩn thận.

**Tính xác định không đồng nghĩa với hiệu năng tốt.** Một nhánh chậm làm các nút downstream đợi. Một process đọc sai thứ tự có thể phải chờ ở kênh rỗng dù kênh khác đã có dữ liệu.

**Không có bảo đảm tiến triển tự động.** Vòng lặp không có token khởi tạo, scheduler không công bằng hoặc lỗi process vẫn có thể khiến mạng không tạo thêm kết quả.

**Không mô tả đủ side effect ngoài mạng.** Đọc đồng hồ, truy vấn dữ liệu thay đổi, gọi API ngẫu nhiên hay cập nhật cùng tài nguyên từ nhiều process có thể phá vỡ giả thiết đầu vào/xử lý xác định. Các phụ thuộc nghiệp vụ và giao dịch vẫn phải được quy định riêng.

**Phân tán làm tăng vấn đề vận hành.** Khi kênh đi qua mạng, còn phải tính serializer, partition, thời gian truyền, mất kết nối, retry, xử lý trùng lặp và bảo đảm giao hàng. Mô hình KPN không mặc nhiên cung cấp exactly-once hay lưu dữ liệu bền vững.

## 10. So sánh KPN với một số mô hình gần kề

| Mô hình | Điểm nổi bật | Khác biệt cần nhớ |
|---|---|---|
| **KPN** | Process tuần tự xác định, FIFO, đọc chặn, ghi không chặn trong lý thuyết | Dễ lý luận về tính xác định; buffer lý tưởng không giới hạn |
| **Synchronous Dataflow (SDF)** | Tốc độ tiêu thụ/phát token mỗi lần kích hoạt thường được biết trước, cố định | Có thể phân tích lịch chạy và dung lượng bộ đệm tĩnh trong các đồ thị phù hợp |
| **CSP / rendezvous channels** | Giao tiếp đồng bộ; gửi và nhận phối hợp tại điểm rendezvous | Thao tác gửi có thể chặn; một số ngôn ngữ cho phép lựa chọn nhiều sự kiện |
| **Actor model** | Actor nhận message, giữ trạng thái riêng, gửi message cho actor khác | Ngữ nghĩa mailbox, thứ tự và khả năng xác định phụ thuộc hệ thống actor |
| **Reactive Streams** | Publisher phát bất đồng bộ theo nhu cầu `request(n)` | Tập trung vào giao thức backpressure; không mặc định bảo đảm kết quả xác định |
| **`CompletableFuture`** | Phụ thuộc giữa các kết quả một lần | Phù hợp DAG tác vụ; không phải kênh FIFO dòng token liên tục theo mặc định |

SDF hữu ích khi tính toán theo khối có tốc độ token đã biết; KPN phù hợp diễn đạt các mạng process đọc và ghi số lượng token động theo logic. Hai mô hình có quan hệ chặt chẽ trong nghiên cứu dataflow, nhưng không nên đánh đồng các giả thiết lập lịch và buffer.

## 11. Cách thiết kế một mạng KPN có thể kiểm tra được

Khi muốn dùng tư duy KPN cho pipeline thực tế, có thể đi theo trình tự sau:

1. **Vẽ đồ thị process và kênh.** Mỗi cạnh ghi rõ producer, consumer, kiểu token và chính sách thứ tự FIFO.
2. **Mô tả từng process như chương trình tuần tự.** Ghi rõ thứ tự `read` giữa các kênh, điều kiện `write`, trạng thái cục bộ và quy tắc kết thúc.
3. **Đảm bảo mỗi kênh có một writer và một reader.** Dùng process `Fork` để sao chép luồng; dùng process `Zip`, `Map` hoặc `Join` với quy tắc đọc cụ thể để ghép.
4. **Kiểm tra tính xác định.** Nếu kết quả phụ thuộc “token nào đến trước”, thời gian hiện tại, random hoặc side effect ngoài kênh, phải làm rõ hoặc thay đổi thiết kế.
5. **Phân tích deadlock.** Với chu trình, xác định token ban đầu; với queue có giới hạn, xét thêm tình huống cả hai phía đều chờ `put`.
6. **Đặt giới hạn vận hành.** Xác định dung lượng queue, giám sát backlog, tốc độ producer/consumer, phương án chặn nguồn, retry và hủy.
7. **Thử nhiều lịch chạy.** Tăng hoặc giảm thời gian xử lý các nhánh, kiểm tra đầu ra giữ nguyên và mạng không chờ vô hạn ở trường hợp đã định nghĩa.

**Một phép thử hữu ích:** Cho `Double` xử lý nhanh và `Square` xử lý chậm rồi đổi ngược lại. Với cùng dãy đầu vào, thứ tự output phải luôn là `3, 8, 15, 24, 35`. Nếu đổi tốc độ mà các giá trị khác đi, hãy tìm thao tác chọn theo thời điểm đến, sai kênh hoặc trạng thái chia sẻ không được mô hình hóa.

## 12. Bài tập vận dụng

Xét mạng sau:

```mermaid
flowchart LR
    S["Source: 1, 2, 3"] --> F["Fork"]
    F --> A["A: x + 10"]
    F --> B["B: x × 3"]
    A --> Z["Zip: a - b"]
    B --> Z
    Z --> O["Output"]
```

Giả sử mỗi process đều xác định, `Fork` gửi toàn bộ số sang từng nhánh theo đúng thứ tự, `Zip` đọc một token từ A rồi một token từ B. Cả hai kênh FIFO không giới hạn và scheduler công bằng.

**Câu hỏi:**

1. Output của mạng là gì?
2. Nếu A xử lý ba token trước khi B bắt đầu xử lý token đầu tiên, output có đổi không?
3. Nếu thay `Zip` bằng toán tử lấy “token nào đến trước” rồi phát ngay ra output, tính xác định có còn được bảo đảm không?
4. Vì sao hai consumer đọc trực tiếp cùng một queue đầu ra của `Source` không tương đương với `Fork`?
5. Nếu A và B đều `put` hai token trước khi đọc từ nhau trên queue dung lượng 1, có thể có hiện tượng gì?

**Gợi ý đáp án:**

1. A phát `11, 12, 13`; B phát `3, 6, 9`; `Zip` phát `8, 6, 4`.
2. Không. FIFO bảo đảm cặp token tương ứng không đổi; chỉ thời gian tạo kết quả có thể đổi.
3. Không bảo đảm. Thứ tự phát có thể phụ thuộc vào lịch chạy và tốc độ mỗi nhánh, nếu không có quy tắc dữ liệu xác định khác.
4. Hai consumer cạnh tranh `take` sẽ chia các token theo lịch thực thi, trong khi `Fork` chủ động nhân bản để **cả hai nhánh** cùng nhận mọi token.
5. Cả hai có thể chờ ghi token thứ hai và không đi tới lệnh đọc, gây **deadlock nhân tạo do buffer hữu hạn**, dù cách ghi không chặn của KPN lý tưởng không mắc vòng chờ đó.

### Ghi nhớ

**KPN kết hợp các process tuần tự xác định bằng kênh FIFO điểm–điểm: đọc khi rỗng thì chặn, ghi không chặn trong mô hình lý tưởng.** Nhờ quy tắc đó, giá trị và thứ tự các luồng kết quả không phụ thuộc lịch xen kẽ thực thi, với điều kiện các process và đầu vào giữ tính xác định. Khi chuyển KPN vào hệ thống thực, cần đặc biệt chú ý **buffer hữu hạn, deadlock, tốc độ producer/consumer, feedback và xử lý lỗi**, vì các giả thiết lý thuyết không tự trở thành bảo đảm vận hành.
