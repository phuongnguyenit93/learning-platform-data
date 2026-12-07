# Cổng vào, cổng ra và hợp đồng kết nối trong đồ thị Dataflow

Trong lập trình **dataflow**, một tác vụ được kích hoạt khi dữ liệu mà nó cần đã sẵn sàng; các quan hệ phụ thuộc được biểu diễn bằng cạnh của đồ thị. Để hai tác vụ phối hợp đúng, chỉ vẽ một mũi tên từ tác vụ A sang tác vụ B là chưa đủ. Ta còn cần biết A xuất dữ liệu gì, B chấp nhận dữ liệu gì, khi nào B được chạy, một lần hay nhiều lần, và phải làm gì nếu dữ liệu đến quá nhanh hoặc có lỗi. Đó là vai trò của **cổng vào (input port)**, **cổng ra (output port)** và **hợp đồng kết nối (connection contract)**.

Bài học thuộc chương **Đồ thị dữ liệu** của module **DATAFLOW_PROGRAMMING**. Các khái niệm dưới đây áp dụng cho pipeline, ghép luồng, lập lịch theo phụ thuộc, xử lý phân tán; đồng thời được minh họa bằng `CompletableFuture` và Reactive Streams trong Java. Mỗi framework có cách hiện thực cổng khác nhau: cổng có thể là một đối tượng tường minh, một tham số hàm, một `Future`, hoặc một điểm đăng ký nhận sự kiện.

## 1. Đọc một đồ thị qua các cổng

Xét pipeline xử lý đơn hàng:

```mermaid
flowchart LR
    S["Nguồn đơn hàng"] -->|"raw: RawOrder"| V["Kiểm tra đơn"]
    V -->|"order: Order"| P["Tính tiền"]
    V -->|"order: Order"| R["Đánh giá rủi ro"]
    P -->|"total: Money"| J["Ghép kết quả"]
    R -->|"risk: RiskResult"| J
    J -->|"receipt: Receipt"| W["Lưu kết quả"]
```

Trong đồ thị này:

- **Node (nút)** là đơn vị xử lý, chẳng hạn `Tính tiền`. Nút thực hiện phép biến đổi hoặc tác vụ khi các điều kiện đầu vào của nó được đáp ứng.
- **Input port (cổng vào)** là vị trí mà nút nhận một loại dữ liệu đã quy định, chẳng hạn `total: Money` ở nút `Ghép kết quả`.
- **Output port (cổng ra)** là vị trí nút công bố dữ liệu đã tạo ra, chẳng hạn `risk: RiskResult` ở nút `Đánh giá rủi ro`.
- **Edge/channel (cạnh hoặc kênh)** kết nối một cổng ra với một cổng vào và vận chuyển giá trị, thông báo hoặc một luồng giá trị.
- **Token/event (phần tử dữ liệu)** là đơn vị đi qua kênh. Ở đồ thị xử lý một lần, một cạnh có thể mang một kết quả; ở đồ thị streaming, cùng cạnh có thể mang nhiều sự kiện theo thời gian.

Có thể mô tả cấu trúc bằng `G = (V, E)`, trong đó `V` là các nút và `E` là các kết nối có hướng. Khi cần thiết kế chính xác hơn, mỗi cạnh là một bộ `(nút_nguồn, cổng_ra, nút_đích, cổng_vào, hợp_đồng)`.

**Điểm cần phân biệt:** mũi tên chỉ nói dữ liệu có thể đi từ đâu đến đâu. Nó chưa tự bảo đảm hai đầu tương thích, chưa nói một nút phải chờ bao nhiêu cổng vào, và chưa quyết định cơ chế truyền dữ liệu. Những điều đó phải được quy định trong hợp đồng.

### Cổng không nhất thiết là đối tượng riêng trong mã nguồn

Trong một thư viện đồ thị, có thể khai báo `input<Order>` và `output<Receipt>` trực tiếp. Với lập trình hàm, đầu vào có thể là tham số `Order` và đầu ra là giá trị trả về `Receipt`. Với `CompletableFuture<Order>`, future đại diện cho một kết quả sẵn sàng trong tương lai. Với Reactive Streams, cổng ra có thể được biểu diễn bởi `Publisher<T>` và đầu nhận là `Subscriber<T>`. Ý nghĩa thiết kế của cổng giống nhau, nhưng tính năng thực thi khác nhau.

## 2. Hợp đồng kết nối cần quy định những gì?

Một hợp đồng hữu ích thường có nhiều lớp. Tên field dưới đây là **quy ước thiết kế minh họa**, không phải đặc tả YAML chung của mọi dataflow engine.

| Lớp hợp đồng | Câu hỏi phải trả lời | Ví dụ |
| --- | --- | --- |
| Hướng và danh tính | Cổng nào phát, cổng nào nhận? | `Price.total → Join.total` |
| Kiểu và cấu trúc | Giá trị có kiểu, đơn vị, schema nào? | `Money { amountInCents: long, currency: String }` |
| Số lượng và tính bắt buộc | Một giá trị, nhiều giá trị, tùy chọn hay yêu cầu đủ bộ? | `exactly-one`, `optional`, `stream` |
| Điều kiện sẵn sàng | Nút chạy lúc nào, ghép nhiều đầu vào ra sao? | Chờ cả `total` và `risk` của cùng đơn hàng |
| Thời gian và thứ tự | Giá trị đến theo thứ tự nào, theo thời điểm nào? | Theo `orderId`, trong cửa sổ 30 giây |
| Dung lượng và luồng điều tiết | Nếu bên nhận chậm, bên phát xử lý thế nào? | Yêu cầu từng phần tử, đệm tối đa 256 bản ghi |
| Kết thúc và lỗi | Hoàn tất, timeout, hủy, retry có ý nghĩa gì? | Lỗi `InvalidOrder`; timeout 5 giây |
| Trách nhiệm vận hành | Ai sở hữu dữ liệu, tác vụ có được lặp lại không? | Dữ liệu bất biến, ghi DB theo khóa idempotency |

Không phải pipeline nhỏ nào cũng cần ghi đủ tám lớp ra tệp cấu hình. Tuy nhiên, mỗi điểm mơ hồ trong bảng đều là nguồn phát sinh lỗi khi hệ thống tăng tải hoặc chuyển sang xử lý bất đồng bộ.

### Ví dụ khai báo hợp đồng

```yaml
# Ví dụ thiết kế (không phải cú pháp bắt buộc của framework)
node: JoinOrderResult
inputs:
  total:
    type: MoneyV1
    cardinality: exactly-one
    required: true
    nullable: false
  risk:
    type: RiskResultV1
    cardinality: exactly-one
    required: true
    nullable: false
join:
  strategy: all-required
  correlationKey: orderId
  timeout: 5s
outputs:
  receipt:
    type: ReceiptV1
    cardinality: exactly-one
failure:
  onTimeout: fail-order
  onInvalidInput: reject
```

`correlationKey: orderId` đặc biệt quan trọng khi mỗi cổng nhận nhiều đơn hàng đồng thời. Nếu chỉ lấy **kết quả tới trước** từ từng nhánh, ta có thể vô tình ghép tiền của đơn A với kết quả rủi ro của đơn B.

## 3. Cổng vào: dữ liệu nào đủ để nút chạy?

Một nút có thể có nhiều input port, và từng cổng có điều kiện khác nhau.

| Dạng cổng vào | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Bắt buộc, một lần | Cần đúng một giá trị hợp lệ trước khi tính | `order: Order` |
| Tùy chọn | Có thể thiếu; phải có giá trị mặc định hoặc nhánh xử lý thiếu | `coupon: Coupon?` |
| Nhiều giá trị / luồng | Có thể nhận nhiều thông báo theo thời gian | `sensorEvents: stream<SensorReading>` |
| Cổng điều khiển | Tín hiệu cho phép chạy hoặc hoàn tất, không nhất thiết chứa dữ liệu nghiệp vụ | `start`, `cancel`, `barrier` |

Một số runtime phân biệt rõ **data port** và **control port**; một số khác dùng cùng kiểu sự kiện cho cả hai. Khi thiết kế, cần nêu rõ tín hiệu điều khiển có buộc phải đến trước dữ liệu hay không.

Giả sử nút `JoinOrderResult` cần hai giá trị: `total` và `risk`. Với hợp đồng *all-required*, nó chỉ chạy sau khi cả hai cổng đều sẵn sàng cho **cùng** `orderId`:

```text
orderId = A42
  total(A42) -----------┐
                        ├──> Join(A42) ──> Receipt(A42)
  risk(A42) ------------┘

orderId = B51
  total(B51) -----------┐
  risk(B51) (chưa đến)  └──> Join(B51) chưa được kích hoạt
```

Nếu `risk(B51)` không bao giờ đến, runtime cần một chính sách cụ thể: timeout và báo lỗi, tiếp tục với giá trị mặc định, hoặc chờ vô hạn. Chờ vô hạn mà không quan sát sẽ làm tích tụ trạng thái treo.

### Các cách ghép đầu vào thường gặp

**`zip` / ghép cặp:** đợi một phần tử mới từ mỗi luồng rồi tạo một cặp. Dùng khi các phần tử có thứ tự tương ứng và không bị mất lệch. Nếu độ dài hai luồng khác nhau, cần biết điều kiện kết thúc và số phần tử bị bỏ dở.

**`combineLatest`:** khi mỗi luồng đã có ít nhất một phần tử, mỗi cập nhật ở một luồng tạo kết quả từ các giá trị *mới nhất*. Hữu ích cho dashboard hoặc tính toán trạng thái hiện tại; khác với ghép đúng một cặp theo khóa giao dịch.

**`merge`:** đưa các sự kiện từ nhiều nguồn vào một luồng chung khi chúng đến. Không mặc nhiên ghép từng sự kiện của nhánh A với sự kiện của nhánh B.

**`join` theo khóa/cửa sổ thời gian:** ghép bản ghi theo `orderId`, `deviceId` hoặc một khóa tương quan và quy định cách xử lý sự kiện đến trễ. Đây là lựa chọn điển hình cho luồng phân tán.

**Barrier / all-of:** với các kết quả xử lý một lần, chờ mọi tác vụ phụ thuộc hoàn tất rồi mới chạy bước tiếp theo.

Đây là những **quy tắc kích hoạt khác nhau**. Hai hệ thống cùng có hai mũi tên đi vào một nút vẫn có thể cho kết quả rất khác nhau nếu áp dụng quy tắc khác.

## 4. Cổng ra: phát gì, cho ai, bao nhiêu lần?

Output port là cam kết về sản phẩm của một nút. Nó cần trả lời:

1. Có phải mỗi lần nút chạy đều phát đúng một kết quả, có thể không phát, hay phát nhiều kết quả?
2. Nút phát giá trị hoàn chỉnh hay từng sự kiện theo thời gian?
3. Một kết quả có thể đi tới nhiều consumer không, và mỗi consumer có nhận **bản sao logic** không?
4. Nút phát tín hiệu hoàn tất hay lỗi như thế nào?

### Fan-out: một cổng ra, nhiều nhánh tiêu thụ

```mermaid
flowchart LR
    V["Validate"] -->|"Order"| P["Price"]
    V -->|"Order"| R["Risk"]
    V -->|"Order"| A["Audit"]
```

Một kết quả `Order` có thể kích hoạt đồng thời ba nhánh. Trong đồ thị xử lý một lần, ta thường muốn ba nhánh đều nhìn thấy **cùng nội dung** của đơn hàng. Nếu cùng tham chiếu tới một đối tượng Java *mutable* rồi từng nhánh sửa trường dữ liệu, kết quả sẽ phụ thuộc lịch thực thi. Giải pháp phổ biến là dùng dữ liệu bất biến (`record`, immutable collection), hoặc sao chép dữ liệu có kiểm soát.

Với luồng sự kiện, **broadcast/multicast** (mỗi subscriber nhận các sự kiện theo hợp đồng) và **load balancing** (mỗi sự kiện đi đến một worker trong nhóm) là hai hành vi khác nhau. Không được suy ra cách phân phối chỉ từ việc có nhiều đường nối ra.

### Fan-in: nhiều cổng ra hội tụ

Khi `Price.total` và `Risk.result` đi vào `Join`, hợp đồng phải quy định cả **sự tương thích dữ liệu** lẫn **cách ghép đúng đối tượng**. Trong thực tế, fan-in thường khó hơn fan-out vì cần quản lý trạng thái chờ, timeout, trễ, dữ liệu trùng và thứ tự đến.

## 5. Kiểm tra một kết nối có hợp lệ hay không

Giả sử cổng ra công bố `MoneyV1`, cổng vào yêu cầu `MoneyV1`. Ta vẫn chưa thể kết luận kết nối đúng nếu không xem các ràng buộc còn lại:

1. **Đúng chiều:** output của nguồn nối tới input của đích; không nối input với input.
2. **Tương thích kiểu và schema:** tên kiểu có thể giống nhưng đơn vị khác nhau. `amount = 1200` là 1.200 đồng hay 1.200 cent? `currency` có bắt buộc không?
3. **Null và trường thiếu:** cổng yêu cầu giá trị bắt buộc phải có chính sách với `null`, payload thiếu trường hoặc giá trị không hợp lệ.
4. **Tương thích số lượng:** kết quả một lần không tự động tương đương một luồng vô hạn; cần adapter nếu chuyển từ `Future<T>` sang `Publisher<T>` hoặc ngược lại.
5. **Quy tắc kích hoạt:** kết nối một đầu ra vào nút có hai đầu vào bắt buộc vẫn chưa đủ để nút chạy.
6. **Bảo đảm truyền nhận:** ở hệ phân tán, cần xác định mất bản tin, trùng bản tin, thứ tự và cơ chế khôi phục.
7. **Dung lượng:** bên nhận có đủ khả năng tiêu thụ, hoặc hệ thống có cơ chế điều tiết?

Ví dụ sai và cách sửa:

```text
Price.out: Money { amountInCents: long, currency: "VND" }
            │
            └──X──> Report.in: long  (mong đợi số tiền theo đơn vị VND)

Price.out ──> ConvertMoneyToVnd ──> Report.in
               (kiểm tra currency và chuyển đơn vị rõ ràng)
```

Không nên ép kiểu hoặc đổi tên trường âm thầm chỉ để kết nối đi qua bước kiểm tra. **Adapter** nên là nút có hợp đồng riêng, ghi rõ phép chuyển đổi, khả năng lỗi và việc có làm mất thông tin không.

### Kiểm tra tĩnh và kiểm tra lúc chạy

**Kiểm tra tĩnh** có thể phát hiện nối sai hướng, sai generic, thiếu cổng bắt buộc, đồ thị có vòng không được hỗ trợ, hoặc schema không tương thích ngay lúc dựng pipeline.

**Kiểm tra lúc chạy** vẫn cần cho dữ liệu lấy từ mạng hoặc người dùng: payload có thể thiếu trường, version chưa hỗ trợ, id không khớp, vượt giới hạn kích thước hoặc sai điều kiện nghiệp vụ. Kiểm tra tĩnh không chứng minh mọi giá trị thực tế đều hợp lệ.

Với schema có phiên bản, cần có chính sách thay đổi tương thích. Thêm một trường tùy chọn có default thường dễ xử lý hơn đổi đơn vị của trường đang tồn tại; thay đổi phá vỡ hợp đồng nên dùng adapter hoặc phiên bản mới như `MoneyV2`.

## 6. Hai kiểu vận hành của cổng: một kết quả và một dòng sự kiện

| Đặc trưng | Dataflow một lần (one-shot) | Dataflow dạng luồng (streaming) |
| --- | --- | --- |
| Dữ liệu qua một cổng | Thường một giá trị hoặc một kết quả hoàn tất | 0, 1 hoặc nhiều sự kiện theo thời gian |
| Sự sẵn sàng | Future hoàn thành, mọi phụ thuộc cần thiết đã có | Sự kiện đến, đủ bộ theo khóa/cửa sổ, hoặc trạng thái thay đổi |
| Hoàn tất | Future success/failure/cancel | Luồng có thể kết thúc hoặc chạy liên tục |
| Điều tiết | Giới hạn số tác vụ đang chạy, hàng đợi, executor | Demand, buffer, bounded queue, chính sách overflow |
| Công cụ Java minh họa | `CompletableFuture<T>` | `Flow.Publisher<T>`, `Flow.Subscriber<T>` |

Trong Java, `CompletableFuture<T>` hỗ trợ nhiều cách nối cổng mà không cần tự cài một lớp `Port`:

- `thenApply(f)`: biến đổi `T → R` sau khi có kết quả; dùng cho nút biến đổi đơn giản.
- `thenCompose(f)`: nối `T → CompletableFuture<R>` và làm phẳng future lồng nhau; dùng cho tác vụ bất đồng bộ tiếp theo.
- `thenCombine(other, f)`: ghép hai future khi **cả hai** hoàn thành thành công; tương đương một nút có hai input port bắt buộc.
- `allOf(...)`: barrier chờ nhiều future hoàn tất; kết quả là `CompletableFuture<Void>`, muốn lấy các giá trị phải đọc từng future.
- `exceptionally(...)`, `handle(...)`, `whenComplete(...)`: xử lý hoặc quan sát kết quả lỗi. Chúng có ý nghĩa khác nhau: `whenComplete` chỉ quan sát nếu callback không ném lỗi, còn `exceptionally` có thể cung cấp giá trị thay thế.

### Ví dụ Java 17: cổng và fan-in bằng `CompletableFuture`

Chương trình dưới đây xử lý một đơn hàng; hai nhánh `price` và `risk` phụ thuộc `validated` nhưng có thể chạy song song. `receipt` chỉ hình thành khi cả hai nhánh hoàn tất.

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public class OrderDataflow {
    record Order(String id, int quantity) {}
    record Receipt(long amountInCents, String risk) {}

    public static void main(String[] args) {
        ExecutorService pool = Executors.newFixedThreadPool(4);
        try {
            // Output port của nguồn: CompletableFuture<Order>
            CompletableFuture<Order> source = CompletableFuture.supplyAsync(
                () -> new Order("A42", 3), pool
            );

            // Input: Order; output: Order đã được kiểm tra.
            CompletableFuture<Order> validated = source.thenApply(order -> {
                if (order.quantity() <= 0) {
                    throw new IllegalArgumentException("Invalid quantity");
                }
                return order;
            });

            // Fan-out thành hai nhánh độc lập.
            CompletableFuture<Long> price = validated.thenApplyAsync(
                order -> order.quantity() * 1_500L, pool
            );
            CompletableFuture<String> risk = validated.thenApplyAsync(
                order -> order.quantity() > 10 ? "REVIEW" : "OK", pool
            );

            // Fan-in: chờ cả amount và risk trước khi tạo Receipt.
            CompletableFuture<Receipt> receipt =
                price.thenCombine(risk, Receipt::new);

            // Một nút I/O bất đồng bộ tiếp theo.
            CompletableFuture<String> stored = receipt.thenCompose(value ->
                CompletableFuture.supplyAsync(
                    () -> "Saved: " + value, pool
                )
            );

            System.out.println(stored.orTimeout(5, TimeUnit.SECONDS).join());
        } finally {
            pool.shutdown();
        }
    }
}
```

Kết quả mẫu:

```text
Saved: Receipt[amountInCents=4500, risk=OK]
```

**Hợp đồng đọc từ mã:** `source` và `validated` phát `Order`; `price` phát `Long` có ý nghĩa là số cent; `risk` phát `String`; `receipt` cần cả `Long` và `String`. Trong mã production, nên dùng kiểu `Money` và `RiskResult` chuyên biệt để tránh việc hai `String` hoặc hai `Long` khác nghĩa vô tình nối được với nhau.

Nếu kiểm tra đơn hàng ném exception, future `validated` hoàn tất lỗi và các nhánh phụ thuộc không chạy thành công; kết quả cuối cũng hoàn tất lỗi. `orTimeout` giới hạn thời gian chờ nhưng **không tự bảo đảm hủy tác vụ I/O đang chạy**. Với I/O thực, thiết kế thêm deadline, xử lý hủy và chính sách retry ở đúng ranh giới tác vụ.

Về thực thi, `thenApply` có thể chạy trên luồng hoàn tất future trước đó, còn `thenApplyAsync` với `pool` gửi tác vụ tới executor được chỉ định. Đồ thị mô tả phụ thuộc dữ liệu; khả năng song song thực tế còn chịu ảnh hưởng của executor, tài nguyên và chặn I/O.

## 7. Cổng luồng và backpressure theo Reactive Streams

Trong một pipeline liên tục, bên phát có thể nhanh hơn bên nhận. Nếu `producer` tạo 120 sự kiện/giây mà `consumer` chỉ xử lý được 80 sự kiện/giây, backlog tăng khoảng `(120 - 80) × 60 = 2.400` sự kiện sau một phút (giả sử tốc độ ổn định, không mất dữ liệu). Kết nối cần hợp đồng **backpressure** để tránh hàng đợi và bộ nhớ tăng vô hạn.

Reactive Streams định nghĩa bốn vai trò quen thuộc, được Java chuẩn hóa dưới namespace `java.util.concurrent.Flow`:

| Thành phần | Trách nhiệm trong hợp đồng |
| --- | --- |
| `Publisher<T>` | Công bố luồng phần tử kiểu `T`; phát theo mức yêu cầu của subscriber |
| `Subscriber<T>` | Nhận `onSubscribe`, `onNext`, `onError`, `onComplete` |
| `Subscription` | Cho subscriber gọi `request(n)` hoặc `cancel()` |
| `Processor<T, R>` | Vừa là subscriber của `T`, vừa là publisher của `R`; phù hợp biểu diễn nút biến đổi luồng |

Khi subscriber gọi `request(n)`, đó là thông báo rằng nó sẵn sàng nhận **tối đa n phần tử tiếp theo** theo demand hiện có; publisher không được phát `onNext` quá demand đã được yêu cầu. `request(1)` sau khi xử lý xong mỗi phần tử là ví dụ điều tiết bên nhận, nhưng không phải chiến lược tối ưu cho mọi tải. `onError` và `onComplete` là tín hiệu kết thúc; sau một trong hai tín hiệu ấy không còn `onNext` hợp lệ trên subscription đó.

### Ví dụ Java 17: subscriber yêu cầu từng phần tử

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Flow;
import java.util.concurrent.SubmissionPublisher;
import java.util.concurrent.TimeUnit;

public class FlowPorts {
    public static void main(String[] args) throws InterruptedException {
        CountDownLatch finished = new CountDownLatch(1);

        try (SubmissionPublisher<Integer> source =
                 new SubmissionPublisher<>()) {
            source.subscribe(new Flow.Subscriber<Integer>() {
                private Flow.Subscription subscription;

                @Override
                public void onSubscribe(Flow.Subscription s) {
                    subscription = s;
                    subscription.request(1); // Ban đầu nhận một phần tử.
                }

                @Override
                public void onNext(Integer value) {
                    System.out.println("Processed " + value);
                    subscription.request(1); // Hoàn tất rồi mới nhận tiếp.
                }

                @Override
                public void onError(Throwable error) {
                    error.printStackTrace();
                    finished.countDown();
                }

                @Override
                public void onComplete() {
                    finished.countDown();
                }
            });

            for (int number = 1; number <= 3; number++) {
                source.submit(number);
            }
        } // close() báo kết thúc sau các phần tử đã gửi.

        if (!finished.await(5, TimeUnit.SECONDS)) {
            throw new IllegalStateException("Subscriber did not finish");
        }
    }
}
```

Trong ví dụ, cổng ra có kiểu `Publisher<Integer>`, cổng nhận chấp nhận `Integer`, và cơ chế yêu cầu từng phần tử là một phần của hợp đồng vận hành. `SubmissionPublisher` có bộ đệm hữu hạn cho subscriber; `submit` có thể chờ khi bộ đệm đầy. Vì vậy, **demand không có nghĩa producer sẽ không bao giờ tạo ra dữ liệu cần đệm**. Với nguồn bất tận, cần quy định dung lượng, chiến lược khi đầy và vòng đời đóng/hủy một cách rõ ràng.

Ví dụ dùng Java `Flow` để làm rõ API cơ bản. Các toán tử như `zip`, `combineLatest`, `window`, `retry` hoặc `flatMap` không tự xuất hiện chỉ bằng việc dùng `Flow.Publisher`; thư viện như Project Reactor, RxJava hoặc một stream processing engine có thể cung cấp chúng với ngữ nghĩa riêng.

### Những lựa chọn khi bên nhận chậm

| Cách xử lý | Đổi lại điều gì? | Khi nào cân nhắc? |
| --- | --- | --- |
| Điều tiết theo demand | Nguồn có thể phải dừng/chờ | Nguồn có thể kiểm soát tốc độ |
| Bộ đệm có giới hạn | Thêm độ trễ và dùng bộ nhớ hữu hạn | Burst ngắn, có mức tải đỉnh dự đoán được |
| Bỏ phần tử cũ/mới | Mất dữ liệu theo chính sách rõ ràng | Telemetry/dashboard chấp nhận mất mẫu |
| Gộp hoặc giữ giá trị mới nhất | Mất các trạng thái trung gian | Cập nhật trạng thái giao diện |
| Tách nguồn bằng queue/broker | Tăng thành phần vận hành và trạng thái bền vững | Producer/consumer cần co giãn độc lập |

Không áp dụng chính sách bỏ dữ liệu cho giao dịch tài chính hoặc ghi nhận đơn hàng nếu hợp đồng nghiệp vụ yêu cầu xử lý đầy đủ. Khi cần bảo đảm giao hàng ở hệ phân tán, phải xác định rõ mức bảo đảm (`at-most-once`, `at-least-once` hoặc cơ chế xử lý đúng một lần trong phạm vi cụ thể), cách xác nhận và khả năng lặp lại an toàn.

## 8. Hợp đồng về thứ tự, thời gian và vòng phản hồi

Với dữ liệu chỉ chạy một lần, thường chỉ cần biết phụ thuộc nào hoàn thành trước khi nút kế tiếp chạy. Với stream, câu hỏi khó hơn:

- Sự kiện có giữ thứ tự **trong cùng một khóa** (`orderId`) hay không?
- Thời điểm nào được dùng để tính cửa sổ: **event time** trong bản ghi hay **processing time** khi hệ thống nhận được?
- Khi sự kiện đến muộn, có cập nhật kết quả cũ, bỏ qua, hay ghi một kết quả hiệu chỉnh?
- Khi nhiều nhánh kết hợp, trạng thái chờ được giữ bao lâu và dọn dẹp thế nào?

Ví dụ, số tiền và đánh giá rủi ro cùng có `orderId`, nhưng nhánh rủi ro trễ 40 giây. Nếu join dùng cửa sổ 30 giây, hệ thống có thể từ chối hoặc chuyển bản ghi sang luồng xử lý trễ. Đây là hệ quả của **hợp đồng thời gian**, không chỉ của schema.

### Đồ thị có chu trình

```mermaid
flowchart LR
    E["Nhận sự kiện"] --> U["Cập nhật trạng thái"]
    U --> O["Phát trạng thái mới"]
    O -->|"feedback"| U
```

Một vòng phản hồi có thể hợp lệ cho stateful processing hoặc tính toán lặp, nhưng phải định nghĩa **giá trị khởi tạo hoặc độ trễ** và điều kiện dừng/tiếp tục. Nếu một nút chỉ chạy khi có dữ liệu từ chính đầu ra của nó, mà không có token ban đầu hoặc một cơ chế kích hoạt khác, toàn bộ vòng có thể rơi vào trạng thái chờ vô hạn. Không phải mọi dataflow runtime đều cho phép chu trình; nhiều hệ thống chỉ chấp nhận DAG hoặc yêu cầu toán tử delay/feedback chuyên biệt.

## 9. Lỗi và hủy là một phần của hợp đồng

Giả sử `Price` tính thành công nhưng `Risk` gọi dịch vụ bên ngoài thất bại. `Join` phải làm gì với giá trị `total` đã có?

**Fail-fast:** làm lỗi nút ghép, chuyển lỗi cho downstream và giải phóng trạng thái chờ. Đây thường là cách đúng khi không thể phát hành đơn mà thiếu kết quả rủi ro.

**Fallback:** dùng một giá trị thay thế đã được nghiệp vụ chấp thuận, chẳng hạn `risk = REVIEW` để đưa sang kiểm duyệt thủ công. Fallback cần xuất hiện trong hợp đồng, không được âm thầm coi lỗi là `OK`.

**Retry:** có thể thử lại bước thất bại với backoff/giới hạn lần thử. Với thao tác có side effect (ghi database, thanh toán), cần **idempotency key** và cơ chế ngăn thực hiện trùng.

**Cancel:** khi khách hủy đơn, không chỉ dừng việc tạo đầu ra mới; còn phải xác định các subscription, future và tác vụ I/O đang chạy được giải phóng thế nào. Hủy một future trong Java không luôn có nghĩa tác vụ cấp thấp lập tức dừng.

**Timeout:** xác định thời hạn chờ cho join hoặc I/O. Timeout nên đưa ra lỗi có thể quan sát được, kèm khóa tương quan (`orderId`) để truy vết.

Một hợp đồng chỉ mô tả kiểu dữ liệu mà bỏ qua lỗi thường vẫn chạy tốt trong demo, nhưng khó vận hành khi gặp mạng chậm, worker chết, sự kiện đến muộn hoặc nguồn bị gián đoạn.

## 10. Thiết kế một kết nối có thể kiểm chứng

Khi thêm cạnh `Price.total → Join.total`, có thể đi theo trình tự sau:

1. **Xác định yêu cầu nghiệp vụ:** `Join` phải chờ kết quả nào, cho đơn hàng nào, trong bao lâu.
2. **Định nghĩa kiểu có ý nghĩa:** dùng `Money(amountInCents, currency)` thay cho `long` nếu có nguy cơ nhầm đơn vị; đánh dấu trường bắt buộc.
3. **Khai báo tính đa trị:** one-shot, stream, optional, hoặc một tập kết quả có kích thước xác định.
4. **Chọn quy tắc kết nối:** trực tiếp, broadcast, zip, merge, keyed join hay barrier.
5. **Chọn hành vi khi quá tải:** demand, bounded queue, giới hạn concurrency hoặc chính sách overflow.
6. **Chọn hành vi khi lỗi/kết thúc:** timeout, lỗi truyền xuống, retry, fallback, hủy, dọn trạng thái.
7. **Xác minh bằng trường hợp biên:** dữ liệu sai schema, thiếu nhánh, trùng khóa, đến đảo thứ tự, đến quá nhanh, producer đóng sớm.

Một bảng hợp đồng ngắn cho pipeline đơn hàng có thể như sau:

| Kết nối | Kiểu | Quy tắc nhận/kích hoạt | Khi lỗi hoặc thiếu |
| --- | --- | --- | --- |
| `Source.raw → Validate.raw` | `RawOrderV1` | Mỗi đơn hàng là một event | Bản ghi sai đưa vào kênh lỗi |
| `Validate.order → Price.order` | `OrderV1` | Một event hợp lệ cho mỗi đơn | Lỗi kiểm tra không chạy nhánh tiền |
| `Validate.order → Risk.order` | `OrderV1` | Fan-out, dữ liệu bất biến | Có timeout cho gọi dịch vụ rủi ro |
| `Price.total → Join.total` | `MoneyV1` | Join theo `orderId` | Chờ tới hạn rồi báo lỗi |
| `Risk.result → Join.risk` | `RiskResultV1` | Join theo `orderId` | Không được tự coi lỗi là `OK` |
| `Join.receipt → Store.receipt` | `ReceiptV1` | Một kết quả cho một đơn | Ghi idempotent theo `orderId` |

### Gợi ý quan sát khi chạy thực tế

Theo dõi số sự kiện vào/ra từng cổng, độ dài queue, số lượng bản ghi đang đợi join, thời gian chờ theo khóa, số timeout, số lần retry, và các trường hợp bị từ chối do sai schema. Gắn correlation ID để tìm được đường đi của một phần tử qua nhiều nhánh. Đây cũng là cách nhận diện một cổng chậm đang gây backpressure lên toàn pipeline.

## 11. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách phòng tránh |
| --- | --- | --- |
| Nối được cùng kiểu `long` nên cho rằng cùng ý nghĩa | Nhầm VND, cent, milliseconds hoặc bytes | Kiểu giá trị chuyên biệt và kiểm tra đơn vị |
| Mặc định fan-in lấy hai sự kiện đến gần nhau | Ghép sai đơn hàng khi các nhánh chạy không đồng tốc | Join theo khóa tương quan |
| Bỏ qua cổng đầu vào tùy chọn | Nút chờ mãi hoặc dùng `null` bất ngờ | Có default hoặc nhánh xử lý thiếu |
| Dùng đối tượng mutable chung cho fan-out | Race condition và kết quả phụ thuộc lịch chạy | Dữ liệu bất biến hoặc sao chép |
| Biến mọi lỗi thành giá trị thành công | Che giấu lỗi nghiệp vụ và tạo dữ liệu sai | Phân biệt `success`, `failure`, `cancel`, `timeout` |
| Đệm vô hạn khi consumer chậm | Tăng RAM, độ trễ, có thể sập tiến trình | Giới hạn buffer và điều tiết tốc độ |
| Dùng `thenApply` cho hàm trả `CompletableFuture` | Sinh future lồng nhau, khó ghép dependency | Dùng `thenCompose` |
| Cho vòng phản hồi không có dữ liệu ban đầu | Deadlock hoặc không nút nào kích hoạt | Delay/seed token và điều kiện dừng rõ ràng |

## 12. Tự luyện tập

**Bài 1 — Chỉ ra hợp đồng còn thiếu.** Một node `Shipping` có input `payment: Boolean` và `stock: Boolean`, hai nhánh trả kết quả bất đồng bộ. Có đủ thông tin để cho xuất hàng chưa?

*Gợi ý đáp án:* Chưa. Cần bảo đảm hai kết quả thuộc cùng `orderId`; nêu rõ `true/false` nghĩa gì, thời hạn chờ, điều gì xảy ra nếu một nhánh lỗi, và có cho phép chạy lại thao tác xuất hàng không. Nên dùng kiểu kết quả giàu ý nghĩa thay `Boolean` trần.

**Bài 2 — Chọn phép ghép.** Một màn hình theo dõi cần cập nhật tổng hợp bất cứ khi nào nhiệt độ hoặc độ ẩm đổi, sử dụng giá trị gần nhất của cả hai. Nên chọn `zip`, `merge` hay `combineLatest`?

*Gợi ý đáp án:* `combineLatest`, sau khi đã có ít nhất một giá trị từ mỗi luồng. `zip` chờ các cặp phần tử kế tiếp; `merge` chỉ trộn sự kiện mà không tự giữ giá trị mới nhất của cổng còn lại.

**Bài 3 — Đánh giá quá tải.** Publisher tạo 500 event/giây; consumer xử lý 350 event/giây. Nếu hệ thống không điều tiết và không bỏ mẫu, backlog tăng bao nhiêu sau 20 giây?

*Gợi ý đáp án:* `(500 − 350) × 20 = 3.000` event, giả sử tốc độ ổn định. Phải giảm tốc nguồn, tăng khả năng tiêu thụ hoặc cung cấp bộ đệm có hạn với cách xử lý khi đầy đã xác định.

**Bài 4 — Viết lại bằng `CompletableFuture`.** Có `CompletableFuture<User> user`, và hàm `CompletableFuture<Profile> fetchProfile(User user)`. Hãy khai báo một future của `Profile`.

```java
CompletableFuture<Profile> profile = user.thenCompose(this::fetchProfile);
```

`thenCompose` biểu diễn kết nối từ kết quả `User` tới tác vụ bất đồng bộ tiếp theo, rồi làm phẳng thành một `CompletableFuture<Profile>`.

## Ghi nhớ

**Cổng vào xác định điều kiện nhận dữ liệu; cổng ra xác định dữ liệu được công bố; hợp đồng kết nối xác định hai cổng phối hợp đúng cách.** Kiểu dữ liệu chỉ là một phần của hợp đồng. Đối với đồ thị có phân nhánh, ghép nhiều đầu vào hoặc chạy liên tục, cần thiết kế rõ quy tắc kích hoạt, khóa tương quan, hoàn tất, lỗi, thứ tự và backpressure. Khi các điều kiện đó được nêu rõ, đồ thị dataflow mới có thể được kiểm tra, tối ưu và vận hành đáng tin cậy.
