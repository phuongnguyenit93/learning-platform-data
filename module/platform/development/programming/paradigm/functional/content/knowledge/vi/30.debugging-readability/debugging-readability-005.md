# Tách pipeline dài thành các hàm có kiểu đầu vào–đầu ra rõ ràng

Một pipeline theo phong cách hàm thường mô tả công việc như chuỗi biến đổi dữ liệu: **đọc → lọc → ánh xạ → xác thực → tổng hợp**. Các API `Stream`, `Optional` và những hàm bậc cao như `map`, `flatMap`, `filter` làm mã Java ngắn gọn, nhưng một pipeline kéo dài vài chục lời gọi với nhiều lambda lồng nhau có thể trở nên khó hiểu hơn một vòng lặp thông thường. Khi có lỗi, người đọc không biết **đầu vào của bước nào đã sai**, **kiểu dữ liệu ở giữa là gì** hoặc **tại đâu dữ liệu bị loại bỏ**.

Giải pháp không phải từ bỏ tư duy hàm hay chia mọi dòng thành một phương thức. Ta cần xác định những **ranh giới chuyển đổi có ý nghĩa**, đặt tên chúng và biểu diễn rõ **kiểu đầu vào – kiểu đầu ra**, bao gồm cả trường hợp thiếu dữ liệu hoặc thất bại. Khi làm đúng, một pipeline dài trở thành sự hợp thành của các hàm nhỏ, có thể đọc, kiểm thử, đặt breakpoint và thay thế độc lập.

Bài nằm trong chương **Gỡ lỗi và khả năng đọc**, thuộc module **FUNCTIONAL_PROGRAMMING**. Nội dung kết nối hàm thuần, dữ liệu bất biến, hàm bậc cao, hợp thành, xử lý lỗi, lazy evaluation và đánh đổi giữa mức độ trừu tượng, độ đúng và hiệu năng khi thiết kế phần mềm Java.

> **Phạm vi Java:** Phần lớn ví dụ dùng Java 17 trở lên để tận dụng `record` và `sealed interface`; `Stream.toList()` có từ Java 16. Các khối mã ngắn có thể là ví dụ độc lập; ví dụ hoàn chỉnh ở phần case study được đặt trong một lớp duy nhất. Mã «phản mẫu» nhằm chỉ rõ điểm khó đọc hoặc không đúng, không phải hướng dẫn triển khai production.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Nhận biết các dấu hiệu một pipeline dài đang làm mất **khả năng đọc, khả năng gỡ lỗi và hợp đồng kiểu**.
2. Phân tích một chuỗi biến đổi thành **các stage có trách nhiệm đơn nhất** với chữ ký `A -> B` hoặc `A -> Result<B,E>`.
3. Đặt tên cho bước xử lý theo **ngữ nghĩa nghiệp vụ** thay vì tên thao tác kỹ thuật chung chung.
4. Phân biệt các phép `map`, `flatMap`, `filter` và `collect` khi chia nhỏ pipeline mà không làm thay đổi semantics.
5. Sử dụng `record` hoặc kiểu dữ liệu có tên để thể hiện **trạng thái dữ liệu qua từng giai đoạn**.
6. Giữ riêng ba trường hợp: **dữ liệu hợp lệ**, **dữ liệu không tồn tại theo hợp đồng** và **lỗi có nguyên nhân**.
7. Di chuyển I/O, logging và mutable state ra khỏi những hàm biến đổi cần thuần.
8. Đặt breakpoint, tạo snapshot trung gian và viết unit test/property test cho từng stage một cách có chủ đích.
9. Tránh những thay đổi vô tình về **thứ tự, tính lười, số lần duyệt, chính sách lỗi và hành vi song song** khi refactor.
10. Cân bằng giữa pipeline ngắn gọn, hàm có tên, vòng lặp rõ ràng và hiệu năng thực tế.

## 2. Pipeline là hợp thành các phép biến đổi

Một pipeline có thể mô tả bằng:

\[
A \xrightarrow{f} B \xrightarrow{g} C \xrightarrow{h} D.
\]

Ở đây:

- `A` là **kiểu dữ liệu đi vào**.
- `B` và `C` là các **trạng thái trung gian có ý nghĩa**.
- `D` là **kiểu kết quả**.
- `f`, `g`, `h` là các phép biến đổi có hợp đồng riêng.

Trong Java:

~~~java
import java.util.function.Function;

Function<String, String> trim = String::trim;
Function<String, String> lower =
    value -> value.toLowerCase(java.util.Locale.ROOT);
Function<String, Integer> length = String::length;

Function<String, Integer> pipeline =
    trim.andThen(lower).andThen(length);

System.out.println(pipeline.apply("  ABC  ")); // 3
~~~

Đầu ra của mỗi bước phải **khớp kiểu đầu vào bước kế tiếp**. Compiler Java giúp kiểm tra điều kiện ấy khi chúng ta biểu diễn chữ ký đầy đủ.

### Hợp thành không chỉ là nối văn bản

`Function<A,B>.andThen(Function<B,C>)` hợp thành **hàm thông thường**. Nhưng nếu một stage trả `Optional<B>` hoặc `Result<B,E>` thì việc nối tiếp có thể cần `flatMap` để xử lý ngữ cảnh vắng mặt/lỗi. Đừng tự động dùng `andThen` cho mọi chữ ký rồi bỏ quên nhánh thất bại.

## 3. Khi nào pipeline đã trở nên khó đọc?

Không có con số ma thuật «trên 7 lời gọi thì phải tách». Những dấu hiệu đáng chú ý hơn:

- Một lambda dài chứa nhiều `if`, `try/catch`, phép gán và logic nghiệp vụ.
- Xuất hiện nhiều `Map<String,Object>`, cast hoặc `Object[]` làm mất ý nghĩa của dữ liệu.
- Tên biến như `x`, `it`, `tmp` được dùng qua nhiều kiểu liên tiếp.
- Người đọc phải tính nhẩm mapper đang nhận `RawRow` hay `ParsedOrder`.
- Một giá trị `null` hoặc `Optional.empty()` có thể đại diện cho nhiều nguyên nhân khác nhau.
- `filter` âm thầm xóa bản ghi trong khi nghiệp vụ cần lý do từ chối.
- Nhiều lần gọi I/O, log hoặc thay đổi mutable state nằm bên trong `map`/`peek`.
- Muốn debug một giá trị ở giữa phải chèn `println` vào lambda phức tạp.
- Chỉ có thể kiểm thử toàn bộ workflow, không gọi riêng bước parse hoặc validation.
- Pipeline có thứ tự sắp xếp/lọc phụ thuộc lẫn nhau nhưng không được ghi rõ.

**Câu hỏi thực dụng:** một người mới vào dự án có thể nói rõ «sau lời gọi này, mỗi phần tử có kiểu gì và đảm bảo bất biến nào?» hay không? Nếu không, hãy tìm ranh giới để đặt tên.

## 4. Phản mẫu: một pipeline làm mọi việc

Giả sử đầu vào là các dòng đơn hàng nhận từ CSV, mỗi dòng có mã đơn, số tiền dạng chuỗi và trạng thái duyệt.

~~~java
import java.util.List;

record RawRow(int line, String id, String cents, String status) {}
record InvoiceLine(int line, String orderId, long cents) {}

List<RawRow> rows = List.of(
    new RawRow(1, "O-1", "1200", "APPROVED"),
    new RawRow(2, "O-2", "oops", "APPROVED"),
    new RawRow(3, "O-3", "500", "PENDING")
);

List<InvoiceLine> invoices = rows.stream()
    .filter(row -> row.id() != null && !row.id().isBlank())
    .filter(row -> "APPROVED".equals(row.status()))
    .filter(row -> {
        try {
            return Long.parseLong(row.cents()) > 0;
        } catch (NumberFormatException e) {
            return false;
        }
    })
    .map(row -> new InvoiceLine(
        row.line(), row.id(), Long.parseLong(row.cents())
    ))
    .toList();
~~~

Ví dụ này có thể lọc được một số bản ghi hợp lệ, nhưng chứa nhiều quyết định ẩn:

1. Dòng có ID trống bị loại **không có lý do**.
2. Trạng thái không phải `APPROVED` bị loại, nhưng người gọi không biết đó là **chưa đủ điều kiện** hay **lỗi định dạng**.
3. Số tiền sai định dạng bị bắt ngoại lệ rồi đổi thành `false`.
4. `Long.parseLong` được gọi **hai lần** trên dòng hợp lệ.
5. Nếu `row.cents() == null`, `Long.parseLong(null)` ném `NumberFormatException` theo API; việc phân loại null cần là quyết định rõ chứ không dựa vào hành vi tình cờ.
6. Không có kiểu trung gian thể hiện «đã parse» hay «đã xác thực».
7. Nếu cần thông báo dòng số 2 sai vì `INVALID_AMOUNT`, pipeline đã **mất thông tin**.

Đây không chỉ là vấn đề format code. Chính sách nghiệp vụ về **dữ liệu bị loại** và **lỗi** đã bị giấu trong cấu trúc chuỗi lời gọi.

## 5. Đọc pipeline từ trái sang phải bằng bảng kiểu

Trước khi sửa code, hãy viết bảng chuyển kiểu mong muốn:

| Giai đoạn | Input | Output | Hợp đồng chính |
|---|---|---|---|
| Nhận dữ liệu | `List<RawRow>` | `Stream<RawRow>` | Mỗi dòng giữ số thứ tự nguồn |
| Parse | `RawRow` | `Result<ParsedOrder,OrderError>` | Không được giấu lỗi định dạng |
| Xác thực nghiệp vụ | `ParsedOrder` | `Result<ApprovedOrder,OrderError>` | Đơn có tiền hợp lệ và đã duyệt |
| Tạo kết quả | `ApprovedOrder` | `InvoiceLine` | Ánh xạ thành bản ghi xuất hóa đơn |
| Tổng hợp | `Stream<Result<InvoiceLine,E>>` | `List<Result<InvoiceLine,E>>` | Giữ kết quả của **mọi dòng** |

Trong một dòng pipeline, ngữ nghĩa tương ứng:

~~~text
RawRow
  └─ parse ──────────────> Result<ParsedOrder,OrderError>
       └─ flatMap(validate) -> Result<ApprovedOrder,OrderError>
            └─ map(toInvoice) -> Result<InvoiceLine,OrderError>
~~~

Việc giữ `Result` trên từng dòng giúp bộ phận điều phối chọn chính sách **báo tất cả lỗi**, **dừng ở lỗi đầu tiên** hoặc **chỉ xuất các đơn hợp lệ**. Quan trọng là quyết định diễn ra **sau khi đã có thông tin**, không phải bị ép bởi một `filter` không có lý do.

## 6. Chữ ký hàm là tài liệu và công cụ kiểm tra

Xét các chữ ký:

~~~text
parse:
  RawOrderRow -> Result<ParsedOrder, OrderError>

validate:
  ParsedOrder -> Result<ApprovedOrder, OrderError>

toInvoice:
  ApprovedOrder -> InvoiceLine
~~~

Chúng diễn đạt:

- `parse` có thể thất bại với lỗi định dạng.
- `validate` nhận dữ liệu **đã parse thành công**, không phải chuỗi thô.
- `toInvoice` chỉ nhận một đơn **đã qua kiểm tra nghiệp vụ**.

Nếu ai đó cố gọi:

~~~java
// Không hợp lệ về kiểu:
// InvoiceLine output = toInvoice(new RawRow(...));
~~~

compiler từ chối vì `RawRow` không phải `ApprovedOrder`. Tên kiểu làm ranh giới trở nên **kiểm tra được ở thời điểm biên dịch**.

### Các chữ ký thường gặp

| Chữ ký | Ý nghĩa | Lựa chọn hợp thành |
|---|---|---|
| `A -> B` | Biến đổi luôn trả B trên miền hợp lệ | `map`, `andThen` |
| `A -> boolean` | Một điều kiện/predicate | `filter` khi bỏ dữ liệu có chủ ý |
| `A -> Optional<B>` | Có thể không có B | `flatMap` trên Optional |
| `A -> Result<B,E>` | Thành công B hoặc lỗi E | `flatMap` trên Result |
| `A -> List<B>` | Một A sinh nhiều B | `flatMap` trên Stream |
| `A -> void` | Thao tác có hiệu ứng hoặc không trả giá trị | Biên điều phối, không phải data mapping |

**Chú ý:** Java không có cú pháp trực tiếp `A -> B` cho method signature; ký hiệu trên mô tả kiểu hàm ở mức khái niệm.

## 7. Tách theo ý nghĩa, không theo số dòng

Hai kiểu tách code khác nhau:

~~~java
// Tên cơ học: không giúp hiểu quy tắc.
static String step1(String s) { return s.trim(); }
static String step2(String s) { return s.toUpperCase(); }

// Tên nghiệp vụ: cho người đọc biết mục đích.
static String normalizeCustomerCode(String raw) {
    return raw.trim().toUpperCase(java.util.Locale.ROOT);
}
~~~

Không nên tạo một phương thức cho từng lời gọi `trim()` hoặc `toUpperCase()` nếu nó không giúp chia ranh giới ý nghĩa. Ngược lại, `normalizeCustomerCode` có giá trị vì nó gom một **quy tắc miền** có thể thay đổi và được kiểm thử độc lập.

Hãy dùng các tên:

- `parseRawOrder` thay vì `map1`.
- `verifyInvoiceEligibility` thay vì `check`.
- `calculateNetCents` thay vì `processAmount`.
- `toInvoiceLine` thay vì `convert`.
- `collectRowOutcomes` thay vì `finish` khi nó bao gồm chính sách tổng hợp lỗi.

Một bước nên có **một lý do thay đổi chính**, không nhất thiết chỉ có một câu lệnh.

## 8. Đặt tên cho kiểu dữ liệu trung gian

Một pipeline có thể dùng hàng loạt `Map<String,String>` hoặc tuple không tên:

~~~java
// Khó biết ý nghĩa từng key khi type checker chỉ thấy String.
java.util.Map<String, String> row = java.util.Map.of(
    "id", "O-1",
    "amount", "1200"
);
~~~

Tốt hơn:

~~~java
record RawOrderRow(int lineNumber, String idText,
                   String centsText, String statusText) {}

enum OrderStatus { APPROVED, PENDING, CANCELLED }

record ParsedOrder(int lineNumber, String id,
                   long cents, OrderStatus status) {}

record ApprovedOrder(int lineNumber, String id, long cents) {}

record InvoiceLine(int lineNumber, String orderId, long cents) {}
~~~

`ParsedOrder` có thể có trạng thái chưa đủ điều kiện, nhưng đã giải quyết **cú pháp số tiền và enum**. `ApprovedOrder` chỉ biểu diễn bản ghi đã hợp lệ theo quy tắc lựa chọn.

### Kiểu trung gian giúp giảm các điều kiện lặp

Khi `toInvoiceLine` nhận `ApprovedOrder`, nó không cần parse lại số tiền hoặc kiểm trạng thái duyệt. Người đọc biết các bất biến đã được thiết lập **ở bước trước**.

**Không tạo kiểu cho mọi phép chiếu nhỏ:** Một phép `map(String::length)` trả `Integer` đã rõ; việc tạo `LengthOfNormalizedString` có thể chỉ làm code khó hơn nếu miền không cần tên ấy.

## 9. Đặt invariant ở đúng ranh giới

Một số điều kiện nên thuộc về cấu trúc dữ liệu:

~~~java
import java.util.Objects;

record CustomerId(String value) {
    CustomerId {
        Objects.requireNonNull(value, "value");
        if (value.isBlank()) {
            throw new IllegalArgumentException("blank customer id");
        }
    }
}
~~~

Một số điều kiện lại thuộc nghiệp vụ:

~~~java
// Ví dụ logic: đơn đã được duyệt mới tạo hóa đơn.
static boolean approved(OrderStatus status) {
    return status == OrderStatus.APPROVED;
}
~~~

**Tách hai loại validation:**

- **Invariant của value object:** trạng thái mà object **không bao giờ** được phép mang, như ID trống.
- **Business rule theo ngữ cảnh:** có thể được phép tồn tại trong hệ thống nhưng **không đủ điều kiện** cho hành động cụ thể, như đơn `PENDING`.

Để trả lỗi tốt cho dữ liệu người dùng, có thể đặt bước parse/validate ở biên **trước khi** gọi constructor ném exception, hoặc dùng factory `Result<CustomerId,Error>`. Không nên để exception của constructor vô tình biến tất cả lỗi người dùng thành lỗi hệ thống.

## 10. Phân biệt filter hợp lệ với loại bỏ lỗi

`filter` thích hợp khi việc bỏ phần tử **là mục đích nghiệp vụ rõ ràng**:

~~~java
import java.util.List;

record Product(String sku, boolean inStock) {}

List<Product> products = List.of(
    new Product("A", true),
    new Product("B", false)
);

List<Product> available = products.stream()
    .filter(Product::inStock)
    .toList();
~~~

Ở đây, mục đích là lấy **tập sản phẩm còn hàng**; bỏ sản phẩm hết hàng đúng theo hợp đồng.

Nhưng khi xử lý import:

~~~java
// Phản mẫu:
// rows.stream()
//     .filter(row -> parseAmount(row).isPresent())
//     .toList();
~~~

Nếu các dòng sai cần được hiển thị cho người dùng, `filter` làm mất vị trí và nguyên nhân lỗi. Hãy trả từng kết quả có nhánh `Ok`/`Err`, rồi để tầng tổng hợp quyết định cách báo cáo.

**Câu hỏi:** «Phần tử không còn trong output là dữ liệu tôi *muốn bỏ*, hay một *thất bại* tôi cần giải thích?» Đây là ranh giới quan trọng khi tách pipeline.

## 11. map và flatMap: đọc kiểu của mapper

Với `Stream<A>`:

~~~java
import java.util.List;

List<String> words = List.of("a b", "c d");

List<Integer> lengths = words.stream()
    .map(String::length)
    .toList();
~~~

Mapper `String -> Integer` nên dùng `map`.

Nhưng mapper `String -> Stream<String>` tạo nhiều phần tử:

~~~java
List<String> tokens = words.stream()
    .flatMap(line ->
        java.util.Arrays.stream(line.split(" "))
    )
    .toList(); // [a, b, c, d]
~~~

Với `Optional<A>`, mapper trả `Optional<B>` thì dùng `Optional.flatMap`:

~~~java
import java.util.Optional;

static Optional<Integer> parsePositive(String text) {
    try {
        int value = Integer.parseInt(text);
        return value > 0
            ? Optional.of(value)
            : Optional.empty();
    } catch (NumberFormatException ex) {
        return Optional.empty();
    }
}

Optional<String> raw = Optional.of("42");
Optional<Integer> value = raw.flatMap(
    text -> parsePositive(text)
);
~~~

Hàm `parsePositive` trên chọn **chỉ quan tâm có số dương hay không**; nếu cần phân biệt lỗi parse và giá trị không dương, nó phải trả kiểu lỗi có nhãn thay vì `Optional.empty()`.

Đừng nhầm `flatMap` của Stream, Optional và Result là cùng một API chi tiết. Chúng cùng ý tưởng **làm phẳng một tầng ngữ cảnh**, nhưng kiểu đầu vào/đầu ra và ngữ nghĩa loại bỏ/lỗi **khác nhau**.

## 12. Result làm rõ kiểu của nhánh thất bại

Java chuẩn không có `Result<T,E>` tổng quát giống một số thư viện functional. Ta có thể tự mô hình hóa bằng Java 17:

~~~java
import java.util.Objects;
import java.util.function.Function;

sealed interface Result<T, E> permits Ok, Err {
    <R> R fold(
        Function<? super T, ? extends R> onOk,
        Function<? super E, ? extends R> onErr
    );

    default <U> Result<U, E> map(
        Function<? super T, ? extends U> function
    ) {
        return this.<Result<U, E>>fold(
            value -> new Ok<U, E>(function.apply(value)),
            error -> new Err<U, E>(error)
        );
    }

    default <U> Result<U, E> flatMap(
        Function<? super T, ? extends Result<U, E>> function
    ) {
        return this.<Result<U, E>>fold(
            value -> Objects.requireNonNull(
                function.apply(value), "flatMap result"
            ),
            error -> new Err<U, E>(error)
        );
    }
}

record Ok<T, E>(T value) implements Result<T, E> {
    Ok {
        Objects.requireNonNull(value, "value");
    }

    public <R> R fold(
        Function<? super T, ? extends R> onOk,
        Function<? super E, ? extends R> onErr
    ) {
        return onOk.apply(value);
    }
}

record Err<T, E>(E error) implements Result<T, E> {
    Err {
        Objects.requireNonNull(error, "error");
    }

    public <R> R fold(
        Function<? super T, ? extends R> onOk,
        Function<? super E, ? extends R> onErr
    ) {
        return onErr.apply(error);
    }
}
~~~

Ngữ nghĩa:

\[
\operatorname{map}(\operatorname{Ok}(x),f)=\operatorname{Ok}(f(x))
\]

\[
\operatorname{map}(\operatorname{Err}(e),f)=\operatorname{Err}(e)
\]

\[
\operatorname{flatMap}(\operatorname{Ok}(x),f)=f(x)
\]

\[
\operatorname{flatMap}(\operatorname{Err}(e),f)=\operatorname{Err}(e).
\]

`Result.flatMap` nối các bước có thể thất bại mà **giữ lý do thất bại**. Nó không tự gom nhiều lỗi độc lập: chuỗi trên thường **dừng ở lỗi đầu tiên của mỗi phần tử**.

## 13. Một quy tắc quan trọng: không làm lồng Result vô nghĩa

~~~java
// Đặt đoạn này trong OrderPipelineExample ở mục 15.
RawOrderRow raw = new RawOrderRow(
    1, "O-1", "1200", "APPROVED"
);
Result<ParsedOrder, OrderError> parsed = parseRawOrder(raw);

Result<Result<ApprovedOrder, OrderError>, OrderError> nested =
    parsed.map(OrderPipelineExample::verifyInvoiceEligibility);
~~~

Đây là tác dụng của `map` khi mapper đã trả `Result`. Thường ta muốn:

~~~java
Result<ApprovedOrder, OrderError> flat =
    parsed.flatMap(OrderPipelineExample::verifyInvoiceEligibility);
~~~

Nếu mapper **chỉ biến đổi giá trị**:

~~~java
Result<InvoiceLine, OrderError> output =
    flat.map(OrderPipelineExample::toInvoiceLine);
~~~

thì `map` là lựa chọn đúng.

**Đọc thành câu:** «Nếu parse thành công thì validate; nếu validate thành công thì tạo InvoiceLine; ở bất kỳ bước nào lỗi thì giữ lỗi ấy». Kiểu cho thấy điều này rõ hơn một chuỗi `try/catch` ẩn bên trong `filter`.

## 14. Case study: xác định miền dữ liệu và lỗi

Ta thiết kế công việc import đơn hàng:

~~~text
CSV adapter
   |
   v
RawOrderRow(lineNo, idText, centsText, statusText)
   |
   | parseRawOrder
   v
Result<ParsedOrder,OrderError>
   |
   | flatMap(verifyInvoiceEligibility)
   v
Result<ApprovedOrder,OrderError>
   |
   | map(toInvoiceLine)
   v
Result<InvoiceLine,OrderError>
   |
   | collect, giữ nguyên từng dòng
   v
List<Result<InvoiceLine,OrderError>>
~~~

Mỗi stage có một câu hỏi duy nhất:

1. **Parse:** cú pháp ID, số tiền, enum trạng thái có hợp lệ?
2. **Eligibility:** số tiền dương, đơn đã `APPROVED`?
3. **Projection:** từ đơn đủ điều kiện lấy các trường cần cho hóa đơn?
4. **Reporting:** xuất thành công và danh sách lỗi theo chính sách?

Ta dùng **mã lỗi có tên** để tránh thông báo mơ hồ:

~~~java
enum ErrorCode {
    MISSING_ID,
    INVALID_CENTS,
    INVALID_STATUS,
    NON_POSITIVE_AMOUNT,
    ORDER_NOT_APPROVED
}

record OrderError(int lineNumber, ErrorCode code, String detail) {}
~~~

Để có thể debug chính xác, lỗi lưu **số dòng nguồn**. Trong hệ thống thật, có thể cần thêm field, cột, correlation ID và dữ liệu an toàn được phép hiển thị; **không** tự động lưu thông tin nhạy cảm từ payload vào log.

## 15. Mã Java hoàn chỉnh: các stage được đặt tên

Ví dụ sau là **một class độc lập**, chạy được với Java 17+. Mã dùng `Result` tối giản tương đương phần trước nhưng khai báo dạng nested để toàn bộ ví dụ tự chứa.

~~~java
import java.util.List;
import java.util.Locale;
import java.util.Objects;
import java.util.function.Function;

public class OrderPipelineExample {
    enum Status { APPROVED, PENDING, CANCELLED }
    enum ErrorCode {
        MISSING_ID, INVALID_CENTS, INVALID_STATUS,
        NON_POSITIVE_AMOUNT, ORDER_NOT_APPROVED
    }

    record RawOrderRow(
        int lineNumber, String idText,
        String centsText, String statusText
    ) {}

    record ParsedOrder(
        int lineNumber, String id, long cents, Status status
    ) {}

    record ApprovedOrder(int lineNumber, String id, long cents) {}
    record InvoiceLine(int lineNumber, String orderId, long cents) {}
    record OrderError(
        int lineNumber, ErrorCode code, String detail
    ) {}

    sealed interface Result<T, E> permits Ok, Err {
        <R> R fold(
            Function<? super T, ? extends R> onOk,
            Function<? super E, ? extends R> onErr
        );

        default <U> Result<U, E> map(
            Function<? super T, ? extends U> function
        ) {
            return this.<Result<U, E>>fold(
                value -> new Ok<U, E>(function.apply(value)),
                error -> new Err<U, E>(error)
            );
        }

        default <U> Result<U, E> flatMap(
            Function<? super T, ? extends Result<U, E>> function
        ) {
            return this.<Result<U, E>>fold(
                value -> Objects.requireNonNull(function.apply(value)),
                error -> new Err<U, E>(error)
            );
        }
    }

    record Ok<T, E>(T value) implements Result<T, E> {
        Ok { Objects.requireNonNull(value); }

        public <R> R fold(
            Function<? super T, ? extends R> onOk,
            Function<? super E, ? extends R> onErr
        ) {
            return onOk.apply(value);
        }
    }

    record Err<T, E>(E error) implements Result<T, E> {
        Err { Objects.requireNonNull(error); }

        public <R> R fold(
            Function<? super T, ? extends R> onOk,
            Function<? super E, ? extends R> onErr
        ) {
            return onErr.apply(error);
        }
    }

    static Result<ParsedOrder, OrderError> parseRawOrder(
        RawOrderRow raw
    ) {
        if (raw.idText() == null || raw.idText().isBlank()) {
            return new Err<>(
                new OrderError(raw.lineNumber(),
                    ErrorCode.MISSING_ID, "ID trống")
            );
        }

        final long cents;
        try {
            if (raw.centsText() == null) {
                return new Err<>(
                    new OrderError(raw.lineNumber(),
                        ErrorCode.INVALID_CENTS, "Thiếu số tiền")
                );
            }
            cents = Long.parseLong(raw.centsText().trim());
        } catch (NumberFormatException e) {
            return new Err<>(
                new OrderError(raw.lineNumber(),
                    ErrorCode.INVALID_CENTS, "Số tiền sai định dạng")
            );
        }

        final Status status;
        try {
            if (raw.statusText() == null) {
                return new Err<>(
                    new OrderError(raw.lineNumber(),
                        ErrorCode.INVALID_STATUS, "Thiếu trạng thái")
                );
            }
            status = Status.valueOf(
                raw.statusText().trim().toUpperCase(Locale.ROOT)
            );
        } catch (IllegalArgumentException e) {
            return new Err<>(
                new OrderError(raw.lineNumber(),
                    ErrorCode.INVALID_STATUS,
                    "Trạng thái không được hỗ trợ")
            );
        }

        return new Ok<>(
            new ParsedOrder(raw.lineNumber(),
                raw.idText().trim(), cents, status)
        );
    }

    static Result<ApprovedOrder, OrderError>
    verifyInvoiceEligibility(ParsedOrder parsed) {
        if (parsed.cents() <= 0) {
            return new Err<>(
                new OrderError(parsed.lineNumber(),
                    ErrorCode.NON_POSITIVE_AMOUNT, "Số tiền phải dương")
            );
        }
        if (parsed.status() != Status.APPROVED) {
            return new Err<>(
                new OrderError(parsed.lineNumber(),
                    ErrorCode.ORDER_NOT_APPROVED, "Đơn chưa được duyệt")
            );
        }
        return new Ok<>(
            new ApprovedOrder(
                parsed.lineNumber(), parsed.id(), parsed.cents()
            )
        );
    }

    static InvoiceLine toInvoiceLine(ApprovedOrder approved) {
        return new InvoiceLine(
            approved.lineNumber(),
            approved.id(),
            approved.cents()
        );
    }

    static Result<InvoiceLine, OrderError> processRow(
        RawOrderRow raw
    ) {
        return parseRawOrder(raw)
            .flatMap(OrderPipelineExample::verifyInvoiceEligibility)
            .map(OrderPipelineExample::toInvoiceLine);
    }

    static List<Result<InvoiceLine, OrderError>> processAll(
        List<RawOrderRow> rows
    ) {
        return rows.stream()
            .map(OrderPipelineExample::processRow)
            .toList();
    }

    public static void main(String[] args) {
        List<RawOrderRow> rows = List.of(
            new RawOrderRow(1, "O-1", "1200", "APPROVED"),
            new RawOrderRow(2, "O-2", "oops", "APPROVED"),
            new RawOrderRow(3, "O-3", "500", "PENDING"),
            new RawOrderRow(4, "", "100", "APPROVED")
        );

        List<Result<InvoiceLine, OrderError>> results =
            processAll(rows);

        results.forEach(result -> {
            String message = result.fold(
                ok -> "OK " + ok.orderId()
                    + " cents=" + ok.cents(),
                error -> "ERROR line=" + error.lineNumber()
                    + " code=" + error.code()
            );
            System.out.println(message);
        });
    }
}
~~~

Với dữ liệu mẫu:

~~~text
OK O-1 cents=1200
ERROR line=2 code=INVALID_CENTS
ERROR line=3 code=ORDER_NOT_APPROVED
ERROR line=4 code=MISSING_ID
~~~

**Phạm vi của ví dụ:** Những trạng thái nghiệp vụ, điều kiện số tiền và chuỗi CSV đã được giản lược. Thực tế cần chính sách locale, đơn vị tiền, giới hạn giá trị, validation ID, định dạng ngày, trùng mã đơn và báo cáo lỗi theo yêu cầu. Ở đây trọng tâm là **các stage có chữ ký rõ**, không phải triển khai toàn bộ hệ thống hóa đơn.

## 16. Cách đọc một dòng processRow

~~~java
static Result<InvoiceLine, OrderError> processRow(RawOrderRow raw) {
    return parseRawOrder(raw)
        .flatMap(OrderPipelineExample::verifyInvoiceEligibility)
        .map(OrderPipelineExample::toInvoiceLine);
}
~~~

Người đọc không còn phải nhớ **cách** parse tiền hoặc **điều kiện** phê duyệt. Chỉ cần hiểu:

1. `parseRawOrder` chuyển `RawOrderRow` thành `Result<ParsedOrder,OrderError>`.
2. `flatMap` gọi `verifyInvoiceEligibility` **chỉ khi** bước parse thành công.
3. `map` tạo hóa đơn **chỉ khi** hai bước trước thành công.
4. Nhánh `Err` giữ nguyên lỗi đầu tiên phát sinh trên **dòng đang xử lý**.

### Chữ ký làm rõ nhánh bị bỏ qua

Với dòng số 2 có `"oops"`:

~~~text
parseRawOrder(row2)  -> Err(INVALID_CENTS)
verifyInvoiceEligibility -> không gọi
toInvoiceLine -> không gọi
processRow -> Err(INVALID_CENTS)
~~~

Đây là hợp đồng dễ kiểm hơn việc tạo một `null` tạm và dựa vào `filter(Objects::nonNull)` để bỏ qua.

## 17. Chia nhỏ không có nghĩa thay một dòng bằng mười wrapper vô nghĩa

Phản mẫu:

~~~java
static String stepA(String value) { return value.trim(); }
static String stepB(String value) { return value.toLowerCase(); }
static String stepC(String value) { return "ID-" + value; }
~~~

Ba hàm này có thể hợp lệ, nhưng nếu chỉ được dùng ở một nơi và không gắn tên với invariant miền, việc nhảy qua các phương thức có thể **kém rõ hơn** một phép chuẩn hóa có tên:

~~~java
static String canonicalOrderId(String raw) {
    return "ID-" + raw.trim().toLowerCase(Locale.ROOT);
}
~~~

Hãy tạo **hàm có tên** khi nó:

- Thiết lập một invariant có ý nghĩa.
- Được dùng nhiều nơi với cùng quy tắc.
- Cần kiểm thử riêng vì có giá trị biên hoặc nhánh lỗi.
- Giúp pipeline ở mức cao nói về **nghiệp vụ**, không về thao tác chi tiết.
- Là ranh giới tốt để đặt breakpoint và quan sát dữ liệu.

Đừng tạo helper chỉ vì «mỗi helper tối đa ba dòng». Mục tiêu là **giảm tải nhận thức**, không tăng số biểu tượng trong IDE.

## 18. Pure functions làm ranh giới stage đáng tin cậy

Một stage kiểu `A -> B` **không mặc nhiên thuần**. Type checker Java không biết nó có đọc đồng hồ, sửa biến toàn cục hay ghi log không.

~~~java
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger calls = new AtomicInteger();

List<Integer> results = List.of(1, 2, 3).stream()
    .map(value -> {
        calls.incrementAndGet();
        return value * value;
    })
    .toList();
~~~

Với mapper có side effect, thứ tự và số lần gọi có thể trở thành mối quan tâm. Một phép biến đổi thuần:

~~~java
static int square(int value) {
    return value * value;
}

List<Integer> results = List.of(1, 2, 3).stream()
    .map(value -> square(value))
    .toList();
~~~

Ở ví dụ thứ hai, giả định `square` và mã gọi nằm trong cùng một class; nếu hàm nằm trong lớp `PipelineHelpers` riêng, có thể dùng method reference `PipelineHelpers::square`.

**Chú ý:** hàm thuần đòi hỏi **các đầu vào được quan sát ổn định**. Một stage chỉ đọc `List<MutableItem>` nhưng các item bị luồng khác sửa vẫn có thể không cho kết quả xác định.

## 19. Không đưa I/O vào hàm parse hoặc validate thuần

~~~java
// Phản mẫu, các dependency giả định từ ứng dụng:
// static ApprovedOrder validate(ParsedOrder order) {
//     database.updateStatus(order.id(), "CHECKED");
//     logger.info("validated " + order.id());
//     return ...;
// }
~~~

Hàm `validate` vừa sửa database vừa trả một giá trị. Khi test, ta cần cả DB; khi retry, một cập nhật có thể xảy ra nhiều lần; khi `parallelStream` xử lý, thứ tự side effect khó xác định.

Thiết kế thay thế:

~~~text
Shell đọc dữ liệu I/O
         |
         v
Core: parse → validate → project
         |
         v
Decision / command values
         |
         v
Shell: lưu DB, ghi log, gửi thông báo
~~~

Nếu chính sách validation cần dữ liệu từ DB, shell có thể đọc một **snapshot value** cần thiết trước, rồi truyền nó vào stage quyết định. Điều này không có nghĩa mọi luồng xử lý có thể biến hoàn toàn thành thuần: việc đọc và lưu I/O vẫn cần quản lý lỗi, transaction và concurrency.

## 20. Khi đầu ra khác nhau về ngữ nghĩa: đặt tên lỗi

Tránh API:

~~~java
// Một null có thể nghĩa là trống, sai định dạng hoặc không đủ quyền.
static InvoiceLine processOrNull(RawOrderRow raw) { /* ... */ return null; }
~~~

Giả sử ba tình huống:

- Không có số tiền: `INVALID_CENTS`.
- Đơn chưa duyệt: `ORDER_NOT_APPROVED`.
- Dịch vụ tra cứu bị timeout: `REPOSITORY_TIMEOUT`.

Chúng **không tương đương**. Một lỗi parse có thể yêu cầu người dùng sửa CSV; một lệnh chưa duyệt có thể cần chờ; timeout có thể yêu cầu thử lại hoặc báo vận hành.

Việc đặt kiểu như `Result<InvoiceLine,OrderError>` giúp giữ thông tin. Nếu xử lý thêm lỗi hạ tầng, mở rộng `OrderError` bằng một nhánh có tên hoặc dùng một kiểu lỗi phù hợp theo ranh giới, **không bắt exception rồi trả `Optional.empty()`** một cách mù quáng.

Một pipeline dễ đọc không chỉ là chữ ký **happy path**. Nó cần giải thích **failure path**.

## 21. Đặt breakpoint tại ranh giới stage

Một lambda lồng sâu thường khó xem tên biến và trạng thái:

~~~java
// Phản mẫu thường gây khó debug:
// items.stream()
//     .map(x -> transform(normalize(parse(x))))
//     .filter(v -> validate(v) && canPublish(v))
//     .map(v -> project(v))
//     .toList();
~~~

Sau khi đặt tên:

~~~java
// Ví dụ dùng các stage có sẵn trong OrderPipelineExample:
return rows.stream()
    .map(OrderPipelineExample::processRow)
    .toList();
~~~

Debugger có thể dừng tại:

- `parseRawOrder`: xem nguyên văn dữ liệu thô, số dòng và nhánh parse.
- `verifyInvoiceEligibility`: xem object **đã parse**, số tiền và trạng thái.
- `toInvoiceLine`: xem dữ liệu **đủ điều kiện**, không còn cần xử lý lỗi cú pháp.
- `processRow`: xem kết quả cuối của một dòng, kể cả `Err`.

Lợi ích không chỉ ở công cụ IDE. Một hàm nhỏ với tham số có tên là **đơn vị suy luận** và có thể gọi trực tiếp trong unit test.

### Khi nào cần breakpoint có điều kiện?

Nếu dữ liệu lớn, đặt điều kiện theo mã hoặc dòng:

~~~text
raw.lineNumber() == 423
parsed.id().equals("O-431")
~~~

Hai biểu thức trên thuộc **hai stage khác nhau**: `raw` chỉ có ở parse, còn `parsed` chỉ có ở validate. Phân tách stage giúp điều kiện breakpoint dễ hiểu và tránh cast từ `Object`.

## 22. Biến trung gian có kiểu rõ là công cụ debug hợp lệ

Không nhất thiết phải ép mọi workflow thành một biểu thức duy nhất.

~~~java
static Result<InvoiceLine, OrderError> processRowVerbose(
    RawOrderRow raw
) {
    Result<ParsedOrder, OrderError> parsed =
        parseRawOrder(raw);

    Result<ApprovedOrder, OrderError> checked =
        parsed.flatMap(OrderPipelineExample::verifyInvoiceEligibility);

    Result<InvoiceLine, OrderError> invoice =
        checked.map(OrderPipelineExample::toInvoiceLine);

    return invoice;
}
~~~

Ví dụ này có cùng ngữ nghĩa với `processRow` khi các stage thuần và không thay đổi. Nhưng nó cho IDE ba điểm quan sát trực tiếp:

1. `parsed`: giá trị hoặc lỗi parse.
2. `checked`: đơn đủ điều kiện hoặc lỗi nghiệp vụ.
3. `invoice`: hóa đơn hoặc lỗi đã giữ nguyên.

Khi debug xong, có thể giữ cách viết này nếu nó tăng khả năng đọc. **Một dòng ngắn không tự tốt hơn ba dòng có kiểu và tên rõ.**

### Không ép phải tạo biến cho mọi phép toán

Nếu hai phép đơn giản diễn đạt tốt bằng `stream.filter(...).map(...)`, giữ nguyên cũng hợp lý. Chọn hình thức giảm **tải nhận thức**, không phải tối đa hóa số dòng.

## 23. Lazy evaluation làm việc debug có một bẫy

Java Stream là pipeline lười đối với phần lớn intermediate operation. Ví dụ:

~~~java
import java.util.List;
import java.util.stream.Stream;

Stream<Integer> pending = List.of(1, 2, 3).stream()
    .map(value -> value * 2);

// Lúc này chưa có terminal operation;
// việc map thường chưa diễn ra.

List<Integer> result = pending.toList();
System.out.println(result); // [2, 4, 6]
~~~

Đặt breakpoint trong lambda `map` có thể không dừng khi bạn mới **khai báo** pipeline. Nó chỉ dừng khi terminal operation cần tính mapper.

### Intermediate callback không phải nhật ký chính xác

~~~java
long count = List.of(1, 2, 3).stream()
    .map(value -> {
        System.out.println("mapped " + value);
        return value * 2;
    })
    .count();

System.out.println(count); // 3
~~~

Với nguồn đã biết kích thước, runtime có thể tính `count` **mà không thực hiện `map`**. Đừng coi số dòng `println` hoặc `peek` là bằng chứng mỗi phần tử đã đi qua một stage như thế nào.

**Cách debug tốt:** test trực tiếp `mapStage(value)` bằng dữ liệu xác định, hoặc tạo một bản quan sát dữ liệu sau terminal phù hợp. Nếu cần log nghiệp vụ **bắt buộc**, đặt nó tại ranh giới điều phối có hợp đồng riêng.

## 24. Tạo snapshot trung gian có chủ đích

Khi cần tìm lỗi giữa hai nửa pipeline, có thể tạm thời materialize:

~~~java
import java.util.List;

List<RawOrderRow> rawRows = loadRows(); // Biên I/O minh họa.

List<Result<ParsedOrder, OrderError>> parsedRows =
    rawRows.stream()
        .map(OrderPipelineExample::parseRawOrder)
        .toList();

// Tại đây có thể xem mọi dòng parse thành công hoặc lỗi.

List<Result<ApprovedOrder, OrderError>> approvedRows =
    parsedRows.stream()
        .map(result -> result.flatMap(
            OrderPipelineExample::verifyInvoiceEligibility
        ))
        .toList();
~~~

Ở ví dụ này, `loadRows()` là dependency giả định thuộc biên đọc dữ liệu; khối mã minh họa cách **chèn một ranh giới materialization**, không phải chương trình độc lập.

**Lợi ích:** xem dữ liệu của từng giai đoạn, so số dòng, đặt breakpoint, xác nhận lỗi.

**Chi phí và điều kiện:**

- Tạo thêm list/trung gian, dùng nhiều heap.
- Có thể thay đổi **thời điểm** thực thi callback.
- Nếu callback có I/O, randomness hay mutation, refactor có thể đổi **hành vi quan sát**.
- `toList()` giữ dữ liệu theo encounter order khi nguồn có thứ tự, nhưng không deep-copy payload mutable.
- Với nguồn rất lớn hoặc vô hạn, materialize toàn bộ có thể không khả thi.

Nên dùng snapshot **có kiểm soát** và có thể loại bỏ hoặc giới hạn sau khi tìm nguyên nhân, không tự động đặt `toList()` sau mọi phép `map` trong production.

## 25. Không gọi lại Stream đã được tiêu thụ

Một Stream không phải collection lưu dữ liệu để sử dụng nhiều lượt.

~~~java
import java.util.stream.Stream;

Stream<Integer> values = Stream.of(1, 2, 3);
long count = values.count();

// Sai: values đã được terminal tiêu thụ.
// List<Integer> again = values.map(x -> x * 2).toList();
~~~

Nếu cần nhiều phép thống kê:

~~~java
import java.util.List;

List<Integer> values = List.of(1, 2, 3);

long count = values.stream().count();
long sum = values.stream().mapToLong(Integer::longValue).sum();
~~~

Ta tạo **stream mới từ collection ổn định** cho mỗi terminal. Hoặc dùng collector/tổng hợp một lượt nếu chi phí duyệt lớn.

### Dùng Supplier khi thật sự cần trừu tượng nguồn

~~~java
import java.util.function.Supplier;
import java.util.stream.Stream;

Supplier<Stream<Integer>> source =
    () -> List.of(1, 2, 3).stream();

long size = source.get().count();
long sum = source.get().mapToLong(Integer::longValue).sum();
~~~

`Supplier` tạo stream mới, **không tái sử dụng một stream cũ**. Với nguồn I/O, mỗi `source.get()` có thể mở tài nguyên mới; phải quản lý close và chi phí riêng, không coi nó tương đương một collection trong RAM.

## 26. Bảo toàn thứ tự khi tách pipeline

Các phép trong Stream **không luôn hoán đổi được**.

~~~java
import java.util.List;

List<Integer> xs = List.of(9, 4, 7, 1, 3);

List<Integer> smallestTwo = xs.stream()
    .sorted()
    .limit(2)
    .toList(); // [1, 3]

List<Integer> firstTwoSorted = xs.stream()
    .limit(2)
    .sorted()
    .toList(); // [4, 9]
~~~

Đổi `sorted` và `limit` **đổi semantics**.

Tương tự:

- `filter` trước `map` có thể khác `map` trước `filter` nếu predicate kiểm trên kiểu/giá trị khác.
- `distinct` sau chuẩn hóa chuỗi có thể loại nhiều phần tử hơn `distinct` trước chuẩn hóa.
- `findFirst` trên nguồn có encounter order khác `findAny` về hợp đồng phần tử được chọn.
- `sorted` và `forEachOrdered` có chi phí/thứ tự khác `forEach`.
- `skip`/`limit` phụ thuộc vị trí và số phần tử trước đó.

### Tách hàm mà giữ luật tương đương

Một bước refactor an toàn cần xác định:

\[
\operatorname{oldPipeline}(input)
\equiv
\operatorname{newPipeline}(input)
\]

về **mọi quan sát mà hợp đồng yêu cầu**: giá trị, thứ tự, lỗi và hiệu ứng. Bằng nhau về tập phần tử chưa chắc đủ nếu người dùng quan tâm thứ tự.

## 27. Khi nào có thể đổi chỗ map và filter?

Xét danh sách số nguyên:

~~~java
List<Integer> xs = List.of(1, 2, 3, 4);

List<Integer> a = xs.stream()
    .filter(n -> n % 2 == 0)
    .map(n -> n * n)
    .toList(); // [4, 16]
~~~

Nếu muốn ánh xạ trước rồi lọc **vẫn chỉ giữ số xuất phát chẵn**, cần chuyển điều kiện đúng kiểu:

~~~java
List<Integer> b = xs.stream()
    .map(n -> n * n)
    .filter(square -> square % 4 == 0)
    .toList(); // [4, 16] với input int của ví dụ.
~~~

Hai pipeline cho cùng kết quả **trên dữ liệu đang xét** nhưng không nên dùng kết quả một ví dụ để suy ra chúng tương đương cho mọi kiểu mapper và mọi miền. Nếu mapper mất thông tin, có side effect, ném exception hoặc phép toán số học có quy tắc riêng, việc đổi thứ tự có thể sai.

Hãy ghi một **luật biến đổi** rồi chứng minh/kiểm thử luật trên miền hợp đồng trước khi tối ưu hay refactor vị trí stage.

## 28. Ngoại lệ: một pipeline gọn không được giấu đường lỗi

~~~java
// Không nên đặt try/catch tùy tiện giữa lambda:
// rows.stream().map(row -> {
//     try {
//         return Long.parseLong(row.centsText());
//     } catch (Exception any) {
//         return 0L; // Sai nếu 0 cũng là giá trị hợp lệ.
//     }
// }).toList();
~~~

Hàm parse riêng:

~~~java
static Result<Long, OrderError> parseCents(RawOrderRow row) {
    if (row.centsText() == null) {
        return new Err<>(
            new OrderError(row.lineNumber(),
                ErrorCode.INVALID_CENTS, "Thiếu số tiền")
        );
    }
    try {
        return new Ok<>(Long.parseLong(row.centsText().trim()));
    } catch (NumberFormatException error) {
        return new Err<>(
            new OrderError(row.lineNumber(),
                ErrorCode.INVALID_CENTS, "Không phải số nguyên")
        );
    }
}
~~~

Kiểu kết quả thể hiện **cả nhánh thất bại**. Việc tách helper có tên cho phép kiểm riêng: null, chuỗi rỗng, dấu âm, khoảng trắng, `Long.MIN_VALUE`, `Long.MAX_VALUE` và chuỗi vượt giới hạn.

### Checked exception trong hàm bậc cao

`java.util.function.Function<T,R>.apply` không khai báo checked exception. Vì vậy:

~~~java
// KHÔNG BIÊN DỊCH trực tiếp nếu readString ném IOException:
// paths.stream().map(java.nio.file.Files::readString).toList();
~~~

Nên tách thao tác I/O khỏi core nếu phù hợp; nếu phải xử lý lỗi trong pipeline, cần một adapter có hợp đồng `throws`/`Result` được xác định. Đừng bắt mọi `Exception` rồi trả `null` để code tiếp tục «cho đẹp».

## 29. Giữ vị trí nguồn và correlation ID qua các stage

Trong một pipeline dài, dữ liệu thường bị mất ngữ cảnh nguồn:

~~~java
List<String> ids = rawRows.stream()
    .map(RawOrderRow::idText)
    .toList();
~~~

Đầu ra chỉ có ID; khi gặp ID lỗi, khó biết nó đến từ dòng nào. Vì vậy:

~~~java
record IdentifiedValue<T>(
    int lineNumber, String correlationId, T value
) {}
~~~

Ta có thể mang theo provenance:

~~~java
IdentifiedValue<ParsedOrder> tagged =
    new IdentifiedValue<>(10, "req-123", parsedOrder);
~~~

Đây là ví dụ dùng các giá trị `parsedOrder` đã có từ ngữ cảnh ứng dụng; trọng tâm là cách giữ **lineNumber/correlationId** qua stage. Khi dùng dữ liệu nhạy cảm, correlation ID nên là định danh được phép ghi nhận, không chứa token hoặc PII từ request.

### Có nhất thiết tạo generic wrapper?

Không. Case study giữ `lineNumber` trực tiếp trong các record. Wrapper `IdentifiedValue<T>` chỉ đáng dùng khi nhiều luồng xử lý khác nhau cần một metadata chung.

**Đánh đổi:** mọi kiểu trung gian thêm wrapper làm code dài hơn. Chỉ giữ metadata **được sử dụng thực tế** cho debug, audit hoặc báo cáo lỗi.

## 30. Tổng hợp kết quả mà không làm mất lỗi

Sau `processAll`, ta có:

~~~java
List<Result<InvoiceLine, OrderError>> outcomes =
    OrderPipelineExample.processAll(rows);
~~~

Ta có thể tạo hai danh sách ở tầng báo cáo:

~~~java
import java.util.List;
import java.util.stream.Stream;

List<InvoiceLine> accepted = outcomes.stream()
    .flatMap(outcome -> outcome.fold(
        invoice -> Stream.of(invoice),
        error -> Stream.<InvoiceLine>empty()
    ))
    .toList();

List<OrderError> rejected = outcomes.stream()
    .flatMap(outcome -> outcome.fold(
        invoice -> Stream.<OrderError>empty(),
        error -> Stream.of(error)
    ))
    .toList();
~~~

Đây là **chính sách báo cáo rõ ràng**:

- Giữ toàn bộ `outcomes` khi cần truy ngược từng dòng.
- Tạo `accepted` để xuất dữ liệu hợp lệ.
- Tạo `rejected` để người dùng sửa dữ liệu.

**Quan trọng:** phép `Stream.empty()` ở đây chỉ xuất hiện tại **bước tổng hợp đã chọn chính sách**, sau khi `Err(error)` được giữ trong kết quả trung gian. Nó không xóa lỗi ngay từ bước parse.

### Duyệt hai lần có phải vấn đề?

`outcomes` là `List` đã materialize, nên hai lần tạo stream là hợp lệ. Nếu dữ liệu quá lớn, có thể sử dụng collector một lượt với accumulator cục bộ và finisher tạo snapshot. Đừng tối ưu bằng cách bỏ qua lỗi hoặc đưa mutable list chia sẻ vào `parallelStream().forEach(...)`.

## 31. Bất biến dữ liệu giúp việc chia stage đáng tin hơn

Một record Java chỉ có field final, **không tự deep-immutable**:

~~~java
import java.util.ArrayList;
import java.util.List;

record Batch(List<String> rows) {}

List<String> mutable = new ArrayList<>(List.of("A"));
Batch batch = new Batch(mutable);
mutable.add("B");

System.out.println(batch.rows()); // [A, B]
~~~

Nếu stage đầu tạo `Batch` rồi stage sau giả định nó là snapshot, việc sửa list gốc làm đầu vào biến đổi ngoài ý muốn.

~~~java
record SafeBatch(List<String> rows) {
    SafeBatch {
        rows = List.copyOf(
            java.util.Objects.requireNonNull(rows)
        );
    }
}
~~~

Vì `String` bất biến, trường `rows` của `SafeBatch` ổn định về cấu trúc và nội dung phần tử theo ngữ nghĩa thường dùng. Với phần tử mutable, `List.copyOf` là **copy nông**; muốn snapshot thật cần bảo vệ từng phần tử theo hợp đồng.

**Đối với debugging:** một giá trị intermediate có invariant ổn định cho phép tái hiện lỗi tại một stage độc lập mà không phụ thuộc thứ tự các stage khác.

## 32. Tránh mô hình hóa mọi stage bằng Object hoặc Map

Một pipeline động:

~~~java
// Phản mẫu kiểu yếu:
// Object parse(Object raw) { ... }
// Object verify(Object parsed) { ... }
// Object format(Object value) { ... }
~~~

đánh mất khả năng kiểm tra kiểu ở compile time. Người đọc phải nhớ «Object này hiện chứa gì?». Các phép ép kiểu có thể thất bại muộn khi chạy.

Nếu dữ liệu thực sự đa dạng, dùng một ADT/`sealed interface` với các nhánh có tên:

~~~java
sealed interface ImportEvent
    permits ParsedEvent, RejectedEvent {}

record ParsedEvent(ParsedOrder value) implements ImportEvent {}
record RejectedEvent(OrderError error) implements ImportEvent {}
~~~

Nếu mọi stage đã có một kiểu miền cụ thể, chỉ dùng `record` trực tiếp có thể đơn giản hơn.

**Không lạm dụng generic:** `Pipeline<A,B,C,D,E>` có nhiều tham số kiểu không tự rõ ràng hơn ba hàm với chữ ký trực tiếp. Hãy ưu tiên abstraction vừa đủ cho nghiệp vụ.

## 33. Khi nào dùng Function.andThen và compose?

Hai hàm thuần trả giá trị thông thường:

~~~java
import java.util.Locale;
import java.util.function.Function;

Function<String, String> trim = String::trim;
Function<String, String> upper =
    s -> s.toUpperCase(Locale.ROOT);

Function<String, String> canonical =
    trim.andThen(upper);

System.out.println(canonical.apply(" ab ")); // AB
~~~

`andThen` nghĩa là **chạy hàm thứ nhất rồi hàm thứ hai**; `compose` chạy hàm cung cấp làm đối số **trước**:

~~~java
Function<String, String> same =
    upper.compose(trim);
~~~

Với hai hàm trả `Result`:

~~~text
parse: Raw -> Result<Parsed,E>
verify: Parsed -> Result<Approved,E>
~~~

`parse.andThen(verify)` không có kiểu khớp, vì `verify` chờ `Parsed` chứ không chờ `Result<Parsed,E>`. Ta cần:

~~~java
Function<RawOrderRow, Result<ApprovedOrder, OrderError>> combined =
    raw -> OrderPipelineExample.parseRawOrder(raw)
        .flatMap(OrderPipelineExample::verifyInvoiceEligibility);
~~~

**Học thuộc kiểu chứ không học thuộc cú pháp:** `flatMap` là cách hợp thành stage tạo ra ngữ cảnh lỗi, không phải trang trí code cho có phong cách hàm.

## 34. Tính lười, caching và thời điểm đánh giá

Tách một stage có thể đổi thời điểm tính toán nếu thêm materialization:

~~~java
// Dạng A: xử lý lười đến terminal.
List<Integer> a = source.stream()
    .map(this::expensiveMapping)
    .filter(this::eligible)
    .toList();

// Dạng B: tính toàn bộ mapping trước rồi mới filter.
List<Integer> intermediates = source.stream()
    .map(this::expensiveMapping)
    .toList();

List<Integer> b = intermediates.stream()
    .filter(this::eligible)
    .toList();
~~~

Đây là mã **minh họa trong một instance có các method `expensiveMapping` và `eligible`**, không phải class độc lập.

Nếu mapper/predicate thuần, các phần tử đều được duyệt và quy tắc giữ nguyên, hai cách có thể cho cùng output theo thứ tự của nguồn. Nhưng:

- Dạng B cấp phát một list trung gian và cần hai pipeline.
- Với short-circuit như `findFirst`, dạng A có thể xử lý ít phần tử hơn; dạng B đã map cả nguồn trước.
- Nếu source hoặc callback có side effect/biến thiên, cách tách có thể thay đổi cả kết quả quan sát.
- Nếu mapper rất tốn công, caching chỉ có ích khi **kết quả trung gian thật sự được tái sử dụng**.

**Quy tắc:** trước khi đưa `toList()` vào giữa pipeline, xác định mình đang đổi **ngữ nghĩa tính lười**, **bộ nhớ** hoặc **số lượt thực thi** hay không.

## 35. Đánh đổi giữa một lần duyệt và nhiều stage đã materialize

Một pipeline trên 1 triệu phần tử có thể được đọc tốt khi chia thành các **hàm được tham chiếu**, nhưng vẫn chạy **một lượt**:

~~~java
List<InvoiceLine> invoices = rows.stream()
    .map(OrderPipelineExample::processRow)
    .flatMap(result -> result.fold(
        invoice -> java.util.stream.Stream.of(invoice),
        error -> java.util.stream.Stream.<InvoiceLine>empty()
    ))
    .toList();
~~~

Đây là một lựa chọn **chỉ lấy các hóa đơn hợp lệ**. Nếu cần thông báo lỗi, phải giữ `Result` hoặc ghi nhận lỗi ở một bước khác có hợp đồng rõ. Không copy kiểu này khi yêu cầu là báo cáo mọi dòng bị từ chối.

**Tách hàm** không bắt buộc **tách lần duyệt**. Ta có thể tạo các hàm `parseRawOrder`, `verifyInvoiceEligibility`, `toInvoiceLine` và vẫn chạy chúng nối tiếp trên từng phần tử trong một pipeline lười.

Chỉ materialize trung gian khi cần:

- Debug một tập kết quả cụ thể.
- Tái sử dụng dữ liệu giữa nhiều terminal.
- Phân nhánh xử lý độc lập.
- Lưu snapshot/batch theo yêu cầu.
- Giới hạn ranh giới retry hoặc I/O.

Mỗi nhu cầu ấy có chi phí bộ nhớ, backpressure và vòng đời cần đánh giá.

## 36. Khi chuyển sang parallel Stream, hợp đồng phải vững hơn

Chia nhỏ pipeline thành hàm thuần tạo cơ hội chạy song song an toàn hơn, nhưng **không tự bảo đảm** mọi pipeline có thể chạy `parallel()` hoặc sẽ nhanh hơn.

~~~java
List<Result<InvoiceLine, OrderError>> outcomes =
    rows.parallelStream()
        .map(OrderPipelineExample::processRow)
        .toList();
~~~

Với nguồn `List` ổn định, các mapper thuần và không có shared state bị mutate, `toList()` giữ encounter order của nguồn trong giá trị đầu ra. **Tuy nhiên**:

- Thứ tự thực thi `processRow` giữa các luồng không được bảo đảm.
- Nếu stage đọc cấu hình mutable, đồng hồ hoặc gọi network, kết quả có thể thay đổi.
- Nếu stage dùng accumulator mutable được chia sẻ, có thể có data race.
- Exception và callback có hiệu ứng có thể được quan sát theo thứ tự khác.
- Dữ liệu nhỏ hoặc stage rất rẻ có thể chạy **chậm hơn** khi song song do overhead.

Ví dụ sai:

~~~java
import java.util.ArrayList;
import java.util.List;

List<OrderError> errors = new ArrayList<>();

rows.parallelStream().forEach(row -> {
    Result<InvoiceLine, OrderError> result =
        OrderPipelineExample.processRow(row);

    result.fold(
        invoice -> null,
        error -> {
            errors.add(error); // SAI: ArrayList chia sẻ giữa luồng.
            return null;
        }
    );
});
~~~

Ngay cả khi thay `errors` bằng một collection thread-safe, thứ tự lỗi được thêm vẫn có thể phụ thuộc lịch chạy. Tốt hơn là giữ `List<Result<...>>` theo thứ tự đầu vào rồi tổng hợp sau bằng một quy tắc rõ.

### Tính đúng khác tính xác định khác hiệu năng

Khi đánh giá refactor cho song song, kiểm **ba trục**:

1. **An toàn luồng:** có state chia sẻ bị ghi sai hợp đồng không?
2. **Tính xác định:** các output cần bảo đảm có giống nhau qua những lần chạy không?
3. **Khả năng tăng tốc:** phép đo trên workload thực có cho thấy song song có lợi không?

Đừng thay `stream()` bằng `parallelStream()` như một bước tối ưu hóa chỉ dựa trên sự ngắn gọn của pipeline.

## 37. Kiểm thử từng stage trước khi kiểm cả pipeline

Ví dụ case study tạo ra các **đơn vị kiểm thử nhỏ**:

~~~java
// Đặt trong OrderPipelineExample để truy cập các nested types.
static void testParse() {
    RawOrderRow raw = new RawOrderRow(
        7, " O-7 ", " 2500 ", " approved "
    );

    Result<ParsedOrder, OrderError> result = parseRawOrder(raw);

    boolean correct = result.fold(
        order -> order.lineNumber() == 7
            && order.id().equals("O-7")
            && order.cents() == 2500L
            && order.status() == Status.APPROVED,
        error -> false
    );

    assert correct;
}
~~~

Một test khác chỉ quan tâm validation:

~~~java
static void testEligibility() {
    ParsedOrder pending = new ParsedOrder(
        9, "O-9", 500L, Status.PENDING
    );

    Result<ApprovedOrder, OrderError> result =
        verifyInvoiceEligibility(pending);

    assert result.fold(
        approved -> false,
        error -> error.code() == ErrorCode.ORDER_NOT_APPROVED
            && error.lineNumber() == 9
    );
}
~~~

Ta không cần tạo file CSV, database hoặc giả lập HTTP để kiểm `parseRawOrder` và `verifyInvoiceEligibility`.

> **Lưu ý chạy test:** Các đoạn dùng Java `assert` chỉ kiểm khi bật `-ea`. Trong dự án thực tế, JUnit assertions là một lựa chọn rõ ràng hơn cho CI; ví dụ dùng `assert` để tập trung vào logic.

## 38. Kiểm thử cả nhánh lỗi và thứ tự

Một pipeline đúng không chỉ cần output hợp lệ. Nó còn phải **giữ vị trí và loại lỗi**:

~~~java
// Đặt trong OrderPipelineExample.
static void testAllRows() {
    List<RawOrderRow> rows = List.of(
        new RawOrderRow(1, "A", "100", "APPROVED"),
        new RawOrderRow(2, "B", "xyz", "APPROVED"),
        new RawOrderRow(3, "C", "200", "PENDING"),
        new RawOrderRow(4, "D", "-1", "APPROVED")
    );

    List<Result<InvoiceLine, OrderError>> actual =
        processAll(rows);

    assert actual.size() == 4; // Không bị xóa mất dòng lỗi.

    assert actual.get(0).fold(
        invoice -> invoice.orderId().equals("A"),
        error -> false
    );

    assert actual.get(1).fold(
        invoice -> false,
        error -> error.lineNumber() == 2
            && error.code() == ErrorCode.INVALID_CENTS
    );

    assert actual.get(2).fold(
        invoice -> false,
        error -> error.code() == ErrorCode.ORDER_NOT_APPROVED
    );

    assert actual.get(3).fold(
        invoice -> false,
        error -> error.code() == ErrorCode.NON_POSITIVE_AMOUNT
    );
}
~~~

Test này giúp phát hiện hai lớp lỗi:

- **Lỗi giá trị:** stage parse hoặc validation trả nhầm mã lỗi.
- **Lỗi cấu trúc pipeline:** `filter` vô tình bỏ dòng hoặc đổi thứ tự, khiến danh sách không còn khớp input.

**Đề xuất:** ở những hệ thống quan trọng, tạo test ví dụ độc lập cho từng loại lỗi, rồi bổ sung test property hoặc model-based với nhiều dữ liệu ngẫu nhiên.

## 39. Property-based testing cho phép biến đổi thuần

Các stage có chữ ký rõ tạo điều kiện phát biểu property:

~~~text
Với mọi raw row hợp lệ:
  parse(raw) = Ok(parsed) => parsed.id không trống.

Với mọi parsed order:
  validate(parsed) = Ok(approved)
    => approved.cents > 0.

Với mọi approved order:
  toInvoiceLine(approved).lineNumber
    == approved.lineNumber.
~~~

Ví dụ đơn giản:

~~~java
// Đặt trong OrderPipelineExample.
static void verifyProjectionLaw(ApprovedOrder approved) {
    InvoiceLine invoice = toInvoiceLine(approved);

    assert invoice.lineNumber() == approved.lineNumber();
    assert invoice.orderId().equals(approved.id());
    assert invoice.cents() == approved.cents();
}
~~~

Với một bộ sinh `ApprovedOrder` hợp lệ, có thể kiểm hàng trăm trường hợp mà không cần dựng toàn bộ workflow.

**Nhưng chú ý miền:** trong mã minh họa, Java `record ApprovedOrder` không có constructor validation, nên test có thể sinh một `ApprovedOrder` với số tiền âm. Property về **bảo toàn trường** vẫn đúng, nhưng property «mọi ApprovedOrder có cents dương» chỉ đúng khi giá trị được tạo qua `verifyInvoiceEligibility` hoặc khi constructor bảo vệ invariant. Hãy phân biệt **bất biến do tên kiểu gợi ý** với **bất biến compiler/constructor thực sự bảo đảm**.

### Kiểm luật tương đương trước và sau refactor

Với dữ liệu nhỏ có oracle độc lập, so:

\[
\operatorname{behaviorBefore}(rows)
=\operatorname{behaviorAfter}(rows)
\]

theo những quan sát có ý nghĩa. Nếu bản cũ **đã sai** (ví dụ nuốt lỗi), thay đổi hành vi phải được ghi thành **quyết định sửa bug**, không mô tả sai là refactor thuần túy «không thay đổi semantics».

## 40. Đo độ rõ và hiệu năng sau khi chia pipeline

Tách hàm không nhất thiết tạo thêm collection hoặc vòng duyệt; chi phí runtime có thể gần với phiên bản gốc, và JVM có thể inline các hàm nhỏ theo hoàn cảnh. Tuy nhiên, không được khẳng định mọi wrapper đều **miễn phí**.

| Tiêu chí | Câu hỏi đánh giá |
|---|---|
| **Độ rõ của chữ ký** | Có biết input/output và đường lỗi ở từng stage không? |
| **Độ tập trung trách nhiệm** | Một stage có một lý do thay đổi chính không? |
| **Độ sâu nhảy hàm** | Muốn hiểu tác vụ thường ngày phải mở bao nhiêu file/helper? |
| **Khả năng debug** | Có thể đặt breakpoint hoặc test một stage độc lập không? |
| **Allocation** | Có tạo `Result`, record, list trung gian không cần thiết không? |
| **Số lượt duyệt** | Có vô tình chạy nhiều terminal operation trên nguồn lớn không? |
| **Tính lười** | Có materialize trước những thao tác có short-circuit không? |
| **Thứ tự** | Có giữ encounter order và thứ tự lỗi mong muốn không? |
| **Hiệu ứng** | Có thay đổi số lần gọi DB, log, HTTP hoặc bộ đếm không? |
| **Khả năng kiểm thử** | Stage còn cần I/O không, hay có thể dùng dữ liệu bất biến? |

Với hiệu năng quan trọng, đo trên input đại diện và hai workload:

1. **Nhiều dòng hợp lệ:** parsing, validation, tạo kết quả.
2. **Nhiều dòng lỗi:** tạo `Err` và tổng hợp báo cáo.

Quan sát throughput, allocation rate, live heap và thời gian CPU. Sử dụng benchmark phù hợp (ví dụ JMH) thay vì dựa trên một lượt `System.nanoTime()`. **Không chấp nhận mất lý do lỗi chỉ để pipeline ít cấp phát hơn** nếu hợp đồng cần báo cáo lỗi.

## 41. Phương pháp refactor pipeline dài theo từng bước nhỏ

Để tránh làm đổi hành vi trong một lần sửa lớn:

1. **Bước 1:** Ghi lại hợp đồng hiện tại.
2. **Bước 2:** Xác định thứ tự stage và kiểu trung gian.
3. **Bước 3:** Tách một lambda thành một hàm có tên.
4. **Bước 4:** Viết test riêng cho hàm và test toàn pipeline.
5. **Bước 5:** Lặp lại với stage tiếp theo.
6. **Bước 6:** Làm rõ dữ liệu bị loại và nhánh lỗi.
7. **Bước 7:** Chuyển I/O/side effect ra biên nếu được phép thay đổi kiến trúc.
8. **Bước 8:** Kiểm điều kiện tương đương, thứ tự và hiệu năng.

### Bước 1: Chụp đầu vào–đầu ra của bản hiện tại

Giữ một nhóm ví dụ:

~~~text
Input hợp lệ -> output đúng.
Input thiếu dữ liệu -> hành vi đã được đặc tả.
Input sai định dạng -> mã lỗi mong muốn.
Input không đủ điều kiện -> bị loại hay báo lỗi?
Input rỗng -> danh sách kết quả gì?
Input rất lớn -> thời gian/bộ nhớ giới hạn nào?
~~~

Nếu bản cũ nuốt lỗi, hãy **ghi rõ đó là bug cần sửa**, không yêu cầu bản mới tái hiện bug.

### Bước 2: Vẽ sơ đồ kiểu

~~~text
RawRow
  -> Result<Parsed,E>
  -> Result<Validated,E>
  -> Result<Output,E>
~~~

Nếu một stage thay đổi `E` thành kiểu lỗi khác, phải **thiết kế phép chuyển lỗi rõ** (ví dụ `ParseError` và `RuleError` cùng được nâng lên `PipelineError`). Không dùng `Object` hoặc cast để ép hai lỗi khác nhau thành cùng một kiểu.

### Bước 3–5: Tách và xác minh từng đoạn

Tách `parseRawOrder` trước, chạy test parse và pipeline; sau đó tách `verifyInvoiceEligibility`, chạy lại; cuối cùng tách `toInvoiceLine`. Nếu một phép đổi gây sai, phạm vi điều tra nhỏ và dễ truy vết.

### Bước 6–8: Quyết định kiến trúc, không trá hình thành format

Chuyển `filter` nuốt lỗi thành `Result` **là thay đổi hợp đồng**, không chỉ đổi style. Di chuyển I/O hoặc thay đổi retry có thể ảnh hưởng số hiệu ứng. Phải được kiểm và tài liệu hóa như một thay đổi hành vi có chủ đích.

## 42. Những phản mẫu dễ gặp

| Phản mẫu | Hậu quả | Cải thiện |
|---|---|---|
| Lambda 30 dòng với nhiều if/catch | Khó biết trách nhiệm và đặt breakpoint | Tách stage theo nghiệp vụ |
| Helper tên `step1`, `transform2` | Tăng số method nhưng không tăng ý nghĩa | Tên thể hiện invariant/quy tắc |
| `Map<String,Object>` giữa mọi bước | Cast và lỗi runtime | Record/ADT có kiểu rõ |
| Trả `null` cho mọi lỗi | Che nguyên nhân thất bại | `Result<T,E>` với mã lỗi |
| `filter` bỏ dòng sai định dạng | Mất vị trí/lý do lỗi | Giữ `Err` đến bước báo cáo |
| `map` với mapper trả `Result` rồi lồng nhiều tầng | Khó hợp thành | `flatMap` trên `Result` |
| `flatMap` cho mapper trả B thông thường | Sai hợp đồng kiểu | `map` |
| `peek` để audit bắt buộc | Callback có thể không chạy đủ | Điều phối I/O riêng |
| `toList()` sau mỗi stage | Nhiều bộ nhớ/lượt duyệt | Chỉ materialize khi cần |
| Dùng lại một `Stream` sau terminal | `IllegalStateException` hoặc sai API | Tạo stream mới từ nguồn phù hợp |
| Đổi `sorted` và `limit` | Thay đổi tập/thứ tự kết quả | Giữ luật thứ tự |
| Dùng mutable `ArrayList` trong parallel forEach | Data race, mất phần tử | `collect`/`toList` đúng hợp đồng |
| Tên kiểu chỉ mang lời hứa, không validate invariant | Object «Approved» có thể sai | Factory/constructor bảo vệ bất biến |
| Đọc clock/config trong helper tưởng thuần | Kết quả khác nhau khó tái hiện | Đưa snapshot vào tham số |
| Tạo wrapper generic phức tạp cho một phép cộng | Khó đọc hơn code gốc | Giữ trực tiếp phép đơn giản |
| Chỉ so kết quả thành công sau refactor | Bỏ sót thay đổi lỗi và thứ tự | Kiểm failure paths và provenance |

## 43. Bài tập vận dụng

**Bài 1 — Đọc chữ ký.** Với `parse: Raw -> Result<Parsed,E>`, `check: Parsed -> Result<Valid,E>` và `project: Valid -> Output`, hãy viết kiểu kết quả sau từng bước hợp thành.

**Bài 2 — Dấu hiệu pipeline khó đọc.** Nêu ít nhất bốn dấu hiệu của một pipeline cần tách và vì sao mỗi dấu hiệu cản trở debug.

**Bài 3 — Map hay flatMap?** `Optional<User>` có `User::profile` trả `Optional<Profile>`. Dùng `map` và `flatMap` lần lượt được kiểu gì?

**Bài 4 — Đổi map sai.** Với `Result<Parsed,E>` và `validate: Parsed -> Result<Approved,E>`, dùng `map(validate)` sẽ tạo kiểu nào? Vì sao `flatMap` phù hợp hơn?

**Bài 5 — Đặt tên hàm.** Hãy đặt tên có ý nghĩa cho ba bước: chuẩn hóa mã khách, kiểm điều kiện xuất hóa đơn và tạo dòng hóa đơn.

**Bài 6 — Ranh giới dữ liệu.** Vì sao kiểu `ParsedOrder` nên khác `RawOrderRow`? Vì sao `ApprovedOrder` có thể cần khác `ParsedOrder`?

**Bài 7 — Invariant.** Một record tên `PositiveAmount(long cents)` không có validation. Chỉ riêng tên kiểu có đủ để bảo đảm cents dương không? Cách sửa?

**Bài 8 — Lỗi bị lọc mất.** Một import pipeline dùng `filter(row -> parse(row).isPresent())`. Với yêu cầu báo mọi dòng lỗi, điều gì sai? Thiết kế đầu ra phù hợp.

**Bài 9 — Bảo toàn vị trí.** Khi một dòng số 47 parse tiền thất bại, cách nào giữ được `lineNumber` đến báo cáo cuối?

**Bài 10 — Breakpoint.** Với case study, nên đặt breakpoint ở đâu nếu muốn biết vì sao đơn `O-12` không được xuất hóa đơn?

**Bài 11 — Snapshot trung gian.** Dùng `toList()` giữa hai stage có ích khi nào? Nêu hai chi phí hoặc thay đổi semantics có thể xảy ra.

**Bài 12 — Stream single-use.** Vì sao gọi `count()` rồi `map(...).toList()` trên cùng một `Stream` không đúng? Nêu hai cách tạo nhiều terminal hợp lệ.

**Bài 13 — Thứ tự.** Với `[9,4,7,1,3]`, tính `sorted().limit(2)` và `limit(2).sorted()`. Vì sao chúng khác?

**Bài 14 — Thứ tự và song song.** Với ordered `List`, `parallelStream().map(pureFn).toList()` có bảo đảm thứ tự kết quả không? Thứ tự callback chạy thì sao?

**Bài 15 — Mở rộng lỗi.** Stage parse trả `ParseError` còn stage validation trả `BusinessError`. Làm thế nào để hợp thành mà không ép cả hai thành `Object`?

**Bài 16 — Checked exception.** Vì sao `Stream.map(Files::readString)` không khớp `Function<Path,String>`? Đề xuất một đường đi thay thế.

**Bài 17 — Phân loại filter.** Việc lọc sản phẩm hết hàng và việc bỏ bản ghi CSV sai định dạng khác nhau thế nào về yêu cầu thông tin?

**Bài 18 — Thử nghiệm lỗi.** Viết bốn ca kiểm cho `processAll`: thành công, sai số tiền, chưa duyệt và ID rỗng. Cần kiểm những trường nào?

**Bài 19 — Property.** Viết ít nhất ba property cho `parseRawOrder`/`toInvoiceLine`, chỉ rõ miền input phải sinh.

**Bài 20 — Functional core.** Một pipeline đọc DB, tính giảm giá, ghi file, gửi email. Những bước nào nên tách thành hàm thuần, bước nào thuộc shell?

**Bài 21 — Logging.** Vì sao không dùng `peek` như cơ chế gửi thông báo hoặc audit không được mất sự kiện?

**Bài 22 — Hiệu năng.** So sánh việc tách thành ba hàm được gọi trong **một Stream** với việc thêm hai `toList()` trung gian. Khác biệt nào cần đo?

**Bài 23 — Refactor hay sửa bug?** Bản cũ nuốt `INVALID_CENTS`, bản mới trả `Err`. Đây có phải refactor hoàn toàn không đổi hành vi không?

**Bài 24 — Quyết định thiết kế.** Một pipeline chỉ có `filter` thuần, `map` thuần và `toList` trên 20 phần tử, dễ đọc, có cần tách thành nhiều class/helper không? Giải thích.

### Gợi ý đáp án

1. `parse` cho `Result<Parsed,E>`; `flatMap(check)` cho `Result<Valid,E>`; `map(project)` cho `Result<Output,E>`.
2. Lambda dài gây khó đặt breakpoint; kiểu động cần cast; lỗi bị filter mất; I/O ẩn khó test; nhiều `map/flatMap` lồng nhau khó theo dõi tầng kiểu.
3. `map` cho `Optional<Optional<Profile>>`; `flatMap` cho `Optional<Profile>`.
4. `Result<Result<Approved,E>,E>`, trong khi `flatMap` nối nhánh thành công và giữ nguyên `Err`.
5. Ví dụ `normalizeCustomerCode`, `verifyInvoiceEligibility`, `toInvoiceLine`.
6. `ParsedOrder` bảo đảm định dạng số và trạng thái đã được chuyển kiểu; `ApprovedOrder` cho biết đã qua quy tắc đủ điều kiện. Không phải đọc lại chuỗi hoặc cờ status nhiều nơi.
7. Không. Thêm constructor kiểm `cents > 0` hoặc factory trả `Result<PositiveAmount,Error>` trên input không hợp lệ.
8. `filter` xóa mất dòng và nguyên nhân. Dùng `List<Result<Parsed,E>>` hoặc một báo cáo gồm thành công/lỗi có provenance.
9. Đưa `lineNumber` vào `RawRow`, các record intermediate và payload `Error`; không loại bỏ khi ánh xạ.
10. Đặt breakpoint `parseRawOrder`/`verifyInvoiceEligibility` với điều kiện theo ID, rồi xem có `Err` nào phát sinh trong `processRow`.
11. Hữu ích khi cần xem/tái sử dụng snapshot. Đổi lại cấp phát RAM, có thêm lượt duyệt và có thể đổi thời điểm thực thi/lợi ích short-circuit.
12. Stream chỉ được tiêu thụ một lần. Tạo stream mới từ collection ổn định hoặc dùng `Supplier<Stream<T>>` sinh một stream mới mỗi lượt; với I/O cần quản lý resource.
13. `[1,3]` và `[4,9]`; `limit` trước/chưa trước sắp xếp chọn những tập phần tử khác nhau.
14. `toList()` giữ encounter order khi stream nguồn có thứ tự; thời điểm và thứ tự gọi mapper không được bảo đảm.
15. Định nghĩa một `PipelineError` với nhánh `ParseError`/`BusinessError` hoặc thao tác `mapError` để nâng hai kiểu vào một kiểu lỗi chung có tên.
16. `Function.apply` không khai báo checked `IOException`. Có thể xử lý đọc ở shell rồi truyền nội dung cho core, hoặc adapter trả Result/checked functional interface phù hợp.
17. Lọc hết hàng có thể là yêu cầu lấy tập đủ điều kiện. Bản ghi sai định dạng thường cần báo dòng và nguyên nhân; không nên xóa im lặng.
18. Kiểm `Ok(InvoiceLine)` hoặc từng `Err(code,lineNumber)` đúng, số lượng đầu ra bằng số input và thứ tự vẫn tương ứng.
19. Ví dụ: `parse Ok => id không trống`; `parse Ok => cents bằng số nguyên đã parse theo quy tắc`; `toInvoiceLine` bảo toàn ID, số tiền, lineNumber. Generator phải sinh cả dữ liệu hợp lệ và không hợp lệ có chủ đích.
20. Đọc DB, ghi file, gửi email ở shell; tính giảm giá và quyết định từ snapshot bất biến ở core; shell có chính sách transaction/retry.
21. `peek` là intermediate lazy, có thể bị bỏ qua hoặc dừng sớm; hiệu ứng bắt buộc cần cơ chế điều phối có hợp đồng.
22. Tách helper không bắt buộc thêm lượt duyệt. Hai `toList()` materialize tăng heap, thời điểm đánh giá và có thể làm mất lợi thế short-circuit; benchmark theo input thật.
23. Không hoàn toàn. Đây là **thay đổi hành vi lỗi có chủ đích**; cần ghi nhận và kiểm người gọi thích nghi.
24. Không nhất thiết. Nếu pipeline đã rõ, ngắn và kiểm thử được, tách thêm helper có thể tăng độ phức tạp thay vì giảm.

## 44. Checklist trước khi hoàn tất việc chia pipeline

1. **Đề bài:** Tên pipeline và mục tiêu nghiệp vụ đã được ghi rõ?
2. **Sơ đồ kiểu:** Có biết `A -> B -> C` và kiểu lỗi cho từng ranh giới?
3. **Tên stage:** Tên nói lên trách nhiệm, không phải `step1`/`process2`?
4. **Hợp đồng:** Stage nào tạo invariant, stage nào chỉ đổi biểu diễn?
5. **Map/flatMap:** Mapper trả giá trị hay trả ngữ cảnh `Optional/Result/Stream`?
6. **Dữ liệu mất:** Có `filter`/`flatMap(Stream.empty())` bỏ thông tin cần báo cáo?
7. **Lỗi:** Lỗi cú pháp, nghiệp vụ và hạ tầng có nhãn khác nhau?
8. **Provenance:** Dòng nguồn, mã request hoặc ID cần debug có được giữ qua stage?
9. **Bất biến:** Record/collection có alias mutable làm dữ liệu đổi ngoài ý muốn?
10. **Tác dụng phụ:** I/O, log, clock, random và mutation có nằm trong stage tưởng thuần?
11. **Breakpoints:** Có thể xem trạng thái đầu/cuối của từng stage mà không cast `Object`?
12. **Test độc lập:** Mỗi stage có test thành công, giá trị biên và lỗi?
13. **Test tổng thể:** Danh sách kết quả giữ đúng số dòng, thứ tự và mã lỗi?
14. **Thứ tự Stream:** Có đổi `sorted`, `filter`, `distinct`, `limit` hoặc `findFirst` không?
15. **Laziness:** Có thêm terminal/materialization làm thay đổi thời điểm chạy hoặc số lượt callback?
16. **Stream single-use:** Có tái sử dụng một stream sau terminal không?
17. **Song song:** Có shared mutable state hoặc giả định sai về thứ tự callback?
18. **Hiệu năng:** Cần đo số lượt duyệt, allocation và bộ nhớ cho workload lớn?
19. **Mức trừu tượng:** Helper mới thực sự giảm tải nhận thức hay chỉ làm tăng việc nhảy file?
20. **Thay đổi hợp đồng:** Lỗi được giữ lại thay vì nuốt có được đánh dấu là sửa hành vi?

## 45. Tổng kết

**Một pipeline dễ đọc không được đo bằng số lời gọi `map` hay số dòng lambda.** Nó được đo bằng việc người đọc có thể hiểu **mỗi stage nhận dữ liệu gì, cam kết biến đổi gì, có thể lỗi ra sao và trả lại kiểu gì**. Việc tách các pipeline dài thành các hàm có tên, đầu vào–đầu ra rõ ràng làm hiện ra những ranh giới vốn bị giấu trong một biểu thức: parse, xác thực, quyết định và biểu diễn kết quả.

Trong Java, phối hợp `record`/kiểu miền với `Function`, `Stream`, `Optional` và `Result.flatMap` có thể tạo code **vừa ngắn vừa giàu ngữ nghĩa**. Tuy nhiên, phải giữ đúng **thứ tự dữ liệu, tính lười, hành vi lỗi và tác dụng phụ** khi refactor; các helper có tên không tự làm chương trình thuần hay song song an toàn. Khi cần debug, hãy sử dụng **chữ ký, breakpoint, biến trung gian và test từng stage** trước khi materialize cả pipeline. Mục tiêu cuối cùng là **một luồng biến đổi có thể suy luận và kiểm chứng**, không phải nhiều lớp trừu tượng hơn bằng mọi giá.
