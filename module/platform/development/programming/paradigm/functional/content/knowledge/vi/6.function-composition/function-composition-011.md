# Hợp thành có thể thất bại và nhu cầu nối kết quả trong một ngữ cảnh

Ở những ví dụ đơn giản, hợp thành hàm là nối đầu ra của một hàm vào đầu vào của hàm kế tiếp:

\[
f:A\rightarrow B,\qquad g:B\rightarrow C
\]

Ta nhận được phép hợp thành:

\[
g\circ f:A\rightarrow C,\qquad (g\circ f)(x)=g(f(x))
\]

Trong Java 17, có thể viết `f.andThen(g)` hoặc `g.compose(f)`. Nhưng chương trình thực tế không chỉ có những phép biến đổi luôn thành công. Một chuỗi thành số có thể bị sai định dạng; một SKU hợp lệ có thể không tồn tại trong catalog; nhân đơn giá với số lượng có thể tràn `long`; hoặc một thao tác HTTP có thể lỗi.

Khi ấy, câu hỏi là: **Bước tiếp theo phải làm gì nếu bước trước không tạo ra một giá trị bình thường?**

Nếu bước đầu trả `Result<B>` thay vì `B`, hàm sau chỉ biết xử lý `B` sẽ không nhận được đầu vào đúng kiểu. Ta cần một cách **nối các phép tính nằm trong cùng một ngữ cảnh** (*context*): thành công hoặc thất bại, có hoặc không có dữ liệu, hay đang chờ một kết quả bất đồng bộ. Cách nối ấy thường được gọi là **`flatMap`**, **`bind`** hoặc **Kleisli composition** tùy ngôn ngữ và kiểu dữ liệu.

Bài thuộc chương **Hợp thành hàm** của module **`FUNCTIONAL_PROGRAMMING`**, hướng tới tư duy hàm thuần, dữ liệu bất biến, hàm bậc cao, đệ quy, lazy evaluation, tác dụng phụ và các ý tưởng Functor/Monad trong thiết kế phần mềm. Chúng ta sẽ đi từ vấn đề kiểu dữ liệu, qua một `Result` tự định nghĩa bằng Java 17, đến các ví dụ kiểm thử, luật hợp thành và những đánh đổi thực tế.

> **Phạm vi:** Java 17 không có kiểu `Result<T,E>` chuẩn trong JDK. Ví dụ của bài định nghĩa một `Result<T>` có kiểu lỗi miền `Problem` cố định để làm rõ nguyên lý. Đây là công cụ học tập, không phải yêu cầu mọi dự án phải tự viết một thư viện monad.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt phép hợp thành thông thường `A → B → C` với phép hợp thành có thể thất bại `A → Result<B> → Result<C>`.
- Giải thích vì sao `Function.andThen` không tự mở `Result<B>` để cung cấp `B` cho hàm tiếp theo.
- Sử dụng `map` khi bước tiếp theo là phép biến đổi giá trị `B → C`, và `flatMap` khi bước tiếp theo đã trả `Result<C>`.
- Giải thích tại sao `flatMap` cần **giữ lỗi cũ**, **không gọi bước sau trên nhánh thất bại** và **không tạo lớp `Result<Result<T>>` không cần thiết**.
- Thiết kế lỗi miền có mã và thông điệp đủ để người gọi phân biệt sai dữ liệu, thiếu dữ liệu và overflow.
- Viết một `Result<T>` dựa trên `sealed interface`, `record` và `fold` trong Java 17; không lạm dụng `null` hoặc exception catch-all.
- Tạo một hàm hợp thành hai bước có thể thất bại, rồi áp dụng cho pipeline nhiều bước.
- So sánh `Optional.flatMap`, `Result.flatMap`, `CompletableFuture.thenCompose` và chiến lược tích lũy lỗi của `Validation`.
- Phát biểu các luật identity/associativity của `flatMap` trong miền callback thuần và có hợp đồng rõ.
- Phân loại tác dụng phụ của việc đọc file/database, gửi email, ghi log và retry so với lỗi được trả như dữ liệu.
- Viết JUnit 5 unit test cho đường thành công, fail-fast, bảo toàn lỗi, dữ liệu bất biến, giá trị biên và tràn số.
- Đánh giá khi nào một chuỗi `flatMap` rõ ràng, khi nào cần một vòng điều phối hoặc kiểu kết quả nghiệp vụ có tên.

## 2. Từ chuỗi không lỗi tới chuỗi có thể thất bại

### 2.1. Hợp thành thông thường

Giả sử:

```java
import java.util.function.Function;

Function<String, String> strip = String::strip;
Function<String, Integer> length = String::length;

Function<String, Integer> pipeline =
        strip.andThen(length);

System.out.println(
        pipeline.apply("  BOOK  ")
); // 4
```

Mỗi bước ở đây trả một giá trị trực tiếp:

```text
String --strip--> String --length--> Integer
```

### 2.2. Khi bước trước trả kết quả có ngữ cảnh

Bây giờ ta muốn chuyển chuỗi thành số nguyên dương. Chuỗi `"15"` hợp lệ, nhưng `"abc"` hoặc `"-2"` không hợp lệ.

Một hợp đồng mới:

```text
parsePositive:
    String → Result<Integer>
```

Một phép tính tiếp:

```text
calculateFee:
    Integer → Result<Long>
```

Ta **không thể** nối hai hàm này trực tiếp bằng cách giả định kiểu như:

```java
// Không biên dịch nếu calculateFee nhận Integer, còn
// parsePositive lại trả Result<Integer>.
// parsePositive.andThen(calculateFee);
```

Bởi:

```text
parsePositive trả Result<Integer>
calculateFee đòi Integer
                         ▲
                 Sai ranh giới kiểu.
```

Một lời gọi như:

```java
Function<String, Result<Integer>> parsePositive;
Function<Integer, Result<Long>> calculateFee;
```

cần một phép nối biết **xử lý cả hai nhánh của Result**.

### 2.3. Ba quyết định cần làm khi có thất bại

1. Nếu bước trước thành công với `value`, có gọi bước sau trên `value` không?
2. Nếu bước trước thất bại với `problem`, có **giữ đúng problem đó** và dừng không?
3. Nếu bước sau cũng có thể thất bại, có **tránh một tầng bọc thừa** hay không?

Trực giác:

```text
Result<Integer>
    ├── Ok(15)   ── calculateFee(15) ──► Result<Long>
    └── Err(...) ── không gọi bước sau ──► Err(...)
```

Bước kế tiếp không được chạy trên một `Err` như thể đó là một số nguyên.

## 3. Sơ đồ ngữ cảnh thành công/thất bại

```mermaid
flowchart TD
    A["Raw input"] --> B["parse: A → Result<B>"]
    B --> C{"Kết quả?"}
    C -->|"Ok(value)"| D["Gọi next(value): B → Result<C>"]
    C -->|"Err(problem)"| E["Giữ nguyên Err(problem)"]
    D --> F{"Next thành công?"}
    F -->|"Ok(result)"| G["Ok(result)"]
    F -->|"Err(problem2)"| H["Err(problem2)"]
```

Mũi tên từ `Err` không đi qua hàm `next`. Đây là một dạng **fail-fast sequencing**: dừng phép nối tại lỗi đầu tiên của đường xử lý thực tế.

Không phải chương trình ngừng chạy hoàn toàn hoặc bị crash; một `Err` vẫn là **một giá trị được trả về**. Application shell nhận giá trị đó và quyết định hiển thị, ghi metric hoặc trả HTTP response.

## 4. Ngữ cảnh là gì trong trường hợp này?

Ở đây, **ngữ cảnh** là một kiểu cấu trúc bổ sung ý nghĩa quanh giá trị:

| Ngữ cảnh | Ví dụ | Ý nghĩa chính |
| --- | --- | --- |
| Có hoặc không | `Optional<T>` | Có thể vắng giá trị |
| Thành công/thất bại | `Result<T>` | Có giá trị hoặc có vấn đề được mô hình hóa |
| Thành công/thất bại với hai tham số kiểu | `Either<E,T>` | Nhánh trái thường là lỗi, nhánh phải thường là giá trị |
| Chờ kết quả | `CompletableFuture<T>` | Kết quả có thể hoàn tất sau này hoặc thất bại |
| Nhiều giá trị | `List<T>` / `Stream<T>` | Có nhiều phần tử để biến đổi/kết hợp |
| Tích lũy thông báo | `Writer<T,Log>` (khái niệm) | Giá trị đi kèm dữ liệu tích lũy |
| State transition | `State<S,A>` (khái niệm) | Phép tính phụ thuộc/trả lại state |

Những kiểu này **không có cùng ngữ nghĩa**, dù đều có thể sở hữu một thao tác gần giống `map` hoặc `flatMap`.

Điều cần suy nghĩ là: **ngữ cảnh mang thông tin gì, và phép nối phải giữ hoặc xử lý thông tin đó ra sao?**

Với `Result<T>`, ngữ cảnh chứa **đường lỗi có thể giải thích**. Với `Optional<T>`, ngữ cảnh chỉ chứa **có/không**, không đủ để phân biệt SKU thiếu với database timeout.

## 5. `map`: biến đổi giá trị bên trong ngữ cảnh

Nếu ta có:

\[
Result<A>
\]

và một hàm **trả giá trị trực tiếp**:

\[
f:A\rightarrow B
\]

thì `map` có kiểu:

\[
map:Result<A>\times(A\rightarrow B)\rightarrow Result<B>
\]

Ví dụ:

```text
Ok(12).map(n → n × 2) = Ok(24)

Err(INVALID_INPUT).map(n → n × 2)
    = Err(INVALID_INPUT)
```

Khi đang ở `Err`, mapper **không được gọi**. Giá trị lỗi được giữ để bên ngoài biết tại sao chuỗi xử lý dừng.

### 5.1. `map` không phải bắt mọi exception

Trong thiết kế của bài, nếu một mapper `A → B` tự ném `NullPointerException` do bug hoặc gọi I/O và thất bại, `map` **không mặc nhiên bắt lỗi đó để tạo một `Err`**. Có hai lý do:

- Việc bắt mọi exception có thể che lỗi lập trình thành lỗi người dùng không thể sửa.
- Chuyển exception thành lỗi miền đòi một chính sách cụ thể: bắt loại nào, gán mã nào, có retry không, có bảo toàn nguyên nhân không?

**Lỗi được mô hình hóa** và **exception phát sinh ngoài hợp đồng** là hai tầng cần phân biệt. Chuyển đổi có chủ đích thường diễn ra tại **adapter hoặc ranh giới của bước có khả năng lỗi**.

## 6. `flatMap`: nối một bước cũng có thể thất bại

Giả sử bước tiếp theo không trả `B`, mà trả `Result<B>`:

\[
g:A\rightarrow Result<B>
\]

Ta muốn:

\[
flatMap:Result<A>\times(A\rightarrow Result<B>)\rightarrow Result<B>
\]

Đây chính là mấu chốt của bài.

Ví dụ:

```text
Ok(12).flatMap(n → Ok(n × 2))
    = Ok(24)

Ok(12).flatMap(n → Err(REJECTED))
    = Err(REJECTED)

Err(INVALID_INPUT).flatMap(g)
    = Err(INVALID_INPUT)
    // g không được gọi.
```

### 6.1. Vì sao dùng `map` sẽ tạo một tầng thừa?

Nếu `g` trả `Result<B>`:

```text
Ok(A).map(g) → Result<Result<B>>
```

Ngược lại:

```text
Ok(A).flatMap(g) → Result<B>
```

Trường hợp `Err` cũng cần giữ kiểu kết quả tương ứng thay vì bắt caller tự kiểm tra nhiều lớp.

### 6.2. Quy tắc chọn nhanh

| Hàm truyền vào | Dùng | Kiểu đầu ra |
| --- | --- | --- |
| `A → B` | `result.map(f)` | `Result<B>` |
| `A → Result<B>` | `result.flatMap(g)` | `Result<B>` |
| `A → Optional<B>` trên `Optional<A>` | `optional.flatMap(g)` | `Optional<B>` |
| `A → CompletableFuture<B>` trên future | `future.thenCompose(g)` | `CompletableFuture<B>` |

**Không chọn `flatMap` chỉ vì nó “functional hơn” `map`.** Chọn theo **kiểu đầu ra của callback** và **ý nghĩa ngữ cảnh**.

## 7. Từ `flatMap` tới Kleisli composition

Một hàm có kiểu:

\[
f:A\rightarrow Result<B>
\]

và hàm khác:

\[
g:B\rightarrow Result<C>
\]

được gọi là **các bước sinh kết quả trong ngữ cảnh**. Để biến chúng thành một hàm:

\[
h:A\rightarrow Result<C>
\]

ta định nghĩa:

\[
h(x)=f(x).flatMap(g)
\]

Đó là một ví dụ của **Kleisli composition**.

Viết bằng pseudocode:

```text
thenResult(f, g) =
    input -> f(input).flatMap(g)
```

Đọc thuận chiều dữ liệu:

```text
A
  -- f --> Result<B>
             ├─ Ok(b)  -- g --> Result<C>
             └─ Err(e) --------> Err(e)
```

### 7.1. Tại sao chỉ `Function.andThen` là chưa đủ?

`Function.andThen` hiểu hợp đồng:

```text
Function<A,B> andThen Function<B,C>
    → Function<A,C>
```

Với `f:A → Result<B>`, nó sẽ chờ một hàm **nhận Result<B>**:

```text
Function<A,Result<B>>
andThen Function<Result<B>, X>
    → Function<A,X>
```

Trong khi `g` chỉ nhận `B`, không nhận `Result<B>`. Hàm hợp thành dành riêng cho Result phải biết **cách mở nhánh thành công và giữ nhánh lỗi**.

Đó là lý do sự xuất hiện của **Functor/Monad** trong lý thuyết lập trình hàm không đơn thuần là đặt tên cho một toán tử `andThen` khác, mà liên quan **hợp đồng nối phép tính có ngữ cảnh**.

## 8. Tình huống nghiệp vụ: biến dòng đặt hàng thành hóa đơn

Ta xây một pipeline xử lý một dòng hàng từ request:

```text
RawOrderLine(skuText, quantityText)
    ↓ normalize
NormalizedLine
    ↓ parse
RequestedLine
    ↓ lookup price from immutable PriceTable
PricedLine
    ↓ calculate exact amount
LineAmount
    ↓ render
ReceiptRow
```

Các bước **có thể thất bại**:

- Thiếu trường input.
- SKU rỗng hoặc không đúng cú pháp.
- Số lượng không phải số nguyên dương.
- SKU không có trong bảng giá.
- `quantity × unitPriceVnd` vượt giới hạn `long`.

Bước render chỉ tạo giá trị và không tự lỗi theo hợp đồng đã kiểm tra.

### 8.1. Đầu vào và đầu ra ví dụ

```text
Input:
    RawOrderLine(" book ", " 2 ")

PriceTable:
    BOOK → 100000 VND
    PEN  → 40000 VND

Output:
    Ok(ReceiptRow("BOOK", 2, 200000,
                  "BOOK x2 = 200000 VND"))
```

Với `" book "` và `"two"`:

```text
Err(INVALID_QUANTITY)
```

Với `"BAG"` chưa có trong bảng giá:

```text
Err(UNKNOWN_SKU)
```

Với `"GOLD"` có giá `Long.MAX_VALUE` và số lượng `2`:

```text
Err(AMOUNT_OVERFLOW)
```

Điểm quan trọng không phải chỉ là “thất bại”. **Mỗi trường hợp có lý do khác nhau**, để caller chọn thông báo hoặc xử lý tương ứng.

## 9. Phân tầng: lỗi thuộc bước nào?

```mermaid
flowchart LR
    A["RawOrderLine"] --> B["normalize"]
    B --> C["parse"]
    C --> D["lookupPrice"]
    D --> E["calculate"]
    E --> F["render"]
    B -.-> G["MISSING_FIELD"]
    C -.-> H["INVALID_SKU / INVALID_QUANTITY"]
    D -.-> I["UNKNOWN_SKU"]
    E -.-> J["AMOUNT_OVERFLOW"]
```

Các bước này đều có thể giữ **thuần** trong ví dụ vì bảng giá là một giá trị bất biến đã có sẵn. Nếu bảng giá được lấy từ HTTP/database thật, thao tác đọc ấy phải nằm ở **lớp tích hợp**, hoặc được biểu diễn như một hiệu ứng có hợp đồng riêng thay vì giả vờ rằng phép đọc nguồn ngoài là thuần.

### 9.1. Bảng hợp đồng lỗi

| Bước | Đầu vào | Kết quả bình thường | Lỗi miền |
| --- | --- | --- | --- |
| `normalize` | `RawOrderLine` | `NormalizedLine` | `MISSING_FIELD` |
| `parse` | `NormalizedLine` | `RequestedLine` | `INVALID_SKU`, `INVALID_QUANTITY` |
| `lookupPrice` | `RequestedLine` + bảng giá | `PricedLine` | `UNKNOWN_SKU` |
| `calculate` | `PricedLine` | `LineAmount` | `AMOUNT_OVERFLOW` |
| `render` | `LineAmount` | `ReceiptRow` | Không có lỗi miền theo hợp đồng hiện tại |

Bước nào làm việc gì đã được đặt tên. Khi khách báo lỗi, ta có thể kiểm tra **đúng ranh giới** chứ không phải đào vào một `catch (Exception)` lớn ở cuối pipeline.

## 10. Đặt mô hình lỗi và giá trị thành những kiểu có tên

Một mô hình nhỏ bằng Java 17:

```java
enum ErrorCode {
    MISSING_FIELD,
    INVALID_SKU,
    INVALID_QUANTITY,
    UNKNOWN_SKU,
    AMOUNT_OVERFLOW
}

record Problem(ErrorCode code, String message) {}

sealed interface Result<T>
        permits Ok, Err {}

record Ok<T>(T value) implements Result<T> {}

record Err<T>(Problem problem) implements Result<T> {}
```

**Đây mới là phác họa về mặt kiểu**, chưa triển khai `map` và `flatMap`. Chương trình đầy đủ ở mục sau sẽ bổ sung constructor kiểm tra `null`, hàm `fold` và hai phép nối.

### 10.1. Tại sao cần `Problem` thay vì chỉ String?

Một String như `"bad input"` có thể đủ cho demo quá nhỏ, nhưng caller khó phân biệt:

- Lỗi do khách hàng sửa được.
- SKU có thể cần chọn lại.
- Overflow cần đổi miền số học hoặc báo điều kiện giới hạn.
- Lỗi hạ tầng cần retry/giám sát.

`ErrorCode` cung cấp **mã ổn định để phân nhánh**, còn `message` diễn giải cho người đọc. Trong ứng dụng thật, thông báo hiển thị cho khách có thể được dịch riêng, không nên dùng nguyên exception message từ hệ thống ngoài làm thông báo công khai.

### 10.2. Có nên ghi stack trace trong `Problem`?

Không nhất thiết. Một lỗi dữ liệu như `INVALID_QUANTITY` là **kết quả mong đợi của validation**, không phải sự cố yêu cầu stack trace. Với exception hạ tầng, shell/adapter có thể ghi thông tin kỹ thuật an toàn vào observability, còn kết quả miền chỉ mang một mã lỗi và correlation ID phù hợp.

## 11. Chương trình Java 17 hoàn chỉnh: Result và pipeline có thể thất bại

Lưu toàn bộ mã sau vào `FailureCompositionDemo.java`. Chương trình độc lập, không cần Spring hoặc thư viện lập trình hàm bên ngoài. Phần I/O duy nhất trong ví dụ là in ở `main`; **bảng giá là dữ liệu đầu vào bất biến**, không phải một lời gọi repository ẩn.

```java
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.function.Function;

public final class FailureCompositionDemo {

    private FailureCompositionDemo() {}

    // ==========================================================
    // 1. Lỗi miền có tên và nội dung an toàn.
    // ==========================================================

    public enum ErrorCode {
        MISSING_FIELD,
        INVALID_SKU,
        INVALID_QUANTITY,
        UNKNOWN_SKU,
        AMOUNT_OVERFLOW
    }

    public record Problem(ErrorCode code, String message) {
        public Problem {
            Objects.requireNonNull(code, "code");
            Objects.requireNonNull(message, "message");
        }
    }

    // ==========================================================
    // 2. Result<T> có fold, map, flatMap.
    //    Lỗi thuộc một kiểu Problem cố định của ứng dụng.
    // ==========================================================

    public sealed interface Result<T> permits Ok, Err {

        <R> R fold(
                Function<? super T, ? extends R> onSuccess,
                Function<? super Problem, ? extends R> onFailure
        );

        default <U> Result<U> map(
                Function<? super T, ? extends U> mapper
        ) {
            Objects.requireNonNull(mapper, "mapper");

            return fold(
                    value -> Result.<U>ok(
                            Objects.requireNonNull(
                                    mapper.apply(value),
                                    "mapper returned null"
                            )
                    ),
                    problem -> Result.<U>err(problem)
            );
        }

        default <U> Result<U> flatMap(
                Function<? super T, ? extends Result<U>> next
        ) {
            Objects.requireNonNull(next, "next");

            return fold(
                    value -> Objects.requireNonNull(
                            next.apply(value),
                            "flatMap callback returned null"
                    ),
                    problem -> Result.<U>err(problem)
            );
        }

        static <T> Result<T> ok(T value) {
            return new Ok<>(value);
        }

        static <T> Result<T> err(Problem problem) {
            return new Err<>(problem);
        }
    }

    public record Ok<T>(T value) implements Result<T> {

        public Ok {
            Objects.requireNonNull(value, "value");
        }

        @Override
        public <R> R fold(
                Function<? super T, ? extends R> onSuccess,
                Function<? super Problem, ? extends R> onFailure
        ) {
            Objects.requireNonNull(onSuccess, "onSuccess");
            Objects.requireNonNull(onFailure, "onFailure");
            return onSuccess.apply(value);
        }
    }

    public record Err<T>(Problem problem) implements Result<T> {

        public Err {
            Objects.requireNonNull(problem, "problem");
        }

        @Override
        public <R> R fold(
                Function<? super T, ? extends R> onSuccess,
                Function<? super Problem, ? extends R> onFailure
        ) {
            Objects.requireNonNull(onSuccess, "onSuccess");
            Objects.requireNonNull(onFailure, "onFailure");
            return onFailure.apply(problem);
        }
    }

    // ==========================================================
    // 3. Các giá trị đi qua từng bước.
    // ==========================================================

    // Dữ liệu thô có thể chứa null do adapter chưa xác thực.
    public record RawOrderLine(
            String skuText,
            String quantityText
    ) {}

    public record NormalizedLine(
            String sku,
            String quantityText
    ) {
        public NormalizedLine {
            Objects.requireNonNull(sku, "sku");
            Objects.requireNonNull(
                    quantityText, "quantityText"
            );
        }
    }

    public record RequestedLine(
            String sku,
            int quantity
    ) {
        public RequestedLine {
            Objects.requireNonNull(sku, "sku");

            if (!sku.matches("[A-Z][A-Z0-9_-]{0,15}")
                    || quantity <= 0) {
                throw new IllegalArgumentException(
                        "Invalid requested line"
                );
            }
        }
    }

    public record PricedLine(
            String sku,
            int quantity,
            long unitPriceVnd
    ) {
        public PricedLine {
            Objects.requireNonNull(sku, "sku");

            if (sku.isBlank() ||
                    quantity <= 0 ||
                    unitPriceVnd < 0L) {
                throw new IllegalArgumentException(
                        "Invalid priced line"
                );
            }
        }
    }

    public record LineAmount(
            String sku,
            int quantity,
            long amountVnd
    ) {
        public LineAmount {
            Objects.requireNonNull(sku, "sku");

            if (sku.isBlank() ||
                    quantity <= 0 ||
                    amountVnd < 0L) {
                throw new IllegalArgumentException(
                        "Invalid line amount"
                );
            }
        }
    }

    public record ReceiptRow(
            String sku,
            int quantity,
            long amountVnd,
            String display
    ) {
        public ReceiptRow {
            Objects.requireNonNull(sku, "sku");
            Objects.requireNonNull(display, "display");
        }
    }

    // Snapshot giá trong bộ nhớ: không gọi mạng/database.
    public record PriceTable(Map<String, Long> bySku) {

        public PriceTable {
            Objects.requireNonNull(bySku, "bySku");

            Map<String, Long> snapshot =
                    Map.copyOf(bySku);

            for (var entry : snapshot.entrySet()) {
                if (!entry.getKey().matches(
                            "[A-Z][A-Z0-9_-]{0,15}"
                        ) || entry.getValue() < 0L) {
                    throw new IllegalArgumentException(
                            "Invalid price table"
                    );
                }
            }

            bySku = snapshot;
        }
    }

    // ==========================================================
    // 4. Mỗi bước nhận giá trị và trả Result.
    // ==========================================================

    public static Result<NormalizedLine> normalize(
            RawOrderLine raw
    ) {
        if (raw == null ||
                raw.skuText() == null ||
                raw.quantityText() == null) {
            return Result.err(new Problem(
                    ErrorCode.MISSING_FIELD,
                    "SKU or quantity is missing"
            ));
        }

        return Result.ok(new NormalizedLine(
                raw.skuText()
                        .strip()
                        .toUpperCase(Locale.ROOT),
                raw.quantityText().strip()
        ));
    }

    public static Result<RequestedLine> parse(
            NormalizedLine normalized
    ) {
        Objects.requireNonNull(normalized, "normalized");

        if (!normalized.sku().matches(
                "[A-Z][A-Z0-9_-]{0,15}"
        )) {
            return Result.err(new Problem(
                    ErrorCode.INVALID_SKU,
                    "SKU has invalid format"
            ));
        }

        final int quantity;

        try {
            quantity = Integer.parseInt(
                    normalized.quantityText()
            );
        } catch (NumberFormatException badNumber) {
            return Result.err(new Problem(
                    ErrorCode.INVALID_QUANTITY,
                    "Quantity is not a valid integer"
            ));
        }

        if (quantity <= 0) {
            return Result.err(new Problem(
                    ErrorCode.INVALID_QUANTITY,
                    "Quantity must be positive"
            ));
        }

        return Result.ok(new RequestedLine(
                normalized.sku(), quantity
        ));
    }

    public static Result<PricedLine> lookupPrice(
            RequestedLine requested,
            PriceTable prices
    ) {
        Objects.requireNonNull(requested, "requested");
        Objects.requireNonNull(prices, "prices");

        Long price = prices.bySku().get(
                requested.sku()
        );

        if (price == null) {
            return Result.err(new Problem(
                    ErrorCode.UNKNOWN_SKU,
                    "SKU does not exist in the price table"
            ));
        }

        return Result.ok(new PricedLine(
                requested.sku(),
                requested.quantity(),
                price
        ));
    }

    public static Result<LineAmount> calculate(
            PricedLine priced
    ) {
        Objects.requireNonNull(priced, "priced");

        try {
            long amount = Math.multiplyExact(
                    priced.unitPriceVnd(),
                    (long) priced.quantity()
            );

            return Result.ok(new LineAmount(
                    priced.sku(),
                    priced.quantity(),
                    amount
            ));
        } catch (ArithmeticException overflow) {
            return Result.err(new Problem(
                    ErrorCode.AMOUNT_OVERFLOW,
                    "Line amount does not fit in long"
            ));
        }
    }

    // Hàm thuần A → B nên kết nối bằng Result.map.
    public static ReceiptRow render(
            LineAmount amount
    ) {
        Objects.requireNonNull(amount, "amount");

        String display = amount.sku() +
                " x" + amount.quantity() +
                " = " + amount.amountVnd() +
                " VND";

        return new ReceiptRow(
                amount.sku(),
                amount.quantity(),
                amount.amountVnd(),
                display
        );
    }

    // ==========================================================
    // 5. Phiên bản trực tiếp: nối các bước bằng flatMap.
    // ==========================================================

    public static Result<ReceiptRow> process(
            RawOrderLine raw,
            PriceTable prices
    ) {
        Objects.requireNonNull(prices, "prices");

        return normalize(raw)
                .flatMap(FailureCompositionDemo::parse)
                .flatMap(line -> lookupPrice(line, prices))
                .flatMap(FailureCompositionDemo::calculate)
                .map(FailureCompositionDemo::render);
    }

    // ==========================================================
    // 6. Kleisli composition: hai hàm A→Result<B> và
    //    B→Result<C> thành một hàm A→Result<C>.
    // ==========================================================

    public static <A, B, C>
    Function<A, Result<C>> thenResult(
            Function<A, Result<B>> first,
            Function<B, Result<C>> next
    ) {
        Objects.requireNonNull(first, "first");
        Objects.requireNonNull(next, "next");

        return input -> Objects.requireNonNull(
                first.apply(input),
                "first callback returned null"
        ).flatMap(next);
    }

    public static Function<RawOrderLine, Result<ReceiptRow>>
    buildPipeline(PriceTable prices) {
        Objects.requireNonNull(prices, "prices");

        Function<RawOrderLine, Result<NormalizedLine>> n =
                FailureCompositionDemo::normalize;

        Function<NormalizedLine, Result<RequestedLine>> p =
                FailureCompositionDemo::parse;

        Function<RawOrderLine, Result<RequestedLine>> ready =
                thenResult(n, p);

        Function<RawOrderLine, Result<PricedLine>> priced =
                thenResult(
                        ready,
                        request -> lookupPrice(request, prices)
                );

        Function<RawOrderLine, Result<LineAmount>> totaled =
                thenResult(
                        priced,
                        FailureCompositionDemo::calculate
                );

        // Ở bước cuối chỉ tạo giá trị, nên dùng map.
        return raw -> totaled.apply(raw)
                .map(FailureCompositionDemo::render);
    }

    // ==========================================================
    // 7. Imperative shell: quyết định việc hiển thị.
    // ==========================================================

    public static void main(String[] args) {
        PriceTable prices = new PriceTable(Map.of(
                "BOOK", 100_000L,
                "PEN", 40_000L,
                "GOLD", Long.MAX_VALUE
        ));

        var pipeline = buildPipeline(prices);

        for (RawOrderLine raw : new RawOrderLine[] {
                new RawOrderLine(" book ", " 2 "),
                new RawOrderLine("PEN", "two"),
                new RawOrderLine("BAG", "1"),
                new RawOrderLine("GOLD", "2"),
                new RawOrderLine(null, "1")
        }) {
            Result<ReceiptRow> result =
                    pipeline.apply(raw);

            String message = result.fold(
                    row -> "OK: " + row.display(),
                    issue -> "ERROR: " + issue.code()
                            + " - " + issue.message()
            );

            System.out.println(message);
        }
    }
}
```

### 11.1. Output minh họa

```text
OK: BOOK x2 = 200000 VND
ERROR: INVALID_QUANTITY - Quantity is not a valid integer
ERROR: UNKNOWN_SKU - SKU does not exist in the price table
ERROR: AMOUNT_OVERFLOW - Line amount does not fit in long
ERROR: MISSING_FIELD - SKU or quantity is missing
```

Ví dụ cho thấy một pipeline được dựng một lần từ `PriceTable` bất biến, rồi được áp dụng cho nhiều giá trị. Khi một bước thất bại, `flatMap` giữ lỗi đó và không gọi các bước sau.

### 11.2. Tính thuần mang điều kiện gì?

Trong ví dụ này:

- Các bước `normalize`, `parse`, `lookupPrice`, `calculate` và `render` chỉ phụ thuộc tham số.
- `PriceTable` nhận bản sao `Map.copyOf`; `String`, `Long` và các record được dùng có ngữ nghĩa giá trị bất biến.
- Không có `Files.readString`, `repository.find` hoặc `Instant.now` trong core.
- Không có object mutable được sửa rồi công bố ra ngoài.
- Lỗi miền được tạo từ những điều kiện đầu vào rõ ràng.

Với cùng `raw` và `prices`, kết quả là cùng một giá trị `Result<ReceiptRow>`. Tuy nhiên, **`Result.flatMap` có thể nhận callback không thuần**. Hợp đồng của một hàm cao hơn chỉ được xem là thuần khi các callback được truyền vào cũng thuần và những điều kiện cần thiết của nguồn dữ liệu được bảo đảm.

### 11.3. Vì sao không bắt mọi exception?

Bài có **chính sách bắt lỗi hẹp**:

- `NumberFormatException` của `Integer.parseInt` được chuyển thành `INVALID_QUANTITY` vì đó là lỗi đầu vào dự kiến.
- `ArithmeticException` của `Math.multiplyExact` được chuyển thành `AMOUNT_OVERFLOW`.
- `NullPointerException` do mapper tự viết trả null, hoặc bug không thuộc các trường hợp trên, **không tự biến thành lỗi dữ liệu hợp lệ**.

`Result.map`/`flatMap` sẽ ném lỗi khi callback trả null, thay vì tạo một `Err` mơ hồ. Đây là một quyết định thiết kế có chủ đích, không phải đặc tính bắt buộc của mọi thư viện Result.

### 11.4. Vì sao chọn cố định kiểu lỗi `Problem`?

Một kiểu tổng quát thường có dạng:

```text
Result<T, E>
```

trong đó `E` là kiểu lỗi. Bài dùng `Result<T>` với một `Problem` chung để tránh làm ví dụ Java 17 phải giải quyết thêm hàng loạt generic covariance cho các kiểu lỗi khác nhau.

Nếu dự án có lỗi validation, lỗi nghiệp vụ và lỗi tích hợp cần bảo toàn kiểu, cân nhắc `Result<T,E>` hoặc **sealed hierarchy** cho các lỗi đã được phê duyệt. Lưu ý một mapper chuyển lỗi `E1` sang `E2` cần làm rõ cách chuyển đổi; **không tự động quy mọi lỗi về một String**.

### 11.5. Không nhầm `Result` là một transaction

Một `Ok` chỉ nói rằng **phép biến đổi được mô hình hóa đã thành công**. Nó không có nghĩa đã ghi báo giá vào database, gửi email hay commit giao dịch.

Ứng dụng có thể dùng:

```text
Core: RawOrderLine + PriceTable → Result<ReceiptRow>
Shell: nhận Result → trả HTTP / ghi audit / lưu nếu được phép
```

Tách hai lớp giúp người đọc nhìn thấy **giá trị** và **tác dụng phụ** ở những nơi khác nhau.

## 12. Theo dấu kiểu qua toàn bộ chuỗi

| Bước | Kiểu trước | Callback | Kiểu sau |
| --- | --- | --- | --- |
| Bắt đầu | `RawOrderLine` | `normalize` | `Result<NormalizedLine>` |
| Bước 2 | `Result<NormalizedLine>` | `flatMap(parse)` | `Result<RequestedLine>` |
| Bước 3 | `Result<RequestedLine>` | `flatMap(lookupPrice)` | `Result<PricedLine>` |
| Bước 4 | `Result<PricedLine>` | `flatMap(calculate)` | `Result<LineAmount>` |
| Bước 5 | `Result<LineAmount>` | `map(render)` | `Result<ReceiptRow>` |

Bảng này cho thấy nguyên tắc quan trọng:

- `Result` **không biến mất** giữa các bước.
- Chỉ có **kiểu giá trị bên trong** thay đổi sau mỗi phép biến đổi thành công.
- Nếu một bước trả `Err`, các bước sau không được gọi.
- `map` ở bước cuối hợp lý vì `render` trả `ReceiptRow` trực tiếp, không trả `Result<ReceiptRow>`.

### 12.1. Nếu thay `flatMap` bằng `map` ở bước parse?

Từ:

```text
Result<NormalizedLine>
    .flatMap(parse)
        → Result<RequestedLine>
```

thành:

```text
Result<NormalizedLine>
    .map(parse)
        → Result<Result<RequestedLine>>
```

Bước sau không thể nhận `RequestedLine` trực tiếp. Bên gọi phải mở thêm một ngữ cảnh, điều không cần thiết nếu muốn **một đường thành công/thất bại duy nhất**.

### 12.2. Nếu thay `map(render)` bằng `flatMap(render)`?

`render` trả `ReceiptRow` chứ không trả `Result<ReceiptRow>`, nên callback không đúng kiểu đầu vào của `flatMap`. Có thể cố ép:

```java
.flatMap(amount -> Result.ok(render(amount)))
```

nhưng điều đó bọc một phép biến đổi trực tiếp một cách thừa. `map` biểu đạt chính xác hơn: “nếu có giá trị thành công thì chuyển sang giá trị hiển thị”.

## 13. Theo dấu hai đường lỗi cụ thể

### 13.1. Sai số lượng

```text
RawOrderLine("BOOK", "two")
    ↓ normalize
Ok(NormalizedLine("BOOK", "two"))
    ↓ flatMap(parse)
Err(INVALID_QUANTITY)
    ↓ flatMap(lookupPrice)
Err(INVALID_QUANTITY)    // lookupPrice không chạy.
    ↓ flatMap(calculate)
Err(INVALID_QUANTITY)    // calculate không chạy.
    ↓ map(render)
Err(INVALID_QUANTITY)    // render không chạy.
```

Lỗi cuối là **chính lỗi ở `parse`**, không phải lỗi mới do những bước sau “không có dữ liệu”.

### 13.2. SKU hợp lệ nhưng không có trong bảng giá

```text
RawOrderLine("BAG", "1")
    ↓ normalize
Ok(...)
    ↓ parse
Ok(RequestedLine("BAG", 1))
    ↓ lookupPrice
Err(UNKNOWN_SKU)
    ↓ calculate / render
Giữ Err(UNKNOWN_SKU), không gọi hai bước.
```

Chỉ nhìn `Result.empty` hoặc `Optional.empty` sẽ không cho phép phân biệt hai đường lỗi này. `Problem` là phần thông tin cần giữ để quyết định hành động chính xác.

## 14. Tại sao `fold` hữu ích trong Result?

`fold` biến cả hai nhánh thành **một giá trị theo yêu cầu của caller**:

```java
String message = result.fold(
        value -> "OK " + value,
        problem -> "ERROR " + problem.code()
);
```

Kiểu của `fold` ở ví dụ:

```text
Result<T>
    + (T → R)
    + (Problem → R)
        → R
```

Hai hàm callback trả cùng một kiểu kết quả `R`. Điều này giúp:

- UI chuyển kết quả thành text hiển thị.
- HTTP adapter chuyển thành một response có status phù hợp.
- Test chuyển thành mã trạng thái để assert.
- Bên điều phối quyết định khi nào chạy hiệu ứng sau khi đã biết nhánh.

### 14.1. `fold` không đồng nghĩa một phép tính thuần trong mọi trường hợp

Nếu callback của `fold` ghi file hoặc gửi thông báo, lời gọi `fold` có hiệu ứng. Trong demo, `fold` chỉ tạo String, còn `System.out.println` ở bên ngoài.

Một cách sử dụng khác:

```java
result.fold(
        value -> {
            gateway.save(value);
            return "saved";
        },
        problem -> {
            audit.record(problem);
            return "failed";
        }
);
```

Đây là **phác họa có gateway/audit do ứng dụng định nghĩa**. Nó có thể phù hợp tại application shell, nhưng không nên được gọi là hàm thuần chỉ vì dùng một phương thức mang tên `fold`.

## 15. Phép hợp thành fail-fast phải giữ lỗi như thế nào?

Một số implementation sai có thể viết:

```java
// Phác họa anti-pattern:
Result<B> next(Result<A> source, Function<A, Result<B>> f) {
    if (source.isFailure()) {
        return Result.err(
                new Problem(UNKNOWN_SKU, "Unknown problem")
        );
    }

    return f(source.getValue());
}
```

Mã trên không phải chương trình độc lập; nó minh họa lỗi **tạo lại một mã lỗi tổng quát** khi source đã thất bại.

Với `Err(INVALID_QUANTITY)`, kết quả không được tự đổi thành `Err(UNKNOWN_SKU)` chỉ vì hàm nối không biết xử lý. Một phép nối theo hợp đồng của bài phải **truyền nguyên thông tin lỗi**:

```text
Err(originalProblem).flatMap(f)
    = Err(originalProblem)
```

Trong Java record, hai object `Err` có thể khác identity nhưng cùng giá trị `Problem`. Ta quan tâm **ngữ nghĩa và dữ liệu lỗi**, không nhất thiết identity tham chiếu.

### 15.1. Việc thêm thông tin ngữ cảnh lỗi phải có chủ đích

Đôi khi cần thêm bước đang xử lý:

```text
INVALID_QUANTITY at parse, row=12
```

Khi đó, bạn có thể thiết kế `mapError` hoặc `withContext` trên `Result`, nhưng không nên mặc định thay toàn bộ mã lỗi. Thông tin mới cần **bổ sung**, tránh phá điều kiện để caller phân biệt những mã ban đầu.

## 16. Một kết quả lỗi là giá trị, nhưng không phải mọi lỗi đều là giá trị

Ta cần phân biệt ba tầng:

| Nhóm | Ví dụ | Cách xử lý thường dùng |
| --- | --- | --- |
| **Thất bại nghiệp vụ dự kiến** | SKU thiếu, số lượng âm | `Err(Problem)` có mã |
| **Lỗi tích hợp/hạ tầng** | File không đọc được, HTTP timeout | Ngoại lệ có tên hoặc Result lỗi hạ tầng tại boundary |
| **Bug hoặc vi phạm tiền điều kiện lập trình** | Callback trả null trái hợp đồng | Fail rõ, kiểm thử/cảnh báo, không tự đổi thành “not found” |

Một số hệ thống chọn **mô hình hóa cả lỗi hạ tầng thành `Result`**. Điều đó hợp lý khi use case cần xử lý các nhánh retry/fallback tường minh. Nhưng không có nghĩa ứng dụng nên bắt mọi `Throwable` rồi trả một `Err` chung.

### 16.1. Không nuốt lỗi hạ tầng để giữ chuỗi đẹp

Đoạn sau có mùi thiết kế:

```java
// Không nên:
try {
    return Result.ok(httpClient.fetchPrice(sku));
} catch (Exception ignored) {
    return Result.err(
            new Problem(UNKNOWN_SKU, "No price")
    );
}
```

Nếu HTTP timeout, trả `UNKNOWN_SKU` sẽ khiến người dùng tin mã hàng không tồn tại. Hãy phân biệt:

- Giá không tồn tại theo phản hồi hợp lệ từ catalog.
- Nguồn catalog không phản hồi.
- Response có định dạng sai.
- Catalog trả giá không hợp lệ.

**Khả năng nối kết quả trong ngữ cảnh là công cụ giữ thông tin lỗi, không phải lý do làm mất nó.**

## 17. Kiểm thử JUnit 5: kết quả đúng và lỗi được bảo toàn

Việc hợp thành có thể thất bại phải được kiểm thử theo **cả hai nhánh**, đặc biệt là trường hợp nhánh lỗi khiến bước sau **không được chạy**. Một test chỉ kiểm tra giá trị thành công sẽ bỏ qua những bug như chuyển mọi lỗi thành `UNKNOWN_SKU` hoặc tính tiền trên một đơn giá mặc định.

Lưu mã sau vào `FailureCompositionDemoTest.java` trong nguồn kiểm thử dùng JUnit Jupiter. Tệp `FailureCompositionDemo.java` của mục 11 cần ở cùng package.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Function;

import org.junit.jupiter.api.Test;

class FailureCompositionDemoTest {

    private static FailureCompositionDemo.PriceTable prices() {
        return new FailureCompositionDemo.PriceTable(
                Map.of(
                        "BOOK", 100_000L,
                        "PEN", 40_000L,
                        "GOLD", Long.MAX_VALUE
                )
        );
    }

    private static FailureCompositionDemo.Problem failureOf(
            FailureCompositionDemo.Result<
                    FailureCompositionDemo.ReceiptRow
            > result
    ) {
        return result.fold(
                row -> {
                    throw new AssertionError(
                            "Expected Err, but got Ok"
                    );
                },
                problem -> problem
        );
    }

    @Test
    void validLineBecomesReceipt() {
        var result = FailureCompositionDemo.process(
                new FailureCompositionDemo.RawOrderLine(
                        " book ", " 2 "
                ),
                prices()
        );

        assertEquals(
                new FailureCompositionDemo.Ok<>(
                        new FailureCompositionDemo.ReceiptRow(
                                "BOOK",
                                2,
                                200_000L,
                                "BOOK x2 = 200000 VND"
                        )
                ),
                result
        );
    }

    @Test
    void missingInputHasItsOwnErrorCode() {
        var result = FailureCompositionDemo.process(
                new FailureCompositionDemo.RawOrderLine(
                        null, "1"
                ),
                prices()
        );

        assertEquals(
                FailureCompositionDemo.ErrorCode.MISSING_FIELD,
                failureOf(result).code()
        );
    }

    @Test
    void invalidSkuIsNotConvertedToUnknownSku() {
        var result = FailureCompositionDemo.process(
                new FailureCompositionDemo.RawOrderLine(
                        "BAD SKU", "1"
                ),
                prices()
        );

        assertEquals(
                FailureCompositionDemo.ErrorCode.INVALID_SKU,
                failureOf(result).code()
        );
    }

    @Test
    void nonNumericQuantityIsRejectedAtParse() {
        var result = FailureCompositionDemo.process(
                new FailureCompositionDemo.RawOrderLine(
                        "BOOK", "two"
                ),
                prices()
        );

        assertEquals(
                FailureCompositionDemo.ErrorCode.INVALID_QUANTITY,
                failureOf(result).code()
        );
    }

    @Test
    void zeroQuantityIsRejected() {
        var result = FailureCompositionDemo.process(
                new FailureCompositionDemo.RawOrderLine(
                        "BOOK", "0"
                ),
                prices()
        );

        assertEquals(
                FailureCompositionDemo.ErrorCode.INVALID_QUANTITY,
                failureOf(result).code()
        );
    }

    @Test
    void unknownSkuHasItsOwnErrorCode() {
        var result = FailureCompositionDemo.process(
                new FailureCompositionDemo.RawOrderLine(
                        "BAG", "1"
                ),
                prices()
        );

        assertEquals(
                FailureCompositionDemo.ErrorCode.UNKNOWN_SKU,
                failureOf(result).code()
        );
    }

    @Test
    void multiplicationOverflowIsReportedAsData() {
        var result = FailureCompositionDemo.process(
                new FailureCompositionDemo.RawOrderLine(
                        "GOLD", "2"
                ),
                prices()
        );

        assertEquals(
                FailureCompositionDemo.ErrorCode.AMOUNT_OVERFLOW,
                failureOf(result).code()
        );
    }

    @Test
    void errorShortCircuitsFlatMap() {
        AtomicInteger called = new AtomicInteger();

        var originalProblem = new FailureCompositionDemo.Problem(
                FailureCompositionDemo.ErrorCode.INVALID_QUANTITY,
                "Bad quantity"
        );

        FailureCompositionDemo.Result<Integer> failed =
                FailureCompositionDemo.Result.err(
                        originalProblem
                );

        FailureCompositionDemo.Result<Integer> output =
                failed.flatMap(value -> {
                    called.incrementAndGet();
                    return FailureCompositionDemo.Result.ok(
                            value + 1
                    );
                });

        assertEquals(0, called.get());
        assertEquals(failed, output);
    }

    @Test
    void errorShortCircuitsMap() {
        AtomicInteger called = new AtomicInteger();

        var problem = new FailureCompositionDemo.Problem(
                FailureCompositionDemo.ErrorCode.INVALID_SKU,
                "Invalid SKU"
        );

        FailureCompositionDemo.Result<Integer> failed =
                FailureCompositionDemo.Result.err(problem);

        FailureCompositionDemo.Result<String> output =
                failed.map(value -> {
                    called.incrementAndGet();
                    return "Value=" + value;
                });

        assertEquals(0, called.get());
        assertEquals(
                new FailureCompositionDemo.Err<String>(problem),
                output
        );
    }

    @Test
    void mapAndFlatMapHaveDifferentResultShapes() {
        FailureCompositionDemo.Result<Integer> start =
                FailureCompositionDemo.Result.ok(5);

        FailureCompositionDemo.Result<
                FailureCompositionDemo.Result<Integer>
        > nested = start.map(value ->
                FailureCompositionDemo.Result.ok(
                        value * 2
                )
        );

        FailureCompositionDemo.Result<Integer> flat =
                start.flatMap(value ->
                        FailureCompositionDemo.Result.ok(
                                value * 2
                        )
                );

        assertEquals(
                new FailureCompositionDemo.Ok<>(
                        new FailureCompositionDemo.Ok<>(10)
                ),
                nested
        );

        assertEquals(
                new FailureCompositionDemo.Ok<>(10),
                flat
        );
    }

    @Test
    void twoPipelineRepresentationsProduceSameValue() {
        var input = new FailureCompositionDemo.RawOrderLine(
                "PEN", "3"
        );

        var direct =
                FailureCompositionDemo.process(input, prices());

        var composed =
                FailureCompositionDemo.buildPipeline(prices())
                        .apply(input);

        assertEquals(direct, composed);
    }

    @Test
    void composedPipelineKeepsSameFailure() {
        var input = new FailureCompositionDemo.RawOrderLine(
                "BAG", "1"
        );

        var direct =
                FailureCompositionDemo.process(input, prices());

        var composed =
                FailureCompositionDemo.buildPipeline(prices())
                        .apply(input);

        assertEquals(direct, composed);
        assertEquals(
                FailureCompositionDemo.ErrorCode.UNKNOWN_SKU,
                failureOf(composed).code()
        );
    }

    @Test
    void priceTableIsSnapshotNotMutableView() {
        Map<String, Long> mutable = new HashMap<>();
        mutable.put("BOOK", 100_000L);

        var snapshot =
                new FailureCompositionDemo.PriceTable(mutable);

        mutable.put("BOOK", 1L);
        mutable.put("NEW", 999L);

        var output = FailureCompositionDemo.process(
                new FailureCompositionDemo.RawOrderLine(
                        "BOOK", "2"
                ),
                snapshot
        );

        long amount = output.fold(
                row -> row.amountVnd(),
                problem -> -1L
        );
        assertEquals(200_000L, amount);

        assertThrows(
                UnsupportedOperationException.class,
                () -> snapshot.bySku().put("X", 1L)
        );
    }

    @Test
    void resultRejectsNullFromMapCallback() {
        var value = FailureCompositionDemo.Result.ok(5);

        assertThrows(
                NullPointerException.class,
                () -> value.map(number -> null)
        );
    }

    @Test
    void resultRejectsNullFromFlatMapCallback() {
        var value = FailureCompositionDemo.Result.ok(5);

        assertThrows(
                NullPointerException.class,
                () -> value.flatMap(number -> null)
        );
    }

    @Test
    void purePipelineHasStableOutputForSameInput() {
        var input = new FailureCompositionDemo.RawOrderLine(
                " BOOK ", "2"
        );

        var table = prices();

        assertEquals(
                FailureCompositionDemo.process(input, table),
                FailureCompositionDemo.process(input, table)
        );
    }

    @Test
    void streamCanKeepSuccessAndFailurePositions() {
        var pipeline =
                FailureCompositionDemo.buildPipeline(prices());

        var input = List.of(
                new FailureCompositionDemo.RawOrderLine(
                        "BOOK", "1"
                ),
                new FailureCompositionDemo.RawOrderLine(
                        "BAG", "1"
                ),
                new FailureCompositionDemo.RawOrderLine(
                        "PEN", "1"
                )
        );

        var results = input.stream()
                .map(pipeline)
                .toList();

        assertEquals(3, results.size());

        assertTrue(results.get(0)
                instanceof FailureCompositionDemo.Ok<?>);

        assertTrue(results.get(1)
                instanceof FailureCompositionDemo.Err<?>);

        assertTrue(results.get(2)
                instanceof FailureCompositionDemo.Ok<?>);
    }

    @Test
    void kleisliLeftIdentityForPureStep() {
        Function<Integer,
                FailureCompositionDemo.Result<Integer>> f =
                value -> FailureCompositionDemo.Result.ok(
                        value * 2
                );

        assertEquals(
                f.apply(7),
                FailureCompositionDemo.Result.ok(7)
                        .flatMap(f)
        );
    }

    @Test
    void kleisliRightIdentityForBothBranches() {
        FailureCompositionDemo.Result<Integer> ok =
                FailureCompositionDemo.Result.ok(7);

        FailureCompositionDemo.Result<Integer> err =
                FailureCompositionDemo.Result.err(
                        new FailureCompositionDemo.Problem(
                                FailureCompositionDemo.ErrorCode.INVALID_SKU,
                                "Bad SKU"
                        )
                );

        assertEquals(
                ok,
                ok.flatMap(FailureCompositionDemo.Result::ok)
        );

        assertEquals(
                err,
                err.flatMap(FailureCompositionDemo.Result::ok)
        );
    }

    @Test
    void kleisliAssociativityForPureFunctions() {
        Function<Integer,
                FailureCompositionDemo.Result<Integer>> f =
                n -> FailureCompositionDemo.Result.ok(n + 3);

        Function<Integer,
                FailureCompositionDemo.Result<Integer>> g =
                n -> FailureCompositionDemo.Result.ok(n * 2);

        FailureCompositionDemo.Result<Integer> start =
                FailureCompositionDemo.Result.ok(4);

        var left = start.flatMap(f).flatMap(g);

        var right = start.flatMap(
                n -> f.apply(n).flatMap(g)
        );

        assertEquals(left, right);
        assertEquals(
                new FailureCompositionDemo.Ok<>(14),
                left
        );
    }
}
```

### 17.1. Kiểm thử fail-fast cần quan sát “không gọi”

Hai test `errorShortCircuitsFlatMap` và `errorShortCircuitsMap` không chỉ so sánh `Err` đầu ra. Chúng còn dùng `AtomicInteger` để xác nhận **callback không được gọi trên nhánh lỗi**.

Bộ đếm ở đây là **công cụ của test ngữ nghĩa API**, không phải gợi ý để đưa counter vào các mapper nghiệp vụ. Trong ứng dụng thật, callback thuần giúp việc tối ưu và suy luận về số lần gọi đơn giản hơn.

### 17.2. Test cả lỗi lẫn thành công của hàm hợp thành

`twoPipelineRepresentationsProduceSameValue` kiểm tra:

```text
process(raw, prices) ==
    buildPipeline(prices).apply(raw)
```

cho trường hợp thành công.

`composedPipelineKeepsSameFailure` kiểm tra cùng đẳng thức cho **đường lỗi**. Nếu chỉ test thành công, một `thenResult` viết sai có thể làm mất thông tin thất bại mà test vẫn xanh.

### 17.3. Một kiểu dữ liệu không thể sửa chưa đủ để chứng minh logic đúng

`PriceTable` sao chép map, nhưng vẫn cần test về giá:

- Có SKU nào trong catalog?
- Giá có đúng đơn vị VND?
- Giá theo thời điểm nào?
- Có cần giảm giá hay thuế không?
- Nguồn giá có quyền quyết định hay chỉ do client tự cung cấp?

Mô hình Result giúp **giữ lỗi**, không thay thế **đặc tả nghiệp vụ**.

## 18. Đọc lại `map` và `flatMap` bằng bảng

Giả sử:

```text
x = Ok(5)
e = Err(INVALID_INPUT)

f(n) = n * 2
g(n) = Ok(n * 2)
h(n) = Err(REJECTED)
```

| Biểu thức | Kết quả |
| --- | --- |
| `x.map(f)` | `Ok(10)` |
| `e.map(f)` | `Err(INVALID_INPUT)` |
| `x.map(g)` | `Ok(Ok(10))` |
| `x.flatMap(g)` | `Ok(10)` |
| `x.flatMap(h)` | `Err(REJECTED)` |
| `e.flatMap(g)` | `Err(INVALID_INPUT)` |

Trong hàng `x.map(g)`, `g` trả **Result**, nên `map` chỉ bọc đầu ra như một **giá trị bên trong Result ngoài**. `flatMap` nối trực tiếp **hai phép tính Result** theo ngữ nghĩa mong muốn.

### 18.1. Khi nào Result lồng nhau có ý nghĩa?

Không phải mọi `Result<Result<T>>` đều sai. Có trường hợp cần phân biệt:

- Kết quả gọi dịch vụ (bên ngoài) có thành công không.
- Bên trong response, một phép đánh giá riêng có thành công không.

Nhưng nếu hai lớp chỉ tình cờ xuất hiện do dùng `map` thay `flatMap`, chúng làm tăng số nhánh cần unwrap mà không tăng thông tin. Thường nên đặt tên hai ngữ cảnh nếu chúng thực sự độc lập.

## 19. Luật đồng nhất của phép nối có ngữ cảnh

Trong lý thuyết Monad, có các luật giúp hợp thành có thể dự đoán được. Với `Result` của bài, xét:

- `pure(x)` hay `Result.ok(x)`: đưa giá trị vào ngữ cảnh thành công.
- `flatMap`: nối một hàm trả kết quả có ngữ cảnh.

### 19.1. Đồng nhất bên trái

Với `f:A → Result<B>`:

\[
pure(x).flatMap(f)=f(x)
\]

Nghĩa là đưa một giá trị bình thường vào `Ok` rồi ngay lập tức gọi `flatMap(f)` không làm khác đi **kết quả giá trị** so với gọi `f(x)`.

```java
Function<Integer,
        FailureCompositionDemo.Result<Integer>> doubleIt =
        value -> FailureCompositionDemo.Result.ok(
                value * 2
        );

var direct = doubleIt.apply(5);

var wrapped =
        FailureCompositionDemo.Result.ok(5)
                .flatMap(doubleIt);

// direct và wrapped cùng là Ok(10).
```

### 19.2. Đồng nhất bên phải

Với `r: Result<A>`:

\[
r.flatMap(pure)=r
\]

Ví dụ:

```text
Ok(5).flatMap(Ok::new) = Ok(5)
Err(E).flatMap(Ok::new) = Err(E)
```

Khi ở nhánh `Err`, hàm `pure` không được gọi vì không có giá trị thành công để cung cấp.

### 19.3. Điều cần kiểm tra trong Java

Những luật trên nói về **tương đương theo ngữ nghĩa giá trị** trong một hợp đồng thích hợp. Chúng không hứa:

- Hai object luôn cùng identity `==`.
- Kết quả được cache.
- Mọi method reference có stack trace giống nhau.
- Callback có tác dụng phụ sẽ luôn an toàn khi được dùng trong mọi phép biến đổi đại số.

Nếu `f` đọc clock, gửi email hoặc thay một biến toàn cục, hai biểu thức có thể giữ cùng giá trị trong một lần quan sát nhưng gây ra effect khác trong cách dùng hoặc tối ưu khác. Muốn dựa vào các luật để refactor, hãy giữ callback thuần và xử lý input theo quy tắc đã xác định.

## 20. Luật kết hợp: thay cách nhóm nhưng không thay đường lỗi

Luật kết hợp của `flatMap`:

\[
(r.flatMap(f)).flatMap(g)
=
r.flatMap(x\rightarrow f(x).flatMap(g))
\]

Trong đó:

\[
f:A\rightarrow Result<B>,\qquad
g:B\rightarrow Result<C>
\]

Một chuỗi gồm ba bước:

```text
r
  ├─ Ok(a) -> f(a)
  │            ├─ Ok(b) -> g(b)
  │            └─ Err(e) -> Err(e)
  └─ Err(e0) -> Err(e0)
```

Có thể nhóm `(r.flatMap(f)).flatMap(g)` hoặc `r.flatMap(a -> f(a).flatMap(g))` mà vẫn giữ đường giá trị và lỗi theo quy tắc này.

### 20.1. Tính kết hợp không phải giao hoán

**Không được đảo thứ tự các bước** chỉ vì luật kết hợp.

```text
normalize → parse → price
```

không thể đổi thành:

```text
price → parse → normalize
```

vì vừa sai kiểu vừa sai ngữ nghĩa. Tính kết hợp chỉ cho phép đổi **dấu ngoặc nhóm**, không đổi **thứ tự phụ thuộc dữ liệu**.

### 20.2. Chú ý trạng thái bên ngoài và lỗi

Nếu `f` gọi database và `g` ghi log, việc đổi cách tổ chức pipeline có thể thay **thời điểm tài nguyên được mở**, đường lỗi hoặc số lần gọi callback trong một hệ thống lớn. Muốn dùng luật algebraic như công cụ refactor, phải xét **đầy đủ ngữ nghĩa quan sát**, đặc biệt I/O, retry và transaction.

Luật Monad là **mục tiêu hợp đồng thiết kế**, không phải bằng chứng rằng mọi phương thức có tên `flatMap` trong mọi codebase đều cư xử đúng.

## 21. So sánh với `Optional.flatMap`

Trong Java:

```java
import java.util.Optional;

Optional<String> sku =
        Optional.of("BOOK");

Optional<Long> price =
        sku.flatMap(code -> switch (code) {
            case "BOOK" -> Optional.of(100_000L);
            case "PEN" -> Optional.of(40_000L);
            default -> Optional.empty();
        });
```

Ở đây:

```text
Optional<String> + (String → Optional<Long>)
    → Optional<Long>
```

Nếu SKU không có, Optional sẽ empty, và các bước sau không được gọi.

### 21.1. Optional phù hợp khi “không có” là đủ

Một API tìm số điện thoại không bắt buộc:

```java
Optional<String> findNickname(String customerId);
```

có thể phù hợp nếu yêu cầu nghiệp vụ chỉ cần **có tên hoặc không có tên**.

Với luồng đặt hàng, cùng một trạng thái empty có thể che:

- SKU không hợp lệ về cú pháp.
- SKU hợp lệ nhưng không tồn tại.
- Đơn giá vượt miền dữ liệu.
- Catalog đang mất kết nối.

Nếu caller cần phân biệt, `Result` hoặc một kiểu miền nhiều nhánh thích hợp hơn.

### 21.2. `Optional.map` và `Optional.flatMap` có luật null riêng

`Optional.map(f)` biến kết quả `null` của mapper thành `Optional.empty()`. `Optional.flatMap(f)` yêu cầu mapper trả một `Optional` không null; trả null sẽ ném `NullPointerException`.

Bởi vậy, không được cho rằng mọi phép gộp:

```java
optional.map(f).map(g)
```

đều tương đương với:

```java
optional.map(f.andThen(g))
```

nếu `f` có thể trả null. Ở biểu thức đầu, Optional có thể thành empty **trước khi gọi g**; ở biểu thức thứ hai, `g` có thể nhận null.

Đây là một ví dụ vì sao **ngữ nghĩa ngữ cảnh** phải được xem xét khi chuyển giữa các cách viết hợp thành.

### 21.3. Đừng dùng Optional để che ngoại lệ dữ liệu

Không nên:

```java
// Anti-pattern:
try {
    return Optional.of(Integer.parseInt(input));
} catch (Exception ignored) {
    return Optional.empty();
}
```

Nếu nghiệp vụ cần biết lỗi số học hay lỗi hạ tầng, hãy thiết kế mã lỗi. Nếu mục tiêu thật sự chỉ là “có thể parse thành int hay không”, một hàm `OptionalInt` có kiểm soát loại lỗi cũng có thể hợp lý.

**Không có quy tắc “Result luôn tốt hơn Optional”.** Chọn theo thông tin mà bên gọi cần.

## 22. So sánh với `CompletableFuture.thenCompose`

Một hàm có thể trả kết quả tương lai:

```java
import java.util.concurrent.CompletableFuture;

CompletableFuture<String> sku =
        CompletableFuture.completedFuture("BOOK");
```

Nếu tiếp tục bằng phép biến đổi trực tiếp:

```java
CompletableFuture<Integer> length =
        sku.thenApply(String::length);
```

Nhưng nếu bước kế tiếp cũng trả future:

```java
// Hàm giả định đã được khai báo trong ứng dụng:
// CompletableFuture<Long> fetchPriceAsync(String sku)

CompletableFuture<CompletableFuture<Long>> nested =
        sku.thenApply(code -> fetchPriceAsync(code));
```

Ta thường muốn:

```java
CompletableFuture<Long> price =
        sku.thenCompose(code -> fetchPriceAsync(code));
```

Các đoạn dùng `fetchPriceAsync` là **phác họa**, không phải chương trình chạy độc lập. Quan hệ kiểu:

```text
CompletableFuture<A>
    + (A → CompletableFuture<B>)
        → CompletableFuture<B>
```

`thenCompose` là cách nối các bước có ngữ cảnh bất đồng bộ, gần vai trò của `Result.flatMap` nhưng có **ngữ nghĩa thời gian và thất bại khác**.

### 22.1. Failure của future không tự trở thành Result lỗi miền

`CompletableFuture` thường biểu diễn thất bại qua **exceptional completion**. `thenCompose` lan truyền trạng thái thất bại theo hợp đồng future, không tự biến `IOException` thành `UNKNOWN_SKU` hoặc `AMOUNT_OVERFLOW`.

Nếu muốn kết hợp cả hai tầng:

```text
CompletableFuture<Result<Quote>>
```

thì cần quyết định:

- Future thất bại do hạ tầng có được chuyển thành `Result.err`?
- Nếu có, chuyển ở boundary nào?
- Một `Result.err` có khiến future bị coi là exceptional completion không? Thông thường không; đó là một **giá trị thành công của future** mang kết quả lỗi miền.
- Khi timeout/hủy, có cần dừng tác vụ bên dưới hoặc bù trừ hiệu ứng không?

Đây là hai ngữ cảnh **lồng nhau có ý nghĩa**, không nên flatten tùy tiện.

### 22.2. Future không tự bảo đảm idempotency

Nếu callback tương tác bên ngoài bị retry, có thể xảy ra nhiều lần ghi. `thenCompose` chỉ nối sự phụ thuộc bất đồng bộ, không quản lý transaction, retry, quyền truy cập hay việc gửi thông báo **exactly once**.

## 23. So sánh với `Stream.flatMap`

`Stream.flatMap` nối một phần tử với một stream kết quả:

```java
import java.util.List;

List<List<String>> groups = List.of(
        List.of("BOOK", "PEN"),
        List.of("BAG")
);

List<String> all = groups.stream()
        .flatMap(List::stream)
        .toList();

// [BOOK, PEN, BAG]
```

Nó có kiểu gần với:

```text
Stream<A> + (A → Stream<B>) → Stream<B>
```

Ở đây ngữ cảnh là **nhiều giá trị**, không phải **thành công/thất bại**.

### 23.1. Không dùng flatten để làm mất lỗi đơn hàng

Ví dụ nguy hiểm:

```java
// Giả sử catalog.findPrice trả OptionalLong.
// Những SKU không tồn tại sẽ bị loại khỏi pipeline.
long total = lines.stream()
        .flatMapToLong(line ->
                catalog.findPrice(line.sku()).stream()
        )
        .sum();
```

Đây là phác họa, chưa xử lý số lượng và phép tính. Nó minh họa lỗi: nếu nghiệp vụ yêu cầu **mọi SKU phải được tính**, flatten Optional thành Stream có thể âm thầm bỏ SKU thiếu và trả một tổng nhỏ hơn thực tế.

Một phép biến đổi ngắn không phải lúc nào cũng **bảo toàn thông tin nghiệp vụ**. Nếu missing là lỗi, hãy dùng Result hoặc kiểm tra riêng thay vì lọc bỏ.

### 23.2. Lazy evaluation không giống Result tức thời

`Result.flatMap` tự định nghĩa trong bài **đánh giá callback ngay** khi đang ở `Ok`. `Stream.flatMap` là intermediate operation **lazy**, callback chạy khi pipeline được tiêu thụ theo hợp đồng Stream. Vì vậy không nên dựa vào số lần gọi callback Stream để ghi audit hoặc gửi email.

## 24. Fail-fast và tích lũy lỗi là hai chiến lược khác nhau

`Result.flatMap` như bài này có hành vi **dừng ở lỗi đầu tiên** theo đường xử lý.

Nhưng kiểm tra một form gồm:

- Email sai định dạng.
- Mật khẩu quá ngắn.
- Ngày sinh không hợp lệ.

có thể cần báo **tất cả lỗi độc lập trong một lần** để người dùng sửa hiệu quả.

Đó là động cơ cho **Validation/Applicative** thay vì dùng chuỗi Result fail-fast cho mọi kiểm tra.

### 24.1. So sánh

| Tiêu chí | `Result.flatMap` fail-fast | `Validation` tích lũy |
| --- | --- | --- |
| Bước sau phụ thuộc giá trị thành công của bước trước | **Phù hợp** | Chỉ khi có cách biểu diễn phụ thuộc rõ |
| Nhiều kiểm tra độc lập trên cùng dữ liệu | Chỉ trả lỗi đầu tiên theo thứ tự | Có thể trả tất cả lỗi |
| Lỗi được biểu diễn | Một `Problem` | Thường `List<Problem>` không rỗng |
| Thứ tự kiểm tra | Ảnh hưởng lỗi đầu tiên được thấy | Cần quy ước thứ tự lỗi trong danh sách |
| Hợp thành | `flatMap`/`bind` | `map`/`ap` hoặc các phép kết hợp applicative |
| Ví dụ | Parse SKU rồi tra giá rồi tính tiền | Kiểm tra độc lập email, tên, ngày sinh |

### 24.2. Không tích lũy được một bước phụ thuộc giá trị chưa có

Giả sử phải parse số lượng thành `int` trước khi tính thành tiền. Nếu parse thất bại, không có số lượng hợp lệ để chạy phép nhân. **Không thể tích lũy lỗi “overflow khi nhân” của một phép nhân không có đầu vào hợp lệ** mà không tự bịa một giá trị thay thế.

Có thể **tích lũy các kiểm tra độc lập trước**, sau đó đi vào pipeline fail-fast cho những bước phụ thuộc. Hai mô hình bổ sung cho nhau.

### 24.3. Tích lũy nhiều lỗi trong batch không đồng nghĩa từng dòng fail-fast

Với 1.000 dòng, có ít nhất hai quyết định khác nhau:

1. Trong **mỗi dòng**, dừng bước sau khi bước trước thất bại.
2. Ở **mức lô**, có tiếp tục xử lý các dòng còn lại để thu thập nhiều lỗi không?

Một thiết kế hợp lý có thể chạy mỗi dòng bằng `Result` fail-fast rồi thu thập `List<Result<ReceiptRow>>` theo từng vị trí, sau đó từ chối toàn bộ batch nếu có lỗi. Điều này **không biến Result của một dòng thành Applicative**, mà là chiến lược điều phối ở cấp danh sách.

## 25. Nối nhiều dòng kết quả: lựa chọn “sequence”

Giả sử:

```text
[
    Ok(ReceiptRow A),
    Err(INVALID_QUANTITY),
    Ok(ReceiptRow C)
]
```

Ta có hai hình dạng kết quả khác nhau:

```text
List<Result<ReceiptRow>>
```

và:

```text
Result<List<ReceiptRow>>
```

Chúng **không tương đương về thông tin**.

### 25.1. Giữ danh sách Result ở từng dòng

```text
List<Result<Row>>
```

giữ vị trí và kết quả của mọi dòng. Nó hữu ích khi:

- Cần báo lỗi theo dòng.
- Cho phép nhập một phần.
- Cần thống kê số dòng thành công/thất bại.
- Muốn hiển thị tất cả vấn đề đã phát hiện.

Nhưng nếu dữ liệu từ bên ngoài chứa thông tin nhạy cảm, cần chính sách giữ/log chi tiết phù hợp.

### 25.2. Gom thành một Result của cả danh sách

```text
Result<List<Row>>
```

thường biểu diễn chính sách:

- Thành công **chỉ khi mọi dòng hợp lệ**.
- Thất bại nếu gặp ít nhất một lỗi.

Một thao tác có thể gọi là `sequence` hoặc `traverse`. Nếu thực hiện **fail-fast**, nó sẽ dừng ở lỗi đầu tiên theo thứ tự duyệt. Nếu cần **tích lũy nhiều lỗi**, kiểu lỗi phải chứa nhiều `Problem` hoặc chuyển sang một chiến lược Validation.

### 25.3. Minh họa fail-fast sequence bằng giá trị

Một thuật toán minh họa có thể bắt đầu từ:

```text
Ok([])
```

rồi với từng `Result<Row>`:

```text
Ok(rows) + Ok(row) → Ok(rows + row)
Ok(rows) + Err(e)  → Err(e)
Err(e) + anything  → Err(e)
```

Khi có lỗi, không thêm những giá trị sau và không che lỗi cũ. Tuy nhiên, mỗi lần copy một danh sách dài chỉ để thêm một phần tử có thể tốn `O(n²)` tổng chi phí. Với batch lớn, một **builder mutable cục bộ**, kiểm tra fail-fast và freeze thành snapshot bất biến khi thành công có thể hiệu quả và vẫn giữ ngữ nghĩa giá trị.

## 26. Đừng gộp lỗi bằng cách trả mặc định thành công

Một anti-pattern:

```java
// Không khuyến nghị:
Result<Long> priceResult = lookupPrice(sku);

long price = priceResult.fold(
        found -> found,
        problem -> 0L
);
```

Đây là phác họa cho `Result<Long>` và `lookupPrice` thuộc một ứng dụng khác. Nếu SKU thiếu hoặc catalog lỗi mà ta đổi thành `0L`, hệ thống có thể lập báo giá **miễn phí giả**.

Điểm cốt lõi:

- **Fallback là một quyết định nghiệp vụ**, không phải mặc định của tất cả lỗi.
- Nếu cần fallback, định nghĩa **loại lỗi nào** cho phép fallback.
- Nếu lỗi có thể retry, nên làm điều đó tại boundary với chính sách.
- Nếu fallback ảnh hưởng tiền, bảo mật hoặc quyền lợi, cần test và audit.

### 26.1. `recover` có thể hữu ích nhưng phải có hợp đồng

Một thư viện Result có thể cung cấp:

```text
recover: Result<T> × (Problem → T) → T
orElse: Result<T> × T → T
mapError: Result<T,E1> × (E1 → E2) → Result<T,E2>
```

Các phép này **khác `flatMap`**:

- `flatMap` nối **đường thành công** bằng bước có thể thất bại.
- `recover` xử lý **đường lỗi** để tạo giá trị thay thế.
- `mapError` chỉ biến đổi thông tin lỗi, không xử lý giá trị thành công.

Một API có tên và hợp đồng cụ thể giúp người review biết khi nào **lỗi đã được thay bằng điều gì**. Không nên dùng `fold` để âm thầm “hợp thức hóa” mọi thất bại thành giá trị 0.

## 27. Biểu diễn tác dụng phụ đúng ranh giới

Trong bài, `PriceTable` là dữ liệu đã tồn tại trong bộ nhớ. Nhưng một ứng dụng thật có thể đọc catalog từ HTTP, JDBC hoặc tệp CSV.

Một kiến trúc điển hình:

```mermaid
flowchart TD
    A["HTTP request / input file"] --> B["Adapter: đọc và chuẩn bị dữ liệu"]
    B --> C["Snapshot bất biến"]
    C --> D["Core: normalize → parse → lookup → calculate"]
    D --> E{"Result?"}
    E -->|"Ok"| F["Shell: phản hồi/ghi kết quả"]
    E -->|"Err"| G["Shell: chuyển lỗi phù hợp"]
    B -. "Lỗi nguồn" .-> H["I/O boundary / retry / monitoring"]
```

### 27.1. Không gọi service ẩn bên trong mapper rồi nói pipeline thuần

```java
// Phác họa cần cân nhắc:
Result<PricedLine> price(RequestedLine request) {
    long value = repository.currentPrice(request.sku());
    return Result.ok(new PricedLine(
            request.sku(),
            request.quantity(),
            value
    ));
}
```

Hàm này trả `Result` nhưng **có tác dụng phụ đọc nguồn** và phụ thuộc trạng thái database, thời điểm, transaction và lỗi kết nối. `Result` chỉ là **hình dạng giá trị trả về**, không chứng minh tính thuần.

Một cách rõ hơn là:

```text
Shell:
    tải bảng giá / snapshot / quy tắc
Core:
    process(raw, immutablePriceTable) → Result<ReceiptRow>
Shell:
    lưu/hiển thị/phản hồi
```

### 27.2. Có thể mô hình hóa lỗi hạ tầng thành Result nếu cần

Nếu use case muốn thể hiện mọi lỗi trong một pipeline có tên, adapter có thể trả:

```text
Result<PriceSnapshot>
    ├─ Ok(snapshot)
    └─ Err(SOURCE_UNAVAILABLE)
```

Bên trong core vẫn có thể dùng một `Problem` chung hoặc kiểu lỗi tường minh. Nhưng phải quyết định **timeout, cancellation, retry và việc giữ nguyên nguyên nhân** thay vì biến tất cả thành `UNKNOWN_SKU`.

### 27.3. Không chạy I/O trong callback có thể bị gọi lại

Một số API có thể **gọi lại updater** khi có cạnh tranh, ví dụ `AtomicReference.updateAndGet`. Nếu callback chứa gửi email, trừ tiền hoặc ghi DB, có thể phát sinh effect nhiều lần ngay cả khi chỉ một cập nhật state cuối cùng được công bố.

`flatMap` của Result trong bài không tự retry, nhưng khi một pipeline được đặt trong **cơ chế retry bên ngoài**, toàn bộ callback có thể được thực thi lại. Vì vậy giữ core thuần vẫn là một thiết kế quan trọng để tránh nhân đôi effect ngoài hệ thống.

## 28. Không lạm dụng `Result<Result<T>>` hoặc wrapper nhiều tầng

Nếu một pipeline có:

```text
Optional<Result<Optional<Result<Quote>>>>
```

người đọc phải liên tục hỏi:

- Optional ngoài empty nghĩa là gì?
- Result đầu thất bại có khác Result sau thất bại không?
- Optional trong empty nghĩa là SKU không tìm thấy hay chưa chạy?
- Lỗi ở bước nào được retry?

Đôi khi nhiều ngữ cảnh lồng nhau **thật sự cần thiết** — ví dụ kết quả có thể đến sau hoặc một API có ba trạng thái độc lập. Nhưng khi một wrapper chỉ xuất hiện vì lạm dụng `map` hoặc vì tránh đặt tên miền, hãy thiết kế lại.

### 28.1. Đặt tên cho trạng thái miền

Thay vì `Optional<Result<Optional<Quote>>>` không có hợp đồng, có thể dùng:

```java
sealed interface QuoteState
        permits NotRequested, Ready, Rejected {}

record NotRequested() implements QuoteState {}

record Ready(Quote quote) implements QuoteState {}

record Rejected(QuoteProblem problem)
        implements QuoteState {}
```

Đây là phác họa với `Quote` và `QuoteProblem` do ứng dụng định nghĩa. Các tên có ý nghĩa rõ giúp người đọc biết **các trạng thái nào được phép xuất hiện**. Không nhất thiết phải tạo sealed hierarchy khi chỉ có đúng hai nhánh có/không.

### 28.2. `Result` không thay thế quy tắc nghiệp vụ

Một kiểu Result linh hoạt có thể chứa bất kỳ lỗi nào, nhưng vẫn phải đặt câu hỏi:

- SKU không có trong catalog có được nhập hàng không?
- Giá 0 VND là hợp lệ hay cảnh báo?
- Nếu lỗi một dòng, toàn bộ lô bị từ chối hay có thể nhập một phần?
- Nếu lỗi nguồn, có retry không?
- Nếu vượt giới hạn, nên chuyển sang `BigInteger` hay từ chối?

Kiểu dữ liệu chỉ giúp **biểu diễn những quyết định ấy rõ**, chứ không tự quyết định thay nghiệp vụ.

## 29. Cách review một pipeline có thể thất bại

Khi gặp:

```java
return normalize(raw)
        .flatMap(this::parse)
        .flatMap(this::lookup)
        .flatMap(this::calculate)
        .map(this::render);
```

hãy hỏi theo thứ tự:

1. `normalize` có kiểm tra input thô đúng không?
2. `parse` có trả Result lỗi mà không ném những exception dự kiến ra ngoài không?
3. `lookup` có thực sự là phép tính trên snapshot, hay gọi database ẩn?
4. `calculate` có dùng số học chính xác và đúng đơn vị không?
5. `render` có chỉ tạo giá trị hay gửi thông báo?
6. Khi lỗi xuất hiện, `flatMap` có **giữ nguyên lỗi và dừng callback sau**?
7. Khi mọi thứ thành công, kiểu cuối có đúng `Result<ReceiptRow>`?
8. Người đọc có thể chỉ ra nguyên nhân lỗi bằng mã và vị trí không?
9. Có wrapper lồng nào xuất hiện chỉ vì `map` thay `flatMap`?
10. Quyết định fallback/retry có được phê duyệt và kiểm thử không?

Một chuỗi ngắn không tự chứng minh thiết kế tốt. **Các hợp đồng của từng bước** vẫn quyết định độ tin cậy.

## 30. So sánh các cách tổ chức control flow

| Cách viết | Phù hợp khi | Điểm cần cảnh giác |
| --- | --- | --- |
| `if/else` tường minh | Ít nhánh, cần đọc nguyên nhân rõ | Dễ lặp logic khi nhiều bước giống nhau |
| `try/catch` tại boundary | Gọi API/parse có exception được dự kiến | Bắt quá rộng có thể che bug |
| `Optional.flatMap` | Chỉ cần có/không | Mất mã lỗi |
| `Result.flatMap` | Bước phụ thuộc nhau và cần giữ lỗi đầu | Fail-fast, không tích lũy mọi lỗi |
| `Validation` | Nhiều kiểm tra độc lập cần mọi lỗi | Không tự cung cấp giá trị cho bước phụ thuộc đã thất bại |
| `CompletableFuture.thenCompose` | Bước bất đồng bộ trả future | Timeout, executor, cancellation riêng |
| `Stream.flatMap` | Mỗi phần tử có nhiều/không có phần tử kết quả | Có thể mất vị trí/lỗi nếu flatten bừa |
| Kiểu trạng thái miền chuyên biệt | Có các trạng thái nghiệp vụ độc lập | Cần đặt tên/invariant rõ |
| Hợp thành Kleisli `thenResult` | Nhiều hàm `A→Result<B>` cần nối/tái sử dụng | Tránh abstraction generic quá mức khi chỉ có vài bước |

Không có một toán tử tối ưu cho tất cả tình huống. **Hình dạng kết quả và thông tin cần bảo toàn** quyết định cách nối.

## 31. Những nhầm lẫn thường gặp

**“`Function.andThen` tự hiểu `Result`.”** Không. Nó nối kiểu trả về trực tiếp; `Result<B>` không phải `B`.

**“Một bước có thể lỗi nên dùng `map` thay `flatMap`.”** Sai khi callback đã trả Result; `map` tạo `Result<Result<T>>`.

**“Mọi `map` đều nên chuyển thành `flatMap`.”** Không. Nếu callback trả giá trị trực tiếp, `map` rõ hơn.

**“`flatMap` luôn biểu diễn lỗi.”** Không. `Stream.flatMap` biểu diễn việc nối nhiều phần tử, `Optional.flatMap` biểu diễn có/không, `Result.flatMap` biểu diễn thành công/thất bại.

**“Nhánh `Err` vẫn cần chạy bước sau để lấy giá trị mặc định.”** Không theo hợp đồng fail-fast. Fallback là thao tác xử lý lỗi riêng và có chính sách.

**“`Err(INVALID_QUANTITY)` có thể đổi thành `Err(UNKNOWN_SKU)` vì đều là lỗi.”** Không nếu caller cần nguyên nhân gốc. Phải giữ hoặc chuyển có chủ đích.

**“Một kiểu lỗi String là đủ cho mọi ứng dụng.”** Có thể quá ít khi cần máy phân loại/retry/tạo phản hồi theo loại lỗi.

**“Result tự bắt mọi exception.”** Không. Ví dụ này bắt hẹp ở những bước có lỗi dự kiến; mapper bị lỗi ngoài hợp đồng vẫn ném exception.

**“Có Result nghĩa là code thuần.”** Không. Callback có thể đọc DB, ghi file hoặc capture trạng thái mutable.

**“`Result.flatMap` nhất thiết lazy.”** Không. Trong demo, callback trên `Ok` chạy ngay khi gọi `flatMap`.

**“Monad là một framework bắt buộc phải cài.”** Không. Những luật `map`/`flatMap` giúp suy luận; một sealed result đơn giản hoặc phân nhánh tường minh có thể đủ.

**“Luật kết hợp cho phép đảo thứ tự các bước.”** Không. Chỉ đổi cách nhóm, giữ quan hệ phụ thuộc dữ liệu.

**“Result fail-fast sẽ báo tất cả lỗi của form.”** Không. Nó giữ lỗi đầu tiên trên đường xử lý; Validation mới hướng tới tích lũy lỗi độc lập.

**“Nếu parse số lượng thất bại vẫn có thể biết chắc lỗi overflow khi tính tiền.”** Không nếu không có giá trị quantity hợp lệ. Không được bịa giá trị để tiếp tục.

**“Dùng `Optional.empty()` cho timeout và not-found là giống nhau.”** Không. Nó làm mất khả năng chọn retry hoặc sửa input.

**“`CompletableFuture.thenCompose` bảo đảm gửi đúng một lần.”** Không. Nó chỉ nối bước bất đồng bộ; transaction và idempotency là trách nhiệm khác.

**“Có `Result<List<T>>` cũng giữ vị trí từng dòng lỗi như `List<Result<T>>`.”** Không nếu kiểu lỗi chỉ có một Problem.

**“Một record `PriceTable` bất biến có nghĩa giá từ client đáng tin.”** Không. Nguồn giá có thẩm quyền và chính sách phiên bản cần được xác định.

**“Một callback trả null nên tự động coi là lỗi SKU không tồn tại.”** Không. Trả null trái hợp đồng là vấn đề khác với một Result lỗi miền có tên.

**“Mọi layer Optional/Result/Future đều phải flatten.”** Không nếu hai ngữ cảnh có ý nghĩa độc lập. Cần hiểu thông tin gì sẽ mất trước khi flatten.

**“Càng nhiều `flatMap` càng functional hơn.”** Không. Mục tiêu là quản lý dữ liệu và lỗi rõ, không phải độ dài chuỗi toán tử.

**“Lỗi đã là dữ liệu nên không cần log/tracing.”** Không. Vẫn cần quan sát ở boundary với quy tắc bảo vệ thông tin nhạy cảm và correlation ID phù hợp.

## 32. Checklist hoàn thành bài

- [ ] Tôi phân biệt được `A→B` và `A→Result<B>`.
- [ ] Tôi giải thích được vì sao hai hàm trả Result không nối trực tiếp bằng `andThen` thông thường.
- [ ] Tôi chọn `map` khi callback trả giá trị trực tiếp.
- [ ] Tôi chọn `flatMap` khi callback trả giá trị cùng ngữ cảnh.
- [ ] Tôi biết `Err` phải giữ nguyên lỗi và không gọi callback sau theo hợp đồng fail-fast.
- [ ] Tôi có mã lỗi rõ ràng cho input sai, SKU không có và overflow.
- [ ] Tôi không dùng `Optional.empty()` để che lỗi hạ tầng cần phân biệt.
- [ ] Tôi biết `Result` không tự catch mọi exception, và biết loại exception nào cần chuyển ở boundary.
- [ ] Tôi biết `fold` dùng để xử lý cả hai nhánh, có thể thuần hoặc có hiệu ứng tùy callback.
- [ ] Tôi có thể nối `A→Result<B>` với `B→Result<C>` qua Kleisli composition.
- [ ] Tôi hiểu luật left identity, right identity và associativity trên miền callback có hợp đồng.
- [ ] Tôi không nhầm tính kết hợp với đảo thứ tự.
- [ ] Tôi phân biệt `Optional.flatMap`, `Result.flatMap`, `Stream.flatMap` và `thenCompose`.
- [ ] Tôi biết khi nào cần fail-fast và khi nào cần Validation tích lũy lỗi.
- [ ] Tôi biết khác biệt giữa `List<Result<T>>` và `Result<List<T>>`.
- [ ] Tôi không tạo wrapper lồng chỉ vì dùng `map` sai.
- [ ] Tôi để I/O, transaction và retry ở nơi có quyền sở hữu rõ.
- [ ] Tôi có test kiểm tra **bước sau không chạy trên lỗi** và **mã lỗi không thay đổi**.
- [ ] Tôi có test cho overflow, null callback, dữ liệu bất biến và đường thành công.
- [ ] Tôi có thể giải thích pipeline bằng **kiểu đầu vào/đầu ra của từng bước**.

## 33. Bài tập vận dụng

### Bài 1 — Tìm ranh giới kiểu

Cho:

```text
parse: String → Result<Integer>
price: Integer → Result<Long>
label: Long → String
```

Vì sao `parse.andThen(price)` không thể nối trực tiếp? Viết biểu thức đúng bằng `flatMap` hoặc hàm Kleisli nhận hai bước.

### Bài 2 — Chọn `map` hay `flatMap`

Giả sử `r:Result<Integer>`. Hãy xác định kiểu kết quả của:

```java
r.map(n -> n * 2)
r.map(n -> Result.ok(n * 2))
r.flatMap(n -> Result.ok(n * 2))
```

Biểu thức nào tạo `Result<Result<Integer>>`?

### Bài 3 — Vẽ đường lỗi

Tạo `Err(INVALID_QUANTITY)` rồi nối qua ba phép `flatMap`. Vẽ sơ đồ callback nào **không được gọi**, mã lỗi cuối cùng là gì và vì sao.

### Bài 4 — Phân biệt ba lỗi độc lập

Dùng `FailureCompositionDemo` để chạy:

- `RawOrderLine("BAD SKU", "2")`.
- `RawOrderLine("BOOK", "two")`.
- `RawOrderLine("BAG", "1")`.

Lỗi xuất hiện ở bước nào? Hãy viết test bảo đảm các mã lỗi không bị chuyển về cùng một lỗi chung.

### Bài 5 — Overflow

Thêm `"GOLD" → Long.MAX_VALUE` vào bảng giá, xử lý quantity `2` và kiểm tra `AMOUNT_OVERFLOW`. Vì sao `Math.multiplyExact` tốt hơn `price * quantity` không kiểm tra trong ví dụ tiền VND?

### Bài 6 — Null callback

Dùng:

```java
Result.ok(3).map(n -> null)
Result.ok(3).flatMap(n -> null)
```

Mô tả hành vi của implementation bài học. Vì sao nó không trả `UNKNOWN_SKU` hay một kiểu lỗi dữ liệu chung?

### Bài 7 — Tạo `thenResult`

Từ hai hàm `A→Result<B>`, `B→Result<C>`, viết một generic helper trả `A→Result<C>`. Nêu điều kiện để gộp hai helper này theo luật kết hợp.

### Bài 8 — Hai đường biểu diễn tương đương

Chạy `process(raw, prices)` và `buildPipeline(prices).apply(raw)` trên một dòng hợp lệ, một dòng sai quantity và một dòng không có SKU. Kiểm tra bằng `assertEquals`, không so sánh hai object `Function` bằng identity.

### Bài 9 — Viết kiểm thử fail-fast

Tạo một Result lỗi và một callback làm tăng `AtomicInteger` trong test. Gọi `flatMap` và xác nhận counter vẫn bằng 0. Lý giải tại sao đây là test quan trọng ngoài việc so sánh `Err`.

### Bài 10 — Chuyển hẳn lỗi thành dữ liệu

Một API cũ ném `NumberFormatException` khi parse quantity. Viết một bước `parseQuantity` trả `Result<Integer>` với mã `INVALID_QUANTITY`, nhưng không catch mọi `Throwable`. Giải thích ranh giới lỗi dự kiến và bug.

### Bài 11 — Lỗi nào được fallback?

Một hệ thống muốn dùng đơn giá cũ khi nguồn catalog timeout nhưng **không** muốn fallback khi SKU không tồn tại. Thiết kế kiểu lỗi và chính sách xử lý phù hợp. Tại sao không nên dùng một nhánh `Optional.empty()` cho cả hai?

### Bài 12 — Luật left identity

Với một hàm thuần `f(n)` trả `Ok(n+3)` khi hợp lệ, so sánh:

```text
Result.ok(7).flatMap(f)
f(7)
```

Viết test cho cả nhánh `f` trả lỗi.

### Bài 13 — Luật right identity

Dùng một `Ok(7)` và một `Err(INVALID_SKU)`. Kiểm tra:

```text
r.flatMap(Result::ok) = r
```

Vì sao tính bằng nhau ở đây là **theo giá trị Result**, không phải `==` của object?

### Bài 14 — Luật kết hợp

Tạo hai hàm thuần `f:Integer→Result<Integer>` và `g:Integer→Result<Integer>`. So sánh:

```text
r.flatMap(f).flatMap(g)

r.flatMap(n -> f(n).flatMap(g))
```

Thử với r thành công và r thất bại. Giải thích tại sao đổi thứ tự `g`/`f` là bài toán khác.

### Bài 15 — Chọn Optional hay Result

Một hàm tìm biệt danh khách hàng có thể trả empty bình thường. Một hàm tính báo giá có thể lỗi do quantity, SKU và overflow. Với mỗi hàm, chọn `Optional` hoặc `Result` và giải thích mức thông tin cần giữ.

### Bài 16 — Ba trạng thái không thể flatten tùy tiện

Một `Optional<Optional<String>>` biểu diễn: chưa cấu hình, đã cấu hình nhưng rỗng, đã cấu hình có giá trị. Nếu flatten thành `Optional<String>`, trạng thái nào bị gộp? Hãy đề xuất một sealed type có tên rõ.

### Bài 17 — Mô hình Validation

Một form có email sai, mật khẩu ngắn và ngày sinh không hợp lệ. Thiết kế kiểu `Validation<List<Problem>,User>` để trả nhiều lỗi độc lập. Chỉ ra điểm nào vẫn phải đợi giá trị hợp lệ trước khi có thể chạy bước tiếp.

### Bài 18 — Sequence danh sách

Cho:

```text
[Ok(A), Err(BAD_ROW), Ok(C)]
```

So sánh ý nghĩa của `List<Result<T>>` với `Result<List<T>>`. Chính sách nhập **một phần** cần loại nào? Chính sách **all-or-nothing** cần điều kiện gì?

### Bài 19 — Future lồng nhau

Giả sử `fetchAsync(id)` trả `CompletableFuture<Customer>`. Xác định kiểu của:

```java
future.thenApply(this::fetchAsync)
future.thenCompose(this::fetchAsync)
```

Tại sao hai expression không tự xử lý retry, timeout, cancellation hay giao dịch trùng?

### Bài 20 — Hai ngữ cảnh độc lập

Một workflow trả `CompletableFuture<Result<Quote>>`. Hãy giải thích nhánh future exceptional completion khác `Result.err(UNKNOWN_SKU)` thế nào. Khi nào nên chuyển lỗi future thành lỗi ứng dụng có tên, và tại boundary nào?

### Bài 21 — Stream flatten làm mất dữ liệu

Một chương trình dùng `flatMap(Optional::stream)` để bỏ qua những SKU không có giá, sau đó tính tổng. Nếu người dùng đặt ba SKU mà một SKU thiếu, vì sao kết quả có thể sai? Viết lại theo chính sách từ chối toàn bộ đơn.

### Bài 22 — Refactor mapper có side effect

Một `Result.flatMap` gọi repository và ghi log. Hãy phân tích callback này có còn thuần không, lỗi I/O nào có thể bị che và cách tách một snapshot/adapter khỏi lõi tính toán.

### Bài 23 — Bổ sung thông tin lỗi

Thêm `rowNumber` vào `Problem` khi xử lý CSV nhiều dòng. Hãy thiết kế hàm `mapError` hoặc cách bọc lỗi ở cấp lô mà **giữ nguyên `ErrorCode` gốc**, không vô tình biến mọi lỗi thành `BAD_ROW`.

### Bài 24 — Nâng cấp bảng giá

Hiện `PriceTable` dùng `Map.copyOf`. Viết test sửa map nguồn sau khi tạo PriceTable và xác nhận kết quả không đổi. Nếu bảng giá chứa `MutablePrice` thay vì `Long`, cần defensive copy hoặc kiểu dữ liệu nào?

### Bài 25 — Thiết kế API kháng lỗi

Một đội muốn thay tất cả lỗi bằng `Optional.empty()` để bớt phân nhánh. Viết nhận xét code review chỉ ra tác động tới retry, customer support, audit, mã lỗi giao diện và lỗi tài chính.

### Bài 26 — Đo chi phí abstraction

Với hàng triệu dòng, so sánh chương trình xử lý bằng một chuỗi `Result.flatMap` với một vòng lặp kiểm tra lỗi rõ ràng. Đề xuất benchmark đo allocation, throughput và memory. Vì sao không nên bỏ hợp đồng lỗi để tối ưu khi chưa có bằng chứng?

### Bài 27 — Một refactor đa bước

Chọn một luồng cũ:

```text
validate → lookup → calculate → render
```

đang dùng nhiều `try/catch` và giá trị `null`. Lập kế hoạch:

1. Phân loại lỗi và trạng thái cần giữ.
2. Đặt kiểu giá trị bất biến cho từng bước.
3. Chuyển lỗi dự kiến thành Result ở đúng boundary.
4. Dùng `map`/`flatMap` theo chữ ký.
5. Viết regression tests cho nhánh thành công và mọi lỗi.
6. Kiểm tra callback thuần và không có I/O ẩn.
7. Đo hiệu năng sau khi tính đúng được bảo vệ.

### Bài 28 — Giải thích Monad ở mức mô hình

Không cần viết framework. Dùng `Result.ok` và `flatMap` để diễn đạt ba luật identity/associativity bằng lời và công thức. Giải thích điều gì làm chúng hữu ích cho việc hợp thành những bước có thể thất bại, và những điều kiện thực tế nào khiến refactor Java cần thận trọng.

### Câu hỏi tự kiểm tra

**Tại sao `f:A→Result<B>` và `g:B→Result<C>` cần một phép nối riêng, thay vì chỉ viết `f.andThen(g)`?**

**Vì `f` trả `Result<B>`, không phải một `B` trực tiếp.** `g` chỉ biết xử lý `B`. Phép nối như `flatMap`/Kleisli composition phải kiểm tra ngữ cảnh: nếu `f` trả `Ok(b)` thì gọi `g(b)`; nếu `f` trả `Err(e)` thì giữ nguyên lỗi và không gọi `g`. Kết quả cuối là **`Result<C>`**, không phải `Result<Result<C>>` và cũng không làm mất lý do thất bại.

## 34. Tổng kết

**Hợp thành có thể thất bại** mở rộng tư duy từ “đầu ra của hàm này là đầu vào của hàm sau” sang “đầu ra của hàm này còn chứa **một ngữ cảnh phải được hiểu và bảo toàn**”.

Năm nguyên tắc cần giữ:

1. **Đọc đúng kiểu.** `A→Result<B>` không nối trực tiếp với `B→Result<C>` bằng `Function.andThen` thông thường. Phép nối cần hiểu cấu trúc `Result`.
2. **Dùng `map` và `flatMap` theo đầu ra của callback.** `map` dành cho phép biến đổi `A→B`, còn `flatMap` dành cho bước `A→Result<B>`. Điều này tránh tầng bọc thừa và giữ đường lỗi thống nhất.
3. **Giữ ngữ nghĩa thất bại.** Nhánh `Err` phải mang nguyên nhân đã được mô hình hóa, không gọi các bước phụ thuộc sau và không tự đổi lỗi thành giá trị mặc định hoặc mã lỗi chung.
4. **Phân biệt các ngữ cảnh.** `Optional` biểu diễn có/không, `Result` biểu diễn thành công/thất bại, `CompletableFuture` mang thêm chiều bất đồng bộ, `Stream` xử lý nhiều giá trị. `flatMap` hay `thenCompose` không có một ý nghĩa “loại bỏ wrapper” vô điều kiện.
5. **Giữ tác dụng phụ đúng chỗ.** Bảng giá snapshot, kiểm tra số học và phép dựng kết quả có thể ở lõi thuần. Việc gọi I/O, xử lý timeout, retry, lưu/ghi/audit thuộc các ranh giới cần hợp đồng riêng. `Result` không tự biến một phép đọc database thành hàm thuần.

Các luật đồng nhất và kết hợp của `flatMap` cho ta một ngôn ngữ để suy luận về **nối các bước phụ thuộc mà không phải kiểm tra lỗi thủ công sau mỗi dòng**. Nhưng không cần chạy theo cú pháp dài nhất: khi nhánh nghiệp vụ, loại lỗi hoặc hiệu ứng trở nên phức tạp, một kiểu miền có tên và một đoạn điều phối tường minh có thể dễ đọc hơn.

Kết quả mong muốn của bài là có thể nhìn một chuỗi:

```java
normalize(raw)
    .flatMap(this::parse)
    .flatMap(this::lookup)
    .flatMap(this::calculate)
    .map(this::render);
```

và giải thích được **kiểu dữ liệu ở từng bước, thứ tự chạy, nhánh nào dừng, lỗi nào được giữ và vì sao bước cuối dùng `map`**. Đó là nền tảng thực dụng để học sâu hơn về Functor, Applicative, Monad và cách thiết kế phần mềm đáng tin cậy với lập trình hàm.
