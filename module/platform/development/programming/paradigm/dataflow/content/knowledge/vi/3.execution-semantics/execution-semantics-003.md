# Một lần kích hoạt và vòng đời của một nút

## 1. Vì sao phải hiểu ngữ nghĩa kích hoạt?

Trong **Dataflow Programming**, chương trình được biểu diễn thành các **nút tính toán** (node/actor/operator) và **cạnh phụ thuộc mang dữ liệu**. Runtime không nhất thiết thực thi nút theo thứ tự xuất hiện trong mã nguồn: một nút có thể thực hiện công việc khi dữ liệu cần thiết đã sẵn sàng, điều kiện kích hoạt thỏa mãn và tài nguyên thực thi cho phép. Vì thế, muốn thiết kế pipeline, ghép luồng, lập lịch, backpressure hay xử lý phân tán đúng cách, trước tiên cần hiểu rõ **một lần kích hoạt** (*firing*) diễn ra như thế nào.

Điểm mấu chốt: **nút** là thành phần được định nghĩa trong đồ thị, còn **một lần kích hoạt** là một lần thành phần đó thực hiện phép tính trên một tập đầu vào cụ thể. Một nút có thể tồn tại lâu dài và được kích hoạt nhiều lần; ngược lại, một `CompletableFuture` thông thường chỉ đại diện cho một kết quả hoàn tất một lần.

Sau bài này, bạn sẽ có thể:

1. Phân biệt nút, token, điều kiện sẵn sàng (*readiness*), lần kích hoạt và một tác vụ đã được scheduler cấp phát.
2. Mô tả vòng đời từ chờ đầu vào đến phát đầu ra hoặc kết thúc bằng lỗi/hủy.
3. Xác định lúc nào dữ liệu được ghép, tiêu thụ, biến đổi và chuyển đến nút kế tiếp.
4. Giải thích số lần kích hoạt trong pipeline hữu hạn và trong luồng sự kiện liên tục.
5. Kiểm thử chính xác hành vi khi đầu vào đến lệch thời điểm, lỗi, trùng lặp hoặc vượt khả năng xử lý.

## 2. Phân biệt nút với lần kích hoạt

Xét pipeline xử lý đơn hàng:

```mermaid
flowchart LR
    O[Order request] --> A[Validate]
    A --> P[Load price]
    A --> S[Load stock]
    P --> C[Calculate quote]
    S --> C
    C --> R[Return quote]
```

`Calculate quote` là **một nút logic**. Khi xử lý đơn hàng `O-101`, nút có thể nhận `price(O-101)` và `stock(O-101)` rồi tạo một báo giá; đó là **một firing**. Khi xử lý `O-102`, cùng nút logic lại thực hiện một firing khác với bộ dữ liệu khác. Nếu một lần xử lý bị lỗi và được chạy lại, đó là **một attempt mới** của cùng công việc logic, không nên ngầm xem như kết quả đã được tính đúng duy nhất một lần.

| Khái niệm | Vai trò | Ví dụ |
|---|---|---|
| Nút (*node/actor/operator*) | Định nghĩa phép tính và các cổng đầu vào/đầu ra | `Calculate quote` |
| Cạnh (*edge*) | Chuyển giá trị hoặc thể hiện phụ thuộc | `Load stock → Calculate quote` |
| Token / phần tử dữ liệu | Một đơn vị thông tin đi qua cạnh trong mô hình có token | `Stock(orderId=O-101, available=5)` |
| Điều kiện sẵn sàng (*readiness rule*) | Quy tắc quyết định một bộ đầu vào đã đủ để chạy hay chưa | Đã có cả `Price` và `Stock` của cùng đơn |
| Firing | Một lần áp dụng nút lên bộ đầu vào phù hợp | Tính báo giá cho `O-101` |
| Attempt | Một nỗ lực thực thi firing; có thể lỗi hoặc được chạy lại | Lần tính thứ hai sau timeout |
| Instance / worker | Đối tượng hoặc tiến trình cụ thể thực thi các firing | Worker 3 chạy `Calculate quote` |

Không nên đánh đồng *token* với thread, message broker record hoặc sự kiện kích hoạt hệ điều hành. Token là khái niệm dữ liệu; token có thể là một giá trị trong bộ nhớ, một phần tử của stream hoặc một thông điệp. Cũng không thể mặc định mỗi token đến sẽ kích hoạt nút ngay lập tức: một phép `join` có thể phải chờ nhiều token liên quan đến cùng khóa.

### 2.1. Hai nghĩa của từ “kích hoạt” cần tránh nhầm

- **Sẵn sàng về mặt dữ liệu:** input bắt buộc và điều kiện nghiệp vụ đã thỏa. Nút có quyền thực thi theo ngữ nghĩa đồ thị.
- **Được bắt đầu chạy về mặt runtime:** scheduler đã cấp worker/CPU hoặc có cơ chế thực thi phù hợp. Một firing *ready* vẫn có thể chờ vì executor bận hay concurrency limit đã đạt.

Trong tài liệu này, **firing** chỉ một lượt xử lý logic; các trạng thái *ready*, *scheduled* và *running* dùng để phân biệt tiến trình thực thi của lượt đó. Không có một máy trạng thái duy nhất bắt buộc mọi runtime dataflow phải triển khai giống hệt.

## 3. Điều kiện để một firing trở nên sẵn sàng

Giả sử nút `C` có hai đầu vào: giá `p` và lượng tồn kho `s`. Với đơn hàng có khóa `k`, một quy tắc *all-of* điển hình là:

\[
ready(C,k) = hasPrice(k) \land hasStock(k) \land guard(C,k)
\]

Trong đó `guard` là điều kiện tùy chọn, ví dụ request đã được xác thực. Quy tắc này mô tả **đủ dữ liệu để tính**, không khẳng định có thread rảnh. Thao tác thực thi có thể viết khái quát:

\[
f_C(price_k,stock_k) \longrightarrow quote_k
\]

`k` ở đây là khóa tương quan (*correlation key*), giúp tránh nhầm `Price(O-101)` với `Stock(O-102)`. Với hệ thống stream, khóa có thể kết hợp thêm version hoặc cửa sổ thời gian. Việc ghép phần tử phải tuân theo quy tắc cụ thể: theo khóa, theo vị trí, theo timestamp hay theo điều kiện nghiệp vụ; **không tự động ghép hai token bất kỳ chỉ vì chúng đến gần nhau**.

### 3.1. Không phải nút nào cũng đợi tất cả đầu vào

| Dạng nút | Quy tắc kích hoạt thường gặp | Điều cần xác định |
|---|---|---|
| Map / transform một đầu vào | Mỗi phần tử hợp lệ có thể sinh một firing | Có lọc hay bỏ phần tử nào không? |
| Zip / join hai luồng | Có đủ tập phần tử ghép theo luật | Ghép theo vị trí, khóa hay window? |
| Merge | Có phần tử từ một trong nhiều luồng | Có yêu cầu thứ tự hay ưu tiên nguồn? |
| Filter / conditional routing | Nhận phần tử, kiểm tra predicate, chọn nhánh hoặc không phát gì | Một input có tạo 0, 1 hay nhiều output? |
| Reduce / aggregate | Cập nhật trạng thái khi có phần tử; có thể phát khi đạt điều kiện | Kích hoạt cập nhật và kích hoạt phát kết quả khác nhau thế nào? |
| Timer / source | Nguồn ngoài, lịch hoặc nhu cầu tạo phần tử | Điều gì khởi phát sự kiện đầu tiên? |

Trong mô hình dataflow theo token truyền thống, firing thường **tiêu thụ** các token đầu vào theo một quy tắc xác định và **sinh** token đầu ra. Nhưng không phải mọi hệ thống dùng kiểu tiêu thụ đó: một `CompletableFuture` chia sẻ kết quả đã hoàn tất cho nhiều dependent stage mà không “lấy mất” giá trị khỏi stage khác; một stream có thể cho nhiều subscriber nhận dữ liệu theo cơ chế fan-out. Cần đọc hợp đồng của mô hình/runtime đang dùng để biết dữ liệu bị lấy khỏi queue, giữ lại, sao chép hay được đọc tham chiếu.

### 3.2. Dữ liệu đến nhiều lần và dữ liệu đến thiếu

Ví dụ đầu vào của `Calculate quote`:

```text
T0   Price(order=O-101, value=150000)  -> chờ Stock(O-101)
T1   Stock(order=O-102, available=2)  -> không thể ghép với Price(O-101)
T2   Stock(order=O-101, available=4)  -> C(O-101) đã ready
T3   Price(order=O-102, value=99000)  -> C(O-102) đã ready
```

Với khóa khác nhau, có **hai firing độc lập**. Nếu `Price(O-101)` tới hai lần, runtime cần chính sách rõ: đó là bản cập nhật phiên bản mới, message trùng phải khử, hay hai phần tử hợp lệ cần tạo hai lần kết hợp? Nếu `Stock(O-103)` không bao giờ đến, hệ thống phải có deadline, timeout, expiry/window hoặc cơ chế dọn state; không thể giữ tập phần tử chờ vô hạn.

## 4. Vòng đời chi tiết của một lần kích hoạt

Vòng đời dưới đây là một **mô hình quan sát được** hữu ích để thiết kế và kiểm thử, không phải chuẩn trạng thái chung của tất cả framework.

```mermaid
stateDiagram-v2
    [*] --> WAITING: Tạo ngữ cảnh/nhận phần đầu vào
    WAITING --> READY: Đủ dữ liệu và guard đúng
    WAITING --> CANCELLED: Hết hạn/hủy khi đang đợi
    WAITING --> FAILED: Đầu vào bắt buộc thất bại
    READY --> SCHEDULED: Chọn đưa vào hàng đợi thực thi
    READY --> CANCELLED: Hủy trước khi chạy
    SCHEDULED --> RUNNING: Worker bắt đầu xử lý
    SCHEDULED --> CANCELLED: Hủy trước khi chạy
    RUNNING --> EMITTING: Tính toán thành công
    RUNNING --> FAILED: Ném lỗi/timeout được nhận diện
    RUNNING --> CANCELLED: Hủy thực sự được tác vụ chấp nhận
    EMITTING --> SUCCEEDED: Đầu ra đã được bàn giao theo hợp đồng
    EMITTING --> FAILED: Xuất kết quả thất bại
    SUCCEEDED --> [*]
    FAILED --> [*]
    CANCELLED --> [*]
```

| Pha | Điều gì diễn ra? | Bất biến / câu hỏi quan trọng |
|---|---|---|
| `WAITING` | Tập hợp input và metadata của firing | Không được tính kết quả khi còn thiếu đầu vào bắt buộc |
| `READY` | Bộ input và guard thỏa quy tắc | *Ready* không đồng nghĩa đã được cấp CPU/thread |
| `SCHEDULED` | Đã chấp nhận vào hàng đợi hoặc chọn để chạy | Cần giới hạn queue và biết hành vi khi hết capacity |
| `RUNNING` | Đọc/giữ input theo hợp đồng, thực thi phép tính | Cần quản lý concurrency, side effect, deadline |
| `EMITTING` | Chuẩn bị/bàn giao 0..N output cho downstream | Output có được nhận, lưu hoặc xác nhận bền vững chưa? |
| `SUCCEEDED` | Hoàn tất theo ranh giới bảo đảm đã chọn | “Thành công” của stage không nhất thiết là cả giao dịch đã thành công |
| `FAILED` | Không thể hoàn tất bình thường | Lỗi có được truyền tới downstream và ghi nhận rõ nguyên nhân? |
| `CANCELLED` | Tác vụ đã bị hủy theo ngữ nghĩa runtime | Hủy có dừng I/O hoặc hoàn tác side effect không? |

Một số runtime gộp `READY` và `SCHEDULED`, hoặc truyền output đồng thời trong khi đang `RUNNING`; luồng có thể phát **nhiều output trong một lượt xử lý**. Cũng có nút giữ state và tiếp nhận các phần tử liên tục mà không tạo đối tượng firing tách biệt cho từng phần tử. Vì vậy, ta dùng các pha trên để phân tích hành vi chứ không ép API thực tế phải phơi bày đúng từng trạng thái.

### 4.1. Khi nào “tiêu thụ” đầu vào?

Có ba ranh giới thường cần phân biệt:

1. **Nhận:** input đã đến buffer/inbox hoặc một `Future` hoàn tất.
2. **Chọn cho firing:** một tập input được ghép và gán cho lần tính tương ứng. Trong mô hình token có thể gỡ các token đó khỏi buffer ở thời điểm bắt đầu firing.
3. **Xác nhận xử lý:** nếu input đến từ broker, ta có thể chỉ xác nhận/commit offset sau khi side effect và kết quả đã được lưu theo đúng chính sách.

Ba mốc này không tương đương. Một message **đã được lấy khỏi queue cục bộ** vẫn có thể chưa được xác nhận bền vững. Còn một `Future` đã hoàn tất thường vẫn có thể được nhiều stage phụ thuộc đọc lại kết quả. Đặc biệt, ranh giới input-consumption, output-publication và external transaction **không tự có tính nguyên tử** chỉ vì chương trình biểu diễn thành graph.

### 4.2. Ví dụ vết thời gian của một firing

Giả sử stage `Calculate quote(O-101)` chạy trên executor có giới hạn hai worker:

| Thời điểm | Sự kiện | Trạng thái hợp lý của firing |
|---|---|---|
| 10:00:00.000 | Nhận `Price(O-101)` | `WAITING` |
| 10:00:00.012 | Nhận `Stock(O-101)` | `READY` |
| 10:00:00.013 | Executor nhận task nhưng hai worker đều bận | `SCHEDULED` |
| 10:00:00.047 | Worker trống, bắt đầu tính | `RUNNING` |
| 10:00:00.050 | Tạo `Quote(O-101)` | `EMITTING` |
| 10:00:00.051 | Stage kế tiếp nhận kết quả theo hợp đồng | `SUCCEEDED` |

Thời gian từ nhận phần input đầu tiên đến đủ input phản ánh **thời gian chờ phụ thuộc**; từ ready đến running phản ánh **độ trễ hàng đợi**; từ running đến phát kết quả phản ánh **thời gian xử lý**. Nếu chỉ đo tổng thời gian, rất khó biết chậm do dependency, queue hay code của nút.

## 5. Một firing có thể tạo bao nhiêu output?

Đừng mặc định “một lần chạy luôn sinh đúng một giá trị”. Với một firing, phép tính có thể:

- Sinh **một output**: `map(price) -> discountedPrice`.
- Sinh **không output**: `filter` từ chối phần tử không hợp lệ.
- Sinh **nhiều output**: tách một batch thành các record nhỏ.
- Chỉ cập nhật **trạng thái nội bộ**: reducer đếm số phần tử; kết quả tổng hợp được phát ở một lần kích hoạt khác.
- Kết thúc **bằng lỗi**: phép tính không có kết quả thành công, trừ khi quy tắc recovery được định nghĩa rõ.

Khi nút fan-out đến nhiều nhánh, một lần tạo kết quả có thể khiến **nhiều nút downstream trở nên ready**. Tuy nhiên, điều này không có nghĩa các nhánh đều bắt đầu chạy cùng lúc: scheduler, giới hạn tài nguyên và backpressure quyết định việc thực thi thực tế.

```mermaid
flowchart LR
    I[Validated request] --> F[One firing: parse order]
    F --> A[Price branch]
    F --> B[Stock branch]
    A --> J[Join by orderId]
    B --> J
    J --> Q[One firing: calculate quote]
```

**Một firing ở thượng nguồn** có thể đánh thức hai nhánh, nhưng **một firing ở nút join** cần đủ đầu vào tương quan. Đếm số firing của một nút không thể suy trực tiếp từ tổng số token của toàn đồ thị.

## 6. Nhiều firing đồng thời và trạng thái của nút

Một nút map thuần túy có thể xử lý nhiều đơn hàng song song. Nếu hàm là `quote = f(price, stock)` với input bất biến và không dùng state chung, các firing cho `O-101` và `O-102` tương đối dễ tách biệt. Nhưng một nút lưu tổng doanh thu hoặc số lượng hàng bán lại có **state dùng chung**; nhiều firing đồng thời có thể gây race condition.

| Thiết kế nút | Nguy cơ | Cách kiểm soát |
|---|---|---|
| Stateless/pure | Chủ yếu là giới hạn tài nguyên, đồng bộ downstream | Executor/pool hợp lý, giới hạn in-flight |
| Stateful, cập nhật một biến chung | Lost update, thứ tự cập nhật không xác định | Đồng bộ, actor tuần tự, atomic operation |
| Stateful theo `orderId` | Hai sự kiện cùng khóa cập nhật sai thứ tự | Phân vùng theo khóa hoặc serialize theo khóa |
| Có side effect bên ngoài | Retry/duplicate có thể ghi nhiều lần | Idempotency key, transaction/outbox thích hợp |

Không có bảo đảm rằng hai firing của cùng nút **tự động chạy tuần tự**; đó phải là thuộc tính của runtime hoặc thiết kế. Tương tự, “một node trong graph” không đồng nghĩa với “một thread dành riêng cho node”.

### 6.1. Phân biệt đồng thời với số firing

Giả sử có 1.000 đơn hàng cần chạy `Calculate quote`, mỗi lần mất 30 ms CPU. Về logic có thể có 1.000 firing, nhưng executor chỉ chạy một số firing **đồng thời**. Số firing có sẵn không quyết định throughput; giới hạn CPU, queue, chi phí gọi service và cách phân phối công việc mới quyết định khả năng thực tế.

Với hệ thống có nguồn vào liên tục, nếu tốc độ đầu vào trung bình `\lambda` cao hơn tốc độ hoàn thành bền vững `\mu` thì backlog có xu hướng tăng nếu không giảm tải hay điều tiết. Do đó cần giới hạn số firing đang chờ/đang chạy và xác định cách từ chối, trì hoãn hoặc đẩy tín hiệu backpressure về upstream.

## 7. Hiện thực bằng Java `CompletableFuture`

Ví dụ Java 17 sau minh họa **một firing cho một đơn hàng**, với hai đầu vào độc lập (`Price`, `Stock`), điểm hợp nhánh, ghi nhận các pha và kết thúc bằng thành công hoặc lỗi. Nó sử dụng JDK chuẩn, không cần thư viện ngoài.

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class NodeFiringDemo {
    record Order(String id, String sku, int quantity) {}
    record Inputs(Order order, long unitPrice, int available) {}
    record Quote(String orderId, long total) {}

    static void trace(String id, String state) {
        System.out.printf("[%s] %s on %s%n",
                id, state, Thread.currentThread().getName());
    }

    static long fetchPrice(String sku) {
        return 125_000L; // Demo: kết quả giả lập từ dịch vụ giá.
    }

    static int fetchStock(String sku) {
        return 5; // Demo: kết quả giả lập từ dịch vụ kho.
    }

    static Quote calculate(Inputs inputs) {
        if (inputs.order().quantity() <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
        if (inputs.available() < inputs.order().quantity()) {
            throw new IllegalStateException("Insufficient stock");
        }
        long total = Math.multiplyExact(
                inputs.unitPrice(), inputs.order().quantity());
        return new Quote(inputs.order().id(), total);
    }

    static CompletableFuture<Quote> fire(Order order, ExecutorService pool) {
        trace(order.id(), "WAITING: price + stock");

        CompletableFuture<Long> price = CompletableFuture.supplyAsync(() -> {
            long value = fetchPrice(order.sku());
            trace(order.id(), "INPUT: price received");
            return value;
        }, pool);

        CompletableFuture<Integer> stock = CompletableFuture.supplyAsync(() -> {
            int value = fetchStock(order.sku());
            trace(order.id(), "INPUT: stock received");
            return value;
        }, pool);

        // thenCombine chỉ chạy khi cả hai Future hoàn tất thành công.
        CompletableFuture<Inputs> ready = price.thenCombine(stock, (p, s) -> {
            trace(order.id(), "READY: matching inputs available");
            return new Inputs(order, p, s);
        });

        // thenApplyAsync đưa phép tính đã ready vào executor.
        return ready.thenApplyAsync(inputs -> {
            trace(order.id(), "RUNNING: calculate quote");
            Quote quote = calculate(inputs);
            trace(order.id(), "EMITTING: output computed");
            return quote;
        }, pool).whenComplete((quote, failure) -> {
            if (failure == null) {
                trace(order.id(), "SUCCEEDED: stage completed");
            } else {
                trace(order.id(), "FAILED: " + failure.getClass().getSimpleName());
            }
        });
    }

    public static void main(String[] args) {
        ExecutorService pool = Executors.newFixedThreadPool(3);
        try {
            CompletableFuture<Quote> result =
                    fire(new Order("O-101", "SKU-7", 2), pool);
            System.out.println("Result: " + result.join());
            // Result: Quote[orderId=O-101, total=250000]
        } catch (CompletionException e) {
            System.err.println("Pipeline failed: " + e.getCause());
        } finally {
            pool.shutdown();
        }
    }
}
```

Lưu thành `NodeFiringDemo.java`, biên dịch với `javac NodeFiringDemo.java` và chạy bằng `java NodeFiringDemo`. Những dòng `INPUT` có thể xuất hiện theo thứ tự khác nhau vì hai lời gọi độc lập. `READY` chỉ có thể được ghi sau khi cả hai nhánh thành công; `RUNNING` chỉ có thể xuất hiện sau `READY`. Từ `READY` đến `RUNNING` có thể có thời gian đợi executor.

Điều cần đọc từ ví dụ:

1. `fire(...)` xây dựng **một graph cho một đơn hàng**; mỗi lần gọi hàm tạo các `Future` mới. `price` và `stock` không được ghép nhầm với đơn hàng khác vì chúng nằm trong cùng ngữ cảnh `order`.
2. `thenCombine` là nút hợp nhánh (*all-of*), không chạy nếu một input hoàn tất với lỗi. Lỗi có thể lan sang dependent future mà không chạy `calculate`.
3. `thenApplyAsync(..., pool)` tạo bước xử lý sau điểm hợp nhánh; việc đưa task vào pool chỉ là **đăng ký thực thi**, không chứng minh nó đã chạy ngay.
4. `whenComplete` ghi nhận thành công/thất bại; nó không biến lỗi thành giá trị hợp lệ. Nếu handler trong `whenComplete` ném lỗi, nó cũng có thể ảnh hưởng kết quả trả về, nên logging/metrics cần tránh ném lỗi.
5. `join()` nằm ở ranh giới `main`; nếu chặn ngay sau khi khởi tạo `price` rồi mới khởi tạo `stock`, chương trình có thể vô tình biến các nhánh độc lập thành tuần tự.

**Giới hạn mô phỏng:** `trace("READY")` diễn ra trong callback hợp nhánh, không phải một event riêng do scheduler phát. `trace("EMITTING")` cho biết phép tính đã tạo giá trị; nó **không xác nhận** một database hay broker bên ngoài đã lưu/nhận kết quả. Đây là graph hữu hạn; khi xử lý stream dài hạn, cần thêm quy tắc ghép theo khóa, chính sách buffer và demand.

### 7.1. Thay đổi lỗi để tự quan sát vòng đời

Đổi `fetchStock` trả `1` để buộc `calculate` ném `IllegalStateException`. Khi đó bạn phải thấy `READY` và `RUNNING`, nhưng không có `EMITTING` thành công; terminal stage đi về `FAILED`. Nếu thay `fetchPrice` bằng hàm ném lỗi ngay, `thenCombine` không gọi `calculate` và không có `READY` từ callback hợp nhánh. Tùy cơ chế hoàn tất của dependent stage, việc quan sát lỗi có thể phải chờ nhánh còn lại hoàn tất; không suy rằng mọi fan-in đều fail-fast.

Đừng coi `CompletableFuture` tự bảo đảm hủy tác vụ nguồn: hủy future hoặc timeout ở graph không nhất thiết dừng lời gọi I/O chặn thread đang diễn ra. Trong hệ thống thật, cần timeout ở client I/O, deadline xuyên các stage và cách đóng/giải phóng tài nguyên.

## 8. Một firing trong luồng Reactive Streams có gì khác?

Với `CompletableFuture`, một stage thường hoàn tất **một lần**. Với **Reactive Streams**, cùng một operator có thể xử lý hàng nghìn hay vô hạn phần tử. Mỗi lần xử lý một phần tử có thể được xem là một firing logic của operator map, nhưng chi tiết scheduling, buffering và khi nào callback được gọi phụ thuộc thư viện.

```text
Publisher
   -- onNext(item-1) --> Map operator  [firing #1] --> downstream
   -- onNext(item-2) --> Map operator  [firing #2] --> downstream
   -- onNext(item-3) --> Filter        [firing #3, có thể không phát output]
   -- onComplete ----> tín hiệu kết thúc, không phải token dữ liệu thường
```

Trong mô hình `java.util.concurrent.Flow`, subscriber dùng `Subscription.request(n)` để yêu cầu số lượng phần tử được phép phát tiếp. Một phần tử đến trong `onNext` **không có nghĩa mọi nút downstream sẽ được kích hoạt ngay**: operator join/window có thể phải giữ phần tử đợi dữ liệu liên quan, còn downstream có thể chưa có demand.

| Tình huống | Dataflow hữu hạn bằng Future | Stream có demand/backpressure |
|---|---|---|
| Nhiều input | Ghép hai hoặc nhiều kết quả một lần | Ghép theo khóa/chiều thời gian, có thể nhiều lần |
| Kích hoạt | Khi `Future` phụ thuộc hoàn tất | Khi phần tử và điều kiện operator thỏa, còn tùy demand |
| Bộ đệm | Thường là số kết quả/tác vụ hữu hạn trong graph | Có thể tích lũy không giới hạn nếu thiếu chính sách |
| Kết thúc | Hoàn thành một lần bằng giá trị hoặc lỗi | Chuỗi `onNext`, cuối cùng có `onComplete` hoặc `onError` nếu stream kết thúc |
| Hủy | Hủy/cắt chuỗi công việc theo khả năng runtime | Subscription có `cancel`, cần phối hợp cleanup upstream |

Backpressure điều tiết **lượng output có thể đẩy sang downstream**, nhưng không tự giải quyết cách ghép các đầu vào, timeout cho cặp token bị thiếu hay tính toàn vẹn của side effect. Với nguồn nóng (*hot source*) hoặc broker, nguồn bên ngoài có thể vẫn sản sinh dữ liệu dù subscriber chưa yêu cầu thêm; phải có buffer hữu hạn, cơ chế pause hoặc chính sách xử lý quá tải rõ ràng.

## 9. Khi firing lỗi, timeout, bị hủy hoặc được chạy lại

Một cách kiểm thử tốt là xem mọi đường ra khỏi `WAITING`, `RUNNING` và `EMITTING`:

| Sự cố | Hành vi kỳ vọng | Sai lầm thường gặp |
|---|---|---|
| Thiếu input mãi mãi | Deadline/expiry chuyển sang kết thúc hoặc luồng chờ có giám sát | Giữ pending state vô hạn |
| Input upstream lỗi | Không chạy phép tính thiếu dữ liệu; truyền/biến đổi lỗi theo hợp đồng | Biến lỗi đọc giá thành giá `0` mà không có chính sách |
| Lỗi khi tính | Firing kết thúc lỗi; downstream không nhận kết quả thành công | Catch lỗi rồi âm thầm ghi output sai |
| Timeout | Mark thất bại/hủy theo quy tắc và cố giải phóng công việc | Cho rằng timeout đã dừng HTTP request đang chạy |
| Retry | Tạo attempt mới, áp dụng backoff/giới hạn và idempotency | Coi retry là firing mới có quyền tạo side effect trùng |
| Thất bại khi xuất kết quả | Retry/reconcile tùy ranh giới commit | Cho rằng tính xong là chắc chắn downstream đã nhận |
| Duplicate event | Deduplicate hoặc xử lý an toàn theo khóa và version | Hai event trùng tạo hai lần ghi tính tiền |

### 9.1. Firing logic và attempt thực thi

Giả sử `Quote(O-101)` được yêu cầu đúng một lần về mặt nghiệp vụ, nhưng worker chết ngay sau khi đã lưu kết quả và trước khi xác nhận message. Broker có thể giao lại message; việc tính có thể chạy lần thứ hai. Từ góc nhìn runtime đã có **hai attempts**, dù nghiệp vụ vẫn kỳ vọng **một báo giá duy nhất**.

```text
Request O-101
   ├─ Attempt 1: compute -> persist [OK] -> worker crashes before ack
   └─ Attempt 2: compute -> persist [idempotent no-op] -> ack
```

Để đạt hành vi đúng, bước lưu dùng `orderId` hoặc khóa idempotency thích hợp, kiểm tra kết quả đã tồn tại và bảo đảm việc cập nhật được thực hiện nhất quán theo cơ chế transaction của storage. `CompletableFuture` hay `Flow` **không tự bảo đảm exactly-once side effect** trên database, email hoặc hệ thống thanh toán. Phạm vi bảo đảm phụ thuộc vào hệ thống lưu trữ và giao thức commit/ack.

### 9.2. Firing có tác dụng phụ nên đặt ở đâu?

Nên tách hai loại nút:

- **Pure calculation:** ví dụ `calculate(price, stock) -> quote`. Có thể kiểm thử bằng input/output, dễ chạy lại và dễ song song hóa.
- **Side-effect stage:** ví dụ `persistQuote(quote)`, `publishEvent(event)`. Cần idempotency key, ranh giới transaction và cơ chế hồi phục khi đã thực hiện nhưng mất tín hiệu xác nhận.

Việc một firing tính toán thành công **không đồng nghĩa** toàn bộ quy trình nghiệp vụ đã commit. Muốn xác nhận kết quả thực sự bền vững, phải định nghĩa cột mốc thành công ở node lưu trữ hoặc transactional outbox, không chỉ ở lúc return một object.

## 10. Quan sát và kiểm thử vòng đời

Một đồ thị có thể trả kết quả đúng trong trường hợp đơn giản nhưng vẫn gặp lỗi khi dữ liệu đến lệch thời điểm hoặc concurrency tăng cao. Nên thu thập ít nhất:

- **Readiness wait:** từ lúc nhận input đầu tiên đến lúc đủ bộ dữ liệu của một firing.
- **Schedule queue wait:** từ lúc ready/được nhận vào queue đến lúc bắt đầu chạy.
- **Execution latency:** thời gian chạy code của node.
- **Emission/commit latency:** từ lúc tính xong đến khi stage downstream/đích ghi nhận theo hợp đồng.
- **In-flight, pending, queued:** số firing đang chạy, đang đợi input và đang đợi tài nguyên.
- **Terminal outcomes:** số thành công, thất bại, hủy, timeout; số attempt/retry và duplicate.

Với tracing phân tán, gắn `traceId`, `orderId` và `attemptId` vào context; với log, tránh tiết lộ dữ liệu nhạy cảm từ payload. `orderId` dùng ghép sự kiện nghiệp vụ, còn `attemptId` giúp phân biệt nỗ lực retry của cùng firing logic.

### 10.1. Bộ test tối thiểu cho một node join

| Test | Sắp xếp input | Điều phải chứng minh |
|---|---|---|
| `waits_for_all` | Price đến trước; Stock đến trễ | Không tính báo giá trước khi nhận Stock |
| `accepts_reverse_order` | Stock đến trước; Price đến sau | Kết quả không phụ thuộc thứ tự đến |
| `matches_keys` | Price(O-101), Stock(O-102), Stock(O-101) | Chỉ ghép đúng khóa; không tạo báo giá sai đơn |
| `propagates_input_failure` | Price lỗi; Stock thành công | Không chạy `calculate`; downstream nhận lỗi |
| `fails_on_invalid_stock` | Đủ hai input nhưng thiếu tồn kho | Không phát output thành công; lỗi được ghi nhận |
| `limits_in_flight` | Hàng nghìn request đến đồng thời | Không vượt concurrency/buffer đã cấu hình |
| `expires_incomplete_join` | Price đến, Stock không đến | Không giữ state chờ vô hạn |
| `handles_retry_without_duplicate_commit` | Persist xong rồi worker chết trước ack | Có thể chạy lại nhưng không lưu báo giá trùng |

Lưu ý rằng test `matches_keys` cần một hàm join theo `orderId` thực sự; ví dụ `CompletableFuture` ở trên xây dựng graph riêng cho mỗi request nên đã cách ly input theo request, chưa mô phỏng một stream trộn nhiều khóa. Đây là hai bài toán khác nhau và nên được kiểm thử tách biệt.

## 11. Bài tập thực hành có đáp án định hướng

### Bài 1 — Đếm firing, đừng đếm token một cách máy móc

Một nút `Join(P, S)` nhận theo thứ tự `P(A)`, `S(B)`, `P(B)`, `S(A)` và ghép dữ liệu theo khóa, mỗi khóa nhận đúng một bản ghi cho mỗi cổng. Hỏi lúc nào có thể chạy và tổng cộng bao nhiêu firing?

**Định hướng:** sau `P(A)` và `S(B)`, chưa khóa nào đủ input. Khi có `P(B)`, firing cho `B` trở nên ready; khi có `S(A)`, firing cho `A` trở nên ready. Tổng cộng **hai firing**, không phải bốn. Thứ tự hai firing thực sự chạy phụ thuộc scheduler.

### Bài 2 — Xác định nút nghẽn theo pha

Một firing mất 80 ms đợi Stock, 200 ms đợi executor và 3 ms tính toán. Tăng tốc hàm tính từ 3 ms xuống 1 ms liệu có cải thiện đáng kể độ trễ không?

**Định hướng:** tổng thời gian ở mô hình đơn giản giảm từ khoảng 283 ms xuống 281 ms, trong khi queue wait chiếm phần lớn. Nên đo nguyên nhân hàng đợi: thiếu worker, giới hạn concurrency, dependency quá tải hoặc queue bị dồn. Chưa nên tăng worker vô hạn nếu upstream hoặc downstream đã bão hòa.

### Bài 3 — Thêm retry cho bước lưu

Đơn `A` được ghi thành công, sau đó kết nối bị ngắt trước khi client nhận phản hồi; tác vụ được retry. Làm sao tránh lưu trùng?

**Định hướng:** gắn khóa idempotency cho thao tác lưu, thực hiện kiểm tra/ghi nhất quán trong storage và trả lại kết quả đã có khi nhận cùng khóa. Ghi log `attemptId` để biết đã retry mấy lần. Không thể dựa vào trạng thái hoàn tất của `Future` để biết chắc thao tác ghi trước đó có thành công hay không.

### Bài 4 — Từ một firing đến xử lý luồng

Nâng ví dụ Java thành một processor nhận nhiều sự kiện `Price(orderId, ...)` và `Stock(orderId, ...)` đến bất kỳ thứ tự nào. Thiết kế một bảng pending theo `orderId`, timeout xóa input thiếu và giới hạn số khóa đang chờ. Sau đó đo peak pending count khi nguồn nhanh gấp ba lần tốc độ xử lý.

**Định hướng:** phân biệt rõ cơ chế ghép input, cơ chế kích hoạt, việc enqueue tác vụ, timeout dọn state và giới hạn backpressure. Một `ConcurrentHashMap` đơn thuần chưa đủ nếu có nhiều thread đồng thời kiểm tra/xóa cùng một khóa: phải xử lý nguyên tử quy tắc “đủ hai input thì tạo đúng một firing logic” và có chính sách với duplicate.

## 12. Checklist thiết kế một nút dataflow

Trước khi đưa nút vào pipeline sản xuất, tự trả lời các câu hỏi sau:

1. **Input contract:** nút cần dữ liệu gì, mỗi cổng có bắt buộc không và dùng khóa/version/window nào để ghép?
2. **Readiness:** khi nào một firing trở nên ready, có guard hay điều kiện chặn bổ sung không?
3. **Consumption:** input được đọc, giữ hay loại khỏi buffer ở thời điểm nào; khi thất bại thì xử lý thế nào?
4. **Execution:** scheduler cấp tài nguyên ra sao, giới hạn concurrency và queue bằng gì?
5. **Output:** mỗi firing tạo 0, 1 hay nhiều output; khi nào downstream thực sự nhận hoặc xác nhận output?
6. **State:** các firing có chia sẻ state không, yêu cầu thứ tự hoặc đồng bộ theo khóa nào?
7. **Failure:** timeout, cancellation, error propagation, retry và idempotency được bảo đảm ở phạm vi nào?
8. **Observability:** có thể đo được lúc chờ input, chờ scheduler, đang chạy và kết quả cuối cùng cho từng firing không?

Một nút dataflow được mô tả đầy đủ khi có **hợp đồng kích hoạt, dữ liệu, vòng đời và thất bại** rõ ràng. Nắm chắc các ranh giới này giúp bạn chuyển cùng một ý tưởng sang `CompletableFuture`, Reactive Streams, pipeline có backpressure hoặc xử lý phân tán mà vẫn giữ được tính đúng đắn của quan hệ phụ thuộc.
