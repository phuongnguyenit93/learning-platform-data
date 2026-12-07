# Thực thi háo hức, trì hoãn và theo nhu cầu

Trong **lập trình dataflow (dataflow programming)**, đồ thị cho biết tác vụ nào phụ thuộc dữ liệu từ tác vụ nào. Tuy nhiên, cùng một đồ thị có thể được thực thi theo nhiều chiến lược: **háo hức (eager)**, **trì hoãn (lazy/deferred)** hoặc **theo nhu cầu (demand-driven)**. Khác biệt cốt lõi là **điều gì khiến nút bắt đầu xử lý**: dữ liệu đầu vào vừa sẵn sàng, có yêu cầu đánh giá kết quả, hay có tín hiệu nhu cầu từ bên nhận.

Việc lựa chọn chiến lược ảnh hưởng đến thời điểm công việc được lên lịch, độ trễ của kết quả, mức tính toán thừa, bộ nhớ đệm, cách xử lý lỗi và áp lực ngược (*backpressure*). Bài này thuộc chương **Ngữ nghĩa thực thi** của module `DATAFLOW_PROGRAMMING`, tập trung vào cách giải thích và áp dụng các chiến lược trên một đồ thị phụ thuộc; các ví dụ Java dùng `CompletableFuture`, `Supplier`, `Stream` và giao thức Reactive Streams để làm rõ các khác biệt.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Diễn giải ba chiến lược trên **cùng một đồ thị** và xác định nút nào được chạy ở từng thời điểm.
2. Phân biệt việc **khai báo đồ thị**, **kích hoạt nút**, **đánh giá kết quả** và **giao dữ liệu cho consumer**.
3. Giải thích quan hệ giữa eager/lazy/demand-driven với **push/pull**, tính song song và backpressure.
4. Xác định tình huống nên dùng eager, lazy hoặc demand-driven, kể cả khi pipeline có nhánh không cần dùng tới.
5. Nhận diện các bẫy về side effect, tính toán lặp, cache, hủy, lỗi và yêu cầu dữ liệu trong `CompletableFuture`, Java Stream và Reactive Streams.

## 1. Một đồ thị, ba cách thực thi

Xét pipeline tính tổng tiền một đơn hàng:

```mermaid
flowchart LR
    O["Order"] --> V["Kiểm tra đơn hàng"]
    V --> S["Tính tạm tính"]
    V --> H["Tính phí giao hàng"]
    S --> J["Ghép và tính tổng"]
    H --> J
    J --> K["Kết quả hóa đơn"]
```

Giả sử đơn `ORD-42` hợp lệ, có hai sản phẩm giá `120.000` đồng và phí giao `15.000` đồng. Hai nhánh độc lập tạo `subtotal = 240000` và `shippingFee = 15000`; nút ghép tạo `total = 255000` khi **cả hai dữ liệu đầu vào cần thiết** đã có.

Đồ thị mô tả các **phụ thuộc dữ liệu**, nhưng chưa nói **ai kích hoạt việc tính**, **khi nào scheduler chọn chạy** hoặc **người dùng có yêu cầu hóa đơn hay không**. Những câu hỏi đó thuộc ngữ nghĩa thực thi.

| Chiến lược | Tín hiệu thường khởi phát công việc | Hình dung trên đồ thị |
| --- | --- | --- |
| **Eager — háo hức** | Đầu vào cho nút đã sẵn sàng và điều kiện thực thi cho phép | Đơn hàng đến → kiểm tra → hai nhánh tính → ghép, ngay cả khi chưa ai đọc tổng tiền. |
| **Lazy — trì hoãn** | Có người thực sự đánh giá giá trị cần lấy | Có thể tạo công thức hóa đơn trước; đến lúc gọi lấy tổng tiền mới tính các nút cần thiết. |
| **Demand-driven — theo nhu cầu** | Consumer yêu cầu một kết quả hoặc một lượng dữ liệu | Yêu cầu hóa đơn → yêu cầu hai thành phần cần thiết → xử lý và đưa kết quả về; có thể tiếp tục theo từng yêu cầu. |

**Không có chiến lược nào mặc nhiên nhanh nhất hoặc đúng nhất.** Hiệu quả phụ thuộc tần suất có yêu cầu, chi phí tính toán, khả năng cache, độ trễ chấp nhận được, sức chứa và phương thức vận chuyển dữ liệu.

## 2. Bốn sự kiện thường bị đánh đồng

Trước khi so sánh chiến lược, cần tách bốn việc khác nhau:

| Sự kiện | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Dựng đồ thị** (*graph construction*) | Định nghĩa nút và cạnh phụ thuộc | Viết `a.thenCombine(b, ...)` hoặc tạo pipeline `stream.map(...)`. |
| **Nút đủ điều kiện** (*enabled/ready*) | Đã đáp ứng điều kiện dữ liệu hoặc nhu cầu cần thiết | Cả `subtotal` và `shippingFee` đã có để ghép. |
| **Nút thực thi** (*execution/firing*) | Runtime bắt đầu hoặc hoàn tất việc tính | Chạy phép cộng `240000 + 15000`. |
| **Quan sát/giao kết quả** (*observation/delivery*) | Consumer đọc được giá trị đã tính | `future.join()`, `stream.findFirst()`, `onNext(invoice)`. |

Một kết quả **có thể đã được tính trước khi consumer đọc nó**. Một nút **có thể đủ điều kiện nhưng chưa được scheduler chạy**. Và lời gọi `join()` **có thể chỉ chờ một tác vụ đã bắt đầu từ trước**, chứ không khởi phát toàn bộ đồ thị tại thời điểm đó.

Trong các mô hình dataflow có token, nút có thể được kích hoạt khi nhận đủ token trên các cạnh đầu vào. Nhưng điều kiện dữ liệu **không phải điều kiện vận hành duy nhất**: giới hạn số tác vụ, buffer đầy hoặc quy tắc scheduler còn có thể làm nút phải đợi.

## 3. Thực thi háo hức (eager execution)

### Cách hoạt động

Trong cách thực thi eager, khi dữ liệu và các điều kiện kích hoạt của một nút đã sẵn sàng, runtime có thể **lên lịch xử lý ngay** mà không cần một consumer cuối cùng yêu cầu kết quả. Dữ liệu thường được đẩy từ nguồn qua các nút xuống phía dưới đồ thị, nhưng **eager không đồng nghĩa mọi API đều dùng giao thức push**.

```mermaid
sequenceDiagram
    participant Src as Nguồn
    participant A as Kiểm tra
    participant B as Tạm tính
    participant C as Phí giao
    participant J as Ghép tổng
    participant U as Consumer
    Src->>A: Order ORD-42
    A->>B: ValidatedOrder
    A->>C: ValidatedOrder
    B->>J: Subtotal 240000
    C->>J: Shipping 15000
    Note over J: Có đủ đầu vào, tính 255000
    U->>J: Đọc tổng tiền sau đó
    J-->>U: 255000 (đã có)
```

Trong sơ đồ này, các nhánh `B` và `C` **có thể chạy đồng thời** vì độc lập về dữ liệu. Nhưng chiến lược eager **không bảo đảm song song**: nếu scheduler chỉ có một worker, các công việc có thể lần lượt chạy trên cùng thread. Eager nói về **thời điểm kích hoạt**, còn concurrency nói về **cách phân bổ tài nguyên**.

### Ưu điểm và giới hạn

Ưu điểm thường gặp:

- **Phản hồi nhanh khi đã có kết quả**: consumer đến sau có thể đọc giá trị đã tính xong.
- **Tận dụng thời gian rảnh và song song**: các nhánh độc lập có thể được khởi động khi đầu vào sẵn sàng.
- **Phù hợp với dữ liệu đến liên tục**: xử lý sự kiện, cập nhật dashboard, pipeline nhập liệu hoặc cảnh báo thời gian thực.

Các điểm phải kiểm soát:

- **Tính thừa**: có thể tính phí giao hoặc cả hóa đơn dù không ai cần xem kết quả đó.
- **Tăng dữ liệu chờ**: producer nhanh hơn consumer có thể làm queue/buffer tăng.
- **Tác dụng phụ khởi phát sớm**: ghi database hoặc gọi API từ nút eager có thể xảy ra trước khi consumer quan sát kết quả.
- **Lỗi phát sinh sớm**: một stage có thể lỗi dù chưa ai đọc future hoặc subscribe vào đường kết quả liên quan.

### Ví dụ với `CompletableFuture`

`CompletableFuture.supplyAsync(...)` **nộp tác vụ để thực thi ngay khi gọi** (phụ thuộc thời điểm executor có tài nguyên), thay vì đợi đến lúc `join()`. Các stage như `thenCombine` được nối bằng dependency: khi đầu vào hoàn tất bình thường, stage ghép có thể thực thi theo quy tắc của API.

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class EagerInvoiceDemo {
    public static void main(String[] args) {
        ExecutorService pool = Executors.newFixedThreadPool(2);
        try {
            CompletableFuture<Integer> subtotal =
                    CompletableFuture.supplyAsync(() -> 2 * 120_000, pool);
            CompletableFuture<Integer> shipping =
                    CompletableFuture.supplyAsync(() -> 15_000, pool);

            CompletableFuture<Integer> total =
                    subtotal.thenCombine(shipping, Integer::sum);

            // Đến đây, các tác vụ supplyAsync đã được nộp vào executor.
            // total có thể đã hoàn tất, hoặc vẫn đang chờ hai đầu vào.
            System.out.println(total.join()); // 255000
        } finally {
            pool.shutdown();
        }
    }
}
```

Ở đây `join()` **đợi và đọc kết quả**; nó không phải công tắc đánh thức `supplyAsync`. Không dựa vào thứ tự log giữa các thread để kết luận nhánh nào chạy trước, vì thời điểm cụ thể do scheduler quyết định. `thenCombine` có thể chạy trên thread hoàn tất một future liên quan; nếu muốn kiểm soát executor cho stage kết hợp, cân nhắc `thenCombineAsync(..., pool)`.

## 4. Thực thi trì hoãn (lazy/deferred execution)

### Cách hoạt động

Lazy tách **việc mô tả phép tính** khỏi **việc đánh giá phép tính**. Một graph, biểu thức hoặc chuỗi toán tử có thể được tạo trước; việc thực thi chỉ xảy ra khi có thao tác buộc phải lấy kết quả (*forcing/terminal operation*).

```text
T0: Tạo mô tả: total := subtotal(order) + shipping(order)
T1: Chỉ quan sát metadata của đơn, không yêu cầu total
    => Chưa cần tính subtotal hoặc shipping.
T2: Yêu cầu total
    => Tính các đầu vào cần thiết, sau đó ghép kết quả.
```

Đối với một đồ thị có nhiều nhánh, nếu chỉ yêu cầu `subtotal` thì **nhánh `shipping` có thể không cần chạy**, miễn là nhánh đó không bị bắt buộc bởi một dependency khác hoặc side effect đã khởi chạy từ trước.

```mermaid
flowchart LR
    O["Order"] --> V["Validate"]
    V --> S["Subtotal"]
    V -.-> H["Shipping (chưa cần)"]
    S --> R["Yêu cầu subtotal"]
    H -.-> J["Total (chưa yêu cầu)"]
    S -.-> J
```

Đường liền biểu diễn phần đang được đánh giá khi người dùng **chỉ hỏi tạm tính**. Đường nét đứt minh họa các phụ thuộc được định nghĩa nhưng chưa nhất thiết cần chạy. Đây là một **minh họa của graph lazy**, không phải hành vi tự động của mọi đồ thị `CompletableFuture`.

### Lazy không tự động có cache

Hai chiến lược thường được tách biệt:

1. **Call-by-name / tính lại khi yêu cầu**: biểu thức có thể được đánh giá nhiều lần nếu được dùng nhiều lần.
2. **Call-by-need / tính một lần và ghi nhớ**: sau lần đánh giá đầu tiên, giá trị được lưu để các yêu cầu sau tái sử dụng.

Trong ứng dụng thực tế, cơ chế **memoization/cache** có thể làm giảm tính toán trùng, nhưng tăng sử dụng bộ nhớ và đặt ra vấn đề làm mới dữ liệu, hết hạn cache, đồng bộ truy cập, xử lý lỗi đã cache và thay đổi dữ liệu nguồn. Vì vậy cần xác định rõ ngữ nghĩa thay vì giả định “lazy luôn tính đúng một lần”.

### Ví dụ với `Supplier` trong Java

`Supplier<T>` mô tả một phép tính có thể gọi sau. Khác với `CompletableFuture.supplyAsync`, việc tạo `Supplier` **không tự nộp phép tính lên executor**. Ví dụ dưới đây chạy tuần tự và cho thấy `get()` mới là điểm kích hoạt:

```java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Supplier;

public class LazyInvoiceDemo {
    public static void main(String[] args) {
        AtomicInteger evaluations = new AtomicInteger();

        Supplier<Integer> subtotal = () -> {
            evaluations.incrementAndGet();
            return 2 * 120_000;
        };
        Supplier<Integer> shipping = () -> 15_000;
        Supplier<Integer> total = () -> subtotal.get() + shipping.get();

        System.out.println(evaluations.get()); // 0: chưa đánh giá
        System.out.println(total.get());        // 255000
        System.out.println(evaluations.get()); // 1
        System.out.println(total.get());        // 255000
        System.out.println(evaluations.get()); // 2: tính lại, không tự cache
    }
}
```

Đây là cách mô tả **lazy không memoize**. Nếu muốn chỉ tính một lần, cần một wrapper/cơ chế ghi nhớ riêng, với quy tắc thread-safety phù hợp khi có nhiều caller. Ví dụ dùng `AtomicInteger` chỉ để quan sát số lần tính; nó **không** biến `Supplier` thành memoized supplier.

### Java Stream: thao tác trung gian là lazy

Trong Java Stream, các thao tác trung gian như `map` và `filter` thường **chưa duyệt nguồn** khi mới khai báo. Một thao tác terminal như `findFirst`, `count` hoặc `toList` khởi động quá trình đánh giá. Một số terminal có thể **short-circuit**, tức chỉ đòi phần nguồn đủ để tạo kết quả.

```java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.IntStream;

public class LazyStreamDemo {
    public static void main(String[] args) {
        AtomicInteger visited = new AtomicInteger();

        IntStream pipeline = IntStream.rangeClosed(1, 5)
                .map(x -> {
                    visited.incrementAndGet();
                    return x * x;
                })
                .filter(square -> square > 8);

        System.out.println(visited.get());            // 0
        System.out.println(pipeline.findFirst());      // OptionalInt[9]
        System.out.println(visited.get());            // 3 (stream tuần tự)
    }
}
```

`findFirst()` chỉ cần đi qua `1`, `2`, `3` để thấy bình phương đầu tiên lớn hơn `8`, nên không cần tính tiếp bình phương của `4`, `5`. Ví dụ sử dụng stream **tuần tự** và một phép đếm để minh họa; trong mã ứng dụng, hãy tránh dựa vào side effect trong thao tác trung gian vì tối ưu hóa và thực thi song song có thể làm số lần gọi thay đổi. Một stream đã được tiêu thụ bởi terminal operation **không thể tái sử dụng** như cùng một pipeline mới.

### Khi lazy có lợi và khi lazy gây khó khăn

Lazy thường hữu ích với phép tính đắt tiền **có thể không cần tới**, pipeline nhiều nhánh tùy chọn, xử lý tập dữ liệu lớn và truy vấn chỉ lấy phần kết quả đầu tiên. Tuy nhiên, lazy cũng có những giới hạn:

- **Độ trễ dồn vào lúc đọc**: caller đầu tiên phải chịu chi phí tính toán.
- **Side effect xảy ra muộn**: nếu nút ghi log, gọi dịch vụ, tạo bản ghi, nó có thể không chạy cho tới lúc đánh giá.
- **Dễ tính lại** nếu dùng nhiều lần mà không memoize.
- **Phụ thuộc thời điểm đọc nguồn**: nếu dữ liệu nguồn thay đổi trước lúc đánh giá, kết quả có thể khác giá trị mong đợi khi dựng biểu thức.

Với hàm có tác dụng phụ, cần xem xét kỹ việc tính lại, thứ tự và khả năng hủy; thiết kế lazy rõ ràng nhất khi nút là các phép biến đổi thuần (*pure transformations*) hoặc khi side effect được quản lý tường minh.

## 5. Thực thi theo nhu cầu (demand-driven execution)

### Hướng yêu cầu và hướng dữ liệu

Trong thực thi theo nhu cầu, **consumer yêu cầu đầu ra**, sau đó hệ thống tìm hoặc kích hoạt những phép tính upstream cần thiết để đáp ứng yêu cầu. Yêu cầu có thể là **một giá trị** hoặc **một số phần tử**. Ở pipeline, tín hiệu yêu cầu thường truyền **ngược hướng dữ liệu**:

```mermaid
flowchart LR
    A["Nguồn"] -->|"dữ liệu →"| B["Biến đổi"]
    B -->|"dữ liệu →"| C["Consumer"]
    C -.->|"← nhu cầu"| B
    B -.->|"← nhu cầu"| A
```

Ví dụ: UI yêu cầu báo giá đơn `ORD-42`, hệ thống đòi `subtotal(ORD-42)` và `shipping(ORD-42)`, sau đó ghép thành `total(ORD-42)`. Nếu UI không yêu cầu, tính toán upstream có thể chưa được kích hoạt; nếu UI chỉ muốn `subtotal`, hệ thống có thể bỏ qua phần `shipping` tùy mô hình.

Với luồng **nhiều phần tử**, nhu cầu còn có thể mang **số lượng**: consumer yêu cầu tối đa `n` phần tử trước khi tiếp tục. Đây là nền tảng của backpressure dựa trên demand ở Reactive Streams.

### Ví dụ dòng thời gian với nhu cầu giới hạn

```text
Consumer: subscribe
Consumer: request(2)
Publisher: onNext(item-1)
Publisher: onNext(item-2)
          [không giao thêm onNext khi chưa có thêm demand]
Consumer: request(1)
Publisher: onNext(item-3)
Publisher: onComplete()    // khi nguồn đã hết, theo giao thức
```

Đây là **minh họa một diễn tiến hợp lệ**, không phải lời hứa rằng publisher phát dữ liệu ngay lập tức sau `request`. `request(n)` tăng nhu cầu cho tối đa `n` tín hiệu `onNext` tương ứng; nó không ép producer phải giao đúng `n` phần tử nếu nguồn chưa có hoặc đã kết thúc. Việc gửi `onError` và `onComplete` cũng được quy định riêng; không phải token dữ liệu thông thường.

### Reactive Streams / Java `Flow`

Trong `java.util.concurrent.Flow`, các vai trò chính là:

| Thành phần | Trách nhiệm |
| --- | --- |
| `Publisher<T>` | Phát các phần tử kiểu `T` đến subscriber theo giao thức. |
| `Subscriber<T>` | Nhận `onSubscribe`, `onNext`, `onError`, `onComplete`. |
| `Subscription` | Liên kết subscriber và publisher; nhận `request(n)` để báo nhu cầu, `cancel()` để hủy. |
| `Processor<T,R>` | Vừa là subscriber đầu vào vừa là publisher đầu ra; có thể biến đổi luồng và truyền demand ngược về upstream. |

Một subscriber chỉ in ba phần tử đầu có thể được viết minh họa như sau:

```java
import java.util.concurrent.Flow;

public class TakeThreeSubscriber implements Flow.Subscriber<Integer> {
    private Flow.Subscription subscription;
    private int received;

    @Override
    public void onSubscribe(Flow.Subscription s) {
        this.subscription = s;
        s.request(1); // Ban đầu chỉ cần một phần tử.
    }

    @Override
    public void onNext(Integer item) {
        System.out.println(item);
        received++;
        if (received == 3) {
            subscription.cancel(); // Đã đủ ba phần tử.
        } else {
            subscription.request(1); // Chỉ xin thêm khi đã xử lý xong.
        }
    }

    @Override public void onError(Throwable error) {
        error.printStackTrace();
    }

    @Override public void onComplete() {
        System.out.println("Nguồn kết thúc");
    }
}
```

Đây là **định nghĩa subscriber**, chưa phải chương trình độc lập tạo một publisher để chạy. Với publisher tuân theo giao thức, subscriber lần lượt yêu cầu và nhận tối đa ba tín hiệu `onNext` rồi hủy subscription. Nếu nguồn tự kết thúc sớm, subscriber có thể chỉ nhận ít hơn ba phần tử và được gọi `onComplete`. Nếu xảy ra lỗi, `onError` kết thúc luồng; nếu đã gọi `cancel`, không được giả định sẽ có `onComplete` sau đó. Một triển khai production còn phải xét xử lý ngoại lệ trong callback và tài nguyên của subscriber.

**Một khác biệt quan trọng:** `request(n)` giới hạn **số phần tử được giao cho subscriber theo demand**. Nó **không tự bảo đảm** producer chỉ tính đúng `n` phần tử hoặc toàn bộ pipeline luôn dùng bộ nhớ hữu hạn. Có thể tồn tại *prefetch*, buffer bên trong, upstream đã tạo dữ liệu từ trước hoặc nguồn nóng (*hot source*) vẫn phát sự kiện. Backpressure thực tế phụ thuộc việc từng operator truyền/điều tiết demand như thế nào.

### Demand-driven và lazy có giống nhau không?

Hai khái niệm có vùng giao nhưng không đồng nhất:

- **Lazy** nhấn mạnh phép tính **được hoãn đến khi cần đánh giá**. Một `Supplier.get()` có thể buộc tính toàn bộ biểu thức một lần; bản thân nó không biểu diễn một giao thức cấp phát demand hay backpressure.
- **Demand-driven** nhấn mạnh **yêu cầu của consumer dẫn hướng** việc tạo/đưa ra kết quả. Một publisher có thể chờ `request`, nhưng bên trong đã chuẩn bị trước dữ liệu hoặc có phần tính toán eager.
- Một hệ thống có thể **kết hợp** cả hai: xây pipeline lazily, subscribe khi cần, sau đó dùng demand theo từng batch; ngược lại, một phần upstream có thể eager trong khi downstream kiểm soát giao dữ liệu bằng demand.

## 6. So sánh trên cùng một tình huống

Giả sử hệ thống có nút `Parse` (10 ms), `Subtotal` (20 ms), `Shipping` (300 ms) và `Join` (5 ms). Bỏ qua overhead khác. UI có hai chức năng: **xem tạm tính** và **xem tổng tiền**.

| Tình huống | Eager | Lazy | Demand-driven |
| --- | --- | --- | --- |
| Đơn vừa đến, chưa ai hỏi kết quả | Có thể bắt đầu tính cả `Subtotal` và `Shipping` | Có thể chỉ lưu mô tả công việc | Có thể chưa phát yêu cầu upstream nếu chưa có consumer demand |
| UI chỉ hỏi tạm tính | Giá trị có thể đã sẵn sàng; `Shipping` cũng có thể đã tính | Chỉ cần `Parse → Subtotal` | Yêu cầu theo nhánh tạm tính và nhận dữ liệu cần thiết |
| UI hỏi tổng tiền | Nếu các nhánh đã hoàn tất, `Join` nhanh | Bắt đầu đánh giá các nhánh cần thiết khi hỏi | Truyền nhu cầu đến hai nhánh rồi ghép kết quả |
| Dữ liệu đến nhanh hơn khả năng tiêu thụ | Cần giới hạn hàng đợi/tốc độ hoặc năng lực xử lý | Tính lúc cần có thể giảm công việc thừa, nhưng không tự giải quyết mọi buffer | Có thể dùng giao thức demand để điều tiết giao dữ liệu |
| Không ai cần kết quả | Có thể đã tốn CPU/I/O | Có thể chưa tốn chi phí tính toán | Có thể không kích hoạt công việc phụ thuộc nhu cầu |

Các con số thời gian chỉ để minh họa trade-off. Nếu nhánh `Subtotal` và `Shipping` chạy song song sau `Parse`, đường tới `Join` có độ dài xấp xỉ:

\[
T_{total} \approx T_{parse} + \max(T_{subtotal}, T_{shipping}) + T_{join}
\]

Với giả định trên, đây là `10 + max(20, 300) + 5 = 315 ms` **tính từ lúc bắt đầu xử lý**, chưa tính lịch thực thi hoặc truyền mạng. Nếu chỉ có một thread và hai nhánh phải chạy tuần tự, thời gian có thể dài hơn. Nếu eager đã hoàn tất toàn bộ trước khi UI hỏi, **độ trễ từ lúc UI hỏi đến lúc trả kết quả** có thể rất thấp; đổi lại hệ thống đã trả chi phí tính toán từ trước. Còn lazy/demand-driven có thể tiết kiệm tài nguyên ở những nhánh không được sử dụng nhưng dồn một phần chi phí vào yêu cầu đầu tiên.

## 7. Push, pull, eager, lazy: những trục thiết kế khác nhau

Khi đọc tài liệu hoặc thiết kế pipeline, nhiều thuật ngữ bị dùng như thể chúng là cặp từ đồng nghĩa. Có thể tách thành các **trục** độc lập:

| Trục | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Eager ↔ lazy** | Phép tính bắt đầu sớm khi sẵn dữ liệu hay được hoãn đến khi cần đánh giá? | `supplyAsync` nộp việc sớm; `Supplier` tính khi gọi `get`. |
| **Push ↔ pull** | Producer chủ động gửi hay consumer chủ động lấy/yêu cầu dữ liệu? | Callback nhận sự kiện; `Iterator.next()` lấy phần tử kế tiếp. |
| **Bounded ↔ unbounded** | Luồng có hữu hạn phần tử biết trước hay có thể tiếp diễn vô hạn? | Tập bản ghi CSV; luồng sự kiện cảm biến. |
| **Synchronous ↔ asynchronous** | Caller phải chờ công việc hoàn tất hay nhận completion ở thời điểm sau? | Hàm thường; `CompletableFuture`. |
| **Sequential ↔ concurrent** | Các lần xử lý có thể diễn ra đồng thời hay không? | Một worker; nhiều worker trên executor. |

Ví dụ, `Iterator` thường **pull** từng phần tử khi `next()` được gọi. Một `Stream` Java tạo pipeline lazily nhưng được thực thi khi gọi terminal operation; pipeline có thể ngắn mạch (*short-circuit*) mà không duyệt toàn bộ nguồn. Một pipeline Reactive Streams sử dụng `request(n)` để quản lý demand nhưng publisher có thể có buffer, nguồn nóng và những stage xử lý eager ở phía trên. `CompletableFuture` thường là **eager về việc nộp/lan truyền tác vụ khi dependency sẵn sàng**, nhưng vẫn dùng API bất đồng bộ để đọc kết quả ở tương lai.

## 8. Hệ quả đối với lập lịch, token và backpressure

### Điều kiện kích hoạt khác với quyết định chạy

Trong dataflow theo token, một actor có thể *enabled* khi đủ token cần tiêu thụ. Với eager, scheduler thường xem đây là cơ hội để chạy. Với lazy hoặc demand-driven, runtime có thể còn cần **một mục tiêu kết quả hoặc demand phía downstream**. Ở các hệ có kênh hữu hạn, actor còn có thể phải đợi **sức chứa cạnh đầu ra**.

```text
Token đầu vào đã đủ?
        |
        v
 Có thể tính theo quy tắc actor? ---- không ----> Chờ dữ liệu/điều kiện
        |
       có
        v
 Có mục tiêu hoặc demand cần thiết? --- không ---> Có thể trì hoãn
        |
       có, hoặc hệ eager không yêu cầu điều kiện này
        v
 Scheduler và tài nguyên có sẵn? ---- không ----> Xếp hàng/đợi
        |
       có
        v
     Thực thi nút, cập nhật trạng thái và phát kết quả
```

Sơ đồ là **khung suy luận**, không phải thuật toán bắt buộc của mọi framework. Một số runtime dùng push thuần; một số dùng pull; một số tạo nhiệm vụ động hoặc ghép nhiều stage trước khi chạy. Với đồ thị có chu trình feedback, điều kiện khởi tạo token và chiến lược scheduling còn ảnh hưởng khả năng tiến triển.

### Backpressure không chỉ là lazy

Giả sử nguồn tạo `200 item/s`, downstream chỉ tiêu thụ bền vững `150 item/s`. Nếu đầu vào không được điều tiết và không có giới hạn bộ đệm, backlog tăng xấp xỉ:

\[
\Delta q = (200 - 150) \times 60 = 3000\ \text{item trong 60 giây}
\]

Các phương án gồm giới hạn queue, giảm tốc producer, dùng `request(n)`/demand, tăng năng lực consumer hoặc đưa ra chính sách drop, retry, persist rõ ràng. **Lazy** có thể tránh tạo dữ liệu mà chưa ai cần, nhưng nếu consumer liên tục yêu cầu nhanh hơn tốc độ xử lý, hệ thống vẫn có nguy cơ tồn đọng hoặc quá tải. **Demand-driven** tạo chỗ để điều tiết, nhưng phải xem demand được truyền xuyên suốt pipeline hay bị ngắt ở một buffer/prefetch nào đó.

### Firing và số item không nhất thiết là một-một

Trong Synchronous Dataflow, một firing có thể tiêu thụ hai token và phát một token; trong streaming, `filter` có thể nhận một item nhưng không phát item nào, còn `flatMap` có thể phát nhiều item. Vì vậy, các mốc `request(5)`, năm tín hiệu `onNext` và năm lần firing **không nhất thiết tương ứng một-một**. Nên định nghĩa rõ:

- **Điều kiện enabled** của một nút là gì?
- Mỗi lần xử lý **tiêu thụ và phát bao nhiêu** đơn vị dữ liệu?
- Demand được tính theo **phần tử, batch hay kết quả hoàn tất**?
- Ai giữ **token chờ**, giới hạn sức chứa và thứ tự giao dữ liệu ra sao?

## 9. Tác dụng phụ, lỗi, hủy và cache

### Side effect có thể diễn ra ở thời điểm khác nhau

Xét nút `chargeCreditCard(order)`. Nếu eager, nó có thể chạy ngay khi dữ liệu đơn hàng hợp lệ; nếu lazy, nó có thể chỉ chạy khi kết quả được buộc đánh giá; nếu một biểu thức lazy được gọi hai lần mà không có cache, thao tác có thể xảy ra **hai lần**. Điều này khiến việc đặt side effect trong một biểu thức có thể tính lại trở nên nguy hiểm.

Một thiết kế an toàn hơn phải có **ranh giới thực thi tường minh** cho thao tác bên ngoài, quy tắc retry và tính idempotent phù hợp với nghiệp vụ. Memoization có thể hạn chế tính lại trong một instance, nhưng **không thay thế bảo đảm xử lý một lần** khi có crash, restart hoặc retry phân tán.

### Lỗi xuất hiện khi nào?

| Chiến lược | Thời điểm lỗi có thể xuất hiện | Cách quan sát |
| --- | --- | --- |
| Eager với future | Tác vụ có thể đã thất bại trước khi caller gọi `join()` | Future giữ trạng thái hoàn thành lỗi; `join()` có thể ném `CompletionException`. |
| Lazy với supplier | Khi supplier được gọi để đánh giá | Lỗi có thể được ném ngay trong `get()`. |
| Reactive Streams | Khi pipeline đang phát/biến đổi dữ liệu | Lỗi thường được báo qua `onError` của subscription liên quan. |

Không nên kết luận từ “chưa đọc kết quả” rằng “chưa có lỗi” hoặc “chưa có side effect”. Điều đó phụ thuộc chiến lược và API.

### Hủy không luôn đảo ngược công việc

Hủy một `Subscription` thông báo không cần tiếp tục nhận dữ liệu theo subscription đó; nó không mặc nhiên rollback side effect đã xảy ra. `CompletableFuture.cancel(...)` đánh dấu future bị hủy theo quy tắc API, nhưng **không bảo đảm dừng thread đang chạy**. Lazy có lợi nếu công việc chưa được khởi phát, nhưng khi phép tính đã chạy thì vẫn cần cơ chế hủy/tài nguyên cụ thể.

### Cache ảnh hưởng kết quả và độ tươi dữ liệu

Cache có thể lưu kết quả để consumer sau không phải tính lại, đặc biệt khi nhiều nhánh cần chung một đầu vào tốn kém. Nhưng việc cache kết quả tính từ dữ liệu thay đổi có thể trả về giá trị cũ. Nếu triển khai, cần xác định:

- cache **theo khóa nào** (`orderId`, phiên bản đầu vào, tham số truy vấn);
- **thời gian sống** hoặc điều kiện vô hiệu hóa cache;
- cache **giá trị lỗi** hay chỉ cache thành công;
- nếu nhiều consumer yêu cầu đồng thời thì **có gộp thành một phép tính** hay không;
- ai chịu trách nhiệm giải phóng dữ liệu/bộ đệm.

Trong đồ thị dataflow, **chia sẻ một nút logic** không tự đảm bảo kết quả được tính và lưu một lần cho mọi consumer; điều đó còn phụ thuộc model, chính sách cache và đời sống của graph.

## 10. Hướng dẫn chọn chiến lược

Không cần chọn chỉ **một** chiến lược cho cả hệ thống. Thực tế thường kết hợp các cách thực thi ở những đoạn đồ thị khác nhau.

| Bài toán | Cách tiếp cận thường hợp lý | Điều kiện để kết luận |
| --- | --- | --- |
| Nhận log liên tục, phát hiện lỗi sớm | Eager/event-driven cho các bước phát hiện | Cần điều tiết lưu lượng, giới hạn tài nguyên và xử lý lỗi. |
| Dashboard chỉ mở thỉnh thoảng, truy vấn tốn CPU | Lazy hoặc chạy theo nhu cầu | Chấp nhận thời gian chờ khi mở lần đầu; có cache nếu phù hợp. |
| Luồng dữ liệu nhiều phần tử, consumer chậm | Demand-driven có backpressure | Giao thức demand cần được tôn trọng xuyên suốt các stage quan trọng. |
| Chuẩn bị dữ liệu nền để giảm độ trễ khi gọi API | Eager hoặc precompute có cache | Chi phí precompute chấp nhận được; dữ liệu đủ mới. |
| Pipeline phân nhánh, người dùng chỉ chọn một nhánh | Lazy theo nhánh/cắt nhánh không cần | Không có side effect phụ thuộc nhánh bị bỏ qua; graph hỗ trợ tránh đánh giá. |
| Tính một kết quả độc lập có hai dependency bất đồng bộ | `CompletableFuture` với dependency rõ ràng | Kiểm soát executor, timeout, lỗi và cancellation. |

Khi thiết kế, trả lời các câu hỏi theo thứ tự: **kết quả nào thực sự cần**, **độ trễ mục tiêu**, **chi phí của nhánh không được dùng**, **nguồn có thể phát nhanh đến đâu**, **ai giới hạn bộ đệm**, **side effect có thể lặp lại hay không**. Các câu hỏi này thường đưa ra lựa chọn rõ hơn việc chỉ nhìn vào tên API.

## 11. Bài tập tự kiểm tra

**Bài 1 — Khởi phát tác vụ:** Đoạn mã sau có thực sự lazy không?

```java
CompletableFuture<Integer> future =
        CompletableFuture.supplyAsync(() -> expensiveCompute());
// ... sau một lúc ...
int result = future.join();
```

**Đáp án:** **Không phải lazy theo nghĩa hoãn khởi phát đến `join()`.** `supplyAsync` nộp tác vụ ngay khi gọi; `join()` chờ và lấy kết quả đã hoặc đang được tính. Nếu muốn hoãn khởi phát, có thể dùng `Supplier` để chỉ tạo/nộp future khi thực sự có yêu cầu.

**Bài 2 — Bỏ qua nhánh:** Đồ thị có `Validate → Subtotal`, `Validate → Shipping`, và cả hai đi vào `Total`. UI chỉ hỏi `Subtotal`. Trong một pipeline lazy, nhánh nào có thể không chạy?

**Đáp án:** Nhánh **`Shipping` và `Total`** có thể được bỏ qua vì chưa cần cho kết quả `Subtotal`. Điều này phụ thuộc việc các nhánh chưa bị kích hoạt độc lập và không có side effect bắt buộc.

**Bài 3 — Demand:** Consumer gọi `request(3)`. Publisher bắt buộc phải phát đúng ba item ngay lập tức hay không?

**Đáp án:** **Không.** Đây là thông báo nhu cầu nhận tối đa ba `onNext` theo demand chưa sử dụng. Publisher có thể chưa có item hoặc nguồn có thể kết thúc sớm. Nếu còn gửi item, publisher phải tuân thủ nhu cầu còn lại và các quy tắc tín hiệu của giao thức.

**Bài 4 — Cache:** Một `Supplier<Integer>` tính tạm tính, được dùng hai lần cho hai trường trên màn hình. Có chắc phép tính chỉ thực hiện một lần không?

**Đáp án:** **Không.** `Supplier.get()` có thể thực thi lại mỗi lần; phải dùng memoization hoặc chia sẻ một kết quả đã tính nếu muốn chỉ tính một lần. Khi cache, cần cân nhắc thời điểm làm mới và tính an toàn khi gọi đồng thời.

**Bài 5 — Backpressure:** Nguồn phát 200 item/giây, downstream xử lý 150 item/giây; pipeline dùng lazy khi khởi tạo. Có đủ cơ sở kết luận sẽ không quá tải hay không?

**Đáp án:** **Chưa đủ.** Lazy lúc xây dựng không bảo đảm điều tiết tốc độ sau khi pipeline được kích hoạt. Cần xem chính sách demand, sức chứa queue/buffer, khả năng giảm tốc nguồn và giới hạn concurrency.

## Ghi nhớ

- **Eager:** sẵn dữ liệu và điều kiện cho phép thì có thể chủ động chạy, kể cả chưa có người đọc kết quả.
- **Lazy:** mô tả phép tính trước, chỉ đánh giá khi kết quả cần được buộc tính; **lazy không tự đảm bảo memoization**.
- **Demand-driven:** consumer phát tín hiệu nhu cầu, hệ thống tính/giao dữ liệu để đáp ứng; với streaming, nhu cầu có thể tính theo số phần tử.
- **Push/pull, đồng bộ/bất đồng bộ và tuần tự/song song** là các khía cạnh khác nhau; không nên suy luận chúng chỉ từ chữ eager hay lazy.
- **Backpressure, cache, side effect, xử lý lỗi và hủy** cần hợp đồng tường minh. Chọn thời điểm kích hoạt đúng mới là một phần của thiết kế runtime dataflow đáng tin cậy.

Khi nhìn một đồ thị dataflow, hãy luôn hỏi **nút nào đã có dữ liệu**, **ai yêu cầu kết quả**, **ai quyết định chạy**, và **điều gì sẽ xảy ra nếu dữ liệu đến nhanh hơn khả năng xử lý**. Bốn câu hỏi ấy giúp phân tích ngữ nghĩa thực thi khi chuyển từ một pipeline đơn giản sang hệ thống `CompletableFuture`, Reactive Streams hoặc xử lý phân tán.
