# Kênh không giới hạn và giả thiết về lưu trữ

## 1. Vì sao Kahn Process Networks giả định kênh không giới hạn?

Trong **DATAFLOW_PROGRAMMING**, một chương trình có thể được mô hình hóa như mạng các tiến trình trao đổi dữ liệu qua những kênh có hướng. Mỗi tiến trình đọc dữ liệu đầu vào, thực hiện tính toán và ghi kết quả ra các kênh đầu ra. **Kahn Process Networks (KPN)** là mô hình kinh điển dùng các tiến trình xác định và kênh FIFO không giới hạn để mô tả cách tính toán được phối hợp bằng luồng dữ liệu.

Giả thiết **kênh không giới hạn (unbounded channel)** có ý nghĩa quan trọng: khi một tiến trình ghi một giá trị, thao tác ghi không phải chờ người nhận lấy bớt dữ liệu. Tiến trình chỉ phải chờ khi đọc mà kênh chưa có dữ liệu. Nhờ vậy, tốc độ của producer và consumer không buộc phải khớp nhau tại từng thời điểm; dữ liệu có thể tích lũy trong kênh chờ xử lý.

```mermaid
flowchart LR
    P["Producer\nphát token"] -->|"FIFO không giới hạn"| C["Consumer\nđọc token"]
    C --> O["Kết quả"]
```

Trong mô hình lý thuyết, giả thiết này giúp tách ngữ nghĩa tính toán khỏi chiến lược cấp phát bộ nhớ và tránh việc một thao tác ghi bị chặn chỉ vì bộ đệm tạm đầy. Nhưng máy tính thực có RAM và dung lượng lưu trữ hữu hạn. Khi triển khai, ta phải hiểu chính xác giả thiết của KPN để lựa chọn hàng đợi, backpressure, spill-to-disk và cách kiểm soát tốc độ phù hợp.

Bài học thuộc chương **Mạng tiến trình Kahn** trong module **DATAFLOW_PROGRAMMING**. Sau bài này, bạn có thể:

- Mô tả các giả thiết về tiến trình, kênh FIFO và thao tác đọc/ghi của KPN.
- Giải thích vì sao kênh không giới hạn giúp duy trì ngữ nghĩa xác định của mạng.
- Phân tích lượng dữ liệu tồn trong kênh và nguy cơ tăng bộ nhớ không giới hạn.
- Phân biệt deadlock do thiếu dữ liệu với việc tiến trình bị chặn khi bộ đệm hữu hạn đầy.
- Đánh giá cách hiện thực KPN gần đúng bằng hàng đợi hữu hạn, backpressure hoặc lưu trữ ngoài bộ nhớ.

## 2. Mô hình Kahn Process Network

Một KPN gồm các thành phần chính:

- **Tiến trình (process):** một phép tính tuần tự, có trạng thái nội bộ riêng và giao tiếp với các tiến trình khác qua các kênh.
- **Kênh (channel):** đường truyền một chiều chứa một chuỗi token theo thứ tự FIFO.
- **Token:** một giá trị được tiến trình ghi vào kênh và tiến trình nhận lấy ra.
- **Mạng (network):** tập tiến trình và kênh nối chúng thành đồ thị có hướng; đồ thị có thể chứa chu trình phản hồi.

Trong mô hình KPN cổ điển, một kênh thường có **một writer và một reader**. Nếu cần ghép nhiều nguồn, phải biểu diễn tiến trình hợp nhất rõ ràng; nếu cần phát một dữ liệu tới nhiều nơi, dùng tiến trình tách/broadcast hoặc các kênh đầu ra riêng. Quy tắc này giúp thứ tự token trên từng kênh có ý nghĩa xác định.

```mermaid
flowchart LR
    A["Process A"] -->|"channel a"| B["Process B"]
    B -->|"channel b"| C["Process C"]
    C -->|"channel c"| B
    B -->|"result"| D["Output"]
```

Kênh `c` tạo vòng phản hồi từ `C` về `B`. Vì vậy KPN không chỉ là DAG; mạng có thể biểu diễn các phép tính lặp và trạng thái luân chuyển qua các chu kỳ. Để chu trình hoạt động, cần có dữ liệu ban đầu hoặc một tiến trình có thể phát token mà không chờ token đang bị mắc trong chính chu trình đó.

### 2.1. Hành vi đọc và ghi

Hai thao tác cơ bản có ngữ nghĩa khác nhau:

| Thao tác | Hành vi trong KPN | Khi nào tiến trình phải chờ? |
|---|---|---|
| `read(channel)` | Lấy token đầu tiên theo FIFO và loại token đó khỏi kênh | Khi kênh chưa có token |
| `write(channel, token)` | Thêm token vào cuối kênh | Không chờ vì kênh được giả định không giới hạn |

Tiến trình thường chạy theo thứ tự lệnh của chính nó. Ví dụ:

```text
process Double:
    while true:
        value = input.read()       // chờ nếu input chưa có token
        output.write(value * 2)    // không chờ trong mô hình KPN
```

Khi `input` rỗng, tiến trình `Double` bị chặn tại `read`. Khi token xuất hiện, nó đọc token đó, tính toán và ghi kết quả. Dù `output` chưa có consumer đọc, thao tác `write` vẫn hoàn tất trong mô hình lý thuyết.

Nếu cần biểu diễn kết thúc của một luồng hữu hạn, phải định nghĩa rõ tín hiệu kết thúc như `EndOfStream` hoặc kiểu token tổng hợp `Data | End`. Không được ngầm coi “kênh tạm thời rỗng” là “luồng đã kết thúc”: hai trạng thái này khác nhau.

## 3. Các giả thiết về kênh và lưu trữ

Ngữ nghĩa KPN cổ điển thường dựa trên các giả thiết sau. Đây là **giả thiết mô hình**, không phải cam kết mà mọi queue trong thư viện đều cung cấp.

| Giả thiết | Ý nghĩa | Hệ quả |
|---|---|---|
| **Dung lượng không giới hạn** | Kênh có thể chứa tùy ý nhiều token | Writer không bị chặn vì queue đầy |
| **FIFO** | Token được đọc theo đúng thứ tự ghi | Consumer quan sát thứ tự phát của producer |
| **Không mất dữ liệu** | Token đã ghi không tự biến mất | Mỗi token được giữ cho tới khi được đọc |
| **Không nhân bản** | Một lần ghi tạo một token trên kênh | Một lần đọc tiêu thụ một token tương ứng |
| **Truyền một chiều** | Kênh nối writer tới reader | Không có thao tác đọc ngược trên cùng kênh |
| **Đọc chặn** | Reader đợi khi chưa có token | Tiến trình không tự suy đoán giá trị chưa đến |
| **Ghi không chặn** | Writer thêm token ngay cả khi reader chậm | Chênh lệch tốc độ được hấp thụ bằng lưu trữ |
| **Tiến trình xác định** | Cùng trạng thái và cùng chuỗi đầu vào cho cùng hành vi/đầu ra | Lịch chạy không quyết định nội dung kết quả |

Kênh ban đầu thường rỗng, trừ khi mô hình hoặc bài toán khai báo một chuỗi token khởi tạo. Các thao tác đọc/ghi có hiệu lực nguyên tử theo từng token: reader lấy token đầu tiên; writer thêm token vào cuối. Dữ liệu trong token cần được coi như giá trị đã truyền; nếu nhiều tiến trình cùng sửa một object mutable qua tham chiếu dùng chung thì đó là một cơ chế chia sẻ bộ nhớ ngoài hợp đồng FIFO đơn giản và có thể phá tính xác định.

### 3.1. Kênh không giới hạn không phải là bộ nhớ vô hạn của toàn chương trình

Giả thiết không giới hạn áp dụng cho **dung lượng kênh** trong mô hình. Tiến trình vẫn có thể có trạng thái nội bộ, biến, bảng tra cứu hoặc vùng lưu trữ khác. KPN không tự chứng minh các cấu trúc này có kích thước hữu hạn. Nếu một tiến trình tích lũy toàn bộ dữ liệu đầu vào trong một danh sách, bộ nhớ của nó vẫn có thể tăng vô hạn dù các kênh được tiêu thụ đều đặn.

Vì vậy, cần phân biệt:

- **Unbounded channel:** mô hình hóa kênh có thể lưu tùy ý nhiều token.
- **Unbounded process state:** tiến trình có thể giữ trạng thái tăng không giới hạn.
- **Unbounded computation:** mạng có thể tiếp tục tính vô hạn hoặc phát vô hạn token.

Ba khái niệm liên quan nhưng không thay thế cho nhau.

## 4. Vì sao giả thiết không giới hạn hỗ trợ tính xác định?

Trong KPN, một tiến trình xác định xử lý dữ liệu theo thứ tự của nó. Khi đọc một kênh, nó chỉ nhận token đầu tiên đã có; nếu chưa có, nó chờ. Khi ghi, nó không phải quan sát xem consumer đang rảnh hay không. Do đó, tiến trình không thể đổi kết quả chỉ vì queue tình cờ đầy ở thời điểm writer chạy.

Ví dụ producer phát `1, 2, 3` và consumer nhân đôi:

```mermaid
flowchart LR
    P["Producer: 1, 2, 3"] --> Q["FIFO: 1 → 2 → 3"]
    Q --> C["Consumer: x * 2"]
    C --> R["2, 4, 6"]
```

Producer có thể chạy nhanh và ghi đủ ba token trước khi consumer được lập lịch. Nó cũng có thể chạy xen kẽ với consumer. Trong cả hai trường hợp, consumer vẫn đọc lần lượt `1`, `2`, `3` và phát `2`, `4`, `6`. Thời điểm thực hiện khác nhau nhưng **chuỗi kết quả giống nhau**.

### 4.1. Diễn giải bằng chuỗi đầu vào

Ta có thể xem một tiến trình như một hàm nhận các chuỗi token đầu vào và tạo các chuỗi token đầu ra. Nếu các tiến trình là hàm xác định và các kênh bảo toàn FIFO, kết quả của mạng không phụ thuộc vào lịch xen kẽ cụ thể, miễn là các tiến trình có cơ hội tiếp tục chạy.

Một trực giác quan trọng là **tính đơn điệu theo tiền tố (prefix monotonicity)**: khi tiến trình đã có đủ một tiền tố dữ liệu để tạo ra một tiền tố đầu ra, việc bổ sung thêm dữ liệu ở tương lai không được làm thay đổi những token đầu ra đã xác định trước đó. Ngữ nghĩa KPN cổ điển thường được mô tả bằng các hàm liên tục trên miền chuỗi, và mạng có thể được diễn giải bằng một nghiệm điểm bất động nhỏ nhất (*least fixed point*).

Không cần tính toán điểm bất động để lập trình một pipeline đơn giản, nhưng khái niệm này giải thích vì sao các tiến trình có thể được thực thi tăng dần theo dữ liệu mà vẫn có một ngữ nghĩa toàn cục nhất quán.

### 4.2. Vì sao không được chọn input chỉ theo kênh nào đang có dữ liệu?

Giả sử một tiến trình có hai input `A` và `B`. Nếu nó đọc từ kênh nào đang có token trước, kết quả có thể phụ thuộc vào lịch chạy và thời điểm đến. Cùng hai chuỗi đầu vào nhưng một lịch đọc `A` trước, lịch khác đọc `B` trước có thể tạo ra thứ tự đầu ra khác nhau.

KPN cổ điển dùng **blocking read trên kênh được chọn theo logic xác định**, không cung cấp phép kiểm tra “kênh nào đang sẵn dữ liệu” để tiến trình rẽ nhánh theo tốc độ đến. Nếu cần kết hợp hai luồng, tiến trình phải định nghĩa thứ tự đọc, quy tắc ghép theo khóa hoặc giao thức token rõ ràng. Việc dùng `select` theo sự kiện đến trước có thể đưa tính không xác định vào mạng.

## 5. Backlog và tăng trưởng bộ nhớ trên kênh

Kênh không giới hạn không chặn writer, nhưng dữ liệu chưa được đọc vẫn chiếm bộ nhớ hoặc dung lượng lưu trữ. Gọi:

- \(B(t)\): số token đang chờ trong kênh tại thời điểm \(t\);
- \(P(t)\): tổng token đã được ghi vào kênh đến thời điểm \(t\);
- \(C(t)\): tổng token đã được đọc khỏi kênh đến thời điểm \(t\);
- \(B(0)\): số token ban đầu.

Khi không mất hoặc nhân bản token:

\[
B(t)=B(0)+P(t)-C(t).
\]

Nếu tốc độ trung bình producer là \(\lambda\) token/giây và consumer là \(\mu\) token/giây, trong giai đoạn ổn định:

\[
\frac{dB}{dt}\approx\lambda-\mu.
\]

Nếu \(\lambda>\mu\) trong thời gian dài, backlog tăng xấp xỉ tuyến tính theo thời gian. Ví dụ producer phát 1.200 token/giây còn consumer xử lý 1.000 token/giây, lượng tồn tăng khoảng 200 token/giây. Sau 10 phút, có thể có khoảng 120.000 token chờ nếu không có thay đổi về tốc độ hoặc chính sách.

<caption>Ví dụ tăng trưởng backlog khi tốc độ producer cao hơn consumer.</caption>

| Thời gian | Producer tích lũy | Consumer tích lũy | Backlog |
|---:|---:|---:|---:|
| 0 giây | 0 | 0 | 0 |
| 10 giây | 12.000 | 10.000 | 2.000 |
| 60 giây | 72.000 | 60.000 | 12.000 |
| 600 giây | 720.000 | 600.000 | 120.000 |

Ngay cả khi \(\lambda\le\mu\) theo trung bình, backlog vẫn có thể lớn do burst, thời gian dừng GC, độ trễ mạng hoặc consumer xử lý theo lô. Tỷ lệ trung bình không đủ để chứng minh dung lượng đỉnh cần thiết; phải xem phân bố burst và giới hạn độ trễ.

### 5.1. Khi nào backlog có thể bị chặn?

Backlog có thể bị chặn nếu producer và consumer có quan hệ tốc độ phù hợp, dữ liệu đến có giới hạn burst, consumer không ngừng hoạt động quá lâu và không có nhánh nào giữ token mãi. Tuy nhiên, **kênh unbounded không tự bảo đảm backlog hữu hạn**. Muốn khẳng định cần phân tích giới hạn tích lũy của `P(t)-C(t)` hoặc có cơ chế kiểm soát tốc độ/khối lượng.

## 6. Deadlock trong KPN và giới hạn của giả thiết lưu trữ

Kênh không giới hạn loại bỏ tình trạng writer bị chặn do kênh đầy. Nhưng nó **không loại bỏ mọi deadlock**. Một mạng có thể deadlock khi mọi tiến trình đang chờ đọc token mà không tiến trình nào có thể tạo token cần thiết.

```mermaid
flowchart LR
    A["Process A\nđợi token từ B"] -->|"channel AB"| B["Process B\nđợi token từ A"]
    B -->|"channel BA"| A
```

Nếu cả hai kênh ban đầu rỗng, `A` chờ đọc từ `B`, còn `B` chờ đọc từ `A`. Không ai có thể phát token đầu tiên. Đây là **deadlock do thiếu token khởi tạo**, không liên quan đến dung lượng kênh.

Một cách tránh là khởi tạo một token điều khiển hoặc trạng thái ở một cạnh, nếu điều đó phù hợp với bài toán. Ví dụ vòng lặp tích lũy cần giá trị trạng thái ban đầu `0`; token này cho phép tiến trình đầu tiên hoạt động.

### 6.1. Deadlock do buffer hữu hạn là vấn đề khác

Nếu thay kênh không giới hạn bằng queue hữu hạn, thao tác ghi có thể bị chặn khi queue đầy. Trong mạng có chu trình, một tiến trình có thể chờ ghi vào kênh đầy trong khi tiến trình tiêu thụ kênh đó lại đang chờ dữ liệu từ một kênh khác. Nếu chuỗi phụ thuộc tạo vòng, toàn mạng có thể dừng dù KPN không giới hạn vẫn có thể tiếp tục.

Do đó cần phân biệt:

| Hiện tượng | Nguyên nhân | Có thể xảy ra với KPN lý tưởng? |
|---|---|---|
| Reader chờ | Kênh chưa có token | Có; đây là hành vi bình thường, không nhất thiết deadlock |
| Deadlock do thiếu token | Các tiến trình chờ nhau, không ai có thể phát token cần thiết | Có |
| Writer chờ queue đầy | Kênh hữu hạn hết chỗ | Không, vì KPN lý tưởng có kênh không giới hạn |
| Starvation | Scheduler liên tục không cấp CPU cho một tiến trình có thể chạy | Có thể xảy ra nếu không có giả thiết fairness |
| Cạn bộ nhớ | Backlog hoặc process state tăng quá khả năng máy thật | Không thuộc mô hình lưu trữ lý tưởng, nhưng có thể xảy ra khi triển khai |

Một tiến trình bị chặn đọc không đồng nghĩa mạng deadlock. Có thể tiến trình khác đang chạy và sẽ tạo token sau đó. Khi chẩn đoán deadlock, phải xét **toàn bộ trạng thái tiến trình và kênh**, không chỉ nhìn một queue đang rỗng.

## 7. Từ kênh lý thuyết sang bộ đệm hữu hạn

Máy thật không có bộ nhớ vô hạn. Các cách triển khai thường gặp:

| Cách triển khai | Đặc điểm | Đánh đổi |
|---|---|---|
| Queue trong RAM không giới hạn về mặt API | Dễ hiện thực gần với KPN; ghi không chờ trong điều kiện thông thường | Bộ nhớ vẫn hữu hạn, backlog có thể làm OOM |
| Queue RAM có giới hạn | Dung lượng được kiểm soát; ghi có thể chờ hoặc bị từ chối | Tạo backpressure hoặc lỗi overflow; có thể thay đổi liveness |
| Spill-to-disk | Đẩy một phần backlog ra lưu trữ ngoài RAM | Tăng I/O, độ trễ, cần quản lý dung lượng và phục hồi |
| Credit/demand protocol | Consumer cấp quyền gửi token | Kiểm soát lượng dữ liệu in-flight; cần đưa giao thức điều khiển vào thiết kế |
| Drop/sample/coalesce | Loại, lấy mẫu hoặc gộp dữ liệu khi quá tải | Thay đổi dữ liệu quan sát được, chỉ phù hợp nếu nghiệp vụ cho phép |

### 7.1. Queue hữu hạn có thể giữ kết quả nhưng thay đổi khả năng tiến triển

Trong một pipeline tuyến tính không có chu trình, queue hữu hạn thường làm producer chậm lại khi consumer chưa theo kịp. Nếu không mất dữ liệu và các tiến trình tiếp tục được lập lịch, chuỗi kết quả cuối có thể vẫn giống mô hình KPN, chỉ khác thời gian hoàn tất.

Nhưng trong mạng có chu trình hoặc có nhiều đầu ra, writer bị chặn có thể ngăn tiến trình phát dữ liệu cần thiết trên một cạnh khác. Vì vậy, không thể kết luận rằng thay queue vô hạn bằng queue hữu hạn chỉ ảnh hưởng hiệu năng. Nó có thể tạo deadlock mới hoặc làm thay đổi tính sống của mạng. Phải phân tích topology, thứ tự ghi, kích thước buffer và luật đọc.

### 7.2. Tính toán dung lượng theo giới hạn backlog

Nếu hệ thống có giới hạn burst và tốc độ tiêu thụ tối thiểu đã biết, có thể ước lượng dung lượng cần thiết. Một mô hình đơn giản:

\[
capacity\ge B_{initial}+B_{burst}+B_{inflight},
\]

trong đó:

- \(B_{initial}\): token đã tồn tại lúc bắt đầu;
- \(B_{burst}\): lượng token có thể đến vượt mức tiêu thụ trong giai đoạn burst;
- \(B_{inflight}\): token đang được producer/worker giữ nhưng chưa tính vào queue.

Đây chỉ là một cách phân rã để lập ngân sách, không phải công thức chứng minh đúng cho mọi topology. Với nhiều cạnh, cần phân tích từng buffer và quan hệ phụ thuộc toàn mạng. Nếu không có giới hạn burst hoặc thời gian consumer có thể ngừng, không thể chứng minh một capacity hữu hạn luôn đủ.

## 8. Ví dụ Java: queue hữu hạn không phải kênh KPN lý tưởng

Java `BlockingQueue` có thể minh họa hành vi đọc chặn và ghi chờ khi đầy. Ví dụ dưới đây cố ý dùng `ArrayBlockingQueue` để thể hiện **một kênh hữu hạn**:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;

public class BoundedChannelDemo {
    public static void main(String[] args) throws InterruptedException {
        BlockingQueue<Integer> channel = new ArrayBlockingQueue<>(2);

        channel.put(10); // queue: [10]
        channel.put(20); // queue: [10, 20]

        // Lúc này queue đã đầy. put(30) sẽ chờ tới khi có chỗ trống.
        // Trong KPN lý tưởng, write(30) không phải chờ vì queue không giới hạn.

        int first = channel.take(); // lấy 10, giải phóng một slot
        channel.put(30);            // bây giờ có thể ghi 30

        System.out.println(first);  // 10
        System.out.println(channel.take()); // 20
        System.out.println(channel.take()); // 30
    }
}
```

Lưu thành `BoundedChannelDemo.java`, biên dịch và chạy với JDK 17 trở lên:

```bash
javac BoundedChannelDemo.java
java BoundedChannelDemo
```

Trong Java:

- `take()` chờ khi queue rỗng, gần với ngữ nghĩa blocking read.
- `put()` chờ khi queue đầy, khác giả thiết non-blocking write của KPN.
- `ArrayBlockingQueue<>(2)` có capacity đúng 2 token; nó không phải kênh không giới hạn.
- `offer()` có thể trả về `false` khi đầy; nếu bỏ qua kết quả này, dữ liệu có thể bị mất ở tầng ứng dụng.

`LinkedBlockingQueue` không truyền capacity cũng **không thật sự vô hạn**: giới hạn nội bộ của nó là `Integer.MAX_VALUE`, và bộ nhớ vật lý vẫn hữu hạn. Đổi sang queue lớn hơn chỉ trì hoãn lúc cạn bộ nhớ; nó không thay thế được phân tích backlog.

## 9. Backpressure và KPN: khác biệt ngữ nghĩa cần hiểu

Backpressure là cơ chế hạ nguồn báo cho thượng nguồn biết khả năng tiếp nhận dữ liệu. Trong Reactive Streams, `Subscription.request(n)` cấp quyền phát tối đa `n` phần tử bổ sung theo hợp đồng. KPN lý tưởng lại giả định writer có thể ghi mà không đợi consumer.

Hai cách tiếp cận giải quyết cùng một vấn đề thực tế — producer nhanh hơn consumer — nhưng bằng cơ chế khác nhau:

| KPN lý tưởng | Pipeline có backpressure |
|---|---|
| Writer ghi vào kênh không chờ capacity | Producer bị giới hạn theo demand/capacity |
| Backlog có thể tăng tùy ý | Số phần tử in-flight được kiểm soát theo giao thức |
| Mô hình tách tốc độ tiến trình khỏi việc ghi | Tốc độ phát phụ thuộc tín hiệu từ downstream |
| Cần giả định lưu trữ không giới hạn | Cần định nghĩa buffer, demand, cancel và overflow |

Không nên gọi backpressure là “hiện thực đúng y nguyên kênh KPN không giới hạn”. Khi producer bị dừng vì hết credit, tiến trình đã quan sát một điều kiện điều khiển mà KPN lý tưởng không có. Tuy nhiên, một hệ thống có thể dùng backpressure như cơ chế triển khai để kiểm soát tài nguyên, miễn là hiểu tác động lên liveness và bảo toàn thứ tự/dữ liệu theo hợp đồng.

Nếu muốn duy trì hành vi gần KPN hơn, có thể:

- Dùng spill-to-disk để hấp thụ backlog lớn mà không giữ toàn bộ trong RAM.
- Thiết kế buffer hữu hạn có kích thước được chứng minh đủ cho topology và burst đã cam kết.
- Tách các chu trình bằng giao thức credit được thiết kế để không tạo vòng chờ.
- Định nghĩa rõ hành vi khi quá tải: dừng, retry, từ chối, lưu bền vững hoặc drop có chủ ý.

## 10. Kênh không giới hạn trong mạng nhiều tiến trình

Giả sử một tiến trình phân tích nhận dữ liệu từ hai kênh `A` và `B`, rồi ghi ra `C`:

```mermaid
flowchart LR
    PA["Producer A"] --> QA["FIFO A"]
    PB["Producer B"] --> QB["FIFO B"]
    QA --> M["Process Merge"]
    QB --> M
    M --> QC["FIFO C"]
    QC --> S["Sink"]
```

Vì mỗi kênh có thứ tự riêng, KPN không tự định nghĩa một thứ tự toàn cục giữa token A và B. Thứ tự tiến trình đọc hai kênh phụ thuộc **logic xác định của Process Merge**. Nếu nó luôn đọc một token từ A rồi một token từ B, nó có thể chờ A dù B đang có dữ liệu. Nếu nó đọc theo “kênh nào đến trước”, kết quả có thể phụ thuộc thời gian và lịch chạy, không còn đảm bảo tính xác định cổ điển.

Một cách thiết kế khác là producer gắn khóa/sequence number và tiến trình merge thực hiện ghép theo khóa. Khi đó, kênh không giới hạn có thể lưu token đến sớm cho tới khi đối tác đến; đổi lại, state theo khóa có thể tăng không giới hạn nếu một phía thiếu dữ liệu.

### 10.1. Kênh không giới hạn và vòng phản hồi

Trong mạng có chu trình, kênh có thể lưu token qua nhiều vòng lặp. Token khởi tạo ảnh hưởng tới việc tiến trình nào có thể chạy đầu tiên. Kích thước kênh không giới hạn ngăn writer bị chặn do đầy, nhưng **không tạo ra token khởi tạo** và cũng không giải quyết deadlock do tất cả tiến trình đang chờ đọc.

Khi triển khai bằng buffer hữu hạn, phải xem cả số token ban đầu, số token được tạo trong mỗi vòng và thứ tự đọc/ghi. Một capacity đủ cho một vòng chưa chắc đủ cho nhiều tiến trình cùng chạy đồng thời hoặc burst từ nhiều vòng.

## 11. Thiết kế lưu trữ và vận hành thực tế

Khi chuyển từ mô hình lý thuyết sang hệ thống chạy thật, cần quyết định các vấn đề sau:

| Câu hỏi | Hướng thiết kế |
|---|---|
| Producer có thể phát nhanh hơn consumer bao lâu? | Đo burst và xác định backlog tối đa cần chịu |
| Token lớn đến mức nào? | Tính dung lượng theo byte, không chỉ số lượng token |
| Có thể lưu trữ bền vững không? | Chọn RAM, disk log hoặc message broker và chính sách retention |
| Điều gì xảy ra khi buffer đầy? | Chặn, backpressure, spill, từ chối hoặc drop theo hợp đồng |
| Một process lỗi thì token đang chờ ra sao? | Xác định durability, checkpoint, replay và chống trùng |
| Nhiều cạnh có thể gây deadlock không? | Phân tích chu trình, thứ tự ghi và capacity cần thiết |
| Làm sao phát hiện consumer bị chậm? | Theo dõi queue depth, oldest-token age, throughput và thời gian chờ |

Các chỉ số quan sát hữu ích gồm:

- **Queue depth:** số token hiện đang chờ trên từng kênh.
- **Queue bytes:** dung lượng bộ nhớ hoặc dung lượng đĩa đang dùng.
- **Oldest token age:** tuổi của token cũ nhất chưa được tiêu thụ.
- **Producer/consumer rate:** tốc độ ghi và đọc theo khoảng thời gian.
- **Blocked read/write time:** thời gian tiến trình bị chặn ở thao tác đọc/ghi.
- **Drop/retry/spill count:** số token bị loại, thử lại hoặc chuyển ra đĩa.

Chỉ nhìn throughput trung bình có thể bỏ qua backlog tăng chậm nhưng liên tục. Cần cảnh báo khi queue depth hoặc tuổi token tăng trong thời gian dài, kể cả khi CPU chưa cao.

## 12. Bài tập tự thực hành

**Bài 1 — Tính backlog.** Producer ghi 800 token/giây, consumer đọc 650 token/giây. Giả sử tốc độ không đổi, kênh ban đầu rỗng và không có token mất. Sau 2 phút có bao nhiêu token chờ? Nếu mỗi token chiếm trung bình 2 KiB, dung lượng xấp xỉ là bao nhiêu?

**Bài 2 — Phân biệt deadlock.** Hai tiến trình A và B đều chờ đọc từ kênh của tiến trình kia; hai kênh ban đầu rỗng. Vì sao mạng bị deadlock dù kênh không giới hạn? Hãy đề xuất một cách khởi tạo hợp lý.

**Bài 3 — Ảnh hưởng của buffer hữu hạn.** Một process đọc `inputA`, rồi ghi `outputX`, sau đó đọc `inputB`. `outputX` có buffer hữu hạn đang đầy. Giải thích vì sao process có thể không đọc `inputB` dù `inputB` đã có token, và tình huống này có thể ảnh hưởng tiến trình nào khác trong mạng ra sao.

**Bài 4 — Kiểm tra tính xác định.** Một process có hai input. Nếu luôn đọc A rồi B, kết quả có thể xác định nhưng đôi khi chờ dù B đã có token. Nếu đọc kênh nào sẵn trước, điều gì có thể làm kết quả phụ thuộc lịch? Hãy đề xuất cách biểu diễn logic ghép rõ ràng hơn.

**Bài 5 — Chọn chiến lược lưu trữ.** Một pipeline xử lý log có thể nhận burst 5 phút và sau đó consumer bắt kịp. Hãy so sánh queue RAM lớn, spill-to-disk và backpressure; nêu các thông số cần biết trước khi chọn.

### Gợi ý đáp án

- **Bài 1:** Chênh lệch `800 - 650 = 150` token/giây. Sau 120 giây backlog là `18.000` token. Với 2 KiB/token, dung lượng xấp xỉ `36.000 KiB`, khoảng `35,2 MiB` (chưa tính overhead của object/queue).
- **Bài 2:** Cả hai tiến trình chờ token nhưng không ai có thể phát token đầu tiên; dung lượng không giới hạn chỉ loại bỏ chờ do đầy, không loại bỏ chờ do rỗng. Có thể thêm token khởi tạo hoặc tiến trình nguồn phát dữ liệu ban đầu theo mô hình nghiệp vụ.
- **Bài 3:** Ghi vào `outputX` bị chặn do buffer đầy; vì process chạy tuần tự, nó chưa tới lệnh đọc `inputB`. Nếu process khác cần token từ `inputB` hoặc một cạnh trong chu trình, việc chặn này có thể tạo deadlock dây chuyền.
- **Bài 4:** Chọn theo availability có thể khiến thứ tự ghép và đầu ra phụ thuộc thời điểm token tới hoặc lịch scheduler. Nên định nghĩa thứ tự đọc cố định, ghép theo khóa/sequence number hoặc dùng một process điều phối xác định.
- **Bài 5:** Queue RAM đơn giản nhưng phải tính burst, kích thước token và overhead; spill-to-disk tăng sức chứa nhưng thêm I/O, retention và yêu cầu phục hồi; backpressure giảm backlog nhưng có thể làm chậm upstream và ảnh hưởng liveness. Cần biết tốc độ đến/đọc, thời gian burst, giới hạn RAM/disk, SLA độ trễ và topology có chu trình hay không.

## 13. Tổng kết

KPN giả định các tiến trình xác định giao tiếp qua **kênh FIFO không giới hạn**: đọc chặn khi chưa có token, còn ghi không chặn vì kênh được xem là luôn có chỗ. Giả thiết này giúp kết quả mạng không phụ thuộc lịch xen kẽ của tiến trình, với điều kiện tiến trình tuân thủ ngữ nghĩa xác định và được cấp cơ hội chạy.

Kênh không giới hạn là một giả định toán học, không phải dung lượng RAM vô hạn trên máy thật. Khi triển khai DATAFLOW_PROGRAMMING, phải phân tích backlog, tốc độ producer/consumer, trạng thái tiến trình và chu trình của mạng; sau đó chọn buffer hữu hạn, spill-to-disk hoặc backpressure với hiểu biết về tác động tới deadlock và khả năng tiến triển. **Không nhầm deadlock do thiếu token với việc writer bị chặn vì buffer đầy**: chúng có nguyên nhân và cách khắc phục khác nhau.
