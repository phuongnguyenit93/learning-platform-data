# Vai trò của bộ thực thi trong việc điều phối đồ thị

Trong **dataflow programming**, chương trình được mô tả bằng **đồ thị phụ thuộc dữ liệu**: mỗi nút biểu diễn một phép tính hoặc một tác vụ, còn các cạnh biểu diễn dữ liệu cần đi từ nút này sang nút khác. Đồ thị cho biết *cái gì phụ thuộc vào cái gì*, nhưng tự nó không quyết định tác vụ nào sẽ được chạy trước, chạy trên luồng nào, có thể chạy song song bao nhiêu tác vụ, hay phải làm gì khi một tác vụ thất bại. Đó là công việc của **bộ thực thi (executor/runtime)** và cơ chế **lập lịch (scheduler)**.

Trong phạm vi nhập môn lập trình dataflow, bài này giải thích cách runtime nhận một đồ thị, theo dõi dữ liệu đã sẵn sàng, kích hoạt nút, phân phối tài nguyên và truyền kết quả. Các ý tưởng này là nền tảng cho thiết kế pipeline, ghép luồng, điều tiết tốc độ (backpressure), xử lý phân tán, cũng như các cách hiện thực bằng `CompletableFuture` và Reactive Streams.

## 1. Đồ thị mô tả phụ thuộc; bộ thực thi biến phụ thuộc thành công việc

Xét quy trình lập báo giá đơn hàng:

- **A:** tải thông tin đơn hàng.
- **B:** tra cứu tồn kho theo mã hàng đã có trong yêu cầu.
- **C:** xác nhận có đủ hàng, cần kết quả của **A** và **B**.
- **D:** tính phí giao hàng, chỉ cần kết quả của **A**.
- **E:** tạo báo giá, cần kết quả của **C** và **D**.

```mermaid
flowchart LR
    A["A. Tải đơn hàng"] --> C["C. Xác nhận đủ hàng"]
    B["B. Tra cứu tồn kho"] --> C
    A --> D["D. Tính phí giao hàng"]
    C --> E["E. Tạo báo giá"]
    D --> E
```

Đây là một **đồ thị có hướng không chu trình (DAG)**. Các nút A và B có thể bắt đầu độc lập; C phải chờ cả A và B; D có thể bắt đầu ngay khi A hoàn tất, kể cả khi B chưa xong; E phải chờ C và D. Không có yêu cầu bắt buộc C phải chạy trước D hoặc ngược lại.

**Quy tắc cốt lõi:** một nút chỉ **đủ điều kiện thực thi (ready)** khi những đầu vào bắt buộc của nó đã sẵn sàng. Việc *đủ điều kiện* khác với việc *đang chạy*: runtime có thể chưa cấp được CPU, luồng, kết nối hay tài nguyên khác để bắt đầu nút đó.

Nếu mỗi nút chạy đúng một lần và tất cả phụ thuộc đều phải hoàn thành, thuật toán lập lịch có thể dựa trên thứ tự topo của DAG. Với dataflow dạng luồng liên tục, một nút có thể được kích hoạt nhiều lần cho các phần tử dữ liệu khác nhau; runtime phải theo dõi tính sẵn sàng ở mức **từng phần tử, từng khóa hoặc từng lần tính toán**, tùy mô hình.

## 2. Những bộ phận quan trọng bên trong runtime

| Bộ phận | Trách nhiệm | Câu hỏi cần giải quyết |
| --- | --- | --- |
| Biểu diễn đồ thị | Lưu nút, cạnh, loại đầu vào và quy tắc phụ thuộc | Nút nào cần kết quả từ nút nào? |
| Bộ theo dõi trạng thái | Ghi nhận dữ liệu đầu vào, kết quả và trạng thái nút | Nút đã có đủ dữ liệu chưa? |
| Scheduler | Chọn tác vụ đủ điều kiện và quyết định thứ tự cấp phát | Nút nào được ưu tiên chạy tiếp? |
| Hàng đợi tác vụ | Giữ công việc đang chờ tài nguyên | Có bao nhiêu tác vụ đang đợi? |
| Executor / worker | Thực sự chạy hàm, phép tính hoặc lời gọi I/O | Chạy ở luồng, tiến trình hay máy nào? |
| Cơ chế truyền kết quả | Đánh thức các nút phụ thuộc khi dữ liệu hoàn tất | Kết quả được giao cho nút tiếp theo thế nào? |
| Giám sát và xử lý lỗi | Theo dõi thời gian, timeout, thất bại, hủy và thử lại | Đồ thị phải tiếp tục, dừng hay khôi phục? |

Tên gọi **scheduler**, **executor** và **runtime** đôi khi bị dùng lẫn nhau. Trong bài này, *scheduler* là phần quyết định tác vụ nào cần được chạy, *executor* là cơ chế cấp tài nguyên để chạy tác vụ, còn *runtime* là hệ thống bao trùm việc theo dõi đồ thị, trạng thái, lịch chạy và kết quả.

Một vòng xử lý điển hình:

1. Runtime nhận đồ thị và dữ liệu đầu vào; xác định các nút đã sẵn sàng.
2. Scheduler đưa những nút sẵn sàng vào hàng đợi, theo chính sách ưu tiên và giới hạn tài nguyên.
3. Executor nhận tác vụ, thực thi và thông báo thành công hoặc thất bại.
4. Runtime lưu kết quả, cập nhật những cạnh phụ thuộc và xác định các nút mới có đủ dữ liệu.
5. Quá trình lặp cho đến khi đồ thị hoàn tất, bị hủy, thất bại hoặc tiếp tục xử lý sự kiện mới.

```mermaid
flowchart TD
    I["Đầu vào / kết quả mới"] --> T["Cập nhật trạng thái phụ thuộc"]
    T --> R{"Nút đã đủ dữ liệu?"}
    R -- "Chưa" --> W["Tiếp tục chờ"]
    R -- "Rồi" --> Q["Hàng đợi ready"]
    Q --> S["Scheduler chọn tác vụ"]
    S --> X["Executor chạy tác vụ"]
    X --> O{"Kết quả"}
    O -- "Thành công" --> P["Phát kết quả đến các nút sau"]
    P --> T
    O -- "Thất bại" --> F["Xử lý lỗi / thử lại / dừng"]
```

## 3. Vòng đời của một nút và thời điểm kích hoạt

Với DAG xử lý một lần, runtime có thể sử dụng mô hình trạng thái sau:

| Trạng thái | Ý nghĩa |
| --- | --- |
| `WAITING` | Chưa có đủ các dữ liệu phụ thuộc bắt buộc |
| `READY` | Đã đủ dữ liệu, đang chờ được cấp tài nguyên |
| `RUNNING` | Tác vụ đã được worker thực thi |
| `SUCCEEDED` | Đã có kết quả hợp lệ; có thể đánh thức nút phía sau |
| `FAILED` | Tác vụ thất bại và cần áp dụng chính sách xử lý lỗi |
| `CANCELLED` | Tác vụ đã bị hủy theo chính sách của runtime |

Chuyển trạng thái phổ biến là `WAITING → READY → RUNNING → SUCCEEDED`. Thất bại có thể dẫn đến `FAILED`, thử lại hoặc kết thúc toàn bộ nhánh; trạng thái thực tế phụ thuộc framework. Với luồng sự kiện, nhiều lần kích hoạt của cùng một nút có thể tồn tại đồng thời, vì vậy không thể dùng duy nhất một trạng thái toàn cục cho mọi phần tử.

Với nút C trong ví dụ, runtime phải bảo đảm cả `order` và `inventory` đã có trước khi gọi hàm kiểm tra tồn kho. Chỉ cần A hoàn tất là **chưa đủ** để kích hoạt C. Ngược lại, D không nên bị ép chờ B vì D không phụ thuộc B. Một runtime điều phối đúng phải tôn trọng cả hai đặc điểm: **không chạy quá sớm** và **không chờ những phụ thuộc không tồn tại**.

Những nút có nhiều đầu vào thường được gọi là **join** hoặc **điểm đồng bộ**. Ngữ nghĩa join phải được định nghĩa rõ: chờ tất cả đầu vào, chờ một trong các đầu vào, ghép các phần tử theo khóa, hay ghép theo cửa sổ thời gian. Không nên mặc định mọi phép ghép luồng có cùng quy tắc.

## 4. Vì sao lập lịch theo phụ thuộc tạo ra song song

Giả sử thời gian xử lý riêng của A, B, C, D, E lần lượt là 30, 50, 20, 15 và 10 ms. Nếu thực thi tuần tự, tổng thời gian tính toán là **125 ms**. Khi A và B chạy đồng thời, D bắt đầu sau A, C bắt đầu sau cả A và B, E bắt đầu sau C và D; với tài nguyên vô hạn và bỏ qua chi phí lập lịch, thời gian tối thiểu lý tưởng là:

```text
A: 0 ───────── 30 ms ── D: 30 ── 45 ms
B: 0 ───────────────── 50 ms ── C: 50 ── 70 ms
                                      E: 70 ── 80 ms
```

**Đường găng (critical path)** là chuỗi phụ thuộc quyết định thời điểm hoàn tất sớm nhất: trong ví dụ là B → C → E, dài **80 ms**. Chạy song song giúp giảm thời gian chờ từ 125 xuống mức lý tưởng 80 ms; tuy nhiên việc thêm worker không thể làm đường găng ngắn đi nếu không thay đổi cách chia tác vụ hoặc phụ thuộc.

Trong hệ thống thật, thời gian còn chịu ảnh hưởng bởi số worker, thời gian chờ hàng đợi, tranh chấp CPU, I/O, truyền dữ liệu và tải biến động. Vì vậy **số nút sẵn sàng không đồng nghĩa số nút đang chạy**, cũng như mức song song lý thuyết không bảo đảm tốc độ tăng tương ứng.

### Chính sách lập lịch thường gặp

| Cách lập lịch | Phù hợp khi | Điểm cần cân nhắc |
| --- | --- | --- |
| FIFO cho hàng đợi `READY` | Hệ thống đơn giản, độ ưu tiên tương đương | Tác vụ dài có thể làm tác vụ ngắn chờ |
| Ưu tiên theo mức quan trọng/deadline | Một số pipeline cần độ trễ thấp | Dễ làm công việc ưu tiên thấp bị đói tài nguyên |
| Work stealing | Nhiều worker có hàng đợi cục bộ | Giảm tình trạng worker rỗi, nhưng có chi phí phối hợp |
| Giới hạn theo tài nguyên hoặc nhóm khách hàng | Cần bảo vệ CPU, bộ nhớ, API hoặc tenant | Phải cân đối công bằng với thông lượng |
| Đặt tác vụ gần dữ liệu | Đồ thị phân tán, dữ liệu lớn | Giảm truyền mạng nhưng có thể mất cân bằng tải |

**Scheduler chọn công việc; executor cấp khả năng thực thi.** Runtime có thể có một scheduler chung cùng nhiều executor: nhóm luồng chuyên cho I/O, nhóm chuyên cho CPU, hoặc các worker ở máy khác nhau. Việc tăng số luồng cho tác vụ CPU thường không giúp vượt giới hạn số lõi; tác vụ I/O phải được quản lý để không làm cạn luồng và kết nối.

## 5. Hiện thực DAG bằng Java `CompletableFuture`

`CompletableFuture` cho phép biểu diễn quan hệ phụ thuộc thông qua các phép kết hợp tương lai. Ví dụ dưới đây dùng Java 17 trở lên và hai nhóm executor để minh họa đồ thị A–E. Mã mô phỏng truy vấn dữ liệu bằng hàm đơn giản; trong ứng dụng thật, `fetchOrder` và `fetchInventory` sẽ gọi kho dữ liệu hoặc dịch vụ bên ngoài.

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class DataflowExecutorDemo {
    record Order(String id, String sku, int quantity) {}
    record Inventory(String sku, int available) {}
    record Reservation(String orderId, int quantity) {}
    record Quote(String orderId, int quantity, int shippingFee) {}

    static Order fetchOrder(String orderId) {
        return new Order(orderId, "SKU-01", 2);
    }

    static Inventory fetchInventory(String sku) {
        return new Inventory(sku, 10);
    }

    static Reservation reserve(Order order, Inventory inventory) {
        if (!order.sku().equals(inventory.sku())
                || inventory.available() < order.quantity()) {
            throw new IllegalStateException("Khong du hang");
        }
        return new Reservation(order.id(), order.quantity());
    }

    static int calculateShipping(Order order) {
        return 20_000;
    }

    static Quote buildQuote(Reservation reservation, int shippingFee) {
        return new Quote(
                reservation.orderId(), reservation.quantity(), shippingFee);
    }

    public static void main(String[] args) {
        ExecutorService ioPool = Executors.newFixedThreadPool(4);
        ExecutorService cpuPool = Executors.newFixedThreadPool(2);

        try {
            // A và B độc lập vì ID đơn hàng, SKU đã có từ yêu cầu ban đầu.
            CompletableFuture<Order> a = CompletableFuture.supplyAsync(
                    () -> fetchOrder("ORD-001"), ioPool);
            CompletableFuture<Inventory> b = CompletableFuture.supplyAsync(
                    () -> fetchInventory("SKU-01"), ioPool);

            // C chỉ chạy khi cả A và B hoàn tất thành công.
            CompletableFuture<Reservation> c = a.thenCombineAsync(
                    b, DataflowExecutorDemo::reserve, cpuPool);

            // D phụ thuộc A, không cần chờ B hoặc C.
            CompletableFuture<Integer> d = a.thenApplyAsync(
                    DataflowExecutorDemo::calculateShipping, cpuPool);

            // E là điểm hợp lưu, cần cả C và D.
            CompletableFuture<Quote> e = c.thenCombineAsync(
                    d, DataflowExecutorDemo::buildQuote, cpuPool);

            System.out.println(e.join());
        } finally {
            ioPool.shutdown();
            cpuPool.shutdown();
        }
    }
}
```

Đầu ra trong trường hợp thành công:

```text
Quote[orderId=ORD-001, quantity=2, shippingFee=20000]
```

Lưu mã thành `DataflowExecutorDemo.java`, rồi chạy `javac DataflowExecutorDemo.java` và `java DataflowExecutorDemo` với JDK 17 trở lên.

Điểm cần quan sát:

- `supplyAsync(..., ioPool)` **gửi một công việc ban đầu** đến executor.
- `thenApplyAsync(..., cpuPool)` khai báo **một nhánh phụ thuộc vào một kết quả** và yêu cầu executor thực hiện hành động tiếp theo.
- `thenCombineAsync(other, ..., cpuPool)` khai báo **điểm hợp lưu hai kết quả**: hàm kết hợp chỉ được chạy khi cả hai future hoàn tất thành công.
- `join()` chờ kết quả cuối tại luồng `main`; lỗi được báo qua `CompletionException` (trong trường hợp hoàn tất bất thường). Các callback phụ thuộc sẽ nhận trạng thái hoàn tất bất thường thay vì tự chạy bình thường.

**Phân biệt phụ thuộc với luồng thực thi:** chuỗi `thenApply` (không có `Async`) không hứa hẹn sẽ chuyển sang luồng mới; callback có thể chạy trên luồng hoàn tất future hoặc luồng khác gọi cơ chế hoàn tất. Các biến thể `Async` có executor xác định rõ nơi công việc được gửi đi, nhưng vẫn không bảo đảm thứ tự tuyệt đối giữa các nhánh độc lập.

Một điểm khác biệt quan trọng: nếu việc lấy tồn kho thực sự cần SKU được trả về từ A, B **không còn độc lập**. Khi đó phải khai báo quan hệ mới, chẳng hạn:

```java
CompletableFuture<Inventory> b = a.thenCompose(
        order -> CompletableFuture.supplyAsync(
                () -> fetchInventory(order.sku()), ioPool));
```

`thenCompose` ghép một phép tính trả về `CompletableFuture` thành một luồng phụ thuộc duy nhất; nhờ đó runtime không bắt đầu truy vấn tồn kho trước khi biết SKU. Thiết kế phụ thuộc đúng là điều kiện tiên quyết để runtime lập lịch đúng.

Ví dụ trên chỉ minh họa **DAG một lần**. Bản thân `CompletableFuture` không tự cung cấp hàng đợi giới hạn, backpressure theo số phần tử, checkpoint phân tán hoặc bảo đảm xử lý đúng một lần. Các yêu cầu đó cần cơ chế bổ sung.

## 6. Runtime cho luồng liên tục và Reactive Streams

Trong một pipeline sự kiện, đồ thị có thể giữ nguyên nhưng các nút được kích hoạt liên tục:

```text
Nguồn sự kiện → Giải mã → Kiểm tra hợp lệ → Làm giàu dữ liệu → Ghi kết quả
         1, 2, 3, ... phần tử đi qua cùng một đồ thị
```

Runtime phải giải quyết thêm các câu hỏi: một nút có thể xử lý bao nhiêu phần tử cùng lúc, thứ tự giữa các phần tử có được giữ nguyên không, kết quả ghép theo khóa nào, và điều gì xảy ra khi tốc độ đầu vào nhanh hơn đầu ra.

Trong **Reactive Streams**, `Publisher` phát dữ liệu, `Subscriber` nhận dữ liệu, và `Subscription.request(n)` biểu diễn **nhu cầu (demand)** đối với tối đa `n` phần tử tiếp theo. Publisher tuân thủ hợp đồng này phải tôn trọng lượng cầu đang tồn tại. Chẳng hạn, subscriber có thể yêu cầu năm phần tử trước, rồi yêu cầu thêm sau khi đã xử lý. Đây là cơ chế thiết yếu để phối hợp tốc độ giữa các khâu.

Tuy nhiên, **Reactive Streams không mặc nhiên tạo nhiều luồng hoặc tự phân phối công việc lên nhiều CPU**. Chạy trên executor/scheduler nào là quyết định của thư viện triển khai và các toán tử được sử dụng. Cũng cần phân biệt điều tiết nhu cầu với giới hạn số tác vụ đang chạy: hệ thống có thể cần cả hai.

### Backpressure bảo vệ đồ thị khỏi quá tải

Giả sử nguồn tạo **1.000 sự kiện/giây** nhưng nút xử lý chậm nhất chỉ hoàn thành **800 sự kiện/giây**. Nếu không có điều tiết, hàng đợi tích lũy trung bình **200 sự kiện/giây**, tức khoảng **12.000 sự kiện sau một phút** khi tải không đổi. Bộ nhớ có thể tăng cho đến khi hệ thống mất ổn định.

Runtime cần áp dụng một hoặc kết hợp các biện pháp:

- **Truyền tín hiệu demand ngược dòng:** yêu cầu nguồn giảm tốc theo khả năng xử lý thực tế.
- **Hàng đợi có giới hạn:** giới hạn số phần tử chờ; khi đầy phải xác định hành vi chờ, từ chối, chuyển sang lưu trữ bền vững hoặc loại bỏ theo chính sách.
- **Giới hạn số tác vụ đồng thời:** chặn việc mở quá nhiều lời gọi I/O hoặc chiếm nhiều bộ nhớ.
- **Chia lô, phân vùng hoặc tăng worker:** nâng thông lượng khi tài nguyên và yêu cầu thứ tự cho phép.

Không có một chính sách luôn đúng: nguồn dữ liệu có thể không hỗ trợ giảm tốc; việc loại bỏ sự kiện có thể không được chấp nhận; hàng đợi bền vững có thêm độ trễ và chi phí.

## 7. Lỗi, timeout, hủy và thực thi lại

Một nút hỏng có thể ảnh hưởng mọi nút phụ thuộc vào kết quả của nó. Runtime phải xác định rõ:

| Tình huống | Hành vi có thể chọn | Điều cần bảo đảm |
| --- | --- | --- |
| Nút trả về lỗi | Lan truyền lỗi, dùng giá trị dự phòng hoặc dừng nhánh | Không phát kết quả thành công giả |
| I/O quá thời hạn | Timeout, hủy yêu cầu, thử lại có giới hạn | Không giữ tài nguyên vô hạn |
| Worker bị dừng | Chuyển tác vụ sang worker khác hoặc khôi phục từ checkpoint | Phải biết tác vụ có thể đã tạo tác dụng phụ |
| Người dùng hủy pipeline | Ngừng nhận việc mới, lan truyền tín hiệu hủy | Giải phóng tài nguyên và xử lý tác vụ đang chạy |
| Một nhánh bị lỗi khi nhánh khác đang chạy | Chờ, hủy hoặc dùng kết quả một phần theo hợp đồng | Chính sách nhất quán, tránh kết quả khó dự đoán |

Thử lại một tác vụ **không đồng nghĩa** bảo đảm chạy đúng một lần. Nếu một nút đã gọi API thanh toán thành công nhưng mất phản hồi, việc chạy lại có thể tạo giao dịch trùng. Với thao tác có tác dụng phụ, cần cân nhắc **idempotency key**, kiểm tra trạng thái, giao dịch hoặc cơ chế chống ghi trùng. Trong hệ thống phân tán, bảo đảm *at-least-once*, *at-most-once* hay *exactly-once* phải được xét trên cả đường dữ liệu và tác dụng phụ, không chỉ từ scheduler.

Với Java, `CompletableFuture.cancel(...)` không bảo đảm dừng tác vụ đang chạy hoặc ngắt luồng thực thi; cần cơ chế hủy phù hợp với thư viện I/O và tài nguyên đang sử dụng. Đối với pipeline có timeout, cũng cần đặt giới hạn ở tầng lời gọi mạng hoặc cơ sở dữ liệu, thay vì chỉ đặt timeout cho future bao ngoài.

## 8. Khi đồ thị chạy trên nhiều máy

Trong dataflow phân tán, runtime phải quyết định **nút nào chạy trên worker nào**, chuyển dữ liệu qua mạng và khôi phục khi worker mất kết nối. Đồ thị phụ thuộc vẫn là nền tảng, nhưng mỗi cạnh có thể trở thành một lần truyền dữ liệu hoặc một lần ghi/đọc trạng thái.

Các quyết định thiết kế quan trọng gồm:

- **Vị trí dữ liệu:** đưa tác vụ đến nơi có dữ liệu hay chuyển dữ liệu đến worker khác để cân bằng tải?
- **Phân vùng theo khóa:** giữ những phần tử cùng khóa trên cùng một đơn vị xử lý nếu chúng cần chia sẻ trạng thái hoặc thứ tự.
- **Quản lý trạng thái:** lưu trong bộ nhớ, cơ sở dữ liệu hay snapshot/checkpoint để có thể phục hồi.
- **Khôi phục:** phát lại đầu vào, chạy lại nút lỗi hay khởi động lại một phần đồ thị; cần xét khả năng trùng tác dụng phụ.
- **Đồng bộ và thứ tự:** xử lý các thông điệp đến muộn, sự kiện sai thứ tự hoặc worker có tốc độ không đều.

Đối với đồ thị có **chu trình phản hồi** (ví dụ tính tổng tích lũy), các cạnh không thể luôn được xử lý như DAG một lần. Runtime cần định nghĩa trạng thái ban đầu, token khởi phát hoặc bước lặp; nếu mọi nút trong vòng đều chờ dữ liệu từ nút trước mà không có giá trị khởi đầu, toàn bộ chu trình có thể bị kẹt.

## 9. Đo lường và chẩn đoán điều phối

Độ trễ của một đồ thị thường đến từ nhiều nguồn hơn thời gian chạy hàm. Các chỉ số hữu ích gồm:

| Chỉ số | Ý nghĩa chẩn đoán |
| --- | --- |
| Thời gian chờ đủ dữ liệu | Phụ thuộc nào tạo nút thắt hoặc nguồn nào đến chậm? |
| Thời gian ở hàng đợi `READY` | Có thiếu worker, giới hạn đồng thời hay bị tranh ưu tiên? |
| Thời gian thực thi nút | Phép tính, I/O hay tài nguyên ngoài nào chậm? |
| Số tác vụ đang chờ / đang chạy | Hệ thống có tăng backlog hoặc gần mức giới hạn? |
| Độ trễ toàn đồ thị và đường găng | Nhánh nào quyết định thời gian hoàn tất thực tế? |
| Tỷ lệ lỗi, timeout, retry, hủy | Runtime đang ổn định hay có vòng thử lại gây khuếch đại tải? |
| Số phần tử được yêu cầu/đang đợi trong pipeline luồng | Tốc độ nguồn và khả năng tiêu thụ có cân bằng? |

Ví dụ: **hàng đợi `READY` dài** trong khi thời gian xử lý từng nút nhỏ thường gợi ý thiếu worker hoặc giới hạn tài nguyên; **thời gian chờ dữ liệu dài** lại thường là vấn đề ở nhánh phía trước. Thêm luồng vào executor không xử lý được một phụ thuộc nằm trên đường găng hoặc một dịch vụ đầu vào đang phản hồi chậm.

Các lỗi thiết kế dễ gặp là: chặn bằng `join()` ngay bên trong một worker của pool nhỏ trong khi các tác vụ cần thiết cũng dùng chính pool đó; tạo futures không giới hạn từ luồng đầu vào; nhầm thứ tự hoàn tất với thứ tự phát sự kiện; và để nhiều nút ghi vào trạng thái dùng chung mà không có quy tắc đồng bộ. Những vấn đề này đều liên quan trực tiếp đến cách runtime phối hợp phụ thuộc và tài nguyên.

## 10. Tự kiểm tra cách hiểu

1. Nếu A → C và B → C, C có thể bắt đầu ngay khi A xong không? **Không**, nếu cả hai là đầu vào bắt buộc.
2. Nếu A → D nhưng B không liên quan D, D có cần chờ B không? **Không**; chỉ còn phụ thuộc thực tế và khả năng được cấp tài nguyên.
3. Có bốn nút `READY` nhưng executor chỉ có hai worker. Có thể có tối đa bao nhiêu tác vụ thực thi đồng thời trên executor đó? **Hai**, nếu mỗi tác vụ chiếm một worker và không có cơ chế thực thi bổ sung.
4. Vì sao `thenCombineAsync` hữu ích? Vì nó biểu diễn điểm hợp lưu hai tương lai và gửi phép kết hợp tới executor khi các kết quả sẵn sàng.
5. Vì sao cần backpressure? Để tốc độ phát dữ liệu không làm hàng đợi và tài nguyên phía sau tăng không kiểm soát.
6. Thêm worker có luôn giảm độ trễ của DAG không? **Không**; đường găng, các giới hạn tài nguyên và chi phí điều phối vẫn tồn tại.

Điều cần nắm sau bài học: **đồ thị quy định quan hệ dữ liệu, còn runtime biến các quan hệ đó thành việc thực thi có thứ tự hợp lệ, tận dụng song song trong giới hạn tài nguyên và ứng phó với luồng dữ liệu, lỗi và quá tải**. Khi thiết kế pipeline, hãy mô tả phụ thuộc thật chính xác, chọn chính sách thực thi phù hợp rồi đo cả thời gian chờ lẫn thời gian chạy để tìm đúng nút thắt.
