# Thứ tự theo quan hệ phụ thuộc và thứ tự thực thi thực tế

## Mục tiêu bài học

Trong **Dataflow Programming**, chương trình được biểu diễn bằng đồ thị các tác vụ nối với nhau qua dữ liệu. Đồ thị cho biết tác vụ nào **phải phụ thuộc** vào kết quả của tác vụ nào. Tuy nhiên, đồ thị thường không ấn định một lịch chạy duy nhất cho mọi tác vụ. Những nút không phụ thuộc nhau có thể chạy theo nhiều thứ tự khác nhau, song song hoặc xen kẽ, tùy dữ liệu sẵn sàng, scheduler, tài nguyên và điều kiện vận hành.

Đây là phần cốt lõi của **ngữ nghĩa thực thi**: hiểu điều gì được đảm bảo bởi quan hệ phụ thuộc, điều gì chỉ là kết quả của một lần chạy cụ thể, và khi nào thay đổi lịch thực thi có thể làm thay đổi kết quả của chương trình.

Sau bài học, người học có thể:

- Phân biệt **thứ tự phụ thuộc (dependency order)**, **thứ tự tô-pô (topological order)**, **thứ tự được lên lịch (schedule)** và **thứ tự hoàn tất/quan sát được**.
- Xác định các nút có thể chạy song song và các điểm bắt buộc đồng bộ hóa (join/barrier).
- Giải thích vì sao hai lần chạy cùng một đồ thị có thể có thứ tự log, thời điểm bắt đầu và kết thúc khác nhau nhưng vẫn đúng.
- Xác định điều kiện một nút sẵn sàng trong pipeline theo batch và theo stream; nhận diện ảnh hưởng của backpressure, xử lý nhiều đầu vào và trạng thái.
- Thiết kế cách giữ thứ tự khi cần, đồng thời hiểu chi phí về độ trễ, bộ nhớ và mức song song.
- Hiện thực và kiểm chứng các ràng buộc phụ thuộc bằng Java `CompletableFuture`, và liên hệ với Reactive Streams.

## 1. Quan hệ phụ thuộc chỉ tạo ra thứ tự từng phần

Giả sử một hệ thống nhận danh sách đơn hàng, xử lý theo đồ thị:

~~~mermaid
flowchart LR
    A["A: đọc đơn hàng"] --> B["B: đếm đơn hợp lệ"]
    A --> C["C: tính tổng tiền"]
    B --> D["D: ghép báo cáo"]
    C --> D
    D --> E["E: lưu báo cáo"]
~~~

Ý nghĩa các cạnh:

- A phải cung cấp dữ liệu cần thiết trước khi B và C có thể xử lý dữ liệu đó.
- D cần kết quả từ **cả B lẫn C**; D chưa đủ đầu vào nếu một nhánh vẫn chưa có kết quả.
- E phụ thuộc vào báo cáo từ D.
- **Giữa B và C không có cạnh phụ thuộc**. Đồ thị không bắt buộc B phải chạy trước C hoặc C phải chạy trước B.

Nếu ký hiệu `X ≺ Y` là “Y cần đầu ra từ X”, ta có:

~~~text
A ≺ B        A ≺ C
B ≺ D        C ≺ D
D ≺ E
~~~

Từ tính bắc cầu, suy ra `A ≺ D`, `A ≺ E`, `B ≺ E`, `C ≺ E`. Không suy ra `B ≺ C` hay `C ≺ B`. Vì vậy, quan hệ phụ thuộc xác định một **thứ tự từng phần (partial order)**, không nhất thiết là một **thứ tự toàn phần (total order)**.

### Thứ tự tô-pô là gì?

Với một **đồ thị có hướng không chu trình (DAG)**, thứ tự tô-pô là một danh sách các nút sao cho với mỗi cạnh `X → Y`, X xuất hiện trước Y trong danh sách.

Hai thứ tự tô-pô hợp lệ của đồ thị trên:

~~~text
A, B, C, D, E
A, C, B, D, E
~~~

Thứ tự `A, B, D, C, E` **không hợp lệ**, vì D xuất hiện trước C dù D phụ thuộc vào C.

> **Điểm mấu chốt:** thứ tự tô-pô là một cách **liệt kê tuyến tính** các phụ thuộc của DAG. Nó hỗ trợ lập kế hoạch và kiểm tra tính hợp lệ, nhưng **không mô tả đầy đủ** một lần chạy thực tế có nhiều tác vụ đồng thời.

Tính chất này cũng giải thích vì sao không nhất thiết phải tạo một “thứ tự chuẩn duy nhất” cho các nút độc lập. Chỉ những quan hệ phụ thuộc được quy định mới cần được bảo toàn.

### Không nhầm phụ thuộc dữ liệu với “nút trước phải chạy xong hoàn toàn”

Trong mô hình **mỗi nút tạo ra một kết quả batch/future duy nhất**, nút sau thường chỉ bắt đầu sau khi future upstream hoàn tất và công bố kết quả. Khi đó có thể xem cạnh là phụ thuộc hoàn tất.

Nhưng trong **mô hình streaming**, một transform có thể bắt đầu xử lý ngay sau khi nhận **phần tử đầu tiên**, trong lúc source vẫn tiếp tục phát các phần tử tiếp theo. Ví dụ:

~~~text
Thời điểm          t1         t2         t3         t4
Source         phát x1    phát x2    phát x3      ...
Transform      xử lý x1   xử lý x2   xử lý x3     ...
Sink           nhận y1    nhận y2    nhận y3     ...
~~~

Source và transform có thể **cùng đang hoạt động**. Phụ thuộc cần hiểu theo **giá trị/token/sự kiện** và điều kiện kích hoạt của toán tử, không mặc định theo thời điểm toàn bộ nút kết thúc. Đặc biệt, các toán tử tổng hợp cuối batch, đếm toàn bộ luồng hoặc `collectList` có thể phải đợi tín hiệu hoàn tất trước khi sinh một kết quả cuối.

## 2. Phân biệt bốn loại “thứ tự”

| Khái niệm | Câu hỏi được trả lời | Nguồn quy định | Ví dụ |
|---|---|---|---|
| **Thứ tự phụ thuộc** | Ai cần dữ liệu của ai? | Cạnh đồ thị và ngữ nghĩa toán tử | D cần B và C |
| **Thứ tự tô-pô** | Liệt kê các nút DAG thế nào cho không trái phụ thuộc? | Một phép sắp xếp hợp lệ | A–B–C–D–E |
| **Thứ tự lập lịch/bắt đầu** | Tác vụ nào được cấp worker để chạy trước? | Runtime, tài nguyên, hàng đợi, mức ưu tiên | C bắt đầu trước B |
| **Thứ tự hoàn tất/quan sát** | Kết quả, log, side effect nào xuất hiện trước? | Thời lượng chạy, I/O, độ trễ, cách thu kết quả | B hoàn tất trước C, hoặc ngược lại |

Không nên suy diễn thứ tự hoàn tất từ thứ tự viết lệnh khởi tạo future, thứ tự đăng ký callback hay vị trí các nút trong sơ đồ. Việc *đăng ký* một tác vụ khác với việc tác vụ đó *bắt đầu*, và bắt đầu trước cũng không có nghĩa hoàn tất trước.

Ví dụ hai lịch chạy **đều hợp lệ** của cùng đồ thị A → {B, C} → D → E:

| Thời đoạn minh họa | Lần chạy 1, đủ hai worker | Lần chạy 2, tài nguyên hạn chế hoặc I/O trễ |
|---|---|---|
| 1 | A cung cấp dữ liệu | A cung cấp dữ liệu |
| 2 | B và C bắt đầu gần đồng thời | C được lên lịch trước; B vẫn chờ worker |
| 3 | B hoàn tất, C vẫn xử lý | C hoàn tất; B bắt đầu |
| 4 | C hoàn tất | B hoàn tất |
| 5 | D ghép B + C | D ghép B + C |
| 6 | E ghi báo cáo | E ghi báo cáo |

Hai lần chạy có log khác nhau, nhưng đều giữ nguyên quy tắc: **D chỉ dùng kết quả sau khi B và C có dữ liệu hợp lệ**, E chỉ ghi sau khi D có báo cáo.

Điều cần phân biệt thêm:

- **Thứ tự bắt đầu:** B có thể bắt đầu trước C.
- **Thứ tự hoàn tất:** C vẫn có thể kết thúc trước B nếu B làm nhiều việc hơn hoặc đợi I/O.
- **Thứ tự log:** thông báo từ nhiều thread có thể xen kẽ theo cách khó dự đoán; log không tự chứng minh quan hệ phụ thuộc trừ khi có mã định danh/timestamp thích hợp.
- **Thứ tự lưu bền:** việc gọi hàm ghi trước không đảm bảo dữ liệu được commit trước ở hệ thống bên ngoài.

## 3. Khi nào một nút được coi là sẵn sàng?

Một cách mô hình hóa đơn giản cho tác vụ theo batch:

~~~text
WAITING_INPUT  --(đủ đầu vào)-->  READY
READY          --(được cấp tài nguyên)--> RUNNING
RUNNING        --(hoàn tất thành công)--> SUCCEEDED
RUNNING        --(lỗi)--> FAILED
READY/RUNNING  --(hủy)--> CANCELLED
~~~

**READY** chỉ nói rằng các phụ thuộc bắt buộc đã được thỏa mãn. Điều này không bảo đảm tác vụ được chạy ngay: có thể thiếu thread, CPU, memory, kết nối database hoặc quyền thực thi. Bên cạnh đó, thao tác chạy có thể chuyển sang trạng thái chờ I/O rồi tiếp tục.

Với graph batch, một mô hình “đủ mọi predecessor” thường hữu ích; tuy nhiên **không phải mọi toán tử nhiều đầu vào đều có quy tắc đó**.

| Toán tử/nút | Khi nào có thể phát một kết quả? | Thứ tự cần lưu ý |
|---|---|---|
| `map` trên stream | Có phần tử đầu vào | Tùy operator có xử lý tuần tự hay chạy async/concurrent |
| `merge` | Một trong các upstream có phần tử hợp lệ | Kết quả từ nhiều nhánh có thể đan xen |
| `zip` | Có phần tử tương ứng từ **mỗi** upstream | Ghép theo vị trí trong từng luồng |
| `combineLatest` | Mỗi upstream đã có ít nhất một giá trị, sau đó có cập nhật | Kết quả theo những giá trị mới nhất tại thời điểm xử lý |
| `join` theo khóa/cửa sổ | Có phần tử khớp theo điều kiện của phép join | Có thể cần đợi, giữ state và xử lý dữ liệu đến muộn |
| `reduce` cuối batch | Batch/stream hữu hạn đã hoàn tất | Một kết quả tổng cuối |
| `thenCombine` của hai `CompletableFuture` | Cả hai future hoàn tất **thành công** | Không yêu cầu future nào hoàn thành trước |
| `anyOf` của `CompletableFuture` | Một future đầu tiên hoàn tất, kể cả thất bại | Kết quả theo hoàn tất, không theo vị trí khai báo |

Với `thenCombine`, nếu một future thất bại, phép kết hợp thành công không thể thực hiện; quá trình hoàn tất bất thường của future kết hợp còn phụ thuộc việc các future đầu vào kết thúc ra sao. Ở luồng liên tục, các toán tử có thể tiếp tục phát kết quả trước khi upstream đóng.

### Đồng bộ hóa tại điểm fan-in

~~~mermaid
flowchart TD
    S["Đọc đơn hàng"] --> V["Validate"]
    V --> B["Đếm số đơn hợp lệ"]
    V --> C["Cộng doanh thu"]
    B --> J["Ghép báo cáo: COUNT + TOTAL"]
    C --> J
    J --> K["Ghi sink"]
~~~

Nút J biểu diễn **join/barrier logic** giữa hai nhánh B và C: nó không được lấy số đếm từ batch N và doanh thu từ batch N+1. Ngoài việc “đủ kết quả”, thiết kế còn phải quy định **khóa tương quan** như batchId, windowId, storeId hoặc eventId để ghép đúng dữ liệu.

Trong một luồng sự kiện có cửa sổ, “đủ” không chỉ có nghĩa là đã thấy bản ghi từ cả hai phía; đôi khi cần chờ watermark hoặc điều kiện đóng cửa sổ. Nếu không quy định khóa, cửa sổ và thời điểm đóng, kết quả ghép có thể sai dù mọi tác vụ đều chạy đúng thứ tự phụ thuộc.

## 4. Scheduler biến thứ tự từng phần thành lịch chạy

**Scheduler/runtime** quyết định tác vụ ready nào được cấp tài nguyên, nơi chạy và thời điểm chạy. Một số yếu tố khiến lịch thực tế thay đổi:

- **Số worker và giới hạn concurrency:** hai nhánh độc lập có thể phải xếp hàng nếu chỉ còn một worker.
- **Loại tác vụ:** tính toán CPU, chờ mạng và ghi database có đặc điểm khác nhau; một worker bị giữ lâu có thể gây trễ nhánh khác.
- **Thời điểm dữ liệu đến:** nguồn từ xa có thể đến chậm hơn nguồn nội bộ; retry và khởi tạo kết nối làm thời gian biến động.
- **Mức ưu tiên/fairness:** một hàng đợi phục vụ nhiều pipeline có thể trì hoãn tác vụ dù nó đã ready.
- **Phân vùng và vị trí dữ liệu:** dữ liệu ở node khác cần truyền qua mạng; worker gần dữ liệu có thể được ưu tiên để giảm chi phí truyền.
- **Backpressure và giới hạn bộ đệm:** downstream chưa sẵn sàng nhận tiếp thì upstream có thể phải tạm ngừng hoặc điều tiết lượng công việc.
- **Lỗi, hủy và retry:** một tác vụ được chạy lại sau lỗi có thời gian hoàn tất khác lần đầu; retry cũng có thể lặp lại side effect nếu không thiết kế an toàn.

Một DAG thường có nhiều lịch hợp lệ. Do đó, runtime có thể tối ưu theo throughput, latency, tài nguyên hoặc mức ưu tiên, miễn là vẫn tuân thủ các ràng buộc ngữ nghĩa.

### Đường găng (critical path)

Để ước lượng độ trễ theo batch, ta có thể dùng **đường găng**: đường phụ thuộc có tổng thời lượng dài nhất. Giả sử:

~~~text
A: 2 ms
B: 5 ms
C: 3 ms
D: 2 ms

Đồ thị: A -> B -> D
          \-> C -/
~~~

Với đủ worker, không tính chi phí điều phối/truyền dữ liệu và mỗi nút chỉ chạy sau khi predecessor hoàn tất:

- Đường `A → B → D`: 2 + 5 + 2 = **9 ms**.
- Đường `A → C → D`: 2 + 3 + 2 = **7 ms**.
- Thời gian tối thiểu trong mô hình này là **9 ms**, không phải tổng 12 ms của cả bốn nút.

Công thức cho nút v theo mô hình batch:

~~~text
EST(v) = max{ EFT(u) | u là predecessor của v }
EFT(v) = EST(v) + duration(v)

Nếu không có predecessor: EST(v) = 0.
~~~

`EST` là thời điểm bắt đầu sớm nhất, `EFT` là thời điểm kết thúc sớm nhất. Công thức mang tính **lý tưởng hóa**: nếu chỉ có một worker, A, B, C, D phải tranh tài nguyên và lịch thực tế có thể dài hơn. Nếu nút xử lý stream theo từng sự kiện, mô hình kết thúc toàn nút này cũng không biểu diễn đầy đủ sự chồng lấp giữa các giai đoạn.

Ý nghĩa thực tiễn: tăng số worker có thể giảm thời gian chờ tài nguyên, nhưng không thể bỏ qua phụ thuộc ở đường găng. Tối ưu nút nằm trên đường găng có thể tác động trực tiếp hơn tối ưu nút rất nhanh ở một nhánh không quyết định điểm kết thúc.

## 5. Hợp lệ về phụ thuộc chưa chắc đã cho kết quả xác định

Hai lịch chạy cùng thỏa DAG vẫn có thể tạo ra kết quả khác nhau nếu các nhánh độc lập có **tác dụng phụ chung**, phép tính phụ thuộc thứ tự hoặc cách ghép luồng không bảo toàn trật tự mong muốn.

### Trường hợp kết quả ổn định

Một danh sách đơn hàng bất biến được đưa tới:

~~~text
B = count(validOrders)    // tính số đơn
C = sum(amount)           // tính tổng tiền
D = (B, C)                // ghép theo hai trường cố định
~~~

Nếu B và C thuần (pure), đọc cùng phiên bản dữ liệu và kết quả không phụ thuộc trạng thái dùng chung, việc B hoàn tất trước hay C hoàn tất trước **không làm đổi** giá trị D. Hàm ghép đặt đúng kết quả theo tên/trường thay vì theo “ai trả về trước”.

### Trường hợp kết quả phụ thuộc lịch

~~~text
Ban đầu sharedCounter = 0
B: đọc sharedCounter, cộng 1, ghi lại
C: đọc sharedCounter, cộng 1, ghi lại
~~~

Nếu hai tác vụ cùng đọc giá trị 0 trước khi ghi, kết quả cuối có thể là 1 thay vì 2. Đây là **race condition do cập nhật trạng thái dùng chung thiếu đồng bộ**; DAG không tự ngăn lỗi này vì B và C không có cạnh phụ thuộc nhau.

Ngay cả khi phép ghi đã đồng bộ, nếu B và C đều ghi đè trường `status` bằng các giá trị khác nhau, kết quả “last writer wins” vẫn phụ thuộc ai ghi cuối. Muốn xác định kết quả, phải định nghĩa quy tắc hòa giải, phiên bản hoặc thứ tự nghiệp vụ.

Một ví dụ khác: `A - B` khác `B - A`. Nếu `merge` các kết quả rồi dùng `reduce` với phép toán không giao hoán/không kết hợp, kết quả có thể thay đổi theo thứ tự nhận. Ngay cả phép cộng số thực cũng có thể khác một ít do sai số làm tròn và thứ tự cộng.

### Bốn dạng “đúng” cần kiểm tra riêng

| Thuộc tính | Câu hỏi | Cách kiểm tra |
|---|---|---|
| **Đúng phụ thuộc** | Nút có chỉ dùng input đã sẵn sàng và đúng khóa? | Đồ thị, trạng thái future, dữ liệu correlation |
| **Đúng kết quả** | Mọi lịch hợp lệ có cho cùng kết quả cần thiết? | Pure functions, tính giao hoán/kết hợp, quản lý state |
| **Đúng thứ tự nghiệp vụ** | Có cần xử lý một khóa/phiên/số thứ tự theo trật tự? | Partition theo key, trình tự event, operator bảo toàn thứ tự |
| **Đúng hiệu ứng bên ngoài** | Retry/song song có gây ghi trùng hoặc thứ tự commit sai? | Idempotency, unique key, transaction, ack |

Đừng sử dụng thứ tự in log trong một lần thử làm bằng chứng duy nhất rằng một chương trình an toàn khi chạy đồng thời.

## 6. Ví dụ Java: CompletableFuture biểu diễn phụ thuộc, runtime quyết định lịch

Ví dụ Java 17+ sau tạo một source dữ liệu; hai transform độc lập `count` và `sum`; một nút `thenCombine` để ghép báo cáo; và một sink ghi kết quả. Cả hai nhánh tính toán đều nhận dữ liệu sau khi source hoàn tất, còn **thứ tự bắt đầu/kết thúc giữa hai nhánh là không được bảo đảm**.

~~~java
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class ExecutionOrderDemo {
    record Order(String id, long amountCents, boolean paid) {}
    record Summary(long paidCount, long totalCents) {}

    private static void trace(String label) {
        System.out.printf("[%s] %s%n",
            Thread.currentThread().getName(), label);
    }

    public static void main(String[] args) {
        ExecutorService workers = Executors.newFixedThreadPool(3);

        try {
            // Source: sinh ra một batch dữ liệu.
            CompletableFuture<List<Order>> source =
                CompletableFuture.supplyAsync(() -> {
                    trace("A: source");
                    return List.of(
                        new Order("o1", 120_000L, true),
                        new Order("o2",  50_000L, false),
                        new Order("o3",  80_000L, true)
                    );
                }, workers);

            // Transform chung; chỉ có dữ liệu sau khi A hoàn tất.
            CompletableFuture<List<Order>> paidOrders =
                source.thenApplyAsync(orders -> {
                    trace("V: filter paid");
                    return orders.stream().filter(Order::paid).toList();
                }, workers);

            // Fan-out: B và C phụ thuộc vào V, không phụ thuộc lẫn nhau.
            CompletableFuture<Long> count =
                paidOrders.thenApplyAsync(orders -> {
                    trace("B: count started");
                    long result = orders.size();
                    trace("B: count completed");
                    return result;
                }, workers);

            CompletableFuture<Long> total =
                paidOrders.thenApplyAsync(orders -> {
                    trace("C: sum started");
                    long result = orders.stream()
                        .mapToLong(Order::amountCents).sum();
                    trace("C: sum completed");
                    return result;
                }, workers);

            // Fan-in: D có đủ dữ liệu khi cả count và total thành công.
            CompletableFuture<Summary> summary =
                count.thenCombine(total, (n, cents) -> {
                    trace("D: join count + total");
                    return new Summary(n, cents);
                });

            // Sink chạy sau D; kết quả cuối được chờ bằng join().
            CompletableFuture<Void> sink =
                summary.thenAcceptAsync(s -> {
                    trace("E: write report");
                    System.out.printf("count=%d, total=%d%n",
                        s.paidCount(), s.totalCents());
                }, workers);

            sink.join();
        } finally {
            workers.shutdown();
        }
    }
}
~~~

**Kết quả số học bất biến của dữ liệu mẫu:**

~~~text
count=2, total=200000
~~~

Log `A`, `V`, `B`, `C`, `D`, `E` sẽ phản ánh lịch thực thi của mỗi lần chạy. Có thể thấy B trước C, C trước B hoặc các dòng “started/completed” xen kẽ; **không được giả định một thứ tự cố định cho B và C**. Khi chạy quá nhanh, một số lần thử có thể trông tuần tự dù mã cho phép concurrency.

Một vài quy tắc API cần nhớ:

| API | Phụ thuộc được mô tả | Ngữ nghĩa thứ tự cần nhớ |
|---|---|---|
| `supplyAsync` | Tạo công việc độc lập trên executor | Được lên lịch khi gọi, thời điểm chạy phụ thuộc executor |
| `thenApply` | Kết quả stage trước → transform kế tiếp | Không bắt buộc tạo thread mới; callback có thể chạy trên thread hoàn tất stage trước hoặc thread gọi phù hợp |
| `thenApplyAsync(..., executor)` | Như trên, nhưng gửi tác vụ tới executor | Không ép thứ tự so với các nhánh độc lập |
| `thenCombine` | Hai future → một kết quả | Chờ cả hai hoàn tất thành công; không bắt buộc B trước C |
| `thenCompose` | Nối thêm một stage async phụ thuộc kết quả trước | Tránh future lồng nhau; thường dùng gọi I/O async |
| `allOf` | Chờ một tập các future | Không tự thu gom kết quả, không đảm bảo thứ tự hoàn tất |
| `anyOf` | Dùng future hoàn tất đầu tiên | Hữu ích cho một số chiến lược cạnh tranh, nhưng không đồng nghĩa tự hủy các future còn lại |
| `join` | Chờ future hoàn tất và lấy kết quả | Ném `CompletionException` khi hoàn tất bất thường; không quyết định lịch chạy của các nhánh |

Lưu ý: `thenApply` không có hậu tố `Async` có thể chạy ngay khi stage trước đã hoàn tất tại thời điểm đăng ký. Không nên dựa vào một thread cụ thể để thực hiện side effect, truy cập thread-local hay bảo đảm khả năng đáp ứng. Tách executor CPU/I/O và giới hạn tài nguyên khi áp dụng thực tế.

### Muốn ép thứ tự giữa hai nhánh thì sao?

Nếu nghiệp vụ đòi **B phải hoàn thành trước khi C bắt đầu**, phải bổ sung phụ thuộc rõ ràng. Ví dụ:

~~~java
CompletableFuture<Long> count = paidOrders.thenApply(orders ->
    (long) orders.size());

// C không còn là nhánh song song: chỉ bắt đầu sau B.
CompletableFuture<Long> totalAfterCount =
    count.thenCombine(paidOrders, (n, orders) ->
        orders.stream().mapToLong(Order::amountCents).sum());
~~~

Ở ví dụ này, phép tính tổng trong `thenCombine` chỉ chạy khi count và paidOrders đều hoàn tất. Vì count đã phụ thuộc paidOrders nên về logic **count hoàn tất trước khi phép tính tổng bắt đầu**. Tuy nhiên cách viết làm tăng phụ thuộc và giảm khả năng song song; chỉ thêm cạnh khi **nghiệp vụ thực sự yêu cầu**, chẳng hạn một bước phải dùng phiên bản state do bước trước đã commit.

Nếu chỉ muốn kết quả xuất theo thứ tự trường `count, total`, **không cần** ép B chạy trước C: `new Summary(n, cents)` trong `thenCombine` đã giữ vai trò hai đầu vào bằng vị trí của hai future.

## 7. Reactive Streams: thứ tự sự kiện và thứ tự hoàn thành tác vụ async

Trong stream, cần phân biệt:

1. **Thứ tự phát từ source:** ví dụ các phần tử 1, 2, 3 theo thứ tự của một subscription.
2. **Thứ tự chạy công việc trên từng phần tử:** tác vụ cho phần tử 3 có thể hoàn thành trước phần tử 1 nếu các công việc được chạy đồng thời.
3. **Thứ tự phát kết quả xuống sink:** phụ thuộc toán tử ghép/flatten có giữ trật tự gốc hay phát theo thời điểm kết quả có sẵn.
4. **Thứ tự sự kiện nghiệp vụ:** event time hoặc sequenceNumber có thể khác thứ tự message đến hệ thống.

Trong giao thức Reactive Streams, các tín hiệu đến một Subscriber trên cùng subscription được yêu cầu **tuần tự** (serial), tránh việc `onNext` trên chính subscriber đó bị gọi đồng thời không kiểm soát. Điều này **không có nghĩa** mọi công việc async do subscriber tạo ra đều hoàn tất theo thứ tự input; cũng không có nghĩa các publisher, partition hoặc subscription khác nhau có chung một thứ tự toàn cục.

### flatMap, concatMap và flatMapSequential

Trong Project Reactor (ví dụ sau cần thư viện `reactor-core`), ba toán tử thường gặp có khác biệt đáng kể:

| Toán tử | Xử lý các inner publisher | Thứ tự phát kết quả |
|---|---|---|
| `flatMap` | Có thể đăng ký và xử lý nhiều inner publisher đồng thời | Kết quả có thể xen kẽ, không bảo toàn thứ tự outer |
| `concatMap` | Xử lý các inner publisher theo thứ tự, lần lượt | Bảo toàn thứ tự các nhóm kết quả theo outer |
| `flatMapSequential` | Có thể đăng ký/xử lý nhiều inner đồng thời | Giữ thứ tự các nhóm kết quả theo outer nhờ đệm kết quả đến sớm |

~~~java
import java.time.Duration;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public class OrderingOperatorsDemo {
    public static void main(String[] args) {
        Flux<Integer> input = Flux.just(1, 2, 3);

        // Chỉ mô phỏng lời gọi async, phần tử đầu có độ trễ lớn hơn.
        java.util.function.Function<Integer, Mono<Integer>> asyncWork =
            i -> Mono.delay(Duration.ofMillis((4 - i) * 100L))
                     .map(tick -> i * 10);

        System.out.println("flatMap: "
            + input.flatMap(asyncWork).collectList().block());

        System.out.println("concatMap: "
            + input.concatMap(asyncWork).collectList().block());

        System.out.println("flatMapSequential: "
            + input.flatMapSequential(asyncWork).collectList().block());
    }
}
~~~

Với độ trễ mô phỏng, `flatMap` **có thể** in `[30, 20, 10]` do kết quả cho phần tử 3 sẵn sàng trước; đó là kết quả minh họa, không phải cam kết cố định về lịch thread hoặc timing. `concatMap` và `flatMapSequential` cho `[10, 20, 30]` trong ví dụ này vì chúng duy trì thứ tự outer. `concatMap` hạn chế concurrency giữa các inner; `flatMapSequential` có thể xử lý đồng thời nhưng tốn bộ đệm nếu một inner trước đó chậm.

**Lưu ý với batch/stream vô hạn:** `collectList().block()` chỉ dùng ở đây để nhìn kết quả của luồng hữu hạn. Nếu source không kết thúc thì `collectList` có thể không hoàn tất và có thể dùng nhiều bộ nhớ. Production thường xử lý stream theo subscription, sink và giới hạn demand, không gom hết vào một list.

### Backpressure không tương đương với giữ thứ tự

**Backpressure** quy định bên phát không vượt quá nhu cầu nhận đã được báo bởi downstream (hoặc dùng chính sách đệm/điều tiết phù hợp của runtime). Cơ chế này giúp kiểm soát **lượng phần tử đang chờ**, nhưng không tự biến một phép `flatMap` có concurrency thành phép toán phát kết quả theo thứ tự đầu vào.

Ngược lại, việc buộc chờ một phần tử chậm để giữ thứ tự có thể gây **head-of-line blocking**: phần tử 2 và 3 đã xử lý xong nhưng vẫn phải đợi phần tử 1 để sink thấy 1, 2, 3. Khi một hệ thống đòi vừa throughput cao vừa trật tự toàn cục trên stream lớn, đây là ràng buộc thiết kế quan trọng.

## 8. Các dạng thứ tự trong hệ phân tán

Khi dataflow chạy trên nhiều máy, ngoài scheduler còn có độ trễ mạng, phân vùng, đồng hồ hệ thống và retry. Hai sự kiện xuất hiện trong thời gian khác nhau trên hai máy **không đủ** để suy ra quan hệ nhân quả hoặc thứ tự nghiệp vụ chính xác.

### Thứ tự trong một partition so với toàn cục

Một broker có thể đảm bảo thứ tự message **trong từng partition** nhưng không cung cấp thứ tự toàn cục giữa mọi partition. Nếu chuỗi cập nhật của cùng tài khoản yêu cầu đúng trình tự, hệ thống thường phân vùng theo `accountId` để những sự kiện cùng khóa được đưa qua một luồng xử lý có thứ tự; vẫn cần kiểm tra quy tắc của broker/runtime và trường hợp retry hoặc rebalancing.

~~~mermaid
flowchart LR
    S["Source: sự kiện giao dịch"] --> P["Partition theo accountId"]
    P --> A["Worker A: key A"]
    P --> B["Worker B: key B"]
    A --> O["Sink: cập nhật số dư"]
    B --> O
~~~

Các sự kiện của tài khoản A có thể cần thứ tự A1 → A2 → A3, nhưng không nhất thiết yêu cầu A2 chạy trước B1 của tài khoản B. **Bảo toàn thứ tự theo khóa** thường mở rộng tốt hơn đòi một thứ tự toàn cục cho mọi tài khoản.

### Event time, ingestion time và processing time

| Loại thời gian | Ý nghĩa | Ví dụ |
|---|---|---|
| **Event time** | Thời điểm sự kiện xảy ra theo nguồn nghiệp vụ | Khách thanh toán lúc 10:00:01 |
| **Ingestion time** | Thời điểm hệ thống thu nhận sự kiện | Broker nhận lúc 10:00:05 |
| **Processing time** | Thời điểm stage xử lý sự kiện | Worker tính toán lúc 10:00:07 |

Sự kiện có event time sớm hơn vẫn có thể đến hệ thống muộn hơn vì mất kết nối hoặc retry. Do đó, sắp xếp theo thời điểm worker hoàn tất **không thay thế** được xử lý sự kiện theo event time. Trong hệ xử lý luồng có cửa sổ, **watermark** cung cấp thông tin tiến triển của event time để runtime quyết định khi nào có thể đóng hoặc cập nhật cửa sổ theo chính sách late events.

### Retry và ghi kết quả

Ví dụ một tác vụ đã commit dữ liệu vào sink nhưng phản hồi bị mất; runtime coi nó thất bại và chạy lại. **Thứ tự tác vụ bắt đầu** của lần retry không cho biết hiệu ứng ghi trước đó có thành công hay chưa. Vì vậy:

- Gắn `eventId`, `attempt`, `partitionId`, `sequenceNumber` hoặc `windowId` khi phù hợp để phân biệt dữ liệu và lần chạy.
- Dùng idempotency key/upsert/unique constraint để ngăn ghi trùng nếu cùng thao tác được phát lại.
- Phân biệt **hoàn tất tác vụ**, **sink nhận dữ liệu** và **sink commit dữ liệu bền vững**.
- Chỉ ack nguồn theo mức đảm bảo đã định nghĩa, không mặc định gọi API ghi đồng nghĩa đã commit.

Một điểm join có thể đã nhận kết quả từ hai task “thành công”, nhưng muốn nhất quán xuyên hệ thống vẫn phải xác định kết quả thuộc cùng phiên bản/checkpoint của dữ liệu.

## 9. Chọn chính sách thứ tự phù hợp với nghiệp vụ

| Nhu cầu | Cách thiết kế thường gặp | Đánh đổi |
|---|---|---|
| Các phép tính thuần độc lập, chỉ cần kết quả cuối | Chạy song song, fan-in bằng `thenCombine`/`allOf` | Tốt cho throughput; log khó có thứ tự cố định |
| B phải đọc state sau khi A commit | Thêm cạnh phụ thuộc/transaction hoặc phiên bản rõ ràng | Giảm khả năng song song |
| Cần giữ thứ tự input khi gọi async | `concatMap` hoặc `flatMapSequential` | `concatMap` hạn chế concurrency; `flatMapSequential` cần buffer |
| Chỉ cần giữ thứ tự trong một khóa | Partition theo key, xử lý tuần tự mỗi key | Hot key có thể tạo điểm nghẽn |
| Không yêu cầu thứ tự, chỉ cần đủ kết quả | `flatMap`, `merge` phù hợp | Phải ghép theo ID/khóa, không theo vị trí đến |
| Tổng hợp theo event time | Window + watermark + late-data policy | Có độ trễ/chỉnh sửa kết quả muộn |
| Nhiều sink đều phải hoàn tất | Chờ đủ future/ack, xử lý lỗi từng sink | Chờ đủ không đồng nghĩa atomic commit xuyên nhiều hệ thống |

Một quy tắc thực dụng: **chỉ tạo thêm cạnh phụ thuộc khi kết quả hoặc side effect thật sự cần thứ tự đó**. Tạo thứ tự giả làm mất concurrency; thiếu thứ tự thật tạo race condition và kết quả sai.

## 10. Quan sát và kiểm thử thứ tự thực tế

### Nên ghi gì để giải thích lịch chạy?

Với mỗi task invocation, hệ thống có thể ghi:

~~~text
traceId, eventId/batchId, nodeId, partitionId, attempt
readyAt, startedAt, finishedAt, status
inputVersion, outputVersion, workerId
queueWaitMs, executionMs, downstreamWaitMs
~~~

Từ đó có thể phân biệt chờ dữ liệu, chờ worker và thời gian chạy. Khi đo thời lượng trong cùng tiến trình, nên dùng đồng hồ đơn điệu phù hợp; timestamp đồng hồ tường giữa các máy có thể lệch nên cần bối cảnh đồng bộ đồng hồ và correlation ID để suy luận. Một biểu đồ Gantt từ trace hữu ích nhưng **một trace chỉ là một lịch cụ thể**, không phải bằng chứng rằng hệ thống luôn chạy theo lịch đó.

### Các tình huống nên kiểm tra

1. **Đảo thứ tự nhánh độc lập:** cố ý để C hoàn tất trước B và ngược lại; báo cáo có giữ cùng kết quả không?
2. **Giảm worker:** chạy với một worker, rồi nhiều worker; kết quả nghiệp vụ có giữ nguyên không?
3. **Tạo lỗi tại một nhánh:** B thất bại khi C thành công; D/sink có tránh ghi kết quả giả hoặc báo thành công sai không?
4. **Tăng độ trễ sink:** khi sink chậm, bộ đệm hoặc hàng đợi có giới hạn không; source có backpressure không?
5. **Sự kiện đến muộn và trùng:** eventId trùng hoặc timestamp đảo thứ tự có làm thống kê sai không?
6. **Hủy một tác vụ:** các tác vụ không còn cần thiết có được hủy, hoặc tài nguyên được giải phóng phù hợp không?

Khi muốn kiểm thử race, sử dụng đồng bộ hóa có chủ đích như barrier/latch, dữ liệu kiểm thử xác định và bất biến đầu ra. Không dựa riêng vào `Thread.sleep` để “bảo đảm” thời điểm thread nào chạy trước: sleep có thể làm xác suất thay đổi nhưng không là hợp đồng lập lịch.

### Bảng quyết định khi gặp lỗi thứ tự

| Triệu chứng | Khả năng cần kiểm tra | Hướng sửa |
|---|---|---|
| Báo cáo thiếu một nhánh | Join/ack sai, ghép khác batch | Dùng fan-in đúng và khóa tương quan |
| Kết quả thay đổi mỗi lần chạy | State dùng chung, reduce không phù hợp, merge không xác định | Loại race, chọn phép toán/ordering hợp lệ |
| Một phần tử chậm giữ toàn bộ sink | Cần ordered output sau công việc async | Đánh giá `concatMap`, `flatMapSequential`, partition theo key |
| Queue tăng dù nguồn ổn định | Sink chậm, quá nhiều future, thiếu demand | Bounded concurrency, backpressure, batching |
| Thống kê theo ngày thay đổi muộn | Event time và arrival time khác nhau | Window/watermark và chính sách late events |
| Log có vẻ “D trước B” | Timestamps/log async hoặc hiểu sai token-vs-node | Trace theo batchId, eventId, phase và điều kiện phát |

## 11. Bài tập vận dụng

**Bài 1 — Sắp xếp tô-pô.** Cho các cạnh `A → C`, `B → C`, `B → D`, `C → E`, `D → E`. Hãy đưa ra **hai** thứ tự tô-pô hợp lệ và một thứ tự không hợp lệ. Giải thích tại sao C và D không bắt buộc có thứ tự trước sau.

*Gợi ý:* `A, B, C, D, E` và `B, D, A, C, E` hợp lệ; `A, C, B, D, E` sai vì C xuất hiện trước B.

**Bài 2 — Phân tích lịch thực thi.** Dùng đồ thị A → {B, C} → D; A mất 2 ms, B 7 ms, C 4 ms, D 1 ms. Hãy tính độ dài đường găng khi có đủ worker và bỏ qua overhead. Sau đó giải thích vì sao thời gian thực tế có thể lớn hơn dù không vi phạm cạnh nào.

*Gợi ý:* Đường A → B → D có 2 + 7 + 1 = **10 ms**. Chờ worker, mạng, I/O và checkpoint có thể làm lâu hơn.

**Bài 3 — Chọn toán tử giữ thứ tự.** Một nguồn phát yêu cầu `r1, r2, r3`. Xử lý r1 mất 800 ms, r2 mất 100 ms, r3 mất 200 ms. Sink phải lưu đúng thứ tự yêu cầu. Hãy so sánh `flatMap`, `concatMap` và `flatMapSequential` về kết quả, độ trễ và buffer.

*Gợi ý:* `flatMap` không đảm bảo thứ tự; `concatMap` giữ thứ tự bằng xử lý lần lượt; `flatMapSequential` có thể tính đồng thời nhưng vẫn đợi r1 trước khi phát kết quả r2/r3.

**Bài 4 — Tìm race condition.** Hai nút B và C cùng sửa object `Balance` sau A. D chờ cả hai rồi đọc số dư. Đồ thị có đủ cạnh để bảo đảm phép cộng được ghi đúng không? Hãy đề xuất một thiết kế an toàn.

*Gợi ý:* Chờ cả hai hoàn tất không sửa được lost update đã xảy ra. Có thể để B/C trả kết quả thuần rồi D tổng hợp, hoặc đặt các cập nhật vào một stage tuần tự/transaction có kiểm soát.

**Bài 5 — Thời gian sự kiện.** Có ba event: e1 (event time 10:00:01, nhận lúc 10:00:08), e2 (10:00:03, nhận lúc 10:00:04), e3 (10:00:02, nhận lúc 10:00:09). Hãy ghi thứ tự theo event time và ingestion time; giải thích vì sao sắp theo thời điểm xử lý không đủ để tổng hợp cửa sổ theo thời gian phát sinh.

*Gợi ý:* Event time: **e1, e3, e2**; ingestion time: **e2, e1, e3**.

### Câu hỏi tự kiểm tra trước khi triển khai

- Quan hệ phụ thuộc nào là bắt buộc? Nút nào độc lập và có thể chạy đồng thời?
- “Đủ dữ liệu” nghĩa là đủ một phần tử, một cặp giá trị, một batch hay kết thúc một cửa sổ?
- Kết quả có giữ nguyên khi đổi thứ tự bắt đầu/hoàn tất giữa các nhánh độc lập không?
- Khi cần thứ tự, phạm vi là **toàn cục**, **theo khóa**, **theo partition** hay **theo một batch/window**?
- Downstream chậm thì nguồn có giảm tốc được không? Hàng đợi bị giới hạn như thế nào?
- Retry/hủy/ghi sink có làm thay đổi thứ tự nghiệp vụ hoặc tạo side effect trùng không?
- Trace có đủ thông tin để phân biệt thời gian chờ dữ liệu, chờ worker và thời gian xử lý thực tế không?

Nếu trả lời được các câu hỏi này, bạn sẽ đọc được **ý nghĩa bất biến của đồ thị** và phân biệt nó với **lịch chạy có thể thay đổi** giữa các lần thực thi — năng lực cần thiết để thiết kế pipeline, scheduler, CompletableFuture và Reactive Streams đúng đắn khi hệ thống tăng mức song song hoặc phân tán.
