# Quyền sở hữu dữ liệu và sử dụng đối tượng bất biến trong Dataflow

## 1. Vì sao quyền sở hữu dữ liệu là một phần của hợp đồng?

Trong **Dataflow Programming**, tác vụ được biểu diễn bằng những nút xử lý và dữ liệu di chuyển theo các cạnh của đồ thị. Một nút có thể chỉ chạy khi những đầu vào cần thiết đã sẵn sàng; các nhánh độc lập có thể chạy đồng thời hoặc trên nhiều worker. Vì vậy, cùng một giá trị đầu vào thường được đưa đến nhiều nút khác nhau, ví dụ một sự kiện đơn hàng được chuyển cho cả nhánh tính giá, kiểm tra tồn kho và phát hiện gian lận.

Nếu dữ liệu đó là **một đối tượng có thể thay đổi (mutable object)** và các nhánh cùng giữ tham chiếu đến đối tượng, sự thay đổi ở một nhánh có thể âm thầm ảnh hưởng các nhánh khác. Quan hệ phụ thuộc thực sự giữa các nút khi đó **không còn được thể hiện đầy đủ trên đồ thị**: một phép ghi ẩn vào bộ nhớ dùng chung có thể quyết định kết quả của nút khác.

Vì vậy, một **hợp đồng dữ liệu (data contract)** cần mô tả không chỉ kiểu dữ liệu và ý nghĩa các trường, mà còn cả:

- **Ai sở hữu dữ liệu**: thành phần nào chịu trách nhiệm tạo, quản lý và kết thúc vòng đời của dữ liệu?
- **Ai được đọc, ai được sửa**: sau khi phát giá trị qua cạnh, bên phát còn được thay đổi nó không?
- **Dữ liệu có phải snapshot**: bên nhận nhìn thấy giá trị tại thời điểm phát hay có thể thấy các lần chỉnh sửa về sau?
- **Chia sẻ bằng cách nào**: truyền tham chiếu, sao chép, chuyển quyền sở hữu hay serialize sang tiến trình khác?
- **Phạm vi hiệu lực**: giá trị còn dùng được đến lúc nào, có thể lưu lại sau khi callback kết thúc không?

Một quy tắc khởi đầu dễ kiểm chứng cho pipeline bất đồng bộ là: **mỗi thông điệp đã được phát ra được xem như một giá trị bất biến; nếu cần thay đổi, hãy tạo thông điệp mới**. Quy tắc này giúp tăng khả năng đọc hiểu đồ thị, kiểm thử từng nút và chạy đồng thời an toàn hơn. Tuy nhiên, những actor quản lý trạng thái vẫn có thể sử dụng bộ nhớ mutable nội bộ dưới quyền sở hữu được kiểm soát.

> Trong bài này, “quyền sở hữu” là **hợp đồng về trách nhiệm và quyền truy cập dữ liệu**. Java không tự áp đặt một hệ thống ownership kiểu Rust: các ví dụ Java dùng thiết kế API, dữ liệu bất biến và quy ước truy cập để thực hiện hợp đồng đó.

## 2. Vấn đề xuất hiện khi hai nhánh dùng chung đối tượng mutable

Giả sử một nút đọc đơn hàng phát cùng tham chiếu `OrderMutable` tới hai nhánh. Nhánh tính giá có thể chuẩn hóa số lượng; nhánh tồn kho muốn kiểm tra số lượng ban đầu.

```mermaid
flowchart LR
    source["Nguồn: OrderMutable"] --> fan["Fan-out cùng tham chiếu"]
    fan --> price["Nhánh A: tính giá và sửa quantity"]
    fan --> inventory["Nhánh B: kiểm tra tồn kho"]
    price --> join["Hợp nhất"]
    inventory --> join
    join --> output["Quyết định"]
```

Nếu A và B chạy trên các thread khác nhau, B có thể đọc dữ liệu trước, trong hoặc sau khi A sửa. Lịch thực thi lúc này trở thành một phụ thuộc **ẩn**, dù sơ đồ cho thấy hai nhánh độc lập.

Ví dụ Java rút gọn:

```java
final class MutableOrder {
    String id;
    int quantity;

    MutableOrder(String id, int quantity) {
        this.id = id;
        this.quantity = quantity;
    }
}

MutableOrder shared = new MutableOrder("O-1", 3);

// Hai nhánh có thể chạy đồng thời; đây là mẫu KHÔNG AN TOÀN.
// Giả sử nhánh A áp hạn mức 1 đơn vị và sửa trực tiếp payload.
CompletableFuture<Void> normalize = CompletableFuture.runAsync(() -> {
    shared.quantity = Math.min(shared.quantity, 1);
});
CompletableFuture<Boolean> checkStock =
        CompletableFuture.supplyAsync(() -> shared.quantity <= 2);
```

Đoạn minh họa giả định các lệnh import/biến hỗ trợ đã có. Vấn đề là việc đọc và ghi `shared.quantity` không được phối hợp bằng cơ chế đồng bộ; đây là **data race** và kết quả có thể không ổn định. Ngay cả khi thay bằng khóa để tránh data race, logic vẫn bị **ghép chặt qua state dùng chung**: thay đổi ở nhánh A có thể làm B xử lý trên phiên bản dữ liệu khác với ý định ban đầu.

Nếu A đổi lượng từ 3 thành 1 bằng một quy tắc chuẩn hóa thực tế, B có thể đưa ra quyết định khác tùy thứ tự thực thi. Các lỗi thường gặp gồm:

1. **Race condition:** các nhánh ghi/đọc cùng trạng thái mà thiếu phối hợp.
2. **Aliasing:** nhiều biến trỏ đến một đối tượng; sửa qua biến này làm thay đổi giá trị quan sát qua biến khác.
3. **Temporal coupling:** kết quả phụ thuộc thời điểm một nhánh đọc dữ liệu.
4. **Retry không lặp lại được:** cùng một sự kiện bị xử lý lại sau khi payload đã bị sửa, cho kết quả khác.
5. **Snapshot thiếu nhất quán:** một nhánh đọc một phần dữ liệu trước khi cập nhật và một phần sau cập nhật.

Các rủi ro trên có thể xuất hiện ngay trong **một JVM**, chưa cần đến xử lý phân tán.

### Thiết kế lại đồ thị với thông điệp bất biến

```mermaid
flowchart LR
    source["Nguồn: OrderSnapshot"] --> fan["Fan-out giá trị bất biến"]
    fan --> price["Nhánh A: PriceResult"]
    fan --> inventory["Nhánh B: StockResult"]
    price --> join["Join theo orderId"]
    inventory --> join
    join --> output["OrderDecision mới"]
```

Cả hai nhánh đọc cùng `OrderSnapshot` và tạo **giá trị đầu ra mới**. Nhánh A không sửa `OrderSnapshot` để giao tiếp với B; bước hợp nhất nhận hai kết quả qua những cạnh phụ thuộc tường minh.

## 3. Bốn cách tổ chức ownership trong pipeline

| Cách tổ chức | Hợp đồng chính | Phù hợp khi | Rủi ro cần kiểm soát |
| --- | --- | --- | --- |
| **Giá trị bất biến dùng chung** | Các nhánh có thể đọc cùng giá trị, không ai được sửa. | Fan-out, cache kết quả, tính toán song song. | Trường lồng nhau có thật sự bất biến không? |
| **Một chủ sở hữu mutable** | Chỉ một actor/thành phần được sửa state; bên ngoài trao đổi qua message. | Bộ đếm, bảng trạng thái, xử lý theo khóa. | Đường đi của thông điệp, thứ tự xử lý, vòng đời state. |
| **Chuyển quyền sở hữu (ownership transfer)** | Bên gửi ngừng đọc/ghi sau khi trao dữ liệu cho bên nhận. | Buffer lớn, truyền chunk theo pipeline với mục tiêu giảm copy. | Java không chặn được bên gửi vô tình giữ alias. |
| **Sao chép tại ranh giới** | Bên nhận có bản sao độc lập có thể sửa riêng. | Thành phần bên thứ ba, API mutable, tương thích ngược. | Copy nông không đủ; copy sâu có thể tốn CPU/bộ nhớ. |

Trong cùng một chương trình có thể kết hợp các cách trên. Ví dụ, nguồn tạo **snapshot bất biến**, nhiều nhánh đọc snapshot, một actor duy nhất giữ state theo `customerId` để tổng hợp, còn bộ mã hóa mạng chuyển một buffer có quyền sở hữu rõ ràng cho tầng vận chuyển.

Điều cần tránh là để mỗi thành phần tự suy đoán ý nghĩa của việc “được nhận một tham chiếu”. Một method nhận `List<Event>` không cho caller biết method sẽ chỉ đọc, chỉnh sửa trực tiếp, giữ tham chiếu để dùng về sau, hay copy trước khi xử lý. Hợp đồng API phải làm rõ một trong các hành vi đó.

## 4. Bất biến nông, bất biến sâu và phòng vệ trước alias

### 4.1. `final` không làm đối tượng trở thành bất biến

Trong Java, `final` ngăn **gán lại biến hoặc trường tham chiếu**, nhưng không ngăn sửa nội dung của đối tượng được tham chiếu.

```java
final List<String> events = new ArrayList<>();
events.add("order-created"); // Hợp lệ: danh sách vẫn mutable.
```

Tương tự, `record` giúp các trường của record là `private final` và cung cấp API dữ liệu ngắn gọn; tuy vậy, nó **không tự tạo deep immutability** cho mọi đối tượng lồng bên trong.

```java
record Batch(List<String> items) {}

List<String> original = new ArrayList<>(List.of("A"));
Batch batch = new Batch(original);
original.add("B");

System.out.println(batch.items()); // [A, B]: record vẫn thấy thay đổi.
```

Trong đoạn này, trường tham chiếu `items` của record không đổi, nhưng danh sách mà nó tham chiếu bị sửa từ bên ngoài.

### 4.2. Defensive copy ngay khi nhận dữ liệu

Với các phần tử `String` bất biến, có thể dùng `List.copyOf` để tạo một snapshot không thể sửa qua API danh sách:

```java
import java.util.List;
import java.util.Objects;

record ImmutableBatch(List<String> items) {
    ImmutableBatch {
        Objects.requireNonNull(items, "items");
        items = List.copyOf(items);
    }
}
```

`List.copyOf` trả về một danh sách không hỗ trợ thay đổi cấu trúc, bảo đảm bản danh sách không bị ảnh hưởng bởi các thay đổi cấu trúc trên danh sách đầu vào. Nó **không copy sâu từng phần tử**; nếu phần tử là một đối tượng mutable như `byte[]` hoặc `MutableEvent`, những phần tử đó vẫn có thể bị sửa qua alias.

**Các quy tắc thực hành:**

- Chọn các trường nguyên thủy hoặc kiểu bất biến như `String`, `LocalDateTime` (nếu ý nghĩa timezone được xác định), `BigDecimal`.
- Với collection, tạo snapshot bằng `List.copyOf`, `Set.copyOf` hoặc `Map.copyOf`; các phương thức này là **copy nông theo phần tử/giá trị**.
- Với `byte[]` hoặc mảng khác, clone ở **đầu vào** và khi **trả ra ngoài** nếu muốn đảm bảo người dùng API không chỉnh sửa phần tử nội bộ.
- Không công khai một `StringBuilder`, `Date` mutable hoặc một collection có thể sửa như một phần của value object.
- Đối với cây đối tượng lồng nhau, xác định rõ mức **deep immutability** mà hợp đồng cần; nếu cần, copy đệ quy hoặc chuyển sang các value object bất biến.

Ví dụ bảo vệ mảng hai chiều ở biên:

```java
final class BytePayload {
    private final byte[] bytes;

    BytePayload(byte[] input) {
        this.bytes = input.clone(); // Snapshot đầu vào.
    }

    byte[] bytes() {
        return bytes.clone(); // Không để lộ mảng nội bộ.
    }
}
```

Đổi lại, cách copy này tốn bộ nhớ và CPU tương ứng với kích thước mảng. Với frame lớn, nên cân nhắc ownership transfer hoặc vùng đệm chỉ đọc có vòng đời rõ ràng thay vì copy mù quáng.

### 4.3. Bất biến của payload khác với an toàn luồng của toàn pipeline

Payload bất biến loại bỏ **một lớp lỗi do các nhánh sửa cùng dữ liệu**. Nó không tự làm mọi thành phần thread-safe. Một actor vẫn có thể chứa một `HashMap` mutable, một cache không được đồng bộ, hay một client không an toàn khi gọi đồng thời. Thứ tự bản ghi, transaction, retry, hàng đợi và side effect vẫn cần thiết kế riêng.

## 5. Hợp đồng dữ liệu tại các nút và cạnh

Hợp đồng cho một cạnh fan-out nên ghi đủ những yếu tố sau:

| Thuộc tính | Ví dụ giao kèo | Vì sao cần? |
| --- | --- | --- |
| **Schema** | `OrderSnapshot {orderId, lines, currency}` | Hai nhánh hiểu thống nhất cấu trúc. |
| **Tính hợp lệ** | `orderId` không rỗng, `quantity > 0` | Tránh xử lý trạng thái dữ liệu không hợp lệ. |
| **Mutability** | Payload là snapshot, mọi trường lồng đều bất biến | Tránh sửa qua alias sau fan-out. |
| **Ownership/lifetime** | Producer không sửa/thu hồi buffer khi consumer còn đọc | Không tạo dữ liệu “hết hạn” giữa chừng. |
| **Cardinality** | 1 sự kiện vào tạo 1 hoặc 0 kết quả tùy actor | Phía sau biết điều kiện chờ/kết thúc. |
| **Ordering** | Giữ thứ tự theo `orderId` hoặc cho phép đổi thứ tự | Ảnh hưởng tính đúng của stateful consumer. |
| **Error semantics** | Lỗi validation xuất error port, lỗi mạng trả stage thất bại | Không làm rơi dữ liệu im lặng. |
| **Versioning** | `schemaVersion=2`, quy tắc tương thích | Cho phép cập nhật các actor độc lập. |

Với stream chạy liên tục còn cần yêu cầu về `eventTime`, độ trễ cho phép, **backpressure**, cơ chế giao lại và trạng thái hoàn tất. Riêng hợp đồng ownership nên được kiểm thử tại mỗi **ranh giới có thể giữ lại tham chiếu**: gọi API bất đồng bộ, đưa vào queue, phát sang nhiều subscriber, lưu cache hoặc chuyển cho một thư viện khác.

## 6. Ví dụ Java 17: fan-out/fan-in với giá trị bất biến

Ta xây dựng một phần chương trình theo đồ thị:

```mermaid
flowchart LR
    input["Order immutable"] --> price["calculatePrice"]
    input --> stock["checkStock"]
    price --> combine["thenCombine"]
    stock --> combine
    combine --> result["OrderDecision immutable"]
```

Yêu cầu:

1. `Order` chứa một danh sách `LineItem` bất biến. Sau khi tạo `Order`, caller sửa danh sách ban đầu cũng không làm thay đổi dữ liệu được xử lý.
2. Hai nhánh tính giá và kiểm tra tồn kho hoạt động độc lập; không ghi vào `Order` hay biến dùng chung.
3. Nút hợp nhất chỉ chạy sau khi cả hai nhánh hoàn tất.
4. Mỗi lần gọi tạo các stage của riêng nó; kết quả là một value object mới.

Ví dụ tự chứa, có thể lưu thành `ImmutableDataflowDemo.java` và biên dịch bằng **Java 17+**:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public class ImmutableDataflowDemo {
    record LineItem(String sku, int quantity) {
        LineItem {
            Objects.requireNonNull(sku, "sku");
            if (sku.isBlank() || quantity <= 0) {
                throw new IllegalArgumentException("Invalid line item");
            }
        }
    }

    record Order(String orderId, List<LineItem> items) {
        Order {
            Objects.requireNonNull(orderId, "orderId");
            Objects.requireNonNull(items, "items");
            if (orderId.isBlank() || items.isEmpty()) {
                throw new IllegalArgumentException("Invalid order");
            }
            // Mỗi LineItem cũng bất biến nên snapshot này đủ
            // để tránh sửa payload của đồ thị qua các alias bên ngoài.
            items = List.copyOf(items);
        }
    }

    record PriceResult(String orderId, long subtotalCents) {}
    record StockResult(String orderId, boolean available) {}
    record OrderDecision(
            String orderId, long subtotalCents, boolean available) {}

    private static long unitPriceCents(String sku) {
        return switch (sku) {
            case "SKU-A" -> 400L;
            case "SKU-B" -> 250L;
            default -> throw new IllegalArgumentException("Unknown SKU: " + sku);
        };
    }

    // Pure calculation: đọc Order, trả kết quả mới, không sửa input.
    private static PriceResult calculatePrice(Order order) {
        long subtotal = 0;
        for (LineItem item : order.items()) {
            long line = Math.multiplyExact(
                    unitPriceCents(item.sku()), item.quantity());
            subtotal = Math.addExact(subtotal, line);
        }
        return new PriceResult(order.orderId(), subtotal);
    }

    private static StockResult checkStock(Order order) {
        // Kho giả lập: mọi SKU biết trước đều đang có hàng.
        boolean available = order.items().stream()
                .allMatch(item -> item.sku().equals("SKU-A")
                        || item.sku().equals("SKU-B"));
        return new StockResult(order.orderId(), available);
    }

    static CompletionStage<OrderDecision> decide(
            Order order, ExecutorService executor) {
        CompletableFuture<PriceResult> price =
                CompletableFuture.supplyAsync(
                        () -> calculatePrice(order), executor);
        CompletableFuture<StockResult> stock =
                CompletableFuture.supplyAsync(
                        () -> checkStock(order), executor);

        // Fan-in: chỉ có kết quả khi cả price và stock đã xong.
        return price.thenCombine(stock, (p, s) -> {
            if (!p.orderId().equals(s.orderId())) {
                throw new IllegalStateException("Mismatched orderId");
            }
            return new OrderDecision(
                    p.orderId(), p.subtotalCents(), s.available());
        });
    }

    public static void main(String[] args) throws Exception {
        List<LineItem> original = new ArrayList<>();
        original.add(new LineItem("SKU-A", 2));
        original.add(new LineItem("SKU-B", 1));

        Order snapshot = new Order("O-100", original);
        original.clear(); // Không ảnh hưởng snapshot.

        ExecutorService pool = Executors.newFixedThreadPool(2);
        try {
            OrderDecision decision = decide(snapshot, pool)
                    .toCompletableFuture()
                    .get(2, TimeUnit.SECONDS);
            System.out.println(decision);
            System.out.println("items=" + snapshot.items().size());
        } finally {
            pool.shutdown();
        }
    }
}
```

Kết quả dự kiến:

```text
OrderDecision[orderId=O-100, subtotalCents=1050, available=true]
items=2
```

Giải thích: `SKU-A` có đơn giá 400 cent và số lượng 2; `SKU-B` có giá 250 cent và số lượng 1, nên tổng `2 × 400 + 1 × 250 = 1050` cent. Mặc dù `original.clear()` đã xóa danh sách của caller, bản `Order` vẫn giữ hai `LineItem` vì constructor đã tạo snapshot.

**Điều gì được bảo đảm trong ví dụ?** Các nhánh chỉ đọc cùng một graph input bất biến; chúng không tranh chấp việc ghi vào payload. Kết quả từ `calculatePrice` và `checkStock` đi qua các cạnh kết quả rõ ràng, rồi `thenCombine` tạo `OrderDecision` mới.

**Điều gì chưa được bảo đảm?** `CompletableFuture` không tự cung cấp backpressure cho một stream dài vô hạn, không quản lý transaction/distributed state và không bảo đảm hủy các task nền khi caller ngừng đợi. `get(timeout)` tại `main` chỉ giới hạn thời gian chờ của chương trình gọi; I/O thật còn cần timeout riêng, xử lý lỗi, giới hạn concurrency và giám sát tài nguyên. Độ bất biến của dữ liệu cũng không thay thế quy tắc về thứ tự xử lý sự kiện.

## 7. Quyền sở hữu payload trong Reactive Streams

Trong **Reactive Streams**, một `Publisher` có thể gửi nhiều phần tử qua `onNext`; `Subscriber` yêu cầu thêm phần tử bằng `request(n)`. Số lượng phần tử được phép phát chưa giao được điều chỉnh qua **demand** và quy tắc giao thức. Nhưng giao thức này **không bảo đảm nội dung payload bất biến**.

Ví dụ, publisher phát cùng một đối tượng `MutableEvent` cho nhiều subscriber:

```mermaid
flowchart LR
    src["Publisher"] -->|"onNext(event)"| left["Subscriber A"]
    src -->|"onNext(event)"| right["Subscriber B"]
    left -. "Có thể sửa event?" .-> conflict["Xung đột / thay đổi ngoài ý muốn"]
    right -. "Đọc event" .-> conflict
```

Nếu A sửa payload trước khi B đọc hoặc giữ tham chiếu để xử lý bất đồng bộ, ta có nguy cơ aliasing tương tự `CompletableFuture`. Việc `request(1)` **không đồng nghĩa** một subscriber là chủ sở hữu độc quyền của thông điệp đó.

Trong pipeline Reactor/Rx hoặc thư viện Reactive Streams khác, nên dùng mẫu transform trả dữ liệu mới:

```text
Publisher<RawEvent>
    -> map(raw -> new ValidatedEvent(...))
    -> flatMap(validated -> asyncEnrich(validated))
    -> fanOut(...) // các nhánh nhận payload immutable
```

Đây là **giả mã mô tả luồng**, không phải mã Java sử dụng trực tiếp với giao diện `Flow.Publisher`. Tùy thư viện, `map`, `flatMap`, `publish` hoặc `share` có ngữ nghĩa subscription, đồng thời, replay và buffering khác nhau; phải đọc hợp đồng của operator đang dùng.

### 7.1. Backpressure và ownership xử lý hai vấn đề khác nhau

| Cơ chế | Câu hỏi giải quyết |
| --- | --- |
| **Backpressure / `request(n)`** | Bên nhận còn khả năng tiếp nhận bao nhiêu phần tử? |
| **Immutability** | Sau khi phát, giá trị của phần tử có bị thay đổi qua alias không? |
| **Ownership transfer** | Ai được tiếp tục truy cập hoặc giải phóng vùng nhớ chứa phần tử? |
| **Ordering** | Các phần tử theo khóa được xử lý theo thứ tự nào? |
| **Retry/idempotency** | Nếu phát lại phần tử, side effect có còn đúng không? |

Một pipeline có thể tôn trọng backpressure nhưng vẫn sai vì payload mutable; cũng có thể dùng payload bất biến nhưng hàng đợi vẫn tăng nếu tốc độ nguồn cao hơn khả năng xử lý.

### 7.2. Không giữ tham chiếu đến vùng đệm được tái sử dụng

Một số tầng I/O, codec hoặc thư viện networking cấp phát một buffer từ **pool** và tái sử dụng nó sau khi callback kết thúc. Nếu consumer giữ tham chiếu tới buffer rồi xử lý ở thread khác khi buffer đã bị thu hồi/tái sử dụng, dữ liệu có thể thay đổi hoặc không còn hợp lệ.

Với những loại dữ liệu này, cần tuân theo tài liệu thư viện: **copy trước khi giữ lâu**, hoặc **giữ quyền sở hữu/retain** rồi **release đúng một lần** khi đã xử lý xong. Không được áp dụng quy tắc retain/release tùy tiện cho một buffer không có giao thức ownership tương ứng.

## 8. Khi nào cần mutation? Mô hình một chủ sở hữu trạng thái

Mọi phép tính đều tạo bản sao mới chưa chắc hiệu quả, đặc biệt với **bộ đếm theo thiết bị, cửa sổ thời gian, bảng tổng hợp lớn**. Một giải pháp là giữ mutable state **bên trong actor có quyền sở hữu rõ ràng**, còn payload đi giữa các actor vẫn là giá trị bất biến.

Ví dụ kiến trúc:

```mermaid
flowchart LR
    ev["Measurement immutable"] --> router["Partition by deviceId"]
    router --> p1["Worker 1: state cho nhóm key A"]
    router --> p2["Worker 2: state cho nhóm key B"]
    p1 --> s["MetricSnapshot immutable"]
    p2 --> s
    s --> sink["Dashboard / Storage"]
```

Mỗi worker có thể giữ một `Map<deviceId, RunningStat>` mutable nếu **mọi cập nhật một key được tuần tự hóa trên đúng chủ sở hữu**. Ví dụ, với luồng event theo thiết bị, cách triển khai thường là gửi cùng `deviceId` đến cùng partition, rồi cập nhật state chỉ trong vòng xử lý của partition đó.

Các điều kiện phải được định nghĩa tường minh:

1. **Key ownership:** một key thuộc partition/worker nào tại một thời điểm?
2. **Ordering:** các event của cùng key có được thực thi tuần tự không?
3. **Lifecycle:** khi nào state được khởi tạo, checkpoint, hết hạn và xóa?
4. **Migration:** nếu scale thêm worker hoặc thay đổi phân vùng, state theo key được di chuyển ra sao?
5. **Snapshot:** khi phát kết quả, có copy thành value object mới để nhánh sau không đọc state đang bị sửa không?
6. **Recovery:** nếu retry hoặc replay, cùng một sự kiện có thể bị áp dụng hai lần không?

Với Java, mô hình **single-threaded actor per partition** có thể hạn chế khóa; nhưng nếu cho nhiều task cùng ghi `HashMap` của partition mà không đồng bộ, lỗi race vẫn xảy ra. “Actor sở hữu state” là **một quy tắc triển khai phải thực sự được giữ**, không tự được bảo đảm chỉ vì đặt tên thành phần là actor.

### State snapshot và side effect là hai hợp đồng riêng

Xuất một `MetricSnapshot` bất biến giúp downstream nhận một giá trị ổn định. Điều đó **không** cho biết việc ghi metric vào database đã thành công hay chưa, cũng không tự mang lại exactly-once end-to-end. Muốn bảo đảm ghi đúng một lần về mặt nghiệp vụ có thể cần khóa idempotency, giao dịch và cơ chế checkpoint/sink phù hợp.

## 9. Chi phí sao chép, zero-copy và tối ưu hiệu năng

Thiết kế bất biến đôi khi dẫn đến việc copy quá nhiều. Với một frame dữ liệu `8 MiB` chuyển qua 5 nút, nếu mỗi nút đều tạo một bản sao toàn bộ frame, lượng dữ liệu bộ nhớ được sao chép có thể đạt khoảng `5 × 8 = 40 MiB` cho một frame, chưa kể frame gốc và object overhead. Trong streaming tốc độ cao, chi phí này có thể lớn.

Có thể chọn các kỹ thuật:

| Kỹ thuật | Mục đích | Điều kiện an toàn |
| --- | --- | --- |
| **Immutable value object** | Truyền tham chiếu đọc chung giữa nhiều nhánh, giảm copy. | Mọi trường được chia sẻ đều bất biến theo hợp đồng. |
| **Copy-on-write** | Chỉ tạo bản sao khi cần chỉnh sửa. | Phải kiểm soát alias và hành vi của thư viện/collection. |
| **Ownership transfer** | Chuyển buffer cho consumer mà không copy. | Producer không tiếp tục đọc/ghi hoặc giải phóng sớm. |
| **Read-only view** | Giới hạn các thao tác ghi qua một giao diện. | Không được có alias khác có thể sửa bộ nhớ nền. |
| **Buffer pool + retain/release** | Tái sử dụng vùng nhớ và giảm áp lực GC. | Tuân thủ chính xác vòng đời, reference count và chính sách chia sẻ. |
| **Serialization tại biên** | Gửi dữ liệu sang tiến trình/máy khác và tạo snapshot dạng bytes. | Schema/version và thời điểm snapshot được kiểm soát. |

**Một read-only view không đồng nghĩa deep immutable snapshot.** Ví dụ, `Collections.unmodifiableList(source)` chỉ chặn thao tác sửa qua view, nhưng nếu `source` vẫn mutable và có alias khác sửa, các thay đổi đó có thể xuất hiện qua view. Với `ByteBuffer.asReadOnlyBuffer()`, dữ liệu nền vẫn có thể thay đổi qua một buffer khác cùng chia sẻ vùng nhớ.

Giải pháp tối ưu cần dựa trên đo lường: throughput, latency p95/p99, lượng allocation, GC, copy bandwidth, queue depth và kích thước payload. Chọn một chiến lược ownership dễ kiểm chứng trước, sau đó tối ưu những ranh giới có chi phí thực sự đáng kể.

## 10. Data contract khi luồng đi qua ranh giới phân tán

Giữa hai tiến trình, không thể chia sẻ trực tiếp tham chiếu Java thông thường. Producer sẽ **serialize** dữ liệu thành byte trên mạng/broker; consumer **deserialize** thành đối tượng hoặc cấu trúc của nó. Nhờ vậy, việc consumer sửa object cục bộ thường không sửa object trong bộ nhớ của producer, nhưng đó **chưa phải toàn bộ bài toán ownership**.

Vẫn phải trả lời:

- **Chụp snapshot lúc nào?** Nếu producer sửa payload trong khi serializer đang đọc, nội dung gửi có thể thiếu nhất quán.
- **Ai sở hữu message trong broker?** Consumer đã nhận nhưng chưa commit/ack thì dữ liệu có thể được giao lại.
- **Schema thay đổi thế nào?** Trường mới, trường bắt buộc, giá trị mặc định và enum có thể làm consumer cũ không đọc được.
- **Cần bảo vệ dữ liệu nhạy cảm không?** Áp dụng phân quyền và giới hạn trường truyền qua boundary phù hợp.
- **Trật tự giao nhận ra sao?** Thứ tự trong một partition không mặc nhiên cho thứ tự toàn bộ hệ thống.
- **Ai làm sạch/truy vết?** Mỗi message nên có khóa định danh và trace/correlation ID cần thiết.

Ví dụ hợp đồng thông điệp:

```json
{
  "schemaVersion": 2,
  "eventId": "evt-202",
  "orderId": "O-100",
  "eventType": "ORDER_VALIDATED",
  "eventTime": "2026-12-06T10:00:00Z",
  "items": [
    {"sku": "SKU-A", "quantity": 2},
    {"sku": "SKU-B", "quantity": 1}
  ]
}
```

`eventId` có thể được dùng làm khóa kiểm tra trùng lặp nếu hợp đồng nguồn cam kết định danh ổn định; `orderId` dùng để correlate các kết quả của cùng đơn hàng. Cần định nghĩa việc message được replay, nâng phiên bản schema, và các trường thời gian theo chuẩn UTC hoặc chính sách timezone thống nhất.

**Chú ý:** JSON ở đây là một snapshot của thông điệp, không diễn đạt quy tắc ownership trong cùng bộ nhớ của producer. Hợp đồng ownership phải được thực thi **trước lúc serialize**.

## 11. Kiểm thử dữ liệu bất biến và ranh giới ownership

Có thể kiểm tra một component bằng các tình huống sau:

1. **Mutation sau khi khởi tạo:** caller tạo snapshot, sau đó sửa danh sách/mảng đầu vào; kết quả downstream phải giữ nguyên snapshot.
2. **Mutation qua getter:** caller cố thêm phần tử vào danh sách trả về; API bất biến phải từ chối hoặc trả một bản sao độc lập.
3. **Mutation lồng nhau:** danh sách không sửa được nhưng một phần tử mutable bị thay đổi; test phải chỉ ra đây là alias vi phạm hợp đồng.
4. **Fan-out đồng thời:** hai nhánh chạy với lịch thực thi khác nhau vẫn cho kết quả ổn định với cùng input và cùng dữ liệu phụ thuộc.
5. **Input sai:** null, thiếu trường, số lượng âm, schema không tương thích phải nhận lỗi có thể nhận diện.
6. **Retry/replay:** chạy lại cùng event không bị “mang theo” thay đổi của lần chạy trước; side effect cần test idempotency riêng.
7. **Buffer lifecycle:** message giữ tham chiếu sau callback phải có quyền sử dụng hợp lệ hoặc snapshot riêng.
8. **Stateful actor:** xác minh cùng key không bị cập nhật cạnh tranh; snapshot phát ra không thay đổi khi state nội bộ tiếp tục tiến triển.

Không nhất thiết phải biến tất cả bài toán thành deep-copy. Điều quan trọng là **hợp đồng và phép thử thống nhất**: bên nhận biết điều gì được phép làm với dữ liệu, và công cụ/runtime thực thi hoặc phát hiện khi hợp đồng bị vi phạm.

### Bảng chọn phương án cho từng loại dữ liệu

| Dạng dữ liệu/công việc | Gợi ý ownership | Lưu ý |
| --- | --- | --- |
| DTO nhỏ, đọc ở nhiều nhánh | Bất biến, defensive copy tại input nếu cần. | Ưu tiên Java record với các phần tử cũng bất biến. |
| Danh sách chứa object mutable từ thư viện khác | Snapshot và chuyển đổi phần tử sang value object. | `List.copyOf` riêng danh sách thường chưa đủ. |
| Frame lớn, xử lý tuần tự nhiều stage | Ownership transfer hoặc vùng nhớ đọc chung có vòng đời rõ. | Không tái sử dụng buffer trước khi consumer hoàn tất. |
| Nhiều nhánh cùng đọc frame lớn | Shared read-only data + quản lý lifetime. | Tránh mọi alias ghi vào bộ nhớ nền. |
| Bộ tổng hợp theo key | Một chủ sở hữu mutable state; phát snapshot bất biến. | Đảm bảo serialization theo key và checkpoint. |
| Gửi giữa các dịch vụ | Serialize snapshot có schema/version. | Retry, ack, delivery guarantee và idempotency là hợp đồng riêng. |
| Pipeline Reactive Streams | Payload bất biến hoặc ownership transfer tường minh; demand theo giao thức. | Backpressure không tự sửa lỗi aliasing. |

## 12. Bài thực hành: bảo vệ pipeline xử lý cảm biến

**Bối cảnh:** một service đọc dữ liệu từ cảm biến nhiệt độ. Để giảm GC, lớp mạng cấp phát mảng `byte[] buffer` từ một pool. Sau khi giải mã, hệ thống fan-out dữ liệu đến (A) lưu lịch sử, (B) tính trung bình 1 phút và (C) phát cảnh báo. Dữ liệu có thể được chạy lại từ broker khi consumer thất bại.

**Yêu cầu:**

1. Vẽ đồ thị có bước `Decode`, `Validate` và fan-out đến ba nhánh.
2. Xác định ai sở hữu buffer từ pool và khi nào buffer có thể được trả lại pool.
3. Thiết kế `TemperatureEvent` bất biến gồm `eventId`, `deviceId`, `eventTime` và giá trị nhiệt độ; nói rõ có cần giữ lại raw byte không.
4. Giải thích tại sao `Flow.Subscription.request(1)` không bảo đảm mảng `byte[]` sẽ không bị thay đổi.
5. Cho biết state mutable của cửa sổ 1 phút nên thuộc về thành phần nào; làm sao ngăn hai worker cập nhật cùng `deviceId` không có thứ tự?
6. Nếu broker giao lại cùng `eventId`, nhánh lưu lịch sử cần bảo đảm gì để tránh thêm bản ghi trùng?

**Hướng giải tham khảo:**

```mermaid
flowchart TB
    raw["Network buffer (pool-owned)"] --> decode["Decode & validate"]
    decode --> immutable["TemperatureEvent immutable"]
    immutable --> persist["Persist with idempotent key"]
    immutable --> aggregate["Aggregate state by deviceId"]
    immutable --> alert["Evaluate alert"]
    aggregate --> snapshot["WindowMetric immutable"]
    persist --> ack["Delivery/ack policy"]
    snapshot --> downstream["Metrics sink"]
    alert --> alertSink["Alert sink"]
```

`Decode` cần tạo value object chứa giá trị đã giải mã; nếu không cần giữ raw byte, có thể giải phóng buffer theo đúng hợp đồng của pool **sau khi giải mã hoàn tất**. Nếu downstream cần dùng raw byte, phải copy hoặc transfer/retain buffer đến khi mọi consumer hoàn tất. `TemperatureEvent` chỉ chứa kiểu dữ liệu bất biến; nhánh aggregate sở hữu mutable state theo `deviceId`, phát `WindowMetric` mới theo cửa sổ. Nhánh lưu lịch sử dùng `eventId` và quy tắc ghi idempotent để xử lý message giao lại; quy tắc ack và retry phải được thiết kế với broker và datastore thực tế.

Một cách tự đánh giá kiến trúc: **mỗi cạnh trong đồ thị có cho biết ai có thể thay đổi payload không?** Nếu không, cần bổ sung hợp đồng hoặc thiết kế lại để sự phụ thuộc dữ liệu không bị che khuất bởi shared mutable state.

## 13. Ghi nhớ

**Quyền sở hữu dữ liệu** xác định ai quản lý, được sửa và được giữ một giá trị trong bao lâu. **Đối tượng bất biến** cho phép nhiều nhánh dataflow đọc chung dữ liệu mà không làm xuất hiện phụ thuộc do sửa payload. Các loại `record`, snapshot collection và defensive copy trong Java có thể thực hiện hợp đồng đó, nhưng phải chú ý đến **tính bất biến sâu**, đối tượng lồng nhau, mảng và buffer được pool tái sử dụng.

Không phải mọi state đều phải bất biến: các actor tổng hợp có thể sở hữu mutable state nội bộ, miễn là có chính sách **quyền ghi độc quyền, thứ tự theo key và snapshot đầu ra** rõ ràng. Khi triển khai bằng **CompletableFuture**, **Reactive Streams** hoặc chạy phân tán, ownership cần đi cùng các hợp đồng khác như backpressure, ordering, timeout, idempotency, checkpoint và quản lý tài nguyên. Một đồ thị dễ kiểm chứng là đồ thị mà các cạnh dữ liệu mô tả đầy đủ cách các nút trao đổi giá trị, không phụ thuộc vào thay đổi trạng thái ẩn bên ngoài.
