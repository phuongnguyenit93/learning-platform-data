# Đồ thị con, thành phần tái sử dụng và ranh giới chương trình

## 1. Vì sao cần chia một đồ thị dataflow thành nhiều phần?

Một chương trình **Dataflow Programming** biểu diễn công việc bằng **đồ thị**: nút là phép biến đổi hoặc tác vụ; cạnh biểu diễn việc một nút nhận dữ liệu hay phải chờ kết quả từ nút khác. Mỗi nút chạy khi các đầu vào cần thiết đã sẵn sàng. Với chương trình nhỏ, vài nút và cạnh có thể đủ dễ hiểu; nhưng một pipeline gồm hàng chục giai đoạn, nhiều nhánh xử lý và nhiều luồng đầu vào sẽ nhanh chóng trở nên khó bảo trì.

**Đồ thị con (subgraph)** là tập hợp các nút và cạnh nằm bên trong một đồ thị lớn hơn, có thể được đặt tên và bao bởi một giao diện. Khi được thiết kế như một **thành phần tái sử dụng (reusable component)**, đồ thị con nhận dữ liệu qua những cổng đầu vào đã định nghĩa, thực hiện logic bên trong, và đưa kết quả ra các cổng đầu ra. Ở mức khái niệm, ta có thể nhìn cả đồ thị con như **một nút ghép (composite node)** trong đồ thị cha.

Ví dụ: nhiều pipeline cùng cần các bước đọc đơn hàng, kiểm tra định dạng và chuẩn hóa mã sản phẩm. Ta có thể đóng gói ba bước đó thành một thành phần `NormalizeOrder`, dùng lại trong luồng xử lý trực tuyến và luồng chạy lại dữ liệu.

```mermaid
flowchart TB
    live["Luồng đơn hàng trực tuyến"] --> n1in
    replay["Luồng đơn hàng chạy lại"] --> n2in
    subgraph one["NormalizeOrder — phiên bản dùng trong luồng trực tuyến"]
        direction LR
        n1in["RawOrder"] --> p1["Parse"] --> v1["Validate"] --> m1["Normalize"] --> n1out["NormalizedOrder"]
    end
    subgraph two["NormalizeOrder — cùng định nghĩa được tái sử dụng"]
        direction LR
        n2in["RawOrder"] --> p2["Parse"] --> v2["Validate"] --> m2["Normalize"] --> n2out["NormalizedOrder"]
    end
    n1out --> fulfill["Xử lý đơn trực tuyến"]
    n2out --> warehouse["Nạp dữ liệu vào kho"]
```

Hai phần trên có **cùng định nghĩa logic**, nhưng là **hai lần sử dụng** thành phần với đầu vào, ngữ cảnh và trạng thái chạy có thể khác nhau. Không được tự động suy ra chúng chia sẻ cùng hàng đợi, cùng đối tượng xử lý, cùng bộ nhớ hay cùng trạng thái nội bộ.

Mục tiêu của việc phân rã đồ thị là làm rõ:

1. **Trách nhiệm:** phần nào nhận, kiểm tra, enrich, join hay tổng hợp dữ liệu.
2. **Phụ thuộc:** dữ liệu nào phải sẵn sàng trước khi một phần có thể tạo kết quả.
3. **Giao diện:** thành phần nhận gì, phát gì, lỗi được phản ánh ra sao.
4. **Khả năng tái sử dụng:** cùng một phép biến đổi có thể được ghép vào nhiều pipeline mà không nhân bản logic.
5. **Khả năng vận hành:** có thể cấu hình, đo lường và kiểm soát tốc độ xử lý ở các ranh giới hợp lý.

Điều quan trọng: **vẽ một khung bao quanh các nút không tự tạo ra một module có hợp đồng rõ ràng**. Khả năng tái sử dụng xuất hiện khi thiết kế cổng, kiểu dữ liệu, lỗi, trạng thái và phụ thuộc được xác định tường minh.

## 2. Ba khái niệm thường bị nhầm lẫn

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Đồ thị con (subgraph)** | Một phần của đồ thị gồm các nút và cạnh, có thể chứa nhiều nhánh hoặc nút hợp nhất. | `Parse → Validate → Normalize`. |
| **Thành phần tái sử dụng (reusable component)** | Một đồ thị con hoặc phép biến đổi được đóng gói bằng giao diện ổn định để dùng ở nhiều vị trí. | `normalizeOrder(RawOrder) → NormalizedOrder`. |
| **Ranh giới chương trình (program boundary)** | Điểm mà dữ liệu, quyền sở hữu, lỗi hoặc điều khiển đi từ một thành phần/hệ thực thi sang thành phần/hệ thực thi khác. | Cổng đầu vào của component, một queue giữa hai tiến trình, hoặc một API giữa hai dịch vụ. |

**Một ranh giới logic không nhất thiết là ranh giới tiến trình.** Hai đồ thị con có thể cùng nằm trong một JVM, được runtime lập lịch trên cùng executor. Ngược lại, một đồ thị con có thể trải trên nhiều máy. Tương tự, một nút nhìn như một phép biến đổi đơn có thể được engine triển khai thành nhiều task hoặc partition.

Hãy tách ba lớp khi thiết kế:

- **Đồ thị logic:** dữ liệu và các quan hệ phụ thuộc nào tạo ra kết quả.
- **Đồ thị thực thi:** task nào chạy trên thread, executor, worker hay máy nào; làm sao phân vùng và lập lịch.
- **Ranh giới triển khai:** API, hàng đợi, mạng, giao dịch, miền bảo mật và trách nhiệm triển khai nằm ở đâu.

Việc thay đổi cách triển khai hoặc vị trí chạy có thể giữ nguyên đồ thị logic, nhưng chỉ khi hợp đồng dữ liệu và ngữ nghĩa xử lý được bảo toàn.

## 3. Thiết kế hợp đồng của một đồ thị con

Ví dụ, ta muốn tạo thành phần `EnrichOrder` có một luồng đơn hàng đã được xác thực làm đầu vào và đơn hàng bổ sung thông tin giá, tồn kho làm đầu ra.

```mermaid
flowchart LR
    source["ValidatedOrder"] --> portIn(("input"))
    subgraph enrich["EnrichOrder"]
        direction LR
        portIn --> split["Tách nhánh"]
        split --> price["Lấy giá"]
        split --> stock["Lấy tồn kho"]
        price --> join["Hợp nhất"]
        stock --> join
        join --> portOut(("output"))
    end
    portOut --> sink["EnrichedOrder"]
```

Để thành phần này tái sử dụng an toàn, hợp đồng tối thiểu cần làm rõ các khía cạnh sau.

### 3.1. Cổng đầu vào và đầu ra

**Input port** mô tả điều kiện mà dữ liệu được chấp nhận: kiểu dữ liệu, khóa định danh, dữ liệu bắt buộc, cách xử lý giá trị thiếu và ai sở hữu dữ liệu đó. **Output port** mô tả kiểu kết quả, các trường bảo đảm có mặt và thời điểm kết quả được coi là hoàn tất.

Ví dụ một hợp đồng:

```text
EnrichOrder
  input : ValidatedOrder { orderId, sku, quantity }
  output: EnrichedOrder  { orderId, sku, quantity, unitPrice, available }

  precondition: quantity > 0, orderId != null, sku != null
  behavior: chỉ phát output khi đã có cả unitPrice và available
  error: phát thất bại nếu không tra cứu được dữ liệu bắt buộc
```

Việc có tên `EnrichOrder` hoặc mũi tên kết nối **không đủ** để đảm bảo schema tương thích. Cần xác định cách biểu diễn kiểu dữ liệu, đơn vị đo, version schema và chính sách tương thích khi thay đổi cấu trúc.

### 3.2. Số lượng đầu ra đối với mỗi đầu vào

Trong mô hình dữ liệu luồng, một thành phần có thể là:

| Biến đổi | Số đầu ra tương ứng với một đầu vào | Ví dụ |
| --- | --- | --- |
| **Map** | Thường 1 → 1 | Chuyển đơn giá từ cent sang đồng. |
| **Filter** | 1 → 0 hoặc 1 | Chỉ giữ sự kiện hợp lệ. |
| **Flat-map** | 1 → 0..N | Tách đơn hàng thành nhiều dòng sản phẩm. |
| **Aggregate/window** | N → 1 hoặc N → nhiều kết quả theo cửa sổ | Tổng hợp lượt truy cập theo phút. |
| **Join** | Phụ thuộc hai hay nhiều nguồn | Ghép đơn hàng với giao dịch thanh toán. |

Số lượng và thứ tự đầu ra ảnh hưởng mạnh đến logic phía sau: nếu một component âm thầm đổi từ `map` sang `filter`, một đồ thị cha đang đợi đúng một kết quả có thể bị treo hoặc cần chính sách kết thúc riêng.

### 3.3. Ngữ nghĩa chờ, hợp nhất và lỗi

**Có nhiều cách hợp nhất luồng**, dù sơ đồ đều vẽ hai mũi tên vào một nút:

- **Zip:** ghép phần tử theo từng cặp theo thứ tự phát từ hai nguồn; thường phải đợi cả hai phía.
- **Merge:** xen kẽ các phần tử đến từ nhiều nguồn; không đồng nghĩa ghép phần tử thuộc cùng thực thể.
- **Keyed join:** ghép theo khóa như `orderId`, thường cần state, cửa sổ thời gian hoặc chính sách khi một bên đến trễ.
- **Barrier/all-of:** đợi một tập kết quả hữu hạn hoàn tất rồi tiếp tục.

Tương tự, output khi **một nhánh lỗi** phải được thiết kế: toàn bộ component thất bại, bỏ qua phần tử, trả kết quả thiếu, phát sang **error port**, hay đưa vào **dead-letter queue**? Component nên nêu rõ **tác động lên các nhánh còn chạy**, cách timeout và retry; đừng chỉ ghi “có xử lý lỗi” ở mức chung chung.

### 3.4. Thứ tự, thời gian và trạng thái

Đối với stream liên tục, cần thêm các ràng buộc như:

- **Ordering:** giữ thứ tự toàn cục, theo partition/key, hay cho phép đảo thứ tự?
- **Time semantics:** cửa sổ theo *event time* hay *processing time*; xử lý sự kiện muộn, watermark, thời hạn giữ state?
- **State ownership:** state thuộc về từng lần gọi, từng partition hay được chia sẻ? State được khởi tạo và thu hồi khi nào?
- **Delivery semantics:** dữ liệu có thể được giao lại không; sink có chấp nhận trùng lặp không?
- **Rate/demand:** bên phát có tôn trọng tín hiệu backpressure và giới hạn bộ đệm không?

Với `CompletableFuture<T>`, thường chỉ có **một kết quả hoặc một lỗi** khi future hoàn tất. Với `Flow.Publisher<T>` hoặc Reactive Streams, có thể là **nhiều phần tử theo thời gian** với tín hiệu yêu cầu dữ liệu `request(n)`, hoàn tất hoặc lỗi. Vì vậy, hai kiểu giao diện này không thể thay thế trực tiếp cho nhau.

## 4. Ranh giới đồ thị là nơi phải kiểm soát điều gì?

### 4.1. Kiểu dữ liệu và tính hợp lệ

Kiểm tra đầu vào ở nơi nó đi vào thành phần, chuyển sang dạng dữ liệu nội bộ thống nhất và làm rõ **ai chịu trách nhiệm** cho dữ liệu không hợp lệ. Nếu thành phần dựa vào một biến toàn cục hoặc đọc lén cấu hình bên ngoài, đồ thị phụ thuộc nhìn trên sơ đồ sẽ bị thiếu một cạnh ẩn.

### 4.2. Side effect và tính nhất quán

Một phép biến đổi thuần, chẳng hạn `normalize(sku)`, thường dễ chạy lại. Một nút trừ tiền hay ghi database có **side effect**: retry sau timeout có thể lặp lại giao dịch dù lần trước đã ghi thành công. Khi thành phần có side effect, hợp đồng phải mô tả **idempotency**, giới hạn retry và những gì được ghi nhận trước/sau khi output được phát.

**Không được ngầm coi việc hoàn tất cả đồ thị con là một giao dịch nguyên tử.** Tính atomicity, isolation hay exactly-once end-to-end cần hỗ trợ từ datastore, engine và thiết kế của từng bước liên quan.

### 4.3. Backpressure và dung lượng đệm

Một đồ thị con có thể xử lý rất nhanh phần parse nhưng chậm ở nhánh ghi dữ liệu; nếu liên tục nhận đầu vào không giới hạn, hàng đợi phía trước nhánh chậm vẫn có thể tăng không kiểm soát.

Với một luồng ổn định, giả sử tốc độ vào `λ = 1.000` phần tử/giây và năng lực xử lý bền vững của thành phần `μ = 700` phần tử/giây. Nếu chưa có giới hạn hay cơ chế giảm tốc, sau 10 giây số phần tử tồn đọng tăng xấp xỉ:

```text
backlog tăng ≈ (λ − μ) × t = (1.000 − 700) × 10 = 3.000 phần tử
```

Khi ghép component, cần xác định **điều gì xảy ra khi output chậm hơn input**: tạm dừng nguồn, demand-based backpressure, bounded queue, broker lưu bền vững, sampling/drop có chủ đích hay mở rộng số partition. Không thể chỉ vì một đồ thị con dùng Reactive Streams mà mặc nhiên xem hàng đợi ở mọi ranh giới hệ thống là có giới hạn.

### 4.4. Fault isolation và phạm vi tài nguyên

Một thành phần có thể cần executor riêng, connection pool, quota hoặc giới hạn tác vụ đồng thời để tránh chiếm tài nguyên của nhánh khác. Trên đồ thị, ranh giới này cần được nêu bằng cấu hình hoặc tài liệu; bản thân nút ghép **không cách ly thread, bộ nhớ hay lỗi** theo mặc định.

Trong đồ thị phân tán, một ranh giới vật lý có thể bổ sung serialize/deserialize, gọi mạng, shuffle, checkpoint và phân phối state. Cần kiểm tra chi phí trước khi tách một subgraph nhỏ thành service riêng.

### 4.5. Quan sát và truy vết

Mỗi subgraph quan trọng nên có tên ổn định, metric theo thời gian xử lý, throughput, queue depth, tỷ lệ lỗi và retry. Trace cần có correlation ID đi từ input tới các nhánh trong subgraph và sang output. Khi chỉ đo ở cấp “đồ thị cha”, một nhánh chậm có thể bị che khuất và làm khó việc xác định **critical path**.

## 5. Ba kiểu ghép đồ thị con phổ biến

### 5.1. Ghép nối tiếp (sequential composition)

```text
RawEvent -> [ParseAndValidate] -> ValidatedEvent
                                  |
                                  v
                            [EnrichEvent] -> EnrichedEvent
```

Đầu ra của đồ thị con thứ nhất trở thành đầu vào của đồ thị con thứ hai. Phần ghép chỉ hợp lệ khi kiểu dữ liệu và ngữ nghĩa đầu ra thỏa mãn tiền điều kiện của phần sau. Pipeline chạy trên stream có thể xử lý **nhiều sự kiện** chồng lấp qua các giai đoạn, dù một sự kiện cụ thể vẫn phải theo quan hệ phụ thuộc.

### 5.2. Ghép song song và hợp nhất (fan-out/fan-in)

```mermaid
flowchart LR
    input["Order"] --> split["Fan-out"]
    split --> P["Subgraph: Pricing"]
    split --> I["Subgraph: Inventory"]
    P --> J["Join kết quả theo orderId"]
    I --> J
    J --> out["OrderDecision"]
```

Phù hợp khi hai nhánh xử lý độc lập. Điều kiện hợp nhất phải rõ: hai kết quả cùng thuộc `orderId` nào, chờ tối đa bao lâu và nếu thiếu một kết quả thì thực hiện việc gì. Đối với task hữu hạn, ta có thể dùng `CompletableFuture.thenCombine`; đối với stream nhiều phần tử, join theo khóa/cửa sổ và state là bài toán khác.

### 5.3. Ghép theo lựa chọn hoặc phát nhiều luồng (route/branch)

```text
ValidatedEvent
    |
    v
  [Router] -- type=payment --> [PaymentGraph]
    |
    +------ type=shipment --> [ShipmentGraph]
    |
    +------ unknown ------> [DeadLetterGraph]
```

Khác với fan-out, một router có thể chọn **một nhánh** hoặc nhiều nhánh theo điều kiện. Phải định nghĩa chính xác mức bao phủ của các điều kiện, xử lý trường hợp không khớp và việc một nhánh thất bại có ảnh hưởng các nhánh khác hay không.

## 6. Ví dụ Java: biến một tập phụ thuộc thành subgraph tái sử dụng

Giả sử hệ thống cần **tính báo giá** cho đơn hàng. Đồ thị con nhận một `Order`, tra giá và phí vận chuyển độc lập, tính giảm giá sau khi có tổng tiền hàng, rồi trả về một `Quote`. Chương trình bên ngoài có thể sử dụng subgraph này để hiển thị trực tiếp hoặc làm đầu vào cho workflow khác.

Đồ thị phụ thuộc:

```mermaid
flowchart LR
    input["Order"] --> subtotal["Tra đơn giá → Tổng tiền hàng"]
    input --> shipping["Tra phí vận chuyển"]
    subtotal --> discount["Tính giảm giá"]
    subtotal --> join["Tạo Quote"]
    shipping --> join
    discount --> join
    join --> output["Quote"]
```

Đây là một ví dụ **Java 17+**, chạy được bằng file `QuoteSubgraphDemo.java`. Các lệnh tra cứu chỉ giả lập dữ liệu; trong hệ thống thật, chúng có thể là client API/database có timeout, connection pool và quy tắc xử lý lỗi riêng.

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.Executor;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public class QuoteSubgraphDemo {
    record Order(String orderId, String sku, int quantity) {}
    record Parts(int subtotal, int shipping) {}
    record Quote(
            String orderId,
            int subtotal,
            int shipping,
            int discount,
            int total) {}

    // Nút lấy giá; chạy trên executor do bên ngoài cấp.
    static CompletableFuture<Integer> lookupPrice(String sku, Executor executor) {
        return CompletableFuture.supplyAsync(() -> switch (sku) {
            case "SKU-A" -> 120;
            case "SKU-B" -> 80;
            default -> throw new IllegalArgumentException("Unknown SKU: " + sku);
        }, executor);
    }

    static CompletableFuture<Integer> lookupShipping(Executor executor) {
        return CompletableFuture.supplyAsync(() -> 15, executor);
    }

    static CompletableFuture<Integer> calculateDiscount(
            int subtotal, Executor executor) {
        return CompletableFuture.supplyAsync(
                () -> subtotal >= 200 ? 20 : 0, executor);
    }

    // Subgraph có giao diện rõ: Order -> CompletionStage<Quote>.
    // Hàm được gọi lại mỗi lần cần tạo một lần thực thi độc lập.
    static CompletionStage<Quote> quoteSubgraph(Order order, Executor executor) {
        if (order == null || order.orderId() == null
                || order.sku() == null || order.quantity() <= 0) {
            return CompletableFuture.failedFuture(
                    new IllegalArgumentException("Invalid order"));
        }

        CompletionStage<Integer> subtotal =
                lookupPrice(order.sku(), executor)
                        .thenApply(price -> price * order.quantity());

        // Không phụ thuộc subtotal; có thể chạy đồng thời.
        CompletionStage<Integer> shipping = lookupShipping(executor);

        // Phụ thuộc subtotal; thenCompose nối stage bất đồng bộ.
        CompletionStage<Integer> discount = subtotal.thenCompose(
                amount -> calculateDiscount(amount, executor));

        CompletionStage<Parts> parts = subtotal.thenCombine(
                shipping, Parts::new);

        // Fan-in: chỉ hoàn tất sau khi có cả parts và discount.
        return parts.thenCombine(discount, (p, d) ->
                new Quote(
                        order.orderId(),
                        p.subtotal(),
                        p.shipping(),
                        d,
                        p.subtotal() + p.shipping() - d));
    }

    // Đồ thị cha ghép thêm bước trình bày, tái sử dụng quoteSubgraph.
    static CompletionStage<String> displayGraph(
            Order order, Executor executor) {
        return quoteSubgraph(order, executor).thenApply(
                quote -> quote.orderId() + ": total=" + quote.total());
    }

    public static void main(String[] args) throws Exception {
        ExecutorService pool = Executors.newFixedThreadPool(4);
        try {
            CompletionStage<Quote> first =
                    quoteSubgraph(new Order("O-1", "SKU-A", 2), pool);
            CompletionStage<String> second =
                    displayGraph(new Order("O-2", "SKU-B", 1), pool);

            // Chỉ chờ ở biên chương trình console, không block trong graph.
            System.out.println(first.toCompletableFuture()
                    .get(2, TimeUnit.SECONDS));
            System.out.println(second.toCompletableFuture()
                    .get(2, TimeUnit.SECONDS));
        } finally {
            pool.shutdown();
        }
    }
}
```

Kết quả dự kiến (thứ tự các trường của record như đã khai báo):

```text
Quote[orderId=O-1, subtotal=240, shipping=15, discount=20, total=235]
O-2: total=95
```

**Vì sao đây là một subgraph tái sử dụng?**

- Hàm `quoteSubgraph(Order, Executor)` có **giao diện đầu vào/đầu ra cụ thể**; logic phân nhánh bên trong được giấu khỏi caller.
- `displayGraph` chỉ cần phụ thuộc vào kết quả `Quote`, không cần biết cách tra giá, tính giảm giá hoặc hợp nhất dữ liệu.
- Cùng một hàm có thể được gọi nhiều lần cho các đơn khác nhau. Mỗi lần gọi tạo **các stage riêng**; executor được truyền vào giúp caller quản lý tài nguyên.
- `thenCompose` diễn tả tác vụ bất đồng bộ tiếp nối, còn `thenCombine` là một điểm hợp nhất. Không có `join()` giữa các bước nên không chặn thread ở giữa graph.

**Những giới hạn của ví dụ:** `CompletionStage` không tự cung cấp cơ chế backpressure cho stream nhiều phần tử, giao dịch phân tán, checkpoint hay hủy lan truyền đến mọi task con. `get(timeout)` tại biên chỉ giới hạn thời gian đợi của caller; tác vụ nền có thể tiếp tục chạy sau timeout. Với I/O thật phải bổ sung timeout ở client, bảo vệ quota và xử lý exception; nếu có side effect cần chiến lược idempotency. Ví dụ chỉ minh họa tổ chức đồ thị, không mô phỏng đầy đủ một hệ thống production.

## 7. Subgraph trong Reactive Streams và pipeline phân tán

Với luồng sự kiện liên tục, giao diện một thành phần thường ở dạng trừu tượng:

```text
normalize : Publisher<RawEvent> -> Publisher<NormalizedEvent>
enrich    : Publisher<NormalizedEvent> -> Publisher<EnrichedEvent>
aggregate : Publisher<EnrichedEvent> -> Publisher<Metric>
```

Đây là **ký hiệu hợp đồng logic**, không phải khai báo Java dùng được trực tiếp. Trong Java, một chuỗi Reactive Streams thực tế thường sử dụng `Processor`/operator của thư viện để quản lý subscription, hủy và truyền demand. Không nên tự động coi bất kỳ hàm nhận/trả `Publisher` nào cũng đã nối đúng yêu cầu `request(n)`.

Khi ghép hai thành phần `A -> B`, cần kiểm tra đường truyền nhu cầu:

```mermaid
flowchart LR
    src["Publisher nguồn"] -->|"onNext"| A["Subgraph A"]
    A -->|"onNext"| B["Subgraph B"]
    B -->|"onNext"| sink["Subscriber đích"]
    sink -. "request(n)" .-> B
    B -. "demand thích hợp" .-> A
    A -. "demand thích hợp" .-> src
```

Nếu B xử lý chậm, A cần **tôn trọng nhu cầu nhận dữ liệu**, đệm có giới hạn hoặc đưa tải sang tầng lưu bền vững tùy thiết kế. Khi có nhiều nhánh (`broadcast`), một subscriber chậm có thể ảnh hưởng toàn bộ fan-out nếu yêu cầu mọi nhánh cùng xác nhận; các thư viện cho phép nhiều chiến lược nên phải chọn rõ thay vì mặc định tất cả có hành vi giống nhau.

Ở quy mô phân tán, có thể triển khai:

```text
[Ingest & Validate] -- partition by deviceId --> [Window Aggregate]
                                                  |
                                                  v
                                            [Store Metrics]
```

Ranh giới giữa các đồ thị con có thể cần **shuffle theo khóa**, serialization, lưu state, checkpoint và recovery. Nếu `Window Aggregate` dùng trạng thái theo thiết bị, việc đổi số partition phải có cơ chế di chuyển state tương ứng. Đây là lý do **tái sử dụng logic của subgraph** không đồng nghĩa có thể sao chép nguyên cấu hình runtime từ một cụm sang cụm khác.

## 8. Phân rã đồ thị mà vẫn giữ đúng quan hệ phụ thuộc

### 8.1. Đồ thị con không được làm mất cạnh phụ thuộc

Giả sử A lấy thông tin khách hàng, B kiểm tra hạn mức tín dụng, C tạo quyết định giao hàng. Nếu C cần cả kết quả từ B và thông tin A, việc đóng gói A→B trong một subgraph không được vô tình bỏ qua yêu cầu A của C. Cần truyền các giá trị cần thiết ra output hoặc sắp xếp lại ranh giới hợp lý.

```text
Trước khi đóng gói:
  A (Khách hàng) ----> B (Hạn mức) ----> C (Quyết định)
       |                                  ^
       +----------------------------------+

Sau khi đóng gói:
  [CustomerAssessment: A -> B]
        output: { customer, creditResult }
                              |
                              v
                      C (Quyết định)
```

Nếu output chỉ có `creditResult` trong khi C vẫn cần `customer`, giao diện đang thiếu dữ liệu. Một cách khác là để C truy cập dữ liệu từ nguồn khác, nhưng như vậy phải ghi rõ phụ thuộc mới trong graph.

### 8.2. Phải xét phụ thuộc xuyên qua ranh giới

Tách graph thành những subgraph đều không có chu trình **chưa đủ** để suy ra toàn bộ graph không có chu trình: các cạnh giữa subgraph có thể tạo vòng `A -> B -> A`. Với DAG thuần, phải bảo đảm **đồ thị cấp cao sau khi rút gọn các subgraph cũng không có chu trình**. Trong dataflow có feedback chủ đích, runtime cần ngữ nghĩa vòng lặp: token/giá trị khởi tạo, trạng thái, delay và điều kiện kết thúc.

### 8.3. Không đánh mất khả năng song song hóa

Nếu gộp một loạt nút độc lập thành một composite node được thực thi **tuần tự bên trong**, tổng thời gian có thể tăng:

```text
Thiết kế A: [Lookup price 40 ms] ─┐
                                 ├─> [Join 5 ms]  ~ 65 ms
            [Lookup stock 60 ms] ─┘

Thiết kế B: [Lookup price 40 ms -> Lookup stock 60 ms -> Join 5 ms]
                                             ~ 105 ms
```

Các con số chỉ minh họa, bỏ qua overhead và tranh chấp tài nguyên. Một subgraph tốt nên **giữ nguyên các cạnh phụ thuộc thật** để scheduler có thể chạy các nhánh độc lập; việc ẩn chi tiết ở giao diện không bắt buộc phải làm mất song song hóa bên trong.

## 9. Nguyên tắc xác định ranh giới thành phần

Không có số nút cố định phù hợp cho mọi subgraph. Có thể dùng những câu hỏi sau để quyết định:

1. **Nó có một trách nhiệm dễ gọi tên không?** Ví dụ `ValidatePayment` hay `EnrichShipment` rõ hơn `ProcessEverything`.
2. **Đầu vào/đầu ra có ổn định không?** Một API cứ phải thêm tùy chọn của mọi luồng sử dụng sẽ khó tái dùng.
3. **Các nút bên trong có chia sẻ cùng chính sách xử lý lỗi và state không?** Các bước có yêu cầu giao dịch, retry hoặc độ tin cậy khác nhau có thể cần ranh giới riêng.
4. **Ranh giới có tạo overhead đáng kể không?** Đóng gói logic trong cùng tiến trình thường rẻ; đưa mỗi phép biến đổi nhỏ qua mạng thì không.
5. **Có thể test độc lập không?** Dữ liệu mẫu, ngoại lệ, input thiếu, timeout và thứ tự đến cần có kỳ vọng rõ.
6. **Có giúp quản trị phiên bản không?** Thành phần chung nên có hợp đồng đủ ổn định để nhiều caller cập nhật theo kế hoạch.

Một nguyên tắc hữu ích là **đóng gói theo năng lực nghiệp vụ hoặc phép biến đổi dữ liệu có ý nghĩa**, rồi chọn cách chạy (inline, executor, worker hoặc dịch vụ) bằng số liệu vận hành.

### Những lỗi thường gặp

| Lỗi thiết kế | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Subgraph sử dụng biến toàn cục hoặc database ẩn | Đồ thị phụ thuộc thiếu cạnh; khó test và retry. | Truyền input, dependency và cấu hình qua giao diện rõ ràng. |
| Một subgraph làm quá nhiều việc không liên quan | Khó tái sử dụng, khó cô lập lỗi. | Tách theo trách nhiệm và hợp đồng dữ liệu. |
| Chia thành các subgraph rất nhỏ rồi gọi qua mạng | Overhead serialize và scheduling vượt quá lợi ích. | Gộp các tác vụ nhỏ, cân nhắc locality/batching. |
| Giả định mọi nút có đúng một output | Filter, flat-map, join có thể làm lệch số phần tử. | Khai báo cardinality, completion và timeout. |
| Retry toàn bộ subgraph chứa side effect | Có thể ghi/thu tiền lặp. | Tách bước thuần, idempotency, giao dịch/compensation. |
| Dùng future kết hợp bằng `get()`/`join()` ở giữa pipeline | Chặn thread, giảm concurrency hoặc gây deadlock khi pool nhỏ. | Dùng `thenCompose`, `thenCombine` và xử lý bất đồng bộ. |
| Không truyền backpressure qua ranh giới stream | Buffer tăng, độ trễ kéo dài và có nguy cơ hết bộ nhớ. | Demand, bounded queue, quota và chính sách overflow. |
| Không theo dõi dữ liệu theo correlation ID | Khó tìm nhánh gây lỗi hoặc chậm. | Instrument input/output, trace, metric từng subgraph. |

## 10. Bài thực hành: thiết kế một pipeline dữ liệu tái sử dụng

**Bối cảnh.** Ứng dụng nhận sự kiện giao hàng từ API và từ kho dữ liệu chạy lại. Cả hai nguồn đều có `trackingId`, `deviceId`, `eventTime` và vị trí, nhưng định dạng trường có thể khác nhau. Sau chuẩn hóa, hệ thống cần phát cảnh báo bất thường và lưu lịch sử hành trình.

**Yêu cầu thiết kế:**

1. Xác định một subgraph `NormalizeTrackingEvent` dùng chung cho cả hai nguồn. Viết rõ input, output, trường bắt buộc và error port.
2. Vẽ đồ thị cha có **hai nhánh song song**: phát hiện bất thường và lưu lịch sử. Chỉ rõ đâu là fan-out, đâu là điểm cần đợi cả hai nhánh (nếu có).
3. Chọn cách xử lý `eventTime` đến trễ 2 phút; nếu một sự kiện trùng `trackingId + eventTime` thì thành phần nào chịu trách nhiệm khử trùng lặp?
4. Giả sử hệ thống nhận 2.000 sự kiện/giây nhưng nhánh lưu lịch sử chỉ ghi bền vững 1.500 sự kiện/giây, sau 20 giây backlog tăng bao nhiêu nếu không backpressure? Đề xuất cách kiểm soát dung lượng.
5. Nêu phạm vi retry an toàn, cách trace từng sự kiện và cách thử lại subgraph với dữ liệu lỗi.

**Gợi ý đáp án kiến trúc:**

```mermaid
flowchart TB
    online["API input"] --> convert1["Adapter API"]
    replay["Replay input"] --> convert2["Adapter replay"]
    convert1 --> merge["Merge hai nguồn sự kiện"]
    convert2 --> merge
    merge --> normal["NormalizeTrackingEvent"]
    normal --> dedup["Deduplicate theo khóa"]
    dedup --> alert["DetectAnomaly"]
    dedup --> store["PersistHistory"]
    normal -. "Invalid schema" .-> err["Error / Dead-letter"]
```

Đặt hai adapter ở ranh giới nguồn để đổi định dạng về một contract chung; **Merge** hợp nhất các sự kiện đến từ hai nguồn mà không đợi chúng ghép thành từng cặp. `NormalizeTrackingEvent` tập trung vào chuẩn hóa và xác thực, còn `Deduplicate` là bước có state, cần quy định thời hạn lưu khóa. Với 2.000 − 1.500 = 500 sự kiện/giây chênh lệch, backlog tăng khoảng **10.000 sự kiện** sau 20 giây, giả sử tốc độ không đổi và không có biện pháp giảm tải. Nhánh cảnh báo và nhánh ghi lịch sử cần chính sách lỗi riêng; nếu yêu cầu xác nhận chỉ khi cả hai đã hoàn thành, phải thêm điểm barrier/ack được định nghĩa tường minh.

## 11. Ghi nhớ

Một **đồ thị con** giúp chia nhỏ cấu trúc phụ thuộc; một **thành phần tái sử dụng** cần thêm hợp đồng đầu vào, đầu ra và ngữ nghĩa chạy ổn định; một **ranh giới chương trình** xác định nơi dữ liệu, lỗi, trạng thái và quyền sở hữu tài nguyên được chuyển giao. Thiết kế tốt cho phép ghép pipeline, mở rộng và quan sát dễ hơn mà vẫn giữ **đúng quan hệ phụ thuộc, khả năng song song hóa, backpressure và tính đúng đắn khi có lỗi**.
