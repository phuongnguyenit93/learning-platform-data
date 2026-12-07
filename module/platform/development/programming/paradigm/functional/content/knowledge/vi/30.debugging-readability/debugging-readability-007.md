# Giữ thông tin lỗi, ngữ cảnh dữ liệu và vị trí thất bại

Trong một pipeline xử lý dữ liệu, lỗi có thể xuất hiện rất xa nơi chúng được quan sát: một bản ghi ở dòng 418 của tệp nhập, trường `quantity` không hợp lệ, sau đó qua nhiều phép `map`, `filter`, `flatMap` hoặc xử lý bất đồng bộ. Nếu chương trình chỉ còn một `null`, `Optional.empty()`, thông báo “Invalid input” hoặc stack trace của một exception bị bọc sai cách, người vận hành phải đoán **dữ liệu nào hỏng, ở bước nào và vì sao**.

Giữ thông tin lỗi không có nghĩa là log mọi giá trị ở mọi stage. Một thiết kế tốt cần **vừa đủ ngữ cảnh để chẩn đoán**, không làm mất nguyên nhân gốc, không làm sai ý nghĩa của kết quả và không vô tình ghi dữ liệu nhạy cảm. Đặc biệt trong phong cách lập trình hàm, chúng ta thường biểu diễn phép tính thành chuỗi biến đổi nhỏ; bởi vậy cần thiết kế **đường truyền ngữ cảnh lỗi** chặt chẽ như đường truyền dữ liệu thành công.

Bài thuộc chương **Gỡ lỗi và khả năng đọc** của module **FUNCTIONAL_PROGRAMMING**, với mục tiêu chung là hiểu hàm thuần, dữ liệu bất biến, hàm bậc cao, hợp thành, đệ quy, lazy evaluation, Functor/Monad và giới hạn của side effect trong thiết kế phần mềm. Nội dung sử dụng **Java 17** để minh họa, đồng thời liên hệ những ý tưởng phổ quát như `Result/Either`, `Validation`, *provenance*, *correlation ID* và *functional core – imperative shell*.

**Sau bài học**, bạn có thể: phân biệt vắng mặt hợp lệ với lỗi; lưu mã lỗi, nguồn, vị trí và đường dẫn trường; truyền lỗi qua `map`/`flatMap` mà không vứt thông tin; chọn fail-fast hoặc tích lũy lỗi; giữ `cause`/stack trace tại biên I/O; gỡ lỗi Stream lười hoặc chạy song song; xây một ví dụ Java 17 hoàn chỉnh xử lý dữ liệu nhập có vị trí thất bại; và viết kiểm thử chứng minh lỗi còn đủ ngữ cảnh.

> **Trọng tâm:** Một lỗi hữu ích trả lời được **“điều gì thất bại?”, “tại bước nào?”, “trên bản ghi/trường nào?”, “nguyên nhân thuộc loại nào?”**. Không cần đưa toàn bộ payload, bí mật hay thông tin cá nhân vào exception để trả lời bốn câu hỏi đó.

## 1. Tại sao lỗi “mất vị trí” trong một pipeline?

Giả sử ứng dụng đọc nhiều dòng dữ liệu và tính tổng tiền:

~~~text
Tệp import
  |
  +-- dòng 101: O-01,2,12000
  +-- dòng 102: O-02,abc,12000   <-- lỗi ở quantity
  +-- dòng 103: O-03,1,9000
  |
  v
parse -> validate -> calculate -> group -> persist
                                           |
                                           v
                                    "Invalid number"
~~~

Nếu lời báo chỉ là `Invalid number`, ta không biết lỗi ở dòng 102, ở cột quantity hay trong một phép tính khác. Người sử dụng có thể phải chạy lại toàn bộ quá trình nhập, trong khi đội phát triển phải dò log để ghép các manh mối.

Một phản ví dụ tối giản:

~~~java
import java.util.List;

List<String> quantities = List.of("2", "abc", "1");

int sum = quantities.stream()
        .mapToInt(Integer::parseInt)
        .sum();

// Ném NumberFormatException cho "abc" tại terminal operation.
// Thông báo riêng lẻ không nói nguồn tệp/dòng nhập.
~~~

Exception có stack trace, nhưng stack trace cho thấy **đường thực thi Java**, không tự biết “dòng 102 của tệp nguồn” nếu ta chưa đưa thông tin ấy vào chương trình.

Đó là hai hệ tọa độ khác nhau:

| Tọa độ | Ví dụ | Dùng để |
| --- | --- | --- |
| **Vị trí trong mã** | `OrderParser.parseQuantity(OrderParser.java:48)` | Xác định nơi chương trình ném/lan truyền lỗi |
| **Vị trí trong dữ liệu** | `upload-17 / line 102 / quantity` | Xác định dữ liệu gây lỗi |
| **Bước xử lý** | `parse.quantity` hoặc `validate.price` | Xác định quy tắc/thao tác thất bại |
| **Ngữ cảnh thực thi** | `requestId` / `traceId` | Liên hệ nhiều log hoặc service trong một yêu cầu |

Một thiết kế có thể cần một hoặc nhiều loại tọa độ. Đừng giả định *stack trace* thay thế được *data provenance*.

## 2. Ngữ cảnh lỗi phải đi cùng dữ liệu từ sớm

Khi đã đọc một dòng, hãy gắn thông tin nguồn trước khi chuyển đổi:

~~~java
record SourceLine(
        String sourceAlias,
        long lineNumber,
        String text
) {}
~~~

~~~java
SourceLine line = new SourceLine(
        "import-2026-12-07",
        102L,
        "O-02,abc,12000"
);
~~~

`SourceLine` giữ **nguồn và số dòng** mà ta có thể mang qua pipeline. Tên `sourceAlias` có thể là mã upload do hệ thống cấp, tránh sử dụng trực tiếp đường dẫn chứa tên người dùng hoặc token.

Nếu chỉ đọc `String text` rồi map sang kiểu khác mà không giữ số dòng, thông tin nguồn sẽ bị mất trước khi lỗi xảy ra. Việc bổ sung “dòng số mấy?” ở cuối pipeline thường không đáng tin, đặc biệt khi đã lọc, ghép, sắp xếp hoặc chạy song song.

Trong Java, có thể tạo vị trí ổn định khi còn danh sách nguồn:

~~~java
import java.util.List;
import java.util.stream.IntStream;

List<String> rows = List.of(
        "O-01,2,12000",
        "O-02,abc,12000",
        "O-03,1,9000"
);

List<SourceLine> indexed = IntStream
        .range(0, rows.size())
        .mapToObj(i -> new SourceLine(
                "upload-17",
                i + 1L, // 1-based; điều chỉnh theo header nếu cần.
                rows.get(i)
        ))
        .toList();
~~~

Nếu tệp có một dòng header, có thể định nghĩa dữ liệu đầu tiên bắt đầu tại dòng 2. Quan trọng là **vị trí được quy định rõ**, không tự suy ra một “dòng lỗi” mới sau những phép `filter` làm thay đổi chỉ số phần tử.

## 3. Vắng mặt, dữ liệu sai và sự cố hạ tầng không cùng nghĩa

Một API đáng đọc cần phân biệt ít nhất ba tình huống:

1. **Vắng mặt hợp lệ:** tra một nickname tùy chọn không có giá trị; việc thiếu là một trạng thái bình thường.
2. **Dữ liệu sai:** quantity là chữ `"abc"`; dữ liệu đã được cung cấp nhưng không đáp ứng hợp đồng.
3. **Sự cố hệ thống:** đọc file thất bại, database timeout hoặc service bị từ chối kết nối.

Các kiểu mô hình hóa thường dùng:

| Tình huống | Kiểu biểu diễn phù hợp | Điều không nên làm |
| --- | --- | --- |
| Kết quả có thể không tồn tại và đó là bình thường | `Optional<T>` / `Option<T>` | Dùng exception chỉ để báo thiếu |
| Input có lỗi cần báo chi tiết | `Result<T,E>` / `Either<E,T>` | Đổi mọi lỗi thành `Optional.empty()` |
| Nhiều trường độc lập cùng sai | `Validation<List<E>,T>` | Chỉ giữ lỗi cuối cùng nếu cần báo tất cả |
| Lỗi I/O có stack/cause | Exception có cause hoặc typed infrastructure error | Bỏ cause khi bọc hoặc ghi đè thông điệp |
| Hệ thống không thể tiếp tục | Exception/giới hạn lỗi phù hợp | Nuốt lỗi và giả thành success |

Phản ví dụ dễ mất thông tin:

~~~java
import java.util.Optional;

static Optional<Integer> parseQuantityBad(String raw) {
    try {
        return Optional.of(Integer.parseInt(raw));
    } catch (NumberFormatException ignored) {
        return Optional.empty();
    }
}
~~~

Với một trường *bắt buộc*, kết quả `empty` không cho biết: thiếu field, sai số, quá giới hạn `int`, lỗi ở bản ghi nào, hoặc caller có cố ý bỏ giá trị. Nếu đó là API dành riêng cho phép thử “có parse được hay không?” thì `Optional` có thể chấp nhận, nhưng **không đủ** cho một pipeline nhập dữ liệu cần trả phản hồi lỗi.

## 4. Giữ “điều gì – ở đâu – vì sao – khi nào” bằng dữ liệu có kiểu

Một kiểu lỗi ứng dụng có thể gồm:

~~~java
enum ErrorCode {
    MISSING_FIELD,
    INVALID_INTEGER,
    OUT_OF_RANGE,
    AMOUNT_OVERFLOW
}

record FailureLocation(
        String sourceAlias,
        long lineNumber,
        String recordId,
        String stage,
        String field
) {}

record ValidationIssue(
        ErrorCode code,
        FailureLocation location,
        String safeMessage
) {}
~~~

Cấu trúc ấy giúp hiển thị một lỗi như:

~~~text
code   = INVALID_INTEGER
source = upload-17
line   = 102
record = O-02
stage  = parse.quantity
field  = quantity
detail = "Quantity phải là số nguyên"
~~~

Một số nguyên tắc:

- **Error code** ổn định hơn so với việc phân loại bằng chuỗi message.
- **Stage** là nhãn ngữ nghĩa của bước: `parse.quantity`, `validate.order`, `calculate.total`.
- **Field path** chỉ tới trường có nghĩa: `items[3].quantity`, `billing.address.zip`.
- **Data location** nên là tọa độ ổn định từ nguồn: số dòng, ID record, JSON Pointer, event offset...
- **Safe message** chỉ chứa nội dung được phép hiển thị; không tự động ghép toàn bộ input.
- **Stack trace/cause** (nếu có) nên được giữ riêng cho lỗi kỹ thuật cần truy vết.

Không nhất thiết mọi loại lỗi đều có đủ các trường. Một lỗi hết hạn toàn bộ request có thể không gắn với field cụ thể; một lỗi parse CSV có line và column; một lỗi database cần operation và trace. Có thể dùng `Optional<String>` hoặc các biến thể lỗi riêng thay vì buộc mọi chỗ dùng chuỗi giả `"unknown"`.

## 5. Định nghĩa “vị trí” theo từng loại dữ liệu

| Nguồn dữ liệu | Định danh vị trí có ích | Lưu ý |
| --- | --- | --- |
| CSV/TSV | File alias, line, column, field name | Quoted CSV có thể chứa newline, cần parser đúng chuẩn |
| JSON | JSON Pointer như `/orders/2/quantity` | Mảng dùng chỉ số theo payload ban đầu |
| Form | Form ID, field name | Có thể có field lặp, cần chỉ số |
| Batch records | Batch ID, record ID, original index | Index sau `filter` không còn là index gốc |
| Event stream | Topic, partition, offset | Offset không thay correlation/request ID |
| Compiler/DSL | Source file alias, line, column, span | Có thể cần khoảng ký tự bắt đầu/kết thúc |
| HTTP API | Request ID, route, operation | Không đưa token/cookie vào message |
| Job workflow | Job ID, step, attempt | Retry có thể đổi thời điểm nhưng không đổi record identity |

**Thông tin về vị trí cần được chọn trước khi làm mất cấu trúc gốc.** Ví dụ một JSON parser có thể cho biết JSON Pointer, nhưng nếu đã chỉ lấy các value rồi gom thành một danh sách phẳng, tìm lại vị trí ban đầu có thể khó.

## 6. Phân loại lỗi nghiệp vụ, lỗi xác thực và lỗi hạ tầng

Một mô hình lỗi rõ ràng tránh việc “cái gì cũng là `RuntimeException`”.

~~~text
Error
  |
  +-- Input / Parse
  |     +-- Missing field
  |     +-- Invalid format
  |     '-- Out of range
  |
  +-- Domain / Business
  |     +-- Quantity rejected
  |     +-- Policy conflict
  |     '-- Order expired
  |
  '-- Infrastructure
        +-- Database unavailable
        +-- File read failed
        '-- Network timeout
~~~

Hai lỗi có thể cùng xuất hiện ở field `quantity` nhưng cần cách xử lý khác:

- `"abc"` không parse được thành số: lỗi **định dạng input**.
- `-3` parse thành số nhưng không hợp lệ theo quy tắc bán hàng: lỗi **miền nghiệp vụ**.
- Database không trả danh mục để kiểm tra giới hạn: lỗi **hạ tầng**.

Làm rõ loại lỗi giúp caller chọn hành động chính xác: yêu cầu người dùng sửa dữ liệu, trả từ chối theo quy tắc, hoặc retry có kiểm soát khi sự cố tạm thời.

Không mặc định tất cả lỗi hạ tầng đều retry được. Chẳng hạn permission denied hoặc schema mismatch có thể không biến mất sau retry.

## 7. Result/Either: kết quả thành công hoặc lỗi có kiểu

Java 17 chưa có sẵn một kiểu `Result<T,E>` chuẩn chung trong thư viện lõi. Có thể tự mô hình hóa bằng `sealed interface` và `record`:

~~~java
import java.util.Objects;

sealed interface Result<T, E>
        permits Ok, Err {}

record Ok<T, E>(T value)
        implements Result<T, E> {
    Ok {
        Objects.requireNonNull(value);
    }
}

record Err<T, E>(E error)
        implements Result<T, E> {
    Err {
        Objects.requireNonNull(error);
    }
}
~~~

Ý nghĩa:

\[
\operatorname{Result}(T,E)
= \operatorname{Ok}(T)\;|\;\operatorname{Err}(E).
\]

Nó là **kiểu tổng** (*sum type*) với hai trường hợp tách bạch. Lỗi vẫn tồn tại như một **giá trị có cấu trúc**, thay vì bị thay bằng `null` hoặc lẩn trong log.

Ví dụ:

~~~java
static Result<Integer, String> positiveQuantity(int n) {
    if (n <= 0) {
        return new Err<>("quantity phải dương");
    }
    return new Ok<>(n);
}
~~~

Đây là minh họa kiểu, chưa phải thiết kế lỗi cuối cùng: thay `String` bằng kiểu `ValidationIssue` có mã lỗi/ngữ cảnh sẽ thuận lợi hơn.

### Không đánh đồng Result với “không có exception ở đâu”

Một `Result` có thể mô hình hóa **lỗi dự kiến của nghiệp vụ**. Hệ thống vẫn có thể gặp `OutOfMemoryError`, bug `NullPointerException` hoặc lỗi framework cần xử lý ở ranh giới khác. Không nên tự động `catch (Throwable)` rồi gói mọi thứ vào `Err`: điều đó có thể che giấu lỗi nghiêm trọng của JVM.

## 8. Map và flatMap phải giữ nguyên ngữ cảnh lỗi

Với `Result<T,E>`, `map` biến đổi **nhánh thành công** và giữ lỗi nguyên vẹn; `flatMap` ghép các phép tính có thể thất bại.

~~~java
import java.util.function.Function;

static <T, U, E> Result<U, E> map(
        Result<T, E> source,
        Function<? super T, ? extends U> f
) {
    if (source instanceof Err<?, ?> error) {
        @SuppressWarnings("unchecked")
        E e = (E) error.error();
        return new Err<>(e);
    }

    if (source instanceof Ok<?, ?> ok) {
        @SuppressWarnings("unchecked")
        T value = (T) ok.value();
        return new Ok<>(f.apply(value));
    }

    throw new IllegalStateException("Nhánh không hỗ trợ");
}

static <T, U, E> Result<U, E> flatMap(
        Result<T, E> source,
        Function<? super T, Result<U, E>> f
) {
    if (source instanceof Err<?, ?> error) {
        @SuppressWarnings("unchecked")
        E e = (E) error.error();
        return new Err<>(e);
    }

    if (source instanceof Ok<?, ?> ok) {
        @SuppressWarnings("unchecked")
        T value = (T) ok.value();
        return f.apply(value);
    }

    throw new IllegalStateException("Nhánh không hỗ trợ");
}
~~~

Đây là cách viết dài để minh họa kiểu tổng và Java 17 pattern matching. Trong một codebase thật, có thể đặt các phương thức này trên interface Result và tránh ép kiểu bằng cấu trúc visitor/`fold` hoặc triển khai thư viện được kiểm thử. Điều quan trọng hơn cú pháp là **Err đi qua mà không mất payload**.

~~~text
Result<Order, Issue>
    |
    +-- Ok(order)  ---> map(f) ---> Ok(f(order))
    |
    '-- Err(issue) ---> map(f) ---> Err(issue)
                                         ^
                                giữ nguyên code, path, stage
~~~

Nếu `flatMap` gọi bước tiếp theo và bước ấy lỗi, trả về chính lỗi có ngữ cảnh mới đó; đừng thay bằng `Err("Xử lý thất bại")` mà bỏ hết thông tin trường/nguồn.

**Điều kiện cần:** callback bên trong `map`/`flatMap` không ném exception bất ngờ. Nếu nó có thể ném checked exception, phải thiết kế adapter bắt ở ranh giới phù hợp và chuyển sang lỗi có kiểu; không giả định Result tự bắt mọi throw.

## 9. Tạo lỗi có context tại nơi biết vị trí rõ nhất

Một hàm thuần nhận ngữ cảnh như giá trị:

~~~java
record RecordContext(
        String sourceAlias,
        long line,
        String recordId
) {}

record Issue(
        String code,
        RecordContext record,
        String field,
        String stage
) {}

static Result<Integer, Issue> parseQuantity(
        String raw,
        RecordContext context
) {
    try {
        int quantity = Integer.parseInt(raw.trim());

        if (quantity <= 0) {
            return new Err<>(new Issue(
                    "NON_POSITIVE",
                    context,
                    "quantity",
                    "validate.quantity"
            ));
        }

        return new Ok<>(quantity);
    } catch (NumberFormatException bad) {
        return new Err<>(new Issue(
                "INVALID_INTEGER",
                context,
                "quantity",
                "parse.quantity"
        ));
    }
}
~~~

Hàm trả `Err` với **ngữ cảnh gốc**. Ở ví dụ này, thông báo exception parser không được đưa vào Issue để tránh vô tình chép chuỗi không đáng tin vào phản hồi người dùng; đối với audit kỹ thuật, có thể lưu thêm một dữ kiện đã được làm sạch hoặc nguyên nhân nội bộ theo chính sách logging.

Với `null`, ví dụ này sẽ ném `NullPointerException` khi gọi `trim()`. Nếu nguồn có thể chứa null, cần định nghĩa rõ cách biểu diễn lỗi đầu vào thiếu (`MISSING_FIELD`) và kiểm tra null trước khi trim. Một parser **được giao nhiệm vụ xử lý input không đáng tin** nên bao quát cả những trạng thái sai miền dự kiến.

### Ngữ cảnh nên được gắn ở đâu?

- **Ở source adapter**: source alias, original offset, original line.
- **Ở parser**: token/field/format và vị trí cú pháp.
- **Ở domain validation**: quy tắc nào bị vi phạm, field path liên quan.
- **Ở application boundary**: request/trace ID và operation.
- **Ở infrastructure boundary**: cause, retryability, external dependency, nhưng không lộ chi tiết nội bộ cho client.

Không buộc một thành phần phải biết tất cả ngữ cảnh từ mọi tầng. Mỗi tầng có thể **bổ sung có kiểm soát**, miễn thông tin ban đầu không bị ghi đè vô cớ.

## 10. Ví dụ Java 17 tự chạy: giữ nguồn, dòng, trường và bước thất bại

Ta xây dựng một pipeline nhập **dữ liệu phân cách bởi dấu phẩy rất đơn giản** với ba cột: `orderId,quantity,unitCents`. Mục tiêu là chỉ ra cách giữ ngữ cảnh **ngay cả khi một bản ghi lỗi ở giữa danh sách**. Đây **không phải parser CSV RFC 4180**: ví dụ không hỗ trợ giá trị chứa dấu phẩy trong dấu nháy, escape hoặc xuống dòng bên trong field. Với CSV thật, cần thư viện/parser có hợp đồng đúng và vị trí từ tokenizer.

Lưu toàn bộ đoạn sau thành `OrderFailureDemo.java` rồi chạy bằng Java 17:

~~~java
import java.util.List;
import java.util.Objects;

public class OrderFailureDemo {

    enum ErrorCode {
        WRONG_COLUMN_COUNT,
        MISSING_ORDER_ID,
        INVALID_QUANTITY,
        NON_POSITIVE_QUANTITY,
        INVALID_UNIT_PRICE,
        NEGATIVE_UNIT_PRICE,
        AMOUNT_OVERFLOW
    }

    record SourceLine(
            String sourceAlias,
            long lineNumber,
            String text
    ) {
        SourceLine {
            Objects.requireNonNull(sourceAlias, "sourceAlias");
            Objects.requireNonNull(text, "text");
            if (sourceAlias.isBlank() || lineNumber < 1) {
                throw new IllegalArgumentException(
                        "Vị trí nguồn phải hợp lệ"
                );
            }
        }
    }

    record FailureLocation(
            String sourceAlias,
            long lineNumber,
            String recordId,
            String stage,
            String field
    ) {}

    record Problem(
            ErrorCode code,
            FailureLocation location,
            String safeMessage
    ) {}

    record Order(
            String orderId,
            int quantity,
            long unitCents,
            long totalCents
    ) {}

    sealed interface Outcome<T>
            permits Success, Failure {}

    record Success<T>(T value)
            implements Outcome<T> {}

    record Failure<T>(Problem problem)
            implements Outcome<T> {}

    // Cùng một nơi tạo lỗi có cấu trúc và gắn vị trí nguồn.
    static <T> Failure<T> fail(
            SourceLine source,
            String recordId,
            String stage,
            String field,
            ErrorCode code,
            String safeMessage
    ) {
        FailureLocation location = new FailureLocation(
                source.sourceAlias(),
                source.lineNumber(),
                recordId,
                stage,
                field
        );
        return new Failure<>(
                new Problem(code, location, safeMessage)
        );
    }

    // Hàm thuần trên SourceLine bất biến, với miền và lỗi rõ.
    static Outcome<Order> parseLine(SourceLine source) {
        String[] columns = source.text().split(",", -1);

        if (columns.length != 3) {
            return fail(
                    source, "not-parsed",
                    "parse.columns", "row",
                    ErrorCode.WRONG_COLUMN_COUNT,
                    "Cần đúng 3 cột"
            );
        }

        String orderId = columns[0].trim();

        if (orderId.isBlank()) {
            return fail(
                    source, "not-parsed",
                    "validate.orderId", "orderId",
                    ErrorCode.MISSING_ORDER_ID,
                    "Mã đơn không được rỗng"
            );
        }

        int quantity;

        try {
            quantity = Integer.parseInt(columns[1].trim());
        } catch (NumberFormatException invalid) {
            // Cố ý không copy giá trị input thô vào message.
            return fail(
                    source, orderId,
                    "parse.quantity", "quantity",
                    ErrorCode.INVALID_QUANTITY,
                    "Số lượng phải là số nguyên"
            );
        }

        if (quantity <= 0) {
            return fail(
                    source, orderId,
                    "validate.quantity", "quantity",
                    ErrorCode.NON_POSITIVE_QUANTITY,
                    "Số lượng phải lớn hơn 0"
            );
        }

        long unitCents;

        try {
            unitCents = Long.parseLong(columns[2].trim());
        } catch (NumberFormatException invalid) {
            return fail(
                    source, orderId,
                    "parse.unitCents", "unitCents",
                    ErrorCode.INVALID_UNIT_PRICE,
                    "Đơn giá phải là số nguyên"
            );
        }

        if (unitCents < 0) {
            return fail(
                    source, orderId,
                    "validate.unitCents", "unitCents",
                    ErrorCode.NEGATIVE_UNIT_PRICE,
                    "Đơn giá không được âm"
            );
        }

        long total;

        try {
            total = Math.multiplyExact(
                    unitCents, (long) quantity
            );
        } catch (ArithmeticException overflow) {
            return fail(
                    source, orderId,
                    "calculate.total", "totalCents",
                    ErrorCode.AMOUNT_OVERFLOW,
                    "Tổng tiền vượt miền long"
            );
        }

        return new Success<>(
                new Order(
                        orderId,
                        quantity,
                        unitCents,
                        total
                )
        );
    }

    static List<Outcome<Order>> process(
            List<SourceLine> lines
    ) {
        return lines.stream()
                .map(OrderFailureDemo::parseLine)
                .toList();
    }

    public static void main(String[] args) {
        List<SourceLine> lines = List.of(
                new SourceLine(
                        "upload-17", 101L, "O-01,2,12000"
                ),
                new SourceLine(
                        "upload-17", 102L, "O-02,abc,12000"
                ),
                new SourceLine(
                        "upload-17", 103L, "O-03,-1,1000"
                ),
                new SourceLine(
                        "upload-17", 104L,
                        "O-04,999999999,9223372036854775807"
                ),
                new SourceLine(
                        "upload-17", 105L, "O-05,1,2500"
                )
        );

        List<Outcome<Order>> outcomes = process(lines);

        for (Outcome<Order> outcome : outcomes) {
            if (outcome instanceof Success<?> success) {
                System.out.println("OK: " + success.value());
            } else if (outcome instanceof Failure<?> failure) {
                Problem p = failure.problem();
                FailureLocation at = p.location();

                System.out.printf(
                        "ERROR: code=%s source=%s line=%d "
                                + "id=%s stage=%s field=%s%n",
                        p.code(),
                        at.sourceAlias(),
                        at.lineNumber(),
                        at.recordId(),
                        at.stage(),
                        at.field()
                );
            }
        }
    }
}
~~~

Kết quả cần thấy về mặt ngữ nghĩa:

~~~text
OK: Order[orderId=O-01, quantity=2, unitCents=12000, totalCents=24000]
ERROR: code=INVALID_QUANTITY source=upload-17 line=102 id=O-02 stage=parse.quantity field=quantity
ERROR: code=NON_POSITIVE_QUANTITY source=upload-17 line=103 id=O-03 stage=validate.quantity field=quantity
ERROR: code=AMOUNT_OVERFLOW source=upload-17 line=104 id=O-04 stage=calculate.total field=totalCents
OK: Order[orderId=O-05, quantity=1, unitCents=2500, totalCents=2500]
~~~

### Điều gì đã được bảo toàn?

- **Input origin:** `sourceAlias` và `lineNumber` không bị mất qua `stream().map(...)`.
- **Record identity:** biết đơn nào không hợp lệ nếu parse được mã đơn.
- **Failure stage:** phân biệt parse, validate và tính tổng.
- **Field name:** caller không cần đoán cột gây lỗi.
- **Error code:** API/CLI/UI có thể xử lý bằng enum thay vì tìm từ trong message.
- **Safe output:** không in toàn bộ dữ liệu gốc hoặc nội dung exception chứa chuỗi người dùng.
- **Tính thuần của parse:** cùng `SourceLine` cho cùng `Outcome`, không đọc clock, random hay database.
- **Độc lập lỗi:** một dòng sai không làm mất kết quả của các dòng khác trong batch.

Đoạn ví dụ dùng `record` để biểu diễn dữ liệu, `sealed interface` để không trộn `Success` và `Failure`, và `List.toList()` (Java 16+) để giữ kết quả theo encounter order của danh sách nguồn.

**Đánh đổi:** hiện tại chỉ giữ **lỗi đầu tiên trong mỗi dòng**. Nếu một dòng đồng thời có số lượng sai và giá sai, parser trả lỗi số lượng trước khi tới giá. Nếu muốn **nhiều lỗi trên cùng bản ghi**, cần chiến lược validation tích lũy ở mục tiếp theo.

## 11. Fail-fast và tích lũy lỗi phục vụ hai mục tiêu khác nhau

### Fail-fast

Trong pipeline có các bước **phụ thuộc kết quả nhau**, việc dừng ở lỗi đầu tiên thường hợp lý:

~~~text
parseId
   |
   v
loadOrder(id)  -> nếu id sai/đơn không tồn tại, dừng
   |
   v
validateState(order)
   |
   v
calculateTotal(order)
~~~

`flatMap` trên `Result` có hành vi thường gặp: nếu bước trước là `Err` thì không gọi bước sau, **đưa nguyên lỗi qua**. Đây là cách hợp thành mang tính *monadic*, phù hợp khi không có đầu ra của bước trước thì không thể làm bước sau.

### Tích lũy lỗi

Nếu các phép kiểm tra **độc lập**, người dùng thường muốn nhận tất cả vấn đề sau một lần nhập:

~~~text
Input đăng ký
  |
  +--> username không rỗng ------+
  +--> email có dạng hợp lệ ------+--> [issue username, issue email, issue age]
  '--> age >= 18 -----------------+
~~~

Một ví dụ Java 17:

~~~java
import java.util.ArrayList;
import java.util.List;

record RegistrationInput(
        String username,
        String email,
        int age
) {}

record FieldIssue(
        String field,
        String code
) {}

static List<FieldIssue> validate(
        RegistrationInput input
) {
    List<FieldIssue> issues = new ArrayList<>();

    if (input.username() == null
            || input.username().isBlank()) {
        issues.add(new FieldIssue(
                "username", "REQUIRED"
        ));
    }

    if (input.email() == null
            || !input.email().contains("@")) {
        // Chỉ kiểm tra quy tắc minh họa;
        // không phải bộ kiểm định email đầy đủ.
        issues.add(new FieldIssue(
                "email", "INVALID_FORMAT"
        ));
    }

    if (input.age() < 18) {
        issues.add(new FieldIssue(
                "age", "BELOW_MINIMUM"
        ));
    }

    return List.copyOf(issues);
}
~~~

Hàm sử dụng một danh sách mutable **cục bộ, không thoát ra ở dạng mutable**; việc cấp phát và thay đổi vùng nhớ cục bộ **không nhất thiết phá tính thuần quan sát được**, vì không có hiệu ứng bên ngoài và kết quả được đóng băng trước khi trả.

Với input có ba lỗi, caller nhận cả ba `FieldIssue`. Khi sử dụng một kiểu `Validated<E,T>` hoặc `Validation<List<E>,T>`, phép kết hợp các phép kiểm tra độc lập có thể **tích lũy lỗi theo cấu trúc applicative**. Ngược lại, `flatMap` mặc định thường **dừng ở Err đầu tiên** vì bước sau phụ thuộc giá trị từ bước trước.

**Không nên cố kiểm tra phụ thuộc khi tiền điều kiện chưa được đáp ứng.** Ví dụ chỉ kiểm tra “ngày kết thúc sau ngày bắt đầu” sau khi cả hai ngày đã parse hợp lệ. Việc tích lũy lỗi phải tôn trọng các quan hệ phụ thuộc dữ liệu.

## 12. Giữ nguyên nhân gốc khi bọc exception

Một lỗi kỹ thuật cần giữ **cause chain** và stack trace. Ví dụ `Files.readString` ném `IOException`:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.io.UncheckedIOException;

static String readDocument(
        Path file,
        String sourceAlias
) {
    try {
        return Files.readString(file);
    } catch (IOException cause) {
        throw new UncheckedIOException(
                "Đọc nguồn " + sourceAlias + " thất bại",
                cause
        );
    }
}
~~~

`UncheckedIOException(message, cause)` giữ `IOException` trong `getCause()`; vì vậy khi log kỹ thuật, vẫn truy được call stack gốc. Nếu chỉ viết:

~~~java
// Sai khi cần bảo toàn nguyên nhân gốc:
//
// catch (IOException cause) {
//     throw new IllegalStateException(cause.getMessage());
// }
~~~

ta làm mất liên kết với exception ban đầu và thường mất luôn stack trace gốc. Thay vì vậy:

~~~java
// Giữ cause trong một ngoại lệ có ngữ cảnh:
throw new IllegalStateException(
        "Đọc sourceAlias=" + sourceAlias + " thất bại",
        cause
);
~~~

Những lưu ý:

- **Catch đúng tầng**: parser dữ liệu có thể chuyển `NumberFormatException` dự kiến thành lỗi input có kiểu; biên I/O thường nên giữ `IOException` làm cause.
- **Thông điệp an toàn**: không tự ghép mật khẩu, token, PII hoặc toàn bộ đường dẫn riêng tư vào exception công khai.
- **Không catch `Throwable` để nuốt mọi thứ**: một số `Error` hoặc lỗi nghiêm trọng của VM không phải lỗi nghiệp vụ có thể phục hồi.
- **Không log rồi throw lặp ở mọi tầng**: dễ tạo nhiều bản log giống nhau và gây nhiễu; có thể truyền nguyên nhân lên tới ranh giới chịu trách nhiệm log.

### Stack trace và vị trí dữ liệu bổ sung cho nhau

`getCause()` giải thích đường thực thi và nguyên nhân kỹ thuật, nhưng không nhất thiết nêu dòng input. Ngược lại, `FailureLocation` nêu dòng input, nhưng không thay thế stack trace khi database driver hoặc I/O framework lỗi.

Trong một exception hạ tầng, có thể kết hợp thông điệp an toàn kiểu `sourceAlias=upload-17 stage=read` cùng cause gốc; với lỗi input dự kiến, typed issue không nhất thiết phải phát tán một exception.

## 13. Suppressed exceptions và tài nguyên phải đóng

Có tình huống vừa lỗi khi **xử lý** vừa lỗi khi **đóng** tài nguyên. Java `try-with-resources` có thể giữ exception từ `close()` làm **suppressed exception** của lỗi chính.

~~~java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static long countNonBlank(Path path) throws IOException {
    try (BufferedReader reader =
            Files.newBufferedReader(path)) {
        return reader.lines()
                .filter(line -> !line.isBlank())
                .count();
    }
}
~~~

Nếu lỗi đọc xảy ra khi reader đang mở và việc đóng tiếp tục thất bại, Java có cơ chế suppressed để bảo toàn cả hai thông tin thay vì đơn giản thay thế lỗi ban đầu. Khi chẩn đoán exception, xem `getSuppressed()` nếu lỗi thứ cấp quan trọng.

**Không nên tách `close()` vào một `finally` thủ công rồi để exception của close ghi đè exception chính** mà không giữ nguyên nhân. Trong các workflow có Stream giữ tài nguyên, việc đóng đúng cũng quan trọng như việc giữ thông tin lỗi.

Một `Stream` từ `Files.lines` cần được quản lý bằng `try-with-resources`. Pipeline lười có thể chỉ ném I/O/parse failure khi **terminal operation** bắt đầu, không nhất thiết tại lúc định nghĩa `map`.

## 14. Stream là lười: vị trí xuất hiện exception không bằng nơi định nghĩa lambda

Một Stream pipeline có các **intermediate operations** thường chưa thực thi ngay:

~~~java
import java.util.List;
import java.util.stream.Stream;

Stream<Integer> pipeline = List.of(
        "12", "abc", "7"
).stream().map(Integer::parseInt);

// Đến terminal operation, pipeline mới được tiêu thụ:
int sum = pipeline.mapToInt(Integer::intValue).sum();
~~~

Lỗi `NumberFormatException` xuất hiện **khi gọi `sum()`**, dù phép parse được định nghĩa ở `map`. Stack trace có thể chỉ tới lambda trong `map` và mã xử lý Stream, nhưng lỗi về nguồn dữ liệu vẫn không xuất hiện nếu không gắn từ trước.

Khi debug:

1. Nhận diện **terminal operation** đang kích hoạt pipeline.
2. Tách các stage có tên rõ nếu pipeline quá dài.
3. Đảm bảo nguồn đã mang original index/record ID.
4. Chuyển lỗi dự kiến thành `Result` có context **ở stage nơi nó phát sinh**.
5. Chỉ log tại ranh giới cần báo cáo, tránh làm biến dạng pipeline thuần.

### Vì sao `peek` không phải cơ chế kiểm tra chính?

`peek` hỗ trợ quan sát/thử gỡ lỗi, nhưng không nên dựa vào nó để **ghi audit, cập nhật trạng thái hoặc tạo thông tin lỗi nghiệp vụ**:

~~~java
List.of("1", "2", "3").stream()
        .peek(x -> System.out.println("seen=" + x))
        .count();
~~~

Một số tối ưu Stream có thể không duyệt từng phần tử nếu kết quả terminal operation tính được từ đặc tính nguồn; do đó `peek` không được bảo đảm chạy theo cách bạn nghĩ. Với pipeline song song, thứ tự callback cũng không nhất thiết trùng encounter order.

`peek` có thể hỗ trợ debug tạm thời, **không thay cho dữ liệu provenance**.

## 15. Tránh dùng filter làm biến mất các lỗi

Một pipeline kiểu:

~~~java
// Phản ví dụ: lọc mất mọi Err, sau đó chỉ còn kết quả đúng.
//
// Stream<Result<Order, Issue>> stream = ...;
// List<Order> orders = stream
//      .filter(result -> result instanceof Ok<?, ?>)
//      .map(...)
//      .toList();
~~~

có thể khiến hệ thống **im lặng bỏ qua dữ liệu sai** mà không báo cho người dùng dòng nào bị loại. Nếu đây là cơ chế **chấp nhận một phần batch**, phải giữ báo cáo lỗi cùng kết quả hợp lệ:

~~~text
BatchOutcome:
  accepted: [Order-1, Order-5]
  rejected: [Issue(line=102), Issue(line=103), ...]
  source:   upload-17
~~~

Có thể làm bằng một phép `collect` tạo kết quả hai nhóm hoặc xử lý `List<Outcome<Order>>` đã có từ ví dụ mục 10. Một ứng dụng cần tránh duyệt Stream một lần để lấy success rồi dùng lại **cùng đối tượng Stream** để lấy failure: Java Stream one-shot. Nếu cần nhiều góc nhìn, có thể **materialize outcomes** thành danh sách bất biến rồi phân nhóm.

Một bộ lọc nghiệp vụ `filter(order -> order.active())` mang nghĩa chọn dữ liệu, **không nên được dùng để che lỗi parse** khi người dùng cần biết các bản ghi bị từ chối.

## 16. Giữ original index khi chạy song song hoặc biến đổi thứ tự

Khi chạy `parallelStream()`, thứ tự **thực thi** callback không được bảo đảm. Nếu gán số dòng bằng một counter được tăng bên trong callback, ID phụ thuộc lịch chạy:

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.List;

AtomicInteger counter = new AtomicInteger();

List<String> raw = List.of("a", "b", "c");

// Sai nếu muốn số dòng gốc của từng phần tử:
// raw.parallelStream()
//     .map(s -> new SourceLine(
//         "source", counter.incrementAndGet(), s))
//     .toList();
~~~

`AtomicInteger` giúp tăng nguyên tử, nhưng **không bảo đảm số nào gắn với phần tử nào**. Thay vào đó, xác định vị trí trước khi chia công việc:

~~~java
import java.util.stream.IntStream;

List<SourceLine> withOrigin = IntStream
        .range(0, raw.size())
        .mapToObj(i -> new SourceLine(
                "source",
                i + 1L,
                raw.get(i)
        ))
        .toList();

List<Outcome<Order>> outcomes = withOrigin
        .parallelStream()
        .map(OrderFailureDemo::parseLine)
        .toList();
~~~

Dù các callback chạy trên nhiều worker, mỗi `SourceLine` vẫn mang **line number từ dữ liệu gốc**. Với ordered source, `toList()` giữ encounter order của kết quả theo hợp đồng, **không bắt `parseLine` chạy theo thứ tự thời gian**.

Lưu ý ví dụ `parseLine` thuần và không mutate state chung. Nếu mỗi callback ghi lỗi vào một `ArrayList` global qua `forEach`, có thể tạo race và kết quả sai. Cần để các tác vụ trả **giá trị**, sau đó gom theo phép toán đúng hợp đồng.

## 17. Đường dẫn trường trong cấu trúc lồng nhau

Với dữ liệu JSON hoặc một đơn hàng chứa nhiều item, tên field chỉ là `quantity` có thể chưa đủ. Một lỗi hữu ích cần chỉ tới **trường thuộc item nào**:

~~~text
source: order-import-55
record: O-100
path:   /items/3/quantity
code:   NON_POSITIVE_QUANTITY
~~~

Một kiểu path có cấu trúc giúp tránh ghép chuỗi tùy tiện:

~~~java
import java.util.List;

sealed interface PathPart
        permits Property, Index {}

record Property(String name) implements PathPart {}

record Index(int position) implements PathPart {}

record DataPath(List<PathPart> parts) {
    DataPath {
        parts = List.copyOf(parts);
    }

    DataPath append(PathPart part) {
        var next = new java.util.ArrayList<>(parts);
        next.add(part);
        return new DataPath(next);
    }
}
~~~

Tầng parser có thể tạo path `Property("items"), Index(3), Property("quantity")`. Tầng ngoài có thể prepend vị trí record mà không xóa path của tầng trong.

**Không nhầm JSON Pointer với chuỗi nối tên trường thủ công.** Nếu xuất thành JSON Pointer tiêu chuẩn, cần escape `~` thành `~0` và `/` thành `~1` trong token. Nên dùng formatter được kiểm thử thay vì nối các chuỗi thiếu escape. `Index(3)` là chỉ số **0-based** trong mảng JSON, khác với số dòng CSV thường là 1-based; hãy ghi rõ quy ước.

## 18. Bổ sung context mà không ghi đè nguồn lỗi

Khi một `Err` được truyền từ parser sang service và API handler, tầng ngoài có thể biết thêm `jobId` hoặc `traceId`. Tuy nhiên, thay toàn bộ lỗi bằng `"Import failed"` làm mất nguồn gốc cần để sửa dữ liệu.

Hai hướng thiết kế thông dụng:

~~~java
record FailureOrigin(
        String sourceAlias,
        long line,
        String field,
        String stage
) {}

record FailureReport(
        String errorCode,
        FailureOrigin origin,
        String jobId,
        String traceId
) {}
~~~

Hoặc giữ một **chuỗi frame** cho các bước đã đi qua:

~~~java
import java.util.List;

record ErrorFrame(String component, String operation) {}

record ErrorTrail(
        String code,
        FailureOrigin origin,
        List<ErrorFrame> frames
) {
    ErrorTrail {
        frames = List.copyOf(frames);
    }

    ErrorTrail withFrame(ErrorFrame frame) {
        var next = new java.util.ArrayList<>(frames);
        next.add(frame);
        return new ErrorTrail(code, origin, next);
    }
}
~~~

~~~text
Origin: upload-17 / line 102 / quantity / parse.quantity
Frames:
  [0] import-worker / read-record
  [1] order-service / validate-batch
  [2] api-handler / respond
~~~

Giữ một quy ước nhất quán: frame xếp **từ trong ra ngoài** hoặc ngược lại, tránh để mỗi lớp dùng một cách. `withFrame` tạo giá trị mới thay vì sửa `ErrorTrail` cũ; `origin` vẫn giữ nguyên.

Với `Either/Result`, các phương thức `mapError` hoặc `mapLeft` có thể làm lỗi biến đổi, nhưng không nên biến:

~~~text
Err(INVALID_QUANTITY, line=102, field=quantity)
   |
   v
Err("Lỗi xử lý dữ liệu")    <-- mất thông tin ban đầu
~~~

Nếu cần chuyển lỗi thành thông báo HTTP chung, hãy thực hiện ở **ranh giới public response** với mã lỗi ổn định và correlation ID; bản ghi kỹ thuật vẫn giữ đủ provenance theo chính sách.

## 19. Async: một Future lỗi khác với Future trả về một Failure

Một `CompletableFuture<Outcome<Order>>` có **hai lớp kết quả**:

1. Future hoàn tất bình thường, nhưng chứa `Failure<Order>` do dữ liệu đầu vào sai.
2. Future hoàn tất exceptionally do lỗi thực thi, I/O, cancellation hoặc bug.

~~~java
import java.util.concurrent.CompletableFuture;

OrderFailureDemo.SourceLine source =
        new OrderFailureDemo.SourceLine(
                "upload-17", 102L, "O-02,abc,12000"
        );

CompletableFuture<
        OrderFailureDemo.Outcome<OrderFailureDemo.Order>
> task = CompletableFuture.supplyAsync(
        () -> OrderFailureDemo.parseLine(source)
);

var outcome = task.join();

// Với input này, join() trả một Failure dạng giá trị.
// Không ném CompletionException chỉ vì parse lỗi.
~~~

Nếu callback trong Future **ném exception**, `join()` có thể ném `CompletionException` bao nguyên nhân:

~~~java
import java.util.concurrent.CompletionException;

try {
    task.join();
} catch (CompletionException wrapper) {
    Throwable cause = wrapper.getCause();

    // Giữ nguyên cause, kèm traceId tại lớp biên.
    // Không tự đổi lỗi hạ tầng thành một Order hợp lệ.
}
~~~

`CompletableFuture.get()` có hợp đồng khác `join()`: nó có thể ném `ExecutionException` và `InterruptedException`. Trong chuỗi `exceptionally` hoặc `handle`, đừng tự động thay mọi thất bại bằng `null` hoặc một kết quả mặc định; nếu cần fallback, phải định nghĩa chính sách rõ.

Khi task được chuyển sang thread khác, không giả định `ThreadLocal<RequestContext>` tự được truyền sang executor. Hãy capture **context bất biến** cần thiết trong input hoặc dùng cơ chế context propagation của tracing framework theo hợp đồng.

## 20. Trace ID, batch ID và vị trí bản ghi là ba khái niệm riêng

Một báo cáo lỗi có thể mang:

~~~text
traceId  = trace-abc
jobId    = import-2026-12-07-01
source   = upload-17
line     = 102
recordId = O-02
field    = quantity
code     = INVALID_QUANTITY
~~~

- **Trace ID** ghép các lời gọi đi qua nhiều service.
- **Job/batch ID** xác định đợt nhập dữ liệu.
- **Source/line/path/record ID** xác định lỗi trên dữ liệu cụ thể.

Trace ID không tự biết dòng CSV; số dòng không cho biết đó là lần import nào. Nên giữ đủ các chiều cần cho điều tra, nhưng mỗi trường phải được cho phép theo chính sách quyền và bảo mật.

Một `spanId` có thể chỉ tới thao tác trong distributed tracing; muốn truy tới field dữ liệu, ứng dụng phải **đưa metadata an toàn** vào event hoặc bản báo cáo lỗi. Không giả định tracing tự chụp toàn bộ payload.

## 21. Ghi log có cấu trúc nhưng không rò rỉ dữ liệu

Giữ ngữ cảnh không có nghĩa là log toàn bộ input. Một dòng có thể chứa email, số tài khoản, token hoặc dữ liệu riêng tư.

**Không nên:**

~~~text
ERROR invalid row: <raw record containing all personal fields>
~~~

**Nên lưu những trường đã được cho phép:**

~~~text
level=INFO
errorCode=INVALID_QUANTITY
sourceAlias=upload-17
lineNumber=102
stage=parse.quantity
field=quantity
traceId=trace-abc
~~~

Một số quy tắc:

1. Dùng **allowlist các trường được log**, không gọi `toString()` trên toàn bộ object đầu vào.
2. Không ghi mật khẩu, token, cookie, khóa riêng, header xác thực.
3. Mã record cũng có thể là thông tin cá nhân; dùng ID nội bộ/alias và chính sách quyền phù hợp.
4. Escape ký tự điều khiển và newline trong dữ liệu do người dùng kiểm soát để tránh **log injection**.
5. Phân biệt **log nội bộ** với **thông báo public**. Không trả stack trace, SQL query hoặc đường dẫn nội bộ cho client.
6. Có chính sách **sampling, retention và quyền đọc log**; không biến lỗi input bình thường thành một lượng log vô hạn.
7. Hash dữ liệu nhạy cảm không tự đủ an toàn nếu miền giá trị nhỏ, có thể bị đoán ngược; dùng giải pháp token hóa/keyed hash phù hợp.

Với lỗi input dự kiến, mức `INFO` hoặc một metric code có thể đủ; không nhất thiết log `ERROR` kèm stack trace tại mọi tầng. Với sự cố hạ tầng, log cause ở ranh giới vận hành thích hợp.

## 22. Mapping lỗi sang API response

Một API có thể trả mã lỗi và vị trí an toàn cho người dùng được phép xem nguồn:

~~~json
{
  "code": "INVALID_QUANTITY",
  "message": "Số lượng phải là số nguyên",
  "source": "upload-17",
  "line": 102,
  "field": "quantity",
  "traceId": "trace-abc"
}
~~~

Đây là **mẫu JSON minh họa**, không phải chuẩn bắt buộc cho mọi API. Các trường `source`, `recordId` và `field` cần qua kiểm tra quyền trước khi công bố.

Một số quy ước HTTP thường gặp:

| Lỗi | Hướng mapping phổ biến |
| --- | --- |
| Body không parse được theo định dạng yêu cầu | 400 |
| Dữ liệu cấu trúc hợp lệ nhưng sai quy tắc | 422 hoặc 400 tùy hợp đồng API |
| Phiên bản/trạng thái xung đột | 409 |
| Không tìm thấy tài nguyên | 404 khi phù hợp với quyền |
| Dịch vụ tạm thời không sẵn sàng | 503, cân nhắc Retry-After |
| Lỗi lập trình không dự kiến | 500 với thông báo an toàn |

Không dùng HTTP status để thay mã lỗi miền. `422` chưa cho biết field nào sai, và một message được dịch có thể thay đổi; **error code ổn định** nên là cách client phân nhánh hành vi.

## 23. Trace dưới dạng giá trị khác với log side effect trong pipeline

Một cách debug tạm thời:

~~~java
lines.stream()
        .peek(System.out::println)
        .map(OrderFailureDemo::parseLine)
        .toList();
~~~

Điều này dễ vô tình in toàn bộ dòng chứa thông tin nhạy cảm. Ngoài ra, `peek` chạy lười, có thể bị runtime tối ưu bỏ qua ở một số terminal operation, và với parallel stream thứ tự thực thi không được bảo đảm.

Một cách an toàn hơn là trả **dữ liệu chẩn đoán có cấu trúc**:

~~~java
import java.util.List;

record Diagnostic<T>(
        T value,
        List<String> completedStages
) {
    Diagnostic {
        completedStages = List.copyOf(completedStages);
    }
}
~~~

Tuy nhiên, không cần gắn `completedStages` lên **mọi object trong production** nếu không phục vụ nhu cầu thực; giữ trail quá dài có thể tốn RAM và làm API nặng. Với nhiều nghiệp vụ, `Outcome` chứa `errorCode + origin + stage` là đủ để log ở tầng điều phối.

Trong FP, một helper `tap(x -> logger.info(...))` có thể **không đổi giá trị trả ra**, nhưng log vẫn là side effect. Không gọi cả pipeline là thuần chỉ vì giá trị chính không thay đổi.

## 24. Cách chọn cơ chế lỗi theo từng ranh giới

| Cơ chế | Phù hợp | Giới hạn cần nhớ |
| --- | --- | --- |
| `Optional<T>` | Thiếu giá trị là bình thường | Không biểu diễn nguyên nhân lỗi |
| `Result<T,E>` / `Either<E,T>` | Nghiệp vụ có nhánh lỗi dự kiến | Phải mang code và context đầy đủ |
| `Validation<E,T>` tích lũy | Form/batch có các kiểm tra độc lập | Không chạy phụ thuộc khi tiền điều kiện sai |
| Exception có cause | Lỗi I/O, framework, stack kỹ thuật | Không làm mất cause hoặc lộ nội bộ |
| Error trail | Nhiều bước cần truy dấu | Không ghi đè origin, giới hạn độ dài |
| Structured log | Quan sát vận hành | Privacy, sampling, quyền và retention |
| Correlation ID | Nhiều service/task | Không thay thế source line/path |
| Batch report | Chấp nhận một phần dữ liệu | Giữ cả accepted và rejected |

Một ứng dụng có thể dùng `Result` ở domain core, exception có cause ở adapter và JSON error contract ở HTTP boundary. Đây không phải mâu thuẫn; mỗi tầng chịu trách nhiệm về một loại thông tin.

## 25. Kiểm thử bảo toàn mã lỗi và vị trí

Với `OrderFailureDemo`, test phải kiểm tra **nội dung của Failure**, không chỉ có phải Failure không:

~~~java
var source = new OrderFailureDemo.SourceLine(
        "upload-17", 102L, "O-02,abc,12000"
);

var result = OrderFailureDemo.parseLine(source);

if (!(result instanceof OrderFailureDemo.Failure<?> failure)) {
    throw new AssertionError("Phải trả Failure");
}

var problem = failure.problem();

assert problem.code()
        == OrderFailureDemo.ErrorCode.INVALID_QUANTITY;
assert problem.location().lineNumber() == 102L;
assert problem.location().sourceAlias().equals("upload-17");
assert problem.location().recordId().equals("O-02");
assert problem.location().stage().equals("parse.quantity");
assert problem.location().field().equals("quantity");
~~~

Dùng JUnit trong dự án hoặc bật `-ea` nếu dùng Java `assert`. Bài test `result instanceof Failure` đơn thuần vẫn cho qua một regression khiến `lineNumber` bị đặt lại thành 0 hoặc stage bị mất.

Ma trận nên bao gồm:

1. Sai số cột → `WRONG_COLUMN_COUNT`, field `row`.
2. ID rỗng → `MISSING_ORDER_ID`, stage `validate.orderId`.
3. Quantity không parse được → `INVALID_QUANTITY`, stage `parse.quantity`.
4. Quantity ≤ 0 → `NON_POSITIVE_QUANTITY`.
5. Unit price không parse được hoặc âm → hai mã lỗi riêng.
6. Tràn tổng → `AMOUNT_OVERFLOW`, stage `calculate.total`.
7. Hai dòng lỗi → mỗi lỗi giữ lineNumber khác nhau.
8. Dòng được lọc/sắp xếp → original index không bị đổi.
9. Lỗi đọc file → `getCause()` còn nguyên `IOException`.
10. Báo cáo log/API → không chứa raw row hay token.

## 26. Property-based testing cho ngữ cảnh lỗi

Generator có thể tạo nhiều `SourceLine` hợp lệ, rồi kiểm tra những bất biến:

- Nếu parse trả Failure, `location.sourceAlias == source.sourceAlias`.
- Nếu parse trả Failure, `location.lineNumber == source.lineNumber`.
- Nếu source được đánh số trước khi `parallelStream()`, mỗi lỗi vẫn chỉ về **line gốc**, không phụ thuộc lịch thread.
- Với `map(f, Err(issue))`, error giữ nguyên, callback `f` không bị gọi.
- `ErrorTrail.withFrame(frame)` giữ `origin` và `code`.
- Một batch đổi thứ tự các item không làm thay vị trí gốc lưu trên từng item.

Property-based testing thử nhiều mẫu, **không chứng minh toàn bộ miền vô hạn**. Vẫn cần các test biên rõ như `Long.MAX_VALUE`, quantity 0, chuỗi có ký tự điều khiển và tệp thiếu cột.

## 27. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
| --- | --- |
| “Có stack trace thì biết dòng dữ liệu.” | Stack trace là vị trí trong mã; data line/path cần gắn riêng. |
| “Optional.empty biểu diễn mọi thất bại.” | Thiếu hợp lệ khác input lỗi hoặc I/O lỗi. |
| “Đổi exception thành message là đủ.” | Có thể mất cause, stage và ngữ cảnh. |
| “Gắn line number sau khi filter cũng được.” | Index đã thay đổi, không còn gắn với nguồn gốc. |
| “AtomicInteger đánh số dòng đúng trong parallel.” | Atomicity không bảo đảm thứ tự gắn cho item. |
| “peek luôn chạy và theo encounter order.” | Lazy/short-circuit/optimization/parallel có thể thay hành vi. |
| “Bỏ hết Err là xử lý lỗi.” | Có thể mất báo cáo rejection mà người dùng cần. |
| “flatMap nên thay mọi Err bằng lỗi chung.” | Làm mất payload lỗi ban đầu. |
| “Result tự bắt mọi throw.” | Callback vẫn có thể ném exception. |
| “Accumulate mọi lỗi luôn tốt.” | Các bước phụ thuộc có thể không chạy khi precondition sai. |
| “Future trả Failure tức là exceptional completion.” | Failure có thể là giá trị hoàn tất bình thường. |
| “Trace ID đủ thay source line.” | Trace và vị trí dữ liệu có vai trò khác nhau. |
| “Log raw record thì debug nhanh nhất.” | Rủi ro rò rỉ PII, token và log injection. |
| “API nên trả exception nội bộ nguyên vẹn.” | Cần public error contract an toàn. |
| “Mọi lỗi hạ tầng có thể retry.” | Retryability phụ thuộc loại lỗi và hợp đồng. |

## 28. Checklist xây pipeline dễ gỡ lỗi

1. **Gắn source alias và vị trí ban đầu** trước khi biến đổi dữ liệu.
2. **Phân loại** giá trị thiếu, input sai, lỗi miền và lỗi hạ tầng.
3. **Định nghĩa error code và field/stage có kiểu**, không chỉ message chung.
4. **Đưa Result/Validation qua pipeline** để lỗi dự kiến không bị nuốt.
5. **Giữ Err khi map/flatMap**, bổ sung frame ở tầng ngoài mà không xóa origin.
6. **Chọn fail-fast hay accumulate** theo mức độc lập của phép kiểm tra.
7. **Giữ cause/stack trace** cho lỗi I/O bằng constructor có cause.
8. **Quản lý tài nguyên** bằng try-with-resources và chú ý suppressed exceptions.
9. **Không phụ thuộc peek/forEach để lưu lỗi** trong Stream lười hoặc song song.
10. **Phân biệt Future Failure và exceptional completion** khi bất đồng bộ.
11. **Mang correlation ID theo chính sách**, không dựa hoàn toàn vào ThreadLocal.
12. **Log theo allowlist, tránh payload và bí mật**, chỉ trả dữ liệu mà client có quyền xem.
13. **Test error payload**: code, source, record, field, stage và cause khi có.
14. **Ghi regression test** cho lỗi thực tế với đầu vào rút gọn nhưng còn provenance.
15. **Đánh giá khả năng chẩn đoán**: từ báo cáo lỗi có tìm được đúng record/field mà không cần đoán không?

## 29. Bài tập vận dụng

**Bài 1 — hai loại vị trí.** Một stack trace chỉ `OrderParser.java:44` nhưng người dùng cần biết lỗi ở dòng 418 của tệp. Giải thích hai loại tọa độ và cách giữ cả hai.

**Bài 2 — Optional vs Result.** Tìm nickname tùy chọn và parse quantity bắt buộc. Khi nào dùng Optional rỗng? Khi nào cần ErrorCode và FailureLocation?

**Bài 3 — typed error.** Định nghĩa record `Issue` cho lỗi `INVALID_QUANTITY` với source, line, field, stage và safeMessage. Vì sao code không nên chỉ là một chuỗi message được dịch?

**Bài 4 — provenance.** Với một danh sách `["2","abc","1"]`, bổ sung SourceLine gắn số dòng trước khi `map(Integer::parseInt)`.

**Bài 5 — parse số.** Viết `parseQuantity(raw, context)` trả mã khác nhau cho parse thất bại và số không dương.

**Bài 6 — functor.** Mô tả quy tắc `map(f, Err(issue))`. Vì sao `f` không được gọi và Err phải giữ nguyên?

**Bài 7 — fail-fast.** Vì sao không nên gọi database để tải order khi bản thân order ID đã sai cú pháp?

**Bài 8 — accumulation.** Form có username trống, email sai và age=15. Viết validation trả cả ba FieldIssue.

**Bài 9 — I/O cause.** Bọc `IOException` khi đọc tệp sao cho caller còn truy được `getCause()`.

**Bài 10 — suppressed.** Khi đọc thất bại và đóng tài nguyên cũng thất bại, Java try-with-resources có thể giữ lỗi nào làm suppressed?

**Bài 11 — Stream.** Vì sao không dùng `peek` làm nguồn audit bắt buộc? Đề xuất cách trả Outcome rồi log ở biên.

**Bài 12 — song song.** Giải thích vì sao AtomicInteger trong parallel map không biểu diễn original line number. Viết cách lấy index bằng IntStream.range trước khi parallel.

**Bài 13 — partial batch.** Từ `List<Outcome<Order>>`, xây báo cáo có accepted và rejected, không bỏ dữ liệu lỗi.

**Bài 14 — nested path.** Lỗi ở `items[3].quantity`: thiết kế path bằng Property/Index, giải thích chuẩn 0-based.

**Bài 15 — Future.** Khi Future hoàn tất bình thường với `Failure`, `join()` có ném CompletionException không? Trường hợp nào mới exceptional?

**Bài 16 — tracing.** Vì sao traceId, jobId và source line bổ sung nhau? Nêu cách bảo vệ thông tin khỏi client thiếu quyền.

**Bài 17 — privacy.** Một dòng chứa email và token. Thiết kế structured log đủ để biết lỗi quantity nhưng không lộ raw row.

**Bài 18 — test.** Viết test cho `OrderFailureDemo.parseLine` để chứng minh giữ mã lỗi, source, line, stage và field.

**Bài 19 — review.** Một PR có `catch(Exception e) { return Optional.empty(); }` trong parser. Nêu hậu quả và đề xuất dùng Result.

**Bài 20 — kiến trúc.** Thiết kế xử lý một batch hàng nghìn dòng, chạy song song phần parse thuần nhưng vẫn báo đủ lỗi và ghi dữ liệu qua transaction; đâu là core và shell?

### Gợi ý đối chiếu

1. Stack trace là vị trí mã; data provenance là nguồn/dòng/field.
2. Optional dùng cho vắng mặt hợp lệ; Result cho input sai có mã/ngữ cảnh.
3. Code ổn định cho máy xử lý, message chỉ để trình bày.
4. Dùng record SourceLine và số dòng gốc, không thêm index sau khi filter.
5. `INVALID_INTEGER` khác `NON_POSITIVE` theo loại sai.
6. Map chỉ đổi Ok, Err đi qua nguyên vẹn.
7. Fail-fast vì bước sau phụ thuộc ID hợp lệ.
8. Gom ba lỗi độc lập vào List bất biến.
9. Dùng `UncheckedIOException(message,cause)` hoặc exception constructor có cause.
10. Lỗi đóng tài nguyên có thể nằm trong `getSuppressed()` của lỗi chính.
11. Peek không có hợp đồng audit; trả Failure và log tại coordinator.
12. Gán index theo `IntStream.range(0,size)` trước khi chia.
13. Materialize outcome rồi partition, giữ cả hai nhóm.
14. `Property("items"),Index(3),Property("quantity")`; format JSON Pointer cần escape token.
15. Không; exceptional completion mới có thể khiến join ném wrapper.
16. Trace theo request, job theo batch, line theo record; kiểm tra quyền.
17. Log code, sourceAlias, line, field, stage, traceId theo allowlist, không raw/token.
18. So sánh tất cả trường error, không chỉ `instanceof Failure`.
19. Catch rộng nuốt lỗi hạ tầng/bug lẫn lỗi input; dùng typed error ở ranh giới phù hợp.
20. Core parse/validate tính toán không I/O; shell đọc nguồn, quản lý task, gom report, transaction và log.

---

**Ghi nhớ:** Khi xây các pipeline hàm, một lỗi dễ bị đánh mất **nguồn, vị trí dữ liệu hoặc bước phát sinh** nếu chỉ dùng `null`, `Optional.empty()`, thông báo chung hoặc log ở cuối. Hãy gắn **origin** trước khi biến đổi, dùng `Result/Either` hoặc `Validation` theo đúng ý nghĩa, giữ `Err` khi hợp thành và **giữ cause** khi bọc exception từ hạ tầng. Stream lười, parallel và Future đòi phân biệt **thứ tự thực thi** với **vị trí nguồn**. Báo cáo phải đủ chi tiết để sửa dữ liệu nhưng không được tùy tiện tiết lộ payload hay bí mật; hãy giữ logic lỗi có cấu trúc trong lõi thuần và thực hiện logging/API/persistence ở bộ phối hợp có kiểm soát.





