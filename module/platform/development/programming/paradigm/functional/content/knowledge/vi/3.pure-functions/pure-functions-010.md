# Lợi ích đối với suy luận, tái sử dụng và kiểm thử

**Hàm thuần** (*pure function*) không chỉ là một lựa chọn cú pháp trong lập trình hàm. Nó là cách thiết kế cho phép ta **hiểu một phép tính mà không cần lần theo toàn bộ trạng thái ứng dụng**, **dùng lại cùng quy tắc trong nhiều ngữ cảnh** và **kiểm thử bằng dữ liệu đầu vào/đầu ra rõ ràng**.

Hãy tưởng tượng một hàm tính phí vận chuyển. Nếu nó âm thầm đọc đồng hồ, truy vấn cơ sở dữ liệu, xem một biến cấu hình toàn cục rồi ghi vào lịch sử đơn hàng, người bảo trì phải biết rất nhiều thứ để trả lời câu hỏi: “Vì sao đơn này có phí 20.000 VND?”. Nếu tách việc lấy dữ liệu khỏi phép tính và truyền các giá trị cần thiết thành tham số, câu trả lời có thể chỉ còn phụ thuộc vào **giỏ hàng** và **chính sách phí**.

Bài học này nằm trong chương **Tính thuần khiết** của module **`FUNCTIONAL_PROGRAMMING`**. Mục tiêu là vận dụng tư duy pure function và dữ liệu bất biến để suy luận, hợp thành và kiểm thử phần lõi nghiệp vụ. Các ví dụ viết bằng **Java 17**, nhưng nguyên tắc còn áp dụng cho nhiều ngôn ngữ và mô hình thiết kế phần mềm.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Nêu ba lợi ích chính của hàm thuần: **suy luận cục bộ**, **tái sử dụng theo ngữ nghĩa giá trị** và **kiểm thử độc lập**.
- Dùng tính trong suốt tham chiếu (*referential transparency*) để giải thích vì sao một biểu thức thuần có thể được thay bằng giá trị tương ứng trong phạm vi hợp đồng thích hợp.
- Phân biệt **hàm thuần** với hàm chỉ có kết quả ổn định, method thread-safe, thao tác idempotent hoặc callback được viết bằng lambda.
- Thiết kế kiểu dữ liệu bất biến, truyền phụ thuộc đầu vào tường minh và tách **functional core** khỏi **imperative shell**.
- Dùng lại một phép tính nghiệp vụ trong API HTTP, công việc theo lô, chương trình dòng lệnh và bộ kiểm thử mà không nhân bản quy tắc.
- Viết kiểm thử JUnit 5 cho ví dụ chuẩn, trường hợp biên, ngoại lệ số học và quan hệ biến hình giữa nhiều lần chạy.
- Nhận diện giới hạn của tính thuần: **không tự bảo đảm đúng nghiệp vụ, hiệu năng, tài nguyên, đồng thời hoặc quy luật đại số ngoài miền hợp lệ**.

## 2. Nhắc lại: điều kiện cần của một hàm thuần

Trong mô hình giá trị thông thường, một hàm được xem là thuần khi:

1. **Kết quả được quyết định bởi các giá trị đầu vào đã mô hình hóa.** Với cùng đầu vào hợp lệ, nó cho cùng kết quả theo hợp đồng.
2. **Không có tác dụng phụ có thể quan sát từ bên ngoài phạm vi phép tính.** Nó không tự ý sửa trạng thái dùng chung, ghi file, gửi mạng, thay đổi đầu vào hoặc tiêu thụ một nguồn trạng thái ẩn làm thay đổi hành vi.

Ví dụ:

```java
static long lineAmount(long unitPriceVnd, int quantity) {
    return Math.multiplyExact(unitPriceVnd, (long) quantity);
}
```

Đây là phép tính từ hai giá trị. Nếu miền đầu vào yêu cầu giá không âm và số lượng dương, cần kiểm tra các bất biến đó ở ranh giới hoặc trong kiểu dữ liệu. `Math.multiplyExact` khiến việc tràn số biểu hiện bằng `ArithmeticException` thay vì trả một kết quả sai âm thầm.

Ngược lại:

```java
static long lineAmountAndLog(long unitPriceVnd, int quantity) {
    long amount = Math.multiplyExact(
            unitPriceVnd, (long) quantity
    );

    System.out.println("Computed " + amount);
    return amount;
}
```

Hai method có thể trả **cùng số tiền**, nhưng method thứ hai còn ghi stdout. Nếu thay lời gọi của nó bằng giá trị tiền đã tính, dòng log sẽ biến mất.

Một trường hợp khác:

```java
static long amountFromCatalog(String sku, int quantity) {
    long price = repository.findPrice(sku);
    return Math.multiplyExact(price, (long) quantity);
}
```

Đây là **mã phác họa** với `repository` do ứng dụng cung cấp. Method phụ thuộc trạng thái bên ngoài: cùng `sku` và `quantity`, giá catalog có thể thay đổi; truy vấn cũng có thể lỗi. Nó không phải phép tính thuần chỉ từ hai tham số Java.

### 2.1. Tính thuần nói về hành vi, không phải cú pháp

| Dấu hiệu quan sát | Có đủ để khẳng định pure không? | Vì sao? |
| --- | --- | --- |
| Hai lần gọi trả cùng giá trị | **Không** | Vẫn có thể ghi log, sửa counter, đọc trạng thái tình cờ chưa đổi |
| Method dùng `static` | **Không** | `static` vẫn có thể đọc/ghi biến toàn cục |
| Method dùng lambda hoặc Stream | **Không** | Callback có thể gây I/O hoặc sửa trạng thái |
| Mọi field đều `final` | **Không** | Đối tượng được tham chiếu vẫn có thể mutable |
| Method dùng vòng lặp và biến cục bộ | **Không phủ nhận tính thuần** | Mutation cục bộ không lộ ra ngoài có thể chỉ là chi tiết cài đặt |
| Đầu vào/đầu ra là giá trị bất biến, không có hiệu ứng | **Điều kiện thiết kế thuận lợi** | Dễ giữ hợp đồng và suy luận hơn |
| Method có unit test pass | **Không** | Kiểm thử chỉ bao phủ các hành vi đã kiểm tra |

Ta sẽ không lặp lại toàn bộ lý thuyết về side effect; phần trọng tâm của bài là **những lợi ích thiết kế và kiểm thử đạt được khi giữ được hợp đồng này**.

## 3. Lợi ích thứ nhất: suy luận cục bộ

**Suy luận cục bộ** (*local reasoning*) là khả năng hiểu một phép tính từ **hợp đồng, đầu vào và thân hàm** mà không phải mở mọi service, biến toàn cục hay luồng thực thi khác.

Ví dụ:

```java
static boolean qualifiesForFreeShipping(
        long subtotalVnd,
        long thresholdVnd
) {
    return subtotalVnd >= thresholdVnd;
}
```

Ta có thể trả lời ngay:

- Với `subtotalVnd = 300_000`, `thresholdVnd = 300_000`, kết quả là `true`.
- Thứ tự gọi từ HTTP request, batch job hay unit test không ảnh hưởng tới phép so sánh.
- Không cần mock database hoặc đồng hồ để hiểu kết quả.

Suy luận cục bộ giảm **khối lượng ngữ cảnh phải giữ trong đầu** khi đọc và sửa mã. Càng nhiều phụ thuộc ẩn, người lập trình càng phải xét nhiều khả năng trạng thái bên ngoài.

### 3.1. Số trạng thái cần xem xét thay đổi ra sao?

Xét hai thiết kế:

```text
Thiết kế A:
calculateShipping(cart)
    ├── đọc GLOBAL_POLICY
    ├── đọc CURRENT_USER
    ├── gọi database lấy giá
    ├── kiểm tra Clock.now()
    ├── ghi audit log
    └── trả tiền ship

Thiết kế B:
calculateShipping(pricedCart, shippingPolicy)
    └── tính từ hai giá trị đã xác thực
```

Với thiết kế A, khi kết quả sai ta phải kiểm tra cả cấu hình, phiên đăng nhập, database, thời gian và log. Với thiết kế B, phần phép tính có **ít biến số logic hơn**; lỗi tích hợp được điều tra riêng tại những adapter cung cấp đầu vào.

Điều này không có nghĩa hệ thống B **không có I/O**. I/O vẫn xảy ra, nhưng ở nơi có trách nhiệm rõ. Phần lõi không tự phát sinh thêm phụ thuộc.

### 3.2. Tính trong suốt tham chiếu và phép thay thế

Với hàm thuần:

```java
static int square(int value) {
    return value * value;
}

int total = square(4) + square(5);
```

Trong miền số không gây hiểu nhầm về tràn số:

```text
square(4) + square(5)
= 16 + 25
= 41
```

Ta thay lời gọi bằng **giá trị** mà không làm mất log, thay đổi bộ đếm hay hủy một tương tác với hệ thống khác.

Đây là trực giác của *referential transparency*: thay một biểu thức bằng giá trị tương ứng của nó **không làm thay đổi hành vi có thể quan sát** trong ngữ cảnh đã định nghĩa.

Ngược lại:

```java
static int squareWithAudit(int value) {
    System.out.println("square(" + value + ")");
    return value * value;
}
```

`squareWithAudit(4) + squareWithAudit(5)` vẫn có kết quả số học `41`, nhưng thay các lời gọi bằng hằng số sẽ bỏ đi hai bản ghi stdout. Vì thế **giá trị cuối bằng nhau không đủ** để kết luận phép thay bảo toàn hành vi.

### 3.3. Suy luận theo công thức và bất biến

Một hàm thuần cho phép biến đổi từng bước có lý do:

```java
static long shippingFee(
        long subtotalVnd,
        long freeShippingFromVnd,
        long normalFeeVnd
) {
    return subtotalVnd >= freeShippingFromVnd
            ? 0L
            : normalFeeVnd;
}
```

Nếu đầu vào thỏa:

```text
subtotalVnd >= 0
freeShippingFromVnd >= 0
normalFeeVnd >= 0
```

ta suy ra các bất biến:

- `shippingFee(...) >= 0`.
- Kết quả chỉ thuộc tập `{0, normalFeeVnd}`.
- Khi `subtotalVnd >= freeShippingFromVnd`, phí bằng `0`.
- Nếu thay `normalFeeVnd` nhưng tổng đã đạt ngưỡng, kết quả vẫn bằng `0`.

Đây là các phát biểu hữu ích để viết test hoặc chứng minh thiết kế đúng. Một method lẫn I/O và trạng thái mutable sẽ khó tạo các phát biểu đơn giản như vậy.

## 4. Suy luận giúp refactor, không tự chứng minh đúng nghiệp vụ

Giả sử có hai cách viết phép tính tổng tiền hàng:

```java
static long subtotalLoop(List<Line> lines) {
    long total = 0L;

    for (Line line : lines) {
        total = Math.addExact(
                total,
                Math.multiplyExact(
                        line.unitPriceVnd(),
                        (long) line.quantity()
                )
        );
    }

    return total;
}
```

```java
static long subtotalStream(List<Line> lines) {
    return lines.stream()
            .mapToLong(line -> Math.multiplyExact(
                    line.unitPriceVnd(),
                    (long) line.quantity()
            ))
            .reduce(0L, Math::addExact);
}
```

Các đoạn này minh họa thuật toán với `Line` là kiểu giá trị được định nghĩa ở phần ví dụ hoàn chỉnh. Với danh sách ổn định và các dòng có giá không âm/số lượng dương, hai cách biểu diễn cùng phép tính.

Lợi ích của tính thuần:

1. Có thể đánh giá phép tính qua các giá trị, không lo callback làm mất/trùng giao dịch.
2. Có thể refactor `for` thành pipeline `Stream` mà không phải giữ nguyên trình tự tác dụng phụ.
3. Có thể kiểm tra hai cách bằng cùng tập dữ liệu.
4. Có thể kiểm tra quy luật tổng hợp, với điều kiện phép cộng không tràn và dữ liệu hợp lệ.

Nhưng **pure không tự suy ra correct**. Nếu nghiệp vụ quy định phí miễn khi **tổng sau giảm giá** đạt ngưỡng mà hàm lại xét **tổng trước giảm**, hàm vẫn có thể thuần nhưng **sai chính sách**.

Tương tự, một phép nhân số tiền bị tràn hoặc một quy tắc làm tròn sai có thể được tính hoàn toàn xác định. Tính thuần làm lỗi dễ cô lập hơn, **không thay thế phân tích yêu cầu**.

## 5. Lợi ích thứ hai: tái sử dụng không kèm môi trường thực thi

Một quy tắc nghiệp vụ nên được dùng ở nhiều nơi nếu các nơi đó có **cùng ý nghĩa dữ liệu và chính sách**:

- API HTTP báo giá cho người dùng.
- Batch job tạo báo cáo cuối ngày.
- Công cụ dòng lệnh dùng để kiểm tra dữ liệu.
- Một phép tính mô phỏng trong unit test.
- Một dịch vụ nền hoặc ứng dụng khác sử dụng cùng thư viện domain.

Nếu phép tính tự đọc `HttpServletRequest`, Spring context, repository hoặc thời gian hệ thống, việc tái sử dụng phụ thuộc nhiều vào môi trường.

Nếu chữ ký chỉ nhận giá trị đã được kiểm tra và trả kết quả:

```java
Quote quote(Basket basket, ShippingPolicy policy);
```

thì phần lõi **không cần biết ai gọi nó**.

### 5.1. Tái sử dụng theo hợp đồng dữ liệu

Hình dung các đường đi:

```mermaid
flowchart TD
    A["HTTP Controller"] --> B["Chuẩn bị Basket và Policy"]
    C["Batch Job"] --> B
    D["CLI / Test"] --> B
    B --> E["Pure core: quote(Basket, Policy)"]
    E --> F["Quote bất biến"]
    F --> G["HTTP JSON"]
    F --> H["Báo cáo"]
    F --> I["Assertions"]
```

Ba ngữ cảnh có thể khác nhau về I/O, giao thức và quyền truy cập, nhưng đều gọi **cùng một quy tắc tính**. Khi chính sách được sửa, chỉ cần thay logic trong một nơi và chạy lại bộ kiểm thử của domain.

### 5.2. Tái sử dụng không có nghĩa mọi khác biệt đều phải trừu tượng hóa

Một lỗi thiết kế là biến một quy tắc nhỏ thành framework tổng quát:

```java
interface UniversalPriceEngine<
        A, B, C, D, E, F, G, H
> {
    // Quá nhiều type parameter và chiến lược không cần thiết.
}
```

Không cần làm vậy để nhận lợi ích của hàm thuần. Một method có tên nghiệp vụ rõ, nhận `Basket` và `ShippingPolicy`, thường dễ hiểu hơn một chuỗi `Function<Object,Object>`.

**Mức trừu tượng phải tương xứng với biến thể thực sự cần hỗ trợ.** Dùng generic, interface hoặc hàm bậc cao khi có nhiều phép biến đổi thực sự chia sẻ một mô hình, không phải chỉ để mã trông “functional”.

## 6. Hợp thành các hàm nhỏ có ý nghĩa

Một phép tính lớn thường được chia thành các phép tính nhỏ:

```text
Basket
  ├── subtotal(Basket) → long
  ├── shippingFee(subtotal, Policy) → long
  └── quote(Basket, Policy) → Quote
```

Giả sử:

```java
static long subtotal(Basket basket) { /* ... */ }

static long shippingFee(
        long subtotalVnd,
        ShippingPolicy policy
) { /* ... */ }

static Quote quote(
        Basket basket,
        ShippingPolicy policy
) {
    long base = subtotal(basket);
    long fee = shippingFee(base, policy);
    return new Quote(base, fee, Math.addExact(base, fee));
}
```

Đây là cấu trúc minh họa; phần sau cung cấp chương trình Java 17 hoàn chỉnh.

Khi từng bước thuần, ta có thể kiểm thử riêng:

- `subtotal` kiểm tra tính toán trên từng dòng.
- `shippingFee` kiểm tra ngưỡng miễn phí.
- `quote` kiểm tra kết hợp số tiền.

Không phải mock `subtotal` để test `shippingFee`; hai hàm chỉ tính bằng giá trị. Khả năng hợp thành giúp **chia nhỏ trách nhiệm mà không mất logic liên kết**.

### 6.1. Hàm bậc cao và quy tắc có thể tham số hóa

Một số quy tắc xử lý collection có thể được diễn đạt bằng `Predicate`:

```java
import java.util.List;
import java.util.function.Predicate;

static <T> List<T> select(
        List<T> source,
        Predicate<? super T> rule
) {
    return source.stream().filter(rule).toList();
}
```

Dùng với kiểu dữ liệu miền:

```java
record Product(String sku, long priceVnd) {}

Predicate<Product> affordable =
        product -> product.priceVnd() <= 200_000L;

List<Product> selected = select(products, affordable);
```

Đây là đoạn minh họa với biến `products` có sẵn trong môi trường gọi.

Hàm `select` có thể coi là thuần **khi đầu vào không bị thay đổi trong lúc duyệt và predicate không có tác dụng phụ**. Truyền một callback ghi database hoặc tăng biến đếm dùng chung làm mất lợi ích này.

**Hàm bậc cao không tự bảo đảm tính thuần.** Tính thuần của phép hợp thành phụ thuộc tính thuần của **các thành phần được truyền vào** và quyền sở hữu dữ liệu.

## 7. Ví dụ hoàn chỉnh Java 17: quy tắc báo giá thuần

Đây là mô hình tự chứa, không cần Spring, database hoặc HTTP. Chính sách minh họa:

- Giỏ hàng chứa ít nhất một dòng có mã SKU hợp lệ, giá VND không âm và số lượng dương.
- Tiền hàng bằng tổng `đơn giá × số lượng`.
- Nếu tiền hàng đạt **300.000 VND**, phí vận chuyển là `0`; nếu thấp hơn, phí là **20.000 VND**.
- Tổng báo giá bằng tiền hàng cộng phí vận chuyển.
- Phát hiện tràn `long` bằng phép toán `Exact`.
- Hàm tính không in log, không truy vấn giá, không thay đổi giỏ gốc.

Lưu thành `QuoteRulesDemo.java` và chạy bằng Java 17+:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class QuoteRulesDemo {

    private QuoteRulesDemo() {}

    // Giá trị đầu vào: String + primitive bất biến.
    public record Line(
            String sku,
            long unitPriceVnd,
            int quantity
    ) {
        public Line {
            Objects.requireNonNull(sku, "sku");

            if (sku.isBlank() ||
                    unitPriceVnd < 0L ||
                    quantity <= 0) {
                throw new IllegalArgumentException(
                        "Invalid order line"
                );
            }
        }
    }

    // Phòng vệ ở ranh giới để không giữ List mutable của caller.
    public record Basket(List<Line> lines) {
        public Basket {
            Objects.requireNonNull(lines, "lines");
            lines = List.copyOf(lines);

            if (lines.isEmpty()) {
                throw new IllegalArgumentException(
                        "Basket must not be empty"
                );
            }
        }
    }

    // Chính sách được truyền tường minh; không đọc global config.
    public record ShippingPolicy(
            long freeShippingFromVnd,
            long normalFeeVnd
    ) {
        public ShippingPolicy {
            if (freeShippingFromVnd < 0L ||
                    normalFeeVnd < 0L) {
                throw new IllegalArgumentException(
                        "Invalid shipping policy"
                );
            }
        }
    }

    public record Quote(
            long subtotalVnd,
            long shippingFeeVnd,
            long totalVnd
    ) {}

    // Hàm thuần từ Basket -> long.
    public static long subtotal(Basket basket) {
        Objects.requireNonNull(basket, "basket");

        return basket.lines().stream()
                .mapToLong(line -> Math.multiplyExact(
                        line.unitPriceVnd(),
                        (long) line.quantity()
                ))
                .reduce(0L, Math::addExact);
    }

    // Hàm thuần từ (subtotal, policy) -> shipping fee.
    public static long shippingFee(
            long subtotalVnd,
            ShippingPolicy policy
    ) {
        Objects.requireNonNull(policy, "policy");

        if (subtotalVnd < 0L) {
            throw new IllegalArgumentException(
                    "Subtotal must be non-negative"
            );
        }

        return subtotalVnd >= policy.freeShippingFromVnd()
                ? 0L
                : policy.normalFeeVnd();
    }

    // Hợp thành các phép tính thuần.
    public static Quote quote(
            Basket basket,
            ShippingPolicy policy
    ) {
        long base = subtotal(basket);
        long fee = shippingFee(base, policy);

        return new Quote(
                base,
                fee,
                Math.addExact(base, fee)
        );
    }

    public static void main(String[] args) {
        ShippingPolicy policy =
                new ShippingPolicy(300_000L, 20_000L);

        Basket basket = new Basket(List.of(
                new Line("BOOK", 100_000L, 2),
                new Line("PEN", 40_000L, 1)
        ));

        Quote first = quote(basket, policy);
        Quote second = quote(basket, policy);

        System.out.println(first);
        // Quote[subtotalVnd=240000,
        //       shippingFeeVnd=20000, totalVnd=260000]

        System.out.println(first.equals(second)); // true

        // Cùng phép tính trên bộ dữ liệu mới.
        List<Line> extended = new ArrayList<>(basket.lines());
        extended.add(new Line("BAG", 70_000L, 1));

        Quote larger = quote(new Basket(extended), policy);
        System.out.println(larger);
        // Quote[subtotalVnd=310000,
        //       shippingFeeVnd=0, totalVnd=310000]

        // Basket ban đầu không đổi.
        System.out.println(quote(basket, policy).equals(first));
        // true
    }
}
```

### 7.1. Phân tích các giá trị

| Trường hợp | Subtotal | Phí giao hàng | Tổng |
| --- | ---: | ---: | ---: |
| Hai BOOK, một PEN | 240.000 VND | 20.000 VND | 260.000 VND |
| Thêm một BAG giá 70.000 VND | 310.000 VND | 0 VND | 310.000 VND |
| Đúng ngưỡng 300.000 VND | 300.000 VND | 0 VND | 300.000 VND |

Các giá trị trên được quyết định bởi các dòng hàng và chính sách. Hàm không cần gọi repository để tra cứu SKU, không cần đọc đồng hồ và không gửi thông báo.

### 7.2. Vì sao dùng record và copy?

`Line` và `ShippingPolicy` chỉ chứa `String` và primitive nên dễ dùng như giá trị bất biến.

`Basket` nhận `List<Line>` có thể bắt nguồn từ `ArrayList` mutable. Constructor dùng `List.copyOf` để tách **cấu trúc list** khỏi caller. Nhờ vậy:

```java
List<QuoteRulesDemo.Line> source = new ArrayList<>();

source.add(new QuoteRulesDemo.Line("A", 100_000L, 1));

QuoteRulesDemo.Basket basket =
        new QuoteRulesDemo.Basket(source);

source.add(new QuoteRulesDemo.Line("B", 20_000L, 1));

System.out.println(basket.lines().size()); // 1
```

Nếu `Line` chứa `byte[]` hoặc một object mutable khác, `List.copyOf` **không tự sao chép sâu** các đối tượng ấy. Đây là lý do phải xem xét bất biến ở **mọi cấp của mô hình dữ liệu**.

### 7.3. Giới hạn của mô hình ví dụ

Mô hình chỉ tính **subtotal và shipping**. Nó chưa bao gồm giảm giá, thuế, tỷ giá, khóa giá theo thời gian, phí theo vùng hay làm tròn phức tạp.

Ứng dụng thật phải xác định nguồn giá đáng tin cậy, miền số tiền, chính sách làm tròn và lỗi. `Math.addExact`/`multiplyExact` phát hiện overflow, nhưng không tự khắc phục việc dữ liệu sai hoặc chính sách kinh doanh chưa đủ.

Một hàm thuần đúng **với đặc tả ví dụ** không mặc nhiên là công cụ báo giá sản xuất đã hoàn chỉnh.

## 8. Cùng hàm được dùng ở nhiều ngữ cảnh

Giả sử ứng dụng có các port:

```java
interface Catalog {
    long priceFor(String sku);
}

interface AuditLog {
    void recordQuote(String orderId, QuoteRulesDemo.Quote quote);
}
```

Các giao diện này là **API do ứng dụng định nghĩa**, không phải thành phần có sẵn của Java hay Spring. Chúng đại diện cho hiệu ứng tra cứu giá và ghi lịch sử.

Một use case có thể thực hiện các bước:

```text
HTTP input ───► tra giá qua Catalog
            ──► tạo Basket bất biến
            ──► QuoteRulesDemo.quote(...)
            ──► ghi AuditLog và trả HTTP response

Batch rows ───► tra giá qua Catalog
            ──► tạo Basket bất biến
            ──► QuoteRulesDemo.quote(...)
            ──► lưu báo cáo

Unit test ────► tạo Basket/Policy trực tiếp
            ──► QuoteRulesDemo.quote(...)
            ──► assert
```

**Phép tính báo giá không đổi giữa các ngữ cảnh.** Những khác biệt ở đầu vào, giao thức và lưu trữ thuộc adapter bên ngoài.

Nếu một ngày thay catalog trong bộ nhớ bằng JDBC hoặc REST, quy tắc `quote` không cần biết database driver nào đang được dùng. Nếu thay controller HTTP bằng batch job, phần lõi cũng không thay đổi.

### 8.1. Reuse giúp giới hạn sự trôi lệch nghiệp vụ

Nếu ba nơi tự viết ba hàm tính phí:

```text
HTTP: miễn phí khi subtotal >= 300000
Batch: miễn phí khi subtotal > 300000
CLI: miễn phí khi subtotal >= 250000
```

chúng sẽ bất đồng ở những trường hợp ranh giới.

Dùng lại **một hàm có tên và hợp đồng rõ ràng** giúp giảm việc quy tắc nghiệp vụ trôi lệch giữa những luồng. Tuy nhiên, việc dùng một module chung cũng yêu cầu quản lý phiên bản và tương thích API; không phải tự động bảo đảm mọi ứng dụng đang chạy cùng bản mã.

### 8.2. Tách “sở hữu dữ liệu” khỏi “sở hữu tài nguyên”

- `Basket` và `ShippingPolicy` là dữ liệu; mã gọi có thể tạo và truyền chúng.
- `Catalog` và `AuditLog` là adapter; thành phần bên ngoài quản lý kết nối, giao dịch và vòng đời.
- `QuoteRulesDemo.quote` không sở hữu connection, transaction, thread hoặc file.

Điều này giúp chức năng thuần dễ di chuyển, còn tài nguyên được đóng ở nơi có trách nhiệm rõ.

## 9. Lợi ích thứ ba: kiểm thử trực tiếp, không cần dựng cả hệ thống

Một pure function có **đầu vào rõ, đầu ra rõ**, nên unit test thường chỉ gồm:

```text
Arrange: xây dữ liệu bất biến
Act:     gọi hàm
Assert:  so sánh kết quả hoặc lỗi dự kiến
```

Không cần khởi động Spring, kết nối database, fake clock hay mock HTTP client nếu các phụ thuộc đó **không nằm trong phép tính**.

Với `QuoteRulesDemo`, một test đầu tiên:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import org.junit.jupiter.api.Test;

class QuoteExampleTest {

    @Test
    void quotesSmallBasket() {
        var basket = new QuoteRulesDemo.Basket(List.of(
                new QuoteRulesDemo.Line("BOOK", 100_000L, 2),
                new QuoteRulesDemo.Line("PEN", 40_000L, 1)
        ));

        var policy =
                new QuoteRulesDemo.ShippingPolicy(
                        300_000L, 20_000L
                );

        assertEquals(
                new QuoteRulesDemo.Quote(
                        240_000L, 20_000L, 260_000L
                ),
                QuoteRulesDemo.quote(basket, policy)
        );
    }
}
```

Test mô tả chính sách dễ đọc hơn một test phải cấu hình servlet container và nhiều mock service chỉ để kiểm tra một phép cộng.

### 9.1. Pure code giúp test ít phụ thuộc thứ tự

Với hàm thuần, kết quả của case A không phụ thuộc việc case B đã chạy trước đó. Ta có thể:

- Chạy từng test riêng.
- Đổi thứ tự chạy test.
- Chạy nhiều case đồng thời nếu framework và test fixture phù hợp.
- Sinh thêm dữ liệu kiểm thử có seed.
- Thu nhỏ đầu vào gây lỗi và tái hiện trên máy khác.

Điều kiện là **test cũng không tự chia sẻ trạng thái mutable**. Một bộ test có biến static mutable dùng chung vẫn có thể flaky dù method được test thuần.

### 9.2. Test không cần mock không có nghĩa không cần integration test

Pure core chỉ kiểm chứng phần tính toán. Ứng dụng vẫn cần test:

- Catalog hoặc repository truy vấn đúng.
- JSON/HTTP được phân tích và phản hồi đúng.
- Chính sách cấu hình được tải đúng.
- Transaction và event có ranh giới đúng.
- I/O failure được phân loại phù hợp.
- Dữ liệu ở các tầng được chuyển đổi mà không mất thông tin.

Chiến lược hữu ích là **nhiều test đơn vị cho lõi**, cộng với **integration test tại các ranh giới thật sự có hiệu ứng**. Không nên bỏ integration test chỉ vì các hàm trong domain đều thuần.

## 10. Kiểm thử trường hợp biên và hợp đồng lỗi

Một hàm thuần thường có nhánh dễ kiểm tra bằng dữ liệu biên.

Với `ShippingPolicy(300_000, 20_000)`:

| Subtotal | Kết quả phí | Vì sao |
| ---: | ---: | --- |
| 0 | 20.000 | Chưa đạt ngưỡng; phương thức `shippingFee` chấp nhận 0 |
| 299.999 | 20.000 | Thấp hơn ngưỡng |
| 300.000 | 0 | Đúng ngưỡng được miễn |
| 300.001 | 0 | Cao hơn ngưỡng |
| -1 | `IllegalArgumentException` | Subtotal âm bị từ chối |

Đây là một **decision table** có thể chuyển thẳng thành parameterized tests nếu dự án dùng JUnit Jupiter.

Ví dụ:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class ShippingPolicyTest {

    private static final QuoteRulesDemo.ShippingPolicy POLICY =
            new QuoteRulesDemo.ShippingPolicy(
                    300_000L, 20_000L
            );

    @ParameterizedTest
    @CsvSource({
            "0, 20000",
            "299999, 20000",
            "300000, 0",
            "300001, 0"
    })
    void shippingMatchesThreshold(
            long subtotal,
            long expectedFee
    ) {
        assertEquals(
                expectedFee,
                QuoteRulesDemo.shippingFee(subtotal, POLICY)
        );
    }
}
```

Một hàm thuần có thể được kiểm tra với nhiều dữ liệu vì mỗi case chỉ cần tạo **giá trị**, không cần tái tạo một trạng thái dịch vụ phức tạp.

### 10.1. Kiểm thử ngoại lệ là một phần hợp đồng

Nếu `subtotal` tính với `long`, việc tràn phải được xử lý rõ:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.List;
import org.junit.jupiter.api.Test;

class OverflowTest {

    @Test
    void detectsAmountOverflow() {
        var basket = new QuoteRulesDemo.Basket(List.of(
                new QuoteRulesDemo.Line(
                        "EXPENSIVE",
                        Long.MAX_VALUE,
                        2
                )
        ));

        assertThrows(
                ArithmeticException.class,
                () -> QuoteRulesDemo.subtotal(basket)
        );
    }
}
```

Ở đây không cố nói rằng **ngoại lệ nào cũng chứng minh tính thuần**. Ta đang kiểm tra một đường lỗi được xác định bởi **dữ liệu đầu vào và phép toán**. Nếu lỗi đến từ database hoặc network, nó thuộc ranh giới khác.

## 11. Kiểm thử quan hệ, không chỉ ví dụ có đáp án

Khi một hàm thuần có quy luật toán học hoặc nghiệp vụ rõ, ta có thể kiểm tra **quan hệ giữa nhiều lần gọi** (*metamorphic testing*) hoặc sinh nhiều input để kiểm tra tính chất (*property-based testing*).

Ví dụ `subtotal` với các dòng hàng hợp lệ, tiền không âm và không tràn:

### 11.1. Hoán vị dòng không đổi subtotal

\[
subtotal(permutation(lines))=subtotal(lines)
\]

Điều kiện: cách tính chỉ cộng tiền các dòng, không có chính sách phụ thuộc thứ tự.

```java
import java.util.ArrayList;
import java.util.Collections;

List<QuoteRulesDemo.Line> source = List.of(
        new QuoteRulesDemo.Line("A", 40_000L, 1),
        new QuoteRulesDemo.Line("B", 20_000L, 3)
);

List<QuoteRulesDemo.Line> reversed = new ArrayList<>(source);
Collections.reverse(reversed);

long first = QuoteRulesDemo.subtotal(
        new QuoteRulesDemo.Basket(source)
);

long second = QuoteRulesDemo.subtotal(
        new QuoteRulesDemo.Basket(reversed)
);

// first == second
```

### 11.2. Thêm dòng giá 0 không đổi subtotal

```text
subtotal(lines ++ [Line("FREE", 0, 1)])
    = subtotal(lines)
```

Điều kiện: hàm chỉ tính **tiền hàng**, không cộng phí theo số dòng và không yêu cầu danh sách SKU duy nhất.

### 11.3. Chia một dòng thành hai dòng

Với `quantity >= 2`:

```text
Line(price, quantity)
  tương đương về subtotal với
Line(price, quantity - 1) + Line(price, 1)
```

Đây là một quan hệ giúp phát hiện lỗi nhân số lượng hoặc cộng cố định theo dòng.

### 11.4. Đừng áp dụng luật sai cho toàn bộ Quote

Với `quote` có phí vận chuyển theo ngưỡng:

```text
quote(lines ++ lines)
    KHÔNG nhất thiết bằng 2 * quote(lines)
```

Nguyên nhân: **phí vận chuyển áp dụng theo giỏ**, không phải theo từng dòng. Khi nhân đôi giỏ, ngưỡng miễn phí có thể được vượt qua. Một quan hệ đúng với `subtotal` chưa chắc đúng với `totalVnd`.

**Tính thuần làm quy luật dễ kiểm tra, nhưng không tự tạo ra quy luật hợp lệ.** Quan hệ phải xuất phát từ hợp đồng nghiệp vụ.

## 12. JUnit 5 đầy đủ: kiểm thử giá trị, bất biến và quan hệ

Đoạn kiểm thử sau dùng trực tiếp chương trình `QuoteRulesDemo.java`. Lưu vào `QuoteRulesDemoTest.java` trong nguồn test có JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

import org.junit.jupiter.api.Test;

class QuoteRulesDemoTest {

    private static final QuoteRulesDemo.ShippingPolicy POLICY =
            new QuoteRulesDemo.ShippingPolicy(
                    300_000L, 20_000L
            );

    private static QuoteRulesDemo.Basket basket(
            QuoteRulesDemo.Line... lines
    ) {
        return new QuoteRulesDemo.Basket(List.of(lines));
    }

    @Test
    void givesExpectedQuote() {
        var input = basket(
                new QuoteRulesDemo.Line("BOOK", 100_000L, 2),
                new QuoteRulesDemo.Line("PEN", 40_000L, 1)
        );

        assertEquals(
                new QuoteRulesDemo.Quote(
                        240_000L, 20_000L, 260_000L
                ),
                QuoteRulesDemo.quote(input, POLICY)
        );
    }

    @Test
    void freeShippingIncludesExactThreshold() {
        var input = basket(
                new QuoteRulesDemo.Line("A", 300_000L, 1)
        );

        assertEquals(
                0L,
                QuoteRulesDemo.quote(input, POLICY)
                        .shippingFeeVnd()
        );
    }

    @Test
    void sameValuesProduceSameResult() {
        var input = basket(
                new QuoteRulesDemo.Line("A", 10_000L, 3)
        );

        var first = QuoteRulesDemo.quote(input, POLICY);
        var second = QuoteRulesDemo.quote(input, POLICY);

        assertEquals(first, second);
    }

    @Test
    void basketDefendsAgainstCallerMutations() {
        List<QuoteRulesDemo.Line> mutable = new ArrayList<>();
        mutable.add(new QuoteRulesDemo.Line("A", 50_000L, 1));

        var snapshot = new QuoteRulesDemo.Basket(mutable);
        var before = QuoteRulesDemo.quote(snapshot, POLICY);

        mutable.add(new QuoteRulesDemo.Line("B", 20_000L, 1));

        assertEquals(
                before,
                QuoteRulesDemo.quote(snapshot, POLICY)
        );

        assertEquals(1, snapshot.lines().size());
    }

    @Test
    void reorderingLinesDoesNotChangeSubtotal() {
        List<QuoteRulesDemo.Line> lines = List.of(
                new QuoteRulesDemo.Line("A", 40_000L, 1),
                new QuoteRulesDemo.Line("B", 20_000L, 3),
                new QuoteRulesDemo.Line("C", 5_000L, 2)
        );

        List<QuoteRulesDemo.Line> reversed =
                new ArrayList<>(lines);
        Collections.reverse(reversed);

        assertEquals(
                QuoteRulesDemo.subtotal(
                        new QuoteRulesDemo.Basket(lines)
                ),
                QuoteRulesDemo.subtotal(
                        new QuoteRulesDemo.Basket(reversed)
                )
        );
    }

    @Test
    void addingZeroPriceLineDoesNotChangeQuote() {
        var original = basket(
                new QuoteRulesDemo.Line("A", 100_000L, 2)
        );

        var extended = basket(
                new QuoteRulesDemo.Line("A", 100_000L, 2),
                new QuoteRulesDemo.Line("FREE", 0L, 1)
        );

        assertEquals(
                QuoteRulesDemo.quote(original, POLICY),
                QuoteRulesDemo.quote(extended, POLICY)
        );
    }

    @Test
    void overflowFailsExplicitly() {
        var input = basket(
                new QuoteRulesDemo.Line(
                        "BIG", Long.MAX_VALUE, 2
                )
        );

        assertThrows(
                ArithmeticException.class,
                () -> QuoteRulesDemo.quote(input, POLICY)
        );
    }

    @Test
    void rejectsEmptyBasket() {
        assertThrows(
                IllegalArgumentException.class,
                () -> new QuoteRulesDemo.Basket(List.of())
        );
    }
}
```

Các bài test này minh họa ba mức:

- **Example test:** tổng cụ thể `240_000 + 20_000 = 260_000`.
- **Boundary test:** đúng ngưỡng được miễn phí; giỏ rỗng bị từ chối.
- **Relation test:** đảo thứ tự dòng hoặc thêm dòng giá 0 không đổi phép tính theo hợp đồng.

**Quan trọng:** Test `sameValuesProduceSameResult` chỉ chứng minh hai lời gọi trong test trả bằng nhau; **nó không tự chứng minh hàm thuần**. Cần kết hợp đọc code, xem quyền sở hữu dữ liệu và kiểm tra các hiệu ứng có thể xảy ra.

## 13. Vì sao test của hàm thuần dễ phát hiện và tái hiện lỗi?

Trong một hàm không có trạng thái ngoài, phản ví dụ có thể được mô tả như:

```text
Policy = (freeShippingFrom=300000, normalFee=20000)
Basket = [
  Line("A", 299999, 1)
]

Actual = Quote(..., shippingFee=0, ...)
Expected = Quote(..., shippingFee=20000, ...)
```

Chỉ cần các **giá trị** để tái hiện. Không cần biết lúc đó repository có bản ghi nào, lịch chạy thread ra sao hay người dùng trước đã thao tác gì.

Một test có hệ thống hiệu ứng ẩn có thể cần:

```text
User session + DB state + cache + time zone
+ request order + feature flags + scheduler timing
```

Tách core/shell giúp **đưa phần khó tái hiện vào đúng phạm vi integration test**, còn phần tính toán được kiểm tra thường xuyên bằng test đơn vị nhanh và có tính lặp lại cao.

### 13.1. Thu nhỏ phản ví dụ

Nếu một giỏ 1.000 dòng gây sai, ta có thể thử:

1. Bỏ nửa số dòng mà vẫn giữ lỗi.
2. Giảm số lượng các dòng.
3. Giảm giá trị tiền về những số đơn giản.
4. Giữ lại giỏ nhỏ nhất còn vi phạm hợp đồng.

Đây là tư duy **shrinking** trong property-based testing. Hàm thuần thuận lợi vì việc gọi lại với đầu vào thu nhỏ **không tự làm thay đổi database hoặc bộ đếm nghiệp vụ**.

Tuy vậy, khi sinh dữ liệu phải duy trì tiền đề: giá không âm, số lượng dương, danh sách không rỗng, tránh overflow nếu quy luật chỉ áp dụng trong miền không tràn.

## 14. Test doubles có chỗ đứng, nhưng không thay thế thiết kế

Với một service vừa lấy giá vừa tính tiền:

```java
class QuoteService {
    Quote quote(String orderId) {
        Order order = repository.load(orderId);
        // ... tính tiền từ giá đang lưu...
        return result;
    }
}
```

Các kiểu ở đây chỉ minh họa một use case có repository. Để test, ta có thể phải fake/mock repository. Điều đó hợp lý với **integration boundary** hoặc **application service**.

Nhưng nếu muốn test **quy tắc tính phí**, không nên bắt test phải mock từng lời gọi repository. Hãy tách:

```java
Quote quote(Basket basket, ShippingPolicy policy);
```

rồi kiểm tra trực tiếp dữ liệu.

### 14.1. Một khuyến nghị về cấu trúc kiểm thử

| Phạm vi test | Đối tượng chính | Có cần Spring/DB/network không? |
| --- | --- | --- |
| Unit test pure core | `subtotal`, `shippingFee`, `quote` | **Không** |
| Unit test application service | Điều phối adapter và core | Fake/stub port là đủ trong nhiều trường hợp |
| Integration test repository | Truy vấn, mapping, transaction | Thường cần hạ tầng phù hợp |
| HTTP/component test | Serialization, validation, mã lỗi | Cần môi trường adapter hoặc test slice |
| End-to-end test | Luồng ứng dụng hoàn chỉnh | Cần các thành phần đủ đại diện |

Đừng đánh giá chất lượng test bằng **số mock** hoặc **số dòng cấu hình**. Mục tiêu là mỗi test chứng minh một hợp đồng đúng mức trừu tượng.

## 15. Hàm thuần và memoization: tái sử dụng kết quả tính toán

Nếu một hàm thuần chỉ phụ thuộc vào các giá trị đầu vào, **lưu kết quả theo khóa đầu vào** có thể bảo toàn ngữ nghĩa giá trị.

Ví dụ:

```java
static long square(int n) {
    return (long) n * n;
}
```

Một cache:

```java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

final class SquareMemo {
    private final ConcurrentMap<Integer, Long> cache =
            new ConcurrentHashMap<>();

    long square(int value) {
        return cache.computeIfAbsent(
                value,
                n -> (long) n * n
        );
    }
}
```

Theo ngữ nghĩa kết quả, `square(5)` là `25` dù tính trực tiếp hay lấy từ cache. Nhưng cần phân biệt:

- **Phép tính gốc `n → n²`** là thuần.
- **Cache** có mutable state nội bộ và chi phí heap/GC; nó chỉ tương đương về kết quả khi trạng thái cache không làm thay đổi hợp đồng giá trị và không bị lộ.
- Nếu cache là đối tượng được chia sẻ, vẫn phải xem xét thread-safety và vòng đời.
- Nếu hàm gốc đọc đồng hồ hoặc database, caching có thể làm dữ liệu cũ tồn tại lâu hơn; nó **không tự làm hàm gốc trở thành thuần**.

Dùng memoization khi phép tính đủ tốn kém, đầu vào có khóa ổn định và lợi ích đo được lớn hơn chi phí lưu trữ. Không nên đưa cache vào mọi hàm chỉ vì hàm đó thuần.

### 15.1. Tái sử dụng giá trị không đồng nghĩa mọi phép gọi có thể bỏ đi

Theo mô hình giá trị, một phép tính thuần có thể được tính lại, đổi chỗ hoặc memoize mà không đổi ý nghĩa đầu ra. Nhưng Java thực tế còn có **ngoại lệ, tài nguyên và hiệu năng**, nên tối ưu hóa phải giữ đúng các điều kiện quan sát được của hệ thống.

Ví dụ `Math.addExact` có thể ném ngoại lệ khi overflow. Nếu chuyển các phép tính sang thứ tự khác, ta phải bảo đảm đường lỗi và hợp đồng số học tương đương trong miền được phép. Không được giả định mọi biểu thức số học Java tự động tuân theo tất cả các quy luật đại số của số nguyên vô hạn.

## 16. Hàm thuần và xử lý song song

Một lợi ích quan trọng khác là giảm **xung đột do trạng thái chia sẻ**.

Với các biến đổi thuần:

```java
List<Integer> values = List.of(1, 2, 3, 4, 5);

List<Integer> doubled = values.parallelStream()
        .map(n -> n * 2)
        .toList();

System.out.println(doubled); // [2, 4, 6, 8, 10]
```

Vì `map(n -> n * 2)` không sửa biến ngoài và `List` nguồn có encounter order, việc tính các phần tử trên những worker khác nhau không làm thay đổi **giá trị danh sách kết quả** do `toList()` bảo toàn encounter order.

Ngược lại:

```java
List<Integer> result = new ArrayList<>();

// Không an toàn: nhiều callback cùng sửa ArrayList.
// values.parallelStream().forEach(
//         n -> result.add(n * 2)
// );
```

Đây là side effect lên mutable state chia sẻ. Kết quả có thể mất phần tử, sai thứ tự hoặc bị lỗi do race condition.

**Nhưng tính thuần không tự bảo đảm parallel luôn nhanh hơn**. Phải xét kích thước dữ liệu, chi phí chia/gộp, số worker, bộ nhớ và đặc tính của phép giảm.

### 16.1. Tính kết hợp của phép gộp vẫn quan trọng

`Stream.reduce` yêu cầu phép gộp phù hợp với những điều kiện đại số nhất định khi muốn kết quả độc lập cách phân chia.

Với dữ liệu số **không tràn**:

```java
long sum = values.parallelStream()
        .mapToLong(Integer::longValue)
        .reduce(0L, Long::sum);
```

Phép cộng số nguyên có phần tử đơn vị `0` và tính kết hợp trong mô hình số học thích hợp. Nhưng phép trừ hoặc phép nối có thứ tự khác không thể thay vào bất cứ chỗ nào rồi kỳ vọng cùng kết quả.

Với `double`, thứ tự cộng khác có thể làm kết quả sai khác do làm tròn. Vì thế **callback thuần là điều kiện thuận lợi**, không phải toàn bộ điều kiện để mọi phép thu thập song song có kết quả giống bit-for-bit.

## 17. Lợi ích khi xử lý lỗi và bảo trì

Tách hàm thuần giúp định vị nguyên nhân:

```mermaid
flowchart TD
    A["Báo giá sai"] --> B{"Giá/pricing policy đầu vào đúng chưa?"}
    B -->|Chưa| C["Kiểm tra adapter, cấu hình, nguồn dữ liệu"]
    B -->|Rồi| D["Chạy lại pure core với input ghi nhận"]
    D --> E{"Pure core tính đúng hợp đồng?"}
    E -->|Không| F["Sửa quy tắc và thêm test phản ví dụ"]
    E -->|Có| G["Kiểm tra mapping/hiển thị và hiệu ứng bên ngoài"]
```

Khi có một đầu vào tái hiện được, ta không nhất thiết phải dựng lại toàn bộ môi trường lỗi để sửa logic. Đặc biệt trong bug report, có thể lưu một **snapshot dữ liệu không nhạy cảm** hoặc giá trị đã ẩn danh để kiểm tra lại.

Tuy nhiên, không nên log nguyên thông tin người dùng/giá bí mật vào testcase hay báo cáo lỗi; dữ liệu tái hiện cần tuân thủ chính sách bảo vệ dữ liệu.

### 17.1. Truyền phụ thuộc làm test ổn định hơn

Một quy tắc có thời gian:

```java
static boolean stillValid(
        java.time.Instant expiresAt,
        java.time.Instant checkedAt
) {
    return checkedAt.isBefore(expiresAt);
}
```

Test có thể tạo hai `Instant` cố định và kiểm tra biên. Nếu hàm gọi `Instant.now()` bên trong, kết quả test có thể phụ thuộc thời điểm chạy và dễ flaky gần mốc hết hạn.

Tương tự, để kiểm tra lựa chọn ngẫu nhiên, có thể **truyền giá trị đã sinh hoặc seed/mô hình random rõ ràng** ở ranh giới, thay vì dùng `Math.random()` trong lõi nghiệp vụ.

### 17.2. Regression test của pure function có chi phí thấp

Một bug được tái hiện bằng cặp `(input, expected)` có thể được lưu làm regression test. Khi refactor, test chỉ cần chạy trên đầu vào đó.

Lợi ích đặc biệt rõ khi hệ thống có nhiều tích hợp bên ngoài: số lượng business rules tăng không nhất thiết kéo theo số lượng test phải dựng database đầy đủ tăng tương ứng.

Đổi lại, các **luồng tích hợp quan trọng** vẫn cần test riêng; nếu mapping đầu vào từ HTTP sang `Basket` sai, unit test của `quote` sẽ không tự phát hiện.

## 18. Những đánh đổi không được bỏ qua

Viết hàm thuần không có nghĩa mọi kiến trúc đều nên tách thành hàng trăm method nhỏ.

### 18.1. Truyền quá nhiều tham số

Một method có hàng chục tham số nguyên thủy:

```java
calculate(a, b, c, d, e, f, g, h, i);
```

có thể khó dùng đúng dù không có side effect.

Hãy nhóm các **khái niệm nghiệp vụ có liên quan** thành kiểu giá trị:

```java
record ShippingPolicy(
        long freeShippingFromVnd,
        long normalFeeVnd
) {}
```

Không cần biến mọi nhóm tham số thành framework cấu hình phức tạp; dùng record khi chúng thực sự tạo thành **một đơn vị ý nghĩa**.

### 18.2. Copying và allocation có chi phí

`List.copyOf` và các cấu trúc immutable giúp quản lý quyền sở hữu nhưng có thể phát sinh chi phí sao chép/tham chiếu và bộ nhớ. Với dữ liệu lớn, cần xem chiến lược snapshot, cấu trúc bền vững (*persistent data structures*), phân trang hoặc streaming.

Không nên đổi tính đúng thành tốc độ bằng cách trả lại một mutable list được chia sẻ mà không xác định rõ ai được phép sửa. Hãy đo và tối ưu ở ranh giới có kiểm soát.

### 18.3. Không thể loại bỏ mọi tác dụng phụ

Chương trình thật vẫn cần:

- Đọc file, database và API.
- Ghi dữ liệu và gửi thông báo.
- Đọc thời gian, nguồn ngẫu nhiên.
- Điều phối transaction, thread và resource cleanup.

Mục tiêu **không phải “không có I/O trong toàn bộ ứng dụng”**, mà là **tác dụng phụ rõ ràng và được quản lý tại ranh giới phù hợp**.

### 18.4. Hàm thuần có thể không tổng quát hoặc không kết thúc

Một hàm đệ quy thuần vẫn có thể tràn call stack. Một thuật toán thuần vẫn có thể có độ phức tạp thời gian quá tệ. Một phép tính thuần vẫn có thể trả sai vì chính sách sai hoặc tràn số.

Khi chọn thiết kế, cần xem độc lập:

| Tiêu chí | Câu hỏi |
| --- | --- |
| **Purity** | Có tác dụng phụ/đầu vào ẩn không? |
| **Correctness** | Có đúng đặc tả nghiệp vụ không? |
| **Termination** | Có kết thúc trong miền dữ liệu đã cho không? |
| **Resource usage** | Thời gian, stack, heap và I/O có chấp nhận được không? |
| **Operability** | Có quan sát lỗi, log, trace, retry và cleanup đúng chỗ không? |
| **Security/privacy** | Dữ liệu có được xác thực và bảo vệ ở ranh giới không? |

Pure function giải quyết tốt nhất trục **khả năng suy luận bằng giá trị** và hỗ trợ những trục khác, chứ không tự thay thế chúng.

## 19. Các hiểu lầm thường gặp

**“Hàm thuần chỉ để code trông gọn.”** Không. Giá trị lớn là hợp đồng về đầu vào/đầu ra và hiệu ứng, giúp hiểu, kiểm tra và dùng lại.

**“Một method trả cùng giá trị hai lần thì chắc chắn pure.”** Không. Nó vẫn có thể ghi log, sửa biến chia sẻ hoặc đọc cấu hình ngoài.

**“Pure nghĩa là không được dùng vòng lặp hay biến cục bộ.”** Không nhất thiết. Mutation cục bộ không bị lộ ra ngoài có thể giữ nguyên ngữ nghĩa giá trị thuần.

**“Hàm thuần không cần bất kỳ kiểu dữ liệu bất biến nào.”** Có thể dùng với dữ liệu được quản lý quyền sở hữu chặt chẽ, nhưng kiểu giá trị bất biến giúp giữ hợp đồng và tránh aliasing dễ hơn nhiều.

**“Record Java mặc định bất biến sâu.”** Sai. Record có thể chứa mảng hoặc danh sách mutable; cần xem constructor, defensive copy và loại phần tử.

**“Viết logic bằng lambda thì callback sẽ thuần.”** Sai. Lambda có thể gọi repository hoặc sửa trạng thái.

**“Tái sử dụng nghĩa là phải tạo một abstraction generic lớn.”** Sai. Hàm có tên miền nghiệp vụ rõ thường có thể dùng lại mà không cần framework riêng.

**“Unit test pure core đủ chứng minh cả hệ thống đúng.”** Không. Adapter, database, giao thức HTTP, transaction và mapping vẫn phải được kiểm thử.

**“Test hai lần cùng input cùng output chứng minh không có side effect.”** Không. Phải xét cả trạng thái bên ngoài và các dependency ẩn.

**“Hàm thuần tự chạy song song an toàn và nhanh hơn.”** Không. Nguồn mutable, phép gộp, chi phí điều phối và giới hạn tài nguyên vẫn quan trọng.

**“Memoization luôn làm hàm nhanh hơn.”** Không. Cache có overhead, giới hạn bộ nhớ và chính sách invalidation; cần đo nhu cầu thực tế.

**“Hàm thuần luôn đúng nghiệp vụ.”** Không. Một công thức sai vẫn có thể thuần và xác định.

**“Có `Math.addExact` nghĩa là mọi phép tính số tiền đã an toàn.”** Không. Nó chỉ phát hiện một kiểu overflow; vẫn cần quy tắc giá, làm tròn, tiền tệ và chính sách lỗi.

**“Có thể nhân đôi toàn bộ giỏ rồi nhân đôi tổng Quote.”** Không nếu tổng có phí một lần theo giỏ hoặc ngưỡng miễn phí; chỉ dùng quan hệ biến hình phù hợp hợp đồng.

**“Tách core/shell là bỏ hết I/O.”** Không. I/O được đặt ở shell, không biến mất.

## 20. Bài tập vận dụng

### Bài 1 — Phân biệt ổn định và thuần

Cho:

```java
static final java.util.concurrent.atomic.AtomicInteger calls =
        new java.util.concurrent.atomic.AtomicInteger();

static int a(int x) {
    return x * 2;
}

static int b(int x) {
    calls.incrementAndGet();
    return x * 2;
}
```

Hãy giải thích vì sao `a(5)` và `b(5)` cùng trả `10` nhưng chỉ `a` là ứng viên thuần. Viết một test kiểm tra `calls` thay đổi khi gọi `b`.

### Bài 2 — Suy luận cục bộ

Với `shippingFee(subtotal, policy)`, hãy liệt kê toàn bộ dữ liệu cần biết để tính phí. Nếu thay policy từ `freeShippingFrom = 300_000` thành `400_000`, vì sao kết quả của giỏ `350_000` thay đổi mà không cần xét database hay đồng hồ?

### Bài 3 — Thay biểu thức bằng giá trị

Tính `square(6) + square(8)`. Nếu `square` là hàm thuần, giải thích vì sao có thể thay bằng hai số tương ứng. Thêm logging vào `square` và nêu hành vi nào bị mất khi thay lời gọi.

### Bài 4 — Chia trách nhiệm giữa core và shell

Một method Spring vừa đọc đơn hàng từ repository, vừa kiểm tra giá hiện hành, vừa tính phí vận chuyển và ghi log. Hãy thiết kế:

1. Một adapter lấy `Basket` và `ShippingPolicy`.
2. Hàm thuần tính `Quote`.
3. Một application service ghi log và trả kết quả.
4. Bộ test logic không cần Spring context.

Nêu rõ những phụ thuộc nào không được xuất hiện trong core.

### Bài 5 — Tái sử dụng qua ba giao diện

Một quy tắc báo giá được dùng cho REST API, batch report và CLI. Thiết kế cách mỗi nơi chuẩn bị đầu vào, gọi cùng `QuoteRulesDemo.quote` và định dạng đầu ra khác nhau. Nêu rủi ro nếu cả ba nơi copy-paste công thức phí.

### Bài 6 — Tính bất biến của Basket

Tạo một `ArrayList<Line>`, truyền vào constructor `Basket`, rồi thêm một dòng vào list gốc. `Basket.lines()` có thay đổi không? Vì sao `List.copyOf` chưa đủ nếu `Line` chứa một đối tượng mutable bên trong?

### Bài 7 — Kiểm thử biên

Viết JUnit 5 test cho `ShippingPolicy(300_000, 20_000)` với subtotal:

- `299_999`.
- `300_000`.
- `300_001`.
- `-1`.

Phân biệt đường trả giá trị và đường lỗi. Tại sao kiểm thử chỉ với subtotal `500_000` có thể bỏ sót lỗi dùng dấu `>` thay `>=`?

### Bài 8 — Quan hệ biến hình

Với `subtotal`, chọn hai quan hệ:

1. Đảo thứ tự dòng không đổi tổng.
2. Thêm dòng có giá `0` không đổi tổng.

Viết mã tạo follow-up input và dùng `assertEquals` so sánh hai lần chạy. Nêu precondition chống overflow và side effect.

### Bài 9 — Quan hệ sai với phí vận chuyển

Một người đề xuất: “Nếu nhân đôi số dòng hàng thì tổng Quote cũng nhân đôi”. Hãy đưa ra một giỏ có subtotal dưới `300_000` nhưng khi nhân đôi đạt ngưỡng, rồi tính kết quả hai phía. Giải thích vì sao MR đúng với `subtotal` nhưng sai với `quote.totalVnd`.

### Bài 10 — Pure core và kiểm thử luồng tích hợp

Một test unit của `quote` pass, nhưng người dùng vẫn nhận phí sai vì controller đọc nhầm `unitPriceVnd` từ JSON. Lỗi nằm ở đâu? Thiết kế một test ở ranh giới HTTP để bổ sung, không cố sửa pure function đang đúng.

### Bài 11 — Local mutation và thread safety

So sánh:

```java
long sumA(List<Long> values) {
    long result = 0;
    for (long x : values) result += x;
    return result;
}

long sumB(List<Long> values) {
    sharedCounter.addAndGet(values.size());
    return values.stream().mapToLong(Long::longValue).sum();
}
```

Giả sử `sharedCounter` là một `AtomicLong` và danh sách đầu vào ổn định. Phép nào có observable side effect? Thread-safety của `AtomicLong` có biến phép thứ hai thành pure không? Nếu cần bảo vệ overflow thì nên thay `+=` và `sum()` bằng chính sách số học nào?

### Bài 12 — Memoization và dữ liệu ngoài

Có nên cache vô thời hạn kết quả của `square(x)` và kết quả của `loadPriceFromDatabase(sku)` theo cùng cách không? Hãy giải thích khác biệt giữa **tính bất biến của giá trị tính toán** và **tính mới của dữ liệu bên ngoài**; đề xuất cách quản lý cache nếu giá sản phẩm có thể thay đổi.

### Bài 13 — Tìm một phản ví dụ nhỏ

Một phiên bản lỗi của `shippingFee` dùng `subtotal > threshold` thay vì `>=`. Hãy tìm đầu vào nhỏ nhất về ý nghĩa nghiệp vụ khiến hai implementation khác nhau, biến nó thành regression test và giải thích vì sao một test tại đúng ranh giới có giá trị hơn hàng trăm case ngẫu nhiên ở xa ngưỡng.

### Bài 14 — Review tính thuần

Một method chỉ có các field `final`, gọi `Clock.instant()` và trả một `record` bất biến. Hãy phân tích:

- Đầu ra có thể phụ thuộc thời gian không?
- `final` có bảo đảm phương thức thuần không?
- Nên đặt việc đọc clock ở đâu?
- Test nào kiểm tra được chính sách thời gian mà không bị flaky?

### Câu hỏi tự kiểm tra

**Vì sao tính thuần giúp suy luận, tái sử dụng và kiểm thử, nhưng không bảo đảm toàn bộ ứng dụng đúng?**

**Vì nó làm phép tính phụ thuộc vào các giá trị đầu vào rõ ràng và loại bỏ hiệu ứng ẩn ở phần lõi.** Ta có thể thay thế biểu thức theo hợp đồng, dùng cùng quy tắc ở nhiều ngữ cảnh và kiểm thử trực tiếp bằng dữ liệu. Tuy nhiên, đặc tả có thể sai, adapter có thể truyền dữ liệu sai, hạ tầng có thể lỗi, và thuật toán vẫn có thể tràn số hoặc cạn tài nguyên.

## 21. Tổng kết

**Lợi ích cốt lõi của pure function không phải chỉ là code ngắn hoặc “trông giống toán học”.** Nó thay đổi cách chúng ta thiết kế và bảo trì phần mềm:

1. **Suy luận:** đầu vào và hiệu ứng được làm rõ, nên có thể giải thích hành vi cục bộ, áp dụng phép thay thế trong ngữ cảnh phù hợp và kiểm tra các bất biến.
2. **Tái sử dụng:** cùng quy tắc có thể được gọi từ HTTP, batch, CLI hoặc test mà không bị buộc vào framework, clock, repository hay tài nguyên cụ thể.
3. **Kiểm thử:** dữ liệu và kết quả rõ ràng giúp viết test nhanh, tái hiện lỗi bằng phản ví dụ nhỏ, kiểm tra ranh giới và quan hệ giữa nhiều lần chạy.

Khi áp dụng vào hệ thống thật, hãy dùng **dữ liệu bất biến** làm ranh giới, đưa giá trị cần thiết thành **tham số**, giữ **tác dụng phụ trong imperative shell**, và chỉ tạo abstraction khi có nhu cầu tái sử dụng thật. Điều quan trọng không phải loại bỏ mọi trạng thái của ứng dụng, mà là **giữ phép tính dễ hiểu, dễ chứng minh và dễ kiểm thử trong một hợp đồng đủ rõ**.
