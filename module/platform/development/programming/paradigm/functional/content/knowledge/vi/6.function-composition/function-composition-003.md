# Pipeline dữ liệu và tách các bước theo trách nhiệm

Một chương trình theo phong cách hàm thường được mô tả như **dòng dữ liệu đi qua các phép biến đổi nhỏ**: nhận đầu vào, diễn giải thành giá trị có kiểu, chuẩn hóa, xác minh điều kiện nghiệp vụ, tính toán và tạo đầu ra. Mỗi bước nên có **một ý nghĩa rõ ràng**, còn toàn bộ pipeline kể một câu chuyện có thể đọc, kiểm thử và sửa đổi.

Xem ví dụ:

~~~java
var output = input.stream()
    .map(this::f)
    .filter(this::p)
    .map(this::g)
    .toList();
~~~

Ta thấy cách kết hợp các toán tử Java `Stream`, nhưng chưa thể biết vì sao `f`, `p` và `g` tồn tại. Một phiên bản khác cho thấy trách nhiệm:

~~~java
var summaries = importedLines.stream()
    .map(OrderPipeline::parseRawLine)
    .map(OrderPipeline::normalizeParsedLine)
    .map(OrderPipeline::validateNormalizedLine)
    .map(OrderPipeline::calculatePricedLine)
    .map(OrderPipeline::toLineSummary)
    .toList();
~~~

Chuỗi thứ hai diễn đạt: **diễn giải dữ liệu nhập → đưa về dạng chuẩn → kiểm tra hợp lệ → tính giá → tạo bản tóm tắt**. Việc đọc hiểu này đến từ **tên hàm, kiểu đầu vào/đầu ra và hợp đồng từng bước**, không chỉ từ cú pháp `map`.

Bài thuộc chương **Hợp thành hàm** của module **FUNCTIONAL_PROGRAMMING**. Ta vận dụng tư duy pure function, dữ liệu bất biến, hàm bậc cao và composition, đồng thời chỉ ra ảnh hưởng của **thứ tự biến đổi, lỗi, lazy evaluation và tác dụng phụ**. Mục tiêu không phải biến mọi luồng xử lý thành một Stream dài, mà là **tách các trách nhiệm có thể suy luận rồi nối chúng theo đúng ngữ nghĩa**.

Ví dụ dùng **Java 17** và không yêu cầu thư viện bên ngoài. Các đoạn minh họa độc lập sẽ ghi rõ khi cần kiểu đã định nghĩa ở mục trước; gần cuối bài có một chương trình Java 17 đầy đủ có thể sao chép vào một file và biên dịch.

## 1. Mục tiêu học tập

Hoàn thành bài này, bạn có thể:

- Nhận diện pipeline là **hợp thành nhiều phép biến đổi**, không đơn thuần là một chuỗi lời gọi.
- Xác định đúng trách nhiệm và hợp đồng **input → output → lỗi** của từng giai đoạn.
- Phân biệt `parse`, `normalize`, `validate`, `calculate`, `project` và các bước có I/O.
- Đặt tên và định nghĩa record cho các trạng thái dữ liệu trung gian.
- Dùng `Function.andThen` và `Function.compose` đúng thứ tự, đúng kiểu.
- Kết hợp những phép biến đổi bằng `Stream.map`, `filter`, `flatMap` và terminal operation.
- Hiểu vì sao `filter` không thay thế `validate` trong trường hợp cần báo lỗi.
- Chọn cách biểu diễn **dữ liệu thiếu** và **thất bại có kiểu** khi hợp thành.
- Thiết kế pipeline có lõi thuần và ranh giới I/O rõ, tránh side effect ẩn trong callback.
- Xử lý thứ tự phụ thuộc, lazy evaluation, short-circuit và sự khác nhau giữa pipeline theo phần tử với xử lý theo lô.
- Viết unit test và property tests cho từng stage và cho pipeline tổng thể.
- Đánh giá trade-off về số lượng bước, allocation, khả năng gỡ lỗi và hiệu năng.

**Tiêu chí hoàn thành:** xây một pipeline nhập dòng đơn hàng bằng Java 17, sao cho với hai dòng hợp lệ có tổng tiền phải trả là **118.000 cent**, mỗi stage có trách nhiệm rõ và dữ liệu nguồn không bị sửa.

## 2. Pipeline không chỉ là dấu chấm nối phương thức

Về mặt toán học, một phép hợp thành có thể viết:

\[
f:A\rightarrow B,\quad
g:B\rightarrow C,\quad
h:C\rightarrow D
\]

và:

\[
(h\circ g\circ f):A\rightarrow D
\]

Để tính với một giá trị `a`, ta thực hiện:

\[
a\xrightarrow{f}b\xrightarrow{g}c\xrightarrow{h}d
\]

Pipeline là một cách trình bày **luồng biến đổi và phụ thuộc dữ liệu**. Để hữu ích trong thiết kế phần mềm, mỗi mũi tên còn phải trả lời:

1. Bước này **nhận kiểu gì**, và đầu vào đã đáp ứng những điều kiện gì?
2. Bước này **bảo đảm điều gì** cho output?
3. Bước này có thể **thất bại, thiếu kết quả hoặc làm tác dụng phụ** không?
4. Bước nào **bắt buộc chạy trước** để những bước sau có ý nghĩa?

Hai pipeline có cùng số `map` không nhất thiết tương đương. Thay đổi thứ tự chuẩn hóa và validation, hoặc đặt I/O vào một phép biến đổi trông thuần, có thể làm thay đổi kết quả quan sát được.

### Trách nhiệm nhỏ hơn chưa chắc tốt hơn

Nếu mỗi bước chỉ là một wrapper gọi đúng một accessor mà không có tên miền hay bất biến mới, pipeline có thể khó theo dõi hơn. Mục tiêu là **một trách nhiệm có ý nghĩa**, không phải một dòng code cho mỗi function.

## 3. Hợp đồng của một stage

Ta có thể xem một stage thuần đơn giản là:

~~~text
Stage<Input, Output>
    ├─ tiền điều kiện trên Input
    ├─ phép biến đổi
    ├─ hậu điều kiện trên Output
    └─ chính sách lỗi được công bố
~~~

Trong Java không nhất thiết phải tạo một interface tên `Stage`. Một phương thức thường với tên và chữ ký rõ là đủ:

~~~java
ParsedLine parseRawLine(RawLine raw);
NormalizedLine normalizeParsedLine(ParsedLine parsed);
ValidatedLine validateNormalizedLine(NormalizedLine normalized);
PricedLine calculatePricedLine(ValidatedLine valid);
~~~

Ở đây, kiểu trả về cũng đóng vai trò tài liệu: **không thể truyền trực tiếp một `RawLine` vào hàm cần `ValidatedLine`** mà không thực hiện các bước cần thiết.

### Đặt tên theo ý nghĩa nghiệp vụ

| Stage | Mục đích | Không nên lặng lẽ làm |
| --- | --- | --- |
| `parseRawLine` | Biến chuỗi biểu diễn thành kiểu số | Lưu database |
| `normalizeParsedLine` | Đưa SKU về dạng chuẩn đã quy định | Tự ý đổi đơn giá |
| `validateNormalizedLine` | Kiểm tra quy tắc miền | Xóa âm thầm dòng lỗi |
| `calculatePricedLine` | Tính tiền bằng chính sách đã biết | Gửi thanh toán |
| `toLineSummary` | Chiếu kết quả ra dạng tóm tắt | Ghi audit bên ngoài |
| `persistOrder` | Lưu vào nguồn bền vững | Giả vờ là phép biến đổi thuần |

Một hàm có thể có trách nhiệm rộng hơn nếu đó là **một thao tác miền gắn kết**, nhưng mỗi helper cần có hợp đồng đủ cụ thể để xác định lỗi xảy ra ở đâu.

## 4. Case study: nhập dòng đơn hàng từ hệ thống bên ngoài

Giả sử một dịch vụ nhập các dòng đơn hàng có:

- `sku`: mã sản phẩm dạng chuỗi.
- `quantityText`: số lượng dạng chuỗi nguyên.
- `unitPriceCentsText`: đơn giá dạng chuỗi, tính theo **cent**.

Quy tắc minh họa:

1. `quantityText` và `unitPriceCentsText` phải parse được thành `int` và `long` tương ứng.
2. SKU không phân biệt hoa/thường, được loại khoảng trắng đầu/cuối và chuẩn hóa bằng `Locale.ROOT`.
3. SKU hợp lệ chỉ gồm chữ Latin in hoa, chữ số và dấu gạch nối, không rỗng.
4. Số lượng phải **lớn hơn 0**; đơn giá phải **không âm**.
5. Tiền trước ưu đãi = `quantity × unitPriceCents`, sử dụng checked arithmetic.
6. Nếu subtotal **ít nhất 100.000 cent**, giảm 10%; tiền giảm làm tròn xuống bằng phép chia nguyên do subtotal không âm.
7. Tiền phải trả = subtotal − discount; không thực hiện I/O trong bước tính.

Đây là **chính sách giả định của bài học**, không phải quy tắc chung cho mọi hệ thống bán hàng. Nếu SKU thật sự phân biệt chữ hoa/thường, bước uppercase sẽ sai nghiệp vụ; nếu tiền có nhiều loại currency, chỉ dùng `long cents` mà không có currency sẽ chưa đủ mô hình miền.

Sơ đồ:

~~~text
           RawLine
              │
      parseRawLine
              ▼
          ParsedLine
              │
   normalizeParsedLine
              ▼
        NormalizedLine
              │
 validateNormalizedLine
              ▼
         ValidatedLine
              │
  calculatePricedLine
              ▼
           PricedLine
              │
       toLineSummary
              ▼
          LineSummary
~~~

Một giai đoạn có tên làm **một lời hứa cụ thể** về trạng thái dữ liệu đã đạt. Khi tìm lỗi, ta không cần đọc lại toàn bộ chuỗi để biết một phép tính nhận SKU thô hay SKU đã được chuẩn hóa.

## 5. Thiết kế những kiểu dữ liệu trung gian

Ta dùng `record` để thể hiện từng giai đoạn. Các khai báo sau là **kiểu miền độc lập**, có thể đặt ở package-level trong cùng tệp demo hoặc lồng trong một class.

~~~java
import java.util.Locale;
import java.util.Objects;

record RawLine(
    String sku,
    String quantityText,
    String unitPriceCentsText
) {}

record ParsedLine(
    String sku,
    int quantity,
    long unitPriceCents
) {}

record NormalizedLine(
    String sku,
    int quantity,
    long unitPriceCents
) {
    NormalizedLine {
        sku = Objects.requireNonNull(sku, "sku")
            .strip()
            .toUpperCase(Locale.ROOT);
    }
}

record ValidatedLine(
    String sku,
    int quantity,
    long unitPriceCents
) {
    ValidatedLine {
        Objects.requireNonNull(sku, "sku");
        if (!sku.matches("[A-Z0-9-]+")) {
            throw new IllegalArgumentException("invalid SKU");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException(
                "quantity must be positive"
            );
        }
        if (unitPriceCents < 0L) {
            throw new IllegalArgumentException(
                "unit price must be nonnegative"
            );
        }
    }
}

record PricedLine(
    String sku,
    int quantity,
    long subtotalCents,
    long discountCents,
    long payableCents
) {}

record LineSummary(
    String sku,
    int quantity,
    long payableCents
) {}
~~~

### Tên kiểu và trạng thái xử lý

- `RawLine`: dữ liệu hệ ngoài; có thể chứa chuỗi null hoặc sai định dạng.
- `ParsedLine`: các trường số đã parse thành số Java; **chưa** đảm bảo số dương.
- `NormalizedLine`: SKU đã được xử lý theo quy tắc chuẩn hóa, nhờ constructor.
- `ValidatedLine`: SKU và những ràng buộc số đã được kiểm tra trong constructor.
- `PricedLine`: kết quả đã tính tiền cho một dòng.
- `LineSummary`: chỉ giữ dữ liệu đầu ra cần thiết.

**Giới hạn:** `PricedLine` và `LineSummary` ở đây là những record đơn giản, chưa có constructor tự kiểm tra quan hệ `payable = subtotal − discount`. Nếu ứng dụng cho phép tạo các record đó ở nhiều nơi, nên cân nhắc thêm invariant hoặc factory để tránh “priced” trở thành một nhãn không được bảo vệ.

### Vì sao không dùng một class có cờ `parsed`, `normalized`, `validated`?

Một class chứa tất cả trường và nhiều cờ tạo ra những trạng thái **mâu thuẫn**: `validated=true` nhưng quantity vẫn là chuỗi lỗi, hoặc `priced=true` mà subtotal chưa tính. Các kiểu phân biệt giúp compiler tham gia chặn việc gọi stage không đúng kiểu, dù **không thay thế mọi kiểm tra nghiệp vụ**.

## 6. Bước parse: chuyển biểu diễn thành kiểu có cấu trúc

~~~java
import java.util.Objects;

static ParsedLine parseRawLine(RawLine raw) {
    Objects.requireNonNull(raw, "raw");

    int quantity = Integer.parseInt(
        Objects.requireNonNull(
            raw.quantityText(), "quantityText"
        ).strip()
    );

    long price = Long.parseLong(
        Objects.requireNonNull(
            raw.unitPriceCentsText(), "unitPriceCentsText"
        ).strip()
    );

    return new ParsedLine(raw.sku(), quantity, price);
}
~~~

Hàm này chịu trách nhiệm **cú pháp và representation**: chuỗi `"002"` thành số nguyên `2`, chuỗi `"abc"` thành `NumberFormatException`, số vượt miền `int`/`long` cũng gây lỗi parse.

**Chưa** kiểm tra `quantity > 0` và `price >= 0`. Việc giữ ranh giới này làm rõ: một chuỗi `"-2"` có thể parse thành công, nhưng vẫn bị từ chối ở validation.

### Các loại lỗi phải được phân biệt

| Đầu vào | Parse | Validation |
| --- | --- | --- |
| `"2"` | Thành công | Hợp lệ nếu những trường khác hợp lệ |
| `" 002 "` | Thành công, số `2` | Hợp lệ |
| `"abc"` | Thất bại | Không chạy |
| `"-2"` | Thành công, số `-2` | Thất bại vì quantity âm |
| `"0"` | Thành công, số `0` | Thất bại vì quantity không dương |
| Chuỗi vượt miền `int` | Thất bại | Không chạy |

Trong một API production, có thể chuyển exception parse thành `ParseError` có kiểu và thông tin dòng/cột ở **ranh giới phù hợp**; không cần gộp parse và validation thành một hàm khổng lồ để có thông báo lỗi.

## 7. Bước normalize: chuẩn hóa nhưng không đổi ý nghĩa

~~~java
static NormalizedLine normalizeParsedLine(
    ParsedLine parsed
) {
    Objects.requireNonNull(parsed, "parsed");
    return new NormalizedLine(
        parsed.sku(),
        parsed.quantity(),
        parsed.unitPriceCents()
    );
}
~~~

Constructor của `NormalizedLine` thực hiện:

~~~java
String normalized = rawSku
    .strip()
    .toUpperCase(java.util.Locale.ROOT);
~~~

`rawSku` trong đoạn nhỏ này là biến đầu vào minh họa. Trong miền giả định SKU không phân biệt hoa/thường, `" a-1 "` và `"A-1"` có cùng ý nghĩa. Dùng `Locale.ROOT` tránh kết quả phụ thuộc locale mặc định của máy với thao tác chuyển hoa/thường cho identifier.

### Hai quy tắc quan trọng

**Thứ nhất:** normalize không thay thế validate. Một SKU `"!!!"` sau normalize vẫn là `"!!!"` và phải bị validation từ chối.

**Thứ hai:** không phải mọi kiểu “clean data” đều là chuẩn hóa an toàn. Xóa ký tự đặc biệt, bỏ số 0 đầu mã sản phẩm, tự làm tròn đơn giá hoặc đổi tiền tệ có thể **đổi ý nghĩa nghiệp vụ**. Muốn làm điều đó phải có bước và policy riêng.

Một phép chuẩn hóa thường được mong đợi có tính **idempotent**:

\[
normalize(normalize(x))=normalize(x)
\]

nhưng idempotence **không đủ** để chứng minh nó giữ ý nghĩa. Một hàm luôn trả chuỗi `"UNKNOWN"` cũng idempotent nhưng có thể phá dữ liệu.

## 8. Bước validate: bảo vệ điều kiện miền

~~~java
static ValidatedLine validateNormalizedLine(
    NormalizedLine line
) {
    Objects.requireNonNull(line, "line");
    return new ValidatedLine(
        line.sku(),
        line.quantity(),
        line.unitPriceCents()
    );
}
~~~

Các invariant được giữ trong constructor `ValidatedLine`. Bất kỳ caller nào tạo `new ValidatedLine(...)` cũng phải tuân thủ chúng, không chỉ caller đi qua pipeline.

Lợi ích:

- Lỗi quantity hoặc SKU được phát hiện **trước khi tính tiền**.
- Hàm tính giá có thể nhận một `ValidatedLine` với điều kiện miền đã rõ.
- Test có thể kiểm tra riêng những ca `quantity=0`, `price=-1`, SKU rỗng và SKU sai ký tự.
- Có cơ hội dùng tên kiểu trong API để giảm trường hợp truyền nhầm dữ liệu chưa hợp lệ.

### Validation là quyết định miền, không chỉ kỹ thuật

Ví dụ chỉ chấp nhận SKU `[A-Z0-9-]+`. Nếu đối tác đưa SKU Unicode hợp lệ theo chính sách mới, không được chỉ “sửa regex cho chạy” mà không xác định quy tắc normalization, bảo toàn ký tự và xử lý compatibility.

**Không dùng `filter(isValid)` nếu nghiệp vụ yêu cầu biết những dòng bị từ chối và tại sao.** `filter` loại dữ liệu một cách hợp lệ khi ý đồ chính là **lựa chọn một tập con**, nhưng khác một bước validation có trách nhiệm báo lỗi.

## 9. Bước calculate: biến giá trị hợp lệ thành kết quả nghiệp vụ

~~~java
static PricedLine calculatePricedLine(
    ValidatedLine line
) {
    Objects.requireNonNull(line, "line");

    long subtotalCents = Math.multiplyExact(
        (long) line.quantity(),
        line.unitPriceCents()
    );

    long discountCents = subtotalCents >= 100_000L
        ? subtotalCents / 10L
        : 0L;

    long payableCents = Math.subtractExact(
        subtotalCents, discountCents
    );

    return new PricedLine(
        line.sku(),
        line.quantity(),
        subtotalCents,
        discountCents,
        payableCents
    );
}
~~~

`Math.multiplyExact` và `Math.subtractExact` giúp giữ chính sách **không bỏ qua overflow**. Với input hợp lệ và subtotal không âm, discount bằng phép chia nguyên 10 là phép **làm tròn xuống tới cent gần nhất** trong chính sách của ví dụ.

Không nên dùng `double` cho mọi thao tác tiền tệ mà không quy định rounding và precision. Trong miền phức tạp, value object chứa currency và cách làm tròn có thể phù hợp hơn `long cents`.

### Vì sao tính giá là một hàm thuần?

Hàm:

- Chỉ đọc `ValidatedLine` bất biến.
- Dùng một chính sách ngưỡng cố định trong ví dụ.
- Không gọi HTTP/database, không ghi log, không đọc đồng hồ.
- Trả một `PricedLine` mới.

Với cùng input, nó trả cùng kết quả hoặc cùng loại lỗi tính toán theo hợp đồng. Nếu mức khuyến mại thay đổi theo thời điểm, hãy truyền **DiscountPolicy** hoặc **mốc thời gian** vào hàm thay vì đọc cấu hình có thể thay đổi từ biến static bên trong.

## 10. Bước project: chọn hình dạng đầu ra

~~~java
static LineSummary toLineSummary(PricedLine line) {
    Objects.requireNonNull(line, "line");
    return new LineSummary(
        line.sku(),
        line.quantity(),
        line.payableCents()
    );
}
~~~

`toLineSummary` không thay đổi giá, không gọi database và không thực hiện việc xuất JSON/HTTP. Nó chỉ chọn những trường cần thiết để trình bày.

### Phân biệt projection với publication

~~~text
PricedLine
   │ toLineSummary  (pure)
   ▼
LineSummary
   │ serialize      (biểu diễn dữ liệu)
   ▼
JSON bytes
   │ HTTP response / publish message (side effect)
   ▼
External system
~~~

Serialization có thể là phép biến đổi xác định nếu cấu hình và dữ liệu đầu vào cố định; **gửi bytes ra network** là tác dụng phụ khác. Tách chúng giúp kiểm thử phần mapping và phần giao tiếp hạ tầng với những công cụ phù hợp.

## 11. Hợp thành tất cả các bước bằng Java Stream

Ví dụ các record/phương thức trên đặt trong một class `OrderPipeline`:

~~~java
import java.util.List;

List<RawLine> importedLines = List.of(
    new RawLine(" a-1 ", "2", "60000"),
    new RawLine("B-2", "1", "10000")
);

List<LineSummary> summaries = importedLines.stream()
    .map(OrderPipeline::parseRawLine)
    .map(OrderPipeline::normalizeParsedLine)
    .map(OrderPipeline::validateNormalizedLine)
    .map(OrderPipeline::calculatePricedLine)
    .map(OrderPipeline::toLineSummary)
    .toList();

long payableTotalCents = summaries.stream()
    .mapToLong(LineSummary::payableCents)
    .reduce(0L, Math::addExact);

System.out.println(payableTotalCents); // 118000
~~~

Tính tay:

- `A-1`: 2 × 60.000 = 120.000 cent; giảm 12.000; phải trả **108.000**.
- `B-2`: 1 × 10.000 = 10.000 cent; không giảm; phải trả **10.000**.
- Tổng = **118.000 cent**.

### `Stream.map` hợp với phép biến đổi một-một

`map` nhận hàm `T -> R` và tạo một phần tử `R` cho mỗi phần tử `T` được duyệt. Nếu mọi stage tạo **đúng một giá trị mới** hoặc ném lỗi, chuỗi `map` là một hình dạng hợp lý.

Nếu có nhánh **không tạo output**, hoặc một dòng nhập sinh **nhiều output**, `flatMap` hoặc một kiểu ngữ cảnh khác có thể thích hợp hơn — nhưng phải giữ chính sách lỗi và số lượng phần tử.

### Không tự động là một transaction

`Stream.toList()` trả một danh sách không thể sửa qua API, nhưng pipeline không tự cung cấp **transaction**. Nếu một phép `map` ném lỗi ở phần tử thứ ba, không có danh sách kết quả cuối được trả; những side effect có thể đã xảy ra ở callback xử lý phần tử trước **không được tự rollback**.

## 12. Hai cách hợp thành: `andThen` và `compose`

`java.util.function.Function<T,R>` có hai phương thức mặc định:

~~~java
Function<A, B> f = ...;
Function<B, C> g = ...;

Function<A, C> forward = f.andThen(g);
Function<A, C> backwardWritten = g.compose(f);
~~~

Cả hai thực hiện **`f` trước, `g` sau** khi được gọi với một `A`.

~~~text
f.andThen(g):       A --f--> B --g--> C
g.compose(f):       A --f--> B --g--> C
~~~

Trong Java 17, có thể viết:

~~~java
import java.util.function.Function;

Function<RawLine, ParsedLine> parse =
    OrderPipeline::parseRawLine;

Function<RawLine, PricedLine> priceImportedLine = parse
    .andThen(OrderPipeline::normalizeParsedLine)
    .andThen(OrderPipeline::validateNormalizedLine)
    .andThen(OrderPipeline::calculatePricedLine);

PricedLine priced = priceImportedLine.apply(
    new RawLine("a-1", "2", "60000")
);
~~~

Khi muốn nối phía **trước** một phép biến đổi đã có:

~~~java
Function<NormalizedLine, ValidatedLine> validate =
    OrderPipeline::validateNormalizedLine;

Function<ParsedLine, ValidatedLine> normalizeThenValidate =
    validate.compose(OrderPipeline::normalizeParsedLine);
~~~

`andThen` thường thuận với thứ tự đọc pipeline từ trái qua phải; `compose` thuận khi muốn mô tả `g ∘ f`. **Không được đổi chỗ hai hàm chỉ vì cả hai đều là Function**: kiểu có thể ngăn, nhưng nếu input/output cùng kiểu thì sai thứ tự vẫn có thể biên dịch.

## 13. Một pipeline không cần Stream khi chỉ xử lý một giá trị

`Stream` hữu ích khi xử lý **nhiều phần tử**. Với một dòng đơn hàng, một phương thức điều phối thuần có thể đọc rõ hơn việc tạo Stream một phần tử:

~~~java
static PricedLine priceImportedLine(RawLine raw) {
    ParsedLine parsed = parseRawLine(raw);
    NormalizedLine normalized = normalizeParsedLine(parsed);
    ValidatedLine valid = validateNormalizedLine(normalized);
    return calculatePricedLine(valid);
}
~~~

Hàm này có một nhiệm vụ cấp cao: **biến dòng nhập thành dòng có giá**, với các giai đoạn được đặt tên và kiểm thử riêng. Nó có thể được truyền thành method reference trong pipeline nhiều phần tử:

~~~java
List<PricedLine> priced = importedLines.stream()
    .map(OrderPipeline::priceImportedLine)
    .toList();
~~~

### Lợi ích của một orchestration function

- Giảm độ dài pipeline tại điểm gọi.
- Gom một chính sách xử lý đơn hàng vào một entry point có tên miền.
- Giúp đổi thứ tự bước trong **một nơi** sau khi có test.
- Cho phép caller không cần biết mọi record trung gian.

Tuy vậy, không nên giấu I/O trong `priceImportedLine` khi API được hiểu là tính toán thuần. **Tên ở cấp cao mô tả mục tiêu, không xóa trách nhiệm khai báo lỗi và tác dụng phụ.**

## 14. Tính hợp thành phụ thuộc kiểu và tiền điều kiện

Với:

~~~text
parse:       RawLine        -> ParsedLine
normalize:   ParsedLine     -> NormalizedLine
validate:    NormalizedLine -> ValidatedLine
calculate:   ValidatedLine  -> PricedLine
~~~

Các bước nối được vì **đầu ra của bước trước có kiểu phù hợp với đầu vào của bước sau**.

Nhưng phù hợp kiểu chỉ là **một điều kiện cần**:

- `ParsedLine` có thể chứa quantity âm; `calculate` không được giả định nó đã hợp lệ.
- `NormalizedLine` có SKU uppercase nhưng vẫn có thể chứa ký tự `!`; `validate` phải từ chối.
- `ValidatedLine` có thể biểu diễn một dòng hợp lệ theo chính sách hiện tại; nếu ngưỡng giảm giá đổi, policy tính giá cũng cần đổi.

### Chữ ký kiểu giúp thiết kế, không thay thế logic

Phản ví dụ:

~~~java
static ValidatedLine unsafeValidate(NormalizedLine line) {
    // Nếu constructor ValidatedLine không kiểm tra bất biến,
    // tên "ValidatedLine" sẽ là lời hứa không có bảo đảm.
    throw new UnsupportedOperationException("illustrative");
}
~~~

Trong mô hình ở mục 5, constructor `ValidatedLine` đã có kiểm tra cần thiết. Điều quan trọng là **kiểu trạng thái phải được xây hợp lệ**. Một hàm bị gọi là `validate` nhưng chỉ cast hoặc gắn cờ không tự tạo validation.

## 15. Giá trị thiếu: dùng `Optional` cho một ngữ nghĩa rõ ràng

Không phải mọi pipeline đều tạo được output cho mọi input. Ví dụ người dùng **có thể chưa có** biệt danh:

~~~java
import java.util.Optional;

record Profile(Optional<String> nickname) {}

static Optional<String> normalizedNickname(Profile profile) {
    return profile.nickname()
        .map(String::strip)
        .filter(name -> !name.isBlank());
}
~~~

Chữ ký `Optional<String>` biểu diễn **có hoặc không có một nickname sử dụng được**. Caller có thể tiếp tục:

~~~java
String label = normalizedNickname(profile)
    .map(name -> "Xin chào, " + name)
    .orElse("Xin chào");
~~~

### `Optional.map` khác `Optional.flatMap`

~~~java
Optional<Profile> maybeProfile = ...;

Optional<Optional<String>> nested =
    maybeProfile.map(Profile::nickname);

Optional<String> flat =
    maybeProfile.flatMap(Profile::nickname);
~~~

`flatMap` thích hợp khi mapper đã trả `Optional<R>`, tránh thêm một lớp ngữ cảnh.

**Không dùng `Optional.empty()` cho mọi thất bại.** Nếu truy vấn khách hàng bị DB timeout, đó thường là lỗi hạ tầng cần retry/báo lỗi, không phải kết luận “không có khách hàng”. Phân biệt **absence** và **failure** trước khi chọn kiểu.

### `orElse` và `orElseGet`

`optional.orElse(expensiveFallback())` đánh giá fallback trước khi gọi `orElse` dù Optional có giá trị; `orElseGet(() -> expensiveFallback())` chỉ gọi supplier khi empty. Nếu fallback làm I/O hoặc tốn tài nguyên, khác biệt **thời điểm thực thi** cần được xem là một phần thiết kế.

## 16. Lỗi có kiểu: khi exception không còn đủ rõ

Pipeline đơn giản ở mục 11 **ném exception** khi parse, validate hoặc overflow thất bại. Điều này có thể phù hợp nếu caller dừng cả import và boundary sẽ chuyển lỗi thành HTTP response hoặc báo cáo batch.

Nhưng nếu muốn **biết chính xác lỗi nào thuộc dòng nào** và tiếp tục xử lý các dòng khác, các kiểu lỗi có tên sẽ giúp hơn:

~~~java
sealed interface LineIssue
    permits LineIssue.InvalidNumber,
            LineIssue.InvalidSku,
            LineIssue.NonPositiveQuantity,
            LineIssue.NegativePrice,
            LineIssue.Overflow {

    record InvalidNumber(String field) implements LineIssue {}
    record InvalidSku(String sku) implements LineIssue {}
    record NonPositiveQuantity(int quantity)
        implements LineIssue {}
    record NegativePrice(long cents) implements LineIssue {}
    record Overflow(String operation) implements LineIssue {}
}
~~~

Một kiểu kết quả có thể diễn đạt:

\[
Result<T,E>=Ok(T)\;|\;Err(E)
\]

và làm rõ:

~~~text
RawLine
  │ parseResult
  ▼
Result<ParsedLine, LineIssue>
  │ flatMap(normalizeResult)
  ▼
Result<NormalizedLine, LineIssue>
  │ flatMap(validateResult)
  ▼
Result<ValidatedLine, LineIssue>
  │ flatMap(priceResult)
  ▼
Result<PricedLine, LineIssue>
~~~

Ở đây mỗi helper `parseResult`, `normalizeResult`, `validateResult` và `priceResult` là phép biến đổi **trả Result** theo hợp đồng của dự án; chúng không phải API có sẵn trong JDK. Điều cần học là **lỗi được truyền như dữ liệu**, và bước sau không được gọi khi bước trước trả `Err`.

## 17. Thiết kế `Result<T,E>` tối thiểu để hiểu `flatMap`

Java 17 không có kiểu `Result` chuẩn trong `java.util`, nhưng `sealed interface` và `record` đủ để minh họa cách hợp thành:

~~~java
import java.util.Objects;
import java.util.function.Function;

sealed interface Result<T, E>
    permits Result.Ok, Result.Err {

    <U> Result<U, E> map(
        Function<? super T, ? extends U> mapper
    );

    <U> Result<U, E> flatMap(
        Function<? super T, ? extends Result<U, E>> mapper
    );

    record Ok<T, E>(T value) implements Result<T, E> {
        public Ok {
            Objects.requireNonNull(value, "value");
        }

        public <U> Result<U, E> map(
            Function<? super T, ? extends U> mapper
        ) {
            Objects.requireNonNull(mapper, "mapper");
            return new Ok<>(
                Objects.requireNonNull(
                    mapper.apply(value), "mapped value"
                )
            );
        }

        public <U> Result<U, E> flatMap(
            Function<? super T, ? extends Result<U, E>> mapper
        ) {
            Objects.requireNonNull(mapper, "mapper");
            return Objects.requireNonNull(
                mapper.apply(value), "mapped result"
            );
        }
    }

    record Err<T, E>(E error) implements Result<T, E> {
        public Err {
            Objects.requireNonNull(error, "error");
        }

        public <U> Result<U, E> map(
            Function<? super T, ? extends U> mapper
        ) {
            Objects.requireNonNull(mapper, "mapper");
            return new Err<>(error);
        }

        public <U> Result<U, E> flatMap(
            Function<? super T, ? extends Result<U, E>> mapper
        ) {
            Objects.requireNonNull(mapper, "mapper");
            return new Err<>(error);
        }
    }
}
~~~

Ngữ nghĩa:

| Trạng thái đầu vào | `map(f)` | `flatMap(g)` |
| --- | --- | --- |
| `Ok(value)` | `Ok(f(value))` | `g(value)` |
| `Err(error)` | `Err(error)` | `Err(error)` |

### Không tự động bắt mọi exception

Nếu mapper trong `Ok` ném exception, implementation này **không bắt và đổi thành `Err`**. Như vậy những hàm trong một pipeline Result cần **chủ động chuyển các lỗi dự kiến thành `Err`** hoặc quy định loại exception nào được phép đi ra boundary. Không nên nghĩ có `flatMap` thì mọi exception sẽ được biến thành dữ liệu.

### Khi nên dùng một thư viện ngoài?

Nếu nhiều module cần `mapError`, `zip`, `traverse`, validation accumulation và các phép chuyển đổi tổng quát, một thư viện data types được kiểm chứng có thể giảm chi phí tự duy trì. Nhưng với một use case nhỏ, record miền và exception rõ cũng có thể đủ; **không nên mở rộng một demo `Result` thành framework không có nhu cầu thực**.

## 18. Fail-fast và tích lũy lỗi là hai pipeline khác nhau

`Result.flatMap` có ngữ nghĩa **fail-fast**: khi một bước trả lỗi, những bước sau phụ thuộc giá trị ấy không chạy.

~~~text
parseQuantity
     │
     ├─ Err(INVALID_NUMBER) ─► Dừng
     ▼
validateQuantity
     │
     ├─ Err(NOT_POSITIVE) ──► Dừng
     ▼
calculateSubtotal
~~~

Nhưng một form có ba trường độc lập có thể yêu cầu hiển thị **tất cả lỗi**. Khi đó, ta có thể chạy các phép kiểm tra độc lập và gom kết quả:

~~~text
validateEmail ──┐
validateAge  ───┼──► Errors[email, age, address]
validateAddress ┘
~~~

Đây là **validation tích lũy lỗi**, thường được mô hình hóa bằng một kiểu `Validation<T,E>` và cách kết hợp theo hướng Applicative.

**Tiền đề là các kiểm tra độc lập.** Nếu cần parse ngày trước khi so ngày với thời điểm hiện tại, không nên cố chạy bước sau bằng một giá trị ngày chưa parse được chỉ để gom nhiều lỗi. Ta thường có các pha: kiểm tra trường độc lập, xây giá trị hợp lệ, rồi thực hiện kiểm tra phụ thuộc.

### Mutation cục bộ để gom lỗi có thể hợp lý

~~~java
List<String> errors = new ArrayList<>();
if (sku == null || sku.isBlank()) {
    errors.add("SKU_REQUIRED");
}
if (quantity <= 0) {
    errors.add("QUANTITY_NOT_POSITIVE");
}

List<String> report = List.copyOf(errors);
~~~

`sku`/`quantity` trong snippet là tham số của một hàm validation minh họa. Sửa `ArrayList` cục bộ rồi trả snapshot bất biến không biến toàn bộ service thành một hệ thống có shared mutable state. **Cách biểu diễn lỗi phụ thuộc hợp đồng, không phụ thuộc khẩu hiệu “cấm mọi phép gán”.**

## 19. `filter` chọn phần tử; `validate` phải báo lỗi khi đó là nghĩa miền

Giả sử muốn báo cáo **các đơn hàng còn hoạt động**. Filter là đúng mục đích:

~~~java
List<Order> activeOrders = orders.stream()
    .filter(Order::active)
    .toList();
~~~

Ở đây `Order` là record/interface minh họa có `active()`. Các đơn không active được bỏ đi **có chủ đích**.

Ngược lại:

~~~java
List<RawLine> silentlyDropped = importedLines.stream()
    .filter(this::isValidRawLine)
    .toList();
~~~

nếu nhập dữ liệu đòi hỏi ghi nhận lỗi, `filter` có thể làm mất dữ liệu mà không biết SKU/dòng nào sai. Một hướng đúng hơn:

~~~text
RawLine
   │ validate
   ▼
Valid(line) | Invalid(list of issues)
   │
   ├── valid   → nhập vào hệ thống
   └── invalid → báo cáo lỗi cho người sửa
~~~

### `filter` có thể chạy sau validate khi chính sách là loại một tập con

Ví dụ chỉ tính giảm giá cho **dòng hợp lệ đủ điều kiện khuyến mại**:

~~~java
validatedLines.stream()
    .filter(PromotionRules::isEligible)
    .map(PromotionRules::calculateDiscount)
    .toList();
~~~

`PromotionRules` là lớp minh họa có các helper miền. Một dòng hợp lệ **không được ưu đãi** khác với một dòng nhập **không hợp lệ**; tách hai khái niệm giúp test và báo cáo chính xác.

## 20. `flatMap` xử lý 0..n phần tử trong pipeline

Khi một bản ghi chứa nhiều dòng, một phép biến đổi một-một là chưa đủ:

~~~java
record OrderBatch(String id, List<RawLine> lines) {}

List<RawLine> flattened = batches.stream()
    .flatMap(batch -> batch.lines().stream())
    .toList();
~~~

`batches` là danh sách các `OrderBatch`. `flatMap` nhận một `Stream<RawLine>` cho mỗi batch, rồi nối các phần tử vào một luồng phẳng.

### `map` có thể giữ lại một tầng lồng

~~~java
List<List<RawLine>> nested = batches.stream()
    .map(OrderBatch::lines)
    .toList();
~~~

Đây là hai kết quả có ngữ nghĩa khác: **danh sách các batch** và **danh sách tất cả dòng**. Nếu grouping theo batch là quan trọng để báo cáo lỗi hoặc xử lý transaction, làm phẳng quá sớm có thể làm mất metadata cần thiết.

### Khi dùng `mapMulti`?

Java 17 có `Stream.mapMulti`, có thể emit 0..n output qua một consumer mà không cần tạo một Stream con cho mỗi phần tử. Nó hữu ích ở những workload mà chức năng này rõ hơn/đỡ chi phí allocation; nhưng đừng đổi toàn bộ `flatMap` thành `mapMulti` nếu mã trở nên khó hiểu hoặc chưa đo được lợi ích.

**Lưu ý:** `Optional.flatMap`, `Result.flatMap` và `Stream.flatMap` đều tránh lồng ngữ cảnh, nhưng **ngữ nghĩa ngữ cảnh khác nhau**: thiếu giá trị, lỗi hoặc số phần tử. Không suy chỉ từ tên phương thức rằng chúng có cùng chính sách lỗi.

## 21. Gộp kết quả: aggregation cũng cần một trách nhiệm có tên

Một pipeline nhập dữ liệu thường có hai mức xử lý:

1. **Theo phần tử:** từ `RawLine` thành `PricedLine` hoặc `LineSummary`.
2. **Theo tập hợp:** tính tổng tiền, đếm dòng, nhóm theo SKU, tạo báo cáo.

Ví dụ:

~~~java
static long sumPayableCents(
    List<LineSummary> summaries
) {
    return summaries.stream()
        .mapToLong(LineSummary::payableCents)
        .reduce(0L, Math::addExact);
}
~~~

Tên `sumPayableCents` nói rõ **phép gộp và đơn vị**; `reduceData` không diễn đạt cùng ý nghĩa. Với list rỗng, kết quả là `0L` theo phần tử đơn vị của phép cộng.

### Nhóm theo một khóa có ý nghĩa

~~~java
import java.util.Map;
import java.util.stream.Collectors;

Map<String, List<LineSummary>> bySku =
    summaries.stream()
        .collect(Collectors.groupingBy(LineSummary::sku));
~~~

Nhóm theo SKU khác với tổng tiền theo SKU. Nếu yêu cầu tổng:

~~~java
Map<String, Long> payableBySku =
    summaries.stream()
        .collect(Collectors.groupingBy(
            LineSummary::sku,
            Collectors.reducing(
                0L,
                LineSummary::payableCents,
                Math::addExact
            )
        ));
~~~

`Collectors.reducing` mô tả một phép gom; cùng quy tắc overflow được giữ bằng `Math.addExact`. Không nên thay bằng `Long::sum` nếu hợp đồng yêu cầu phát hiện tràn số.

### Không ép mọi aggregation thành Stream

Nếu cần cả tổng số lượng, tổng tiền và một bộ thống kê phức tạp, một phép gấp theo record accumulator hoặc vòng lặp cục bộ có thể ít tạo collection hơn và dễ kiểm chứng hơn nhiều terminal operation lặp trên cùng input.

## 22. Thứ tự biến đổi có thể là quy tắc nghiệp vụ

Một ví dụ:

~~~text
normalizeSku → validateSku
~~~

cho phép nhập `" a-1 "` rồi chuẩn hóa thành `"A-1"` trước khi kiểm tra regex.

Đổi ngược:

~~~text
validateSku → normalizeSku
~~~

có thể từ chối một giá trị vốn hợp lệ sau chuẩn hóa. Đây là **thay đổi hợp đồng**, không phải một phép tái cấu trúc vô hại.

### Các phép không luôn giao hoán

Giả sử giảm 10% trước khi tính thuế và làm tròn ở mỗi bước có thể cho kết quả khác với tính thuế trước rồi giảm. Nếu đơn giá hoặc thuế là số thập phân, cách làm tròn khiến thứ tự quan trọng.

Về mặt toán học, không được tự giả định:

\[
g(f(x))=f(g(x)).
\]

Hai hàm có cùng input/output type có thể **được nối theo bất kỳ thứ tự nào về mặt compiler**, nhưng chỉ một thứ tự phản ánh đúng nghiệp vụ.

### Cách bảo vệ thứ tự

- Dùng các record phân biệt trạng thái (`RawLine`, `NormalizedLine`, `ValidatedLine`).
- Đặt tên pipeline theo policy (`priceImportedLine`).
- Viết test ở giá trị biên, ví dụ SKU chứa whitespace và subtotal đúng ngưỡng.
- Không tự đổi thứ tự `map`/`filter` để “tăng hiệu năng” nếu điều kiện có lỗi hoặc side effect.

## 23. Một `Stream` Java là lazy ở các thao tác trung gian

Đoạn:

~~~java
var stream = importedLines.stream()
    .map(OrderPipeline::parseRawLine)
    .map(OrderPipeline::normalizeParsedLine);
~~~

chỉ **xây mô tả pipeline**; những lời gọi mapper chưa nhất thiết được chạy. Khi có terminal operation:

~~~java
List<NormalizedLine> normalized = stream.toList();
~~~

thì Stream được duyệt và tính các bước cần thiết.

### Hệ quả

1. Nếu một dòng sai `quantityText`, exception thường xuất hiện **khi terminal operation duyệt tới dòng đó**, không phải tại dòng code thêm `map`.
2. Stream thông thường **không thể sử dụng lại** sau khi đã có terminal operation.
3. Với `findFirst`/`anyMatch`, pipeline có thể **dừng sớm**; không nên giả định mọi phần tử đều được xử lý.
4. Các tối ưu của Stream có thể tránh gọi một số callback khi kết quả terminal không cần tới chúng, miễn phù hợp hợp đồng.

### Phản ví dụ: không dùng `peek` làm audit

~~~java
long count = importedLines.stream()
    .peek(line -> auditService.record(line))
    .count();
~~~

`auditService` là dependency minh họa. Với nguồn có kích thước đã biết và một số pipeline, `count()` có thể được tối ưu không duyệt từng phần tử nên `peek` **không phải cơ chế chắc chắn ghi audit**. Đó là một tác dụng phụ phải thực hiện ở boundary với hợp đồng rõ, không được phụ thuộc hành vi traversal tình cờ.

### Lazy evaluation khác memoization

Một Stream có thể trì hoãn xử lý cho tới terminal operation, nhưng nó **không tự cache kết quả từng phép tính** để cho phép chạy lại cùng Stream. Nếu cần dùng cùng kết quả nhiều lần, ta có thể materialize vào `List`, dùng supplier tạo **Stream mới** hoặc thiết kế cache có ownership/consistency rõ.

## 24. Thứ tự gọi callback và trạng thái bên ngoài

Một Stream tuần tự có thứ tự encounter order thường duyệt các phần tử theo thứ tự của nguồn, nhưng **không nên dùng callback có side effect để suy ra số lần hoặc thời điểm xử lý** khi thay đổi terminal operation hoặc chuyển sang parallel stream.

Phản ví dụ:

~~~java
List<String> errors = new ArrayList<>();

importedLines.stream()
    .map(line -> {
        if (line.quantityText().isBlank()) {
            errors.add("missing quantity");
        }
        return line;
    })
    .findFirst();
~~~

Nếu mục tiêu là kiểm tra **mọi dòng**, `findFirst` chỉ cần dòng đầu tiên và pipeline có thể dừng ngay. Danh sách `errors` vì vậy không phải báo cáo đầy đủ.

### Tách phép kiểm tra khỏi việc lưu báo cáo

Một hướng rõ hơn:

~~~text
RawLine
   │ inspectRawLine (pure)
   ▼
InspectionResult
   │ collect all results
   ▼
ImportReport
   │ persist/report (effect boundary)
   ▼
External destination
~~~

Một lỗi cần ghi lại cho từng dòng nên là **dữ liệu trong kết quả**, không phải một side effect tùy thời điểm của các intermediate operations.

## 25. Ranh giới I/O: functional core và imperative shell

Trong hệ thống thực, đầu vào có thể đến từ HTTP, database hoặc CSV; kết quả phải được lưu. Ta không thể loại bỏ mọi I/O, nhưng có thể **tách thời điểm có I/O** khỏi các phép tính thuần:

~~~text
             Imperative shell
               ┌────────┐
  CSV/HTTP ────►│  đọc   │
               └───┬────┘
                   │ RawLine
                   ▼
             Functional core
            ┌──────────────┐
            │ parse        │
            │ normalize    │
            │ validate     │
            │ calculate    │
            │ project      │
            └──────┬───────┘
                   │ Summary/Result
                   ▼
             Imperative shell
               ┌────────┐
               │ lưu/gửi│ ───► DB/HTTP/Queue
               └────────┘
~~~

### Vì sao tách được là có giá trị?

- Kiểm thử parse/validate/calculate không cần database, network hay đồng hồ thật.
- Khi lỗi giá tiền, có thể tái tạo bằng một `RawLine` và policy cố định.
- Khi lỗi timeout, biết cần kiểm tra client/transaction chứ không chỉ thuật toán tính.
- Có thể tái sử dụng core trong batch, CLI hoặc API mà không kéo theo hạ tầng.

### Đừng giấu dependency thời gian

Nếu chương trình giảm giá trước ngày chiến dịch kết thúc, bước tính nên nhận mốc thời gian:

~~~java
static boolean isCampaignActiveAt(
    java.time.Instant checkedAt,
    java.time.Instant campaignEndsAt
) {
    return checkedAt.isBefore(campaignEndsAt);
}
~~~

Tầng ngoài lấy thời gian từ `Clock` và truyền vào. Hàm chỉ nhận dữ liệu được cung cấp, nên dễ test ở đúng thời điểm hết hạn. Không gọi `Instant.now()` bí mật trong một helper được công bố là thuần.

## 26. Giao tiếp hạ tầng không giống chuyển đổi một-một

Đừng nhét một lời gọi database vào `map` chỉ vì nó trả một object:

~~~java
// Phản ví dụ: ẩn I/O trong một bước có tên như projection.
List<OrderView> views = orders.stream()
    .map(order -> {
        Customer customer = repository.load(order.customerId());
        return new OrderView(order, customer);
    })
    .toList();
~~~

`Order`, `Customer`, `OrderView` và `repository` là các kiểu/dependency minh họa. Code có thể tạo **N+1 queries**, kết quả phụ thuộc trạng thái DB và chính sách lỗi bị trộn vào việc tạo view.

Một thiết kế thay thế:

~~~text
collect unique customer IDs
        │
        ▼
batchLoadCustomers (I/O, một boundary)
        │
        ▼
immutable customer snapshot by ID
        │
        ▼
enrichOrderWithCustomer (pure)
        │
        ▼
toOrderView (pure)
~~~

**Lưu ý:** batching chỉ phù hợp nếu API upstream hỗ trợ và snapshot đủ nhất quán cho nghiệp vụ. Một transaction mạnh hoặc locking có thể vẫn cần nếu các bản ghi phải được đọc ở cùng một thời điểm logic.

## 27. Pipeline theo phần tử và pipeline theo lô

Một luồng xử lý từng phần tử:

~~~text
raw1 → parse → normalize → validate → price
raw2 → parse → normalize → validate → price
raw3 → parse → normalize → validate → price
~~~

khác với một luồng xử lý theo pha:

~~~text
all raws
   → parse all
   → validate all / collect errors
   → batch load reference data
   → price all
   → commit all
~~~

### Khi xử lý theo phần tử thuận lợi

- Các phần tử tương đối độc lập.
- Không cần tham chiếu dữ liệu của dòng khác.
- Muốn stream để không giữ toàn bộ input trong memory.
- Có thể dừng sớm hợp lệ nếu gặp lỗi.

### Khi xử lý theo lô thuận lợi

- Cần báo cáo mọi lỗi trước khi cập nhật DB.
- Muốn batch database lookup hoặc xử lý theo nhóm.
- Có ràng buộc liên dòng (SKU trùng, tổng hạn mức).
- Cần transaction áp dụng cho **toàn bộ tập**.

**Đừng chỉ đổi từ `map` sang `for` rồi cho rằng đã thiết kế batch.** Điều quan trọng là **điểm kiểm tra toàn tập, thứ tự hiệu ứng và phạm vi commit**.

## 28. Tính bất biến giúp các bước độc lập và có thể kiểm thử

Trong mô hình record:

~~~java
ParsedLine parsed = parseRawLine(raw);
NormalizedLine normalized = normalizeParsedLine(parsed);
ValidatedLine validated = validateNormalizedLine(normalized);
~~~

Mỗi hàm **trả một giá trị mới**. `parsed` không bị `normalizeParsedLine` sửa; `normalized` không bị `validateNormalizedLine` sửa.

Nếu dùng một class mutable và các hàm dạng:

~~~java
void normalize(MutableLine line);
void validate(MutableLine line);
void calculate(MutableLine line);
~~~

người đọc phải biết **hàm nào sửa trường nào**, và có thể gặp trạng thái nửa chừng khi exception xảy ra. Không phải mutation luôn sai, nhưng nó **tạo thêm trạng thái cần theo dõi**.

### Không cấm mutation cục bộ khi có ownership rõ

~~~java
static List<String> toSkuList(
    List<ValidatedLine> lines
) {
    List<String> working = new ArrayList<>();
    for (ValidatedLine line : lines) {
        working.add(line.sku());
    }
    return List.copyOf(working);
}
~~~

`working` là accumulator cục bộ không bị trả trực tiếp, input là value records và kết quả là snapshot không thể sửa. Hàm có thể thuần từ góc nhìn người gọi trong điều kiện input ổn định.

### Tránh aliasing với các trường mutable

`record Report(List<MutableLine> lines)` không tự có bất biến sâu. Nếu một kết quả pipeline được chia sẻ cho nhiều service/thread, cần **copy ở boundary hoặc dùng immutable element types**. Tên record không thay thế hợp đồng sở hữu dữ liệu.

## 29. Parallel stream: phép chuyển đổi thuần giúp giảm rủi ro nhưng chưa đủ

Pipeline có thể được chuyển sang:

~~~java
List<LineSummary> summaries = importedLines
    .parallelStream()
    .map(OrderPipeline::priceImportedLine)
    .map(OrderPipeline::toLineSummary)
    .toList();
~~~

Trong ví dụ:

- Các `RawLine` là dữ liệu bất biến, không có alias mutable trong component.
- Stage không sửa biến global, không thêm vào chung một `ArrayList`.
- Kết quả xử lý từng dòng không phụ thuộc dòng khác.
- Phép tổng hợp cuối phải tuân thủ chính sách về thứ tự và phép gộp.

### Không kết luận “parallel nhanh hơn”

Parallel stream có chi phí phân chia, scheduling, combine và contention. Với 2 dòng đơn hàng, nó rất có thể **không đáng** sử dụng. Hãy đo throughput, latency và tài nguyên dưới workload thực tế trước khi chọn.

### Tính kết hợp của aggregation

Phép `reduce(identity, accumulator)` trong xử lý song song cần phép kết hợp **associative** và identity đúng. Với tổng tiền **không âm** và `Math.addExact`, mọi cách nhóm khi tổng biểu diễn được trong `long` đều cho cùng kết quả; nếu tổng vượt miền, lỗi overflow là hợp đồng. Với `double`, các cách nhóm có thể khác do sai số làm tròn, và nếu phép gộp chứa mutation/side effect, thứ tự cũng có thể bị ảnh hưởng.

### Side effect vào list chia sẻ là phản ví dụ

~~~java
List<String> shared = new ArrayList<>();
importedLines.parallelStream().forEach(
    raw -> shared.add(raw.sku())
);
~~~

`ArrayList` không thread-safe; code có data race. Thay bằng phép thu thập:

~~~java
List<String> skus = importedLines.parallelStream()
    .map(RawLine::sku)
    .toList();
~~~

Nếu cần encounter order, phải giữ nguồn có thứ tự và không thêm `unordered()` chỉ vì tối ưu. **Concurrency là phần của thiết kế, không phải phần thưởng tự động khi dùng FP.**

## 30. Refactor một lambda lớn thành các trách nhiệm có tên

Code ban đầu:

~~~java
List<LineSummary> summaries = importedLines.stream()
    .map(raw -> {
        String sku = raw.sku().strip()
            .toUpperCase(java.util.Locale.ROOT);
        int quantity = Integer.parseInt(
            raw.quantityText().strip()
        );
        long price = Long.parseLong(
            raw.unitPriceCentsText().strip()
        );
        if (!sku.matches("[A-Z0-9-]+") ||
            quantity <= 0 || price < 0L) {
            throw new IllegalArgumentException("invalid line");
        }
        long subtotal = Math.multiplyExact(
            (long) quantity, price
        );
        long discount = subtotal >= 100_000L
            ? subtotal / 10L : 0L;
        return new LineSummary(
            sku, quantity,
            Math.subtractExact(subtotal, discount)
        );
    })
    .toList();
~~~

Đoạn này không nhất thiết sai, nhưng người bảo trì phải đọc lại toàn bộ hàm để trả lời “lỗi parse hay giá?”, “SKU chuẩn hóa ở đâu?”, “ngưỡng chiết khấu là gì?”.

Refactor:

~~~java
List<LineSummary> summaries = importedLines.stream()
    .map(OrderPipeline::parseRawLine)
    .map(OrderPipeline::normalizeParsedLine)
    .map(OrderPipeline::validateNormalizedLine)
    .map(OrderPipeline::calculatePricedLine)
    .map(OrderPipeline::toLineSummary)
    .toList();
~~~

### Lộ trình an toàn

1. **Viết tests mô tả behavior cần giữ**: đầu vào hợp lệ, SKU hoa/thường, malformed numbers, số lượng 0, overflow, ngưỡng chiết khấu.
2. **Đặt tên biến** trong lambda lớn trước để hiểu dữ liệu đang mang nghĩa gì.
3. **Trích xuất parse và normalize** mà không đổi policy.
4. **Trích xuất validation** với invariant rõ và test riêng.
5. **Trích xuất calculate** và kiểm tra subtotal/discount/payable.
6. **Trích xuất projection**, xác định output cần giữ trường nào.
7. **Nối lại bằng method reference**, kiểm tra cả giá trị và loại lỗi.
8. **Đo nếu có thay đổi về allocation hoặc workload nóng**.

**Refactor không phải lời cho phép đổi contract.** Ví dụ đổi exception được quan sát, đổi chỗ normalize/validate hay thêm việc gọi DB là những thay đổi cần lý do và test riêng.

## 31. Granularity: tách đủ trách nhiệm, không tách mọi token

Một ví dụ không nhất thiết cần helper:

~~~java
List<String> ids = orders.stream()
    .map(Order::id)
    .toList();
~~~

`Order::id` đã tự giải thích. Tạo `extractOrderId` chỉ gọi `id()` có thể tăng số nơi phải nhảy tới khi đọc.

Khi nào nên tạo stage riêng?

| Tín hiệu | Lý do |
| --- | --- |
| Có thuật ngữ nghiệp vụ riêng | Tên stage diễn đạt policy |
| Có invariant và lỗi riêng | Dễ unit test và thông báo lỗi |
| Được dùng ở nhiều pipeline | Tránh code/logic bị phân kỳ |
| Có đầu vào/đầu ra ở trạng thái khác | Kiểu giúp ngăn dùng sai thứ tự |
| Tốn tài nguyên/đọc phụ thuộc riêng | Có thể profile và quản lý boundary |
| Một lambda đang trộn parse, validate, I/O | Có nhiều trách nhiệm cần tách |

Không bắt buộc mọi pipeline phải có năm record như bài này. Với bài toán rất nhỏ, hai record và vài hàm có thể đủ. **Số bước là kết quả của phân tích trách nhiệm**, không phải KPI.

### Tránh pipeline bị che hoàn toàn

Nếu `process()` chỉ gọi `stage1()`, mỗi stage lại gọi `helper1()` rồi `helper2()`, người đọc có thể phải qua nhiều tầng mới thấy quy tắc. Hãy giữ **độ sâu abstraction hợp lý** và dùng tên miền có ích ở mỗi tầng.

## 32. Hiệu năng: hợp thành đẹp chưa chắc rẻ hoặc đắt

Các chiến lược:

~~~text
A. Stream.map(parse).map(normalize).map(validate).map(price)
B. One composite Function rồi Stream.map(composite)
C. Một vòng lặp tạo kết quả bằng helper thuần
D. Batch parse/validate, lookup theo lô, rồi price
~~~

có những chi phí khác nhau: boxing, record allocation, list trung gian, JIT inlining, database round trips, GC và scheduling.

### Một vài nguyên tắc

- **Pipeline Stream thông thường** ghép những intermediate operations theo một lần duyệt khi terminal operation cần dữ liệu, không nhất thiết tạo List sau mỗi `map`.
- **Tự materialize List sau mỗi stage** giúp debug nhưng có thể tăng memory và copy.
- **Primitive streams** giảm boxing cho tổng số tiền: `mapToLong(...).reduce(0L,Math::addExact)`.
- **Trích xuất helper nhỏ** không nhất thiết gây overhead đáng kể vì JIT có thể inline, nhưng không có bảo đảm mọi lời gọi được inline.
- **I/O theo từng dòng** có thể đắt hơn mọi khác biệt giữa các kiểu pipeline thuần; nên nhìn nguồn chi phí chính trước.

### Khi nào đo?

Nếu code xử lý vài chục dòng mỗi request, ưu tiên tính đúng và khả năng đọc. Nếu xử lý hàng triệu dòng hoặc chạy ở hot path với ngân sách latency chặt, hãy so A/B/C **cùng dữ liệu, cùng chính sách lỗi, cùng kết quả** bằng JMH và theo dõi allocation; đo end-to-end nếu có I/O.

Không tự kết luận “functional chậm hơn imperative” hoặc ngược lại chỉ từ cú pháp.

## 33. Unit test từng bước: lỗi được khoanh vùng

Một test có thể kiểm tra parse:

~~~java
RawLine raw = new RawLine(" a-1 ", "2", "60000");
ParsedLine parsed = OrderPipeline.parseRawLine(raw);

if (parsed.quantity() != 2 ||
    parsed.unitPriceCents() != 60_000L) {
    throw new AssertionError("parse failed");
}
~~~

Và normalize:

~~~java
NormalizedLine normalized =
    OrderPipeline.normalizeParsedLine(parsed);

if (!normalized.sku().equals("A-1")) {
    throw new AssertionError("normalization failed");
}
~~~

Validation:

~~~java
ValidatedLine valid =
    OrderPipeline.validateNormalizedLine(normalized);

if (valid.quantity() != 2) {
    throw new AssertionError("validation output");
}
~~~

Tính giá:

~~~java
PricedLine priced =
    OrderPipeline.calculatePricedLine(valid);

if (priced.subtotalCents() != 120_000L ||
    priced.discountCents() != 12_000L ||
    priced.payableCents() != 108_000L) {
    throw new AssertionError("pricing policy failed");
}
~~~

**Nếu test parse sai thì ưu tiên kiểm tra parse**. Nếu tổng cuối sai nhưng từng `PricedLine` đúng, chuyển sang `sumPayableCents`. Đây là lợi ích trực tiếp của việc tách trách nhiệm.

### Test giá trị biên

| Tình huống | Kỳ vọng |
| --- | --- |
| SKU `" a-1 "` | `"A-1"` |
| SKU `"!!!"` | Lỗi validation |
| Quantity `"abc"` | Lỗi parse |
| Quantity `"0"` | Lỗi validation |
| Unit price `"-1"` | Lỗi validation |
| Subtotal 99.999 cent | Không giảm |
| Subtotal 100.000 cent | Giảm 10.000 cent |
| Subtotal 100.001 cent | Giảm 10.000 cent theo làm tròn xuống |
| `Long.MAX_VALUE × 2` | Lỗi overflow |

Test nên bao gồm **oracle độc lập** do hợp đồng quy định; chỉ so hai implementation với nhau có thể bỏ sót trường hợp cả hai cùng sai.

## 34. Property tests và các quy luật giữ nguyên ý nghĩa

Với `parse` và `validate`, chỉ kiểm tra vài ví dụ chưa chắc đủ. Có thể viết các thuộc tính:

### Luật 1 — Chuẩn hóa idempotent

\[
N(N(s))=N(s)
\]

với `s` trong miền được phép. Phải kiểm tra **cả việc giữ ý nghĩa**; idempotence một mình chưa đủ.

### Luật 2 — Tổng tiền không đổi khi chỉ thay representation của SKU

Nếu `" a-1 "` và `"A-1"` là cùng SKU theo policy, giữ quantity/price như nhau:

\[
payable(" a-1 ",q,p)=payable("A-1",q,p)
\]

với điều kiện cả hai đều hợp lệ sau chuẩn hóa và không overflow.

### Luật 3 — Kết quả phân tách và kết quả gộp trực tiếp

\[
priceImportedLine(r)
=
calculate(validate(normalize(parse(r))))
\]

với cùng policy và điều kiện đầu vào hợp lệ.

### Luật 4 — Tổng của hai danh sách

Với hai danh sách các `LineSummary` có `payableCents` không âm và không tràn tổng:

\[
sum(A\mathbin{+\!\!+}B)=sum(A)+sum(B).
\]

`+\!\!+` ký hiệu phép nối danh sách. Với các kiểu lỗi khác nhau, hoặc khi có tác dụng phụ trong fold, việc tách/gộp có thể làm thay đổi hành vi; cần xác định miền của luật.

### Luật 5 — Không sửa dữ liệu đầu vào

Sau khi xử lý `RawLine`, dữ liệu nguồn và tất cả record trung gian đã được giữ lại **không bị thay đổi**. Với `RawLine` chỉ gồm `String`, điều này là hệ quả của record không có mutable component.

**Property tests không thay thế test nghiệp vụ cụ thể.** Khi policy đổi, phải cập nhật mô tả luật và test tương ứng, không áp dụng một tính chất không còn đúng.

## 35. Gỡ lỗi có chiến lược: checkpoint nhưng không tạo pipeline rối

Để tìm một bug chỉ xuất hiện ở SKU Unicode, có thể tạm chia:

~~~java
List<ParsedLine> parsed = importedLines.stream()
    .map(OrderPipeline::parseRawLine)
    .toList();

List<NormalizedLine> normalized = parsed.stream()
    .map(OrderPipeline::normalizeParsedLine)
    .toList();

List<ValidatedLine> valid = normalized.stream()
    .map(OrderPipeline::validateNormalizedLine)
    .toList();
~~~

Ta có thể kiểm tra các collection trung gian trong debugger/test. Tuy nhiên, code production có thể quay lại chuỗi `map` trực tiếp sau khi lỗi được hiểu rõ để giảm bộ nhớ trung gian.

### Tránh logging trong mọi `map` để “biết chắc”

`peek` và các side effect trong intermediate operations không có contract đảm bảo số lần/đúng thứ tự dưới mọi terminal operation hay parallel processing. Nếu cần trace bắt buộc, mô hình hóa **dữ liệu trace** (ví dụ `ValidationReport`, `ProcessingOutcome`) rồi ghi log/audit ở boundary, hoặc đặt logging bao quanh lời gọi rõ ràng.

### Giữ ngữ cảnh dòng và nguồn lỗi

Khi nhập file, thông tin `lineNumber`/`sourceId` nên đi cùng dữ liệu hoặc report để biết record nào sai. Không nhất thiết gắn số dòng vào tất cả domain type — có thể dùng wrapper:

~~~java
record Located<T>(int lineNumber, T value) {}
~~~

Khi một stage làm lỗi, `Located<RawLine>` cho phép boundary xây thông báo `line 12: INVALID_QUANTITY` mà không cần global mutable counter. **Thông tin nguồn và dữ liệu miền có thể được tổ chức thành hai lớp rõ ràng.**

## 36. Chương trình Java 17 hoàn chỉnh: một pipeline có thể chạy

Các ví dụ ở những mục trước có thể nằm trong nhiều snippet ngữ cảnh. Đoạn sau là **một tệp Java tự chứa**, tên `OrderPipeline.java`. Nó gồm:

1. Năm kiểu dữ liệu từ raw tới priced và một kiểu summary.
2. Các hàm thuần cho từng giai đoạn.
3. Một phép hợp thành `Function.andThen`.
4. Pipeline xử lý nhiều dòng bằng `Stream`.
5. Kiểm tra tổng tiền, bất biến nguồn và lỗi ở biên.

~~~java
import java.util.List;
import java.util.Locale;
import java.util.Objects;
import java.util.function.Function;

public final class OrderPipeline {
    private OrderPipeline() {}

    record RawLine(
        String sku,
        String quantityText,
        String unitPriceCentsText
    ) {}

    record ParsedLine(
        String sku,
        int quantity,
        long unitPriceCents
    ) {}

    record NormalizedLine(
        String sku,
        int quantity,
        long unitPriceCents
    ) {
        NormalizedLine {
            sku = Objects.requireNonNull(sku, "sku")
                .strip()
                .toUpperCase(Locale.ROOT);
        }
    }

    record ValidatedLine(
        String sku,
        int quantity,
        long unitPriceCents
    ) {
        ValidatedLine {
            Objects.requireNonNull(sku, "sku");
            if (!sku.matches("[A-Z0-9-]+")) {
                throw new IllegalArgumentException(
                    "invalid SKU"
                );
            }
            if (quantity <= 0) {
                throw new IllegalArgumentException(
                    "quantity must be positive"
                );
            }
            if (unitPriceCents < 0L) {
                throw new IllegalArgumentException(
                    "unit price must be nonnegative"
                );
            }
        }
    }

    record PricedLine(
        String sku,
        int quantity,
        long subtotalCents,
        long discountCents,
        long payableCents
    ) {}

    record LineSummary(
        String sku,
        int quantity,
        long payableCents
    ) {}

    static ParsedLine parseRawLine(RawLine raw) {
        Objects.requireNonNull(raw, "raw");

        int quantity = Integer.parseInt(
            Objects.requireNonNull(
                raw.quantityText(), "quantityText"
            ).strip()
        );
        long price = Long.parseLong(
            Objects.requireNonNull(
                raw.unitPriceCentsText(),
                "unitPriceCentsText"
            ).strip()
        );

        return new ParsedLine(raw.sku(), quantity, price);
    }

    static NormalizedLine normalizeParsedLine(
        ParsedLine parsed
    ) {
        Objects.requireNonNull(parsed, "parsed");
        return new NormalizedLine(
            parsed.sku(),
            parsed.quantity(),
            parsed.unitPriceCents()
        );
    }

    static ValidatedLine validateNormalizedLine(
        NormalizedLine normalized
    ) {
        Objects.requireNonNull(normalized, "normalized");
        return new ValidatedLine(
            normalized.sku(),
            normalized.quantity(),
            normalized.unitPriceCents()
        );
    }

    static PricedLine calculatePricedLine(
        ValidatedLine valid
    ) {
        Objects.requireNonNull(valid, "valid");

        long subtotal = Math.multiplyExact(
            (long) valid.quantity(),
            valid.unitPriceCents()
        );
        long discount = subtotal >= 100_000L
            ? subtotal / 10L
            : 0L;
        long payable = Math.subtractExact(
            subtotal, discount
        );

        return new PricedLine(
            valid.sku(),
            valid.quantity(),
            subtotal,
            discount,
            payable
        );
    }

    static LineSummary toLineSummary(PricedLine priced) {
        Objects.requireNonNull(priced, "priced");
        return new LineSummary(
            priced.sku(),
            priced.quantity(),
            priced.payableCents()
        );
    }

    static PricedLine priceImportedLine(RawLine raw) {
        ParsedLine parsed = parseRawLine(raw);
        NormalizedLine normalized =
            normalizeParsedLine(parsed);
        ValidatedLine validated =
            validateNormalizedLine(normalized);
        return calculatePricedLine(validated);
    }

    static long sumPayableCents(
        List<LineSummary> lines
    ) {
        return lines.stream()
            .mapToLong(LineSummary::payableCents)
            .reduce(0L, Math::addExact);
    }

    private static void require(
        boolean condition,
        String message
    ) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        List<RawLine> importedLines = List.of(
            new RawLine(" a-1 ", "2", "60000"),
            new RawLine("B-2", "1", "10000")
        );

        List<LineSummary> summaries =
            importedLines.stream()
                .map(OrderPipeline::parseRawLine)
                .map(OrderPipeline::normalizeParsedLine)
                .map(OrderPipeline::validateNormalizedLine)
                .map(OrderPipeline::calculatePricedLine)
                .map(OrderPipeline::toLineSummary)
                .toList();

        long total = sumPayableCents(summaries);
        require(total == 118_000L, "payable total");

        require(
            summaries.get(0).equals(
                new LineSummary("A-1", 2, 108_000L)
            ),
            "line A-1"
        );
        require(
            summaries.get(1).equals(
                new LineSummary("B-2", 1, 10_000L)
            ),
            "line B-2"
        );

        // Dữ liệu đầu vào không bị thay đổi.
        require(
            importedLines.get(0).sku().equals(" a-1 "),
            "input must stay unchanged"
        );

        // Phép hợp thành bằng Function cho cùng kết quả.
        Function<RawLine, ParsedLine> parse =
            OrderPipeline::parseRawLine;

        Function<RawLine, PricedLine> composite = parse
            .andThen(OrderPipeline::normalizeParsedLine)
            .andThen(OrderPipeline::validateNormalizedLine)
            .andThen(OrderPipeline::calculatePricedLine);

        require(
            composite.apply(importedLines.get(0))
                .equals(priceImportedLine(importedLines.get(0))),
            "composition must equal direct pipeline"
        );

        boolean rejectedZeroQuantity = false;
        try {
            priceImportedLine(
                new RawLine("A-1", "0", "10000")
            );
        } catch (IllegalArgumentException expected) {
            rejectedZeroQuantity = true;
        }
        require(
            rejectedZeroQuantity,
            "quantity zero must be rejected"
        );

        System.out.println("summaries = " + summaries);
        System.out.println("payableTotalCents = " + total);
        System.out.println("ALL CHECKS PASSED");
    }
}
~~~

Biên dịch và chạy trong thư mục lưu file:

~~~bash
javac --release 17 OrderPipeline.java
java OrderPipeline
~~~

Kết quả mong đợi:

~~~text
summaries = [LineSummary[sku=A-1, quantity=2, payableCents=108000], LineSummary[sku=B-2, quantity=1, payableCents=10000]]
payableTotalCents = 118000
ALL CHECKS PASSED
~~~

### Điểm cần quan sát trong chương trình

- Mọi stage được khai báo riêng, dễ test và có kiểu giữa các bước.
- Không cần mở database hoặc chạy server.
- `Stream.toList()` cho danh sách không thể sửa qua API.
- `RawLine` không đổi sau khi xử lý.
- Kết quả `Function.andThen` bằng hàm điều phối trực tiếp.
- Input sai số lượng bị từ chối **trước khi tính giá**.
- Nếu một dòng gây overflow ở bước calculate, exception vẫn phải được xử lý tại boundary phù hợp; chương trình demo không tự chuyển overflow thành một `Result`.

**Giới hạn:** đây là bài thực hành để hiểu composition, không phải sản phẩm hoàn chỉnh. Chưa xử lý đầy đủ CSV có dấu ngoặc kép, phân quyền, currency, dữ liệu nhập nhiều dòng lỗi, transaction hay quy trình thanh toán. Những phần ấy đòi hỏi policy và boundary riêng.

## 37. Thiết kế chính sách lỗi cho pipeline nhập dữ liệu

Giả sử import từ CSV với yêu cầu **không bỏ dòng sai**, và có hai chế độ:

- **All-or-nothing:** nếu có dòng lỗi, không ghi dòng nào.
- **Best-effort:** chấp nhận dòng hợp lệ, trả report cho các dòng lỗi.

Pipeline thuần theo kiểu `Result` có thể giữ cả dữ liệu và lỗi:

~~~java
record Located<T>(int lineNumber, T value) {}

record LineFailure(int lineNumber, String code) {}

record ImportReport(
    List<LineSummary> accepted,
    List<LineFailure> rejected
) {
    ImportReport {
        accepted = List.copyOf(accepted);
        rejected = List.copyOf(rejected);
    }
}
~~~

**Cần quyết định ở tầng toàn tập:** nhận một danh sách `Result<LineSummary,LineFailure>`, rồi chia thành accepted và rejected. `ImportReport` chưa lưu database; nó chỉ biểu diễn kết quả tính toán.

### All-or-nothing

~~~text
parse all rows
    │
    ├─ bất kỳ lỗi nào ─► trả report, không commit
    │
    └─ không lỗi ──────► commit trong transaction
~~~

### Best-effort

~~~text
parse all rows
    │
    ├─ accepted ───────► commit theo batch có policy
    └─ rejected ───────► gửi report cho bên nhập
~~~

**Hai chế độ không thể hoán đổi chỉ bằng cách đổi `filter`.** Chúng khác nhau về tác dụng phụ, transaction, retry và lời hứa với người gọi.

### Ranh giới transaction và lỗi mạng

Nếu validation thành công nhưng lưu database thất bại, đó là **lỗi hạ tầng**, không nên gộp với `INVALID_SKU`. Một transaction DB có thể rollback thay đổi trong DB, nhưng không tự rollback email hoặc message đã gửi. Khi cần độ tin cậy cao, xem xét outbox/idempotency theo kiến trúc thực tế.

## 38. Tình huống thiết kế: nhiều nguồn và nhiều bước phụ thuộc

Giả sử đơn hàng cần lấy thêm thông tin chương trình ưu đãi và tồn kho:

~~~text
RawLine
   │ parse / normalize / validate (pure)
   ▼
ValidatedLine
   │ load stock / promotion (I/O)
   ▼
ReferenceDataSnapshot
   │ calculate allocation and price (pure)
   ▼
Decision
   │ persist / publish (I/O)
   ▼
Confirmation
~~~

Một pipeline thuần không nên gọi `stockRepository.reserve` trong `calculatePricedLine`, vì reservation là **command có tranh chấp trạng thái** và có thể cần transaction. Một hướng:

1. Parse và validate dữ liệu.
2. Load snapshot tồn kho, promotion và currency policy qua những port có hợp đồng.
3. Truyền các giá trị ổn định vào hàm thuần `calculateDecision`.
4. Kiểm tra điều kiện concurrency/version trước khi commit.
5. Persist/reserve trong transaction có cơ chế retry/idempotency.
6. Publish event bằng cơ chế đã thiết kế cho failure.

### Kết hợp dữ liệu có thể thiếu

Nếu promotion không tồn tại, có thể hiểu là **không có ưu đãi**; nếu stock record không tồn tại, có thể là **SKU không hợp lệ**; nếu repository timeout, phải là **lỗi hạ tầng**. Cùng một kiểu `Optional` không nên gộp cả ba theo một chính sách mơ hồ.

### Hợp thành không tự giải quyết concurrency

`Function.andThen` có thể làm rõ luồng thuần, nhưng **không tạo transaction, lock, backpressure, cancellation hoặc scheduler**. Khi một bước là bất đồng bộ, có thể cần `CompletableFuture.thenCompose` hoặc kiểu effect/reactive có hợp đồng khác. Chọn abstraction theo **ngữ nghĩa của dòng dữ liệu**, không chỉ để giữ hình thức một chuỗi phương thức.

## 39. Những lỗi thường gặp khi thiết kế pipeline

| Sai lầm | Vì sao nguy hiểm? | Hướng sửa |
| --- | --- | --- |
| Dùng `f`, `g`, `processData` cho mọi bước | Không biết quy tắc nghiệp vụ | Đặt tên `parse`, `validate`, `calculate` theo output |
| Gộp parse, validate và persist trong một lambda | Lỗi cú pháp, miền, I/O bị trộn | Tách theo hợp đồng |
| Dùng một mutable object có nhiều cờ trạng thái | Có thể tạo trạng thái chưa hợp lệ | Kiểu dữ liệu theo giai đoạn |
| Tạo record nhưng không kiểm invariant | Tên `ValidatedLine` có thể chỉ là nhãn | Constructor/factory bảo vệ điều kiện |
| Dùng `filter` để loại dòng nhập sai | Mất dữ liệu/lý do lỗi | Trả Result/ValidationReport |
| Dùng `Optional.empty()` khi DB timeout | Nhầm lỗi hệ thống với absence | Error type hoặc exception rõ |
| Dùng `map` khi mapper đã trả Optional/Result/Stream | Ngữ cảnh lồng ngoài ý muốn | Cân nhắc `flatMap` theo contract |
| Dùng `flatMap` để làm phẳng batch quá sớm | Mất lineNumber, batchId, transaction scope | Giữ wrapper metadata |
| Hoán đổi normalize và validate cho tiện | Có thể đổi quyết định hợp lệ | Test thứ tự policy |
| Hoán đổi discount/tax không xét rounding | Sai tiền theo chính sách | Định nghĩa thứ tự nghiệp vụ |
| Dùng `double` cho tiền không có rounding policy | Sai số số thực và scale | Đơn vị cent/BigDecimal/value object |
| Cộng `long` không checked arithmetic khi phải bắt overflow | Kết quả có thể wrap | `Math.addExact`/`multiplyExact` |
| Ghi audit trong `peek` hoặc `map` | Lazy/short-circuit/optimization có thể bỏ callback | Tách effect boundary |
| Dùng `findFirst` rồi tin mọi dòng đã validate | Terminal operation có thể dừng sớm | Dùng toàn tập/report khi cần |
| Sử dụng lại một Stream sau terminal | Stream là single-use | Tạo Stream mới hoặc materialize |
| Gọi repository trong `map` theo từng phần tử | Có thể tạo N+1 I/O và lỗi khó kiểm soát | Batch load khi phù hợp |
| Stream song song thêm vào `ArrayList` chung | Data race và sai số lượng phần tử | Collector và phép biến đổi thuần |
| Tin rằng `parallelStream` luôn nhanh hơn | Overhead phụ thuộc size và workload | Đo benchmark thực |
| Chia thành List ở mọi giai đoạn mà không cần | Tăng allocation/memory | Chain trực tiếp, checkpoint khi debug |
| Một helper cho mọi accessor nhỏ | Tăng indirection không thêm nghĩa | Chỉ trích xuất khi có policy/contract |
| Hợp thành bằng `andThen` là chắc chắn thuần | Callback vẫn có thể sửa state/I/O | Kiểm tra behavior từng stage |
| Dùng `Result` mà mapper vẫn ném exception không kiểm soát | Có hai kênh lỗi không được công bố | Quy định boundary lỗi rõ |
| Dùng fail-fast cho form cần tất cả lỗi | Người dùng phải sửa từng lỗi một | Validation tích lũy cho kiểm tra độc lập |
| Dùng Validation gom lỗi hạ tầng và lỗi form | Người dùng không thể sửa lỗi hạ tầng | Phân loại lỗi theo trách nhiệm |
| Đưa publish/payment vào updater có thể retry | Có nguy cơ thực hiện hiệu ứng lặp | Pure transition + idempotent shell |
| Viết test chỉ cho happy path | Bỏ sót invalid input và overflow | Test ngưỡng, lỗi và tính bất biến |
| Thay đổi contract khi refactor pipeline | Tạo bug mới dưới vỏ “cleanup” | Characterization tests và review policy |
| Cho rằng nhiều operator nghĩa là thiết kế FP tốt | Cú pháp đẹp không bảo đảm hiểu đúng | Đánh giá mô hình dữ liệu và hiệu ứng |

**Hợp thành hàm là một phương pháp tổ chức trách nhiệm; nó không miễn trừ trách nhiệm thiết kế lỗi, tài nguyên, concurrency và tính đúng đắn.**

## 40. Bài tập thực hành

Các bài tập dùng **Java 17**. Với mỗi bài, hãy xác định **input, output, lỗi, side effect** trước khi triển khai; khi refactor hãy giữ nguyên những hành vi quan sát được mà đề bài yêu cầu. Các đoạn ví dụ rời có thể cần đặt trong class/import phù hợp; chương trình ở mục 36 là bản tự chứa để bắt đầu.

### Bài 1 — Vẽ đường đi dữ liệu

Cho chuỗi `RawLine -> ParsedLine -> NormalizedLine -> ValidatedLine -> PricedLine -> LineSummary`. Vẽ sơ đồ bằng các mũi tên, ghi mục tiêu và lỗi của từng stage. Vì sao `calculatePricedLine` không nên nhận `RawLine` trực tiếp khi các quy tắc nhập dữ liệu phức tạp?

### Bài 2 — Tự viết parse stage

Triển khai `parseRawLine` cho `quantityText` và `unitPriceCentsText`. Test `"2"`, `" 002 "`, `"abc"`, chuỗi rỗng và chuỗi lớn hơn `Long.MAX_VALUE`. Phân biệt **lỗi cú pháp** với số âm **parse được nhưng invalid**.

### Bài 3 — Normalize theo policy

Giả sử SKU không phân biệt hoa/thường. Viết `normalizeParsedLine` và test `" a-1 " -> "A-1"`. Kiểm tra idempotence của quy tắc chuẩn hóa. Sau đó đổi giả định: SKU phân biệt chữ hoa/thường; giải thích vì sao implementation cũ không còn đúng.

### Bài 4 — Validation bảo vệ invariant

Viết compact constructor `ValidatedLine` từ chối SKU có `!`, quantity `<=0` và đơn giá âm. Viết test cho từng lỗi riêng biệt. Tại sao tên kiểu `ValidatedLine` chưa có giá trị bảo vệ nếu constructor cho phép tạo invalid instance?

### Bài 5 — Tính tiền và kiểm tra ngưỡng

Viết `calculatePricedLine` theo chính sách của ví dụ. Test subtotal 99.999, 100.000 và 100.001 cent; kiểm tra số tiền giảm khi chia nguyên. Thử `Long.MAX_VALUE × 2`, xác nhận không bị wrap thành một kết quả tiền khác.

### Bài 6 — Projection tách khỏi xuất bản

Viết `toLineSummary(PricedLine)` chỉ lấy SKU, số lượng và payable. Thiết kế riêng một interface `SummaryPublisher` có thao tác gửi summary. Giải thích vì sao `toLineSummary` nên dễ unit test mà không cần mạng.

### Bài 7 — Đọc `andThen` và `compose`

Cho `f(x)=x+2` và `g(x)=3x` dưới dạng `Function<Integer,Integer>`. Tính:

~~~java
f.andThen(g).apply(4);
g.compose(f).apply(4);
f.compose(g).apply(4);
~~~

Kết quả lần lượt là `18`, `18` và `14`. Giải thích bằng sơ đồ mũi tên; vì sao không thể đổi thứ tự gọi chỉ vì cả hai đều nhận/trả Integer?

### Bài 8 — Hợp thành có kiểu

Tạo `Function<RawLine,ParsedLine>`, rồi dùng `andThen` nối normalize, validate, calculate. Viết phương thức tương đương bằng các biến trung gian. So kết quả trên ít nhất năm `RawLine` hợp lệ.

### Bài 9 — Một giá trị hay nhiều giá trị?

Viết `priceImportedLine(RawLine)` không dùng Stream một phần tử. Sau đó dùng nó trong `List<RawLine>.stream().map(...)`. Phân biệt **orchestration function cho một dòng** và **pipeline theo collection**.

### Bài 10 — `map` và `flatMap` của Optional

Cho `Optional<Profile>` và `Profile(Optional<String> nickname)`. Viết lời gọi `map` tạo Optional lồng, rồi sửa bằng `flatMap`. Nêu trường hợp null từ mapper cần tránh và khi nào empty là ngữ nghĩa hợp lệ.

### Bài 11 — Lỗi parse dưới dạng Result

Xây một `Result<Integer,LineIssue>` với `Ok`/`Err`. Biến `parseQuantityText` thành hàm trả Result và nối `requirePositive` bằng `flatMap`. Test `"abc"`, `"0"` và `"2"`; xác nhận bước sau không chạy khi đã Err.

### Bài 12 — Tích lũy lỗi độc lập

Form đầu vào có SKU, số lượng và đơn giá. Hãy viết một bước validation trả **mọi lỗi trường độc lập** bằng danh sách bất biến. So với phiên bản `Result.flatMap` chỉ dừng ở lỗi đầu tiên. Giải thích kiểm tra nào cần kết quả parse trước nên không thể chạy vô điều kiện.

### Bài 13 — `filter` không thể thay toàn bộ validation

Cho 100 dòng nhập, trong đó 7 dòng sai. Thiết kế báo cáo `accepted`/`rejected` có số dòng nguồn và mã lỗi. Vì sao chỉ gọi `filter(isValid)` sẽ không đáp ứng yêu cầu báo cáo? Khi nào filter vẫn là lựa chọn đúng?

### Bài 14 — Làm phẳng batch

Cho ba `OrderBatch`, mỗi batch có nhiều `RawLine`. Viết một pipeline dùng `flatMap` để lấy tất cả dòng; so với `map(OrderBatch::lines)`. Sau đó giữ `batchId`/`lineNumber` bằng wrapper `Located<T>`. Vì sao metadata có thể quan trọng khi cần rollback từng batch?

### Bài 15 — Gom tổng và nhóm

Viết `sumPayableCents` với `Math.addExact`, rồi nhóm `LineSummary` theo SKU và tổng tiền của mỗi SKU. Với list rỗng, tổng phải bằng `0L`. Tạo test hai dòng trùng SKU và xác minh tổng nhóm.

### Bài 16 — Thứ tự stage có thể thay đổi kết quả

Đặt `validateSku` trước và sau `normalizeSku` đối với `" a-1 "`. Viết test thể hiện khác biệt. Tìm thêm ví dụ tax/discount hoặc rounding cho thấy hai phép biến đổi không giao hoán.

### Bài 17 — Lazy evaluation và short-circuit

Tạo Stream với `map` tăng một counter cục bộ để quan sát **trong test minh họa**, sau đó thử `findFirst` và `toList`. Nêu vì sao không được dùng counter đó làm audit production; thử `count` với pipeline phù hợp và thảo luận khả năng tối ưu không gọi mapper.

### Bài 18 — Trích xuất khỏi lambda lớn

Một `map` 30 dòng cùng parse, normalize, validate, price và ghi log. Hãy tách thành các helper có tên, đưa log ra boundary và viết characterization tests. Nêu rõ thay đổi nào là refactor và thay đổi nào là sửa business rule.

### Bài 19 — Batching I/O

Một service load customer bằng JDBC trong `map` của mỗi đơn hàng, gây N+1 query. Hãy thiết kế pipeline: lấy danh sách customer IDs, batch-load, tạo snapshot bất biến, rồi enrich và project thuần. Nêu cách xử lý customer missing và DB timeout **khác nhau**.

### Bài 20 — Parallel stream có an toàn không?

So `parallelStream().map(pureTransform).toList()` với `parallelStream().forEach(x -> sharedArrayList.add(x))`. Phân tích data race, thứ tự output và overhead. Viết test đối chiếu kết quả tuần tự/song song trên input hợp lệ; không lấy tốc độ từ một lần chạy ngẫu nhiên làm kết luận.

### Bài 21 — Debug bằng checkpoint

Với một bug chỉ xảy ra khi SKU có khoảng trắng và chữ thường, hãy chia pipeline thành `parsed`, `normalized`, `validated`, `priced` để kiểm tra từng bước. Sau khi sửa, cân nhắc có giữ các collection trung gian ở production hay không và giải thích theo kích thước dữ liệu.

### Bài 22 — Transaction toàn tập và best-effort

Thiết kế hai chế độ import:

1. **All-or-nothing:** nếu có lỗi ở bất kỳ dòng nào, không commit dòng nào.
2. **Best-effort:** commit dòng hợp lệ, trả danh sách lỗi của các dòng bị từ chối.

Phân loại rõ **lỗi đầu vào**, **lỗi dữ liệu tham chiếu** và **lỗi I/O/transaction**. Vì sao hai mode không thể chỉ khác nhau bằng việc chèn một `filter`?

### Bài 23 — Tách core và shell

Một quy trình đặt hàng cần dùng `Clock`, repository và event publisher. Thiết kế hàm thuần `calculateOrderDecision(validated,policy,checkedAt)` nhận input tường minh, rồi service điều phối đọc và ghi. Nêu nơi xử lý optimistic lock và idempotency để tránh gửi event hai lần.

### Bài 24 — Review kiến trúc pipeline

Cho:

~~~java
var result = rows.stream()
    .map(this::convert)
    .filter(this::check)
    .map(this::process)
    .peek(this::log)
    .toList();
~~~

Hãy hỏi tác giả: `rows` là dữ liệu gì, `convert` có thể lỗi ra sao, `check` là lựa chọn hay validation, `process` có I/O không, `log` có bắt buộc không? Đề xuất tên/kiểu cho từng stage và ít nhất sáu test. Nếu chưa biết policy, **không tự tưởng tượng quy tắc nghiệp vụ chỉ để làm code trông đẹp hơn**.

## 41. Checklist trước khi thiết kế hoặc refactor pipeline

1. **Mục tiêu đầu ra có rõ không?** Một kết quả, danh sách, báo cáo lỗi hay command?
2. **Mỗi stage có trách nhiệm có tên không?** Parse, normalize, validate, calculate, project hay publish?
3. **Có thể nêu input/output type của từng bước không?**
4. **Tiền điều kiện và bất biến sau bước đã được thực thi chưa?**
5. **Có nhầm số liệu thô với dữ liệu đã validate không?**
6. **Thứ tự normalize/validate/tax/discount có là policy rõ không?**
7. **Có dữ liệu có thể thiếu không?** Empty khác error như thế nào?
8. **Có bước có thể thất bại không?** Exception/Result/Validation có hợp đồng nhất quán không?
9. **Nếu dùng Result.flatMap, có bước nào vẫn âm thầm ném lỗi dự kiến không?**
10. **Nếu cần mọi lỗi form, có thực sự kiểm tra độc lập không?**
11. **Có dùng filter để che dữ liệu lỗi cần báo cáo không?**
12. **Số phần tử sau stage có thể thay đổi không?** Map hay flatMap mới đúng?
13. **Làm phẳng batch có làm mất batch ID/line number không?**
14. **Có I/O hoặc mutable shared state trong mapper không?** Có thể tách ra boundary?
15. **Tầng tính có đọc Clock/random/global config ngầm không?** Có thể truyền input?
16. **Có giữ nguồn dữ liệu/giá trị trung gian bất biến đúng mức không?**
17. **Nếu dùng Stream, đã hiểu lazy và single-use chưa?**
18. **Terminal operation có short-circuit làm thiếu audit/validation không?**
19. **Tác dụng phụ có được đảm bảo thực hiện đúng bởi shell không?**
20. **Có N+1 query hay I/O lặp qua từng dòng không?** Batch khi có lợi?
21. **Cần xử lý theo từng dòng hay toàn tập?** Transaction, report, cross-row constraints?
22. **Nếu chuyển sang parallel, callbacks có độc lập và reduction hợp lệ không?**
23. **Có kiểm soát overflow/rounding/đơn vị trong aggregation không?**
24. **Các bước có test riêng ở success, boundary và error không?**
25. **Pipeline toàn bộ có expected độc lập và test bất biến đầu vào không?**
26. **Có cần lưu checkpoint chỉ để debug không?** Chi phí memory có phù hợp?
27. **Có đang trích xuất helper chỉ vì một accessor quá đơn giản không?**
28. **Có đang giấu mọi bước sau một tên `process` quá rộng không?**
29. **Có đo overhead khi workload lớn và đúng kết quả trước khi tối ưu không?**
30. **Refactor có giữ hợp đồng lỗi và thứ tự hiệu ứng không?**
31. **Boundary I/O có transaction, retry, cancellation/idempotency theo policy không?**
32. **Người mới có đọc pipeline từ đầu đến cuối như một quy trình nghiệp vụ không?**

## 42. Ghi nhớ

**Pipeline dữ liệu là sự hợp thành của những bước có trách nhiệm rõ ràng.** Một chuỗi `parse → normalize → validate → calculate → project` có giá trị vì người đọc hiểu được dữ liệu đang biến đổi từ trạng thái nào sang trạng thái nào, bước nào có lỗi và bước nào bảo vệ invariant — không phải vì nó có nhiều `map`.

**Kiểu dữ liệu, tên hàm và thứ tự xử lý phải đi cùng nhau.** `RawLine` không tương đương `ValidatedLine`; `filter` loại một tập con chứ không thay nghĩa của validation; `map` biến một phần tử thành một giá trị, còn `flatMap` xử lý những ngữ cảnh đã chứa kết quả; `andThen` và `compose` chỉ hợp lệ theo kiểu và thứ tự nghiệp vụ. Với lỗi, phải quyết định fail-fast, gom lỗi độc lập hay tiếp tục xử lý từng dòng có báo cáo.

**Hàm thuần và dữ liệu bất biến giúp core dễ kiểm thử và hợp thành**, nhưng hệ thống còn cần đọc file, truy vấn database, lưu trạng thái và gửi event. Những tác dụng phụ ấy nên có **boundary rõ** với transaction, retry, resource và idempotency phù hợp; không giấu vào `map` hoặc `peek` rồi mặc định Stream đảm bảo thực thi.

Trong **FUNCTIONAL_PROGRAMMING**, cách thiết kế hữu ích nhất không phải chia nhỏ code bằng mọi giá mà là **tách đúng những quy tắc có thể suy luận độc lập, rồi nối lại thành một dòng dữ liệu có hợp đồng đủ rõ để debug, kiểm thử, mở rộng và tối ưu an toàn**.
