# Kiểm thử từng phép biến đổi độc lập với bộ thực thi

Trong một chương trình dataflow, dữ liệu thường đi qua nhiều phép biến đổi trước khi tới sink: chuẩn hóa schema, lọc record, tách một record thành nhiều record, ghép field, tính toán hoặc gom nhóm. Những phép biến đổi này quyết định ý nghĩa dữ liệu đầu ra. Nếu kết quả sai, ta cần xác định lỗi nằm trong logic biến đổi hay do executor, queue, scheduler hoặc connector.

Một cách thiết kế dễ kiểm thử là tách **logic biến đổi dữ liệu** khỏi **cơ chế thực thi**. Phép biến đổi nhận dữ liệu và dependency đã được xác định, trả về kết quả hoặc lỗi theo contract. Runtime chịu trách nhiệm lấy packet, gọi phép biến đổi, quản lý concurrency, truyền output và xử lý lifecycle. Nhờ tách ranh giới này, ta có thể kiểm tra phép biến đổi bằng dữ liệu đầu vào cụ thể mà không cần dựng thread pool, message broker hay toàn bộ graph.

Bài thuộc chương **Kiểm thử** của module **DATAFLOW_PROGRAMMING**. Nội dung trình bày ranh giới giữa transformation và execution runtime; thiết kế hàm thuần, tính xác định và contract đầu vào/đầu ra; kiểm thử map/filter/flatMap/aggregate; dữ liệu biên, null, lỗi và số học; kiểm soát thời gian, locale và reference data; cách kiểm thử phép biến đổi có state; property-based, metamorphic và differential testing. Ví dụ Java 17 dùng `OrderTransforms` cùng JUnit 5 để kiểm tra từng phép biến đổi độc lập.

## 1. Tách transformation khỏi execution runtime

Một operator dataflow thường có hai phần trách nhiệm khác nhau:

- **Transformation logic:** quyết định packet đầu vào được đổi thành dữ liệu nào, bị loại hay phát ra bao nhiêu kết quả.
- **Execution runtime:** quyết định lúc nào gọi logic, chạy trên thread nào, đọc packet từ đâu, xử lý backpressure, retry và gửi output tới đâu.

~~~mermaid
flowchart LR
    A["Input packet"] --> R["Runtime adapter"]
    R --> T["normalize(order)"]
    T --> R2["Runtime adapter"]
    R2 --> B["Output packet"]
    R --> E["Error handling"]
~~~

Phép `normalize(order)` có thể được kiểm tra bằng cách truyền một `RawOrder` vào và so sánh `Order` đầu ra. Không cần chạy một network thật chỉ để xác nhận rằng khoảng trắng được loại bỏ hoặc currency được chuẩn hóa.

### 1.1. Những gì thuộc transformation

Một phép biến đổi thường trả lời các câu hỏi:
- Field nào được giữ, bỏ hoặc đổi tên?
- Giá trị được chuẩn hóa theo quy tắc nào?
- Record nào được giữ hoặc loại?
- Một input tạo zero, one hay many output?
- Các field được ghép hoặc tính toán thế nào?
- Điều kiện nào tạo validation error?
- Thứ tự output có được bảo đảm không?

### 1.2. Những gì thuộc runtime

Runtime xử lý các vấn đề:
- Scheduling và executor.
- Queue, buffer và backpressure.
- Threading và concurrency.
- Source offset, checkpoint và replay.
- Retry ở mức operation.
- Connection và resource lifecycle.
- Delivery tới output port/sink.

Nếu unit test transformation phải khởi động broker hoặc đợi một executor, ranh giới thiết kế có thể đang quá chặt. Hãy xem xét trích logic tính toán ra thành function/class độc lập, rồi để adapter runtime gọi nó.

## 2. Xác định contract của một phép biến đổi

Trước khi viết test, cần viết contract ngắn cho phép biến đổi. Contract là oracle để xác định output nào đúng.

| Thuộc tính | Câu hỏi |
| --- | --- |
| Input schema | Nhận record và version nào? |
| Required/null | Field nào bắt buộc, field nào nullable? |
| Output schema | Trả kiểu dữ liệu nào? |
| Cardinality | Một input tạo zero, one hay many output? |
| Ordering | Có giữ thứ tự input không? |
| Key/identity | Event ID, business key có được giữ không? |
| Time | Timestamp được giữ hay biến đổi? |
| Error | Input sai bị reject, trả error hay ném exception? |
| Determinism | Cùng input và dependency version có cho cùng kết quả không? |
| Mutation | Hàm có sửa object đầu vào không? |

Ví dụ contract của `normalizeOrder`:
- Nhận `RawOrder`.
- Trim `orderId`, `customerId` và SKU.
- Chuẩn hóa currency thành chữ hoa theo `Locale.ROOT`.
- Giữ nguyên quantity và thứ tự dòng hàng.
- Không sửa list đầu vào.
- Trả một `Order` với list bất biến.
- Field null bắt buộc làm phép biến đổi thất bại bằng lỗi có thể nhận diện.

Contract không cần dài. Nó cần đủ cụ thể để test không phải đoán ý người viết code.

### 2.1. Phân biệt transformation và validation

Normalization thay đổi cách biểu diễn nhưng không nhất thiết quyết định record hợp lệ về nghiệp vụ.

Ví dụ:
- Trim `" order-7 "` thành `"order-7"` là normalization.
- Quyết định `orderId` không được rỗng là validation.
- Đổi `"usd"` thành `"USD"` là normalization.
- Kiểm tra `"USD"` có nằm trong currency được hỗ trợ hay không là validation.

Có thể ghép hai bước trong một operator, nhưng tách function giúp test từng contract và dễ tái sử dụng.

### 2.2. Xác định cardinality

Một input có thể:
- Tạo đúng một output: map/normalize.
- Tạo zero hoặc một output: filter.
- Tạo zero hoặc nhiều output: flatMap/split.
- Góp phần vào một output tổng hợp: aggregate/join.

Test cần kiểm tra số lượng output, không chỉ kiểm tra nội dung một phần tử. Ví dụ flatMap có thể trả đúng nội dung nhưng lặp một dòng hàng hai lần.

## 3. Thiết kế phép biến đổi dễ kiểm thử

Ưu tiên function có input và output rõ ràng:

~~~java
Order normalize(RawOrder input);

boolean isEligible(Order order);

List<OrderLine> expandLines(Order order);

long calculateTotalMinor(
    List<OrderLine> lines,
    Map<String, Long> unitPrices
);
~~~

Các function này không cần biết chúng được gọi bởi `CompletableFuture`, Reactive Streams hay một worker thread.

### 3.1. Ưu tiên hàm thuần

Hàm thuần (pure function) có hai đặc tính:
1. Kết quả chỉ phụ thuộc vào input và dependency được truyền vào.
2. Gọi hàm không tạo side effect có thể quan sát bên ngoài.

Ví dụ tốt:

~~~java
long total = calculateTotalMinor(lines, priceSnapshot);
~~~

Ví dụ khó kiểm thử độc lập:

~~~java
long total = repository.loadPrices()
    .stream()
    .mapToLong(this::calculate)
    .sum();
~~~

Ví dụ thứ hai trộn lookup bên ngoài với tính toán. Ta có thể tách lookup thành adapter, rồi truyền một snapshot giá đã tải vào function tính toán.

### 3.2. Truyền dependency như dữ liệu

Nếu transformation cần:
- Thời gian hiện tại: truyền `Instant` hoặc `Clock` đã được đọc ở boundary.
- Tỷ giá: truyền immutable rate snapshot có version.
- Feature flags: truyền cấu hình đã resolve.
- Locale: truyền locale rõ ràng hoặc quy định `Locale.ROOT`.
- Randomness: truyền seed hoặc giá trị đã sinh từ upstream.

Như vậy test có thể cung cấp dependency cố định và lặp lại cùng kết quả.

### 3.3. Tránh phụ thuộc môi trường ngầm

Không để transformation tự đọc:
- `System.currentTimeMillis()` hoặc `Instant.now()`.
- Default timezone của máy.
- Default locale của process.
- Environment variable.
- Static mutable configuration.
- External API hoặc database.

Các dependency ngầm làm test phụ thuộc máy chạy và thời điểm chạy. Nếu logic cần chúng, đưa chúng thành tham số hoặc adapter riêng.

## 4. Kiểm thử map, filter và flatMap

### 4.1. Map

Map biến một input thành một output. Kiểm tra:
- Field được đổi đúng.
- Field không liên quan được giữ.
- Null/optional field được xử lý đúng.
- Identity/key và timestamp có được giữ.
- Input không bị mutate.

### 4.2. Filter

Filter quyết định giữ hay loại record. Kiểm tra:
- Record đúng điều kiện được giữ.
- Record sai điều kiện bị loại.
- Boundary của điều kiện (`<`, `<=`, `>`, `>=`) đúng.
- Null/unknown có policy rõ.
- Filter không sửa record.

Ví dụ nếu điều kiện là `amountMinor >= minimum`, cần test cả `minimum - 1`, `minimum` và `minimum + 1`.

### 4.3. FlatMap/split

FlatMap có thể biến một record thành nhiều record. Kiểm tra:
- Số output.
- Thứ tự output.
- Không thiếu hoặc nhân đôi phần tử.
- Input rỗng tạo output rỗng hay lỗi theo contract.
- Một phần tử lỗi có làm hỏng toàn bộ input hay tạo error item riêng.
- Metadata được sao chép hoặc tạo mới đúng cách.

### 4.4. Aggregate

Aggregate phụ thuộc vào nhiều input hoặc state. Khi kiểm thử function aggregate độc lập:
- Truyền state/input rõ ràng.
- Kiểm tra giá trị ban đầu (identity).
- Kiểm tra kết quả sau một và nhiều phần tử.
- Kiểm tra thứ tự nếu phép aggregate không associative.
- Kiểm tra overflow và precision.
- Không dựa vào thứ tự iteration không được bảo đảm của collection.

Nếu aggregate phụ thuộc vào window, watermark hoặc checkpoint, tách phép tính aggregate khỏi runtime windowing; kiểm tra phần tính toán bằng danh sách record và metadata thời gian được cung cấp.

## 5. Dữ liệu kiểm thử và test fixture

Test fixture nên nhỏ, dễ đọc và chỉ chứa field cần cho tình huống đang kiểm tra.

~~~java
RawOrder order = new RawOrder(
    " order-7 ",
    " customer-3 ",
    "usd",
    List.of(new RawLine(" sku-9 ", 2))
);
~~~

Không tạo một fixture khổng lồ có hàng chục field mặc định cho mọi test. Fixture quá lớn khiến người đọc khó thấy field nào quyết định kết quả.

### 5.1. Bộ dữ liệu tối thiểu

Với mỗi transformation, nên có:
- Input hợp lệ thông thường.
- Input nhỏ nhất hoặc rỗng nếu được phép.
- Boundary values.
- Missing/null fields.
- Giá trị không hợp lệ.
- Nhiều phần tử để kiểm tra ordering/cardinality.
- Dữ liệu lớn hoặc overflow nếu có phép tính số.

### 5.2. Test data phải thể hiện ý định

Tên test nên mô tả điều kiện và kết quả:
- `normalizesCurrencyUsingRootLocale`
- `preservesLineOrderWhenExpandingOrder`
- `rejectsMissingUnitPrice`
- `returnsNoLinesForEmptyOrder`
- `doesNotMutateInputList`

Tên như `test1`, `works`, `normalCase` không giúp chẩn đoán khi test fail.

### 5.3. Tránh test phụ thuộc vào nhau

Mỗi test nên tự tạo input và assertion của nó. Không dựa vào test trước đã chạy để tạo state hoặc fixture. Test order-independent giúp chạy song song và chạy riêng một test khi debug.

## 6. Kiểm tra output, error và immutability

Một phép biến đổi có thể thất bại theo nhiều cách:
- Ném exception cho input không thể diễn giải.
- Trả danh sách violation nếu cần thu thập nhiều lỗi.
- Trả `Optional` khi không có output là một kết quả bình thường.
- Trả kiểu `Result`/`Either` nếu error là một phần của contract.

Không nên để cùng một tình huống lúc thì trả `null`, lúc thì ném exception mà không có quy tắc.

### 6.1. Kiểm tra exception

Test exception cần xác nhận:
- Loại exception.
- Trường hợp kích hoạt.
- Có message/error code hữu ích không nếu đó là contract.
- Không có side effect một phần ngoài ý muốn.

Không assert toàn bộ stack trace hoặc message phụ thuộc implementation nếu không cần thiết.

### 6.2. Kiểm tra immutability và mutation

Nếu transformation hứa không sửa input:
- Giữ bản sao input trước khi gọi.
- Gọi function.
- Xác nhận input vẫn như cũ.
- Kiểm tra output có thể được mutate hay phải bất biến theo contract.

Với collection output bất biến, thử thao tác add/remove và xác nhận bị từ chối. Không chỉ dựa vào record vì record không tự làm cho list bên trong immutable; cần copy collection ở constructor hoặc function.

### 6.3. Kiểm tra identity và metadata

Khi đổi payload, thường phải giữ:
- Event ID.
- Correlation ID.
- Tenant/business key.
- Event timestamp.
- Schema lineage/version nếu contract yêu cầu.

Test riêng metadata giúp phát hiện lỗi phổ biến: payload được map đúng nhưng event identity bị mất, khiến dedupe hoặc trace không hoạt động.

## 7. Boundary values, null và số học

Các lỗi thường tập trung ở biên.

| Nhóm | Giá trị nên thử |
| --- | --- |
| String | null, empty, whitespace, ký tự Unicode, rất dài |
| Integer | âm, zero, one, max/min |
| Decimal/money | zero, scale khác nhau, rounding, overflow |
| Collection | null, empty, one element, duplicate, nhiều phần tử |
| Timestamp | đúng boundary, trước/sau boundary, timezone khác |
| Identifier | thiếu, trùng, sai format, khác hoa/thường |
| Enum/status | mọi trạng thái hợp lệ và giá trị không hỗ trợ |

### 7.1. Null khác empty

`null` có thể có nghĩa field không được cung cấp. Collection rỗng có nghĩa đã cung cấp nhưng không có phần tử. Không tự động thay null bằng empty nếu contract phân biệt hai trạng thái.

### 7.2. Overflow và precision

Với tiền hoặc counter, test overflow:
- `Math.addExact`.
- `Math.multiplyExact`.
- Rounding mode.
- Scale và đơn vị.

Không dùng `double` cho tiền nếu contract cần decimal chính xác. Test cần xác nhận kết quả ở đơn vị nhỏ nhất và quy tắc làm tròn.

### 7.3. Locale và Unicode

Dùng `Locale.ROOT` cho normalization mang tính kỹ thuật như currency code hoặc token không phụ thuộc ngôn ngữ. Nếu nghiệp vụ thật sự phụ thuộc locale, truyền locale rõ ràng và test các locale liên quan.

Không giả định `toLowerCase()` hoặc `toUpperCase()` luôn cho kết quả giống nhau ở mọi locale mặc định.

## 8. Thời gian và reference data

Một phép biến đổi dùng thời gian cần có test xác định.

Thay vì:

~~~java
boolean isExpired(Token token) {
    return token.expiresAt().isBefore(Instant.now());
}
~~~

Có thể viết:

~~~java
boolean isExpired(Token token, Instant now) {
    return token.expiresAt().isBefore(now);
}
~~~

Test có thể truyền một instant cố định và kiểm tra:
- Trước expiry.
- Đúng thời điểm expiry.
- Sau expiry.

Với reference data như tỷ giá, product catalog hoặc customer tier, truyền snapshot/version rõ ràng. Test cùng event với hai version khác nhau nếu business rule cho phép kết quả khác nhau.

Không gọi service thật trong unit test của phép tính. Adapter/service được kiểm thử riêng ở integration test.

## 9. Kiểm thử phép biến đổi có state

Không phải mọi operator đều là hàm thuần. Một số operator giữ state theo key, window hoặc session.

Để kiểm thử độc lập:
- Đưa state vào một object có thể tạo mới cho từng test.
- Mô tả transition: `(state, input) -> (newState, output)`.
- Xác định state có được mutate hay trả bản mới.
- Test sequence input theo thứ tự rõ.
- Test duplicate, late event và reset.
- Test snapshot/restore riêng nếu state serialization thuộc contract.

Ví dụ mô hình:

~~~java
record CounterState(long count) {}

record Transition(CounterState state, long emittedValue) {}

Transition addOne(CounterState state) {
    CounterState next = new CounterState(state.count() + 1);
    return new Transition(next, next.count());
}
~~~

Test có thể khởi tạo `CounterState(0)`, gọi `addOne` và xác nhận state mới bằng 1. Không cần runtime checkpoint chỉ để kiểm tra phép cộng. Checkpoint serializer và restore behavior là một lớp kiểm thử khác.

### 9.1. Keyed state

Với phép biến đổi theo key:
- Dùng hai key độc lập.
- Đan xen input của hai key.
- Xác nhận state không rò giữa key.
- Kiểm tra key null hoặc malformed theo contract.
- Kiểm tra reset/migration nếu có.

### 9.2. Windowed state

Nếu function nhận window metadata, truyền start/end, watermark hoặc allowed lateness vào như input. Unit test có thể kiểm tra tính toán trong một window đã xác định. Runtime test riêng chịu trách nhiệm chứng minh event được gán đúng window và trigger đúng thời điểm.

## 10. Property-based và metamorphic testing

Example-based test kiểm tra một số input cụ thể. Property-based testing tạo nhiều input trong một miền và kiểm tra invariant.

Một số property hữu ích:
- Cùng input và cùng dependency snapshot phải cho output bằng nhau qua nhiều lần gọi.
- Thay đổi whitespace quanh text field được trim không làm thay đổi output đã chuẩn hóa.
- Filter không tạo record mới.
- Expand giữ tổng số item: số output bằng tổng số line hợp lệ.
- Tổng số tiền bằng tổng `quantity × unitPrice`.
- Input không đổi sau transformation.
- Output không chứa null nếu contract cấm null.

Property-based tool như jqwik có thể sinh dữ liệu ngẫu nhiên có kiểm soát và thu nhỏ failing case về input đơn giản.

### 10.1. Metamorphic testing

Khi khó biết output chính xác cho mọi input, kiểm tra quan hệ giữa nhiều lần chạy.

Ví dụ:
- Thêm whitespace quanh order ID/SKU trước khi normalize không làm thay đổi giá trị canonical.
- Đổi thứ tự input lines thì output expand đổi theo cùng thứ tự, còn tổng tiền không đổi.
- Thêm một field metadata không liên quan thì kết quả tính total không đổi.
- Gọi cùng transformation hai lần với cùng input và cùng reference-data version tạo output bằng nhau.

Metamorphic relation phải đúng theo contract; không giả định mọi phép aggregate đều bất biến theo thứ tự nếu phép toán không associative.

### 10.2. Differential testing

Khi thay implementation cũ bằng implementation mới:
- Chạy cùng bộ input qua cả hai.
- So sánh output/error.
- Ghi rõ khác biệt được mong đợi.
- Dùng fixture từ production đã loại dữ liệu nhạy cảm nếu có quyền.
- Không dùng implementation cũ làm oracle tuyệt đối nếu nó đang chứa bug đã biết.

## 11. Kiểm thử độc lập không có nghĩa bỏ qua runtime

Unit test xác nhận phép biến đổi đúng với input được cung cấp. Nó không chứng minh:
- Runtime gọi đúng transformation.
- Packet không bị mất hoặc nhân đôi.
- Ordering giữa thread đúng.
- Backpressure hoạt động.
- Retry/checkpoint không tạo side effect lặp.
- Port wiring và schema compatibility đúng.

Các lớp test bổ sung:

| Lớp test | Phạm vi |
| --- | --- |
| Unit test | Transformation function, contract, edge cases |
| Component/adapter test | Mapping giữa packet/port và transformation |
| Integration test | Connector, executor, queue và dependency thật hoặc giả lập |
| Graph/system test | Ordering, concurrency, backpressure, recovery và end-to-end behavior |

Giữ unit test nhanh và tập trung. Chỉ nâng test lên integration khi cần chứng minh hành vi thuộc runtime hoặc boundary bên ngoài.

## 12. Java 17: tách phép biến đổi order thành function

Ví dụ dưới đây định nghĩa ba phép biến đổi:
1. `normalize`: chuẩn hóa field và tạo output immutable.
2. `validate`: trả danh sách vi phạm nghiệp vụ.
3. `expandLines` và `calculateTotalMinor`: tách order thành dòng và tính tổng tiền.

Các function không biết executor, queue hoặc graph runtime.

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class OrderTransforms {
    private OrderTransforms() {}

    public record RawLine(String sku, int quantity) {}

    public record RawOrder(
        String orderId,
        String customerId,
        String currency,
        List<RawLine> lines
    ) {}

    public record Line(String sku, int quantity) {
        public Line {
            Objects.requireNonNull(sku, "sku is required");
        }
    }

    public record Order(
        String orderId,
        String customerId,
        String currency,
        List<Line> lines
    ) {
        public Order {
            Objects.requireNonNull(orderId, "orderId is required");
            Objects.requireNonNull(customerId, "customerId is required");
            Objects.requireNonNull(currency, "currency is required");
            lines = List.copyOf(lines);
        }
    }

    public record Violation(String field, String code) {}

    public record OrderLine(
        String orderId,
        int lineNumber,
        String sku,
        int quantity
    ) {
        public OrderLine {
            Objects.requireNonNull(orderId, "orderId is required");
            Objects.requireNonNull(sku, "sku is required");
        }
    }

    public static Order normalize(RawOrder raw) {
        Objects.requireNonNull(raw, "raw order is required");
        Objects.requireNonNull(raw.lines(), "lines are required");

        String orderId = requiredText(raw.orderId(), "orderId");
        String customerId = requiredText(raw.customerId(), "customerId");
        String currency = requiredText(raw.currency(), "currency")
            .toUpperCase(Locale.ROOT);

        List<Line> lines = raw.lines().stream()
            .map(line -> {
                Objects.requireNonNull(line, "line is required");
                return new Line(
                    requiredText(line.sku(), "sku"),
                    line.quantity()
                );
            })
            .toList();

        return new Order(
            orderId,
            customerId,
            currency,
            lines
        );
    }

    private static String requiredText(String value, String field) {
        if (value == null) {
            throw new IllegalArgumentException(field + " is required");
        }
        return value.trim();
    }

    public static List<Violation> validate(
            Order order,
            Set<String> supportedCurrencies) {
        Objects.requireNonNull(order, "order is required");
        Set<String> supported = Set.copyOf(supportedCurrencies);
        List<Violation> violations = new ArrayList<>();

        if (order.orderId().isBlank()) {
            violations.add(new Violation("orderId", "BLANK"));
        }
        if (order.customerId().isBlank()) {
            violations.add(new Violation("customerId", "BLANK"));
        }
        if (order.currency().isBlank()
                || !supported.contains(order.currency())) {
            violations.add(new Violation("currency", "UNSUPPORTED"));
        }
        if (order.lines().isEmpty()) {
            violations.add(new Violation("lines", "EMPTY"));
        }

        for (int i = 0; i < order.lines().size(); i++) {
            if (order.lines().get(i).quantity() <= 0) {
                violations.add(
                    new Violation("lines[" + i + "].quantity", "NON_POSITIVE")
                );
            }
        }

        return List.copyOf(violations);
    }

    public static List<OrderLine> expandLines(Order order) {
        Objects.requireNonNull(order, "order is required");

        List<OrderLine> result = new ArrayList<>();
        for (int i = 0; i < order.lines().size(); i++) {
            Line line = order.lines().get(i);
            result.add(new OrderLine(
                order.orderId(),
                i + 1,
                line.sku(),
                line.quantity()
            ));
        }
        return List.copyOf(result);
    }

    public static long calculateTotalMinor(
            List<OrderLine> lines,
            Map<String, Long> unitPricesMinor) {
        List<OrderLine> input = List.copyOf(lines);
        Map<String, Long> prices = Map.copyOf(unitPricesMinor);
        long total = 0;

        for (OrderLine line : input) {
            if (line.quantity() <= 0) {
                throw new IllegalArgumentException(
                    "Quantity must be positive for " + line.sku()
                );
            }

            Long unitPrice = prices.get(line.sku());
            if (unitPrice == null) {
                throw new IllegalArgumentException(
                    "Missing unit price for " + line.sku()
                );
            }
            if (unitPrice < 0) {
                throw new IllegalArgumentException(
                    "Unit price must be non-negative for " + line.sku()
                );
            }

            long lineTotal = Math.multiplyExact(
                unitPrice,
                line.quantity()
            );
            total = Math.addExact(total, lineTotal);
        }

        return total;
    }
}
~~~

### 12.1. Vì sao các function này độc lập?

`normalize` chỉ nhận `RawOrder` và trả `Order`. `validate` nhận `Order` cùng một snapshot tập currency được hỗ trợ. `expandLines` chỉ dựa trên order. `calculateTotalMinor` chỉ dựa trên dòng hàng và snapshot đơn giá.

Không function nào tự tạo thread, submit task, đọc broker hoặc gọi database. Do đó, test có thể kiểm tra kết quả trực tiếp, nhanh và xác định.

`Order` copy danh sách ở constructor; `normalize` cũng tạo các `Line` mới. Output không phụ thuộc vào việc caller tiếp tục sửa list input.

### 12.2. Phân biệt lỗi normalization và validation

`normalize` từ chối field null vì không thể chuẩn hóa một giá trị không tồn tại. Chuỗi rỗng hoặc chỉ có khoảng trắng được trim thành chuỗi rỗng; `validate` quyết định đó là violation `BLANK`.

Cách tách này giúp test contract rõ ràng:
- Không thể tạo representation nếu field bắt buộc null.
- Có thể tạo representation rồi thu thập nhiều lỗi nghiệp vụ cùng lúc.
- Caller có thể hiển thị tất cả violation thay vì dừng ở lỗi đầu tiên.

## 13. JUnit 5: kiểm thử từng phép biến đổi

Ví dụ test sau chỉ gọi function trực tiếp. Nó không khởi động executor hoặc graph runtime.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.List;
import java.util.Map;
import java.util.Set;

import org.junit.jupiter.api.Test;

class OrderTransformsTest {
    @Test
    void normalizeTrimsFieldsAndUppercasesCurrency() {
        var raw = new OrderTransforms.RawOrder(
            " order-7 ",
            " customer-3 ",
            "usd",
            List.of(new OrderTransforms.RawLine(" sku-9 ", 2))
        );

        var actual = OrderTransforms.normalize(raw);

        assertEquals("order-7", actual.orderId());
        assertEquals("customer-3", actual.customerId());
        assertEquals("USD", actual.currency());
        assertEquals(
            List.of(new OrderTransforms.Line("sku-9", 2)),
            actual.lines()
        );
    }

    @Test
    void normalizeDoesNotMutateInputList() {
        var inputLines = new java.util.ArrayList<>(
            List.of(new OrderTransforms.RawLine(" sku-1 ", 1))
        );
        var raw = new OrderTransforms.RawOrder(
            "order-1",
            "customer-1",
            "USD",
            inputLines
        );
        var before = List.copyOf(inputLines);

        OrderTransforms.normalize(raw);

        assertEquals(before, inputLines);
        assertEquals(" sku-1 ", raw.lines().get(0).sku());
    }

    @Test
    void normalizeRejectsNullRequiredField() {
        var raw = new OrderTransforms.RawOrder(
            null,
            "customer-1",
            "USD",
            List.of()
        );

        var error = assertThrows(
            IllegalArgumentException.class,
            () -> OrderTransforms.normalize(raw)
        );

        assertEquals("orderId is required", error.getMessage());
    }

    @Test
    void validateReturnsAllBusinessViolations() {
        var order = new OrderTransforms.Order(
            " ",
            "",
            "XXX",
            List.of(new OrderTransforms.Line("sku-1", 0))
        );

        var violations = OrderTransforms.validate(
            order,
            Set.of("USD", "EUR")
        );

        assertEquals(
            List.of(
                new OrderTransforms.Violation("orderId", "BLANK"),
                new OrderTransforms.Violation("customerId", "BLANK"),
                new OrderTransforms.Violation("currency", "UNSUPPORTED"),
                new OrderTransforms.Violation("lines[0].quantity", "NON_POSITIVE")
            ),
            violations
        );
    }

    @Test
    void validateAcceptsSupportedOrder() {
        var order = new OrderTransforms.Order(
            "order-1",
            "customer-1",
            "USD",
            List.of(new OrderTransforms.Line("sku-1", 2))
        );

        assertTrue(
            OrderTransforms.validate(order, Set.of("USD")).isEmpty()
        );
    }

    @Test
    void expandLinesPreservesOrderAndNumbersLinesFromOne() {
        var order = new OrderTransforms.Order(
            "order-9",
            "customer-2",
            "VND",
            List.of(
                new OrderTransforms.Line("sku-a", 2),
                new OrderTransforms.Line("sku-b", 1)
            )
        );

        var actual = OrderTransforms.expandLines(order);

        assertEquals(
            List.of(
                new OrderTransforms.OrderLine("order-9", 1, "sku-a", 2),
                new OrderTransforms.OrderLine("order-9", 2, "sku-b", 1)
            ),
            actual
        );
    }

    @Test
    void expandLinesReturnsEmptyListForEmptyOrder() {
        var order = new OrderTransforms.Order(
            "order-empty",
            "customer-2",
            "VND",
            List.of()
        );

        assertEquals(List.of(), OrderTransforms.expandLines(order));
    }

    @Test
    void calculateTotalUsesMinorCurrencyUnits() {
        var lines = List.of(
            new OrderTransforms.OrderLine("order-1", 1, "sku-a", 2),
            new OrderTransforms.OrderLine("order-1", 2, "sku-b", 3)
        );
        var prices = Map.of(
            "sku-a", 125L,
            "sku-b", 80L
        );

        assertEquals(
            490L,
            OrderTransforms.calculateTotalMinor(lines, prices)
        );
    }

    @Test
    void calculateTotalRejectsMissingPrice() {
        var lines = List.of(
            new OrderTransforms.OrderLine("order-1", 1, "sku-x", 1)
        );

        assertThrows(
            IllegalArgumentException.class,
            () -> OrderTransforms.calculateTotalMinor(lines, Map.of())
        );
    }

    @Test
    void calculateTotalRejectsNonPositiveQuantity() {
        var lines = List.of(
            new OrderTransforms.OrderLine("order-1", 1, "sku-a", 0)
        );

        assertThrows(
            IllegalArgumentException.class,
            () -> OrderTransforms.calculateTotalMinor(
                lines,
                Map.of("sku-a", 100L)
            )
        );
    }

    @Test
    void calculateTotalDetectsArithmeticOverflow() {
        var lines = List.of(
            new OrderTransforms.OrderLine("order-1", 1, "sku-a", 2)
        );

        assertThrows(
            ArithmeticException.class,
            () -> OrderTransforms.calculateTotalMinor(
                lines,
                Map.of("sku-a", Long.MAX_VALUE)
            )
        );
    }

    @Test
    void normalizedOrderLinesAreImmutable() {
        var raw = new OrderTransforms.RawOrder(
            "order-1",
            "customer-1",
            "USD",
            List.of(new OrderTransforms.RawLine("sku-1", 1))
        );

        var normalized = OrderTransforms.normalize(raw);

        assertThrows(
            UnsupportedOperationException.class,
            () -> normalized.lines().add(new OrderTransforms.Line("sku-2", 1))
        );
    }
}
~~~

### 13.1. Đọc các test

Các test kiểm tra một phép biến đổi tại một thời điểm:
- Test normalize so sánh từng field và danh sách output.
- Test mutation xác nhận input list không bị function sửa.
- Test validation xác nhận nhiều violation được trả về theo thứ tự xác định.
- Test expand kiểm tra cardinality, line number và ordering.
- Test total kiểm tra đơn vị minor currency, missing price, quantity và overflow.
- Test immutability xác nhận output list không thể bị thay đổi.

Nếu một test fail, phạm vi lỗi được giới hạn trong transformation đang được gọi. Không phải tìm nguyên nhân trong scheduler hoặc queue.

### 13.2. Assertion nên kiểm tra contract

So sánh record/list đầy đủ khi thứ tự và toàn bộ field là contract. Nếu thứ tự không được bảo đảm, hãy so sánh theo key hoặc tập hợp phù hợp. Tránh assertion quá rộng như chỉ kiểm tra output khác null; nó có thể bỏ lọt lỗi field hoặc cardinality.

## 14. Kiểm thử theo bảng và property

Với rule có nhiều boundary, dùng parameterized test để tránh lặp code:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class AmountBoundaryTest {
    @ParameterizedTest
    @CsvSource({
        "99, false",
        "100, true",
        "101, true"
    })
    void minimumAmountBoundary(long amountMinor, boolean expected) {
        assertEquals(expected, amountMinor >= 100);
    }
}
~~~

Đoạn trên dùng JUnit Jupiter parameterized tests từ module junit-jupiter-params. Property-based test có thể kiểm tra một miền input lớn hơn. Ví dụ, với mọi list dòng hàng có quantity dương và giá không âm, total không âm; expand phải tạo đúng số dòng bằng số phần tử input.

Một property cần được viết chính xác theo contract. Nếu input có thể chứa quantity âm, property “total luôn không âm” không đúng cho tới khi validation loại input đó.

## 15. Những lỗi kiểm thử thường gặp

| Cách làm chưa tốt | Vì sao gây vấn đề | Cách cải thiện |
| --- | --- | --- |
| Dựng toàn bộ graph để test một phép map | Test chậm và khó xác định lỗi | Gọi transformation trực tiếp |
| Mock mọi object kể cả value object | Test phản ánh mock setup hơn là logic | Dùng record/value thật |
| Chỉ test happy path | Bỏ sót null, empty, boundary và overflow | Tạo bộ test theo contract |
| Dùng thời gian hệ thống trong function | Test phụ thuộc thời điểm | Truyền Instant/Clock |
| Dùng default locale | Kết quả khác theo máy | Locale.ROOT hoặc locale được truyền |
| So sánh output không đầy đủ | Bỏ lọt field bị mất | Assert toàn bộ contract cần thiết |
| Không kiểm tra cardinality | Có thể thiếu hoặc nhân đôi output | Assert số lượng và thứ tự |
| Test sửa input để tạo fixture cho test sau | Test phụ thuộc thứ tự | Tạo fixture riêng, bất biến |
| Dùng random không seed | Lỗi khó tái hiện | Seed cố định hoặc property framework |
| Dùng implementation cũ làm oracle tuyệt đối | Có thể tái tạo bug cũ | Xác nhận expected behavior trước |
| Gộp validation và normalization không rõ | Khó biết lỗi thuộc contract nào | Tách function hoặc phân loại error |
| Cho rằng unit test chứng minh backpressure | Không chạy runtime/queue | Viết integration test riêng |

## 16. Khi nào cần kiểm thử adapter hoặc runtime?

Transformation test trả lời: “Với input này, logic có tạo output đúng không?”

Adapter/component test trả lời: “Packet từ input port có được map đúng thành tham số của function và output/error có được phát đúng port không?”

Integration/system test trả lời:
- Runtime có gọi transformation đúng số lần không?
- Khi callback ném exception, packet đi đâu?
- Khi retry, transformation có nhận lại cùng event identity không?
- Khi hai branch chạy song song, ordering và state có đúng không?
- Queue đầy có truyền backpressure không?
- Checkpoint/replay có tạo duplicate side effect không?

Không đưa những câu hỏi runtime vào unit test thuần. Chọn lớp test phù hợp giúp test suite nhanh, ổn định và có ý nghĩa.

## 17. Checklist viết unit test cho transformation

Trước khi coi phép biến đổi đã được kiểm thử, hãy kiểm tra:

1. Input và output contract có được ghi rõ?
2. Required/null/empty semantics đã có test?
3. Field mapping, units và precision đã được xác nhận?
4. Cardinality và ordering có assertion?
5. Event ID, key và timestamp có được giữ đúng?
6. Input có bị mutate không?
7. Error path và error type có rõ?
8. Boundary, overflow và Unicode/locale đã được xem xét?
9. Time/reference data có được truyền cố định?
10. Function có deterministic trong cùng dependency version?
11. Stateful logic có state riêng cho từng test?
12. Unit test có chạy mà không cần executor/network/broker?
13. Adapter/runtime có lớp test riêng cho wiring và scheduling?

## 18. Bài tập tự luyện

**Bài 1 — Tách logic.**

Một component đọc database, chuẩn hóa customer name rồi phát message. Phần nào có thể trích thành transformation thuần?

*Gợi ý:* Chuẩn hóa name nên là function nhận string và trả string. Database lookup và phát message thuộc adapter/runtime.

**Bài 2 — Boundary của filter.**

Rule giữ order khi `amountMinor >= 100`. Ba giá trị nào cần kiểm tra quanh boundary?

*Gợi ý:* 99, 100 và 101.

**Bài 3 — Cardinality của flatMap.**

Một order có ba dòng hàng. `expandLines` cần trả bao nhiêu output? Điều gì cần assert ngoài số lượng?

*Gợi ý:* Ba dòng; assert line number, SKU, quantity và thứ tự.

**Bài 4 — Null và empty.**

Input `lines=null` và `lines=[]` có nên có cùng semantics không?

*Gợi ý:* Chỉ khi contract nói vậy. Null có thể là thiếu field; empty là danh sách đã cung cấp nhưng không có dòng hàng.

**Bài 5 — Determinism.**

Một function dùng `Instant.now()` để đánh dấu expired. Vì sao test khó ổn định và sửa thế nào?

*Gợi ý:* Truyền `Instant now` hoặc `Clock` vào function để test kiểm soát thời gian.

**Bài 6 — Mutation.**

Transformation nhận một mutable list và sắp xếp trực tiếp list đó. Test nào phát hiện side effect?

*Gợi ý:* Lưu snapshot input trước khi gọi, xác nhận input không đổi; nếu contract cho phép mutation thì ghi rõ và test riêng.

**Bài 7 — Overflow.**

Một dòng có unit price `Long.MAX_VALUE` và quantity 2. Kết quả nên được xử lý thế nào?

*Gợi ý:* Phép nhân phải phát hiện overflow, ví dụ `Math.multiplyExact`, thay vì âm thầm wrap số.

**Bài 8 — Unit hay integration?**

Cần xác nhận khi queue đầy thì producer bị block. Có nên kiểm tra trong unit test `normalizeOrder` không?

*Gợi ý:* Không. Đây là hành vi runtime/connection, cần component hoặc integration test.

## Kết luận

Kiểm thử transformation độc lập với executor bắt đầu từ việc tách logic dữ liệu khỏi scheduling, queue và connector. Một phép biến đổi có input/output contract rõ, ít side effect và dependency được truyền tường minh sẽ dễ kiểm tra bằng unit test nhanh và xác định.

Hãy kiểm tra cả giá trị, cardinality, ordering, identity, metadata, error, immutability và boundary. Dùng property-based hoặc metamorphic testing khi cần xác nhận invariant trên nhiều input. Unit test chứng minh logic biến đổi; adapter, integration và graph test tiếp tục xác nhận wiring, concurrency, backpressure và recovery của runtime.
