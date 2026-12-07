# Phân biệt chờ dữ liệu, bế tắc và không kết thúc trong mạng tiến trình Kahn

Trong lập trình dataflow, một tiến trình thường chỉ có thể tiếp tục khi dữ liệu cần thiết đã sẵn sàng. Vì vậy, việc một worker tạm dừng để chờ dữ liệu không tự động là lỗi. Tuy nhiên, nếu mọi tiến trình đều chờ lẫn nhau và không còn cách nào tạo ra dữ liệu cần thiết, mạng có thể rơi vào **bế tắc (deadlock)**. Một trường hợp khác là hệ thống vẫn thực thi nhưng không bao giờ đạt trạng thái kết thúc mong muốn; đó là **không kết thúc (nontermination)**, có thể do xử lý vô hạn, vòng lặp không tiến triển hoặc một tiến trình liên tục tạo công việc mới.

Bài thuộc chương **Mạng tiến trình Kahn** của module **DATAFLOW_PROGRAMMING**. Ta dùng mô hình Kahn Process Network (KPN) để phân tích điều kiện đọc/ghi trên kênh FIFO, tính sống của pipeline, lập lịch và ảnh hưởng của buffer. Các nguyên tắc này cũng hữu ích khi triển khai bằng Java, **CompletableFuture**, hàng đợi và Reactive Streams.

## 1. Mạng tiến trình Kahn hoạt động như thế nào?

Một Kahn Process Network gồm các **process** độc lập giao tiếp qua các **channel FIFO có hướng**. Mỗi process thực hiện một phép tính tuần tự; nó đọc dữ liệu từ các channel đầu vào và ghi dữ liệu vào các channel đầu ra.

~~~mermaid
flowchart LR
    S["Source process"] -->|"FIFO channel"| T["Transform process"]
    T -->|"FIFO channel"| F["Filter / route process"]
    F -->|"FIFO channel"| K["Sink process"]
~~~

Các đặc trưng quan trọng của mô hình KPN cổ điển:

- **Channel có thứ tự FIFO:** token được đọc theo thứ tự đã ghi.
- **Đọc có chặn (blocking read):** nếu channel rỗng, process gọi đọc phải chờ cho đến khi có token.
- **Ghi không chặn trong mô hình lý tưởng:** channel có dung lượng không giới hạn, nên ghi token không phải đợi consumer đọc.
- **Process xác định (deterministic):** với cùng chuỗi input, process tạo cùng chuỗi output; kết quả quan sát được của mạng không phụ thuộc lịch chạy hợp lệ trong mô hình chuẩn.
- **Thực thi đồng thời:** nhiều process có thể chạy song song, nhưng việc đọc/ghi qua channel quyết định khi nào chúng có thể tiến lên.

KPN lý tưởng dùng channel không giới hạn để mô hình hóa ngữ nghĩa. Khi triển khai thật, buffer thường hữu hạn vì bộ nhớ hữu hạn. Điều đó bổ sung khả năng producer bị chặn khi buffer đầy và có thể tạo ra các dạng deadlock do dung lượng. Cần tách hai ngữ nghĩa này khi phân tích.

### 1.1. Process đọc dữ liệu theo kiểu tuần tự

Một process có thể được mô tả bằng pseudocode:

~~~text
process Double:
    while true:
        x = input.read()       // block nếu channel rỗng
        output.write(2 * x)    // không block trong KPN lý tưởng
~~~

Nếu input đang rỗng, Double không có dữ liệu để tính và chuyển sang trạng thái chờ. Khi producer ghi token tiếp theo, process có thể tiếp tục. Trạng thái chờ này là hành vi bình thường, không phải deadlock.

## 2. Ba khái niệm cần phân biệt

| Khái niệm | Điều gì xảy ra? | Có thể tự phục hồi khi có input mới? | Có phải lỗi chắc chắn? |
| --- | --- | --- | --- |
| **Chờ dữ liệu (waiting/blocking)** | Một process chưa thể đọc vì channel đầu vào rỗng | Có, nếu producer còn có thể ghi | Không |
| **Bế tắc (deadlock)** | Các process cần dữ liệu để tiến lên nhưng không process nào có thể tạo dữ liệu đó; mạng không còn bước tiến hợp lệ | Không, nếu không có tác nhân ngoài có thể phá trạng thái chờ | Có, đối với mục tiêu tiến triển của mạng |
| **Không kết thúc (nontermination)** | Mạng tiếp tục thực thi hoặc chờ mãi nhưng không đạt điều kiện kết thúc yêu cầu | Tùy nguyên nhân; có thể vẫn phát output | Không nhất thiết; stream vô hạn có thể là thiết kế đúng |

Điểm phân biệt nằm ở **khả năng còn bước tiến trong tương lai** và **điều kiện kết thúc mà hệ thống kỳ vọng**.

- Chờ dữ liệu là trạng thái cục bộ: process này chưa có token.
- Deadlock là trạng thái toàn cục: không có process nào có thể thực hiện bước tiếp theo để phá sự phụ thuộc hiện tại.
- Nontermination là thuộc tính về hành vi dài hạn: hệ thống không đạt trạng thái kết thúc. Nó có thể bị deadlock, chạy vòng lặp vô hạn, hoặc liên tục tạo ra output.

Do đó, deadlock thường là một nguyên nhân dẫn tới nontermination, nhưng **không phải mọi nontermination đều là deadlock**.

## 3. Chờ dữ liệu: trạng thái bình thường của pipeline

Giả sử source phát một token mỗi giây, còn transform tiêu thụ ngay khi token đến:

~~~mermaid
sequenceDiagram
    participant S as Source
    participant Q as FIFO channel
    participant T as Transform
    S->>Q: token A
    Q->>T: read A
    Note over T: Xử lý A
    Note over Q,T: Channel rỗng; T chờ token tiếp theo
    S->>Q: token B
    Q->>T: read B
    Note over T: Tiếp tục xử lý B
~~~

Ở khoảng giữa token A và token B, Transform đang chặn tại thao tác read. Đây là **idle wait**: nó không có việc để làm cho đến khi source phát thêm dữ liệu.

### 3.1. Điều kiện để gọi là chờ hợp lệ

Một trạng thái chờ thường là bình thường nếu:

1. Channel rỗng vì producer chưa tạo token tiếp theo.
2. Producer vẫn đang chạy, đang chờ một sự kiện bên ngoài hoặc có lịch phát dữ liệu rõ ràng.
3. Hệ thống có thể tiến triển khi điều kiện đầu vào xuất hiện.
4. Thời gian chờ phù hợp với SLA hoặc timeout của ứng dụng.
5. Các process khác vẫn có thể hoạt động, hoặc toàn mạng đang idle có chủ đích để chờ nguồn bên ngoài.

Ví dụ: pipeline đọc cảm biến có thể chờ cảm biến phát mẫu tiếp theo. Nếu cảm biến phát mỗi 10 giây, việc process chờ 9 giây là hành vi bình thường.

### 3.2. Chờ một channel không chứng minh cả mạng bị deadlock

Một process có thể chờ inputA, trong khi process khác vẫn xử lý inputB, source vẫn phát heartbeat hoặc timer có thể tạo dữ liệu. Để kết luận deadlock, phải xét toàn bộ dependency và khả năng có nguồn ngoài làm thay đổi trạng thái.

Cần phân biệt:
- **Waiting:** một process bị chặn.
- **Idle network:** mọi process tạm thời không chạy, nhưng một nguồn ngoài vẫn có thể gửi dữ liệu.
- **Deadlocked network:** không có bước tiến nào có thể xảy ra theo mô hình và điều kiện hiện tại.

Một hệ thống không có dữ liệu đầu vào trong thời gian dài có thể là idle hợp lệ hoặc lỗi mất nguồn. Timeout/health check giúp phân biệt tình trạng vận hành, nhưng timeout tự nó không phải định nghĩa toán học của deadlock.

## 4. Deadlock: mọi tiến trình chờ một điều không thể xuất hiện

Xét hai process A và B:

- A phải đọc token từ channel B_to_A trước khi ghi token vào A_to_B.
- B phải đọc token từ channel A_to_B trước khi ghi token vào B_to_A.
- Ban đầu cả hai channel đều rỗng.

~~~mermaid
flowchart LR
    A["Process A"] -->|"A_to_B: rỗng"| B["Process B"]
    B -->|"B_to_A: rỗng"| A
    A -.->|"đang chờ read B_to_A"| A
    B -.->|"đang chờ read A_to_B"| B
~~~

A chờ token từ B; B chờ token từ A. Không ai có thể thực hiện lệnh ghi đầu tiên. Nếu không có source ngoài hoặc thao tác can thiệp có thể đưa token vào một trong hai channel, trạng thái này là deadlock.

### 4.1. Chuỗi phụ thuộc gây bế tắc

Có thể biểu diễn quan hệ chờ bằng đồ thị:

~~~mermaid
flowchart LR
    A["A chờ token từ B"] --> B["B chờ token từ C"]
    B --> C["C chờ token từ A"]
    C --> A
~~~

Một chu trình trong đồ thị chờ là dấu hiệu cần điều tra. Tuy nhiên, **chỉ thấy chu trình kết nối trong đồ thị dataflow chưa đủ kết luận deadlock**. Nếu một channel đã có token, một process có thể tiến lên và phá chu trình. Cần xem trạng thái token, thứ tự thao tác đọc và khả năng phát dữ liệu.

### 4.2. Các nguyên nhân phổ biến

- **Vòng phụ thuộc thiếu token khởi tạo:** process trong chu trình đều chờ dữ liệu do process kế tiếp tạo.
- **Sai thứ tự đọc:** process đọc một channel trước, trong khi token cần thiết lại đang nằm ở channel khác mà process chỉ đọc sau.
- **Nhánh không bao giờ phát:** consumer đợi output từ nhánh đã kết thúc hoặc bị bỏ qua.
- **Lỗi làm mất khả năng phát dữ liệu:** producer đã thất bại nhưng consumer vẫn chờ token.
- **Buffer hữu hạn bị đầy:** producer bị chặn khi ghi; consumer lại đang chờ dữ liệu từ một channel khác.
- **Tài nguyên hoặc lock:** process có token nhưng không lấy được thread, lock hoặc kết nối cần thiết; đây là dạng deadlock ở tầng triển khai, không chỉ ở channel KPN.

### 4.3. Deadlock do buffer hữu hạn khác với deadlock KPN lý tưởng

KPN cổ điển giả định channel không giới hạn, vì vậy ghi không block do đầy buffer. Khi triển khai bằng queue hữu hạn, có thể xảy ra:

~~~mermaid
flowchart LR
    A["A"] -->|"queue X đầy"| QX["Bounded X"]
    QX --> B["B"]
    B -->|"đang chờ queue Y"| QY["Bounded Y"]
    QY --> A
~~~

Giả sử cả X và Y đều đầy. A đang cố ghi thêm vào X và chỉ đọc Y sau khi ghi xong; B đang cố ghi thêm vào Y và chỉ đọc X sau khi ghi xong. A không thể ghi vì B chưa đọc X; B không thể ghi vì A chưa đọc Y. Cả hai bị block trên write nên không ai giải phóng được chỗ trống. Đây là **deadlock do backpressure/dung lượng** được thêm vào khi hiện thực hóa KPN hữu hạn.

Khi chuyển từ mô hình unbounded sang bounded, cần kiểm tra lại tính tiến triển. Một lịch chạy hợp lệ trong mô hình lý tưởng chưa chắc còn hợp lệ khi buffer hữu hạn.

## 5. Nontermination: hệ thống không đạt điểm kết thúc

**Nontermination** nghĩa là quá trình không đạt trạng thái kết thúc mong muốn. Có nhiều kiểu khác nhau.

### 5.1. Infinite productive stream

Một source phát dữ liệu liên tục, các process xử lý và sink tiếp tục nhận:

~~~mermaid
flowchart LR
    S["Sensor source"] --> T["Transform"]
    T --> A["Aggregate"]
    A --> O["Dashboard"]
    O -.->|"cập nhật liên tục"| O
~~~

Mạng không kết thúc vì stream được thiết kế chạy liên tục. Nhưng nó **có tiến triển** và tạo output. Đây là nontermination hợp lệ đối với hệ thống giám sát thời gian thực.

### 5.2. Livelock: chạy nhưng không tiến gần mục tiêu

Livelock là một dạng không tiến triển trong khi các thành phần vẫn hoạt động. Ví dụ hai process liên tục gửi tín hiệu “thử lại” cho nhau, hoặc router phát một token qua vòng lặp nhưng không bao giờ tạo output cuối.

~~~mermaid
flowchart LR
    A["A: retry"] --> B["B: reject and return"]
    B --> A
    B -.-> O["Không bao giờ tới output mong muốn"]
~~~

Khác deadlock:
- Deadlock: các process bị chặn, không còn hành động có thể chạy.
- Livelock: process vẫn chạy, tạo hoạt động, nhưng không đạt tiến triển hữu ích.
- Infinite productive stream: process vẫn chạy và tạo output hữu ích liên tục; đây có thể là mục tiêu đúng.

### 5.3. Silent divergence

Một process có thể tính toán vô hạn trong nội bộ mà không đọc hay ghi token:

~~~text
process Compute:
    x = 0
    while true:
        x = expensiveFunction(x)
        // Không đọc input, không phát output, không kết thúc
~~~

Nếu process không block trên channel mà dùng CPU liên tục, nó không phải deadlock do chờ dữ liệu. Nó là **divergence** hoặc nontermination của phép tính. Nếu vòng lặp không thay đổi trạng thái hữu ích, có thể gọi là livelock hoặc infinite loop tùy hành vi.

### 5.4. Không kết thúc do thiếu điều kiện dừng

Một pipeline xử lý hữu hạn nhưng không phát tín hiệu hoàn tất, không đóng channel hoặc không kết thúc worker có thể chờ mãi ở sink. Đây có thể là lỗi giao thức kết thúc, khác với deadlock do chu trình dữ liệu.

Ví dụ: source đã đọc hết file nhưng quên phát EndOfInput; downstream tiếp tục chờ token mới. Nếu hệ thống dùng một marker kết thúc hoặc completion signal, nó phải được truyền và xử lý nhất quán trên mọi nhánh.

## 6. Bảng chẩn đoán: đang chờ, deadlock hay nontermination?

| Quan sát | Chờ dữ liệu hợp lệ | Deadlock | Nontermination/livelock |
| --- | --- | --- | --- |
| Process đang block trên read? | Có thể có | Thường có với mọi process liên quan | Không nhất thiết |
| Có process tạo token/đầu vào trong tương lai? | Có thể có | Không có trong trạng thái hiện tại | Có thể có |
| Có hành động tiếp theo khả dụng? | Có, khi token tới | Không | Có thể có liên tục |
| CPU usage | Thường thấp | Thường thấp | Có thể cao hoặc thấp |
| Output hữu ích | Có thể đang tạm ngừng | Không còn output tiến triển | Có thể có hoặc không |
| Cách xử lý | Chờ, kiểm tra nguồn và timeout | Tìm chu trình chờ, thiếu token, lỗi producer | Tìm vòng lặp, điều kiện dừng, tiến triển và output |
| Có thể là hành vi đúng? | Có | Thường không đối với mục tiêu hiện tại | Có, nếu stream vô hạn được thiết kế |

Không nên kết luận chỉ dựa trên CPU:
- CPU thấp có thể là idle chờ dữ liệu, deadlock hoặc chờ I/O.
- CPU cao có thể là tính toán hợp lệ, livelock hoặc vòng lặp vô hạn.
- Một deadlock do lock có thể xuất hiện dù channel vẫn còn token.

### 6.1. Cây quyết định chẩn đoán

~~~mermaid
flowchart TD
    A["Pipeline không tạo output mong đợi"] --> B{"Có process đang chạy hoặc phát token?"}
    B -->|"Có"| C{"Có tiến triển hữu ích?"}
    C -->|"Có"| D["Đang xử lý / stream tiếp tục"]
    C -->|"Không"| E["Điều tra livelock hoặc vòng lặp"]
    B -->|"Không"| F{"Có process bị block chờ input?"}
    F -->|"Không"| G["Kiểm tra hoàn tất, scheduler, lỗi hoặc resource"]
    F -->|"Có"| H{"Producer còn có thể tạo token?"}
    H -->|"Có"| I["Waiting / idle hợp lệ hoặc nguồn chậm"]
    H -->|"Không"| J["Điều tra deadlock hoặc producer đã kết thúc"]
~~~

Cây quyết định là hướng điều tra, không phải bộ chứng minh tự động. Đặc biệt, việc xác định “producer còn có thể tạo token” cần xem trạng thái nguồn, timer, message broker, external input và lỗi vận hành.

## 7. Ví dụ KPN: chờ dữ liệu bình thường

Xét source và transform:

~~~text
Source:
    write(10)
    wait 1 second
    write(20)
    wait 1 second
    write(30)
    close output

Double:
    while input has next token:
        x = input.read()
        output.write(2 * x)

Sink:
    while output has next token:
        print(output.read())
~~~

Khi source đang đợi một giây giữa hai lần phát, Double có thể bị block trên input.read(). Đây là waiting bình thường. Khi source ghi token tiếp, Double tiếp tục và sink nhận output.

Nếu source đóng channel đúng cách và downstream nhận được tín hiệu kết thúc, các process có thể hoàn tất bình thường. Trong một KPN thực tế, cách biểu diễn đóng channel phụ thuộc runtime; mô hình token cổ điển không bắt buộc dùng một giá trị sentinel cụ thể.

## 8. Ví dụ KPN: deadlock do thiếu token khởi tạo

Xét hai process tuần tự:

~~~text
Process A:
    x = read(B_to_A)
    write(A_to_B, x + 1)

Process B:
    y = read(A_to_B)
    write(B_to_A, y + 1)
~~~

Cả hai channel ban đầu rỗng. A block ở read(B_to_A). B block ở read(A_to_B). Không process nào có thể thực hiện lệnh write. Không có nguồn ngoài đưa token vào. Đây là deadlock.

### 8.1. Cách sửa

Một cách là cấp token khởi tạo cho một channel:

~~~text
Initial state:
    B_to_A = [0]
    A_to_B = []

A đọc 0 -> ghi 1 vào A_to_B
B đọc 1 -> ghi 2 vào B_to_A
A đọc 2 -> ghi 3 vào A_to_B
...
~~~

Mạng nay có thể tiến triển vô hạn và tạo token. Nhưng nó vẫn **không kết thúc** nếu không có điều kiện dừng; điều đó có thể là hành vi mong muốn của feedback loop. Nếu mục tiêu là xử lý hữu hạn, phải thêm điều kiện dừng hoặc tín hiệu kết thúc.

Một giải pháp khác là thay đổi thứ tự hoặc thiết kế process khởi tạo để một bên phát token trước khi đọc. Việc sửa phải phù hợp ngữ nghĩa nghiệp vụ; không nên thêm token giả tùy tiện nếu token đó không đại diện trạng thái hợp lệ.

## 9. Ví dụ Java: BlockingQueue mô phỏng channel KPN

Java **BlockingQueue** giúp minh họa process đọc chặn khi queue rỗng. Để gần với KPN lý tưởng, ví dụ dùng **LinkedBlockingQueue** không đặt capacity, nên ghi không block do đầy buffer (vẫn có thể gặp giới hạn bộ nhớ hoặc lỗi tài nguyên của tiến trình).

~~~java
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.LinkedBlockingQueue;

public class KpnWaitingExample {
    private static final int END = Integer.MIN_VALUE;

    public static void main(String[] args) throws InterruptedException {
        BlockingQueue<Integer> input = new LinkedBlockingQueue<>();
        BlockingQueue<Integer> output = new LinkedBlockingQueue<>();

        Thread transform = new Thread(() -> {
            try {
                while (true) {
                    int value = input.take(); // block nếu input rỗng
                    if (value == END) {
                        output.put(END);
                        return;
                    }
                    output.put(value * 2);
                }
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        });

        Thread sink = new Thread(() -> {
            try {
                while (true) {
                    int value = output.take();
                    if (value == END) {
                        return;
                    }
                    System.out.println("Output: " + value);
                }
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        });

        transform.start();
        sink.start();

        // Transform có thể đang chờ ở input.take().
        input.put(10);
        input.put(20);
        input.put(30);
        input.put(END);

        transform.join();
        sink.join();
    }
}
~~~

Output:

~~~text
Output: 20
Output: 40
Output: 60
~~~

input.take() chặn khi chưa có token, nhưng producer vẫn có thể ghi token tiếp theo. Marker END chỉ là quy ước kết thúc của ví dụ; trong ứng dụng thực, nên dùng một kiểu message có phân biệt dữ liệu và completion để tránh sentinel va chạm với giá trị nghiệp vụ.

### 9.1. Minh họa deadlock bằng hai process

Ví dụ sau cố ý tạo hai queue rỗng và hai thread đều đọc trước khi ghi:

~~~java
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.LinkedBlockingQueue;

public class KpnDeadlockExample {
    public static void main(String[] args) throws InterruptedException {
        BlockingQueue<Integer> aToB = new LinkedBlockingQueue<>();
        BlockingQueue<Integer> bToA = new LinkedBlockingQueue<>();

        Thread a = new Thread(() -> {
            try {
                int value = bToA.take(); // không có token khởi tạo
                aToB.put(value + 1);
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        });

        Thread b = new Thread(() -> {
            try {
                int value = aToB.take(); // không có token khởi tạo
                bToA.put(value + 1);
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        });

        a.start();
        b.start();

        a.join();
        b.join(); // main cũng chờ mãi nếu không có can thiệp
    }
}
~~~

Hai thread đều ở trạng thái chờ vì take() trên queue rỗng. Không có thread nào có thể ghi token đầu tiên. Chương trình chỉ thoát nếu có can thiệp bên ngoài như interrupt, hoặc sửa protocol để tạo token khởi tạo. Ví dụ này cố ý không có timeout để thể hiện deadlock; **không chạy trực tiếp trong một tiến trình quan trọng**.

## 10. Nontermination và liveness trong hệ thống thực tế

Để phân tích hệ thống, cần phân biệt hai thuộc tính:

- **Safety:** điều xấu không xảy ra, ví dụ không ghép sai token hoặc không phát kết quả vi phạm hợp đồng.
- **Liveness:** điều tốt cuối cùng xảy ra, ví dụ mọi đơn hợp lệ cuối cùng được xử lý hoặc mọi task kết thúc trong giới hạn.

Một pipeline có thể giữ safety nhưng mất liveness: nó không tạo dữ liệu sai, nhưng một số event cứ chờ mãi. Ngược lại, một pipeline có thể luôn tạo output nhưng vi phạm safety nếu ghép sai khóa.

### 10.1. Các dạng nontermination

| Dạng | Hành vi | Ví dụ |
| --- | --- | --- |
| Infinite productive execution | Vẫn xử lý và phát output hữu ích | Sensor stream chạy vô hạn |
| Livelock | Có hoạt động nhưng không tiến triển mục tiêu | Hai node retry/đẩy token qua lại |
| Silent divergence | Một process tính mãi không đọc/ghi | Vòng lặp CPU vô hạn |
| Waiting forever | Process chờ điều kiện không bao giờ đến | Chờ completion marker bị mất |
| Deadlock | Mọi bước cần thiết đều bị khóa bởi dependency chờ | A đợi B, B đợi A |
| Resource starvation | Một process liên tục không được cấp tài nguyên | Scheduler ưu tiên task khác mãi |

Deadlock là một trường hợp không tiến triển; starvation cũng có thể làm một phần mạng không bao giờ tiến triển dù các phần khác vẫn hoạt động. Chúng cần phương pháp chẩn đoán khác nhau.

### 10.2. Liveness cần giả định về môi trường

Một process đang chờ token chỉ có thể được đảm bảo tiếp tục nếu producer được đảm bảo phát token, scheduler được đảm bảo cấp CPU, và tài nguyên cần thiết vẫn sẵn sàng. Các giả định này thường được gọi là giả định công bằng (fairness) hoặc giả định môi trường.

Ví dụ:
- Scheduler không bao giờ chọn process A dù A luôn sẵn sàng: starvation.
- Producer bị mất kết nối nhưng hệ thống vẫn chờ token: waiting forever.
- Hai process cùng chờ token của nhau: deadlock.
- Source phát liên tục, sink xử lý liên tục: productive nontermination.

Vì vậy, chỉ từ cấu trúc đồ thị không phải lúc nào cũng chứng minh được liveness. Cần xem cả quy tắc process, nguồn dữ liệu và scheduler.

## 11. Phân biệt deadlock do dữ liệu với deadlock do tài nguyên

Trong implementation, một process có thể bị block vì nhiều lý do. Hãy xác định chính xác đối tượng nó đang chờ:

| Đang chờ | Ví dụ | Hướng điều tra |
| --- | --- | --- |
| Token trên input channel | take() trên queue rỗng | Producer, token khởi tạo, thứ tự đọc |
| Chỗ trống trên output channel | put() trên bounded queue đầy | Consumer, buffer, backpressure |
| Lock/monitor | Chờ mutex do process khác giữ | Lock ownership, lock ordering |
| Future/task | future.join() chưa hoàn thành | Dependency graph, executor starvation |
| Thread/worker | Task sẵn sàng nhưng không được lập lịch | Pool size, queue, fairness |
| I/O hoặc external response | Chờ database/API | Timeout, connection pool, retry |

Một deadlock do Future.join() trong một executor nhỏ có thể xảy ra dù graph dependency không có chu trình logic: tất cả worker thread đang chặn chờ các future con được xếp vào cùng pool nhưng không còn thread rảnh để chạy. Đây là **thread-pool starvation deadlock**.

### 11.1. Ví dụ starvation do executor

Giả sử một thread duy nhất chạy task cha. Task cha tạo task con vào cùng executor rồi gọi join():

~~~java
ExecutorService pool = Executors.newSingleThreadExecutor();

CompletableFuture<Integer> parent = CompletableFuture.supplyAsync(() -> {
    CompletableFuture<Integer> child =
        CompletableFuture.supplyAsync(() -> 42, pool);
    return child.join(); // parent giữ thread duy nhất và chờ child
}, pool);
~~~

Task cha chiếm worker duy nhất và chờ child. Child nằm trong queue nhưng không thể chạy vì không còn worker. Đây là ví dụ điển hình của starvation do blocking wait trong executor. Có thể sửa bằng cách dùng composition bất đồng bộ thay vì block:

~~~java
CompletableFuture<Integer> parent =
    CompletableFuture.supplyAsync(() -> "start", pool)
        .thenCompose(ignored ->
            CompletableFuture.supplyAsync(() -> 42, pool)
        );
~~~

Đoạn sửa không bắt worker cha giữ thread trong khi đợi kết quả child. Trong ứng dụng thực, vẫn cần quản lý executor, exception và cancellation.

## 12. Buffer hữu hạn, backpressure và tiến triển

KPN lý tưởng dùng FIFO không giới hạn. Nhưng hệ thống thực phải giới hạn bộ nhớ. Khi buffer đầy, producer có thể bị chặn ở write; khi buffer rỗng, consumer bị chặn ở read.

~~~mermaid
flowchart LR
    P["Producer"] --> Q["Bounded queue"]
    Q --> C["Consumer"]
    Q -.->|"đầy: producer chờ"| P
    C -.->|"rỗng: consumer chờ"| Q
~~~

Backpressure là cơ chế điều tiết để producer không vượt khả năng tiêu thụ của downstream. Nó giúp tránh tăng bộ nhớ vô hạn, nhưng cần thiết kế cẩn thận:

- Giới hạn capacity và xác định ai bị block khi đầy.
- Tránh chu trình mà mỗi process đang giữ một tài nguyên/buffer và chờ tài nguyên/buffer khác.
- Không chặn thread điều phối trong khi chờ một future phụ thuộc cùng pool.
- Có timeout và cancellation cho external I/O.
- Theo dõi queue depth, thời gian block read/write, số task in-flight và tiến độ token.
- Chọn drop/reject/coalesce chỉ khi nghiệp vụ cho phép mất dữ liệu.

**Buffer lớn không tự chữa deadlock logic.** Nó có thể trì hoãn thời điểm đầy, nhưng nếu không có token khởi tạo cho chu trình đọc, tăng capacity không tạo ra token mà process đang chờ.

### 12.1. Deadlock do thứ tự đọc và cách thiết kế

Giả sử process cần token từ A và B. Nếu API bắt buộc đọc A trước, nó có thể block dù B đã có token. Nếu token A chỉ có thể được tạo sau khi process tiêu thụ B, có thể tạo dependency vòng do thứ tự đọc.

Một số cách thiết kế:
- Tái cấu trúc process để tránh vòng phụ thuộc.
- Bảo đảm token khởi tạo cho feedback loop.
- Sử dụng primitive đồng bộ/merge phù hợp với ngữ nghĩa thay vì tự chọn luồng theo kiểu non-blocking poll.
- Chia process thành các actor nhỏ với input/output contract rõ ràng.
- Nếu dùng buffer hữu hạn, kiểm tra capacity cần thiết cho lịch thực thi.

Trong KPN chuẩn, process đọc tuần tự theo chương trình; không thể tùy ý dùng thao tác “thử đọc xem channel nào có dữ liệu” mà không thay đổi mô hình ngữ nghĩa.

## 13. Chẩn đoán từ telemetry và trace

Khi pipeline không tạo output, hãy thu thập dữ liệu trước khi kết luận:

1. **Process state:** process nào running, blocked-read, blocked-write, failed, cancelled?
2. **Channel state:** queue rỗng/đầy, số token vào/ra, token cũ nhất đang chờ?
3. **Dependency:** process đang chờ channel nào, producer tương ứng còn sống không?
4. **Scheduler:** worker có rảnh không, task nào chiếm hết pool?
5. **Progress:** output counter có tăng theo thời gian không?
6. **Time:** thời gian block read/write có vượt SLA không?
7. **Errors:** producer hoặc consumer đã fail nhưng downstream còn chờ không?
8. **Resource:** lock, connection pool, memory, CPU, thread có bị cạn không?

Một bảng quan sát đơn giản:

| Metric | Ý nghĩa |
| --- | --- |
| process_blocked_read_total | Số lần process phải chờ input |
| process_blocked_write_total | Số lần process phải chờ output capacity |
| channel_queue_depth | Số token đang đợi |
| channel_oldest_token_age | Tuổi token cũ nhất trong buffer |
| process_last_progress_timestamp | Thời điểm process cuối cùng đọc/ghi hữu ích |
| task_in_flight | Số tác vụ đang thực thi/chờ kết quả |
| output_rate | Tốc độ phát dữ liệu |
| dead_letter_total | Số event bị cách ly |

Tên metric chỉ là gợi ý. Cần tránh gắn orderId hoặc key có cardinality rất cao vào label metric; dùng structured log hoặc trace để truy vết từng sự kiện.

### 13.1. Câu hỏi điều tra theo thứ tự

- Có process nào vẫn tạo token không?
- Process chờ đang đọc channel nào?
- Producer của channel đó đang chạy, đã hoàn tất hay bị lỗi?
- Có chu trình chờ giữa các process không?
- Buffer có đầy khiến producer bị block không?
- Worker pool có task đang chờ chính task con của nó không?
- Có output hữu ích hay chỉ có retry/vòng lặp?
- Hệ thống có điều kiện kết thúc rõ ràng và tín hiệu completion được truyền tới sink không?

## 14. Thực hành: phân loại tình huống

| Tình huống | Phân loại phù hợp | Lý do |
| --- | --- | --- |
| Consumer chờ 1 giây, source phát token mỗi giây | Waiting bình thường | Producer sẽ tạo input tiếp |
| A đợi B, B đợi A, hai channel rỗng và không có source ngoài | Deadlock | Không có process nào tạo token đầu tiên |
| Sensor stream phát mẫu liên tục, dashboard liên tục cập nhật | Productive nontermination | Không kết thúc nhưng vẫn tiến triển hữu ích |
| Hai worker liên tục gửi lại cùng thông điệp, không hoàn tất nghiệp vụ | Livelock | Có hoạt động nhưng không đạt mục tiêu |
| Một vòng while(true) tính toán và không đọc/ghi | Silent divergence | Process chạy mãi mà không tiến triển dataflow |
| Source đã kết thúc nhưng không phát completion marker, sink chờ mãi | Waiting forever / lỗi giao thức kết thúc | Downstream không biết input đã hết |
| Tất cả worker trong pool block ở join(), future con chờ trong queue | Thread-pool starvation deadlock | Không còn worker chạy task con |
| Producer block vì bounded queue đầy, consumer chờ một token ở queue khác trong chu trình | Deadlock do bounded buffer | Chu trình chờ tài nguyên/buffer |

## 15. Bài tập tự luyện

**Bài 1 — Waiting hay deadlock?**

Process Normalize chờ input từ Source. Source đang đọc file mạng chậm nhưng vẫn hoạt động và có timeout 30 giây. Có thể kết luận deadlock không?

*Gợi ý:* Chưa. Đây có thể là waiting hợp lệ. Theo dõi tiến độ source, thời gian chờ và timeout; nếu source fail mà không báo lỗi/đóng channel, downstream có thể chờ vô hạn.

**Bài 2 — Thiếu token khởi tạo**

A đọc B_to_A rồi ghi A_to_B. B đọc A_to_B rồi ghi B_to_A. Cả hai queue rỗng. Điều kiện nào khiến đây là deadlock?

*Gợi ý:* Không có process hoặc tác nhân ngoài nào có thể ghi token vào một trong hai queue; cả A và B bị block ở read và không còn bước tiến.

**Bài 3 — Nontermination có phải lỗi?**

Một KPN đọc sự kiện sensor và phát cảnh báo suốt thời gian thiết bị hoạt động. Chương trình không bao giờ tự kết thúc. Có phải lỗi không?

*Gợi ý:* Không nhất thiết. Đây là stream vô hạn có output hữu ích; cần có cơ chế dừng có kiểm soát khi shutdown hoặc khi nguồn kết thúc.

**Bài 4 — Livelock hay productive stream?**

Hai process liên tục chuyển một token RETRY qua lại mà không thay đổi payload, không tạo kết quả. Phân loại?

*Gợi ý:* Livelock: có hoạt động và token chuyển động, nhưng không đạt tiến triển nghiệp vụ.

**Bài 5 — Buffer có giải quyết được chu trình đọc rỗng không?**

Tăng capacity của hai queue trong ví dụ A đợi B, B đợi A từ 10 lên 10.000. Điều đó có giải quyết deadlock ban đầu không?

*Gợi ý:* Không. Cả hai queue vẫn rỗng và không ai có thể ghi token đầu tiên. Cần token khởi tạo hoặc thay đổi dependency.

**Bài 6 — Executor starvation**

Một thread pool có một worker. Task cha chạy trên worker, tạo task con vào cùng pool rồi gọi join(). Vì sao task con không chạy được?

*Gợi ý:* Task cha đang giữ worker duy nhất trong khi chờ; task con chỉ nằm trong queue. Dùng composition bất đồng bộ như thenCompose thay cho blocking join() trong worker.

**Bài 7 — Chọn metric**

Pipeline có output dừng tăng. Hãy nêu ít nhất bốn thông tin cần quan sát trước khi kết luận deadlock.

*Gợi ý:* Process state, channel queue depth, blocked read/write, producer health, worker availability, last progress time, lỗi và output rate.

## Kết luận

**Chờ dữ liệu** là trạng thái bình thường khi một process chưa có token và producer vẫn có thể tạo dữ liệu. **Deadlock** xảy ra khi các dependency chờ tạo thành trạng thái không còn bước tiến khả dụng; chu trình trong đồ thị chỉ là dấu hiệu cần kiểm tra token và thứ tự đọc. **Nontermination** là việc không đạt điều kiện kết thúc, có thể là stream vô hạn có ích, livelock, silent divergence, starvation hoặc deadlock.

Khi xây dựng mạng tiến trình Kahn, hãy xác định token khởi tạo, quy tắc đọc/ghi, vòng đời source, tín hiệu kết thúc, dung lượng buffer và fairness của scheduler. Khi triển khai bằng queue, future hoặc Reactive Streams, cần quan sát chính xác process đang chờ **dữ liệu, chỗ trống, tài nguyên hay một task khác**. Phân loại đúng nguyên nhân giúp tránh chữa nhầm một trạng thái chờ hợp lệ thành lỗi, đồng thời phát hiện deadlock và nontermination trước khi chúng làm pipeline mất tiến triển.
