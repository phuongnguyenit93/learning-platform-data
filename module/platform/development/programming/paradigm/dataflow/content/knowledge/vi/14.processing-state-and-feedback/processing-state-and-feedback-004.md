# Biến chỉ gán một lần và cơ chế chờ giá trị

## 1. Vì sao dataflow cần biến chờ giá trị?

Trong **DATAFLOW_PROGRAMMING**, một tác vụ có thể được tạo trước khi mọi dữ liệu đầu vào của nó sẵn sàng. Một nhánh của đồ thị có thể đang tính giá trị, trong khi nhánh khác đã cần giá trị đó để tiếp tục. Nếu tác vụ đọc một biến chưa được gán, nó phải chờ cho tới khi giá trị xuất hiện.

Một cách biểu diễn quan trọng cho tình huống này là **biến chỉ gán một lần (single-assignment variable)**. Biến bắt đầu ở trạng thái chưa có giá trị (*unbound*). Một tiến trình sẽ gán giá trị đúng một lần; sau đó mọi tiến trình đọc biến đều quan sát cùng giá trị đã được gán. Nếu tiến trình đọc tới biến khi biến còn unbound, nó chờ. Cơ chế này thường được gọi là **wait-by-necessity**: chỉ khi thật sự cần giá trị, tiến trình mới phải đợi.

Ví dụ một pipeline tính tổng hóa đơn có hai nhánh độc lập:

```mermaid
flowchart LR
    I["Đơn hàng"] --> P["Tính giá sản phẩm"]
    I --> T["Tính thuế"]
    P --> V["Biến price\nchưa gán → đã gán"]
    T --> X["Biến tax\nchưa gán → đã gán"]
    V --> J["Tính tổng"]
    X --> J
    J --> O["Hóa đơn"]
```

Hai nhánh giá và thuế có thể chạy độc lập. Nút tính tổng chỉ có thể hoàn tất khi cả `price` và `tax` đã được gán. Không cần bắt đầu hai nhánh cùng lúc; quan hệ phụ thuộc được thể hiện qua các biến chia sẻ.

Bài học thuộc chương **Trạng thái và phản hồi** trong module **DATAFLOW_PROGRAMMING**. Sau bài này, bạn có thể:

- Mô tả trạng thái unbound và bound của một biến chỉ gán một lần.
- Giải thích wait-by-necessity và cách nó đồng bộ các tiến trình dataflow.
- Phân biệt biến chỉ gán một lần với biến mutable, `final`, `Future` và `CompletableFuture`.
- Thiết kế một writer, nhiều reader và xử lý xung đột khi có nhiều lần gán.
- Nhận diện deadlock khi biến không bao giờ được gán, lỗi producer và timeout.
- Hiện thực một biến kiểu này bằng Java và kết hợp nó trong pipeline bất đồng bộ.

## 2. Hai trạng thái cơ bản: unbound và bound

Một biến dataflow chỉ gán một lần có vòng đời logic đơn giản:

```mermaid
stateDiagram-v2
    [*] --> Unbound
    Unbound --> Bound: bind(value)
    Unbound --> Failed: fail(error)
    Bound --> [*]
    Failed --> [*]
```

Ở dạng cơ bản, biến có hai trạng thái giá trị:

| Trạng thái | Ý nghĩa | Hành vi khi đọc |
|---|---|---|
| **Unbound** | Chưa có giá trị được công bố | Reader chờ cho tới khi được bind hoặc có terminal failure theo hợp đồng |
| **Bound(value)** | Đã gán một giá trị bất biến theo hợp đồng | Reader nhận ngay cùng giá trị |

Một số runtime còn biểu diễn kết thúc lỗi như trạng thái terminal riêng (`Failed(error)`). Đây là phần mở rộng thực dụng để reader không chờ mãi nếu tiến trình tạo giá trị thất bại.

### 2.1. Gán một lần là bất biến của binding

Giả sử biến `price` ban đầu unbound. Khi producer gán `price = 120`, biến chuyển thành `Bound(120)`. Từ thời điểm đó:

- mọi reader nhận giá trị `120`;
- producer không thể đổi biến thành `130`;
- reader đến sau không cần chờ;
- giá trị đã gán không bị thay đổi bởi việc đọc.

Nếu một tiến trình cố gán lần thứ hai, hệ thống phải báo lỗi hoặc áp dụng semantics được định nghĩa rõ. Với biến chỉ gán một lần nghiêm ngặt, ngay cả gán lại cùng giá trị cũng là một lần bind thứ hai và không được chấp nhận.

### 2.2. Biến chứa một giá trị, không phải một hàng đợi

Biến chỉ gán một lần không phải queue. Nó lưu một kết quả duy nhất và cho phép nhiều reader quan sát kết quả đó. Đọc không lấy giá trị ra khỏi biến; reader thứ hai vẫn nhận cùng giá trị như reader thứ nhất.

| Cấu trúc | Ghi | Đọc | Nhiều reader |
|---|---|---|---|
| Single-assignment variable | Một lần bind | Chờ nếu chưa bound; sau đó đọc cùng giá trị | Cùng quan sát một binding |
| FIFO queue | Nhiều lần enqueue | Mỗi dequeue tiêu thụ một phần tử | Các reader thường chia nhau phần tử |
| Mutable variable | Có thể gán lại nhiều lần | Đọc giá trị hiện tại | Có thể thấy các phiên bản khác nhau tùy đồng bộ |
| Event stream | Phát nhiều event theo thời gian | Subscriber nhận chuỗi event | Mỗi subscription có tiến độ riêng |

Nếu cần phân phối nhiều sự kiện, dùng stream hoặc queue. Nếu cần công bố một kết quả duy nhất cho nhiều nhánh phụ thuộc, biến chỉ gán một lần là một mô hình phù hợp.

## 3. Wait-by-necessity: chỉ chờ khi cần giá trị

Wait-by-necessity là cơ chế đồng bộ ngầm. Một tiến trình có thể được lập lịch và thực hiện các phép tính không cần giá trị unbound. Khi nó đi tới thao tác thật sự cần giá trị đó, nó mới bị đình lại cho tới khi producer bind biến.

Ví dụ:

```text
process CalculateInvoice:
    log("start invoice")
    prepareCurrencyRules()

    p = price.read()       // chờ nếu price còn unbound
    t = tax.read()         // chờ nếu tax còn unbound

    total = p + t
    emit(total)
```

`prepareCurrencyRules()` có thể chạy trước khi `price` được gán. Khi tới `price.read()`, nếu producer chưa công bố giá, tiến trình phải chờ. Khi giá được gán, nó tiếp tục; sau đó có thể chờ `tax` nếu nhánh thuế chưa hoàn tất.

Điểm quan trọng là **thời điểm chờ gắn với nhu cầu dữ liệu**, không phải thời điểm tạo tiến trình. Scheduler có thể cho tiến trình thực hiện các phần độc lập trước, rồi tạm dừng tại dependency chưa sẵn sàng.

### 3.1. Không polling biến chưa gán

Một cách triển khai kém hiệu quả là liên tục kiểm tra:

```java
while (!ready) {
    // kiểm tra lại liên tục
}
```

Đây là busy waiting: CPU bị tiêu tốn dù chưa có dữ liệu mới. Một cơ chế chờ đúng nên đăng ký continuation, park tiến trình hoặc block có phối hợp để writer khi bind sẽ đánh thức reader. Trong runtime dataflow, scheduler thường giữ trạng thái chờ thay vì chiếm một worker thread vô ích.

### 3.2. Chờ không làm biến tự được gán

Wait-by-necessity chỉ đồng bộ reader với writer. Nó không tạo ra giá trị và không giải quyết trường hợp producer không bao giờ chạy. Nếu không có tiến trình nào chịu trách nhiệm bind biến, reader có thể chờ vô thời hạn. Phải có chủ sở hữu binding và chính sách lỗi/timeout cho trường hợp producer không hoàn tất.

## 4. Một writer, nhiều reader

Mô hình phổ biến là một producer tạo giá trị và nhiều consumer cần giá trị đó:

```mermaid
flowchart TD
    P["Producer"] --> V["Single-assignment variable"]
    V --> A["Reader A"]
    V --> B["Reader B"]
    V --> C["Reader C"]
```

Ví dụ producer tính một cấu hình đã chuẩn hóa. Nhiều nhánh dùng cùng cấu hình để tạo báo cáo, ghi dữ liệu và phát sự kiện. Producer chỉ bind một lần; mỗi reader độc lập tiếp tục khi giá trị sẵn sàng.

### 4.1. Reader đến trước và reader đến sau

- **Reader đến trước khi bind:** được đăng ký chờ; khi binding hoàn tất, reader được đánh thức hoặc continuation được kích hoạt.
- **Reader đến sau khi bind:** nhận giá trị ngay, không cần đợi writer.
- **Nhiều reader cùng chờ:** tất cả có thể được tiếp tục sau cùng một binding, theo chính sách scheduler.

Điều này làm biến chỉ gán một lần hữu ích cho fan-out một kết quả. Tuy nhiên, nếu callback của nhiều reader cùng chạy, scheduler vẫn cần giới hạn concurrency và buffer của các nhánh downstream.

### 4.2. Giá trị nên bất biến

Binding chỉ đảm bảo tham chiếu/giá trị được gán một lần; nó không tự làm object mutable trở nên bất biến. Nếu producer bind một `ArrayList`, sau đó sửa danh sách, các reader vẫn nhìn thấy cùng object nhưng nội dung có thể thay đổi. Để giữ semantics rõ ràng, nên dùng kiểu bất biến, defensive copy hoặc quy ước không sửa object sau khi bind.

## 5. Nhiều lần gán và xung đột binding

Một biến chỉ gán một lần cần có quy tắc khi nhiều tiến trình cùng cố gắng cung cấp giá trị.

| Tình huống | Cách xử lý nghiêm ngặt |
|---|---|
| Bind lần đầu khi unbound | Chuyển sang `Bound(value)` |
| Bind lần hai với giá trị khác | Báo lỗi duplicate binding/conflict |
| Bind lần hai với cùng giá trị | Vẫn là lần bind thứ hai; từ chối nếu semantics yêu cầu đúng một writer |
| Hai writer bind đồng thời | Chỉ một binding được chấp nhận; writer còn lại nhận conflict |
| Producer thất bại trước khi bind | Resolve biến bằng lỗi hoặc truyền lỗi qua kênh điều khiển |

Nếu hai writer cạnh tranh và runtime chỉ nhận writer thắng cuộc đầu tiên, kết quả có thể phụ thuộc lịch chạy. Đó không phải cách giải quyết tính xác định ở tầng nghiệp vụ. Thiết kế tốt nên chỉ định **một chủ sở hữu binding** hoặc dùng một phép hợp nhất xác định trước khi bind.

Một số ngôn ngữ logic/dataflow dùng khái niệm unification: một biến chưa biết có thể được ràng buộc với cấu trúc hoặc biến khác, và các ràng buộc phải nhất quán. Đó là semantics phong phú hơn việc gán một object một lần. Không nên mặc định mọi API single-assignment đều hỗ trợ unification.

## 6. Phân biệt với `final`, Future và Promise

Các khái niệm này liên quan nhưng không đồng nhất:

| Khái niệm | Mô tả | Có chờ khi chưa có giá trị? |
|---|---|---|
| **Single-assignment variable** | Biến bắt đầu unbound và chỉ được bind một lần | Có, theo wait-by-necessity |
| **Java `final` field/local** | Tham chiếu hoặc biến chỉ được gán một lần theo quy tắc ngôn ngữ | Không tự chờ; phải được khởi tạo trước khi dùng |
| **Future** | Handle đại diện cho kết quả sẽ có trong tương lai | API có thể block hoặc đăng ký continuation |
| **Promise** | Đối tượng producer dùng để hoàn tất một Future | Consumer quan sát qua Future/CompletionStage |
| **CompletableFuture** | Kết hợp Future và khả năng hoàn tất/ghép continuation | `join/get` block; stage callbacks có thể không block |
| **Queue** | Bộ đệm chứa nhiều phần tử được thêm/lấy theo chính sách | `take/poll` có thể block hoặc trả ngay |

Một `CompletableFuture<T>` chưa hoàn tất có thể được dùng để mô phỏng một biến kết quả chỉ hoàn tất một lần. Nhưng Future là abstraction kết quả bất đồng bộ; nó không tự đảm bảo chỉ có một producer đúng về mặt nghiệp vụ, không tự tạo một process dataflow và không nhất thiết có scheduler wait-by-necessity như một ngôn ngữ dataflow.

`final` cũng không tương đương: một local `final` phải được gán trước khi sử dụng trong luồng điều khiển Java thông thường. Nó không cho phép tạo một biến unbound để nhiều tiến trình chờ rồi producer bind sau.

## 7. Biến chưa gán trong đồ thị phụ thuộc

Có thể xem một biến chỉ gán một lần như một cạnh dữ liệu đang chờ giá trị. Một node có thể có nhiều input variables; node chỉ tiếp tục phần tính toán phụ thuộc khi các biến cần thiết đã bound.

```mermaid
flowchart LR
    A["Fetch customer"] --> V1["customer variable"]
    B["Fetch pricing"] --> V2["pricing variable"]
    C["Fetch tax rules"] --> V3["tax variable"]
    V1 --> J["Build invoice"]
    V2 --> J
    V3 --> J
    J --> O["Invoice result"]
```

Nếu `Build invoice` cần cả ba biến, nó chỉ có thể hoàn tất sau khi cả ba đã được bind. Tuy nhiên, các công việc không phụ thuộc vào biến nào vẫn có thể chạy song song.

### 7.1. Dependency readiness

Với một node cần tập biến \(V=\{v_1,\ldots,v_n\}\), điều kiện sẵn sàng có thể viết:

\[
ready(node)\iff\forall v_i\in V:\ resolved(v_i).
\]

Ở đây `resolved` có thể gồm `Bound(value)` hoặc terminal failure, tùy cách runtime xử lý lỗi. Nếu node chỉ cần một trong nhiều nguồn (ví dụ race hoặc first-success), điều kiện phải được định nghĩa khác; không nên áp dụng quy tắc all-input một cách máy móc.

### 7.2. Không phải mọi input đều cần chờ cùng lúc

Một node có thể tách công việc thành phần độc lập và phần cần dữ liệu:

```text
prepareTemplate()          // chạy ngay
loadCustomer().whenBound() // chờ customer
loadPrice().whenBound()    // chờ price
combine(customer, price)   // chỉ chạy khi cả hai sẵn sàng
```

Điều này cho phép runtime tận dụng thời gian chờ để làm công việc khác. Trong Java, continuation như `thenCombine` thể hiện quan hệ phụ thuộc mà không cần block một thread chờ từng biến.

## 8. Deadlock và biến không bao giờ được bind

Một reader chờ biến unbound không nhất thiết là deadlock; producer có thể vẫn đang chạy và sẽ bind sau. Deadlock xuất hiện khi không còn tiến trình nào có thể tạo giá trị mà các tiến trình đang chờ cần.

Ví dụ:

```mermaid
flowchart LR
    A["Process A chờ x"] --> X["x: unbound"]
    B["Process B chờ y"] --> Y["y: unbound"]
    X -."chỉ B mới bind x".-> B
    Y -."chỉ A mới bind y".-> A
```

A chờ `x`, nhưng chỉ B mới có thể bind `x`. B chờ `y`, nhưng chỉ A mới có thể bind `y`. Không tiến trình nào có thể đi tiếp để tạo giá trị còn thiếu. Đây là vòng chờ phụ thuộc.

### 8.1. Phân biệt chờ hợp lệ và deadlock

| Trạng thái | Dấu hiệu | Hành động |
|---|---|---|
| Producer đang chạy | Có tác vụ tạo giá trị đang thực thi | Tiếp tục chờ theo deadline hợp lý |
| Producer đang queued | Producer đã sẵn sàng nhưng chưa có worker | Kiểm tra scheduler, queue và fairness |
| Producer đang chờ I/O | Giá trị phụ thuộc dịch vụ ngoài | Dùng timeout, retry có giới hạn và quan sát I/O |
| Không có producer | Không ai chịu trách nhiệm bind | Sửa graph hoặc resolve bằng lỗi rõ ràng |
| Vòng chờ | Các tiến trình chờ các biến do chính nhóm đó tạo ra | Phá chu trình hoặc cung cấp giá trị khởi tạo |

Một chu trình dataflow vẫn có thể hợp lệ nếu có token/giá trị khởi tạo hoặc một tiến trình nguồn độc lập có thể bắt đầu. Cần phân tích wait-for graph và nguồn binding, không chỉ nhìn thấy một biến unbound rồi kết luận deadlock.

### 8.2. Timeout không tự bind biến

Nếu một reader chờ 2 giây rồi timeout, biến gốc vẫn có thể unbound và producer vẫn có thể bind sau đó. Timeout của một lần chờ chỉ kết thúc việc chờ của reader đó, trừ khi hợp đồng quy định timeout sẽ resolve biến thành lỗi.

Nếu mọi reader bỏ cuộc nhưng producer vẫn chạy, cần chính sách cancellation để tránh tính toán lãng phí. Nếu producer bị hủy, cần resolve trạng thái biến hoặc thông báo lỗi cho các reader khác; nếu không, họ có thể chờ vô thời hạn.

## 9. Lỗi, cancellation và giá trị không tồn tại

Một biến chưa gán cần có cách xử lý khi producer không thể cung cấp giá trị. Các lựa chọn thường gặp:

- **Bind một giá trị hợp lệ:** chuyển sang `Bound(value)`.
- **Bind một kiểu kết quả:** ví dụ `Result<Success, Failure>` để biểu diễn nghiệp vụ thành công hoặc thất bại như dữ liệu.
- **Resolve exceptionally:** biến chuyển sang terminal failure và reader nhận lỗi.
- **Timeout theo hợp đồng:** nếu hết hạn, resolve bằng lỗi timeout hoặc trả timeout riêng cho reader.
- **Cancellation:** hủy producer/reader theo chính sách; cancellation không tự đồng nghĩa với giá trị rỗng.

Không nên dùng `null` để đại diện đồng thời cho “chưa gán”, “không tìm thấy”, “producer lỗi” và “đã hoàn tất”. Các trạng thái này khác nhau và cần kiểu dữ liệu hoặc terminal signal riêng.

Nếu nghiệp vụ cho phép không có kết quả, có thể bind `Optional.empty()`. Nếu có kết quả, bind `Optional.of(value)`. Khi đó biến vẫn được gán đúng một lần; `empty` là một giá trị hợp lệ chứ không phải trạng thái unbound.

### 9.1. Không reset để tái sử dụng

Một biến chỉ gán một lần không thể reset từ `Bound(value)` về `Unbound`. Nếu cần tính lại cho một phiên bản mới, hãy tạo biến mới hoặc gắn `generationId`/`requestId` cho mỗi lần chạy. Reset một biến đang có reader sẽ khiến reader không biết nó đang quan sát phiên bản nào và phá semantics một lần gán.

## 10. Hiện thực bằng Java 17 và `CompletableFuture`

Java không có kiểu `SingleAssignmentVariable` dựng sẵn. Ta có thể bao `CompletableFuture<T>` trong một lớp nhỏ để cung cấp API bind một lần, đọc đồng bộ hoặc đăng ký continuation.

```java
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import java.util.function.Function;

public final class SingleAssignmentVariable<T> {
    private final CompletableFuture<T> future = new CompletableFuture<>();

    public void bind(T value) {
        Objects.requireNonNull(value, "value");
        if (!future.complete(value)) {
            throw new IllegalStateException("Variable has already been resolved");
        }
    }

    public void fail(Throwable error) {
        Objects.requireNonNull(error, "error");
        if (!future.completeExceptionally(error)) {
            throw new IllegalStateException("Variable has already been resolved");
        }
    }

    // Cách đọc đồng bộ: thread gọi sẽ block nếu future chưa hoàn tất.
    public T await() {
        return future.join();
    }

    // Cách đọc bất đồng bộ: đăng ký continuation, không cần block caller.
    public CompletionStage<T> whenBound() {
        return future.thenApply(Function.identity());
    }
}
```

Lớp này dùng `CompletableFuture.complete` để bảo đảm chỉ một lần resolve được chấp nhận. `bind` và `fail` cạnh tranh cùng một trạng thái terminal; lần hoàn tất thành công đầu tiên thắng, lần sau nhận `IllegalStateException`. Nếu nhiều writer cùng bind, writer thắng có thể phụ thuộc race của thread. Vì vậy, thiết kế dataflow nên có một chủ sở hữu binding hoặc một bước hợp nhất xác định trước khi gọi `bind`.

`await()` dùng `join()` nên chặn thread gọi cho tới khi có kết quả. Nếu future hoàn tất lỗi, `join()` ném `CompletionException`. `whenBound()` trả về một dependent stage để consumer đăng ký công việc tiếp theo. Callback không có hậu tố `Async` có thể chạy trên thread hoàn tất future; nếu callback nặng, dùng `thenApplyAsync`/`thenCombineAsync` với executor được quản lý.

### 10.1. Nhiều reader dùng chung một binding

```java
import java.util.concurrent.CompletionStage;

public class MultipleReadersDemo {
    public static void main(String[] args) {
        SingleAssignmentVariable<String> config =
                new SingleAssignmentVariable<>();

        CompletionStage<String> upper = config.whenBound()
                .thenApply(String::toUpperCase);
        CompletionStage<Integer> length = config.whenBound()
                .thenApply(String::length);

        // Producer công bố giá trị một lần.
        config.bind("dataflow");

        System.out.println(upper.toCompletableFuture().join()); // DATAFLOW
        System.out.println(length.toCompletableFuture().join()); // 8
    }
}
```

Hai reader đăng ký trước khi bind. Khi `config` được gán, cả hai continuation đều có thể tiếp tục và đọc cùng giá trị. Nếu reader đăng ký sau lệnh `bind`, stage vẫn hoàn tất ngay với giá trị đã có.

Để biên dịch ví dụ, đặt lớp `SingleAssignmentVariable` ở file `SingleAssignmentVariable.java` và lớp demo ở file `MultipleReadersDemo.java`, cùng package hoặc import phù hợp, rồi chạy bằng JDK 17. Hai listing được tách để làm rõ API và cách sử dụng; trong project thực tế cần giữ mỗi `public` class trong file cùng tên.

## 11. Chờ đồng bộ hay nối continuation?

Có hai cách đọc phổ biến:

| Cách | Ví dụ | Tác động |
|---|---|---|
| **Blocking wait** | `variable.await()` | Thread hiện tại dừng cho tới khi có kết quả |
| **Continuation** | `variable.whenBound().thenApply(...)` | Đăng ký quan hệ phụ thuộc; thread gọi có thể tiếp tục làm việc khác |

Blocking wait dễ hiểu và phù hợp với một số ứng dụng đồng bộ hoặc worker chuyên dụng. Nhưng nếu dùng trong thread pool nhỏ, nhiều task có thể block chờ biến trong khi các producer cần chính pool đó để chạy và bind biến. Điều này có thể gây thread starvation hoặc deadlock.

Continuation thường phù hợp hơn cho pipeline bất đồng bộ: runtime chỉ đưa callback vào executor khi giá trị sẵn sàng. Tuy nhiên, continuation vẫn cần giới hạn concurrency, queue và lỗi; tạo hàng triệu future/callback vẫn có thể tiêu tốn bộ nhớ.

### 11.1. `thenCombine` cho nhiều biến

Khi một kết quả cần hai biến, có thể ghép stage thay vì gọi `await()` lần lượt:

```java
SingleAssignmentVariable<Integer> price = new SingleAssignmentVariable<>();
SingleAssignmentVariable<Integer> tax = new SingleAssignmentVariable<>();

CompletionStage<Integer> total = price.whenBound()
        .thenCombine(tax.whenBound(), Integer::sum);

price.bind(120);
tax.bind(12);

System.out.println(total.toCompletableFuture().join()); // 132
```

`thenCombine` chỉ chạy hàm cộng khi cả hai stage hoàn tất bình thường. Nếu một stage hoàn tất lỗi, stage tổng hợp cũng hoàn tất lỗi và hàm kết hợp không chạy. Đây là cách thể hiện dependency fan-in rõ ràng.

## 12. An toàn luồng và công bố giá trị

Trong hệ thống đa luồng, reader phải quan sát giá trị đã được producer công bố đầy đủ. Không nên tự viết một biến dùng `boolean ready` và trường `value` thông thường rồi để nhiều thread đọc/ghi mà không có đồng bộ:

```java
// Không an toàn nếu chia sẻ giữa các thread mà không có cơ chế đồng bộ.
Object value;
boolean ready;
```

Một thread có thể không quan sát thay đổi `ready` đúng lúc hoặc nhìn thấy trạng thái không nhất quán nếu thiếu quan hệ happens-before. `CompletableFuture` cung cấp cơ chế đồng bộ nội bộ cho việc hoàn tất và đăng ký continuation; dùng API concurrency đã được thiết kế và kiểm thử thay vì tự xây dựng wait/notify tùy tiện.

### 12.1. Binding object mutable

Đồng bộ an toàn khi công bố tham chiếu không bảo vệ những lần sửa object sau đó. Nếu producer bind một object rồi tiếp tục mutate, reader có thể quan sát các thay đổi ngoài dự kiến. Các lựa chọn:

- dùng record/immutable collection;
- tạo defensive copy trước khi bind;
- chuyển quyền sở hữu object cho consumer và không sửa sau bind;
- nếu cần cập nhật nhiều lần, dùng stream hoặc state store có phiên bản thay vì single-assignment variable.

## 13. Hiệu năng và giới hạn vận hành

Biến chỉ gán một lần đơn giản hóa đồng bộ dữ liệu, nhưng không miễn phí. Mỗi biến có thể giữ một future, danh sách continuation, metadata và tham chiếu tới kết quả. Nếu nhiều reader chờ cùng một biến, khi bind có thể có một đợt callback được kích hoạt đồng thời.

Những điểm cần quan sát:

- số biến đang unbound;
- tuổi của biến unbound lâu nhất;
- số reader/continuation đang chờ trên mỗi biến;
- số lần bind thành công, bind trùng và resolve lỗi;
- thời gian từ lúc tạo biến tới lúc bind;
- số callback được kích hoạt sau một lần bind;
- số task block trong `await()`;
- số biến không còn reader nhưng vẫn được giữ tham chiếu.

Nếu biến không bao giờ được bind, nó có thể giữ reader, future và các closure trong bộ nhớ. Cần timeout, cancellation hoặc cleanup theo vòng đời request. Tuy nhiên, timeout của một reader không nên tự ý reset biến hoặc ảnh hưởng các reader khác nếu hợp đồng không cho phép.

### 13.1. Tránh fan-out gây burst

Một biến có 10.000 reader có thể đánh thức 10.000 continuation sau một lần bind. Nếu tất cả callback chạy đồng thời, executor và downstream queue có thể bị quá tải. Có thể dùng executor giới hạn, chia batch callback hoặc thiết kế fan-out theo tầng. Biến chỉ gán một lần giải quyết việc chia sẻ giá trị; scheduler vẫn phải kiểm soát việc thực thi các consumer.

## 14. Kiểm thử biến chỉ gán một lần

Các ca kiểm thử quan trọng:

1. **Reader trước binder:** reader bắt đầu chờ, sau đó bind; reader nhận đúng giá trị.
2. **Binder trước reader:** bind xong rồi mới đăng ký reader; reader nhận ngay giá trị.
3. **Nhiều reader:** mọi reader nhận cùng giá trị và không reader nào tiêu thụ mất giá trị của reader khác.
4. **Bind lần hai:** lần bind thứ hai bị từ chối theo hợp đồng.
5. **Hai binder đồng thời:** chỉ một lần resolve được chấp nhận; conflict được báo cho writer còn lại.
6. **Producer lỗi:** reader nhận terminal error thay vì chờ vô hạn.
7. **Timeout reader:** reader hết hạn theo chính sách nhưng binding gốc không bị reset ngoài ý muốn.
8. **Cancellation:** tác vụ chờ được giải phóng; producer và các reader khác tuân theo chính sách hủy.
9. **Object mutable:** xác nhận không có thay đổi ngoài hợp đồng sau khi bind.
10. **Fan-out lớn:** callback không làm vượt concurrency/queue limit.
11. **Vòng phụ thuộc:** phát hiện biến không có producer hoặc chu trình chờ không có giá trị khởi tạo.

Một số invariant có thể kiểm tra:

\[
successfulBindings(variable)\le1
\]

và với mỗi reader hoàn tất bình thường:

\[
observedValue(reader)=boundValue(variable).
\]

Nếu biến resolve lỗi, không reader nào được báo thành công với một giá trị giả định. Nếu một producer duy nhất được chỉ định, mọi lần bind ngoài chủ sở hữu phải bị từ chối ở ranh giới API.

## 15. Bài tập tự thực hành

**Bài 1 — Trạng thái biến.** Một biến `customer` bắt đầu unbound. Reader A gọi `read()` trước khi producer gán; sau đó producer bind `Customer("C-1")`; Reader B gọi `read()` sau đó. Mô tả hành vi của A và B. Việc A đọc trước có làm mất giá trị đối với B không?

**Bài 2 — Phân biệt với queue.** Có ba consumer cần cùng một cấu hình đã chuẩn hóa. Vì sao một biến chỉ gán một lần phù hợp hơn một queue có một phần tử nếu cả ba consumer đều cần đọc cùng giá trị?

**Bài 3 — Xung đột binding.** Hai writer cùng cố bind `result` với hai giá trị khác nhau. Vì sao chọn writer hoàn tất trước có thể làm kết quả phụ thuộc scheduler? Hãy đề xuất cách thiết kế xác định hơn.

**Bài 4 — Deadlock.** Process A chờ biến `x` do B tạo; B chờ biến `y` do A tạo. Vì sao cả hai có thể chờ mãi? Nêu một cách phá vòng phụ thuộc.

**Bài 5 — Blocking hay continuation?** Một pool có 4 worker. Bốn task đều gọi `await()` trên biến mà producer cũng cần worker trong pool để bind. Điều gì có thể xảy ra? Hãy đề xuất cách hiện thực an toàn hơn.

**Bài 6 — Future và `final`.** Vì sao `final int value` trong Java không thay thế được một biến dataflow unbound có thể được producer gán sau khi reader đã đăng ký chờ?

**Bài 7 — Lỗi producer.** Producer gặp lỗi trước khi bind. Nếu chỉ có trạng thái unbound/bound và không có terminal error, reader có thể gặp vấn đề gì? Hãy thiết kế trạng thái bổ sung.

### Gợi ý đáp án

- **Bài 1:** A chờ cho tới khi producer bind; B đọc sau khi bind nên nhận ngay `Customer("C-1")`. Việc A đọc không tiêu thụ giá trị; cả hai quan sát cùng binding.
- **Bài 2:** Queue dequeue thường tiêu thụ phần tử nên một consumer lấy được, hai consumer còn lại không nhận cùng phần tử. Single-assignment variable giữ một kết quả để nhiều reader cùng đọc.
- **Bài 3:** Thread thắng race có thể thay đổi theo lịch thực thi, nên giá trị cuối không ổn định. Chỉ định một writer hoặc hợp nhất các kết quả bằng phép toán xác định trước khi bind.
- **Bài 4:** A cần giá trị do B tạo nhưng B lại không thể chạy tiếp khi thiếu `y` do A tạo. Cung cấp giá trị khởi tạo, tách dependency hoặc chuyển một phần tính toán không phụ thuộc ra trước khi chờ.
- **Bài 5:** Cả bốn worker có thể bị block, khiến producer không còn worker để chạy và bind biến. Dùng continuation không block hoặc executor riêng cho producer; tránh chờ đồng bộ trong cùng pool hữu hạn.
- **Bài 6:** `final` phải được gán theo quy tắc khởi tạo của Java trước khi sử dụng; nó không biểu diễn trạng thái unbound và cơ chế đánh thức reader sau khi gán.
- **Bài 7:** Reader có thể chờ vô hạn. Thêm trạng thái `Failed(error)` hoặc resolve future exceptionally để tất cả reader được thông báo lỗi.

## 16. Tổng kết

**Biến chỉ gán một lần** bắt đầu ở trạng thái unbound và được bind đúng một lần thành một giá trị. Reader đến trước binding sẽ chờ; reader đến sau nhận ngay cùng giá trị. **Wait-by-necessity** đồng bộ các tiến trình theo nhu cầu dữ liệu, giúp biểu diễn phụ thuộc mà không cần polling liên tục. Biến này phù hợp khi nhiều nhánh cần cùng một kết quả duy nhất; queue và stream phù hợp khi cần truyền nhiều phần tử.

Trong **DATAFLOW_PROGRAMMING**, hãy xác định một chủ sở hữu binding, xử lý bind trùng và lỗi producer, giữ giá trị bất biến sau khi công bố, và tránh block worker trong cùng pool mà producer cần dùng. `CompletableFuture` có thể mô phỏng cơ chế này, nhưng phải phân biệt hoàn tất một lần với ngữ nghĩa scheduler dataflow đầy đủ. Cuối cùng, kiểm tra vòng chờ, timeout, cancellation và fan-out để reader không chờ vô hạn và hệ thống không tạo burst ngoài khả năng xử lý.
