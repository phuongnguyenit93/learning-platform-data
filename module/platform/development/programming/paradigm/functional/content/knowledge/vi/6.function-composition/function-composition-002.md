# Hướng hợp thành và cách đọc một chuỗi phép biến đổi

Hãy hình dung một đơn hàng thô cần đi qua bốn bước: **chuẩn hóa mã sản phẩm → kiểm tra và chuyển kiểu dữ liệu → tính tiền → tạo dòng hiển thị**. Ta có thể viết bốn lời gọi lồng nhau hoặc kết nối chúng thành một hàm duy nhất. Cả hai đều là *hợp thành hàm* (*function composition*), nhưng cách **đọc thứ tự**, **kiểm tra kiểu ở ranh giới** và **hiểu lúc nào hàm thực sự chạy** rất dễ bị nhầm.

Đặc biệt, Java có cả hai phương thức `Function.andThen` và `Function.compose`:

```java
f.andThen(g)  // Thực hiện f trước, sau đó g.
f.compose(g)  // Thực hiện g trước, sau đó f.
```

Chúng **không phải hai tên gọi hoán đổi cho nhau**. Học đúng hướng hợp thành giúp ta đọc pipeline từ dữ liệu đầu vào đến kết quả, viết refactor không đảo ngược bước xử lý và đặt lỗi vào đúng nơi.

Bài thuộc chương **Hợp thành hàm** của module **`FUNCTIONAL_PROGRAMMING`**, trong hành trình học tư duy lập trình hàm ở mức mô hình ngôn ngữ: *pure function*, dữ liệu bất biến, hàm bậc cao, hợp thành, đệ quy, *lazy evaluation*, tác dụng phụ và những khái niệm như Functor/Monad. Nội dung dùng **Java 17** để minh họa, đồng thời giữ mô hình chung áp dụng được cho nhiều ngôn ngữ.

Trọng tâm không phải biến mọi phương thức thành một chuỗi lambda dài. Trọng tâm là **đọc đúng luồng giá trị, biết chiều hợp thành, thấy ranh giới lỗi và chọn cách trình bày đủ rõ để người khác bảo trì**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích ý nghĩa của ký hiệu `g ∘ f` và vì sao phép `f` phải được thực hiện **trước** `g`.
- Phân biệt chính xác `f.andThen(g)` và `f.compose(g)` trong Java, kể cả khi thứ tự biến đổi ảnh hưởng kết quả.
- Theo dấu một pipeline `A → B → C → D` bằng **giá trị và kiểu ở từng bước**.
- Chuyển lời gọi lồng nhau thành chuỗi `andThen` và chuyển lại thành `compose` mà không đảo thứ tự thực thi.
- Sử dụng `Function.identity()`, `andThen`, `compose` và method reference để tạo các chuỗi biến đổi có tên.
- Diễn giải luật **hàm đồng nhất** và **tính kết hợp** của phép hợp thành, cùng những tiền đề khi dùng để refactor mã Java.
- Phân biệt hợp thành hàm trực tiếp với `Stream.map`, `Optional.map`, `Optional.flatMap` và `CompletableFuture.thenCompose`.
- Giải thích vì sao một pipeline không tự trở thành thuần nếu callback đọc trạng thái, ghi log hoặc làm I/O.
- Thiết kế xử lý lỗi đầu vào mà không biến lỗi thành một giá trị rỗng không rõ nguyên nhân.
- Viết chương trình Java 17 cùng các kiểm thử JUnit 5 xác nhận **hai hướng biểu diễn cho cùng thứ tự biến đổi**.

## 2. Hợp thành là nối các phép biến đổi thành một phép biến đổi

Giả sử có hai hàm:

\[
f:A\rightarrow B
\]

\[
g:B\rightarrow C
\]

Đầu ra của `f` có kiểu `B`, đúng với đầu vào của `g`. Ta tạo hàm mới:

\[
g\circ f:A\rightarrow C
\]

với định nghĩa:

\[
(g\circ f)(x)=g(f(x))
\]

**Điều quan trọng:** ta **viết** `g ∘ f` nhưng **chạy** `f` trước, `g` sau.

Ví dụ cụ thể:

```java
import java.util.function.Function;

Function<String, String> strip = String::strip;
Function<String, Integer> length = String::length;
```

Với chuỗi `"  BOOK  "`:

```text
"  BOOK  "
    │ strip
    ▼
"BOOK"
    │ length
    ▼
4
```

Trong ký hiệu toán học:

\[
length\circ strip
\]

Trong Java, có thể viết:

```java
Function<String, Integer> pipeline =
        strip.andThen(length);

System.out.println(
        pipeline.apply("  BOOK  ")
); // 4
```

Hoặc biểu diễn bằng `compose`:

```java
Function<String, Integer> samePipeline =
        length.compose(strip);
```

Hai cách xây **cùng thứ tự xử lý giá trị**:

```text
Đầu vào → strip → length → kết quả
```

### 2.1. Ba thứ tự không nên đánh đồng

| Khái niệm | Ý nghĩa |
| --- | --- |
| **Thứ tự viết tên trong toán học** | `g ∘ f` |
| **Thứ tự thực thi trên dữ liệu** | `f` rồi `g` |
| **Thứ tự viết với `andThen`** | `f.andThen(g)` |
| **Thứ tự viết với `compose`** | `g.compose(f)` |

Đây là một trong những nguồn nhầm lẫn phổ biến nhất khi chuyển từ biểu thức toán học sang Java.

## 3. `andThen`: đọc từ trái sang phải

Với:

```java
Function<Integer, Integer> addThree =
        x -> x + 3;

Function<Integer, Integer> doubleValue =
        x -> x * 2;
```

`andThen` cho ta:

```java
Function<Integer, Integer> firstAddThenDouble =
        addThree.andThen(doubleValue);

int result = firstAddThenDouble.apply(4);

System.out.println(result); // 14
```

Từng bước:

```text
Input: 4

Bước 1: addThree(4) = 7
Bước 2: doubleValue(7) = 14

Output: 14
```

Cách hiểu tên method là rất trực tiếp:

> “Làm việc hiện tại, **rồi** làm việc tiếp theo.”

Nếu `f:A→B` và `g:B→C`, thì:

```java
f.andThen(g)
```

trả về một `Function<A,C>`. Khi gọi `apply(x)`, nó tương đương về giá trị với `g.apply(f.apply(x))` trên miền hợp lệ.

### 3.1. andThen không bắt buộc giữ nguyên kiểu

Ví dụ:

```java
Function<String, Integer> countLetters =
        String::length;

Function<Integer, Boolean> isEven =
        number -> number % 2 == 0;

Function<String, Boolean> hasEvenLength =
        countLetters.andThen(isEven);
```

Đường kiểu:

```text
String --countLetters--> Integer --isEven--> Boolean
```

Java kiểm tra sự khớp kiểu tại thời điểm biên dịch. Nếu bước sau đòi một kiểu mà bước trước không cung cấp được, ta cần thay một trong hai bước hoặc thêm phép biến đổi thực sự — không dùng `Object` và ép kiểu tùy tiện để che lỗi mô hình.

### 3.2. Chia pipeline dài theo tên miền

```java
Function<String, String> strip = String::strip;

Function<String, String> uppercase =
        text -> text.toUpperCase(java.util.Locale.ROOT);

Function<String, Integer> length = String::length;

Function<String, Integer> pipeline =
        strip.andThen(uppercase).andThen(length);
```

Có thể đọc:

```text
String input
    → strip
    → uppercase
    → length
    → Integer output
```

Nếu chuỗi dài, hãy đặt tên cho **bước nghiệp vụ** hoặc cho **nhóm bước có một hợp đồng** thay vì giữ tất cả trong một biểu thức hơn mười lời gọi.

## 4. `compose`: đọc theo cấu trúc “hàm bên ngoài”

Với cùng hai hàm:

```java
Function<Integer, Integer> addThree =
        x -> x + 3;

Function<Integer, Integer> doubleValue =
        x -> x * 2;
```

`compose` có cách hiểu:

> “Trước khi gọi hàm hiện tại, hãy chạy hàm được truyền vào.”

```java
Function<Integer, Integer> firstDoubleThenAdd =
        addThree.compose(doubleValue);

System.out.println(
        firstDoubleThenAdd.apply(4)
); // 11
```

Từng bước:

```text
Input: 4

Bước 1: doubleValue(4) = 8
Bước 2: addThree(8) = 11

Output: 11
```

Theo định nghĩa:

```text
addThree.compose(doubleValue)
    = x -> addThree(doubleValue(x))
```

### 4.1. Đừng đảo nghĩa của compose vì đọc tên từ trái sang phải

Trong Java:

```java
f.compose(g)
```

**không** có nghĩa “`f` rồi `g`”. Nó có nghĩa “`g` rồi `f`”.

Trong khi:

```java
f.andThen(g)
```

có nghĩa “`f` rồi `g`”.

Bảng minh họa với `x=4`:

| Biểu thức | Bước đầu | Bước sau | Kết quả |
| --- | --- | --- | ---: |
| `addThree.andThen(doubleValue)` | `4+3=7` | `7×2` | **14** |
| `addThree.compose(doubleValue)` | `4×2=8` | `8+3` | **11** |
| `doubleValue.andThen(addThree)` | `4×2=8` | `8+3` | **11** |
| `doubleValue.compose(addThree)` | `4+3=7` | `7×2` | **14** |

Đây là ví dụ được chọn cố ý để chứng minh **thứ tự ảnh hưởng kết quả**. Nếu chỉ lấy hai hàm đều cộng hằng số, hai biểu thức có thể tình cờ cho cùng giá trị, khiến việc học sai hướng khó bị phát hiện.

## 5. Hai cách viết tương đương về hướng

Giả sử:

\[
f:A\rightarrow B,\quad
g:B\rightarrow C,\quad
h:C\rightarrow D
\]

Ta muốn chạy **`f` rồi `g` rồi `h`**.

Cách đọc thuận chiều dữ liệu:

```java
f.andThen(g).andThen(h)
```

Cách đọc theo các hàm bao ngoài:

```java
h.compose(g).compose(f)
```

Cách gọi lồng nhau:

```java
h.apply(g.apply(f.apply(input)))
```

Tất cả có cùng đường giá trị:

```mermaid
flowchart LR
    A["A: input"] -->|"f"| B["B"]
    B -->|"g"| C["C"]
    C -->|"h"| D["D: output"]
```

### 5.1. Quy tắc ghi nhớ

- **`andThen`:** viết các bước **theo thứ tự chạy**.
- **`compose`:** hàm gọi ở ngoài nằm **bên trái**, nên khi nhìn chuỗi các `compose` thường phải đi **từ phải sang trái** để tìm bước chạy đầu tiên.
- **Ký hiệu toán học `h ∘ g ∘ f`:** áp dụng hàm ở **bên phải** trước.

Không cố ép cách viết này thành một quy tắc toàn cục cho mọi API có tên “compose”. Các thư viện khác có thể định nghĩa giao diện riêng; phải đọc **hợp đồng của method cụ thể**.

## 6. Hướng hợp thành được quyết định bởi kiểu

Một lỗi phổ biến là chọn thứ tự theo cảm giác mà không xem **kiểu đầu ra và đầu vào**.

Giả sử:

```text
normalize: RawSale        → NormalizedSale
parse:     NormalizedSale → Sale
price:     Sale           → PricedSale
render:    PricedSale     → ReceiptRow
```

Đường dữ liệu hợp lệ:

```text
RawSale
   --normalize-->
NormalizedSale
   --parse-->
Sale
   --price-->
PricedSale
   --render-->
ReceiptRow
```

Nếu người viết cố đổi thành:

```text
RawSale --price--> ...
```

nó không còn khớp kiểu: `price` nhận `Sale`, không nhận `RawSale`.

### 6.1. Bảng theo dấu kiểu

| Bước | Kiểu nhận | Kiểu trả | Nên hỏi |
| --- | --- | --- | --- |
| `normalize` | `RawSale` | `NormalizedSale` | Đã loại khoảng trắng và chuẩn hóa SKU chưa? |
| `parse` | `NormalizedSale` | `Sale` | Số lượng, giá tiền và SKU có hợp lệ? |
| `price` | `Sale` | `PricedSale` | Phép nhân có overflow không? |
| `render` | `PricedSale` | `ReceiptRow` | Chuỗi hiển thị có phản ánh đúng số tiền? |

Sơ đồ **kiểu + ý nghĩa** thường hữu ích hơn một danh sách các toán tử `map` không có tên.

### 6.2. Type compatibility không đồng nghĩa semantic compatibility

Hai hàm cùng có kiểu `Function<Long,Long>` vẫn có thể mang ý nghĩa khác nhau:

```text
discountAmount: subtotal → mức giảm
applyDiscount: subtotal  → số tiền còn lại
shippingFee: afterDiscount → phí giao hàng
```

Compiler có thể chấp nhận ghép một số hàm vì chúng đều là `long`, nhưng **nghiệp vụ có thể sai** nếu truyền **mức giảm** cho hàm đòi **số tiền sau giảm**.

Khi dễ nhầm đơn vị, tạo kiểu miền như `SubtotalVnd`, `DiscountVnd`, `PayableVnd` hoặc record bao dữ liệu để compiler giúp nhận diện sai.

## 7. Một chuỗi hàm được dựng khi nào và chạy khi nào?

Xét:

```java
Function<String, String> strip = String::strip;

Function<String, Integer> count =
        String::length;

Function<String, Integer> pipeline =
        strip.andThen(count);
```

Dòng xây `pipeline` chỉ **tạo một đối tượng hành vi có thể gọi**; nó chưa có chuỗi đầu vào để xử lý.

Chỉ khi:

```java
int answer = pipeline.apply("  BOOK  ");
```

thì `strip` và `count` mới được áp dụng cho dữ liệu cụ thể.

### 7.1. Hợp thành khác memoization

```java
int first = pipeline.apply("  BOOK  ");
int second = pipeline.apply("  BOOK  ");
```

Cả hai lời gọi thực hiện logic tương ứng trên đầu vào, trừ khi bạn **tự thiết kế cache** bên trong callback hoặc tại ranh giới khác. `Function.andThen` và `Function.compose` không hứa rằng kết quả được lưu để tái sử dụng.

### 7.2. Hợp thành cũng không có nghĩa thực thi song song

Một `Function<A,D>` được tạo từ `f`, `g`, `h` biểu diễn **phụ thuộc dữ liệu tuần tự**. `g` cần kết quả của `f`; `h` cần kết quả của `g`.

Việc có nhiều method reference không làm chương trình tự phân tán sang các thread khác. Muốn xử lý bất đồng bộ cần một abstraction khác và hợp đồng rõ, chẳng hạn `CompletableFuture` hoặc một executor.

## 8. Cách đọc ngược từ kết quả về nguồn

Trong code review, người ta thường thấy một giá trị sai ở cuối pipeline. Một kỹ thuật hiệu quả là **đi ngược luồng kiểu** để xác định nơi dữ liệu có thể sai:

```text
ReceiptRow sai
   ▲
render nhận PricedSale nào?
   ▲
price tính amount từ Sale nào?
   ▲
parse tạo Sale từ NormalizedSale nào?
   ▲
normalize nhận RawSale ban đầu nào?
```

Đây là **cách điều tra**, không phải hướng thực thi. Chương trình vẫn chạy **từ dữ liệu đầu vào đến kết quả**, trong khi người debug có thể đi từ đầu ra ngược về nguồn.

### 8.1. Hai câu hỏi nên đặt tại mỗi cạnh

1. **Kiểu/giá trị:** Bước trước trả chính xác giá trị gì?
2. **Hợp đồng:** Bước sau giả định những bất biến nào đã đúng?

Ví dụ `parse` có thể giả định SKU đã được `normalize` chuyển thành chữ hoa. Nếu một caller gọi thẳng `parse` trên dữ liệu chưa chuẩn hóa, phải biết `parse` có còn tự kiểm tra SKU không. Một pipeline an toàn không nên phụ thuộc vào những tiền đề ẩn mà kiểu dữ liệu chưa biểu diễn.

### 8.2. Tên miền giúp đọc dễ hơn `f`/`g`

Trong diễn giải toán học, `f`, `g` và `h` ngắn là đủ. Trong codebase thật, ưu tiên:

```java
normalizeInput
parseValidatedSale
calculateLineAmount
toReceiptRow
```

Nếu tên bước là `process`, `handle`, `map1` và `map2`, code có thể rất ngắn nhưng người đọc phải mở nhiều hàm để biết dữ liệu đang đi đâu.

## 9. Một chương trình Java 17 hoàn chỉnh

Ta xây một pipeline xử lý **một dòng giao dịch** từ dữ liệu thô đến một record dùng cho hiển thị.

Đầu vào ví dụ:

```text
RawSale(
    sku = " book ",
    quantity = " 2 ",
    unitPriceVnd = "100000"
)
```

Kết quả mong đợi:

```text
ReceiptRow(
    sku = "BOOK",
    quantity = 2,
    amountVnd = 200000,
    text = "BOOK x2 = 200000 VND"
)
```

### 9.1. Thiết kế hợp đồng từng bước

- `normalize`: loại khoảng trắng đầu/cuối, chuyển SKU thành chữ hoa với `Locale.ROOT`.
- `parse`: chuyển chuỗi thành số, kiểm tra SKU và miền giá trị.
- `calculate`: nhân số lượng với đơn giá bằng `Math.multiplyExact`.
- `render`: tạo bản ghi hiển thị **không in stdout**.

Các hàm chỉ làm việc với dữ liệu nhận được. Việc ghi ra màn hình là tác dụng phụ ở `main`, không nằm trong lõi.

### 9.2. Mã nguồn chạy độc lập

Lưu thành `CompositionDirectionDemo.java`:

```java
import java.util.List;
import java.util.Locale;
import java.util.Objects;
import java.util.function.Function;

public final class CompositionDirectionDemo {

    private CompositionDirectionDemo() {}

    // ---------------------------------------------------------
    // 1. Các kiểu dữ liệu và bất biến của mỗi giai đoạn.
    // ---------------------------------------------------------

    public record RawSale(
            String sku,
            String quantity,
            String unitPriceVnd
    ) {
        public RawSale {
            Objects.requireNonNull(sku, "sku");
            Objects.requireNonNull(quantity, "quantity");
            Objects.requireNonNull(
                    unitPriceVnd, "unitPriceVnd"
            );
        }
    }

    public record NormalizedSale(
            String sku,
            String quantityText,
            String priceText
    ) {
        public NormalizedSale {
            Objects.requireNonNull(sku, "sku");
            Objects.requireNonNull(
                    quantityText, "quantityText"
            );
            Objects.requireNonNull(
                    priceText, "priceText"
            );
        }
    }

    public record Sale(
            String sku,
            int quantity,
            long unitPriceVnd
    ) {
        public Sale {
            Objects.requireNonNull(sku, "sku");

            if (!sku.matches("[A-Z][A-Z0-9_-]{0,15}") ||
                    quantity <= 0 ||
                    unitPriceVnd < 0L) {
                throw new IllegalArgumentException(
                        "Invalid sale"
                );
            }
        }
    }

    public record PricedSale(
            String sku,
            int quantity,
            long amountVnd
    ) {
        public PricedSale {
            Objects.requireNonNull(sku, "sku");

            if (quantity <= 0 || amountVnd < 0L) {
                throw new IllegalArgumentException(
                        "Invalid priced sale"
                );
            }
        }
    }

    public record ReceiptRow(
            String sku,
            int quantity,
            long amountVnd,
            String text
    ) {
        public ReceiptRow {
            Objects.requireNonNull(sku, "sku");
            Objects.requireNonNull(text, "text");

            if (sku.isBlank() ||
                    quantity <= 0 ||
                    amountVnd < 0L ||
                    text.isBlank()) {
                throw new IllegalArgumentException(
                        "Invalid receipt row"
                );
            }
        }
    }

    // ---------------------------------------------------------
    // 2. Các phép biến đổi có tên và chỉ dựa vào giá trị.
    // ---------------------------------------------------------

    public static NormalizedSale normalize(RawSale raw) {
        Objects.requireNonNull(raw, "raw");

        return new NormalizedSale(
                raw.sku().strip().toUpperCase(Locale.ROOT),
                raw.quantity().strip(),
                raw.unitPriceVnd().strip()
        );
    }

    public static Sale parse(NormalizedSale normalized) {
        Objects.requireNonNull(normalized, "normalized");

        int quantity = Integer.parseInt(
                normalized.quantityText()
        );

        long price = Long.parseLong(
                normalized.priceText()
        );

        return new Sale(
                normalized.sku(),
                quantity,
                price
        );
    }

    public static PricedSale calculate(Sale sale) {
        Objects.requireNonNull(sale, "sale");

        long amount = Math.multiplyExact(
                sale.unitPriceVnd(),
                (long) sale.quantity()
        );

        return new PricedSale(
                sale.sku(),
                sale.quantity(),
                amount
        );
    }

    public static ReceiptRow render(PricedSale priced) {
        Objects.requireNonNull(priced, "priced");

        String display =
                priced.sku() +
                " x" + priced.quantity() +
                " = " + priced.amountVnd() +
                " VND";

        return new ReceiptRow(
                priced.sku(),
                priced.quantity(),
                priced.amountVnd(),
                display
        );
    }

    // ---------------------------------------------------------
    // 3. Đọc thuận chiều dữ liệu bằng andThen.
    // ---------------------------------------------------------

    public static Function<RawSale, ReceiptRow>
    pipelineAndThen() {

        Function<RawSale, NormalizedSale> normalizeStep =
                CompositionDirectionDemo::normalize;

        Function<NormalizedSale, Sale> parseStep =
                CompositionDirectionDemo::parse;

        Function<Sale, PricedSale> calculateStep =
                CompositionDirectionDemo::calculate;

        Function<PricedSale, ReceiptRow> renderStep =
                CompositionDirectionDemo::render;

        return normalizeStep
                .andThen(parseStep)
                .andThen(calculateStep)
                .andThen(renderStep);
    }

    // ---------------------------------------------------------
    // 4. Cùng hướng thực thi, viết bằng compose.
    // ---------------------------------------------------------

    public static Function<RawSale, ReceiptRow>
    pipelineCompose() {

        Function<RawSale, NormalizedSale> normalizeStep =
                CompositionDirectionDemo::normalize;

        Function<NormalizedSale, Sale> parseStep =
                CompositionDirectionDemo::parse;

        Function<Sale, PricedSale> calculateStep =
                CompositionDirectionDemo::calculate;

        Function<PricedSale, ReceiptRow> renderStep =
                CompositionDirectionDemo::render;

        // Nhìn từ phải sang trái:
        // normalize -> parse -> calculate -> render
        return renderStep
                .compose(calculateStep)
                .compose(parseStep)
                .compose(normalizeStep);
    }

    // ---------------------------------------------------------
    // 5. Ứng dụng gọi pipeline; stdout thuộc shell.
    // ---------------------------------------------------------

    public static void main(String[] args) {
        RawSale input = new RawSale(
                " book ",
                " 2 ",
                "100000"
        );

        ReceiptRow fromAndThen =
                pipelineAndThen().apply(input);

        ReceiptRow fromCompose =
                pipelineCompose().apply(input);

        System.out.println(fromAndThen.text());
        // BOOK x2 = 200000 VND

        System.out.println(
                fromAndThen.equals(fromCompose)
        );
        // true

        List<RawSale> source = List.of(
                input,
                new RawSale(" pen ", "1", "40000")
        );

        List<ReceiptRow> rows = source.stream()
                .map(pipelineAndThen())
                .toList();

        rows.forEach(
                row -> System.out.println(row.text())
        );
        // BOOK x2 = 200000 VND
        // PEN x1 = 40000 VND
    }
}
```

### 9.3. Cùng một chuỗi, hai cách đọc

Trong `pipelineAndThen`:

```java
return normalizeStep
        .andThen(parseStep)
        .andThen(calculateStep)
        .andThen(renderStep);
```

Mắt người đọc đi theo **dữ liệu từ trên xuống dưới**. Mỗi bước nhận đúng kiểu của bước trước.

Trong `pipelineCompose`:

```java
return renderStep
        .compose(calculateStep)
        .compose(parseStep)
        .compose(normalizeStep);
```

Mắt người đọc cần bắt đầu ở **`normalizeStep` cuối cùng**, rồi đi ngược lên.

Bằng ký hiệu toán:

\[
render\circ calculate\circ parse\circ normalize
\]

Cả ba cách đều chạy:

```text
RawSale
→ normalize
→ NormalizedSale
→ parse
→ Sale
→ calculate
→ PricedSale
→ render
→ ReceiptRow
```

### 9.4. Tại sao record giúp đọc chuỗi?

Mỗi kiểu thể hiện **một giai đoạn đã hoàn tất**:

- `RawSale`: chỉ chứa chuỗi chưa kiểm tra.
- `NormalizedSale`: đã chuẩn hóa, nhưng chưa chắc số và SKU hợp lệ.
- `Sale`: invariant đã được constructor xác thực.
- `PricedSale`: đã tính thành tiền.
- `ReceiptRow`: giá trị trình bày cho nơi tiêu thụ.

Một kiểu riêng cho từng trạng thái có chi phí số lớp; trong một chương trình nhỏ có thể đơn giản hơn. Nhưng với quy trình nhiều bước, tên kiểu giúp ngăn việc **đưa dữ liệu chưa kiểm tra thẳng vào thuật toán tính tiền**.

### 9.5. Tại sao vẫn có thể phát sinh lỗi?

- `parse` có thể ném `NumberFormatException` nếu số không hợp lệ.
- Constructor `Sale` có thể ném `IllegalArgumentException` cho SKU sai hoặc quantity không dương.
- `calculate` có thể ném `ArithmeticException` nếu nhân vượt `long`.
- `render` chỉ tạo dữ liệu; không ghi I/O.

Các trường hợp lỗi này phụ thuộc dữ liệu và hợp đồng được định nghĩa, không phải bằng chứng rằng pipeline đang âm thầm truy cập trạng thái bên ngoài. Tuy nhiên, pipeline **chưa mô hình hóa lỗi thành kết quả dữ liệu**; một API thật có thể cần một kiểu `Result` có mã lỗi cụ thể.

## 10. Đọc pipeline bằng bảng giá trị trung gian

Với:

```java
RawSale input = new RawSale(
        " book ",
        " 2 ",
        "100000"
);
```

ta có:

| Giai đoạn | Giá trị quan trọng |
| --- | --- |
| `RawSale` | SKU `" book "`; quantity `" 2 "`; price `"100000"` |
| `normalize` | SKU `"BOOK"`; quantityText `"2"`; priceText `"100000"` |
| `parse` | SKU `"BOOK"`; quantity `2`; unitPriceVnd `100000L` |
| `calculate` | amountVnd `200000L` |
| `render` | text `"BOOK x2 = 200000 VND"` |

Nếu thành tiền là 200.000 nhưng dòng hiển thị sai, kiểm tra `render`. Nếu thành tiền đã sai, kiểm tra `calculate` và đầu vào `Sale` trước đó. Nếu SKU không hợp lệ, kiểm tra `normalize` và `parse`.

**Gỡ lỗi đúng hướng** là nhìn cả **kiểu đầu vào/đầu ra** và **các giá trị tại ranh giới**, không chỉ đếm `map`.

### 10.1. Khi pipeline quá dài

Đôi khi cách rõ nhất là tách biến trung gian:

```java
NormalizedSale normalized = normalize(raw);
Sale sale = parse(normalized);
PricedSale priced = calculate(sale);
ReceiptRow row = render(priced);
```

Đây **không phải phong cách kém functional**. Mỗi phép tính vẫn thuần, và tên biến cho phép đặt breakpoint chính xác. Chọn cách viết dựa trên độ dài pipeline, ranh giới lỗi và nhu cầu vận hành, không dựa trên việc code có ít dòng nhất.

## 11. Hai hướng không đồng nghĩa có hai luồng thực thi khác nhau

Nếu `f`, `g`, `h` là các hàm thuần được dùng đúng miền:

```java
Function<A, D> left =
        f.andThen(g).andThen(h);

Function<A, D> right =
        h.compose(g).compose(f);
```

Hai giá trị `Function` là **hai đối tượng callback có thể khác nhau**. Không nên lấy:

```java
assertEquals(left, right);
```

làm kiểm thử tính tương đương.

Hợp đồng cần kiểm tra là **kết quả khi áp dụng trên các đầu vào hợp lệ**:

```java
assertEquals(
        left.apply(input),
        right.apply(input)
);
```

Trong các snippet này `A`, `D`, `f`, `g`, `h` và `input` là ký hiệu kiểu/bước minh họa, không phải chương trình độc lập.

### 11.1. Tương đương về giá trị khác tương đương về chi tiết cài đặt

Hai hàm có thể cho cùng giá trị nhưng:

- Tạo số lượng đối tượng trung gian khác nhau.
- Có stack trace khác khi lỗi.
- Có độ dài chuỗi callback khác.
- Có chi phí CPU/memory khác.
- Có side effect khác nếu một callback không tuân thủ hợp đồng thuần.

Do đó, khi nói “hai cách tương đương”, phải làm rõ **mức quan sát**: trong bài này là **giá trị đầu ra và đường lỗi đã định nghĩa dưới những tiền đề phù hợp**, không phải cam kết bytecode giống nhau.

## 12. Hàm đồng nhất: giữ nguyên giá trị

Hàm đồng nhất (*identity*) có dạng:

\[
id(x)=x
\]

Java cung cấp:

```java
import java.util.function.Function;

Function<String, String> id =
        Function.identity();
```

Với một hàm `f`, trực giác:

\[
id\circ f=f
\]

\[
f\circ id=f
\]

Ví dụ:

```java
Function<String, String> strip =
        String::strip;

Function<String, String> id =
        Function.identity();

String source = "  PEN  ";

System.out.println(
        id.andThen(strip).apply(source)
); // PEN

System.out.println(
        strip.andThen(id).apply(source)
); // PEN

System.out.println(
        strip.apply(source)
); // PEN
```

### 12.1. Identity không phải bước nghiệp vụ bắt buộc

```java
source.stream()
        .map(Function.identity())
        .map(String::strip)
        .toList();
```

Trong một pipeline thông thường, `map(Function.identity())` không thêm biến đổi. Có thể bỏ nó nếu không có lý do riêng.

Nhưng `Function.identity()` hữu ích khi:

- Làm rõ luật hợp thành.
- Cung cấp một giá trị mặc định ở API nhận mapper.
- Cấu hình một collector hoặc framework tổng quát.
- Biểu diễn hành vi “không biến đổi” rõ ràng.

Không nên đánh đồng **không có biến đổi** với **không có tác dụng phụ** nếu các bước khác trong pipeline vẫn có I/O.

## 13. Tính kết hợp: có thể nhóm khác nhưng giữ thứ tự

Với ba hàm phù hợp kiểu:

\[
(h\circ g)\circ f=h\circ(g\circ f)
\]

Nói cách khác, **đổi vị trí dấu ngoặc nhóm** không đổi thứ tự áp dụng `f`, `g`, `h`.

Ví dụ:

```java
Function<Integer, Integer> f =
        x -> x + 2;

Function<Integer, Integer> g =
        x -> x * 3;

Function<Integer, Integer> h =
        x -> x - 4;

Function<Integer, Integer> left =
        f.andThen(g).andThen(h);

Function<Integer, Integer> grouped =
        f.andThen(g.andThen(h));

System.out.println(left.apply(5));    // 17
System.out.println(grouped.apply(5)); // 17
```

Tính:

```text
5 → +2 = 7 → ×3 = 21 → −4 = 17
```

### 13.1. Kết hợp không phải giao hoán

**Tính kết hợp** là được phép **đổi cách nhóm**:

```text
(f → g) → h    so với    f → (g → h)
```

**Giao hoán** là được phép **đổi thứ tự**:

```text
f → g    so với    g → f
```

Hai điều **khác nhau**. Với `addThree` và `doubleValue` ở trên, đổi thứ tự tạo kết quả 14 hoặc 11.

### 13.2. Các tiền đề quan trọng trong mã Java

Phát biểu đại số thuận lợi nhất cho **hàm thuần, xác định, hoạt động trên miền hợp lệ và có hợp đồng giá trị rõ**.

Trong Java thực tế cần xem:

- `null` có được phép không và callback có xử lý null ra sao?
- Hàm có thể ném exception ở giá trị nào?
- Có overflow số học không?
- Có ghi log, thay mutable state hoặc gọi I/O không?
- Có phụ thuộc clock, locale mặc định, random hay trạng thái ngoài không?

Việc nhóm lại `andThen` thường giữ cùng thứ tự gọi callback, nhưng đừng tự suy ra mọi hành vi vận hành hoặc lỗi biểu diễn giống nhau trong mọi cách refactor. Một test quan sát kết quả không thay thế code review về hiệu ứng.

## 14. Null và hàm bộ phận: ranh giới hợp thành

Một hàm Java có thể chỉ định nghĩa hợp lệ trên một tập con đầu vào.

Ví dụ:

```java
Function<String, Integer> parsePositive =
        raw -> {
            int value = Integer.parseInt(raw);
            if (value <= 0) {
                throw new IllegalArgumentException(
                        "Must be positive"
                );
            }
            return value;
        };
```

Hàm này không trả giá trị bình thường cho `"abc"` hoặc `"0"`. Khi hợp thành:

```java
// Dòng sau KHÔNG biên dịch vì strip trả String, không phải Integer:
// Function<String, Integer> pipeline = String::strip;
```

Dòng chú thích trên **cố ý minh họa sự nhầm kiểu**: `String::strip` trả `String`, không phải `Integer`. Cách đúng:

```java
Function<String, String> strip =
        String::strip;

Function<String, Integer> parsed =
        strip.andThen(parsePositive);
```

Khi gọi `parsed.apply(" abc ")`, exception phát sinh từ `parsePositive`. `andThen` **không tự bắt, chuyển hoặc tích lũy lỗi**.

### 14.1. Đừng tự động đổi mọi lỗi thành giá trị rỗng

Nếu lỗi parse có ý nghĩa nghiệp vụ, cần xác định rõ:

- Chuỗi không đúng định dạng.
- Số âm hoặc bằng 0.
- Giá trị vượt miền `int`.
- Thiếu dữ liệu.
- Lỗi nguồn I/O (nếu có adapter bên ngoài).

Đừng dùng:

```java
try {
    return Optional.of(parse(raw));
} catch (Exception error) {
    return Optional.empty();
}
```

và mặc định cho rằng mọi lỗi đều tương đương “không tìm thấy”. Một pipeline hợp thành dễ dùng chỉ khi **ngữ nghĩa lỗi không bị hy sinh vì cú pháp ngắn**.

### 14.2. Một kiểu kết quả có tên khi cần phân biệt lỗi

Có thể mô hình hóa:

```java
sealed interface ParseOutcome
        permits Parsed, InvalidInput {}

record Parsed(int value)
        implements ParseOutcome {}

record InvalidInput(String reason)
        implements ParseOutcome {}
```

Đây là một ví dụ độc lập về **sum type** bằng Java 17. Khi sử dụng, ta phân nhánh theo kiểu kết quả thay vì catch mọi exception rồi ép thành Optional.

Nếu codebase có nhiều pipeline xử lý lỗi, một `Result<T,E>` hoặc `Either<E,T>` có thể hỗ trợ các phép `map` và `flatMap` chuyên biệt. **JDK 17 không có generic `Result` chuẩn**, nên cần khai báo kiểu của ứng dụng hoặc thư viện một cách tường minh.

## 15. Function composition và Stream pipeline giống ở đâu?

Một chuỗi:

```java
Function<String, String> f = String::strip;

Function<String, String> g =
        s -> s.toUpperCase(java.util.Locale.ROOT);

List<String> result = List.of(" book ", " pen ").stream()
        .map(f)
        .map(g)
        .toList();
```

Có thể viết gần tương đương theo ngữ nghĩa giá trị khi callback thuần:

```java
List<String> result = List.of(" book ", " pen ").stream()
        .map(f.andThen(g))
        .toList();
```

Với mỗi chuỗi được xử lý:

```text
input → f → g → output
```

### 15.1. Nhưng không nhất thiết xử lý toàn bộ f trước rồi toàn bộ g

Một pipeline Stream:

```java
stream.map(f).map(g).toList()
```

**không mặc nhiên có nghĩa**:

```text
Chạy f với tất cả phần tử.
Đợi xong toàn bộ.
Rồi chạy g với tất cả phần tử.
```

Stream có thể duyệt theo từng phần tử và chạy các bước theo chuỗi khi terminal operation tiêu thụ. Với intermediate operations lazy, việc xây pipeline không thực thi ngay.

Do đó, **thứ tự bước trong một phần tử** và **thứ tự tiêu thụ các phần tử** là hai trục riêng.

### 15.2. Callback trong Stream không được dùng làm lệnh ghi bắt buộc

Anti-pattern:

```java
long count = names.stream()
        .map(name -> {
            auditStore.save(name);  // Hiệu ứng nghiệp vụ bị giấu.
            return name.strip();
        })
        .count();
```

Đây là đoạn minh họa có `names` và `auditStore` do ứng dụng cung cấp. Với pipeline mà kết quả `count` được suy ra từ kích thước nguồn, implementation có thể không gọi mapper như người viết kỳ vọng.

Ngay cả khi `map` được gọi, retry, short-circuit hoặc parallelism có thể làm hợp đồng hiệu ứng trở nên không rõ. Nên tổ chức **pure transformation** để tạo giá trị, rồi thực thi **tác dụng phụ có chủ đích ở shell** với xử lý lỗi/transaction phù hợp.

### 15.3. Khi nào hai cách viết không thể coi là tương đương?

Cần thận trọng nếu:

- `f` hoặc `g` có side effect.
- Callback phụ thuộc thứ tự/tần suất gọi.
- Nguồn Stream bị thay đổi đồng thời.
- Pipeline có `limit`, `findFirst` hoặc terminal tối ưu như `count`.
- Có xử lý exception khác nhau giữa các biến thể.

Tính tương đương nên phát biểu **trong miền đầu vào, ngữ nghĩa giá trị và ràng buộc cụ thể**.

## 16. `Optional.map`: hợp thành trong ngữ cảnh “có hoặc không”

Một `Optional<T>` không phải một `T` thuần túy. Nó biểu diễn việc giá trị có thể vắng mặt.

```java
Optional<String> input =
        Optional.of(" book ");

Optional<Integer> length =
        input.map(String::strip)
             .map(String::length);

System.out.println(length); // Optional[4]
```

Các bước tương ứng với phép biến đổi giá trị khi present; nếu Optional empty, các mapper không được gọi.

### 16.1. Hướng gọi vẫn là trái sang phải

```text
Optional<String>
    --map(strip)-->
Optional<String>
    --map(length)-->
Optional<Integer>
```

Không có `Function.compose` trực tiếp trên `Optional`; ta đang dùng **`map` của ngữ cảnh Optional**. Người đọc có thể theo dõi cùng chiều dữ liệu, nhưng phải mang theo **ngữ cảnh có/không** ở mỗi bước.

### 16.2. Cẩn thận khi gộp nhiều map thành một hàm

Với `Optional.map`, mapper trả `null` khiến Optional trở thành empty:

```java
Optional<String> result =
        Optional.of("x")
                .map(x -> (String) null);

// Optional.empty()
```

Nếu một bước trung gian trả null, hai chuỗi:

```java
optional.map(f).map(g)
```

và:

```java
optional.map(f.andThen(g))
```

**không luôn tương đương**. Ở cách thứ nhất, `map(f)` có thể biến `null` thành empty và **không gọi `g`**. Ở cách thứ hai, `g` có thể nhận `null` từ `f` và ném lỗi hoặc cho ra giá trị khác.

Điều này không phản bác luật hợp thành ở miền hàm thuần đã có hợp đồng; nó cho thấy **ngữ nghĩa của Optional.map bao gồm quy tắc null**. Khi refactor, cần giữ cả ngữ nghĩa ngữ cảnh, không chỉ kiểu compile.

## 17. `Optional.flatMap`: khi một bước đã trả Optional

Giả sử:

```java
Optional<String> candidate =
        Optional.of("C01");

Function<String, Optional<String>> findName =
        id -> id.equals("C01")
                ? Optional.of("Lan")
                : Optional.empty();
```

Nếu dùng `map`:

```java
Optional<Optional<String>> nested =
        candidate.map(findName);
```

Kiểu kết quả có hai lớp Optional. Nếu mục tiêu chỉ cần “có hoặc không một tên”, dùng:

```java
Optional<String> name =
        candidate.flatMap(findName);
```

Luật kiểu:

```text
map:
    Optional<A> + (A → B)
        → Optional<B>

flatMap:
    Optional<A> + (A → Optional<B>)
        → Optional<B>
```

**`flatMap` không phải phiên bản “đảo ngược” của `compose`.** Nó hợp thành các hàm trong ngữ cảnh mà kết quả bước sau **đã được bọc** trong Optional, rồi loại một lớp bọc theo hợp đồng.

### 17.1. Không flatten nếu hai lớp bọc có hai ý nghĩa thật

`Optional<Optional<T>>` đôi khi biểu diễn ba trạng thái:

```text
Outer empty → chưa có cấu hình
Outer present + inner empty → đã cấu hình nhưng để trống
Outer present + inner present → có giá trị
```

Nếu cần giữ ba trạng thái, việc flatten thành một Optional sẽ làm **mất thông tin**. Một sealed type có tên thường dễ đọc hơn, nhưng vẫn phải giữ ý nghĩa của cả ba trạng thái.

## 18. `CompletableFuture.thenApply` và `thenCompose`

Một pipeline bất đồng bộ có thêm chiều thời gian:

```java
CompletableFuture<String> id =
        CompletableFuture.completedFuture("C01");

CompletableFuture<Integer> length =
        id.thenApply(String::length);
```

`thenApply` áp dụng phép biến đổi lên kết quả khi future hoàn tất thành công. Nó giống vai trò `map` trên một ngữ cảnh bất đồng bộ, nhưng **không phải `Function.compose` thuần túy**.

Nếu bước tiếp theo cũng bất đồng bộ:

```java
CompletableFuture<CompletableFuture<String>> nested =
        id.thenApply(customerId ->
                fetchNameAsync(customerId)
        );
```

`fetchNameAsync` là phương thức do ứng dụng định nghĩa trả `CompletableFuture<String>`. Để nhận một future duy nhất, dùng:

```java
CompletableFuture<String> name =
        id.thenCompose(customerId ->
                fetchNameAsync(customerId)
        );
```

### 18.1. `thenCompose` hợp thành chiều phụ thuộc, không bảo đảm lifecycle

Việc flatten future **không tự giải quyết**:

- Ai quản lý executor?
- Callback chạy ở thread nào?
- Có timeout tổng hay timeout riêng từng bước?
- Hủy future có thực sự hủy tác vụ I/O phía dưới không?
- Khi bước đầu thất bại, lỗi được lan truyền thế nào?
- Có được retry và phát sinh tác dụng phụ nhiều lần không?

Một chương trình xử lý thanh toán không thể dùng `thenCompose` làm giải pháp thay cho transaction/idempotency.

### 18.2. Khác biệt “khi nào chạy”

| Cấu trúc | Khi nào phép biến đổi được áp dụng? |
| --- | --- |
| `Function.andThen/compose` | Khi gọi `apply` lên hàm đã hợp thành |
| `Optional.map` | Ngay khi gọi map nếu giá trị present |
| `Stream.map` | Khi terminal operation cần tiêu thụ phần tử, theo hợp đồng Stream |
| `CompletableFuture.thenApply` | Khi future hoàn tất thành công; có thể chạy ngay nếu đã hoàn tất |
| `CompletableFuture.thenCompose` | Khi future có kết quả và hàm trả về future kế tiếp |

Đừng dùng một câu “map luôn lazy” cho mọi cấu trúc.

## 19. `Predicate` và `Consumer` không cùng phép hợp thành với `Function`

### 19.1. Predicate: kết hợp điều kiện

```java
import java.util.Objects;
import java.util.function.Predicate;

Predicate<String> notNull =
        Objects::nonNull;

Predicate<String> nonBlank =
        s -> !s.isBlank();

Predicate<String> valid =
        notNull.and(nonBlank);
```

`Predicate.and` và `Predicate.or` thực hiện **short-circuit** theo thứ tự:

- `a.and(b)` gọi `b` chỉ khi `a` trả true.
- `a.or(b)` gọi `b` chỉ khi `a` trả false.

Không tự đổi thứ tự nếu một predicate không xử lý null hoặc có tác dụng phụ. Ví dụ `notNull.and(nonBlank)` chấp nhận input null bằng false, nhưng `nonBlank.and(notNull)` có thể ném exception.

Ở đây hai predicate cùng nhận `String` và **gộp kết quả boolean**, không phải một hàm tạo giá trị đầu vào cho hàm kia theo `g ∘ f`.

### 19.2. Consumer: nối hai tác dụng

```java
import java.util.function.Consumer;

Consumer<String> print =
        System.out::println;

Consumer<String> printWithPrefix =
        print.andThen(value ->
                System.out.println("DONE: " + value)
        );

printWithPrefix.accept("BOOK");
// In lần lượt: BOOK, rồi DONE: BOOK.
```

Ví dụ cho thấy `Consumer.andThen` chạy **hai action có hiệu ứng** theo thứ tự, không tạo `String` mới.

Một ví dụ độc lập không cần helper:

```java
Consumer<String> printTwice =
        ((Consumer<String>) System.out::println)
                .andThen(System.out::println);

printTwice.accept("BOOK");
// In hai dòng BOOK.
```

**Không coi `Consumer.andThen` là phép hợp thành thuần** chỉ vì cùng tên `andThen`. Callback có thể ghi log, gửi thông báo hoặc gọi service. Việc gọi theo thứ tự cần hợp đồng rõ khi lỗi ở action đầu khiến action sau không được chạy.

## 20. Lỗi thiết kế: hợp thành cùng kiểu nhưng sai đơn vị

Xét ba hàm:

```java
Function<Long, Long> discountAmount =
        subtotal -> subtotal / 10L;

Function<Long, Long> shippingFee =
        afterDiscount -> afterDiscount >= 300_000L
                ? 0L
                : 20_000L;

Function<Long, Long> addTax =
        amount -> amount + amount / 10L;
```

Chúng có cùng kiểu `Long → Long`, nên compiler không biết cách ghép nào có ý nghĩa. Nhưng:

```java
discountAmount.andThen(shippingFee)
```

đang **truyền số tiền giảm** sang một hàm muốn nhận **số tiền còn lại sau giảm**. Nó có thể chạy nhưng sai quy tắc nghiệp vụ.

Cách sửa không phải bỏ hợp thành; mà là làm **ngữ nghĩa dữ liệu đầu vào/đầu ra** rõ ràng.

Ví dụ:

```java
record SubtotalVnd(long amount) {}

record DiscountVnd(long amount) {}

record PayableVnd(long amount) {}
```

và:

```java
Function<SubtotalVnd, DiscountVnd> calculateDiscount;
Function<SubtotalVnd, PayableVnd> applyDiscount;
```

Đoạn này là phác họa chữ ký. Trong ứng dụng thật cần kiểm tra số không âm, overflow và quan hệ `discount <= subtotal`. Khi kiểu khác nhau, một phép hợp thành nhầm không còn dễ bị compiler chấp nhận.

### 20.1. Chọn tên theo trạng thái giá trị

Một số tên có ích:

- `rawText`, `normalizedText`, `validatedSale`.
- `subtotalVnd`, `discountVnd`, `afterDiscountVnd`.
- `lookupOutcome`, `pricedLine`, `receiptRow`.

Người đọc nên nhìn tên mà biết **đó là đầu vào của bước nào** và **những điều đã được kiểm tra**.

## 21. Side effect có thể làm “phép hợp thành” khó suy luận

Giả sử:

```java
AtomicInteger calls = new AtomicInteger();

Function<Integer, Integer> f = x -> {
    calls.incrementAndGet();
    return x + 1;
};

Function<Integer, Integer> g = x -> x * 2;

Function<Integer, Integer> pipeline =
        f.andThen(g);
```

`pipeline.apply(4)` trả `10` nhưng cũng tăng `calls`. Nếu ta cache giá trị `10` hoặc thay lời gọi bằng hằng số, side effect biến mất.

Đây không còn là phép biến đổi thuần theo hợp đồng chỉ nhận `Integer` và trả `Integer`. Việc dùng `Function` và `andThen` **không tự bảo đảm tính trong suốt tham chiếu**.

### 21.1. Dữ liệu capture có thể thay đổi

```java
final class MutablePolicy {
    int multiplier = 2;
}

MutablePolicy policy = new MutablePolicy();

Function<Integer, Integer> scale =
        x -> x * policy.multiplier;

int first = scale.apply(5); // 10

policy.multiplier = 3;

int second = scale.apply(5); // 15
```

Biến local `policy` có thể là *effectively final*, nhưng object mà nó trỏ tới vẫn mutable. **Cùng input `5` cho hai kết quả** vì một dependency ẩn thay đổi.

Cách rõ hơn là capture một giá trị bất biến:

```java
int fixedMultiplier = policy.multiplier;

Function<Integer, Integer> stableScale =
        x -> Math.multiplyExact(x, fixedMultiplier);
```

Hoặc truyền multiplier như một tham số dữ liệu rõ nghĩa vào hàm thuần.

### 21.2. Phần lõi thuần và ranh giới hiệu ứng

Một luồng tốt thường:

```mermaid
flowchart TD
    A["Shell: đọc dữ liệu/I-O"] --> B["Giá trị snapshot"]
    B --> C["f: chuẩn hóa"]
    C --> D["g: xác thực"]
    D --> E["h: tính toán"]
    E --> F["Kết quả bất biến"]
    F --> G["Shell: ghi/lưu/gửi"]
```

Các phép hợp thành `f`, `g`, `h` dễ suy luận khi chúng nhận và trả **giá trị đã mô hình hóa**, còn tác dụng phụ được đặt tại nơi điều phối có chính sách lỗi và tài nguyên rõ.

## 22. Lỗi và dừng sớm trong chuỗi

Một chuỗi `Function` thông thường:

```java
Function<String, Integer> parse =
        Integer::parseInt;

Function<Integer, Integer> reciprocal =
        n -> 100 / n;

Function<String, Integer> pipeline =
        parse.andThen(reciprocal);
```

Có những đầu vào:

| Đầu vào | Kết quả |
| --- | --- |
| `"5"` | `20` |
| `"4"` | `25` |
| `"abc"` | `NumberFormatException` |
| `"0"` | `ArithmeticException` (chia cho 0) |

Nếu `parse` ném lỗi thì `reciprocal` không được gọi. `andThen` không “cố gắng chạy tiếp” khi không có giá trị từ bước trước.

### 22.1. Từ Function đơn giản sang Result khi cần

Nếu lỗi là dữ liệu nghiệp vụ, một API có thể cần:

```text
parse: String → Result<Integer, ParseError>
compute: Integer → Result<Integer, ComputeError>
```

Để hợp thành mà giữ lỗi:

```text
parse(input):
    Failure → giữ lỗi, không gọi compute
    Success(n) → gọi compute(n)
```

Đây là trực giác `flatMap`/`bind` của các kiểu `Result/Either` trong lập trình hàm.

**Quan trọng:** `Function.andThen` không tự hiểu kiểu Result; nếu chỉ gọi `andThen` trực tiếp với mapper trả Result, bước sau sẽ nhận **cả Result**, không phải giá trị thành công bên trong. Muốn short-circuit có kiểu lỗi phải dùng API của Result hoặc một hàm điều phối rõ ràng.

### 22.2. Tích lũy lỗi khác dừng ở lỗi đầu

Một pipeline validation có thể cần thu thập **tất cả lỗi** của một form, thay vì dừng sớm. Đây là chiến lược khác với Result kiểu fail-fast và thường liên quan cách hợp thành Applicative/Validation.

Không tự ép mọi bài toán validation vào cùng một `Function.andThen` nếu nghiệp vụ muốn chạy nhiều phép kiểm tra độc lập và tích lũy lỗi. **Hướng hợp thành và ngữ nghĩa lỗi là hai quyết định cùng phải được xác định**.

## 23. Khi nào chia bước, khi nào gộp?

Giả sử:

```java
Function<RawSale, ReceiptRow> pipeline =
        normalizeStep
                .andThen(parseStep)
                .andThen(calculateStep)
                .andThen(renderStep);
```

Cách gộp tốt khi:

- Mỗi bước có tên và kiểu rõ.
- Thứ tự biến đổi ổn định.
- Mỗi callback nhỏ, có thể kiểm thử độc lập.
- Không cần điều phối nhiều nhánh lỗi hoặc hiệu ứng.

Cách gộp dễ phản tác dụng khi:

- Có 12–15 bước với tên `map1`, `process`, `transform`.
- Mỗi bước gọi adapter I/O mà không có tài liệu lỗi.
- Một vài bước trả Optional/Result/Future cần cơ chế flatten riêng.
- Phải can thiệp tại những điểm cụ thể để gắn transaction hoặc đo đạc.
- Có phụ thuộc mutable không được biểu diễn trong kiểu.

### 23.1. Một pipeline ngắn không luôn dễ đọc

```java
return input.stream()
        .map(this::a)
        .map(this::b)
        .flatMap(this::c)
        .map(this::d)
        .findFirst()
        .orElse(defaultValue());
```

Đây là đoạn phác họa với các method do ứng dụng định nghĩa. Không ai biết:

- `a` chuẩn hóa hay ghi database?
- `c` có bỏ dữ liệu quan trọng không?
- `d` có thể lỗi gì?
- `defaultValue()` có I/O không và có bị tính trước không?

Việc đưa ra tên như `validatedInput`, `pricedLines`, `eligibleLine` và `quote` có thể quan trọng hơn chuyện chọn `compose` hay `andThen`.

## 24. Phép biến đổi trong pipeline có thể được tái sử dụng

Một trong những lợi ích của hợp thành là mỗi bước có thể tái sử dụng ở nhiều chuỗi khác nhau:

```text
RawSale
  → normalize
  → parse
  → calculate
  → renderReceipt
```

Có thể có thêm workflow:

```text
RawSale
  → normalize
  → parse
  → calculate
  → serializeForApi
```

Cả hai sử dụng **cùng lõi chuẩn hóa, parse và tính toán**; chỉ khác bước cuối.

Trong Java:

```java
Function<RawSale, PricedSale> pricePipeline =
        normalizeStep
                .andThen(parseStep)
                .andThen(calculateStep);

Function<RawSale, ReceiptRow> forReceipt =
        pricePipeline.andThen(renderStep);
```

Đây là phác họa dùng các kiểu và các biến `...Step` của chương trình hoàn chỉnh.

Nếu bước khác cần `PricedSale`, không phải copy-paste toàn bộ logic chuẩn hóa và tính toán. Tuy nhiên, một abstraction có tên nên tồn tại vì **ý nghĩa nghiệp vụ và nhu cầu tái sử dụng thật**, không phải chỉ để cắt bớt số dòng.

## 25. Đọc lời gọi method reference chưa chắc biết side effect

Trong một chuỗi:

```java
var flow = normalize.andThen(repository::save);
```

chữ ký có thể compile nếu `save` nhận đúng kiểu và trả kiểu tương ứng, nhưng `repository::save` vẫn là **I/O/ghi dữ liệu**. Method reference không che được trách nhiệm quản lý transaction.

Một code reviewer cần phân loại:

- **Pure transform:** chuẩn hóa, tính toán, kiểm tra bất biến.
- **Read effect:** đọc repository, file, clock, network.
- **Write effect:** lưu, gửi email, ghi audit.
- **Control flow:** dừng sớm, fallback, retry, timeout.

Hợp thành các phép biến đổi thuần dễ refactor hơn vì không cần giữ lại chính xác số lần và thời điểm I/O ẩn trong callback.

### 25.1. Đừng “ghi log để debug” bên trong hàm cần thuần

Thay vì:

```java
Function<Sale, PricedSale> calculate = sale -> {
    System.out.println("Pricing " + sale.sku());
    return calculate(sale);
};
```

hãy test `calculate` với dữ liệu cụ thể hoặc quan sát tại application shell khi nhận/trả giá trị. Nếu cần tracing đầy đủ, định nghĩa một cơ chế có hợp đồng tại ranh giới phù hợp, không biến mọi mapper trong domain thành thao tác I/O.

## 26. Refactor từ lời gọi lồng nhau sang hợp thành

Một đoạn cũ:

```java
ReceiptRow row =
        render(calculate(parse(normalize(raw))));
```

Nó thể hiện đúng thứ tự nhưng khi có nhiều lớp ngoặc, đọc từ ngoài vào trong không thuận chiều dữ liệu.

Refactor với `andThen`:

```java
Function<RawSale, ReceiptRow> pipeline =
        normalizeStep
                .andThen(parseStep)
                .andThen(calculateStep)
                .andThen(renderStep);

ReceiptRow row = pipeline.apply(raw);
```

Hoặc dùng `compose`:

```java
Function<RawSale, ReceiptRow> pipeline =
        renderStep
                .compose(calculateStep)
                .compose(parseStep)
                .compose(normalizeStep);

ReceiptRow row = pipeline.apply(raw);
```

### 26.1. Refactor đúng phải bảo toàn điều gì?

- Thứ tự: `normalize → parse → calculate → render`.
- Các trường dữ liệu ở mỗi bước.
- Điều kiện kiểm tra và ngoại lệ của `parse`.
- Phát hiện overflow của `calculate`.
- Không đưa thêm hiệu ứng.
- Không làm rò alias mutable.
- Kết quả hiển thị.

Cách kiểm tra: dùng cùng tập `RawSale` hợp lệ và không hợp lệ, so sánh đầu ra/đường lỗi đã được quy định. Không chỉ so sánh một ví dụ thành công.

## 27. Kiểm thử JUnit 5: hai hướng phải cho cùng kết quả

Đặt `CompositionDirectionDemo.java` trong nguồn chính và ví dụ sau trong `CompositionDirectionDemoTest.java` thuộc nguồn test với JUnit Jupiter.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import java.util.function.Function;

import org.junit.jupiter.api.Test;

class CompositionDirectionDemoTest {

    private static CompositionDirectionDemo.RawSale valid() {
        return new CompositionDirectionDemo.RawSale(
                " book ",
                " 2 ",
                "100000"
        );
    }

    @Test
    void andThenMeansFirstCurrentThenNext() {
        Function<Integer, Integer> addThree =
                x -> x + 3;

        Function<Integer, Integer> doubleValue =
                x -> x * 2;

        assertEquals(
                14,
                addThree.andThen(doubleValue).apply(4)
        );
    }

    @Test
    void composeMeansBeforeThenCurrent() {
        Function<Integer, Integer> addThree =
                x -> x + 3;

        Function<Integer, Integer> doubleValue =
                x -> x * 2;

        assertEquals(
                11,
                addThree.compose(doubleValue).apply(4)
        );
    }

    @Test
    void bothDirectionsBuildTheSameValuePipeline() {
        var fromAndThen =
                CompositionDirectionDemo.pipelineAndThen();

        var fromCompose =
                CompositionDirectionDemo.pipelineCompose();

        assertEquals(
                fromAndThen.apply(valid()),
                fromCompose.apply(valid())
        );
    }

    @Test
    void realPipelineProducesExpectedReceipt() {
        var output =
                CompositionDirectionDemo.pipelineAndThen()
                        .apply(valid());

        assertEquals("BOOK", output.sku());
        assertEquals(2, output.quantity());
        assertEquals(200_000L, output.amountVnd());
        assertEquals(
                "BOOK x2 = 200000 VND",
                output.text()
        );
    }

    @Test
    void normalizationDoesNotModifyTheRawValue() {
        var raw = valid();

        var normalized =
                CompositionDirectionDemo.normalize(raw);

        assertEquals(" book ", raw.sku());
        assertEquals(" 2 ", raw.quantity());
        assertEquals("BOOK", normalized.sku());
        assertEquals("2", normalized.quantityText());
    }

    @Test
    void rejectsInvalidSku() {
        var input =
                new CompositionDirectionDemo.RawSale(
                        " bad sku ",
                        "2",
                        "100000"
                );

        assertThrows(
                IllegalArgumentException.class,
                () -> CompositionDirectionDemo
                        .pipelineAndThen()
                        .apply(input)
        );
    }

    @Test
    void rejectsNonNumericQuantity() {
        var input =
                new CompositionDirectionDemo.RawSale(
                        "BOOK",
                        "two",
                        "100000"
                );

        assertThrows(
                NumberFormatException.class,
                () -> CompositionDirectionDemo
                        .pipelineAndThen()
                        .apply(input)
        );
    }

    @Test
    void rejectsNonPositiveQuantity() {
        var input =
                new CompositionDirectionDemo.RawSale(
                        "BOOK",
                        "0",
                        "100000"
                );

        assertThrows(
                IllegalArgumentException.class,
                () -> CompositionDirectionDemo
                        .pipelineAndThen()
                        .apply(input)
        );
    }

    @Test
    void detectsArithmeticOverflow() {
        var input =
                new CompositionDirectionDemo.RawSale(
                        "BOOK",
                        "2",
                        Long.toString(Long.MAX_VALUE)
                );

        assertThrows(
                ArithmeticException.class,
                () -> CompositionDirectionDemo
                        .pipelineAndThen()
                        .apply(input)
        );
    }

    @Test
    void purePipelineGivesSameOutputOnRepeat() {
        var pipeline =
                CompositionDirectionDemo.pipelineAndThen();

        var input = valid();

        assertEquals(
                pipeline.apply(input),
                pipeline.apply(input)
        );
    }

    @Test
    void composedMapperWorksInsideOrderedStream() {
        List<CompositionDirectionDemo.RawSale> source =
                List.of(
                        valid(),
                        new CompositionDirectionDemo.RawSale(
                                " pen ", "1", "40000"
                        )
                );

        var outputs = source.stream()
                .map(CompositionDirectionDemo.pipelineAndThen())
                .toList();

        assertEquals(2, outputs.size());
        assertEquals("BOOK", outputs.get(0).sku());
        assertEquals("PEN", outputs.get(1).sku());
        assertEquals(40_000L, outputs.get(1).amountVnd());
    }

    @Test
    void identityDoesNotChangeResult() {
        Function<String, String> strip =
                String::strip;

        Function<String, String> identity =
                Function.identity();

        String input = " PEN ";

        assertEquals(
                strip.apply(input),
                identity.andThen(strip).apply(input)
        );

        assertEquals(
                strip.apply(input),
                strip.andThen(identity).apply(input)
        );
    }

    @Test
    void regroupingPureFunctionsPreservesValue() {
        Function<Integer, Integer> f =
                x -> x + 2;

        Function<Integer, Integer> g =
                x -> x * 3;

        Function<Integer, Integer> h =
                x -> x - 4;

        var left = f.andThen(g).andThen(h);
        var grouped = f.andThen(g.andThen(h));

        assertEquals(left.apply(5), grouped.apply(5));
        assertEquals(17, left.apply(5));
    }
}
```

### 27.1. Vì sao test thứ tự phải dùng hàm không giao hoán?

Nếu chọn:

```java
x -> x + 2
x -> x + 3
```

thì đảo thứ tự vẫn cho `x + 5`. Test có thể pass dù lập trình viên đã hiểu sai `compose`.

Dùng **cộng rồi nhân** tạo hai đáp án khác nhau, giúp test có năng lực phát hiện việc đảo thứ tự.

### 27.2. Tại sao không so sánh hai đối tượng Function bằng equals?

`Function` không quy định `equals` dựa trên nội dung phép biến đổi. Hai lambda có cùng hành vi không nhất thiết được coi là bằng nhau như object.

Hãy kiểm tra bằng cách **áp dụng chúng lên những dữ liệu đã xác định**, không phải so sánh object identity.

### 27.3. Test thành công chưa đủ để chứng minh tính thuần

Một mapper có thể âm thầm tăng counter và vẫn trả đúng `ReceiptRow`. Test giá trị đầu ra chưa quan sát counter. Muốn tin vào purity, phải xét nguồn dữ liệu, phụ thuộc ẩn và hiệu ứng trong implementation.

Bài tập hợp thành khuyến khích **pure mapper** vì dễ thay đổi cách nhóm và kiểm chứng, nhưng bản thân API `Function` không cưỡng chế điều đó.

## 28. Kiểm thử riêng bước lỗi và quan hệ biến hình

Ngoài ví dụ cụ thể, ta có thể phát biểu:

### 28.1. Chuẩn hóa idempotent

Với những chuỗi không null và cách chuẩn hóa của ví dụ:

\[
normalizeSku(normalizeSku(x))=normalizeSku(x)
\]

Ví dụ `normalizeSku` nhận/trả String:

```java
Function<String, String> normalizeSku =
        s -> s.strip().toUpperCase(java.util.Locale.ROOT);

String once = normalizeSku.apply(" book ");
String twice = normalizeSku.apply(once);

assertEquals(once, twice);
```

Đây là một **quy luật cần được kiểm tra** trong miền đã chọn. Nếu một bước chuẩn hóa khác đưa vào thời gian hoặc biến trạng thái, luật có thể không còn đúng.

### 28.2. Hợp thành theo hai biểu diễn

Với mọi `RawSale` hợp lệ mà phép tính không tràn:

```text
pipelineAndThen(raw).equals(pipelineCompose(raw))
```

Ta có thể sinh nhiều đầu vào hợp lệ để so sánh, không chỉ một mã BOOK.

Nếu dữ liệu không hợp lệ, cần xác định hợp đồng **loại lỗi** và **thứ tự phát hiện lỗi**. Không được nói hai pipeline “bằng nhau tuyệt đối” chỉ vì một tập vài giá trị thành công cho kết quả giống nhau.

### 28.3. Quan hệ nhân số lượng

Với đơn giá cố định không âm và không overflow:

```text
amount(price, quantity * 2) =
    amount(price, quantity) * 2
```

Quan hệ này áp dụng cho **line amount** của ví dụ. Nếu doanh thu sau giảm giá theo ngưỡng hoặc phí giao hàng theo đơn, không được chuyển luật sang **total payable** mà không chứng minh.

## 29. Debugging: lần theo kiểu, giá trị và lỗi

Một quy trình điều tra khi kết quả sai:

1. Ghi lại `RawSale` nguồn hoặc dữ liệu mẫu đã ẩn danh.
2. Kiểm tra `normalize`: SKU/chuỗi số đã được chuẩn hóa như mong đợi chưa?
3. Kiểm tra `parse`: số lượng, giá tiền có đúng đơn vị và miền hợp lệ không?
4. Kiểm tra `calculate`: phép nhân có overflow hoặc sai chính sách tiền tệ không?
5. Kiểm tra `render`: có đổi sai đơn vị hoặc ghép nhầm trường không?
6. Kiểm tra shell: có chọn nhầm pipeline, dùng kết quả cũ hoặc format phản hồi sai không?

### 29.1. Breakpoint theo từng hàm

Để debug, không nhất thiết phải thêm:

```java
.map(x -> {
    System.out.println(x);
    return x;
})
```

vào pure core. Hãy đặt breakpoint trong `normalize`, `parse`, `calculate` hoặc kiểm thử riêng từng hàm. Nếu cần log production, đặt diagnostic tại boundary theo chính sách bảo vệ dữ liệu.

### 29.2. Có thể tách chuỗi để quan sát

```java
NormalizedSale n = normalize(raw);
Sale s = parse(n);
PricedSale p = calculate(s);
ReceiptRow r = render(p);
```

Khi điều tra lỗi, biểu diễn này thường rõ hơn một dòng `render(calculate(parse(normalize(raw))))`. Sau khi hiểu hợp đồng, có thể giữ pipeline có tên để tái sử dụng.

## 30. Hiệu năng: đừng đoán dựa trên cú pháp

`Function.andThen` và `Function.compose` tạo đối tượng biểu diễn lời gọi hàm đã kết hợp. JIT có thể tối ưu nhiều trường hợp; nhưng chi phí thực tế phụ thuộc:

- Call site có được inline không?
- Callback có capture dữ liệu gì?
- Có boxing/unboxing từ `Function<Integer,Integer>` không?
- Có cấp phát record trung gian không?
- Có parse số hoặc validate bằng regex nhiều lần không?
- Có đọc I/O trong mapper không?
- Một pipeline có được dùng lại hay được xây lại cho mỗi phần tử?
- Dữ liệu nguồn và kích thước collection là bao nhiêu?

### 30.1. Tái sử dụng pipeline khi phù hợp

Nếu cùng một chuỗi áp dụng cho rất nhiều đầu vào:

```java
Function<RawSale, ReceiptRow> pipeline =
        CompositionDirectionDemo.pipelineAndThen();

List<ReceiptRow> rows = source.stream()
        .map(pipeline)
        .toList();
```

Đây là cách biểu đạt rõ một pipeline được dựng một lần rồi gọi trên nhiều giá trị. Nhưng đừng giữ một pipeline singleton nếu nó capture **trạng thái mutable theo request** hoặc tài nguyên có vòng đời ngắn.

### 30.2. Tính thuần không bảo đảm thuật toán rẻ

Một hàm thuần có thể có độ phức tạp rất lớn. Việc ghép nhiều phép biến đổi thuần có thể tăng allocation hoặc lặp lại tính toán.

Nếu vấn đề hiệu năng quan trọng, hãy đo bằng workload đại diện, phân tích allocation/profiling và tối ưu **sau khi** có bộ test bảo vệ ngữ nghĩa. Đừng thay loại dữ liệu tiền tệ hoặc bỏ validation chỉ để pipeline trông ngắn hơn.

## 31. Khi nào không nên dùng compose/andThen?

Có những trường hợp `if`, `switch` hoặc các biến trung gian tốt hơn.

### 31.1. Có nhiều nhánh nghiệp vụ

Nếu:

```text
Nếu khách không tồn tại → dừng
Nếu SKU không còn hàng → trả lỗi
Nếu catalog lỗi → retry
Nếu đủ điều kiện → tính báo giá
Nếu thanh toán thành công → gửi thông báo
```

thì một chuỗi `Function.andThen` tuyến tính có thể không diễn đạt đủ các nhánh và ranh giới lỗi/hiệu ứng. Hãy dùng một **kết quả kiểu miền**, điều phối tại shell hoặc mô hình workflow rõ ràng.

### 31.2. Cần quan sát nhiều giá trị trung gian

Khi cần giữ cả subtotal, discount và after-discount để dựng `Quote`, dùng một record kết quả trung gian hoặc biến local có tên thường rõ hơn cố ghép các `Function<Long,Long>`.

### 31.3. Tập biến thể đóng

Nếu một domain chỉ có ba trạng thái pháp lý cố định, một `sealed interface` và phân nhánh exhaustive có thể dễ kiểm chứng hơn registry chứa callback tùy ý.

### 31.4. Chiều hợp thành làm người đọc nhầm

Một nhóm phát triển có thể chọn quy ước **ưu tiên `andThen` khi đọc luồng xử lý dữ liệu Java từ trái sang phải**. `compose` vẫn hữu ích khi biểu diễn hàm bao ngoài hoặc khớp notation toán học, nhưng không cần trộn hai phong cách tùy tiện trong cùng pipeline nếu làm người đọc khó xác định bước đầu tiên.

## 32. Checklist đánh giá hướng hợp thành

Trước khi chấp nhận một chuỗi phép biến đổi, hãy kiểm tra:

- [ ] Tôi biết **kiểu đầu vào/đầu ra** của từng bước.
- [ ] Tôi biết giá trị **chạy qua các bước theo thứ tự nào**.
- [ ] `f.andThen(g)` được đọc là **f trước, g sau**.
- [ ] `f.compose(g)` được đọc là **g trước, f sau**.
- [ ] Tôi không nhầm **thứ tự viết ký hiệu** với **thứ tự chạy**.
- [ ] Mỗi phép biến đổi có tên phù hợp ý nghĩa nghiệp vụ.
- [ ] Chữ ký không dùng cùng kiểu primitive để che đơn vị khác nhau.
- [ ] Các callback trong pure core không đọc/ghi trạng thái ẩn.
- [ ] Hợp thành không âm thầm nuốt lỗi hoặc bỏ dữ liệu thiếu.
- [ ] Nếu dùng `Optional`, tôi hiểu khi nào `map` bỏ qua callback.
- [ ] Nếu dùng `flatMap`, tôi hiểu trạng thái nào được flatten và có mất thông tin không.
- [ ] Nếu dùng Stream, tôi hiểu intermediate operations lazy và terminal operation.
- [ ] Nếu dùng Future, tôi hiểu lỗi, executor, timeout và cancellation.
- [ ] Có test dùng các hàm không giao hoán để phát hiện đảo thứ tự.
- [ ] Có test cho đầu vào biên, lỗi parse, overflow và bất biến của input.
- [ ] Nếu pipeline quá dài, tôi có thể tách thành các bước có tên để debug.
- [ ] Việc đổi `compose` sang `andThen` có bảo toàn **đúng thứ tự** chứ không chỉ giữ code compile.
- [ ] Hiệu năng được đo bằng dữ liệu thực, không suy từ số lượng lambda.

Checklist là công cụ suy nghĩ, không phải luật cứng. Mục tiêu là **đọc được ý nghĩa dòng giá trị**, không phải đạt số lượng method tối thiểu.

## 33. Những hiểu lầm thường gặp

**“`f.compose(g)` chạy f trước.”** Sai. `g` chạy trước, rồi `f`.

**“`f.andThen(g)` chạy g trước vì g nằm trong ngoặc.”** Sai. `f` chạy trước.

**“`g ∘ f` nghĩa là g trước f.”** Sai. Áp dụng `f` rồi `g`.

**“Tính kết hợp cho phép đảo thứ tự các hàm.”** Sai. Nó chỉ cho phép đổi cách nhóm mà giữ nguyên thứ tự.

**“Hàm có cùng kiểu là ghép thế nào cũng đúng.”** Sai. Đơn vị và ý nghĩa nghiệp vụ có thể khác nhau.

**“Một pipeline compile được thì nghiệp vụ đúng.”** Sai. Compiler kiểm tra kiểu, không kiểm tra chính sách giá hay bảo toàn thông tin lỗi.

**“Tạo một Function bằng compose khiến dữ liệu được xử lý ngay.”** Sai. Phải gọi `apply` hoặc để một API khác gọi callback.

**“Function composition tự cache kết quả.”** Sai. Không có memoization mặc định.

**“andThen tự chạy các bước song song.”** Sai. Đó là hợp thành phụ thuộc dữ liệu tuần tự.

**“Function luôn thuần vì nó là interface hàm.”** Sai. Callback có thể ghi I/O hoặc capture trạng thái mutable.

**“Với Stream, toàn bộ map thứ nhất chạy xong rồi toàn bộ map thứ hai mới chạy.”** Không được bảo đảm; pipeline có thể xử lý từng phần tử.

**“Stream.map luôn gọi mapper đúng một lần với mọi phần tử.”** Không phải hợp đồng tuyệt đối khi pipeline có tối ưu hóa, short-circuit hoặc terminal phù hợp.

**“Optional.map và Stream.map có cùng thời điểm thực thi.”** Sai. Optional.map chạy khi gọi nếu present; Stream.map là intermediate lazy.

**“`optional.map(f).map(g)` luôn bằng `optional.map(f.andThen(g))`.”** Không nếu `f` có thể trả null và ngữ nghĩa Optional.map biến null thành empty.

**“`flatMap` chỉ là cách viết khác của `compose`.”** Sai. Nó có vai trò hợp thành các hàm trả kết quả đã nằm trong ngữ cảnh và flatten mức bọc tương ứng.

**“thenCompose tự giải quyết timeout và hủy tác vụ.”** Sai. Nó không thay thế quản lý vòng đời tác vụ.

**“Function.identity tạo một bản sao dữ liệu.”** Sai. Nó trả chính giá trị đầu vào theo ngữ nghĩa identity.

**“Đổi tên biến thành f, g, h giúp functional hơn.”** Không. Trong code thực, tên miền rõ thường có ích hơn ký hiệu ngắn.

**“Dùng nhiều compose luôn dễ đọc hơn lời gọi từng bước.”** Không. Một chuỗi dài không có tên có thể làm gỡ lỗi khó hơn.

**“Hàm thuần không có exception.”** Không nhất thiết. Hàm có thể xác định một lỗi trên miền đầu vào không hợp lệ; vẫn cần hợp đồng xử lý lỗi rõ.

**“Nhìn các callback không có log là đủ chứng minh thuần.”** Không. Chúng vẫn có thể đọc clock, random, cache hoặc dependency mutable.

**“Refactor thành một dòng là thành công.”** Không nếu nó đổi thứ tự, mất lỗi hoặc che side effect.

## 34. Bài tập vận dụng

### Bài 1 — Đọc hướng compose cơ bản

Cho:

```java
Function<Integer,Integer> plusFive = x -> x + 5;
Function<Integer,Integer> timesThree = x -> x * 3;
```

Tính `plusFive.andThen(timesThree).apply(2)` và `plusFive.compose(timesThree).apply(2)`. Viết từng bước thay vì đoán đáp số.

### Bài 2 — Ký hiệu toán học

Cho `f:A→B`, `g:B→C`, `h:C→D`. Hãy viết `h ∘ g ∘ f` bằng:

1. `andThen`.
2. `compose`.
3. Lời gọi `apply` lồng nhau.

Chỉ ra bước chạy đầu tiên trong cả ba biểu thức.

### Bài 3 — Tìm lỗi đảo hướng

Một developer viết:

```java
Function<Integer,Integer> pipeline =
        doubleValue.compose(addThree);
```

nhưng tài liệu yêu cầu “nhân đôi trước rồi cộng ba”. Đoạn code có đúng không? Hãy tính đầu vào `4` và viết lại bằng cả `compose`/`andThen` nếu cần.

### Bài 4 — Kiểm tra kiểu

Cho:

```java
Function<String,Integer> length = String::length;
Function<Integer,String> label = n -> "Length=" + n;
Function<Long,Boolean> positive = n -> n > 0L;
```

Những cặp nào có thể nối trực tiếp bằng `andThen`? Muốn nối `length` với `positive`, cần loại phép chuyển đổi kiểu nào? Đừng dùng cast nguy hiểm.

### Bài 5 — Trace theo giá trị

Với `" book "` và các hàm `strip`, `uppercase`, `length`, hãy ghi giá trị/kiểu sau từng bước. Tại sao đổi thứ tự giữa uppercase và strip thường không làm đổi length cho ví dụ này nhưng không thể coi **mọi cặp hàm đều giao hoán**?

### Bài 6 — Lời gọi lồng nhau

Chuyển:

```java
render(calculate(parse(normalize(raw))))
```

thành hai biểu thức Java:

1. `normalizeStep.andThen(...)`.
2. `renderStep.compose(...)`.

Dùng sơ đồ kiểu của `CompositionDirectionDemo` để kiểm tra.

### Bài 7 — Viết một pipeline tái sử dụng

Xây `Function<RawSale,PricedSale>` chỉ đến bước tính tiền. Sau đó thêm `renderStep` bằng `andThen` để tạo pipeline in hóa đơn. Vì sao cách này không cần copy-paste logic parse?

### Bài 8 — Input bất biến

Tạo `RawSale`, gọi `normalize`, rồi kiểm tra record cũ vẫn giữ nguyên khoảng trắng, record mới có SKU chữ hoa. Nếu `RawSale` chứa `StringBuilder` thay cho `String`, cần xem xét vấn đề ownership nào?

### Bài 9 — Test phát hiện đảo thứ tự

Viết JUnit test dùng `x -> x + 3` và `x -> x * 2` để phát hiện khi `compose` bị dùng nhầm thành `andThen`. Vì sao chỉ dùng hai phép cộng có thể khiến test yếu?

### Bài 10 — Luật identity

Dùng `Function.identity()` để kiểm tra kết quả của `identity.andThen(strip)` và `strip.andThen(identity)` bằng `strip` trên một tập chuỗi hợp lệ. Có nên so sánh object Function bằng `equals` không? Vì sao?

### Bài 11 — Luật kết hợp

Tạo ba hàm số nguyên thuần, so sánh `f.andThen(g).andThen(h)` với `f.andThen(g.andThen(h))` trên nhiều đầu vào không tràn. Giải thích vì sao đây không phải phép hoán vị.

### Bài 12 — Parse lỗi

Tạo ba `RawSale`:

1. SKU có khoảng trắng hợp lệ.
2. Quantity `"two"`.
3. Price lớn và quantity 2 gây overflow.

Dự đoán bước nào ném loại exception nào. Viết test bảo đảm pipeline không trả `ReceiptRow` giả thành công.

### Bài 13 — Thay exception bằng Result có tên

Thiết kế kiểu `Result<ReceiptRow,ProcessingError>` hoặc sealed result miền với các lỗi:

- `INVALID_QUANTITY`.
- `INVALID_SKU`.
- `AMOUNT_OVERFLOW`.

Mô tả cách hợp thành fail-fast mà không dùng `Function.andThen` như thể nó tự unwrap `Result`. Không giả định JDK 17 có generic Result sẵn.

### Bài 14 — Optional map/flatMap

Hàm `lookupName(id)` trả `Optional<String>`. Xác định kiểu của:

```java
Optional.of("C01").map(this::lookupName)
Optional.of("C01").flatMap(this::lookupName)
```

Nêu trường hợp không nên flatten vì hai lớp vắng mặt có ý nghĩa khác nhau.

### Bài 15 — Null trong Optional

Viết một `Function<String,String> f` trả null và một `g` không chấp nhận null. So sánh:

```java
Optional.of("x").map(f).map(g)
Optional.of("x").map(f.andThen(g))
```

Vì sao không thể refactor một cách máy móc dù kiểu đầu ra giống nhau?

### Bài 16 — Đọc Stream pipeline

Một stream có `.map(f).map(g).limit(2).toList()`. Có thể kết luận tất cả phần tử nguồn đều được xử lý qua `f` không? Tại sao không được đưa gửi email vào `f` rồi dựa trên terminal operation để bảo đảm mọi email đã gửi?

### Bài 17 — Future và thenCompose

Giả sử `fetchAsync(id)` trả `CompletableFuture<Customer>`. So sánh:

```java
future.thenApply(id -> fetchAsync(id))
future.thenCompose(id -> fetchAsync(id))
```

Xác định hai kiểu kết quả. Trình bày một rủi ro về exception/timeout mà `thenCompose` không tự giải quyết.

### Bài 18 — Predicate và thứ tự

Tạo `notNull` và `nonBlank`. So sánh `notNull.and(nonBlank)` và `nonBlank.and(notNull)` với input null. Vì sao `and` ở đây không thể được hiểu như một `Function.andThen` bình thường?

### Bài 19 — Consumer có tác dụng phụ

Dùng `Consumer.andThen` để in hai dòng log. Nếu consumer đầu ném exception, consumer sau có chạy không? Nếu log là nghiệp vụ quan trọng, điều phối ở boundary cần thêm những quyết định nào về retry và transaction?

### Bài 20 — Sai nghĩa nhưng đúng kiểu

Cho `discountAmount` và `shippingFee` cùng kiểu `Function<Long,Long>`. Viết một pipeline compile nhưng sai vì đưa mức giảm vào nơi cần tổng sau giảm. Đề xuất record theo đơn vị để ngăn sai.

### Bài 21 — Debug một pipeline dài

Một phương thức dùng tám `map` liên tiếp, mỗi callback có tên mơ hồ. Hãy đề xuất cách chia thành các hàm có tên nghiệp vụ, bảng kiểu ở mỗi ranh giới và một bộ test minh họa giá trị trước/sau.

### Bài 22 — Closure mutable

Một lambda nhân số tiền với `policy.multiplier` trong object mutable. Tạo trường hợp cùng đầu vào cho hai kết quả khi multiplier đổi. Viết lại bằng cấu hình bất biến hoặc tham số tường minh.

### Bài 23 — Property-based test

Tạo một tập `RawSale` hợp lệ với SKU, quantity và giá không âm không tràn. So sánh `pipelineAndThen` và `pipelineCompose` trên mọi phần tử. Hãy ghi input tạo ra phản ví dụ nếu hai pipeline không bằng nhau.

### Bài 24 — Chi phí hiệu năng

Một chương trình dựng `pipelineAndThen()` mới bên trong vòng lặp một triệu dòng. Hãy đề xuất di chuyển việc dựng pipeline ra ngoài vòng lặp, sau đó lập kế hoạch benchmark để đo điều này có đáng kể không. Tại sao vẫn cần test kết quả?

### Bài 25 — Khi nào không hợp thành tuyến tính?

Một workflow phải phân nhánh nếu khách không tồn tại, cần retry nếu database timeout, tính phí và gửi email sau commit. Hãy đề xuất kiến trúc **pure core / imperative shell** và kiểu lỗi phù hợp. Vì sao không nên biến mọi bước thành `Function.andThen` đơn giản?

### Câu hỏi tự kiểm tra

**Nếu nhìn thấy `h.compose(g).compose(f)`, phải đọc thứ tự chạy từ đâu và vì sao?**

**Từ `f`, rồi `g`, cuối cùng `h`.** `compose` nói rằng hàm được truyền vào thực thi trước receiver; nên chuỗi `h.compose(g).compose(f)` tương ứng `h(g(f(x)))`, tức đường dữ liệu `x → f → g → h`. Cùng thứ tự có thể diễn đạt bằng `f.andThen(g).andThen(h)`. Hai cách viết khác **hướng đọc cú pháp**, không khác **đường giá trị mong muốn**.

## 35. Tổng kết

Hợp thành hàm giúp xây **một phép biến đổi lớn từ nhiều phép biến đổi nhỏ**, nhưng hiểu được chuỗi phụ thuộc ba yếu tố:

1. **Hướng hợp thành.** Trong Java, `f.andThen(g)` chạy **f rồi g**; `f.compose(g)` chạy **g rồi f**. Ký hiệu toán `g ∘ f` cũng thực hiện **f trước g**.
2. **Kiểu và ngữ nghĩa ở từng ranh giới.** Một đường `A → B → C` phải khớp kiểu, nhưng còn phải đúng đơn vị, invariant và ý nghĩa nghiệp vụ. Compiler không tự nhận ra khi bạn truyền “mức giảm” sang hàm đòi “tiền sau giảm”.
3. **Ngữ cảnh thực thi và hiệu ứng.** Tạo một `Function` chưa chạy dữ liệu; `Stream.map` có thể lazy; `Optional.map` có quy tắc có/không và null; `thenCompose` hợp thành các bước bất đồng bộ. Không có toán tử nào tự biến callback I/O thành hàm thuần.

Hãy ưu tiên những **hàm nhỏ có tên, đầu vào/đầu ra rõ và không có hiệu ứng ẩn**; dùng `andThen` khi muốn đọc thuận chiều dữ liệu và `compose` khi muốn biểu diễn hàm bao ngoài theo ký hiệu toán. Khi có nhiều nhánh lỗi, tác vụ bất đồng bộ hoặc tác dụng phụ, hãy dùng mô hình và ranh giới phù hợp thay vì kéo dài một chuỗi vô nghĩa. Một pipeline tốt là pipeline mà người khác **có thể đọc đúng từ đầu vào đến kết quả, phát hiện lỗi đúng bước và kiểm chứng được bằng test**.
