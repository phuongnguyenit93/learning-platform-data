# Tốc độ sinh và tiêu thụ phụ thuộc dữ liệu

> **Ý chính:** Trong luồng dữ liệu động (*Dynamic Dataflow – DDF*), số token một tiến trình tiêu thụ hoặc sinh ra trong mỗi lần kích hoạt có thể phụ thuộc vào **giá trị dữ liệu và trạng thái lúc chạy**. Vì vậy, một đồ thị có thể giữ nguyên hình dạng nhưng lượng dữ liệu đi qua từng cạnh thay đổi theo từng đầu vào. Runtime phải quyết định nút nào đủ điều kiện chạy, đồng thời hệ thống cần kiểm soát bộ đệm, tốc độ, lỗi và tài nguyên.

Bài học thuộc chương **Luồng động** của module **DATAFLOW_PROGRAMMING**. Nội dung kết nối mô hình dataflow với thiết kế pipeline, ghép luồng, lập lịch, backpressure, xử lý phân tán và các cách hiện thực bằng Java hoặc Reactive Streams. Trọng tâm là phân biệt **tốc độ trung bình** với **số token của từng lần kích hoạt**, và hiểu tác động khi lượng dữ liệu được quyết định bởi nội dung đầu vào.

## 1. Vì sao tốc độ xử lý lại phụ thuộc dữ liệu?

Hãy xét một dịch vụ đọc tài liệu và tách thành các đoạn để lập chỉ mục. Một tài liệu ngắn có thể tạo 2 đoạn, tài liệu dài tạo 80 đoạn, còn tài liệu không có nội dung phù hợp có thể tạo 0 đoạn.

~~~text
Document A (ngắn)          → 2 Chunk
Document B (dài)           → 80 Chunk
Document C (không phù hợp) → 0 Chunk
~~~

Một ví dụ khác là parser đọc gói tin có trường độ dài. Parser phải đọc header trước, sau đó mới biết cần lấy thêm bao nhiêu token payload. Số token tiêu thụ cũng phụ thuộc dữ liệu.

Hai tình huống trên thể hiện hai dạng biến động:

- **Tốc độ sinh động:** một lần kích hoạt có thể phát 0, 1 hoặc nhiều token.
- **Tốc độ tiêu thụ động:** một lần kích hoạt có thể cần đọc số token khác nhau tùy header, cấu trúc hoặc điều kiện dữ liệu.

Với Synchronous Dataflow (SDF), tỷ lệ token trên mỗi lần kích hoạt là cố định. Với DDF, các tỷ lệ có thể chỉ được xác định khi runtime quan sát dữ liệu. Vì vậy, việc lập lịch và ước lượng bộ đệm trở nên phức tạp hơn.

~~~mermaid
flowchart LR
    I["Document stream"] --> V["Kiểm tra tài liệu"]
    V --> S["Split theo nội dung"]
    S -->|"0..N token Chunk"| E["Embed / Index"]
    E --> O["Chỉ mục"]
~~~

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích production rate và consumption rate phụ thuộc dữ liệu.
2. Phân biệt DDF với SDF và CSDF.
3. Mô tả điều kiện kích hoạt (firing) của actor có tốc độ token động.
4. Phân tích tác động của dữ liệu mở rộng, dữ liệu burst và consumer chậm lên queue.
5. Chọn chiến lược lập lịch, giới hạn tài nguyên và backpressure phù hợp.
6. Hiện thực một phép biến đổi 0..N bằng Java Stream hoặc Project Reactor.

## 2. Token rate: tốc độ sinh và tiêu thụ

Trong đồ thị dataflow, một cạnh truyền các token từ đầu ra của actor nguồn đến đầu vào của actor đích.

- **Production rate:** số token actor phát ra trên một cổng trong một lần kích hoạt.
- **Consumption rate:** số token actor lấy khỏi một cổng trong một lần kích hoạt.
- **Firing:** một lần actor thực thi theo một quy tắc kích hoạt.
- **Backlog:** số token đã được phát nhưng chưa được tiêu thụ.

Trong mô hình tĩnh đơn giản, các rate được khai báo bằng hằng số. Ví dụ actor A phát 2 token mỗi firing, actor B tiêu thụ 3 token mỗi firing. Có thể lập phương trình cân bằng để tìm số lần chạy tương đối.

Trong DDF, có thể viết khái quát:

\[
p_j = p_j(x, s, r), \qquad c_i = c_i(x, s, r)
\]

trong đó:

- \(x\) là dữ liệu đang có.
- \(s\) là trạng thái nội bộ của actor.
- \(r\) là quy tắc/firing được chọn.
- \(p_j\) là số token phát trên cổng ra \(j\).
- \(c_i\) là số token tiêu thụ trên cổng vào \(i\).

Các hàm này không nhất thiết là hằng số. Một lần chạy có thể tiêu thụ 1 token, lần tiếp theo tiêu thụ 12 token; một lần phát 0 kết quả, lần sau phát 40 kết quả.

### 2.1. Phân biệt rate mỗi firing và throughput theo thời gian

Hai khái niệm thường bị nhầm:

- **Token rate mỗi firing** cho biết một lần actor chạy tiêu thụ/phát bao nhiêu token.
- **Throughput** cho biết trong một đơn vị thời gian hệ thống xử lý được bao nhiêu token hoặc bản ghi.

Ví dụ actor `splitDocument` mỗi lần nhận một tài liệu có thể phát 2 đến 80 chunk. Nếu nguồn nhận 10 tài liệu/giây, throughput đầu ra phụ thuộc độ dài và nội dung tài liệu. Không thể lấy một con số trung bình rồi mặc định mọi khoảng thời gian đều có lượng token giống nhau.

Giả sử trong một phút, 600 tài liệu tạo tổng cộng 12.000 chunk. Throughput trung bình là 200 chunk/giây. Tuy nhiên, nếu 100 tài liệu lớn đến cùng lúc, một khoảng ngắn có thể tạo ra hàng nghìn chunk và làm queue tăng đột biến.

## 3. Hai dạng động: tiêu thụ biến đổi và sinh biến đổi

### 3.1. Sinh số token phụ thuộc dữ liệu

Actor nhận một token, sau đó phát số token tùy nội dung:

~~~mermaid
flowchart TD
    A["Một Document"] --> B["Phân tích nội dung"]
    B --> C{"Số đoạn?"}
    C -->|"0"| Z["Không phát token"]
    C -->|"1"| O["Phát 1 Chunk"]
    C -->|"N"| M["Phát N Chunk"]
~~~

Ví dụ:

- `filter`: phát 0 token nếu không đạt điều kiện, hoặc 1 token nếu đạt.
- `flatMap`: phát 0..N phần tử từ một đầu vào.
- `split`: chia văn bản, ảnh hoặc file thành số phần tùy kích thước.
- `decompress`: một block nén có thể mở rộng thành lượng dữ liệu lớn.
- `expandGraph`: một nút có thể tạo nhiều tác vụ con tùy cấu trúc đầu vào.

Đây là dạng động thường gặp trong xử lý sự kiện và ETL.

### 3.2. Tiêu thụ số token phụ thuộc dữ liệu

Một actor có thể cần đọc header trước để xác định số token payload:

~~~text
Process PacketParser:
    header = read(input)
    length = decodeLength(header)

    if length > MAX_PAYLOAD:
        write(errorOutput, InvalidLength)
    else:
        payload = readExactly(input, length)
        write(packetOutput, Packet(header, payload))
~~~

Nếu `length = 4`, actor tiêu thụ tổng cộng 5 token: một header và bốn token payload. Nếu `length = 100`, actor tiêu thụ 101 token. Số lượng cần đọc chỉ biết sau khi giải mã header.

Một actor có consumption động phải quản lý trường hợp chưa đủ token. Ví dụ header nói payload dài 100 token nhưng kênh mới có 20 token; actor phải chờ thêm dữ liệu hoặc xử lý timeout/end-of-stream theo hợp đồng. Nếu header lỗi hoặc khai báo độ dài quá lớn, cần giới hạn để tránh đọc vô hạn hay giữ bộ nhớ quá mức.

### 3.3. Cả sinh và tiêu thụ đều có thể động

Một parser có thể đọc một record có độ dài biến đổi rồi phát ra nhiều sự kiện con. Một actor xử lý ảnh có thể đọc nhiều tile tùy kích thước ảnh, sau đó sinh số vùng nhận diện tùy nội dung.

Vì vậy, khi review một actor DDF, cần xem **từng cổng vào và từng cổng ra**, không chỉ ghi một rate chung cho toàn actor.

## 4. Điều kiện kích hoạt của actor động

Trong mô hình dataflow, một actor có thể chạy khi điều kiện đầu vào và điều kiện nghiệp vụ của nó được thỏa mãn.

Một quy tắc kích hoạt có thể được mô tả:

~~~text
Rule R:
    guard(data, state) == true
    và có đủ token cho các thao tác read cần thiết
    → consume tokens
    → execute computation
    → produce output tokens
~~~

Các thành phần:

- **Guard:** điều kiện chọn quy tắc, có thể dựa trên token, trạng thái hoặc cấu hình.
- **Input availability:** các token mà quy tắc cần phải sẵn sàng.
- **Consumption pattern:** số token và cổng được đọc.
- **Computation:** phép tính tuần tự của actor.
- **Production pattern:** số token được ghi ra các cổng.

Ví dụ actor phân loại thông điệp có hai quy tắc:

~~~text
Rule R1:
    guard = header.type == "TEXT"
    consume = 1 header + length token payload
    produce = 1 TextMessage

Rule R2:
    guard = header.type == "IMAGE"
    consume = 1 header + length token payload
    produce = N ImageTile
~~~

Runtime cần đọc đủ header để biết rule nào được chọn. Sau đó nó mới biết số token payload cần có và dạng đầu ra. Đây là điểm khác biệt với lịch tĩnh có thể biết trước số lần kích hoạt và rate.

**Lưu ý:** DDF là một họ mô hình, không phải một giao thức duy nhất. Các framework có thể định nghĩa firing, guard, token matching và xử lý input không sẵn sàng khác nhau. Khi dùng một runtime cụ thể, phải dựa vào hợp đồng thực tế của runtime đó.

## 5. DDF khác SDF và CSDF thế nào?

| Thuộc tính | SDF | CSDF | DDF |
| --- | --- | --- | --- |
| Production/consumption mỗi firing | Cố định | Thay đổi theo pha trong chu kỳ đã biết | Có thể phụ thuộc dữ liệu/trạng thái lúc chạy |
| Có thể lập repetition vector tĩnh? | Thường có nếu đồ thị khả thi | Có thể phân tích theo chu kỳ pha | Thường không có vector cố định cho mọi input |
| Lập lịch | Có thể xác định trước | Có thể xác định theo chu kỳ | Runtime quyết định theo dữ liệu và điều kiện sẵn sàng |
| Phân tích buffer | Có thể phân tích theo lịch và giả định | Có thể phân tích theo mẫu pha | Khó hơn; cần giới hạn, ước lượng hoặc phân tích động |
| Ví dụ | Bộ lọc mẫu có tỷ lệ cố định | Encoder có các pha lặp lại | Parser độ dài biến đổi, split theo nội dung |

CSDF vẫn có biến thiên, nhưng mẫu thay đổi đã biết trước và lặp theo chu kỳ. DDF cho phép rate thay đổi theo giá trị dữ liệu mà runtime chưa biết trước khi nhận token.

Ví dụ:

- CSDF: actor phát 1 token ở pha A, 2 token ở pha B, rồi lặp A-B-A-B.
- DDF: actor đọc trường `count` từ token đầu vào; nếu `count=1` thì phát một kết quả, nếu `count=100` thì phát một trăm kết quả.

Không nên chỉ nhìn thấy “rate thay đổi” rồi kết luận là DDF; cần hỏi **thay đổi có được mô tả bằng một chu kỳ cố định hay phụ thuộc vào dữ liệu thực tế?**

## 6. Ví dụ tính backlog khi rate thay đổi

Trong hệ thống thực tế, rate thường thay đổi theo thời gian. Gọi:

- \(A(t, \Delta)\): số token đến queue trong khoảng từ \(t\) tới \(t+\Delta\).
- \(C(t, \Delta)\): số token consumer lấy khỏi queue trong cùng khoảng.
- \(Q(t)\): số token đang chờ tại thời điểm \(t\).

Nếu không có drop hoặc giới hạn queue, có thể mô tả gần đúng:

\[
Q(t+\Delta) = \max(0,\ Q(t) + A(t,\Delta) - C(t,\Delta)).
\]

Ví dụ queue ban đầu có 100 token. Trong một giây, các actor động phát thêm 900 token và consumer xử lý 700 token:

\[
Q(t+1) = 100 + 900 - 700 = 300.
\]

Queue tăng thêm 200 token. Nếu tình trạng này tiếp tục, backlog tăng theo thời gian.

### 6.1. Rate trung bình không đủ để chọn buffer

Giả sử producer phát trung bình 500 token/giây và consumer xử lý trung bình 600 token/giây. Nhìn trung bình, consumer nhanh hơn. Nhưng producer có thể phát burst 5.000 token trong một giây rồi im lặng 9 giây. Nếu buffer chỉ có 1.000 token, hệ thống vẫn có thể tràn dù throughput trung bình của consumer cao hơn.

Để chọn buffer, cần xét:

- Tốc độ phát tối đa hoặc envelope của burst.
- Thời gian consumer có thể bị dừng/chậm.
- Số token tối đa do một firing sinh ra.
- Thời gian cần để consumer xử lý backlog sau burst.
- Bộ nhớ thực tế trên mỗi token, bao gồm object overhead và metadata.

### 6.2. Mở rộng dữ liệu tạo khuếch đại lưu lượng

Một nguồn nhận 200 sự kiện/giây. Mỗi sự kiện trung bình tạo 5 token, nhưng một số sự kiện lớn tạo 100 token.

- Throughput trung bình theo hệ số 5: khoảng 1.000 token/giây.
- Nếu 20 sự kiện lớn đến trong cùng một khoảng ngắn, riêng nhóm này có thể tạo 2.000 token.
- Consumer xử lý 1.200 token/giây sẽ bị backlog tăng trong thời gian burst.

Khi thiết kế, hãy đo phân phối số đầu ra trên mỗi đầu vào: trung bình, percentile cao (p95/p99) và giá trị tối đa được phép. Chỉ theo dõi trung bình có thể che khuất các trường hợp quá tải.

## 7. Lập lịch trong luồng động

Trong SDF, scheduler có thể dùng rate cố định để lập lịch trước. Trong DDF, runtime thường phải quan sát token và guard để xác định actor nào đang đủ điều kiện.

Một scheduler động có thể lặp:

1. Theo dõi các kênh và trạng thái actor.
2. Xác định quy tắc nào có guard đúng.
3. Kiểm tra đủ token cho quy tắc đó.
4. Đưa firing sẵn sàng vào hàng đợi lập lịch.
5. Chạy actor trên worker có tài nguyên.
6. Khi actor tiêu thụ/phát token, cập nhật trạng thái và kiểm tra các actor phụ thuộc.

~~~mermaid
flowchart TD
    A["Token hoặc trạng thái thay đổi"] --> B["Đánh giá guard"]
    B --> C{"Đủ token và điều kiện?"}
    C -->|"Chưa"| W["Chờ thêm dữ liệu"]
    C -->|"Đủ"| S["Đưa firing vào scheduler"]
    S --> R["Thực thi actor"]
    R --> U["Cập nhật queue và trạng thái"]
    U --> A
~~~

Đồ thị có thể có nhiều actor cùng sẵn sàng. Scheduler cần chọn thứ tự dựa trên ưu tiên, fairness, deadline, locality dữ liệu hoặc giới hạn tài nguyên.

### 7.1. Fairness và starvation

Nếu scheduler luôn ưu tiên một nhánh có lượng dữ liệu lớn, nhánh nhỏ có thể bị trì hoãn lâu. Đây là nguy cơ **starvation**.

Một số chính sách:

- Round-robin giữa các actor sẵn sàng.
- Weighted fair scheduling theo trọng số.
- Giới hạn số firing liên tiếp của một actor.
- Ưu tiên deadline hoặc mức quan trọng nghiệp vụ.
- Giới hạn concurrency theo nhóm tài nguyên.

Fairness giúp tránh bỏ đói, nhưng không tự đảm bảo deadline. Một actor cuối cùng được chạy vẫn có thể trễ quá SLA.

### 7.2. Dynamic rate và deadlock

DDF có thể có actor chờ số token được quyết định bởi token đã đọc trước đó. Nếu actor đọc header khai báo payload dài 100 nhưng nguồn kết thúc sau 20 token, actor có thể chờ mãi nếu không có tín hiệu end-of-stream hoặc timeout.

Với vòng phản hồi, nhiều actor có thể chờ dữ liệu do nhau tạo ra. Cần phân biệt:

- Chưa đủ dữ liệu nhưng nguồn còn khả năng phát.
- Nguồn đã kết thúc nên không thể có thêm token.
- Deadlock do các actor chờ lẫn nhau.
- Actor không được scheduler chọn dù đã sẵn sàng.

Cần có token khởi tạo, điều kiện kết thúc, timeout hoặc quy tắc lỗi phù hợp với nghiệp vụ.

## 8. Backpressure và giới hạn tài nguyên

Khi một actor có thể phát nhiều token từ một đầu vào, tốc độ đầu ra có thể cao hơn nhiều so với tốc độ đầu vào. Ví dụ:

~~~text
Source: 100 Order/s
flatMap: trung bình 20 Line/Order
Output: 2.000 Line/s
Consumer: 1.000 Line/s
~~~

Nếu không có điều tiết hoặc giới hạn queue, backlog có xu hướng tăng khoảng 1.000 line/giây theo giả định tốc độ ổn định.

**Backpressure** cho phép downstream thể hiện khả năng tiếp nhận để upstream điều chỉnh lượng dữ liệu gửi. Trong Reactive Streams, `Subscription.request(n)` thể hiện số phần tử được phép gửi thêm theo demand, không phải tốc độ `n` phần tử mỗi giây.

Các biện pháp cần phối hợp:

- **Giới hạn concurrency:** không mở vô hạn tác vụ con cho mỗi token.
- **Prefetch hữu hạn:** chỉ lấy trước một lượng dữ liệu phù hợp.
- **Bounded queue:** giới hạn số token đang chờ.
- **Sampling hoặc load shedding:** bỏ bớt dữ liệu nếu nghiệp vụ cho phép.
- **Spill-to-disk:** chuyển backlog sang lưu trữ ngoài khi phù hợp.
- **Scale consumer:** tăng worker khi tài nguyên và tính độc lập cho phép.
- **Admission control:** từ chối hoặc trì hoãn đầu vào mới khi đã đạt ngưỡng.

Nếu nguồn bên ngoài là push-only và không thể làm chậm, backpressure trong nội bộ không thể tự ngăn nguồn phát. Adapter phải định nghĩa rõ buffer, drop, retry, queue bền vững hoặc báo quá tải.

## 9. Java và Reactive Streams: mở rộng một đầu vào thành nhiều đầu ra

### 9.1. Java Stream.flatMap

Ví dụ Java 17: mỗi đơn hàng có số dòng sản phẩm khác nhau.

~~~java
import java.util.List;

public class DynamicExpansionDemo {
    record Order(long id, List<String> items) {}
    record Line(long orderId, String item) {}

    public static void main(String[] args) {
        List<Order> orders = List.of(
            new Order(1, List.of("A", "B")),
            new Order(2, List.of()),
            new Order(3, List.of("C", "D", "E"))
        );

        List<Line> lines = orders.stream()
            .flatMap(order -> order.items().stream()
                .map(item -> new Line(order.id(), item)))
            .toList();

        lines.forEach(System.out::println);
    }
}
~~~

Mỗi `Order` tạo 0..N `Line`. `flatMap` làm phẳng các stream con thành một stream kết quả. Java Stream trong ví dụ là hữu hạn và tuần tự; nó minh họa rate sản sinh phụ thuộc dữ liệu nhưng không phải một runtime DDF tổng quát có lập lịch actor động.

### 9.2. Project Reactor Flux.flatMap

Trong Reactor, một phần tử có thể ánh xạ thành Publisher con:

~~~java
import reactor.core.publisher.Flux;
import java.util.List;

record Order(long id, List<String> items) {}
record Line(long orderId, String item) {}

Flux<Order> orders = Flux.just(
    new Order(1, List.of("A", "B")),
    new Order(2, List.of()),
    new Order(3, List.of("C", "D", "E"))
);

Flux<Line> lines = orders.flatMap(order ->
    Flux.fromIterable(order.items())
        .map(item -> new Line(order.id(), item)),
    8,   // tối đa số inner Publisher được xử lý đồng thời
    16   // prefetch cho từng inner theo hợp đồng Reactor
);
~~~

Số `Line` đầu ra phụ thuộc số item của từng đơn. `flatMap` cho phép các inner Publisher được xử lý đồng thời và kết quả có thể xen kẽ. Tham số concurrency và prefetch giúp kiểm soát một phần tải, nhưng không thay thế việc giới hạn kích thước đầu ra tối đa, memory hoặc nguồn push bên ngoài.

Nếu cần giữ thứ tự nhóm theo đơn hàng, có thể xem xét `flatMapSequential` hoặc `concatMap`, với đánh đổi về buffer, concurrency và độ trễ.

### 9.3. Một actor đọc số lượng token từ header

Ví dụ giả mã cho consumption động:

~~~text
Process VariableLengthParser:
    header = read(input)
    length = header.payloadLength

    if length < 0 or length > MAX_LENGTH:
        write(error, InvalidHeader)
    else:
        payload = readExactly(input, length)
        write(output, Packet(header.id, payload))
~~~

Actor tiêu thụ `1 + length` token đầu vào và phát một token Packet. `length` chỉ biết sau khi đọc header. Runtime hoặc implementation cần bảo đảm `readExactly` có thể chờ thêm token, phát hiện end-of-stream và xử lý timeout.

## 10. Thứ tự, dữ liệu tương quan và trạng thái

Khi một đầu vào sinh nhiều đầu ra, cần giữ thông tin giúp downstream biết các token thuộc về đối tượng nào.

Ví dụ:

~~~text
Order 10 → Line(10,A), Line(10,B)
Order 11 → Line(11,C)
~~~

Nếu các nhánh chạy đồng thời, output có thể xen kẽ:

~~~text
Line(10,A), Line(11,C), Line(10,B)
~~~

Nếu downstream cần tổng hợp theo đơn, mỗi token phải mang `orderId` hoặc correlation key tương ứng. Không nên dựa vào vị trí token để suy ra nhóm khi các nhánh có thể chạy không đồng bộ.

Với dữ liệu theo khóa, có thể partition theo `orderId` để các sự kiện cùng đơn được xử lý ở cùng nhóm. Tuy nhiên, partition theo khóa không tự bảo đảm thứ tự end-to-end nếu downstream tiếp tục tách tác vụ và phát kết quả theo thời điểm hoàn tất.

Một số câu hỏi thiết kế:

- Có cần giữ thứ tự trong cùng một khóa không?
- Có cần biết khi nào một nhóm đã phát hết token không?
- Nhóm có số phần tử dự kiến hay tín hiệu kết thúc riêng?
- Trạng thái chờ có TTL hoặc giới hạn số khóa không?
- Token trùng hoặc đến muộn được xử lý ra sao?

## 11. Tính xác định và giới hạn phân tích

Tốc độ phụ thuộc dữ liệu không tự động làm kết quả phi xác định. Nếu actor xác định, các điều kiện chọn rule rõ ràng và thứ tự input được quy định, cùng dữ liệu đầu vào có thể tạo cùng luồng đầu ra.

Tuy nhiên, DDF thường khó phân tích tĩnh hơn SDF:

- Không có một repetition vector cố định cho mọi input nếu số lần firing và rate phụ thuộc dữ liệu.
- Nhu cầu buffer có thể phụ thuộc nội dung và phân phối input.
- Thứ tự hoàn tất các actor đồng thời có thể thay đổi.
- Một số thuộc tính tổng quát như boundedness, termination hoặc deadlock freedom có thể không quyết định được nếu actor đủ mạnh để mô phỏng tính toán tổng quát.

Có thể làm bài toán dễ hơn bằng cách đặt giới hạn:

| Giới hạn | Tác dụng |
| --- | --- |
| Số token đầu ra tối đa trên mỗi đầu vào | Tạo cận trên cho expansion |
| Độ dài payload tối đa | Giới hạn consumption và memory |
| Kích thước input tối đa | Thu hẹp miền phân tích |
| Số actor và cạnh cố định | Giới hạn cấu trúc đồ thị |
| Buffer hữu hạn với chính sách overflow rõ | Xác định hành vi khi quá tải |
| Timeout và điều kiện kết thúc | Tránh chờ vô hạn trong các trường hợp thiếu dữ liệu |
| Scheduler có fairness | Giảm nguy cơ starvation |

Đây là các giả định thiết kế cần kiểm chứng ở runtime và trong kiểm thử. Một cận trên chỉ đúng trong phạm vi input và hợp đồng đã nêu.

## 12. Quy trình thiết kế actor có rate động

Trước khi triển khai, hãy mô tả:

1. **Kiểu token đầu vào:** actor nhận loại dữ liệu nào? Có header, length, key hoặc version không?
2. **Quy tắc chọn firing:** guard nào quyết định nhánh xử lý?
3. **Consumption:** cần bao nhiêu token từ từng cổng? Số lượng được biết lúc nào?
4. **Production:** có thể phát 0..N token? Cận trên N là bao nhiêu?
5. **Điều kiện chờ:** thiếu token thì đợi, timeout hay báo lỗi?
6. **Trạng thái:** actor giữ gì giữa các firing? Trạng thái có giới hạn không?
7. **Tài nguyên:** concurrency, queue, memory, CPU và I/O được giới hạn thế nào?
8. **Thứ tự và tương quan:** token có cần sequence number hoặc correlation key không?
9. **Lỗi và hủy:** một firing lỗi thì ảnh hưởng token và tác vụ liên quan ra sao?
10. **Quan sát:** đo production rate, consumption rate, queue depth, latency và số token mỗi firing ra sao?

Một actor có hợp đồng rõ ràng giúp scheduler, downstream và người vận hành hiểu được tác động của dữ liệu biến đổi.

## 13. Bài thực hành: parser gói tin độ dài biến đổi

**Đề bài:** Một kênh FIFO truyền token theo cấu trúc:

~~~text
[Header(length=2), byte1, byte2,
 Header(length=4), byte1, byte2, byte3, byte4,
 Header(length=0)]
~~~

Parser đọc một header, sau đó đọc đúng số byte được khai báo và phát một `Packet`. Header cuối có length bằng 0.

Hãy trả lời:

1. Mỗi firing của parser tiêu thụ bao nhiêu token?
2. Tổng số token đầu vào trong ví dụ là bao nhiêu?
3. Parser phát bao nhiêu Packet?
4. Nếu header khai báo length=100 nhưng chỉ còn 20 byte rồi nguồn hoàn tất, actor nên xử lý thế nào?
5. Vì sao cần `MAX_LENGTH`?
6. Nếu nhiều parser xử lý đồng thời các gói từ nhiều kết nối, cần thông tin nào để tránh ghép nhầm byte giữa các kết nối?

<details>
<summary>Gợi ý lời giải</summary>

- Firing thứ nhất tiêu thụ 1 header + 2 byte = 3 token.
- Firing thứ hai tiêu thụ 1 header + 4 byte = 5 token.
- Firing thứ ba tiêu thụ 1 header + 0 byte = 1 token.
- Tổng cộng có 9 token đầu vào và 3 Packet đầu ra, trong đó packet cuối có payload rỗng.
- Nếu thiếu payload khi nguồn đã hoàn tất, không thể chờ thêm vô hạn; phát lỗi/trạng thái truncated theo hợp đồng.
- `MAX_LENGTH` giới hạn memory, thời gian chờ và khả năng bị khai báo độ dài bất thường.
- Cần `connectionId`/`streamId` hoặc một kênh riêng cho từng kết nối để giữ ranh giới dữ liệu.

</details>

### Câu hỏi tự kiểm tra

1. **DDF khác SDF ở đâu?** Rate token có thể phụ thuộc dữ liệu/trạng thái lúc chạy, thay vì cố định trên mỗi firing.
2. **CSDF có phải DDF không?** Không nhất thiết; CSDF có mẫu rate thay đổi theo chu kỳ đã biết.
3. **Một actor có thể phát 0 token không?** Có, ví dụ filter loại một sự kiện.
4. **Vì sao rate trung bình không đủ để chọn buffer?** Burst và phân phối số đầu ra theo từng đầu vào có thể làm queue tăng đột biến.
5. **Backpressure có giới hạn số token trên mỗi firing không?** Không; nó điều phối demand giữa các bước, còn giới hạn expansion cần hợp đồng riêng.
6. **Tại sao cần correlation key?** Vì token từ nhiều firing/nhánh có thể xen kẽ và cần được ghép đúng đối tượng.

## 14. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **Dynamic Dataflow (DDF)** | Mô hình có production/consumption rate phụ thuộc dữ liệu hoặc trạng thái lúc chạy |
| **Production rate** | Số token phát ra trên một cổng trong một firing |
| **Consumption rate** | Số token lấy khỏi một cổng trong một firing |
| **Firing** | Một lần actor thực thi theo một quy tắc kích hoạt |
| **Guard** | Điều kiện chọn firing/rule |
| **Variable-rate actor** | Actor có lượng token vào/ra thay đổi |
| **Backlog** | Token đang chờ được tiêu thụ |
| **Burst** | Đợt dữ liệu đến nhanh trong một khoảng ngắn |
| **Backpressure** | Điều tiết lượng dữ liệu gửi theo khả năng nhận |
| **Correlation key** | Khóa liên kết token cùng một đối tượng/nghiệp vụ |
| **Boundedness** | Tính chất lượng token hoặc bộ nhớ có cận hữu hạn |
| **Fairness** | Chính sách tránh bỏ đói actor liên tục đủ điều kiện |

## 15. Kết luận

Trong luồng động, tốc độ sinh và tiêu thụ token có thể phụ thuộc vào nội dung đầu vào, trạng thái actor và quy tắc firing được chọn. Một tài liệu có thể sinh hai hoặc tám mươi chunk; một parser có thể đọc một header rồi tiêu thụ số byte thay đổi theo trường độ dài. Vì vậy, rate và điều kiện sẵn sàng chỉ được xác định đầy đủ khi runtime quan sát dữ liệu.

DDF giúp mô hình hóa các pipeline linh hoạt, nhưng làm tăng độ khó trong lập lịch, phân tích buffer, kiểm soát backlog, deadlock và tài nguyên. Thiết kế tốt cần đặt giới hạn cho expansion và payload, xác định guard, timeout, correlation key, concurrency, backpressure và chính sách lỗi. Khi các hợp đồng đó rõ ràng, hệ thống có thể xử lý dữ liệu biến đổi mà vẫn duy trì khả năng quan sát và vận hành.
