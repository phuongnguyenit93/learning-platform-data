# Xử lý chuỗi phép tính phụ thuộc bằng Result và flatMap

Một luồng xử lý nghiệp vụ thường gồm nhiều bước **phụ thuộc vào kết quả của bước trước**. Ví dụ, muốn tạo báo giá cho một đơn hàng, hệ thống phải chuẩn hóa mã sản phẩm, đọc số lượng, tìm thông tin sản phẩm, kiểm tra hàng tồn, xác thực mã giảm giá rồi mới tính tổng tiền. Mỗi bước có thể thất bại và **không nên tiếp tục các bước sau khi một tiền điều kiện chưa đạt**.

Một cách viết mệnh lệnh dễ gặp là:

```java
if (sku == null) {
    // Trả lỗi INVALID_SKU.
}
if (quantityText == null) {
    // Trả lỗi INVALID_QUANTITY.
}
// Các nhánh tiếp theo...
```

Khi số bước tăng, logic quyết định, luồng lỗi và kết nối hạ tầng dễ đan xen. Lập trình hàm cho một hướng diễn đạt khác: **mỗi phép tính trả một giá trị `Result<T,E>`**, trong đó `Ok(T)` là kết quả thành công và `Err(E)` là thất bại có cấu trúc. Phép `flatMap` nối các phép tính kiểu `T -> Result<U,E>`:

```text
Result<A,E>
    --flatMap(A -> Result<B,E>)--> Result<B,E>
    --flatMap(B -> Result<C,E>)--> Result<C,E>
```

Nếu một bước trả `Err`, các callback phụ thuộc tiếp theo **không được gọi**; thông tin lỗi được giữ cho caller quyết định xử lý. Nếu bước trả `Ok`, callback nhận giá trị bên trong và tiếp tục công việc.

Bài thuộc chương **Thực hành** trong module **FUNCTIONAL_PROGRAMMING**: thực hành tư duy *pure function*, dữ liệu bất biến, hàm bậc cao, hợp thành, suy luận về tác dụng phụ, và quy luật Monad ở mức cần thiết cho thiết kế Java thực tế. Mục tiêu không phải thay mọi `if` bằng lambda cho bằng được mà là **diễn đạt thành công/thất bại rõ ràng, giữ đúng thứ tự phụ thuộc và tách vùng thuần khỏi ranh giới I/O**.

**Môi trường:** ví dụ chính dùng Java 8+, không cần thư viện ngoài. `Result` ở đây là một kiểu tự xây cho mục đích học tập, không phải class chuẩn có sẵn trong Java 8. Những đoạn code ngắn là ví dụ độc lập hoặc sử dụng kiểu đã định nghĩa trong chương trình hoàn chỉnh bên dưới. Giá tiền minh họa dùng `long` theo đơn vị *cent*; hệ thống thương mại thực tế cần thiết kế tiền tệ, làm tròn, giới hạn số, transaction, tồn kho và bảo mật đầy đủ hơn.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Nhận diện chuỗi **phép tính phụ thuộc** mà bước tiếp theo chỉ chạy khi bước trước thành công.
2. Mô tả `Result<T,E>` như một **kiểu tổng** (*sum type*) gồm `Ok(T)` và `Err(E)`, phân biệt với `null` và `Optional<T>`.
3. Cài `map`, `flatMap`, `mapError`, `fold` cho một `Result` Java 8 có hợp đồng `null` rõ ràng.
4. Chọn đúng `map` cho `T -> U` và `flatMap` cho `T -> Result<U,E>`, tránh `Result<Result<U,E>,E>` không chủ đích.
5. Viết chuỗi xử lý **fail-fast** cho chuẩn hóa, parse, tra cứu, validation và tính toán.
6. Giữ **mã lỗi, trường liên quan và ngữ cảnh** khi truyền lỗi qua các phép biến đổi.
7. Giải thích **short-circuit**: callback nào chạy hoặc bị bỏ qua, và vì sao `flatMap` không tự bắt exception.
8. Phân biệt **lỗi nghiệp vụ dự kiến** với **bug, exception hệ thống và I/O** ở boundary.
9. Kiểm tra các luật **Monad left identity, right identity, associativity** trên kiểu `Result` với callback thuần.
10. Tái cấu trúc một luồng `if/else` dài thành các hàm thuần có tên, test được theo dữ liệu.
11. Hiểu khi nào `flatMap` tuần tự **không phù hợp để tích lũy mọi lỗi độc lập**, và cách thay bằng Validation/Applicative.
12. Tự làm các bài luyện về sequence/traverse, lồng ngữ cảnh, chọn lỗi, chống overflow, logging và kiểm thử.

## 1. Bài toán: tạo báo giá với nhiều điều kiện

Giả sử một use case nhận:

```text
rawSku       = "  book-1 "
quantityText = "3"
couponText   = "WELCOME10"
```

Catalog tại thời điểm xử lý có bản ghi:

```text
sku            = BOOK-1
unitPriceCents = 1_000
available      = 5
```

Chính sách:

- Sản phẩm phải có SKU khác rỗng.
- Số lượng phải là số nguyên dương, không vượt giới hạn đơn hàng.
- SKU phải tồn tại trong catalog.
- Số lượng đặt không được vượt tồn kho của snapshot.
- Không có coupon thì giảm `0`; coupon `WELCOME10` giảm `10%`.
- Tổng tiền phải được tính không tràn kiểu `long`.

Kết quả thành công:

```text
subtotal = 1_000 × 3 = 3_000 cent
discount = 3_000 × 1_000 / 10_000 = 300 cent
total    = 3_000 − 300 = 2_700 cent

Ok(Quote(sku=BOOK-1, quantity=3, total=2700))
```

Với số lượng `"abc"`, kết quả cần là **lỗi có tên** như `Err(INVALID_QUANTITY)`, chứ không phải `null` hay một đối tượng `Quote` thiếu dữ liệu.

### Đồ thị phụ thuộc

```mermaid
flowchart TD
    A["OrderRequest"] --> B["normalizeSku"]
    B --> C{"Ok SKU?"}
    C -->|Err| X["Return Err"]
    C -->|Ok| D["parseQuantity"]
    D --> E{"Ok quantity?"}
    E -->|Err| X
    E -->|Ok| F["catalog.findProduct"]
    F --> G{"Found?"}
    G -->|Err| X
    G -->|Ok| H["ensureStock"]
    H --> I{"Enough stock?"}
    I -->|Err| X
    I -->|Ok| J["parseCoupon"]
    J --> K{"Valid coupon?"}
    K -->|Err| X
    K -->|Ok| L["calculateQuote"]
    L --> M["Ok Quote hoặc Err overflow"]
```

**Điểm thiết kế:** các phép tính trong ví dụ sẽ đọc một **snapshot catalog bất biến**. Đó là dữ liệu đã được cung cấp; chúng không tự gọi database. Khi áp dụng production, thao tác **đọc dữ liệu thật hoặc giữ hàng tồn** cần nằm ở một ranh giới I/O với giao dịch hoặc cơ chế đồng thời phù hợp.

## 2. `Result<T,E>` biểu diễn đúng hai khả năng

Ta viết:

```text
Result<T,E> = Ok(T) | Err(E)
```

Trong đó:

- `T` là kiểu **giá trị thành công**.
- `E` là kiểu **thông tin thất bại**.
- `Ok(value)` **không** đồng nghĩa `value != null` ở mọi thiết kế; trong bài này ta **chủ động cấm `null`** làm payload thành công.
- `Err(error)` trong bài cũng **cấm `null`**, để lỗi luôn có lý do.
- Không có trạng thái vừa `Ok` vừa `Err`.

Ví dụ:

```text
Result<Integer, OrderError>

Ok(3)
Err(OrderError(INVALID_QUANTITY, field=quantity))
```

Một kiểu như `Optional<Integer>` chỉ biểu diễn **có hoặc không có giá trị**. `Result<Integer,OrderError>` cho biết **thất bại vì lý do gì**.

| Tình huống | `Optional<T>` | `Result<T,E>` |
| --- | --- | --- |
| Tìm thấy dữ liệu | `Optional.of(value)` | `Ok(value)` |
| Không có dữ liệu dự kiến | `Optional.empty()` | `Err(NOT_FOUND)` nếu cần lý do |
| Số lượng âm | Dễ mất thông tin | `Err(INVALID_QUANTITY)` |
| Lỗi gồm field/code | Không có sẵn | Payload `E` có cấu trúc |
| Kiểu chuỗi phụ thuộc | `flatMap` | `flatMap` |
| Bắt toàn bộ exception | Không tự động | Cũng **không tự động** |

**Không biến mọi exception thành `Err` một cách mù quáng.** `Result` là kiểu mô hình hóa các thất bại **đã được thiết kế**, không phải một lời hứa tự động bắt `Error`, lỗi lập trình hoặc mọi thao tác I/O.

## 3. Vì sao `null` và exception lan truyền làm code khó suy luận?

Một method trả `Product` hoặc `null`:

```java
Product findProduct(String sku) {
    return catalog.get(sku); // Giả định catalog là Map.
}
```

Caller phải tự nhớ rằng `null` nghĩa là không tìm thấy, và sau đó tránh:

```java
findProduct(sku).priceCents; // Có thể NullPointerException.
```

Một method ném exception cho mọi trường hợp cũng có nhược điểm nếu **lỗi dữ liệu dự kiến xảy ra thường xuyên**, ví dụ import CSV: caller cần đọc tài liệu hoặc thử chạy để biết những kiểu lỗi nào được ném.

Dùng `Result` làm hợp đồng:

```java
Result<Product, OrderError> findProduct(String sku);
```

Caller có thể xử lý `Ok(product)` và `Err(error)` **tường minh**, còn hàm kiểm tra được bằng dữ liệu và giá trị trả về.

Điều này không có nghĩa dùng Result cho **mọi** method. Nếu một phương thức chỉ là `int -> int` với input hợp lệ, thêm `Result` có thể gây rườm rà không cần thiết. Với bug, I/O và lỗi không thể phục hồi, exception vẫn có vai trò phù hợp theo API.

## 4. Ba loại hàm trong một pipeline

Để chọn `map` và `flatMap`, cần nhìn **kiểu đầu ra**.

**Loại 1 — phép biến đổi thuần không có nhánh lỗi trong miền đã hợp lệ:**

```text
formatSku : String -> String
```

**Loại 2 — phép tính có thể thất bại dự kiến:**

```text
parseQuantity : String -> Result<Integer, OrderError>
```

**Loại 3 — hành động có hiệu ứng ngoài:**

```text
loadProductFromDb : String -> effectful operation
```

Loại 1 phù hợp với `map`. Loại 2 phù hợp với `flatMap`. Loại 3 nên được **quản lý ở boundary** hoặc biểu diễn bằng kiểu effect/asynchronous operation có hợp đồng rõ; một lambda gọi DB bên trong `flatMap` vẫn có hiệu ứng.

Ví dụ sơ lược:

```java
Result<String, OrderError> sku = normalizeSku(rawSku);

Result<Integer, OrderError> length =
    sku.map(String::length);

Result<Product, OrderError> product =
    sku.flatMap(catalog::findProduct);
```

Ở đây `catalog` là **snapshot bất biến** và `findProduct` trả `Result`. Đọc database thật sẽ có ngữ nghĩa khác, dù chữ ký có thể giống.

## 5. `map`: biến đổi phần thành công, giữ phần lỗi

Ký hiệu:

\[
map : (T \rightarrow U) \rightarrow Result<T,E> \rightarrow Result<U,E>
\]

Quy tắc:

```text
Ok(x).map(f)  = Ok(f(x))
Err(e).map(f) = Err(e)
```

Trong Java:

```java
Result<Integer, OrderError> parsed =
    Result.ok(3);

Result<Integer, OrderError> doubled =
    parsed.map(n -> n * 2);

// Ok(6)
```

Với lỗi:

```java
Result<Integer, OrderError> invalid =
    Result.err(OrderError.of(
        ErrorCode.INVALID_QUANTITY,
        "quantity"
    ));

Result<Integer, OrderError> unchanged =
    invalid.map(n -> n * 2);

// Vẫn Err(INVALID_QUANTITY); callback không được gọi.
```

### `map` không dùng để kết nối hàm trả `Result`

Nếu hàm `f` trả `Result<U,E>`, ta có:

```java
Result<Result<U, E>, E> nested =
    input.map(f);
```

Đây là **hai lớp ngữ cảnh**, không phải lỗi biên dịch. Nhưng pipeline thường mong **một** `Result<U,E>` để caller không phải kiểm tra thành công hai lần.

Đó là lý do cần `flatMap`.

## 6. `flatMap`: nối một phép tính có thể thất bại

Ký hiệu:

\[
flatMap : (T \rightarrow Result<U,E>)
          \rightarrow Result<T,E>
          \rightarrow Result<U,E>
\]

Quy tắc:

```text
Ok(x).flatMap(f)  = f(x)
Err(e).flatMap(f) = Err(e)
```

Ví dụ:

```java
Result<String, OrderError> normalized =
    normalizeSku("  book-1 ");

Result<Product, OrderError> product =
    normalized.flatMap(catalog::findProduct);
```

Nếu SKU chuẩn hóa được, callback nhận `"BOOK-1"` và tìm sản phẩm. Nếu chuẩn hóa thất bại, thao tác tra cứu **không chạy**.

Ví dụ khác với hai phép tính phụ thuộc:

```java
Result<Integer, OrderError> quantity =
    parseQuantity("3");

Result<Integer, OrderError> allowed =
    quantity.flatMap(n ->
        n <= available
            ? Result.ok(n)
            : Result.err(OrderError.of(
                ErrorCode.INSUFFICIENT_STOCK,
                "quantity"
            ))
    );
```

Phép `flatMap` chỉ làm hai việc cốt lõi: **truyền giá trị thành công vào bước sau** hoặc **giữ lỗi bước trước**. Nó không tự mở transaction, rollback, retry, log hay bắt exception.

## 7. `map` và `flatMap` dưới góc nhìn kiểu dữ liệu

| Phép | Callback nhận | Callback trả | Toàn biểu thức trả |
| --- | --- | --- | --- |
| `map(f)` | `T` | `U` | `Result<U,E>` |
| `flatMap(f)` | `T` | `Result<U,E>` | `Result<U,E>` |
| `mapError(g)` | `E` | `F` | `Result<T,F>` |
| `fold(ok,err)` | `T` hoặc `E` | Cùng `R` | `R` |

Một cây quyết định ngắn:

```mermaid
flowchart TD
    A["Đã có Result<T,E>"] --> B{"Callback trả kiểu gì?"}
    B -->|"U"| C["map"]
    B -->|"Result<U,E>"| D["flatMap"]
    B -->|"Chuyển đổi lỗi E -> F"| E["mapError"]
    A --> F{"Cần rời Result?"}
    F -->|Có| G["fold / match tại boundary"]
```

**Không nên dùng `map` với callback trả `Result` rồi cố ép kiểu để làm phẳng.** Generic type đang báo cho bạn rằng dữ liệu thật sự đang lồng một ngữ cảnh.

## 8. Short-circuit có nghĩa gì trong thực tế?

Với các bước:

```text
step1 -> step2 -> step3 -> step4
```

nếu `step2` trả `Err`, thì **callback của `step3`, `step4` không được gọi** trong một chuỗi `flatMap` đúng hợp đồng.

```java
Result<Integer, String> result = Result.<Integer, String>ok(2)
    .flatMap(n -> Result.<Integer, String>err("STOP"))
    .map(n -> n * 100)
    .flatMap(n -> Result.<Integer, String>ok(n + 1));

// Err("STOP")
```

Trong một test, có thể dùng counter **chỉ để đo hành vi**:

```java
AtomicInteger calls = new AtomicInteger();

Result<Integer, String> result =
    Result.<Integer, String>err("BAD_INPUT")
        .flatMap(n -> {
            calls.incrementAndGet();
            return Result.<Integer, String>ok(n + 1);
        });

// calls.get() == 0
```

`AtomicInteger` ở đây thuộc bộ **kiểm thử cơ chế**, không phải thành phần của hàm nghiệp vụ thuần.

### Short-circuit không hồi tố

Giả sử `step1` đã gọi API gửi email rồi `step2` trả `Err`. Result **không hoàn tác email** đã gửi. Khi luồng có I/O, phải thiết kế **transaction, idempotency, compensation và quản lý lỗi ngoài** theo yêu cầu.

## 9. Lỗi có cấu trúc: `E` không nhất thiết là `String`

Một lỗi chỉ là chuỗi:

```text
Err("bad")
```

không nói rõ field nào sai, lỗi nào cần hiển thị hay ghi log.

Một kiểu lỗi tốt hơn:

```java
enum ErrorCode {
    INVALID_SKU,
    INVALID_QUANTITY,
    UNKNOWN_PRODUCT,
    INSUFFICIENT_STOCK,
    INVALID_COUPON,
    AMOUNT_OVERFLOW
}

final class OrderError {
    final ErrorCode code;
    final String field;

    OrderError(ErrorCode code, String field) {
        this.code = code;
        this.field = field;
    }
}
```

Tầng UI có thể ánh xạ `ErrorCode` sang thông báo đa ngôn ngữ, còn test có thể so mã lỗi mà không phụ thuộc câu chữ.

**Không nhúng thông tin nhạy cảm** như token, thông tin thẻ thanh toán hoặc payload người dùng vào error/exception chỉ để tiện gỡ lỗi.

### Giữ lỗi và thêm context

`flatMap` thường **giữ nguyên `Err(e)`** khi bước trước thất bại. Nếu boundary cần thêm ngữ cảnh an toàn, hãy dùng `mapError` hoặc một loại lỗi có thông tin bước:

```java
Result<Quote, ServiceError> response =
    quoteResult.mapError(e ->
        new ServiceError("issueQuote", e.code())
    );
```

`ServiceError` là kiểu minh họa. Điều kiện quan trọng là **không làm mất nguyên nhân hữu ích** và không nhầm lỗi nghiệp vụ với lỗi hệ thống.

## 10. `fold`: rời ngữ cảnh Result ở ranh giới

Khi đã kết thúc chuỗi xử lý, caller phải quyết định xử lý hai nhánh:

```java
String message = result.fold(
    quote -> "TOTAL=" + quote.totalCents,
    error -> "ERROR=" + error.code
);
```

`fold` không làm mất lỗi trước khi caller chọn cách chuyển đổi; nó yêu cầu người dùng Result cung cấp **cả hai hàm xử lý**.

Một controller có thể dùng:

```text
Ok(Quote)            -> HTTP 200 + DTO
Err(INVALID_SKU)     -> HTTP 400 + mã lỗi
Err(UNKNOWN_PRODUCT) -> HTTP 404 hoặc quy ước API
Err(STOCK...)        -> HTTP 409 hoặc quy ước API
```

Các status HTTP trên chỉ là **ví dụ chính sách**, không phải quy tắc tự động áp cho mọi API. Tầng giao tiếp chịu trách nhiệm chuẩn hóa response; hàm tính báo giá thuần chỉ trả dữ liệu.

## 11. Vì sao cần dữ liệu bất biến trong bài thực hành?

Nếu catalog hoặc sản phẩm bị sửa **giữa hai bước**, một pipeline thuần trên các biến tham chiếu chưa chắc có snapshot nhất quán.

Hướng dùng **value object**:

```java
final class Product {
    final String sku;
    final long unitPriceCents;
    final int available;

    Product(String sku, long price, int available) {
        this.sku = sku;
        this.unitPriceCents = price;
        this.available = available;
    }
}
```

Kiểu ở ví dụ chỉ gồm `String`, `long`, `int`, là các thành phần không tự bị sửa sau khi tạo. Snapshot catalog dùng **bản sao map** và `unmodifiableMap`, tránh caller sửa cấu trúc map sau khi bàn giao.

```java
this.products = Collections.unmodifiableMap(
    new HashMap<>(products)
);
```

**Giới hạn:** copy Map là copy nông. Muốn snapshot bất biến sâu, các object `Product` bên trong cũng phải bất biến thực sự. Dữ liệu **bất biến** không bảo đảm dữ liệu **còn mới** khi ghi tồn kho; cập nhật nguyên tử, version hoặc transaction vẫn là trách nhiệm boundary.

## 12. Quy trình thiết kế từng bước, trước khi code

Đừng mở đầu bằng một expression có tám dấu ngoặc. Hãy lập bảng chữ ký:

| Bước | Hàm | Kết quả | Điều kiện để bước sau chạy |
| --- | --- | --- | --- |
| 1 | `normalizeSku(String)` | `Result<String,OrderError>` | SKU khác rỗng |
| 2 | `parseQuantity(String)` | `Result<Integer,OrderError>` | Số nguyên dương hợp lệ |
| 3 | `snapshot.findProduct(String)` | `Result<Product,OrderError>` | Có sản phẩm |
| 4 | `ensureStock(Product,int)` | `Result<Product,OrderError>` | Số lượng đủ |
| 5 | `parseCoupon(String)` | `Result<Integer,OrderError>` | Coupon đúng |
| 6 | `calculateQuote(Product,int,int)` | `Result<Quote,OrderError>` | Không overflow |

Lưu ý bước 4 cần **cả Product lẫn quantity**, còn bước 6 cần **Product, quantity và tỷ lệ giảm**. Java không có do-notation cho Monad; cách đơn giản là **lambda lồng để giữ các giá trị đã biết trong closure**:

```text
sku ->
  quantity ->
    product ->
      discount ->
        calculateQuote(product, quantity, discount)
```

Với pipeline dài hơn, nên tạo một **value object trung gian** như `ValidatedOrder` hoặc tách hàm có tên, thay vì lồng vô hạn.

## 13. Chương trình Java 8 hoàn chỉnh: `ResultFlatMapPractice.java`

Ví dụ sau có thể lưu thành một file `ResultFlatMapPractice.java`, biên dịch bằng Java 8+ mà không cần thư viện phụ:

```text
javac ResultFlatMapPractice.java
java ResultFlatMapPractice
```

Chương trình có năm nhóm thành phần:

1. Kiểu `Result<T,E>` mang nhánh thành công hoặc lỗi.
2. `ErrorCode` và `OrderError` mô hình hóa lỗi nghiệp vụ.
3. `Product`, `OrderRequest`, `Quote`, `CatalogSnapshot` chứa dữ liệu.
4. Các hàm `normalizeSku`, `parseQuantity`, `ensureStock`, `parseCoupon`, `calculateQuote`.
5. Hai hàm điều phối thuần `quote` và `quoteForSku`, cùng `main` để kiểm thử các trường hợp.

```java
import java.util.Collections;
import java.util.HashMap;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.function.Function;

public final class ResultFlatMapPractice {

    // Một kiểu tổng: đúng một trong Ok(value) hoặc Err(error).
    static final class Result<T, E> {
        private final boolean success;
        private final T value;
        private final E error;

        private Result(boolean success, T value, E error) {
            this.success = success;
            this.value = value;
            this.error = error;
        }

        static <T, E> Result<T, E> ok(T value) {
            return new Result<>(
                true,
                Objects.requireNonNull(value, "Ok(null) is invalid"),
                null
            );
        }

        static <T, E> Result<T, E> err(E error) {
            return new Result<>(
                false,
                null,
                Objects.requireNonNull(error, "Err(null) is invalid")
            );
        }

        boolean isOk() {
            return success;
        }

        T value() {
            if (!success) {
                throw new IllegalStateException("Result is Err");
            }
            return value;
        }

        E error() {
            if (success) {
                throw new IllegalStateException("Result is Ok");
            }
            return error;
        }

        <U> Result<U, E> map(
            Function<? super T, ? extends U> f
        ) {
            Objects.requireNonNull(f, "mapper");
            return success
                ? Result.<U, E>ok(f.apply(value))
                : Result.<U, E>err(error);
        }

        <U> Result<U, E> flatMap(
            Function<? super T, ? extends Result<U, E>> f
        ) {
            Objects.requireNonNull(f, "binder");
            return success
                ? Objects.requireNonNull(
                    f.apply(value),
                    "flatMap callback returned null"
                )
                : Result.<U, E>err(error);
        }

        <F> Result<T, F> mapError(
            Function<? super E, ? extends F> f
        ) {
            Objects.requireNonNull(f, "error mapper");
            return success
                ? Result.<T, F>ok(value)
                : Result.<T, F>err(f.apply(error));
        }

        <R> R fold(
            Function<? super T, ? extends R> onOk,
            Function<? super E, ? extends R> onErr
        ) {
            Objects.requireNonNull(onOk, "onOk");
            Objects.requireNonNull(onErr, "onErr");
            return success
                ? onOk.apply(value)
                : onErr.apply(error);
        }

        @Override
        public boolean equals(Object other) {
            if (this == other) return true;
            if (!(other instanceof Result)) return false;
            Result<?, ?> that = (Result<?, ?>) other;
            return success == that.success
                && (success
                    ? Objects.equals(value, that.value)
                    : Objects.equals(error, that.error));
        }

        @Override
        public int hashCode() {
            return Objects.hash(
                success,
                success ? value : error
            );
        }

        @Override
        public String toString() {
            return success ? "Ok(" + value + ")" : "Err(" + error + ")";
        }
    }

    enum ErrorCode {
        INVALID_SKU,
        INVALID_QUANTITY,
        UNKNOWN_PRODUCT,
        INSUFFICIENT_STOCK,
        INVALID_COUPON,
        AMOUNT_OVERFLOW
    }

    static final class OrderError {
        final ErrorCode code;
        final String field;

        private OrderError(ErrorCode code, String field) {
            this.code = Objects.requireNonNull(code);
            this.field = Objects.requireNonNull(field);
        }

        static OrderError of(ErrorCode code, String field) {
            return new OrderError(code, field);
        }

        @Override
        public boolean equals(Object obj) {
            if (this == obj) return true;
            if (!(obj instanceof OrderError)) return false;
            OrderError other = (OrderError) obj;
            return code == other.code && field.equals(other.field);
        }

        @Override
        public int hashCode() {
            return Objects.hash(code, field);
        }

        @Override
        public String toString() {
            return code + "[field=" + field + "]";
        }
    }

    static final class OrderRequest {
        final String rawSku;
        final String quantityText;
        final String couponText;

        // Cho phép input null để hàm validation biểu diễn lỗi.
        OrderRequest(
            String rawSku,
            String quantityText,
            String couponText
        ) {
            this.rawSku = rawSku;
            this.quantityText = quantityText;
            this.couponText = couponText;
        }
    }

    static final class Product {
        final String sku;
        final long unitPriceCents;
        final int available;

        Product(String sku, long price, int available) {
            this.sku = Objects.requireNonNull(sku);
            if (price < 0L || available < 0) {
                throw new IllegalArgumentException(
                    "Invalid product snapshot"
                );
            }
            this.unitPriceCents = price;
            this.available = available;
        }
    }

    static final class CatalogSnapshot {
        private final Map<String, Product> products;

        CatalogSnapshot(Map<String, Product> products) {
            this.products = Collections.unmodifiableMap(
                new HashMap<>(
                    Objects.requireNonNull(products)
                )
            );
        }

        Result<Product, OrderError> findProduct(String sku) {
            Product product = products.get(sku);
            if (product == null) {
                return Result.err(OrderError.of(
                    ErrorCode.UNKNOWN_PRODUCT,
                    "sku"
                ));
            }
            return Result.ok(product);
        }
    }

    static final class Quote {
        final String sku;
        final int quantity;
        final long subtotalCents;
        final long discountCents;
        final long totalCents;

        Quote(
            String sku,
            int quantity,
            long subtotalCents,
            long discountCents,
            long totalCents
        ) {
            this.sku = Objects.requireNonNull(sku);
            this.quantity = quantity;
            this.subtotalCents = subtotalCents;
            this.discountCents = discountCents;
            this.totalCents = totalCents;
        }

        @Override
        public boolean equals(Object obj) {
            if (this == obj) return true;
            if (!(obj instanceof Quote)) return false;
            Quote other = (Quote) obj;
            return quantity == other.quantity
                && subtotalCents == other.subtotalCents
                && discountCents == other.discountCents
                && totalCents == other.totalCents
                && sku.equals(other.sku);
        }

        @Override
        public int hashCode() {
            return Objects.hash(
                sku, quantity, subtotalCents,
                discountCents, totalCents
            );
        }

        @Override
        public String toString() {
            return "Quote{sku=" + sku
                + ", qty=" + quantity
                + ", subtotal=" + subtotalCents
                + ", discount=" + discountCents
                + ", total=" + totalCents + "}";
        }
    }

    // Bước 1: lỗi dữ liệu được biểu diễn bằng Result.
    static Result<String, OrderError> normalizeSku(String raw) {
        if (raw == null || raw.trim().isEmpty()) {
            return Result.err(OrderError.of(
                ErrorCode.INVALID_SKU, "sku"
            ));
        }
        return Result.ok(
            raw.trim().toUpperCase(Locale.ROOT)
        );
    }

    // Bước 2: kiểm tra định dạng và miền số lượng.
    static Result<Integer, OrderError> parseQuantity(String raw) {
        if (raw == null) {
            return Result.err(OrderError.of(
                ErrorCode.INVALID_QUANTITY, "quantity"
            ));
        }

        try {
            int quantity = Integer.parseInt(raw.trim());
            if (quantity <= 0 || quantity > 1_000) {
                return Result.err(OrderError.of(
                    ErrorCode.INVALID_QUANTITY, "quantity"
                ));
            }
            return Result.ok(quantity);
        } catch (NumberFormatException ex) {
            return Result.err(OrderError.of(
                ErrorCode.INVALID_QUANTITY, "quantity"
            ));
        }
    }

    // Bước 4: phụ thuộc đồng thời vào sản phẩm và số lượng.
    static Result<Product, OrderError> ensureStock(
        Product product,
        int quantity
    ) {
        if (product.available < quantity) {
            return Result.err(OrderError.of(
                ErrorCode.INSUFFICIENT_STOCK, "quantity"
            ));
        }
        return Result.ok(product);
    }

    // Bước 5: dùng điểm cơ bản. 1000 bps = 10%.
    static Result<Integer, OrderError> parseCoupon(String raw) {
        if (raw == null || raw.trim().isEmpty()) {
            return Result.ok(0);
        }
        String coupon = raw.trim().toUpperCase(Locale.ROOT);
        if ("WELCOME10".equals(coupon)) {
            return Result.ok(1_000);
        }
        return Result.err(OrderError.of(
            ErrorCode.INVALID_COUPON, "coupon"
        ));
    }

    // Bước 6: chuyển arithmetic overflow thành lỗi dự kiến.
    static Result<Quote, OrderError> calculateQuote(
        Product product,
        int quantity,
        int discountBps
    ) {
        try {
            long subtotal = Math.multiplyExact(
                product.unitPriceCents,
                (long) quantity
            );
            long weightedDiscount = Math.multiplyExact(
                subtotal,
                (long) discountBps
            );
            long discount = weightedDiscount / 10_000L;
            long total = Math.subtractExact(subtotal, discount);
            return Result.ok(new Quote(
                product.sku, quantity, subtotal, discount, total
            ));
        } catch (ArithmeticException ex) {
            return Result.err(OrderError.of(
                ErrorCode.AMOUNT_OVERFLOW, "total"
            ));
        }
    }

    // Public use-case thuần trên OrderRequest và catalog snapshot.
    static Result<Quote, OrderError> quote(
        OrderRequest request,
        CatalogSnapshot catalog
    ) {
        Objects.requireNonNull(request);
        Objects.requireNonNull(catalog);

        return normalizeSku(request.rawSku)
            .flatMap(sku -> quoteForSku(request, catalog, sku));
    }

    // Tách helper để nesting thể hiện dependency rõ hơn.
    private static Result<Quote, OrderError> quoteForSku(
        OrderRequest request,
        CatalogSnapshot catalog,
        String sku
    ) {
        return parseQuantity(request.quantityText)
            .flatMap(quantity ->
                catalog.findProduct(sku)
                    .flatMap(product ->
                        ensureStock(product, quantity)
                            .flatMap(validProduct ->
                                parseCoupon(request.couponText)
                                    .flatMap(bps ->
                                        calculateQuote(
                                            validProduct,
                                            quantity,
                                            bps
                                        )
                                    )
                            )
                    )
            );
    }

    static void show(
        String label,
        Result<Quote, OrderError> result
    ) {
        String line = result.fold(
            value -> "OK " + value,
            error -> "ERR " + error
        );
        System.out.println(label + " -> " + line);
    }

    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        Map<String, Product> data = new HashMap<>();
        data.put("BOOK-1", new Product("BOOK-1", 1_000L, 5));
        data.put("LUX", new Product(
            "LUX", Long.MAX_VALUE, 2
        ));

        CatalogSnapshot catalog = new CatalogSnapshot(data);

        Result<Quote, OrderError> success = quote(
            new OrderRequest(
                "  book-1 ", "3", "WELCOME10"
            ),
            catalog
        );

        show("success", success);
        check(success.isOk(), "Expected a quote");
        check(success.value().subtotalCents == 3_000L,
            "Wrong subtotal");
        check(success.value().discountCents == 300L,
            "Wrong discount");
        check(success.value().totalCents == 2_700L,
            "Wrong total");

        Result<Quote, OrderError> wrongQuantity = quote(
            new OrderRequest("BOOK-1", "abc", ""),
            catalog
        );
        show("quantity", wrongQuantity);
        check(!wrongQuantity.isOk()
            && wrongQuantity.error().code
                == ErrorCode.INVALID_QUANTITY,
            "Expected quantity error"
        );

        show("sku", quote(
            new OrderRequest("   ", "3", ""),
            catalog
        ));

        show("unknown", quote(
            new OrderRequest("MISSING", "3", ""),
            catalog
        ));

        show("stock", quote(
            new OrderRequest("BOOK-1", "6", ""),
            catalog
        ));

        show("coupon", quote(
            new OrderRequest("BOOK-1", "3", "UNKNOWN"),
            catalog
        ));

        show("overflow", quote(
            new OrderRequest("LUX", "2", ""),
            catalog
        ));

        show("noCoupon", quote(
            new OrderRequest("BOOK-1", "2", ""),
            catalog
        ));

        System.out.println("All checks passed");
    }
}
```

**Kết quả dự kiến** theo logic ví dụ:

```text
success -> OK Quote{sku=BOOK-1, qty=3, subtotal=3000, discount=300, total=2700}
quantity -> ERR INVALID_QUANTITY[field=quantity]
sku -> ERR INVALID_SKU[field=sku]
unknown -> ERR UNKNOWN_PRODUCT[field=sku]
stock -> ERR INSUFFICIENT_STOCK[field=quantity]
coupon -> ERR INVALID_COUPON[field=coupon]
overflow -> ERR AMOUNT_OVERFLOW[field=total]
noCoupon -> OK Quote{sku=BOOK-1, qty=2, subtotal=2000, discount=0, total=2000}
All checks passed
```

### Các giả định và giới hạn

- `CatalogSnapshot` là dữ liệu trong bộ nhớ, **không phải adapter JDBC**.
- `Product` chỉ chứa `String`, `long`, `int` bất biến; nếu sản phẩm có nested collection mutable thì cần kiểm soát deep immutability.
- `quote()` trả lỗi đầu tiên theo thứ tự pipeline đã định, **không thu mọi lỗi cùng lúc**.
- `parseQuantity` và `parseCoupon` xử lý thất bại **được dự kiến**; `calculateQuote` chủ động chuyển riêng `ArithmeticException` phát sinh do phép toán số thành lỗi overflow.
- Công thức nhân `subtotal * discountBps` có thể tràn trước khi chia, dù kết quả đã chia có thể biểu diễn bằng `long`. Đó là **chính sách tính toán cố ý đơn giản**, không đủ cho mọi nghiệp vụ tiền tệ.
- `Result` không tự bắt exception do callback ném; ví dụ chỉ chuyển thành `Err` ở **nơi đã xác định rõ lỗi nào phải xử lý**.
- Trường `OrderRequest` được giữ nguyên; các hàm chuẩn hóa tạo `String` mới, không sửa input.
- `main` dùng `System.out` và `AssertionError` để **minh họa kiểm thử tại boundary**. Phép `quote` vẫn thuần đối với snapshot đã cung cấp.
- Đây chưa phải hệ thống đặt hàng: chưa có transaction, authorization, idempotency, reserve stock, rounding/tax policy hoặc ghi báo giá bền vững.

## 14. Lần theo một yêu cầu thành công

Với:

```java
OrderRequest req =
    new OrderRequest("  book-1 ", "3", "WELCOME10");
```

Chuỗi đánh giá:

| Bước | Đầu vào | Kết quả |
| --- | --- | --- |
| `normalizeSku` | `"  book-1 "` | `Ok("BOOK-1")` |
| `parseQuantity` | `"3"` | `Ok(3)` |
| `findProduct` | `"BOOK-1"` | `Ok(Product(...))` |
| `ensureStock` | `available=5`, `quantity=3` | `Ok(Product(...))` |
| `parseCoupon` | `"WELCOME10"` | `Ok(1000)` |
| `calculateQuote` | Giá 1000, số lượng 3, giảm 1000 bps | `Ok(Quote(total=2700))` |

Hàm `flatMap` nối các kết quả và **mở từng giá trị thành công** trong phạm vi lambda tương ứng. Khi bước 6 cần ba biến `validProduct`, `quantity`, `bps`, những biến đó còn sẵn thông qua closure trong các hàm lồng.

Từng bước đều là **phép biến đổi dữ liệu**; không cần gọi database hoặc gửi request trong lõi tính toán.

## 15. Lần theo một yêu cầu thất bại

Với `quantityText="abc"`:

```text
normalizeSku("BOOK-1") -> Ok("BOOK-1")
parseQuantity("abc")   -> Err(INVALID_QUANTITY)

findProduct             -> KHÔNG CHẠY
ensureStock             -> KHÔNG CHẠY
parseCoupon             -> KHÔNG CHẠY
calculateQuote          -> KHÔNG CHẠY
```

Đây là **fail-fast**. Nếu người dùng gửi đồng thời SKU không tồn tại và coupon không hợp lệ, pipeline này có thể chỉ trả `UNKNOWN_PRODUCT`, vì nó thất bại trước khi đọc coupon. Điều này **không chứng minh coupon hợp lệ**.

### Error precedence là hợp đồng thiết kế

Thứ tự stage quyết định **lỗi nào được quan sát trước**:

```text
normalize -> parseQuantity -> lookup -> stock -> coupon -> calculate
```

Đổi thứ tự validation có thể làm **lỗi đầu tiên được trả** khác nhau, dù cả hai cách đều dừng khi gặp lỗi. Vì vậy không thể đảo stage tùy tiện chỉ vì mỗi hàm riêng rẽ thuần.

Khi product yêu cầu báo **mọi lỗi độc lập**, hãy dùng `Validation` tích lũy hoặc chiến lược kiểm tra độc lập có chủ đích; `Result.flatMap` tuần tự không được thiết kế cho nhu cầu đó.

## 16. Vì sao `flatMap` nối chuỗi chứ không “tự xóa tất cả điều kiện”?

Một vài điều kiện vẫn nằm trong hàm thuần:

```java
static Result<Product, OrderError> ensureStock(
    Product product, int quantity
) {
    return product.available >= quantity
        ? Result.ok(product)
        : Result.err(OrderError.of(
            ErrorCode.INSUFFICIENT_STOCK, "quantity"
        ));
}
```

`flatMap` **không thay thế validation**, mà **định nghĩa cách kết nối kết quả validation**.

Cũng không cần xóa `if` trong implementation của `Result`:

```java
if (success) {
    return f.apply(value);
}
return Result.err(error);
```

Việc giữ vài nhánh rõ ràng trong **abstraction nhỏ, có luật** có thể làm code người gọi đơn giản hơn rất nhiều. FP không phải cuộc thi giảm số từ khóa `if`.

## 17. `mapError`: chuyển miền lỗi ở ranh giới

Giả sử API công khai sử dụng lỗi riêng `ApiError`:

```java
final class ApiError {
    final String code;
    final String field;

    ApiError(String code, String field) {
        this.code = code;
        this.field = field;
    }
}
```

Ta có thể chuyển:

```java
Result<Quote, ApiError> response =
    quote(request, catalog).mapError(
        err -> new ApiError(
            err.code.name(),
            err.field
        )
    );
```

Điều này **không tính lại quote** và không biến một `Ok` thành `Err`. Nó chỉ biến lỗi của nhánh `Err` theo chức năng đã cung cấp.

Với chương trình đầy đủ, `Quote` và `Result` là nested types trong `ResultFlatMapPractice`; snippet trên là ví dụ nếu đặt vào cùng lớp hoặc tham chiếu tên đầy đủ phù hợp.

**Chú ý:** `mapError` có thể dùng để **thêm context có cấu trúc**, nhưng nếu nó xóa mất mã lỗi gốc hoặc biến tất cả lỗi thành `"UNKNOWN"`, hệ thống sẽ khó chẩn đoán hơn. Tách lỗi miền, lỗi hạ tầng và lỗi giao tiếp theo đúng trách nhiệm.

## 18. `fold` sau khi hoàn tất: xử lý một lần

Tại boundary:

```java
String display = quote(request, catalog).fold(
    q -> "Giá cuối: " + q.totalCents + " cent",
    e -> "Không thể báo giá: " + e.code.name()
);
```

Trong core, ta **giữ nguyên `Result`** cho caller có thông tin đầy đủ. Tầng giao tiếp dùng `fold` khi đã phải chuyển thành thông điệp, HTTP response hoặc CLI output.

Nếu UI cần phân biệt từng lỗi:

```java
return response.fold(
    q -> ApiResponse.ok(q),
    e -> ApiResponse.error(
        errorPolicy.statusFor(e.code),
        e.code.name()
    )
);
```

`ApiResponse` và `errorPolicy` là những kiểu giao tiếp giả định; chúng thuộc adapter/application boundary, không phải phần của ví dụ chạy độc lập.

**Tránh gọi `value()` bừa bãi:** trong kiểu `Result` minh họa, `value()` trên `Err` ném `IllegalStateException`. Dùng `flatMap`/`map`/`fold` thay vì kiểm tra rời rạc ở mọi stage.

## 19. `Result` và exception có quan hệ thế nào?

Trong chương trình thực hành, có một ví dụ chuyển exception thành giá trị:

```java
try {
    return Result.ok(Integer.parseInt(raw));
} catch (NumberFormatException ex) {
    return Result.err(OrderError.of(
        ErrorCode.INVALID_QUANTITY, "quantity"
    ));
}
```

Đây là cách hợp lý vì **sai định dạng số** là lỗi dữ liệu được dự kiến.

Ngược lại:

```java
try {
    return operation();
} catch (Throwable ex) {
    return Result.err("ANYTHING_FAILED");
}
```

là thiết kế nguy hiểm: nó có thể bắt cả `Error` nghiêm trọng, làm mất nguyên nhân và nhập nhằng lỗi lập trình với lỗi nghiệp vụ.

**Quy tắc thực hành:**

- Trả `Err` cho **những nhánh thất bại được mô hình hóa rõ**.
- Với lỗi hạ tầng cần kiểm soát, dùng loại lỗi hạ tầng có cause/metadata phù hợp hoặc để exception lan lên tầng chịu trách nhiệm.
- Không biến `null` do bug thành `Ok(null)` khi constructor cấm null.
- Không tự động retry phép tính có side effect nếu chưa có idempotency.
- `flatMap` không có nghĩa “catch mọi exception rồi gọi tiếp”.

## 20. Dữ liệu bên ngoài phải được chụp theo thời điểm

Trong code thật:

```text
HTTP request
    -> đọc PriceCatalog thật
    -> snapshot Product và giá
    -> quote(snapshot) với Result/flatMap
    -> giao dịch ghi hoặc trả HTTP
```

Nếu `findProduct` tự mở DB trong callback:

```java
.flatMap(sku -> jdbcRepository.findProduct(sku))
```

thì chuỗi vẫn **đúng kiểu**, nhưng không còn là **functional core thuần**. Ngoài lỗi nghiệp vụ, ứng dụng phải xét timeout, transaction, authorization, retry, resource lifecycle và race với giao dịch khác.

**Tính đúng trên snapshot không bảo đảm số lượng tồn kho vẫn đủ ở thời điểm ghi.** Chẳng hạn, `ensureStock` kiểm tra có 5 đơn vị, nhưng giao dịch khác có thể lấy mất hàng trước khi commit. Cần conditional update/optimistic locking/transaction ở ranh giới, không chỉ thêm một phép `flatMap`.

## 21. Thực hành nhỏ: sửa lỗi Result lồng nhau

Giả sử có:

```java
Function<String, Result<Integer, OrderError>> parser =
    ResultFlatMapPractice::parseQuantity;

Result<String, OrderError> text =
    Result.ok("3");
```

Nếu dùng:

```java
Result<Result<Integer, OrderError>, OrderError> nested =
    text.map(parser);
```

ta có:

```text
Ok(Ok(3))
```

Để caller có **một lớp lỗi duy nhất**:

```java
Result<Integer, OrderError> flat =
    text.flatMap(parser);

// Ok(3)
```

Đặt một đầu vào sai:

```java
Result<String, OrderError> text = Result.ok("N/A");

Result<Integer, OrderError> flat =
    text.flatMap(parser);

// Err(INVALID_QUANTITY)
```

**Vì sao `flatMap` không phải `flatten` vô điều kiện?** Nó nhận **hàm** từ `T` sang `Result<U,E>` và chỉ gọi hàm nếu nguồn có `Ok`. Một hàm `flatten` độc lập có thể làm phẳng `Result<Result<U,E>,E>`, nhưng `flatMap` gộp **biến đổi + làm phẳng** theo một bước.

### Kiểm tra kiểu trước khi sửa code

```text
map      : Result<T,E> + (T -> U)
           -> Result<U,E>

map(f) khi f : T -> Result<U,E>
         -> Result<Result<U,E>,E>

flatMap  : Result<T,E> + (T -> Result<U,E>)
           -> Result<U,E>
```

Kiểu trả về là **tín hiệu thiết kế**, không nên vội ép kiểu để bỏ cảnh báo generic.

## 22. Thực hành với danh sách: `traverse`

Một lỗi quen thuộc là danh sách gồm nhiều chuỗi và **mỗi chuỗi cần parse**:

```java
List<String> raw = Arrays.asList("1", "2", "3");
```

Ta cần:

```text
List<String>
  -> Result<List<Integer>, OrderError>
```

Nếu có phần tử lỗi, **fail-fast tại phần tử đầu tiên theo thứ tự duyệt**.

Một helper generic Java 8:

```java
static <A, B, E> Result<List<B>, E> traverse(
    List<A> input,
    Function<? super A, ? extends Result<B, E>> f
) {
    Objects.requireNonNull(input, "input");
    Objects.requireNonNull(f, "f");

    List<B> output = new ArrayList<>();

    for (A item : input) {
        Result<B, E> step =
            Objects.requireNonNull(
                f.apply(item),
                "traverse callback returned null"
            );

        if (!step.isOk()) {
            return Result.err(step.error());
        }
        output.add(step.value());
    }

    return Result.ok(Collections.unmodifiableList(
        new ArrayList<>(output)
    ));
}
```

Đoạn này dùng `Result` đã định nghĩa trong chương trình chính; các import `List`, `ArrayList`, `Objects`, `Collections`, `Function` cần đặt trong class đang dùng.

Ví dụ:

```java
Result<List<Integer>, OrderError> parsed =
    traverse(
        Arrays.asList("1", "2", "3"),
        ResultFlatMapPractice::parseQuantity
    );

// Ok([1, 2, 3])
```

Khi đầu vào là `["1", "N/A", "3"]`, kết quả là `Err(INVALID_QUANTITY)`. Callback cho phần tử `"3"` **không chạy**.

### Vì sao vòng lặp ở helper là hợp lý?

Vì helper đóng gói **một quy tắc lặp và ngừng khi lỗi**, trong khi caller diễn đạt ý định “traverse danh sách qua hàm có thể lỗi”. Một vòng `for` cục bộ, cập nhật một accumulator riêng, không làm sai tư duy FP khi **không chia sẻ trạng thái mutable** ra ngoài và giữ hợp đồng kết quả.

**Kết quả `List<B>` được bọc unmodifiable**, nhưng nếu `B` là object mutable, kết quả **không tự bất biến sâu**. Nếu đầu vào bị sửa đồng thời trong lúc duyệt, vẫn cần snapshot/đồng bộ riêng.

## 23. `sequence`: đổi `List<Result<T,E>>` thành `Result<List<T>,E>`

Một trường hợp tương tự:

```text
List<Result<Integer, OrderError>>
    -> Result<List<Integer>, OrderError>
```

Ta đã có nhiều Result; cần kết hợp chúng. Có thể viết:

```java
static <T, E> Result<List<T>, E> sequence(
    List<Result<T, E>> input
) {
    return traverse(input, result -> result);
}
```

Nếu:

```text
[Ok(1), Ok(2), Ok(3)]
```

thì:

```text
Ok([1, 2, 3])
```

Nếu:

```text
[Ok(1), Err(INVALID_QUANTITY), Ok(3)]
```

thì:

```text
Err(INVALID_QUANTITY)
```

Ở đây `sequence` là trường hợp riêng của `traverse` với **hàm đồng nhất trên Result**. Code gọn vì phần xử lý nhiều nhánh đã được đóng gói trong `traverse`.

### Một giới hạn quan trọng

Danh sách `List<Result<T,E>>` có thể đã được tạo **trước** khi gọi `sequence`. Nếu việc tạo từng phần tử có side effect, `sequence` **không thể ngăn các hiệu ứng đã xảy ra** trước đó. Short-circuit chỉ điều khiển việc duyệt và kết hợp **bên trong lời gọi hiện tại**.

## 24. Gộp hai kết quả bằng `map2`

Hai phép tính độc lập có thể được gộp khi đều thành công:

```text
Result<A,E> × Result<B,E>
    -> Result<C,E>
```

Một helper theo chiến lược **fail-fast**:

```java
static <A, B, C, E> Result<C, E> map2(
    Result<A, E> first,
    Result<B, E> second,
    BiFunction<? super A, ? super B, ? extends C> combine
) {
    Objects.requireNonNull(combine);
    return first.flatMap(a ->
        second.map(b -> combine.apply(a, b))
    );
}
```

Trong snippet, `BiFunction` cần import từ `java.util.function`.

Ví dụ:

```java
Result<Integer, String> quantity = Result.ok(3);
Result<Integer, String> unitPrice = Result.ok(1000);

Result<Integer, String> subtotal =
    map2(quantity, unitPrice, (q, p) -> q * p);

// Ok(3000)
```

Đây là cách kết hợp **giá trị đã có**, không tự tạo tác vụ bất đồng bộ.

### Cạm bẫy: hai đối số Java được đánh giá trước lời gọi

```java
map2(
    validateSku(rawSku),
    fetchPriceOverNetwork(rawSku),
    (sku, price) -> build(sku, price)
);
```

Đây chỉ là **pseudocode** cho thấy rủi ro. Java đánh giá đối số `validateSku(...)` và `fetchPriceOverNetwork(...)` **trước khi vào `map2`**. Vì vậy, dù validation trả `Err`, lời gọi mạng **có thể đã chạy**.

Nếu muốn thao tác thứ hai chỉ chạy sau khi bước một thành công, sử dụng:

```java
validateSku(rawSku)
    .flatMap(sku ->
        fetchPriceOverNetwork(sku)
            .map(price -> build(sku, price))
    );
```

Nhưng việc gọi mạng trong callback vẫn là **I/O có hiệu ứng**; khi đi production, nên quản lý transaction/timeout/retry ở một application service hoặc kiểu effect rõ ràng, không vì có `flatMap` mà tuyên bố toàn pipeline thuần.

## 25. Fail-fast và tích lũy lỗi là hai bài toán khác nhau

Giả sử một request có:

```text
SKU        = ""       -> INVALID_SKU
Quantity   = "zero"   -> INVALID_QUANTITY
Coupon     = "BAD"    -> INVALID_COUPON
```

Chuỗi `flatMap` bắt đầu bằng `normalizeSku` sẽ trả **chỉ `INVALID_SKU`**, vì hai phép kiểm tra sau chưa chạy.

Với một form nhập liệu, người dùng có thể muốn **thấy ba lỗi cùng lúc**. Khi các điều kiện **độc lập** và không cần đầu ra của nhau, dùng chiến lược *Validation* có khả năng tích lũy:

```text
Validation<T,E> =
    Valid(T)
  | Invalid(List<E>)
```

Một `map3` theo Applicative có thể kiểm tra ba field độc lập và **nối danh sách lỗi** khi có nhiều thất bại.

| Tiêu chí | `Result` + `flatMap` | Validation tích lũy |
| --- | --- | --- |
| Bước sau cần giá trị trước | Rất phù hợp | Thường không phải mục tiêu chính |
| Ngừng ngay lỗi đầu | Có | Không, với các nhánh độc lập |
| Thu nhiều lỗi độc lập | Không mặc định | Có |
| Quy tắc thứ tự | Lần lượt theo chuỗi | Có thể kiểm tra độc lập |
| Kiểu lỗi | Một `E` | Một hoặc nhiều `E` |
| Trường hợp dùng | Lookup, xử lý phụ thuộc, fail-fast | Kiểm tra form, import dữ liệu |

**Không lạm dụng Validation** để chạy `reserveStock` khi `findProduct` còn thất bại. Những phép tính **thật sự phụ thuộc dữ liệu** vẫn phải diễn đạt thứ tự.

### Coherence giữa Applicative và Monad

Nếu một kiểu `Validation` định nghĩa `ap` **tích lũy tất cả lỗi** nhưng `flatMap` **dừng ở lỗi đầu**, hai cách kết hợp có thể **không tương đương** trên những đầu vào cùng lỗi. Đừng tự tuyên bố chúng là cùng một instance Applicative–Monad tương thích. Có thể dùng **hai kiểu hoặc hai chính sách riêng** nếu nhu cầu khác nhau.

## 26. Ba luật Monad giải thích vì sao có thể refactor

Dù Java không có higher-kinded type native, `Result<T,E>` với `flatMap` và `ok` có thể mô phỏng hành vi Monad khi **giữ cùng kiểu lỗi `E`**.

### Left identity

\[
Ok(a).flatMap(f) \simeq f(a)
\]

Nâng `a` vào `Ok` rồi `flatMap(f)` phải cho cùng kết quả như gọi `f(a)` trực tiếp.

### Right identity

\[
m.flatMap(Result::ok) \simeq m
\]

Đưa giá trị trong `m` trở về `Ok` không đổi `m`.

### Associativity

\[
m.flatMap(f).flatMap(g)
\simeq
m.flatMap(x \to f(x).flatMap(g))
\]

Nhóm các bước theo trái hoặc phải không đổi thứ tự `f` rồi `g`, nên với callback **thuần, hợp lệ và cùng kiểu lỗi**, hai vế phải tương đương.

Trong Java:

```java
Function<Integer, Result<Integer, OrderError>> f =
    n -> n >= 0
        ? Result.ok(n + 1)
        : Result.err(OrderError.of(
            ErrorCode.INVALID_QUANTITY, "quantity"
        ));

Function<Integer, Result<Integer, OrderError>> g =
    n -> n % 2 == 0
        ? Result.ok(n / 2)
        : Result.err(OrderError.of(
            ErrorCode.INVALID_QUANTITY, "quantity"
        ));

Result<Integer, OrderError> m = Result.ok(3);

Result<Integer, OrderError> left =
    m.flatMap(f).flatMap(g);

Result<Integer, OrderError> right =
    m.flatMap(n -> f.apply(n).flatMap(g));

// left và right đều Ok(2).
```

**Luật không cho phép đảo `f` và `g`**. Nó chỉ cho phép đổi **cách nhóm** các phép nối mà không thay ngữ nghĩa.

## 27. Viết kiểm thử ba luật trên nhiều trạng thái

Có thể đặt hàm kiểm tra sau trong chính class `ResultFlatMapPractice`, nơi truy cập được các kiểu nested:

```java
static void checkMonadLaws() {
    Function<Integer, Result<Integer, OrderError>> f =
        n -> n >= 0
            ? Result.ok(n + 1)
            : Result.err(OrderError.of(
                ErrorCode.INVALID_QUANTITY, "quantity"
            ));

    Function<Integer, Result<Integer, OrderError>> g =
        n -> n % 2 == 0
            ? Result.ok(n / 2)
            : Result.err(OrderError.of(
                ErrorCode.INVALID_QUANTITY, "quantity"
            ));

    java.util.List<Result<Integer, OrderError>> cases =
        java.util.Arrays.asList(
        Result.<Integer, OrderError>ok(0),
        Result.<Integer, OrderError>ok(3),
        Result.<Integer, OrderError>err(
            OrderError.of(
                ErrorCode.INVALID_QUANTITY, "quantity"
            )
        )
    );

    for (Result<Integer, OrderError> m : cases) {
        check(
            m.flatMap(Result::ok).equals(m),
            "Monad right identity"
        );

        check(
            m.flatMap(f).flatMap(g)
                .equals(
                    m.flatMap(n -> f.apply(n).flatMap(g))
                ),
            "Monad associativity"
        );
    }

    for (int a : new int[] {-1, 0, 3, 4}) {
        check(
            Result.<Integer, OrderError>ok(a)
                .flatMap(f)
                .equals(f.apply(a)),
            "Monad left identity"
        );
    }
}
```

**Lưu ý Java 8:** dùng `List<Result<Integer,OrderError>>` thay vì mảng generic để tránh phép chuyển kiểu không được kiểm tra. Đoạn thử các luật này có thể đặt trong cùng class ví dụ chính, rồi gọi `checkMonadLaws()` từ `main` nếu muốn chạy thêm bộ kiểm tra.

### Kiểm thử luật không thay kiểm thử nghiệp vụ

Một implementation có thể thỏa ba luật Monad nhưng **mỗi phép tính `parseQuantity` vẫn sai** vì chấp nhận số âm. Phải kết hợp:

- Test luật `Result` cho **cơ chế kết hợp**.
- Test từng hàm (`normalizeSku`, `parseQuantity`, ...).
- Test toàn use case cho **thứ tự lỗi và kết quả báo giá**.
- Test integration cho **snapshot thật và I/O**.

## 28. Kiểm tra việc callback không chạy ở nhánh Err

Những luật đại số với callback thuần có thể **không bắt mọi lỗi vận hành** về số lần callback, vì gọi hai lần cùng hàm thuần có thể cho cùng giá trị.

Một test có thể dùng counter cục bộ:

```java
AtomicInteger count = new AtomicInteger(0);

Result<Integer, String> invalid =
    Result.err("STOP");

Result<Integer, String> output =
    invalid.flatMap(n -> {
        count.incrementAndGet();
        return Result.ok(n + 1);
    });

if (count.get() != 0) {
    throw new AssertionError(
        "flatMap invoked callback on Err"
    );
}
```

Ở đây `count` **chỉ dùng trong test** để kiểm tra hợp đồng short-circuit. Không đưa `AtomicInteger` vào domain function rồi tuyên bố chúng vẫn thuần.

Một biến thể khác kiểm tra `Ok`:

```java
Result.<Integer, String>ok(3)
    .flatMap(n -> {
        count.incrementAndGet();
        return Result.ok(n * 2);
    });
```

Sau lần này, trong một implementation trực tiếp như bài mẫu, counter tăng đúng một lần. **Đó là hợp đồng vận hành của kiểu minh họa**, không phải chỉ suy từ tên `flatMap` trong mọi thư viện lazy hoặc hiệu ứng bất đồng bộ khác.

## 29. Kiểu lỗi `E` phải thống nhất hoặc được chuyển đổi rõ

Một chuỗi có thể dùng các API mang **kiểu lỗi khác nhau**:

```text
parseInput : String -> Result<Integer, ParseError>
loadUser   : Integer -> Result<User, DatabaseError>
```

Với `Result<T,E>` của bài, `flatMap` giữ nguyên cùng `E`, nên không nối hai hàm trên trực tiếp nếu không chuyển đổi.

Một thiết kế là chuyển hai lỗi sang kiểu ứng dụng chung:

```text
ParseError     -> ApplicationError
DatabaseError  -> ApplicationError
```

Sau đó:

```java
Result<Integer, ApplicationError> parsed =
    parseInput(raw).mapError(
        parseError -> ApplicationError.fromParse(parseError)
    );
```

và callback tiếp theo trả `Result<User, ApplicationError>`:

```java
Result<User, ApplicationError> user =
    parsed.flatMap(id ->
        loadUser(id).mapError(
            dbError -> ApplicationError.fromDb(dbError)
        )
    );
```

`ParseError`, `DatabaseError`, `ApplicationError`, `User`, `parseInput` và `loadUser` trong snippet là những thành phần minh họa, không có trong ví dụ Java 8 đầy đủ.

**Không “sửa lỗi generic” bằng cast `Result<?, ?>` hay dùng `Object` cho mọi error**. Kiểu lỗi chung nên có các nhánh/mã rõ, giữ đủ thông tin mà tầng trên cần. Một lỗi hạ tầng vẫn cần `cause`/correlation ID hoặc cách báo cáo được thiết kế phù hợp.

## 30. Khi lồng lambda quá sâu: dùng value object trung gian

Đối với chuỗi ngắn, lambda lồng là hợp lý. Với nhiều bước, thử gom những giá trị đã được xác thực:

```java
final class ValidatedOrder {
    final Product product;
    final int quantity;

    ValidatedOrder(Product product, int quantity) {
        this.product = product;
        this.quantity = quantity;
    }
}
```

Một helper cho hai bước:

```java
static Result<ValidatedOrder, OrderError> validateOrder(
    CatalogSnapshot catalog,
    String sku,
    int quantity
) {
    return catalog.findProduct(sku)
        .flatMap(product ->
            ensureStock(product, quantity)
                .map(valid ->
                    new ValidatedOrder(valid, quantity)
                )
        );
}
```

Sau đó:

```java
Result<Quote, OrderError> result =
    normalizeSku(request.rawSku)
        .flatMap(sku ->
            parseQuantity(request.quantityText)
                .flatMap(qty ->
                    validateOrder(catalog, sku, qty)
                )
        )
        .flatMap(order ->
            parseCoupon(request.couponText)
                .flatMap(bps ->
                    calculateQuote(
                        order.product,
                        order.quantity,
                        bps
                    )
                )
        );
```

Cách này làm **chữ ký hàm mô tả dữ liệu đã được chứng thực**. Nếu `ValidatedOrder` có invariant nghiêm ngặt, nên tránh cho caller bên ngoài tạo trực tiếp object không hợp lệ; ví dụ này chỉ là helper nội bộ.

### Lúc nào nên giữ `if/else` thay vì ép `flatMap`?

Khi một luồng xử lý có nhiều side effect, bù trừ giao dịch, xử lý lỗi phức tạp hoặc các bước bất đồng bộ cần cancel/retry, một **application service mệnh lệnh rõ ràng** có thể dễ đọc hơn nesting lambda sâu. Đặt các quy tắc thành hàm thuần vẫn giúp test tốt mà không bắt buộc dùng cú pháp hàm ở mọi tầng.

## 31. Phòng thực hành: tự xây lại chuỗi từng chặng

Có thể tạm che chương trình đầy đủ ở mục 13 và thực hành theo các chặng. Tại mỗi chặng, viết **chữ ký hàm, ca lỗi và test** trước khi nối vào pipeline.

| Chặng | Nhiệm vụ | Điều kiện hoàn thành |
| --- | --- | --- |
| A | Cài `Result.ok`, `Result.err`, `map` | `Err.map(f)` không chạy `f` |
| B | Cài `flatMap` | `Ok(2).flatMap(f)` bằng `f(2)` |
| C | Cài `parseQuantity` | `"0"`, `"abc"`, `"1001"` trả lỗi |
| D | Cài `CatalogSnapshot.findProduct` | SKU không có trả `UNKNOWN_PRODUCT` |
| E | Cài `quote` | Đúng tổng và lỗi đầu tiên |
| F | Thêm `parseCoupon` | Mã sai được trả `INVALID_COUPON` |
| G | Thêm kiểm tra overflow | `Long.MAX_VALUE × 2` bị từ chối |
| H | Thêm `mapError`/`fold` | Chuyển lỗi và xử lý hai nhánh |
| I | Viết `traverse` | Dừng ở phần tử lỗi đầu |
| J | Kiểm tra ba luật Monad | Left/right identity, associativity |

### Chặng A: kiểm tra trạng thái và tính bất biến

```text
Ok(5).isOk()          = true
Err(e).isOk()         = false
Ok(5).map(x -> x + 1) = Ok(6)
Err(e).map(x -> x + 1)= Err(e)
```

Với kiểu của bài, `Result.ok(null)` và `Result.err(null)` đều **bị từ chối**. Chính sách ấy ngăn trạng thái mập mờ, nhưng cũng đòi callback không trả `null`.

### Chặng B: thử một hàm có thể lỗi

```java
static Result<Integer, OrderError> plusOneIfPositive(int n) {
    return n > 0
        ? Result.ok(n + 1)
        : Result.err(OrderError.of(
            ErrorCode.INVALID_QUANTITY, "quantity"
        ));
}
```

Với `Ok(3)`, `flatMap(plusOneIfPositive)` cho `Ok(4)`; với `Err` nguồn, callback không chạy. Khi hiểu điều đó, việc nối 6 bước của báo giá chỉ là áp dụng cùng một quy tắc nhiều lần.

### Chặng C: ma trận đầu vào cần thử

```text
SKU       = null, "", "  book-1 "
Quantity  = null, "", "-3", "0", "3", "1001", "abc"
Coupon    = null, "", "WELCOME10", "BAD"
```

Hãy tự ghi **stage đầu tiên dừng** và **mã lỗi kỳ vọng**, so kết quả với chương trình hoàn chỉnh. Đổi thứ tự stage có thể đổi mã lỗi đầu tiên, dù từng validation vẫn đúng.

## 32. Bài tập thực hành và lời giải mẫu

### Bài 1. Phân biệt `map` và `flatMap`

Có `parse: String -> Result<Integer,E>` và `r: Result<String,E>`. Dùng thao tác nào để được `Result<Integer,E>`?

**Đáp án:** `r.flatMap(parse)`. `r.map(parse)` tạo `Result<Result<Integer,E>,E>`.

### Bài 2. Dự đoán giá trị khi gặp lỗi sớm

```java
Result.<Integer, String>err("STOP")
    .map(n -> n * 2)
    .flatMap(n -> Result.ok(n + 1));
```

**Đáp án:** `Err("STOP")`, không callback nào chạy.

### Bài 3. Dự đoán chuỗi thành công

```java
Result.<Integer, String>ok(3)
    .map(n -> n * 2)
    .flatMap(n -> Result.ok(n + 1));
```

**Đáp án:** `Ok(7)`.

### Bài 4. Vì sao `Optional.empty()` không đủ?

Một parser phải phân biệt chuỗi rỗng, số âm và số vượt miền.

**Đáp án:** `Optional.empty()` không giữ lý do. `Result<Integer,ParseError>` có thể chứa `EMPTY`, `NON_POSITIVE`, `OUT_OF_RANGE`.

### Bài 5. Viết parser số nguyên dương

**Đáp án mẫu:**

```java
static Result<Integer, String> positiveInt(String raw) {
    if (raw == null) return Result.err("MISSING");
    try {
        int n = Integer.parseInt(raw.trim());
        return n > 0
            ? Result.ok(n)
            : Result.err("NON_POSITIVE");
    } catch (NumberFormatException ex) {
        return Result.err("INVALID_NUMBER");
    }
}
```

Đây là đoạn minh họa trong phạm vi có kiểu `Result` của bài.

### Bài 6. Mapper trả `null` thì sao?

`Result.ok("A").map(x -> null)` hoạt động thế nào?

**Đáp án:** `Result.ok(null)` vi phạm hợp đồng của kiểu nên ném `NullPointerException`; không tự trở thành `Err`.

### Bài 7. Callback `flatMap` trả `null` thì sao?

**Đáp án:** `NullPointerException`, vì callback bắt buộc trả một `Result` khác `null`. Trả `Result.err(...)` cho thất bại dự kiến.

### Bài 8. Số lượng `"1001"`

Giới hạn tối đa trong bài là `1000`; stage nào dừng?

**Đáp án:** `parseQuantity` trả `INVALID_QUANTITY`, trước cả tra cứu tồn kho.

### Bài 9. SKU không có, coupon cũng sai

```text
sku = "MISSING"
quantity = "3"
coupon = "BAD"
```

**Đáp án:** `UNKNOWN_PRODUCT`. `findProduct` thất bại trước `parseCoupon`, và callback sau không chạy.

### Bài 10. Tồn kho không đủ

`available=5`, yêu cầu đặt `6`.

**Đáp án:** `ensureStock` trả `INSUFFICIENT_STOCK`; không tính quote.

### Bài 11. Tính giảm giá

Đơn giá `2000` cent, quantity `4`, giảm `10%`.

**Đáp án:** `subtotal=8000`, `discount=800`, `total=7200` cent.

### Bài 12. Kiểm tra overflow

Giá `Long.MAX_VALUE`, số lượng `2`.

**Đáp án:** `Math.multiplyExact` ném `ArithmeticException`, được `calculateQuote` chuyển thành `Err(AMOUNT_OVERFLOW)`.

### Bài 13. `mapError` có chạy với Ok không?

**Đáp án:** Không. `Ok(3).mapError(f)` vẫn là `Ok(3)`; `f` chỉ chạy với lỗi.

### Bài 14. Dùng `fold` đổi Result thành chuỗi

**Đáp án:**

```java
String message = result.fold(
    n -> "VALUE=" + n,
    err -> "ERROR=" + err
);
```

`fold` khiến caller phải cung cấp hai nhánh.

### Bài 15. Vì sao Result không tự rollback email?

**Đáp án:** Một side effect đã xảy ra trước Err không được hoàn tác bằng `flatMap`. Cần transaction/compensation/idempotency theo nghiệp vụ.

### Bài 16. Vì sao không bắt `Throwable` để trả một Err chung?

**Đáp án:** Có thể che lỗi nghiêm trọng, mất cause và đánh đồng bug với lỗi dữ liệu dự kiến. Chỉ chuyển các failure được định nghĩa rõ.

### Bài 17. Kết quả của `sequence`

```text
[Ok(1), Err("STOP"), Ok(3)]
```

**Đáp án:** `Err("STOP")`, không phải `Ok([1,3])`.

### Bài 18. `traverse` có chạy phần tử sau lỗi không?

Với `["1","bad","3"]` và parser ném/đổi sai định dạng thành Err tại `"bad"`.

**Đáp án:** Trong helper mục 22, phần tử `"3"` **không** được gọi mapper, vì vòng lặp trả ngay Err đầu.

### Bài 19. Vì sao `map2(first(), second())` có thể chạy cả hai?

**Đáp án:** Java đánh giá đối số trước khi gọi phương thức. Nếu việc tính `second()` có side effect, nó có thể đã chạy dù kết quả `first()` là Err. Dùng `first().flatMap(a -> second().map(...))` khi cần thực sự trì hoãn bước hai.

### Bài 20. Khi nào chọn Validation?

Một form có ba field độc lập và người dùng muốn thấy **cả ba lỗi**.

**Đáp án:** Dùng Validation/Applicative tích lũy lỗi độc lập; chuỗi Result/flatMap chỉ dừng ở lỗi đầu.

### Bài 21. Monad associativity có cho đảo thứ tự không?

**Đáp án:** Không. `m.flatMap(f).flatMap(g)` có thể đổi cách nhóm thành `m.flatMap(x -> f(x).flatMap(g))` với callback thuần và đúng kiểu; không được tự đảo `g` chạy trước `f`.

### Bài 22. Cùng request nhưng snapshot khác nhau

Hai báo giá với cùng `OrderRequest` và hai `CatalogSnapshot` khác nhau có total khác. Điều ấy chứng minh `quote` có side effect không?

**Đáp án:** Không. Snapshot là **một phần đầu vào**, nên hai lời gọi không thật sự nhận cùng input.

### Bài 23. Bọc lỗi DB thành `UNKNOWN_PRODUCT` có đúng không?

**Đáp án:** Sai nếu DB timeout hoặc mất kết nối, vì hạ tầng thất bại không có nghĩa SKU không tồn tại. Phải phân biệt lỗi hạ tầng và giữ đủ context/cause ở boundary.

### Bài 24. Có bắt buộc dùng Result thay Optional không?

**Đáp án:** Không. `Optional` đủ khi absence không cần lý do. Dùng Result nếu caller cần **xác định loại thất bại** để xử lý khác nhau.

### Bài 25. Lambda lồng quá sâu

Nên làm gì khi có 15 bước `flatMap` lồng nhau?

**Đáp án:** Tách helper có tên và value object trung gian, giữ phần tính thuần test được, điều phối I/O theo service rõ ràng. Không ép mọi workflow thành một expression.

### Bài 26. Mã lỗi đầu tiên của một input hỏng ba field

```text
sku = ""
quantity = "abc"
coupon = "BAD"
```

**Đáp án:** `INVALID_SKU`, vì bước chuẩn hóa SKU dừng trước các bước còn lại.

## 33. Các lỗi thiết kế và cách sửa

| Sai lầm | Hệ quả | Cách sửa |
| --- | --- | --- |
| Dùng `map` với hàm trả Result | Lồng `Result<Result<...>>` | `flatMap` |
| Dùng `flatMap` với hàm trả `U` | Sai kiểu | `map` |
| Callback trả `null` | Vi phạm hợp đồng của Result | Trả `Ok`/`Err` hợp lệ |
| Gọi `value()` trên Err | `IllegalStateException` | `map`, `flatMap`, `fold` |
| Bắt mọi `Throwable` thành Err | Che lỗi quan trọng | Xử lý loại lỗi dự kiến |
| Chỉ dùng `"bad"` làm thông tin lỗi | Không biết field/code | Error type có cấu trúc |
| Không kiểm tra tràn số | Kết quả sai âm thầm | `Math.multiplyExact` hoặc chính sách số phù hợp |
| Gọi DB trong flatMap rồi gọi “pure” | Hiệu ứng ẩn | Tách boundary/snapshot |
| Đánh đồng DB timeout với SKU không có | Sai phản hồi | Lỗi hệ thống và nghiệp vụ riêng |
| `map2` nhận hai biểu thức gọi I/O | Cả hai có thể đã chạy | Điều phối lazy/effectful có chủ đích |
| Cho rằng flatMap thu mọi lỗi | Chỉ có lỗi đầu | Validation |
| Retry một lệnh ghi tùy tiện | Có thể lặp hiệu ứng | Idempotency/transaction |
| Input có object mutable bị sửa | Mất tính xác định | Bất biến/snapshot |
| Cache lookup dữ liệu sống không giới hạn | Dữ liệu cũ, tốn bộ nhớ | Freshness và eviction |
| Test mỗi nhánh thành công | Bỏ sót short-circuit | Ma trận lỗi và trường hợp biên |

## 34. Ma trận kiểm thử chấp nhận

Với catalog trong chương trình Java 8:

| ID | SKU | Số lượng | Coupon | Kết quả |
| --- | --- | --- | --- | --- |
| T01 | `" book-1 "` | `"3"` | `"WELCOME10"` | `Ok(total=2700)` |
| T02 | `"BOOK-1"` | `"2"` | `""` | `Ok(total=2000)` |
| T03 | `null` | `"3"` | `""` | `Err(INVALID_SKU)` |
| T04 | `" "` | `"3"` | `""` | `Err(INVALID_SKU)` |
| T05 | `"BOOK-1"` | `null` | `""` | `Err(INVALID_QUANTITY)` |
| T06 | `"BOOK-1"` | `"0"` | `""` | `Err(INVALID_QUANTITY)` |
| T07 | `"BOOK-1"` | `"-1"` | `""` | `Err(INVALID_QUANTITY)` |
| T08 | `"BOOK-1"` | `"abc"` | `""` | `Err(INVALID_QUANTITY)` |
| T09 | `"BOOK-1"` | `"1001"` | `""` | `Err(INVALID_QUANTITY)` |
| T10 | `"MISSING"` | `"3"` | `""` | `Err(UNKNOWN_PRODUCT)` |
| T11 | `"BOOK-1"` | `"6"` | `""` | `Err(INSUFFICIENT_STOCK)` |
| T12 | `"BOOK-1"` | `"3"` | `"BAD"` | `Err(INVALID_COUPON)` |
| T13 | `"LUX"` | `"2"` | `""` | `Err(AMOUNT_OVERFLOW)` |
| T14 | `" "` | `"abc"` | `"BAD"` | `Err(INVALID_SKU)` |
| T15 | `"BOOK-1"` | `"1"` | `null` | `Ok(total=1000)` |

T14 kiểm tra **error precedence**. T13 kiểm tra overflow thay vì để `long` tràn âm thầm. Ngoài từng case, kiểm tra invariant cho **kết quả Ok**:

```text
subtotal >= 0
discount >= 0
discount <= subtotal
total = subtotal - discount
total >= 0
```

Chương trình minh họa **chỉ bảo đảm invariant khi trả Ok**; phép toán có thể trả Err khi một bước tính không biểu diễn được.

## 35. Mở rộng: khi nào Result chưa đủ?

| Yêu cầu | Hướng xử lý thường phù hợp |
| --- | --- |
| Có/không có dữ liệu, không cần lý do | `Optional<T>` |
| Thành công hoặc thất bại có mã lỗi | `Result<T,E>` |
| Bước tiếp theo cần đầu ra trước | `flatMap` |
| Biến đổi `T -> U` không dự kiến lỗi | `map` |
| Thu tất cả lỗi của các field độc lập | Validation/Applicative |
| Nối nhiều Result trong danh sách | `traverse`/`sequence` |
| Gọi DB, mạng, đồng hồ | Adapter/application service hoặc effect abstraction |
| Thao tác bất đồng bộ | `CompletableFuture`/thư viện async thích hợp |
| Cập nhật tồn kho an toàn | Transaction/conditional update/version |
| Workflow phức tạp nhiều side effect | Service rõ ràng, có thể dùng cú pháp mệnh lệnh |

Điểm quan trọng không phải “càng nhiều lambda càng mang phong cách hàm”. Mục tiêu là **dữ liệu và trạng thái lỗi được mô hình hóa minh bạch; tác dụng phụ có người sở hữu; phép biến đổi thuần dễ test và hợp thành**.

## 36. Checklist nộp bài

1. Đã cài đúng hai nhánh `Ok` và `Err`?
2. Đã quyết định chính sách đối với `null`?
3. `map` chỉ chạy callback khi Ok?
4. `flatMap` làm phẳng Result và giữ nguyên Err?
5. `mapError` chỉ biến đổi nhánh lỗi?
6. `fold` xử lý cả hai nhánh?
7. Các stage có chữ ký rõ input/output/error?
8. Validation có tên theo nghiệp vụ?
9. Lỗi có mã và trường liên quan?
10. Thứ tự phụ thuộc có đúng không?
11. Sau Err, các callback còn lại không chạy?
12. Có test khác biệt `map` và `flatMap`?
13. Có kiểm tra null, trống, số âm, sai định dạng?
14. Có kiểm tra SKU không tồn tại?
15. Có kiểm tra thiếu hàng trong snapshot?
16. Có kiểm tra mã giảm giá thiếu/hợp lệ/sai?
17. Có kiểm tra overflow?
18. Có nêu giới hạn làm tròn và miền tiền?
19. Có kiểm tra lỗi đầu tiên theo thứ tự stage?
20. Có dùng Validation khi cần nhiều lỗi độc lập?
21. Có kiểm tra ba luật Monad?
22. Có test short-circuit và số lần callback?
23. Có phân biệt bug, lỗi miền và lỗi I/O?
24. Có tránh bắt mọi exception thành một mã chung?
25. Catalog snapshot có bất biến theo hợp đồng?
26. Có nhớ rằng snapshot không bảo đảm giao dịch?
27. Có idempotency/transaction nếu có bước ghi?
28. `sequence` có nhận thức rõ các Result đã được tạo trước?
29. Có tách helper hoặc value object để tránh lambda lồng sâu?
30. Sau refactor, output và error precedence còn như cũ?

## 37. Tổng kết: dùng đúng phép nối cho đúng loại công việc

```text
T -> U:
    map
    biến đổi giá trị trong Ok

T -> Result<U,E>:
    flatMap
    nối phép tính có thể lỗi và dừng sớm khi Err

E -> F:
    mapError
    đổi kiểu/biểu diễn lỗi

Result<T,E> -> R:
    fold
    xử lý hai nhánh tại boundary
```

**Kết luận:** `Result` biến thất bại dự kiến thành **dữ liệu có kiểu**; `flatMap` nối các phép tính phụ thuộc mà không làm lồng Result hoặc bỏ mất lỗi. Nhờ các luật Monad, ta có cơ sở suy luận về **cách nhóm phép nối** khi callback thuần và hợp lệ. Nhưng `flatMap` không tự bắt exception, không tự gom tất cả lỗi độc lập và không tự rollback I/O. Một thiết kế Java tốt thường giữ **công thức và validation** trong lõi dễ kiểm thử, dùng `Result` cho những nhánh lỗi được mô hình hóa và để **service/adapter** quản lý những hiệu ứng thật như database, concurrency, retry và transaction. Đó là cách áp dụng lập trình hàm thiết thực: **kiểu rõ ràng, lỗi rõ ràng, thứ tự phụ thuộc rõ ràng và tác dụng phụ được kiểm soát**.
