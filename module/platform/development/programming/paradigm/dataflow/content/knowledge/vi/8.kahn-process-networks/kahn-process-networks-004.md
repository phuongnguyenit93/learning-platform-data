# Tính xác định khi các tiến trình đều xác định

**Kahn Process Networks (KPN)** là mô hình dataflow trong đó các tiến trình độc lập trao đổi dữ liệu qua những kênh FIFO. Một đặc điểm quan trọng của mô hình là: **nếu mỗi tiến trình đều có hành vi xác định và tuân thủ quy tắc giao tiếp của KPN, các luồng đầu ra của mạng được xác định bởi các luồng đầu vào, không phụ thuộc vào thứ tự xen kẽ mà scheduler chạy các tiến trình**.

Điều này cho phép các tiến trình chạy song song hoặc trên những máy khác nhau mà vẫn giữ cùng ngữ nghĩa dữ liệu. Tuy nhiên, tính xác định không đồng nghĩa chương trình chắc chắn kết thúc, không bao giờ deadlock, luôn chạy nhanh hay có cùng thời gian phản hồi. Để hiểu đúng, cần xem cả giả thiết về kênh, thao tác đọc/ghi, hành vi của tiến trình và tính công bằng của scheduler.

## 1. Nhắc lại mô hình Kahn Process Networks

Một KPN gồm các **process** nối với nhau bằng những **channel** có hướng. Mỗi channel trong mô hình kinh điển là một hàng đợi FIFO một người ghi và một người đọc (single-writer, single-reader). Process thực thi tuần tự bên trong nó, nhưng nhiều process khác nhau có thể chạy đồng thời.

```mermaid
flowchart LR
    A["Process A"] -->|"FIFO channel"| B["Process B"]
    A -->|"FIFO channel"| C["Process C"]
    B -->|"FIFO channel"| D["Process D"]
    C -->|"FIFO channel"| D
```

Các quy tắc giao tiếp cốt lõi:

- **Đọc có thể chặn (blocking read):** nếu channel chưa có token, process đọc phải chờ cho đến khi có dữ liệu.
- **Ghi không chặn (non-blocking write):** ghi token vào channel không phải chờ consumer lấy token.
- **FIFO:** token được đọc theo đúng thứ tự đã ghi trên channel.
- **Buffer không giới hạn trong mô hình lý thuyết:** ghi không bị chặn bởi dung lượng channel.
- **Process xác định:** với cùng các luồng đầu vào, process tạo cùng các luồng đầu ra và không chọn nhánh dựa vào thời điểm dữ liệu đến hoặc trạng thái scheduler.

Mỗi channel chuẩn có một writer và một reader. Nếu nhiều nguồn cần hội tụ, ta mô hình hóa một process merge riêng; không mặc định nhiều writer cùng ghi vào một channel sẽ có thứ tự toàn cục xác định.

## 2. "Tính xác định" có nghĩa gì?

Hãy phân biệt hai mức:

**Tính xác định của process:** một process có cùng luồng đầu vào thì tạo ra cùng luồng đầu ra. Quy tắc tính toán, thứ tự đọc và điều kiện phát token phải được xác định.

**Tính xác định của network:** khi tất cả process trong mạng đều tuân thủ mô hình, với cùng dữ liệu đầu vào, các luồng đầu ra quan sát được trên từng channel đầu ra là như nhau, dù scheduler xen kẽ các process theo những cách khác nhau.

Ví dụ, pipeline:

```mermaid
flowchart LR
    S["Source: 1, 2, 3"] --> M["Multiply by 2"]
    M --> O["Output"]
```

cho kết quả `2, 4, 6` dù scheduler chạy source nhanh rồi transform, hoặc xen kẽ source và transform từng bước. Thời điểm mỗi token xuất hiện có thể khác nhau, nhưng **chuỗi giá trị và thứ tự token trên output channel** vẫn giống nhau.

Một ví dụ với hai đầu vào: process luôn đọc một token từ A trước, sau đó một token từ B, rồi tính tổng và ghi ra C:

```text
while true:
    a = read(A)
    b = read(B)
    write(C, a + b)
```

Nếu A đã có nhiều token còn B chưa có token đầu tiên, process chờ ở `read(B)`. Nó không đổi sang đọc A thêm lần nữa chỉ vì A đang sẵn dữ liệu. Quy tắc đọc cố định này góp phần bảo đảm tính xác định; nó cũng có thể tạo hiện tượng chờ đầu vào chậm (head-of-line blocking).

## 3. Các giả thiết làm nên tính xác định của KPN

| Giả thiết | Ý nghĩa | Nếu vi phạm |
| --- | --- | --- |
| Process xác định | Hành vi chỉ phụ thuộc vào dữ liệu đã đọc và state nội bộ xác định | Cùng đầu vào có thể tạo kết quả khác |
| Đọc chặn | Process chỉ đọc khi token có sẵn; nếu chưa có thì chờ | Kiểm tra "đang có dữ liệu không" có thể khiến nhánh phụ thuộc lịch chạy |
| Ghi không chặn | Process không đợi consumer để hoàn thành thao tác ghi | Buffer hữu hạn có thể khiến process chờ và tạo deadlock mới |
| Channel FIFO | Giữ thứ tự token theo từng kênh | Đổi thứ tự có thể đổi cách ghép và kết quả |
| Buffer không giới hạn (trong mô hình) | Ghi không bị chặn bởi dung lượng kênh | Bounded buffer có thể ảnh hưởng tiến triển |
| Không chọn input theo thời điểm sẵn sàng | Process không dùng select/peek để quyết định đọc nhánh nào trước | Interleaving của scheduler có thể đổi thứ tự tiêu thụ |
| Không có nguồn bất định ngoài hợp đồng | Không phụ thuộc clock, random, shared mutable state không đồng bộ hoặc side effect không xác định | Cùng dữ liệu vẫn có thể tạo kết quả khác |

### 3.1. Không được dò xem channel đã có dữ liệu hay chưa

Trong KPN chuẩn, process không dùng thao tác kiểu:

```text
if A.isAvailable():
    x = read(A)
else:
    x = read(B)
```

Nếu A và B đều sẽ phát token, nhưng token của A đến trước hay sau tùy lịch scheduler, process có thể chọn nhánh khác nhau. Kết quả khi đó phụ thuộc **thời điểm đến**, không chỉ phụ thuộc các luồng đầu vào.

Thay vào đó, process đọc theo quy tắc xác định, ví dụ luôn đọc A rồi B. Nếu muốn hợp nhất các luồng theo thứ tự sự kiện, cần một ngữ nghĩa merge có quy tắc rõ ràng (ví dụ timestamp và watermark); không thể lấy "luồng nào đến trước thì đọc trước" rồi vẫn khẳng định kết quả không phụ thuộc lịch.

### 3.2. Không chọn ngẫu nhiên hoặc dựa vào thời gian thực

Các hành vi sau làm suy yếu giả thiết xác định nếu chúng ảnh hưởng đến đầu ra:

- Dùng `random()` để quyết định phát hoặc bỏ token.
- Dùng thời điểm hiện tại để chọn nhánh mà không đưa thời gian đó vào input của process.
- Đọc biến dùng chung được nhiều process cập nhật mà không có quy tắc đồng bộ.
- Gọi dịch vụ bên ngoài có phản hồi thay đổi nhưng không coi phản hồi đó là dữ liệu đầu vào đã được ghi nhận.
- Dùng timeout để quyết định một đầu vào "không có" rồi đi theo nhánh khác.

Nếu giá trị ngẫu nhiên, timestamp hoặc phản hồi ngoài được đưa vào như **đầu vào tường minh** và cố định cho lần chạy, process vẫn có thể xác định theo tập đầu vào mở rộng đó. Điều quan trọng là không để scheduler vô tình trở thành nguồn quyết định ngầm.

## 4. Vì sao thứ tự chạy khác nhau vẫn cho cùng kết quả?

Mỗi process KPN là một phép biến đổi xác định từ các luồng đầu vào sang các luồng đầu ra. Khi một process ghi token, token được thêm vào cuối FIFO. Khi process đọc một channel rỗng, nó dừng chờ; việc process khác chạy và ghi token chỉ làm process đang chờ **có thể tiếp tục**, không đổi thứ tự token trên channel.

Ví dụ có source A tạo `1, 2, 3` và process B nhân đôi:

**Lịch chạy thứ nhất**

```text
A: write(1), write(2), write(3)
B: read(1), write(2), read(2), write(4), read(3), write(6)
Output: 2, 4, 6
```

**Lịch chạy thứ hai**

```text
A: write(1)
B: read(1), write(2)
A: write(2)
B: read(2), write(4)
A: write(3)
B: read(3), write(6)
Output: 2, 4, 6
```

Hai lịch có interleaving khác nhau nhưng không thay đổi luồng token đầu vào của B. Vì B xác định và đọc FIFO, kết quả vẫn giống nhau. Scheduler ảnh hưởng **khi nào** process chạy, không thay đổi **quy tắc tính toán**.

### 4.1. Cách nhìn toán học: luồng và điểm bất động

Có thể xem mỗi process là một hàm trên các luồng:

\[
F : (S_1, S_2, \ldots, S_n) \mapsto (T_1, T_2, \ldots, T_m)
\]

Trong đó \(S_i\) là luồng đầu vào và \(T_j\) là luồng đầu ra. KPN dùng một miền luồng có thứ tự theo quan hệ **tiền tố**: \(s \sqsubseteq t\) nghĩa là \(s\) là tiền tố của \(t\). Một luồng dài hơn bổ sung token nhưng không sửa những token đã có.

Hàm của process trong mô hình phải **đơn điệu và liên tục** theo thứ tự thông tin này:

- **Đơn điệu:** cung cấp thêm dữ liệu đầu vào không làm process rút lại một tiền tố đầu ra đã xác định.
- **Liên tục:** mọi tiền tố hữu hạn của đầu ra có thể được xác định từ một lượng thông tin đầu vào hữu hạn thích hợp.

Kết nối các process tạo thành một hệ phương trình luồng. Ngữ nghĩa của mạng được mô tả bằng **điểm bất động nhỏ nhất (least fixed point)** của các phương trình đó. Trực giác là bắt đầu từ thông tin chưa biết/rỗng, rồi bổ sung các token mà các process có thể xác định; ta không cần biết scheduler đã chọn process nào trước để định nghĩa kết quả.

Không cần giải các phương trình này trong ứng dụng thường ngày, nhưng cách nhìn đó giải thích vì sao tính xác định là thuộc tính của **hàm process và hợp đồng channel**, không phải thứ tự thread chạy.

## 5. Tính xác định khác với fairness, liveness và termination

Đây là điểm rất dễ nhầm:

| Khái niệm | Câu hỏi | KPN có bảo đảm tự động không? |
| --- | --- | --- |
| Determinism | Cùng input có cho cùng output stream không? | Có, nếu process và network thỏa giả thiết |
| Fairness | Process đủ điều kiện có được scheduler cho chạy về lâu dài không? | Không; cần giả thiết hoặc thiết kế scheduler công bằng |
| Liveness | Hệ thống có tiếp tục tạo tiến triển thay vì bị kẹt không? | Không trong mọi network; deadlock có thể xảy ra |
| Termination | Toàn bộ network có kết thúc sau hữu hạn thời gian không? | Không; nguồn có thể vô hạn hoặc process có thể chờ mãi |
| Performance | Bao lâu thì token được phát? | Không; phụ thuộc tài nguyên, tải và scheduler |

**Tính xác định là về giá trị và thứ tự luồng kết quả; không phải lời hứa về thời gian.** Một scheduler có thể khiến process bị bỏ đói vô hạn. Khi đó output chưa được tạo ra dù ngữ nghĩa của output, nếu được tạo, vẫn xác định.

### 5.1. Fair scheduling

Một scheduler công bằng thường được hiểu là process liên tục đủ điều kiện chạy sẽ không bị bỏ đói mãi. Fairness hỗ trợ **liveness**: các thao tác có thể tiến triển sẽ có cơ hội được thực hiện. Nhưng fairness không sửa được deadlock do phụ thuộc vòng hoặc do một process chờ dữ liệu không bao giờ được tạo.

Ví dụ, nếu process P luôn sẵn sàng nhưng scheduler chỉ chạy Q và R, P không tiến triển. Nếu scheduler chuyển sang lịch công bằng, P có thể chạy; output có thể xuất hiện sớm hơn, nhưng nội dung output theo KPN vẫn như cũ.

### 5.2. Network xác định vẫn có thể deadlock

Xét vòng hai process:

```mermaid
flowchart LR
    A["Process A"] -->|"channel AB"| B["Process B"]
    B -->|"channel BA"| A
```

Nếu A bắt đầu bằng `read(BA)` và B bắt đầu bằng `read(AB)`, trong khi cả hai channel rỗng, cả hai đều chờ. Không process nào có thể phát token để mở khóa process còn lại.

Hệ thống này không có kết quả bất định; nó **không tiến triển**. Nếu thiết kế thêm token khởi đầu hoặc thay đổi thứ tự thao tác để một process có thể ghi trước, mạng có thể tiến triển. Token khởi đầu và cách đọc/ghi phải thuộc hợp đồng của network.

## 6. Vai trò của FIFO và thứ tự trong từng kênh

FIFO bảo đảm process nhận token theo thứ tự producer đã ghi:

```text
Producer: write(A), write(B), write(C)
Consumer: read() -> A
          read() -> B
          read() -> C
```

FIFO **không tạo thứ tự toàn cục giữa các channel**. Nếu P1 ghi vào A và P2 ghi vào B, KPN không tự xác định A hay B phải được quan sát trước. Khi một process cần cả hai, chính quy tắc đọc của process xác định cách ghép.

Với một process:

```text
x = read(A)
y = read(B)
write(C, combine(x, y))
```

thứ tự ghép là token đầu tiên của A với token đầu tiên của B, tiếp theo là cặp thứ hai, v.v. Đây là một quy tắc xác định nhưng không nhất thiết là quy tắc đúng cho mọi nghiệp vụ. Nếu dữ liệu cần ghép theo `orderId`, process phải lưu và ghép theo khóa thay vì giả định hai luồng luôn đồng bộ theo vị trí.

### Nhiều nguồn cùng loại

Trong KPN kinh điển, một channel có một writer. Nếu có hai source A và B, ta thường dùng process merge M:

```mermaid
flowchart LR
    A["Source A"] --> M["Merge process"]
    B["Source B"] --> M
    M --> O["Output channel"]
```

Sơ đồ này biểu diễn một process M có hai đầu vào và một đầu ra; không phải hai process MA/MB độc lập cùng ghi vào một channel. Nếu M dùng quy tắc "đọc input nào có dữ liệu trước" thì có thể tạo hành vi phụ thuộc lịch. Để giữ determinism, M cần một quy tắc xác định, ví dụ đọc lần lượt theo vòng A rồi B, hoặc ghép theo khóa/timestamp với hợp đồng đầy đủ.

## 7. Bounded buffer có thể thay đổi khả năng tiến triển

KPN lý thuyết giả định channel không giới hạn. Trong máy thật, RAM hữu hạn nên triển khai thường dùng buffer giới hạn. Khi buffer đầy, thao tác ghi có thể chặn. Điều này thay đổi giả thiết "ghi không chặn" của KPN.

Ví dụ:

```text
P1 --bounded channel A--> P2
P2 --bounded channel B--> P1

P1: write(A) rồi read(B)
P2: write(B) rồi read(A)
```

Nếu A và B đều đầy, P1 và P2 có thể cùng bị chặn ở thao tác write, không tiến tới read để giải phóng buffer. Với channel không giới hạn, tình huống chặn do đầy buffer này không xuất hiện.

**Bounded buffer không tự động làm dữ liệu trở nên ngẫu nhiên**, nhưng có thể thay đổi tập lịch thực thi có thể tiến triển và gây deadlock mà mô hình không giới hạn không có. Nếu thêm chính sách drop, overwrite hoặc reorder khi đầy, ngữ nghĩa dữ liệu có thể thay đổi trực tiếp.

Trong hệ thống thực, cần:

- Ước lượng tốc độ producer/consumer và dung lượng buffer.
- Chọn chính sách khi đầy: block, backpressure, spill ra đĩa, reject hoặc drop theo hợp đồng.
- Kiểm tra chu trình phụ thuộc và thứ tự thao tác đọc/ghi.
- Theo dõi queue depth, thời gian chờ ghi và thời gian chờ đọc.
- Kiểm thử với tải lệch, burst và consumer chậm.

Đây là nơi phải cân bằng **lý tưởng của mô hình KPN** với **giới hạn tài nguyên vật lý**.

## 8. Ví dụ Java: mô phỏng channel FIFO với đọc chặn và ghi không chặn

Java không cung cấp một lớp tên là KPN. Ta có thể mô phỏng ý tưởng cơ bản bằng `LinkedBlockingQueue` không truyền capacity: `take()` chặn khi queue rỗng, còn `offer()` không chờ consumer lấy dữ liệu. Queue này có giới hạn kỹ thuật rất lớn (`Integer.MAX_VALUE`), vì vậy chỉ là **xấp xỉ thực dụng** của channel không giới hạn trong lý thuyết; bộ nhớ máy vẫn hữu hạn.

Ví dụ dùng ba process:

1. Source phát các số 1, 2, 3 rồi gửi token kết thúc.
2. Transform đọc từng token, nhân đôi và chuyển tiếp.
3. Sink đọc và in kết quả.

```java
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.LinkedBlockingQueue;

public class KpnDeterminismDemo {
    sealed interface Message permits Data, End {}
    record Data(int value) implements Message {}
    enum End implements Message { INSTANCE }

    static void source(BlockingQueue<Message> output) {
        for (int value : new int[] {1, 2, 3}) {
            output.offer(new Data(value)); // Không chờ consumer.
        }
        output.offer(End.INSTANCE);
    }

    static void transform(
            BlockingQueue<Message> input,
            BlockingQueue<Message> output) throws InterruptedException {
        while (true) {
            Message message = input.take(); // Chờ khi channel rỗng.
            if (message == End.INSTANCE) {
                output.offer(End.INSTANCE);
                return;
            }
            Data data = (Data) message;
            output.offer(new Data(data.value() * 2));
        }
    }

    static void sink(BlockingQueue<Message> input)
            throws InterruptedException {
        while (true) {
            Message message = input.take();
            if (message == End.INSTANCE) {
                return;
            }
            Data data = (Data) message;
            System.out.println(data.value());
        }
    }

    public static void main(String[] args) throws Exception {
        BlockingQueue<Message> input = new LinkedBlockingQueue<>();
        BlockingQueue<Message> output = new LinkedBlockingQueue<>();
        ExecutorService pool = Executors.newFixedThreadPool(3);

        try {
            Future<?> sinkTask = pool.submit(() -> {
                sink(output);
                return null;
            });
            Future<?> transformTask = pool.submit(() -> {
                transform(input, output);
                return null;
            });
            Future<?> sourceTask = pool.submit(() -> {
                source(input);
                return null;
            });

            sourceTask.get();
            transformTask.get();
            sinkTask.get();
        } finally {
            pool.shutdownNow();
        }
    }
}
```

Lưu thành `KpnDeterminismDemo.java`, biên dịch và chạy trên JDK 17+:

```text
javac KpnDeterminismDemo.java
java KpnDeterminismDemo
```

Đầu ra:

```text
2
4
6
```

### Điều gì làm ví dụ có kết quả xác định?

- Source luôn phát `1, 2, 3` theo thứ tự cố định.
- Transform luôn lấy token đầu tiên của FIFO, nhân đôi và phát một token tương ứng.
- Sink luôn lấy token theo FIFO và in giá trị.
- Các process không dò queue để chọn nhánh, không dùng thời gian hoặc random để thay đổi phép tính.
- Scheduler có thể chạy source trước, transform trước hoặc xen kẽ; các chuỗi token trên channel vẫn giữ thứ tự.

Token `End` là quy ước của ví dụ để biểu diễn nguồn hữu hạn; nó là một thông điệp điều khiển được đưa vào cùng channel. Mô hình KPN cơ bản thường được mô tả bằng luồng token; cách biểu diễn kết thúc cụ thể phụ thuộc ứng dụng/runtime.

**Giới hạn:** `LinkedBlockingQueue` ở đây chỉ mô phỏng FIFO và thao tác đọc chặn/ghi không chờ trong điều kiện dung lượng còn trống. Nó không phải triển khai KPN hình thức: bộ nhớ hữu hạn, scheduler của JVM không phải fairness tuyệt đối, và chương trình chưa có giao thức phân tán hay checkpoint. Không nên thay constructor bằng queue bounded rồi mặc định mọi bảo đảm tiến triển vẫn giữ nguyên.

## 9. Tính xác định trong mạng có nhiều process

Giả sử một source phát các số, hai nhánh xử lý khác nhau, sau đó một process hợp nhất kết quả:

```mermaid
flowchart TD
    S["Source"] --> A["Process A: x * 2"]
    S --> B["Process B: x + 10"]
    A --> J["Process Join"]
    B --> J
    J --> O["Output"]
```

Sơ đồ chỉ là khái niệm; trong KPN kinh điển, nếu source cần phát một bản sao cho cả hai nhánh, nó phải thực hiện hai thao tác ghi trên hai channel. Process join phải định nghĩa cách đọc hai đầu vào. Ví dụ join luôn đọc một token từ A rồi một token từ B và phát cặp:

```text
while true:
    a = read(channelA)
    b = read(channelB)
    write(output, (a, b))
```

Nếu A và B cùng xử lý mỗi input theo cách xác định và giữ một token tương ứng cho mỗi phần tử, kết quả ghép theo vị trí được xác định. Nếu một nhánh có thể bỏ token, join có thể chờ vô hạn hoặc ghép sai cặp nghiệp vụ. Khi đó cần một quy tắc khác, ví dụ gửi ID cùng token và ghép theo ID.

Tính xác định của network dựa trên **toàn bộ hợp đồng process/channel**, không chỉ việc từng hàm riêng lẻ có vẻ thuần túy.

## 10. Các lỗi thiết kế thường gặp

| Lỗi | Vì sao có vấn đề? | Cách xử lý |
| --- | --- | --- |
| Dùng `select` để đọc channel sẵn sàng đầu tiên | Kết quả có thể phụ thuộc interleaving | Quy định thứ tự đọc hoặc merge theo khóa/thời gian xác định |
| Đọc `isEmpty()` rồi mới quyết định | Trạng thái queue thay đổi theo thời gian | Dùng blocking read theo hợp đồng hoặc đưa trạng thái vào input rõ ràng |
| Dùng random/clock trong process | Cùng input có thể tạo output khác | Đưa seed/timestamp thành input cố định nếu cần tái lập |
| Dùng shared mutable state không đồng bộ | Race condition làm thay đổi kết quả | State ownership, synchronization hoặc channel hóa cập nhật |
| Thay unbounded channel bằng bounded queue mà không phân tích | Write có thể block, tạo deadlock | Kiểm tra capacity, chu trình và chính sách backpressure |
| Cho nhiều writer cùng ghi một channel | Thứ tự liên nguồn không tự xác định | Thêm merge process có hợp đồng rõ ràng |
| Giả định deterministic đồng nghĩa không deadlock | Tính xác định không đảm bảo tiến triển | Phân tích token khởi đầu, điều kiện đọc/ghi và fairness |
| Dựa vào thứ tự thread để ghép sự kiện | Thread scheduling không phải khóa nghiệp vụ | Gắn key/sequence và join theo ngữ nghĩa |

## 11. Kiểm thử tính xác định

Một cách kiểm tra hữu ích là chạy cùng input nhiều lần với các cấu hình lập lịch khác nhau, rồi so sánh **chuỗi output theo từng channel**. Không so sánh thời gian xuất hiện hoặc log xen kẽ của nhiều process như thể đó là kết quả dữ liệu.

Checklist kiểm thử:

1. Cố định input stream, seed và các phản hồi ngoài nếu có.
2. Chạy với các mức concurrency khác nhau.
3. Tạo độ trễ khác nhau ở từng process để thay đổi interleaving.
4. So sánh giá trị và thứ tự token của từng output channel.
5. Kiểm tra process không đọc nhánh theo availability hoặc timeout.
6. Kiểm tra deadlock với channel rỗng, vòng phụ thuộc và token khởi đầu.
7. Nếu dùng bounded buffer, thử nhiều capacity và đo thời gian chờ đọc/ghi.
8. Thử retry hoặc restart để xác minh state và side effect.

Có thể bổ sung property-based test: sinh nhiều input stream hữu hạn, thực thi network theo nhiều lịch giả lập, rồi xác nhận các output stream giống nhau. Đây là cách kiểm tra tốt cho **schedule independence**, nhưng vẫn cần phân tích hợp đồng và trạng thái lỗi; một số lượng hữu hạn lần chạy không chứng minh được mọi network đều đúng.

### Phân biệt log và dữ liệu đầu ra

Nếu process A log "started" trước B ở lần chạy đầu, nhưng B log trước A ở lần chạy sau, đó không phải bằng chứng output dataflow thiếu tính xác định. Log thể hiện lịch chạy; determinism nói về luồng token theo channel và ngữ nghĩa đã định nghĩa.

## 12. Bài tập áp dụng

### Bài 1 — Đọc hai channel

Process đọc theo thứ tự `A` rồi `B`. A đã có 10 token, B chưa có token. Process có được phép đọc thêm từ A vì A đang sẵn dữ liệu không?

**Gợi ý:** Không trong KPN chuẩn. Process chờ ở thao tác đọc B; nó không dùng availability để đổi thứ tự. Đây có thể gây chờ nhưng giữ quy tắc xác định.

### Bài 2 — Lịch chạy khác nhau

Source phát `1, 2, 3`; transform nhân đôi. So sánh lịch source chạy hết trước với lịch xen kẽ source/transform. Output stream có đổi không?

**Gợi ý:** Không, nếu channel FIFO, thao tác đọc/ghi và transform xác định. Cả hai cho `2, 4, 6`; thời điểm output khác nhau.

### Bài 3 — Bounded buffer

Hai process trong vòng lặp đều ghi vào channel bounded trước khi đọc channel còn lại. Cả hai channel đều đầy. Vấn đề gì xảy ra?

**Gợi ý:** Cả hai process có thể bị block khi ghi và không tiến tới đọc để giải phóng chỗ. Đây là deadlock do bounded buffer, không phải kết quả bất định của phép tính.

### Bài 4 — Nguồn bất định

Một process chọn nhánh bằng `currentTimeMillis() % 2`. Cùng luồng token đầu vào nhưng hai lần chạy tạo output khác. Có còn thỏa giả thiết process xác định không?

**Gợi ý:** Không, nếu clock không được xem là input tường minh cố định. Hãy đưa thời điểm/seed vào input hoặc loại bỏ phụ thuộc thời gian khỏi logic.

### Bài 5 — Fairness

Một process luôn có thể chạy nhưng scheduler không bao giờ cấp CPU cho nó. Điều này có phá tính xác định của network không?

**Gợi ý:** Không làm thay đổi định nghĩa output stream, nhưng làm mất liveness. Network có thể không tạo ra các token đáng lẽ sẽ có nếu process được chạy.

## 13. Tổng kết

KPN đạt được tính xác định nhờ một hợp đồng chặt chẽ: **process xác định**, **channel FIFO**, **đọc chặn khi chưa có token**, **ghi không chặn** và **buffer không giới hạn trong mô hình lý thuyết**. Process không được chọn input theo thời điểm sẵn sàng hoặc phụ thuộc vào scheduler để quyết định kết quả.

Khi các giả thiết được giữ, cùng những luồng đầu vào sẽ tạo cùng các luồng đầu ra trên từng channel, dù lịch chạy của process khác nhau. Scheduler có thể làm thay đổi thời điểm và tốc độ phát token; fairness quyết định khả năng tiến triển; cấu trúc phụ thuộc và token khởi đầu ảnh hưởng deadlock; nguồn và điều kiện dừng quyết định termination.

Khi triển khai thực tế, bounded buffer, backpressure, shared state, retry và network failure có thể làm thay đổi hành vi vận hành. Vì vậy hãy phân biệt rõ **determinism**, **liveness**, **termination** và **performance**, đồng thời kiểm tra từng giả thiết của KPN trước khi áp dụng các bảo đảm lý thuyết vào một hệ thống chạy thật.
