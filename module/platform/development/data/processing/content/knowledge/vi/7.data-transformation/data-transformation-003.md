# Làm phẳng collection hoặc cấu trúc lồng nhau

> **Biến đổi dữ liệu · DATA_PROCESSING** — Trong một pipeline xử lý dữ liệu, một bản ghi đầu vào có thể chứa **nhiều bản ghi con**: đơn hàng có danh sách sản phẩm, khách hàng có nhiều địa chỉ, sự kiện có các phần tử payload, hoặc file JSON có mảng nằm trong mảng. **Làm phẳng** (*flatten*) chuyển cấu trúc lồng nhau thành luồng phần tử ở cấp cần xử lý. Trong Java Collections và Stream API, công cụ quan trọng nhất là `flatMap`. Hiểu đúng phép biến đổi này giúp chuẩn hóa, lọc, join, gom nhóm và tổng hợp mà không đếm nhầm bản ghi hoặc làm mất ngữ cảnh cha.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt `map` với `flatMap`, nhận biết đầu vào kiểu `Stream<List<T>>` và đầu ra kiểu `Stream<T>`.
2. Chọn **đơn vị bản ghi** trước và sau khi làm phẳng: từ **đơn hàng** sang **dòng sản phẩm**, từ **sự kiện** sang **bản ghi con**, hoặc từ **cây** sang **các nút**.
3. Giữ thuộc tính của bản ghi cha như `orderId`, `customerId`, thời gian sự kiện hoặc metadata khi xuất từng bản ghi con.
4. Quy định rõ xử lý collection rỗng, thiếu, `null`, bản ghi con sai định dạng, trùng khóa và lỗi join.
5. Viết pipeline Java 17 có `flatMap`, `Optional.stream`, `groupingBy` và `BigDecimal`; đối soát số bản ghi và tiền trước/sau mỗi bước.
6. Dự đoán chi phí bộ nhớ, việc nở số dòng và tác động tới batch, streaming, phân vùng, state, cửa sổ thời gian và backpressure.

## 2. Vì sao dữ liệu cần làm phẳng?

Xét hai đơn hàng:

```json
[
  {
    "orderId": "O-101",
    "customerId": "C01",
    "items": [
      {"lineId": "L-1", "sku": "PEN",  "quantity": 2, "unitPrice": "10000"},
      {"lineId": "L-2", "sku": "BOOK", "quantity": 1, "unitPrice": "50000"}
    ]
  },
  {
    "orderId": "O-102",
    "customerId": "C02",
    "items": [
      {"lineId": "L-1", "sku": "BAG", "quantity": 1, "unitPrice": "80000"}
    ]
  }
]
```

Dữ liệu đang có **hai đơn hàng** nhưng **ba dòng sản phẩm**. Nếu câu hỏi là “có bao nhiêu đơn?”, đáp án là **2**; nếu câu hỏi là “có bao nhiêu dòng sản phẩm?”, đáp án là **3**; nếu câu hỏi là “đã bán bao nhiêu sản phẩm?”, đáp án là **4 đơn vị** (`2 + 1 + 1`). Ba con số mô tả các đại lượng khác nhau.

Làm phẳng từ cấp đơn sang cấp dòng sản phẩm:

| orderId | customerId | lineId | sku | quantity | unitPrice |
|---|---|---|---|---:|---:|
| O-101 | C01 | L-1 | PEN | 2 | 10000 |
| O-101 | C01 | L-2 | BOOK | 1 | 50000 |
| O-102 | C02 | L-1 | BAG | 1 | 80000 |

Khi làm phẳng, các thuộc tính cha `orderId` và `customerId` được **sao vào mỗi dòng con** để các bước sau có thể join, đối soát hoặc trả ngược về đơn hàng. `lineId=L-1` xuất hiện trong **hai** đơn khác nhau mà không nhất thiết là trùng: khóa của dòng sản phẩm có thể cần là **`(orderId, lineId)`**.

```mermaid
flowchart LR
    A["Order O-101<br/>items: [PEN, BOOK]"] --> F["flatMap: tách từng item<br/>và mang theo orderId"]
    B["Order O-102<br/>items: [BAG]"] --> F
    F --> P["O-101 / PEN"]
    F --> Q["O-101 / BOOK"]
    F --> R["O-102 / BAG"]
    P --> G["Filter → Join → Group → SUM"]
    Q --> G
    R --> G
```

**Hợp đồng dữ liệu quan trọng nhất** là: *trước làm phẳng một phần tử đại diện cho gì, sau làm phẳng một phần tử đại diện cho gì?* Nếu không ghi rõ, báo cáo dễ dùng `COUNT(*)` để đếm dòng sản phẩm rồi nhầm thành số đơn.

## 3. `map` và `flatMap` khác nhau thế nào?

### 3.1. `map`: mỗi đầu vào tạo một giá trị đầu ra

Về kiểu dữ liệu, `map` biến đổi `Stream<T>` thành `Stream<R>`:

```java
<R> Stream<R> map(Function<? super T, ? extends R> mapper)
```

Ví dụ, giữ nguyên danh sách con nhưng chuyển về chữ hoa:

```java
List<List<String>> nested = List.of(
    List.of("pen", "book"),
    List.of(),
    List.of("bag")
);

List<List<String>> upperGroups = nested.stream()
    .map(group -> group.stream()
        .map(s -> s.toUpperCase(Locale.ROOT))
        .toList())
    .toList();
// [[PEN, BOOK], [], [BAG]]
```

`map` thay **giá trị ở mỗi vị trí**. Kết quả vẫn là **danh sách các danh sách**.

### 3.2. `flatMap`: mỗi đầu vào tạo 0, 1 hoặc nhiều phần tử đầu ra

`flatMap` nhận một hàm tạo ra `Stream<R>` cho từng phần tử nguồn, rồi nối các stream con thành một stream kết quả:

```java
<R> Stream<R> flatMap(
    Function<? super T, ? extends Stream<? extends R>> mapper)
```

```java
List<String> flat = nested.stream()
    .flatMap(List::stream)
    .map(s -> s.toUpperCase(Locale.ROOT))
    .toList();
// [PEN, BOOK, BAG]
```

Dòng `List.of()` rỗng tạo ra **0 phần tử** sau `flatMap`. Hai nhóm còn lại tạo ra 2 và 1 phần tử. Vì `List` có thứ tự và pipeline chạy tuần tự nên thứ tự trong ví dụ được giữ nguyên. Nếu thứ tự có ý nghĩa nghiệp vụ, hãy công bố và bảo đảm điều đó bằng khóa/thứ tự ổn định khi chuyển sang nguồn không có thứ tự hoặc chạy phân tán.

| Phép | Kiểu biến đổi | Ví dụ kết quả | Điều đáng chú ý |
|---|---|---|---|
| `map(List::stream)` | `Stream<List<T>> → Stream<Stream<T>>` | Stream chứa ba stream con | Cấu trúc vẫn lồng |
| `map(List::size)` | `Stream<List<T>> → Stream<Integer>` | `[2,0,1]` | Mỗi nhóm cho một số đếm |
| `flatMap(List::stream)` | `Stream<List<T>> → Stream<T>` | `[PEN,BOOK,BAG]` | Bỏ một cấp collection |
| `flatMap(x -> Stream.of(...))` | `Stream<T> → Stream<R>` | 0..n đầu ra mỗi `x` | Có thể mở rộng hoặc loại phần tử |
| `flatMap(Optional::stream)` | `Stream<Optional<T>> → Stream<T>` | Chỉ còn giá trị có mặt | Phù hợp khi phép tính có thể không tạo kết quả |

### 3.3. `flatMap` không chỉ dùng cho `List<List<T>>`

Một biểu thức `flatMap` có thể chuyển bất kỳ phần tử nào thành một stream con. Ví dụ:

```java
List<String> tokens = List.of("java stream", "data processing")
    .stream()
    .flatMap(line -> Arrays.stream(line.split(" ")))
    .toList();
// [java, stream, data, processing]
```

Đây cũng là làm phẳng: **một chuỗi chứa nhiều từ** trở thành nhiều phần tử. Nếu giá trị của bản ghi cha có metadata cần bảo tồn, không nên chỉ trả token trần như ví dụ; hãy tạo một record như `Token(sourceId, position, value)`.

## 4. Lược đồ, khóa và số dòng khi làm phẳng

Giả sử tập dữ liệu có `N` bản ghi cha. Bản ghi thứ `i` có `kᵢ` bản ghi con được chấp nhận. Khi làm phẳng một cấp, số dòng đầu ra là:

\[
M = \sum_{i=1}^{N} k_i
\]

Vì vậy, **`M` có thể nhỏ hơn, bằng hoặc lớn hơn `N`**. Không được mặc định một bước biến đổi luôn giữ nguyên số dòng như một phép `map` đơn giản.

| Trường hợp | Trước | Sau `flatMap` | Ý nghĩa |
|---|---:|---:|---|
| Một đơn có 3 dòng sản phẩm | 1 đơn | 3 dòng | Phình số dòng có chủ đích |
| Một đơn có 1 dòng | 1 đơn | 1 dòng | Giữ số dòng |
| Đơn có danh sách rỗng | 1 đơn | 0 dòng | Đơn biến mất ở đầu ra cấp item |
| Một đơn có `items=null` | 1 đơn | Chưa xác định | Phải chọn chính sách lỗi/thiếu |
| Có `N` đơn, mỗi đơn trung bình `k` item | `N` | Xấp xỉ `N × k` | Cần ước lượng tài nguyên và tải |

### Trường hợp danh sách rỗng và `null`

Một collection **rỗng hợp lệ** và một collection **không được cung cấp** thường không đồng nghĩa:

- `items=[]`: nguồn tuyên bố đơn có **0 dòng sản phẩm**; có thể hợp lệ trong một hệ thống nháp.
- `items=null` hoặc thiếu `items`: có thể là dữ liệu lỗi, nguồn chưa tải xong hoặc schema thay đổi.
- `items` chứa một phần tử `null`: bản ghi con có lỗi, cần chính sách riêng.

Cách viết `Optional.ofNullable(order.items()).orElse(List.of()).stream()` **ép cả `null` về rỗng**; chỉ dùng khi hợp đồng cho phép. Trong báo cáo doanh thu, việc âm thầm chuyển `null` thành rỗng có thể làm mất tiền mà không có cảnh báo. Nếu `items` là bắt buộc, hãy **kiểm tra và cách ly bản ghi sai** trước khi `flatMap`.

### Tránh nhầm khóa sau khi nhân bản thuộc tính cha

Ví dụ sau làm phẳng có hai dòng `(O-101,L-1)` và `(O-101,L-2)`. Khi cần khử trùng:

- Dùng `orderId` một mình sẽ làm mất một dòng sản phẩm hợp lệ.
- Dùng `lineId` một mình có thể gộp nhầm các dòng ở những đơn khác nhau.
- Dùng `(orderId, lineId)` phù hợp nếu `lineId` chỉ duy nhất **trong mỗi đơn**.
- Với sự kiện gửi lại, còn cần `eventId` hoặc `(orderId, version)` để biết đây là bản sao hay bản cập nhật.

Khi input có các bản sửa hoặc hoàn tiền, không thể chỉ `distinct()` toàn bộ dữ liệu sau `flatMap`; cần chính sách phiên bản và bù trừ theo nghiệp vụ.

## 5. Thiết kế pipeline: đơn hàng có nhiều dòng sản phẩm

Đầu vào chứa đơn hàng và danh sách các dòng; bảng khách hàng cho biết khu vực. Mục tiêu: **tổng doanh thu theo ngày và khu vực**, trong đó giá trị một dòng là:

\[
\text{lineAmount} = \text{quantity} \times \text{unitPrice}
\]

Trong ví dụ, giá là VND nguyên đơn vị và không áp dụng thuế, phí vận chuyển hay giảm giá. Trong hệ thống thực tế, cách phân bổ giảm giá cấp đơn xuống dòng sản phẩm phải được định nghĩa trước để tổng không bị sai.

Các bước logic:

```mermaid
flowchart LR
    I["List<Order>"] --> F["Lọc PAID"]
    F --> L["flatMap items<br/>giữ metadata đơn"]
    L --> V{"Validate từng item"}
    V -->|Lỗi| E["Dòng lỗi có mã"]
    V -->|Hợp lệ| J["Join region"]
    J -->|Thiếu tham chiếu| U["Dòng chưa khớp"]
    J -->|Khớp| G["groupBy(day, region)"]
    G --> S["SUM tiền<br/>COUNT dòng<br/>SUM số lượng"]
```

**Chính sách lỗi của ví dụ:** một dòng sản phẩm sai được cách ly riêng; các dòng hợp lệ khác trong cùng đơn vẫn có thể được tính. Đây là lựa chọn để minh họa `flatMap` và theo dõi số dòng. Trong hệ thống tài chính bắt buộc **đơn phải hoàn toàn hợp lệ mới được ghi nhận doanh thu**, cần thay đổi chính sách thành **loại/cách ly toàn bộ đơn** nếu bất kỳ dòng nào sai. Không nên sử dụng chính sách chấp nhận một phần mà không có sự đồng ý của nghiệp vụ.

**Chính sách join:** dùng inner join với khách hàng theo `customerId`; dòng hợp lệ không tìm được khu vực được đếm và theo dõi riêng. `Map` tham chiếu bảo đảm một `customerId` có tối đa một khu vực trong ví dụ.

## 6. Java 17: làm phẳng, kiểm tra, join và tổng hợp

Ví dụ dưới đây chạy độc lập trên **Java 17+**. `RawOrder` chứa `List<RawLine>`; `flatMap` biến từng dòng con thành một `ParseResult` kèm ID của đơn cha. Các hàm xử lý không tự ghi database hoặc gọi mạng.

```java
import java.math.BigDecimal;
import java.time.LocalDate;
import java.time.format.DateTimeParseException;
import java.util.*;
import java.util.stream.Collectors;

public class FlattenOrderDemo {
    record RawLine(String lineId, String sku, int quantity,
                   String unitPriceText) {}
    record RawOrder(String orderId, String customerId, String status,
                    String dayText, List<RawLine> lines) {}

    record CleanLine(String orderId, String customerId, LocalDate day,
                     String lineId, String sku, int quantity,
                     BigDecimal lineAmount) {}
    record EnrichedLine(LocalDate day, String region,
                        String orderId, String lineId,
                        int quantity, BigDecimal lineAmount) {}
    record GroupKey(LocalDate day, String region) {}
    record Totals(long lineCount, long quantity, BigDecimal revenue) {}

    sealed interface ParseResult permits Accepted, Rejected {}
    record Accepted(CleanLine line) implements ParseResult {}
    record Rejected(String orderId, String lineId, String reason)
        implements ParseResult {}

    static String normalize(String value) {
        return value == null ? null :
            value.strip().toUpperCase(Locale.ROOT);
    }

    static ParseResult parseLine(RawOrder order, RawLine line) {
        String orderId = normalize(order.orderId());
        String customerId = normalize(order.customerId());
        String lineId = line == null ? null : normalize(line.lineId());

        if (orderId == null || orderId.isBlank())
            return new Rejected("?", lineId, "MISSING_ORDER_ID");
        if (customerId == null || customerId.isBlank())
            return new Rejected(orderId, lineId, "MISSING_CUSTOMER_ID");
        if (line == null)
            return new Rejected(orderId, "?", "NULL_LINE");
        if (lineId == null || lineId.isBlank())
            return new Rejected(orderId, "?", "MISSING_LINE_ID");

        String sku = normalize(line.sku());
        if (sku == null || sku.isBlank())
            return new Rejected(orderId, lineId, "MISSING_SKU");
        if (line.quantity() <= 0)
            return new Rejected(orderId, lineId, "INVALID_QUANTITY");
        if (line.unitPriceText() == null)
            return new Rejected(orderId, lineId, "MISSING_UNIT_PRICE");

        String priceText = line.unitPriceText().strip();
        if (!priceText.matches("[0-9]+"))
            return new Rejected(orderId, lineId, "INVALID_UNIT_PRICE");
        BigDecimal unitPrice = new BigDecimal(priceText);
        if (unitPrice.signum() <= 0)
            return new Rejected(orderId, lineId, "INVALID_UNIT_PRICE");

        try {
            LocalDate day = LocalDate.parse(order.dayText().strip());
            BigDecimal lineAmount = unitPrice.multiply(
                BigDecimal.valueOf(line.quantity()));
            return new Accepted(new CleanLine(
                orderId, customerId, day, lineId, sku,
                line.quantity(), lineAmount));
        } catch (DateTimeParseException | NullPointerException ex) {
            return new Rejected(orderId, lineId, "INVALID_DAY");
        }
    }

    public static void main(String[] args) {
        List<RawOrder> source = List.of(
            new RawOrder("O-101", "C01", " PAID ", "2026-11-01", List.of(
                new RawLine("L-1", "PEN", 2, "10000"),
                new RawLine("L-2", "BOOK", 1, "50000")
            )),
            new RawOrder("O-102", "C02", "PAID", "2026-11-01", List.of(
                new RawLine("L-1", "BAG", 1, "80000"),
                new RawLine("L-2", "PEN", 3, "10000")
            )),
            new RawOrder("O-103", "C01", "CANCELLED",
                         "2026-11-01", List.of(
                new RawLine("L-1", "BOOK", 1, "200000")
            )),
            new RawOrder("O-104", "C99", "PAID", "2026-11-01", List.of(
                new RawLine("L-1", "PEN", 2, "10000")
            )),
            new RawOrder("O-105", "C02", "PAID",
                         "2026-11-01", List.of()),
            new RawOrder("O-106", "C02", "PAID", "2026-11-01", List.of(
                new RawLine("L-1", "MYSTERY", 1, "abc")
            ))
        );

        Map<String, String> regionByCustomer =
            Map.of("C01", "Bắc", "C02", "Nam");

        // Mỗi RawOrder còn có nhiều RawLine. Chỉ duyệt các đơn PAID.
        List<RawOrder> paid = source.stream()
            .filter(o -> "PAID".equals(normalize(o.status())))
            .toList();

        // flatMap: 1 đơn -> 0..n kết quả, kèm metadata của đơn cha.
        // Hợp đồng của ví dụ yêu cầu lines != null.
        List<ParseResult> parsed = paid.stream()
            .flatMap(order -> order.lines().stream()
                .map(line -> parseLine(order, line)))
            .toList();

        List<Rejected> rejected = parsed.stream()
            .filter(result -> result instanceof Rejected)
            .map(result -> (Rejected) result)
            .toList();

        List<CleanLine> clean = parsed.stream()
            .filter(result -> result instanceof Accepted)
            .map(result -> ((Accepted) result).line())
            .toList();

        // Tra bảng tham chiếu: mỗi dòng có thể tạo 0 hoặc 1 EnrichedLine.
        List<String> unmatched = clean.stream()
            .filter(line -> !regionByCustomer.containsKey(line.customerId()))
            .map(line -> line.orderId() + "/" + line.lineId())
            .toList();

        List<EnrichedLine> joined = clean.stream()
            .flatMap(line -> Optional.ofNullable(
                    regionByCustomer.get(line.customerId()))
                .map(region -> new EnrichedLine(
                    line.day(), region, line.orderId(), line.lineId(),
                    line.quantity(), line.lineAmount()))
                .stream())
            .toList();

        Map<GroupKey, Totals> report = joined.stream().collect(
            Collectors.groupingBy(
                line -> new GroupKey(line.day(), line.region()),
                Collectors.reducing(
                    new Totals(0L, 0L, BigDecimal.ZERO),
                    line -> new Totals(
                        1L, line.quantity(), line.lineAmount()),
                    (a, b) -> new Totals(
                        a.lineCount() + b.lineCount(),
                        a.quantity() + b.quantity(),
                        a.revenue().add(b.revenue()))
                )
            )
        );

        System.out.printf(
            "orders=%d paid=%d flatLines=%d clean=%d invalid=%d joined=%d unmatched=%d groups=%d%n",
            source.size(), paid.size(), parsed.size(), clean.size(),
            rejected.size(), joined.size(), unmatched.size(), report.size());

        report.entrySet().stream()
            .sorted(Comparator
                .comparing((Map.Entry<GroupKey, Totals> e) ->
                    e.getKey().day())
                .thenComparing(e -> e.getKey().region()))
            .forEach(entry -> System.out.printf(
                "%s | %s | lines=%d | qty=%d | revenue=%s%n",
                entry.getKey().day(), entry.getKey().region(),
                entry.getValue().lineCount(),
                entry.getValue().quantity(),
                entry.getValue().revenue().toPlainString()));

        rejected.forEach(error -> System.out.printf(
            "REJECT %s/%s %s%n",
            error.orderId(), error.lineId(), error.reason()));
        unmatched.forEach(id ->
            System.out.println("UNMATCHED " + id));
    }
}
```

Kết quả dự kiến:

```text
orders=6 paid=5 flatLines=6 clean=5 invalid=1 joined=4 unmatched=1 groups=2
2026-11-01 | Bắc | lines=2 | qty=3 | revenue=70000
2026-11-01 | Nam | lines=2 | qty=4 | revenue=110000
REJECT O-106/L-1 INVALID_UNIT_PRICE
UNMATCHED O-104/L-1
```

### Phân tích số liệu từng chặng

| Chặng | Số lượng | Diễn giải |
|---|---:|---|
| Đơn đầu vào | 6 | Sáu `RawOrder` |
| Đơn `PAID` | 5 | Bỏ `O-103` có `status=CANCELLED` |
| Dòng con sau `flatMap` | 6 | `O-101`: 2; `O-102`: 2; `O-104`: 1; `O-105`: 0; `O-106`: 1 |
| Dòng hợp lệ | 5 | Một dòng của `O-106` sai giá |
| Dòng sau join | 4 | Dòng `O-104` thiếu tham chiếu `C99` |
| Nhóm đầu ra | 2 | Một nhóm Bắc, một nhóm Nam |

Các bất biến cần kiểm tra:

```text
flatLines = validLines + invalidLines
          = 5 + 1 = 6

validLines = joinedLines + unmatchedLines
           = 4 + 1 = 5

SUM(report.lineCount) = joinedLines = 4
SUM(report.quantity) = 3 + 4 = 7
SUM(report.revenue) = 70000 + 110000 = 180000 VND

SUM(valid paid lineAmount) = 200000 VND
200000 - 180000 = 20000 VND  (O-104 chưa khớp khách hàng)
```

**Không suy ra `orderCount=4` từ `lineCount=4`.** Báo cáo hiện đếm **dòng sản phẩm**, còn số đơn thực sự có dòng được tính là **2** (`O-101` và `O-102`). Nếu muốn thêm `orderCount` vào mỗi nhóm, phải tính **số `orderId` phân biệt trong nhóm**, đồng thời kiểm tra nguyên tắc một đơn có thể thuộc một hay nhiều nhóm. Cũng không dùng số lượng dòng để suy ra **tổng số đơn `PAID`**, vì có đơn `O-105` có danh sách rỗng.

## 7. Giữ ngữ cảnh cha và phân biệt nhiều kiểu làm phẳng

### 7.1. Dùng `flatMap` trực tiếp với record lồng nhau

Cách viết phổ biến:

```java
record Customer(String id, List<String> emails) {}
record EmailOwner(String customerId, String email) {}

List<EmailOwner> owners = customers.stream()
    .flatMap(customer -> customer.emails().stream()
        .map(email -> new EmailOwner(customer.id(), email)))
    .toList();
```

Hàm lambda bên trong vẫn nhìn thấy `customer`, nên mỗi dòng kết quả giữ được `customerId`. Nếu chỉ dùng:

```java
customers.stream()
    .flatMap(customer -> customer.emails().stream())
```

thì kết quả chỉ còn email, làm mất thông tin chủ sở hữu.

### 7.2. `flatMap(Optional::stream)` cho kết quả có thể thiếu

Ví dụ một phép chuẩn hóa trả `Optional<CleanItem>`:

```java
List<CleanItem> clean = rawItems.stream()
    .map(this::validateAndNormalize)
    .flatMap(Optional::stream)
    .toList();
```

Cách này gọn, nhưng khi dữ liệu bị loại, **lý do có thể mất**. Nếu cần kiểm chứng, hãy trả kết quả phân loại như `Accepted`/`Rejected` rồi thống kê các nhánh, như ví dụ chính.

### 7.3. Làm phẳng nhiều cấp

Giả sử dữ liệu có thứ bậc `Customer → Orders → Lines`:

```java
record Customer(String id, List<Order> orders) {}
record Order(String id, List<Line> lines) {}
record Line(String sku, int quantity) {}
record CustomerLine(String customerId, String orderId,
                    String sku, int quantity) {}

List<CustomerLine> result = customers.stream()
    .flatMap(customer -> customer.orders().stream()
        .flatMap(order -> order.lines().stream()
            .map(line -> new CustomerLine(
                customer.id(), order.id(),
                line.sku(), line.quantity()))))
    .toList();
```

Mỗi `flatMap` ở đây bỏ **một cấp lồng**. Nếu một `customer` có nhiều `orders` và mỗi `order` có nhiều `lines`, số dòng đầu ra bằng tổng số dòng sản phẩm thuộc tất cả đơn của tất cả khách, không phải tích đơn giản của hai số đếm trung bình nếu các đơn có số dòng khác nhau.

### 7.4. Làm phẳng cây hoặc JSON đệ quy

Với JSON lồng nhiều tầng có độ sâu không cố định, `flatMap` một lần chỉ bỏ **một tầng**; muốn duyệt cây cần định nghĩa rõ:

- Điều kiện dừng ở nút lá.
- Cách nhận diện kiểu nút (object, array, primitive).
- Đường dẫn gốc như `orders[0].items[1].sku` để truy nguyên.
- Chiến lược xử lý cây quá sâu, vòng tham chiếu trong cấu trúc đối tượng, khóa trùng và giới hạn tài nguyên.

Với cây lớn, đệ quy sâu có thể làm tràn stack; cần xem xét duyệt bằng stack/queue tường minh. Khi chuyển JSON có array thành bảng, phải công bố liệu có giữ thứ tự phần tử hay chỉ giữ tập giá trị.

## 8. Phân biệt làm phẳng với `join` và `groupingBy`

Cả ba phép đều có thể thay đổi hình dạng dữ liệu, nhưng mục đích khác nhau:

| Phép | Biến đổi | Ví dụ |
|---|---|---|
| **`map`** | 1 → 1 | Chuyển chuỗi đơn giá thành `BigDecimal` |
| **`flatMap`** | 1 → 0..n | Một đơn thành nhiều dòng sản phẩm |
| **`filter`** | 1 → 0 hoặc 1 | Giữ dòng có số lượng dương |
| **`join`** | Kết hợp hai tập theo khóa, có thể 0..n kết quả/khóa | Bổ sung khu vực theo khách hàng |
| **`groupingBy`/aggregate** | Nhiều bản ghi → một tổng hợp theo nhóm | Cộng doanh thu theo `(day, region)` |

`flatMap` **không tự join** với một bảng khác. Khi `flatMap` được dùng để triển khai join thủ công, phải bảo đảm hợp đồng khóa và cardinality. Ví dụ `customerRegions.get(customerId)` chỉ trả một khu vực; nếu dữ liệu tham chiếu có nhiều khu vực trên cùng khóa, join có thể nhân dòng và doanh thu bị cộng nhiều lần. Đây là lỗi mô hình hóa, không phải lỗi của `flatMap`.

Thứ tự các phép cũng có ý nghĩa:

- **Lọc đơn `PAID` trước `flatMap`:** không sinh những dòng sản phẩm của đơn không thanh toán; giảm khối lượng trung gian.
- **Lọc theo `sku` sau `flatMap`:** lúc đó mỗi phần tử đã là một dòng sản phẩm có `sku`; nếu lọc theo đơn bằng `anyMatch` thì có thể giữ cả các item không thỏa.
- **Tổng hợp sau làm phẳng:** tính `SUM(quantity × unitPrice)` ở cấp dòng; nếu vừa dùng tổng tiền đơn hàng vừa cộng tiếp tiền dòng con sẽ đếm trùng.

Khi muốn giữ các đơn không có dòng sản phẩm trong báo cáo ở **cấp đơn**, không nên dùng `flatMap` trực tiếp mà mất các đơn đó. Có thể tính thống kê cấp đơn riêng, hoặc dùng mô hình tương đương **left outer unnest** nếu hệ thống hỗ trợ, với trường con có thể `null`. Không tự tạo dòng giả có số tiền 0 trừ khi hợp đồng nghiệp vụ cho phép.

## 9. Hiệu năng và bộ nhớ của `flatMap`

Làm phẳng có thể tạo **nhiều phần tử hơn đầu vào**, vì vậy cần theo dõi **fan-out**: số dòng con trên mỗi dòng cha.

Ví dụ 1 triệu đơn, trung bình 8 dòng sản phẩm mỗi đơn: đầu ra có khoảng **8 triệu dòng sản phẩm**. Đây là ước lượng quy mô, chưa tính trường hợp đơn có hàng nghìn dòng hoặc phân bố lệch.

Trong Java:

- `list.stream().flatMap(...).collect(...)` có thể xử lý phần tử theo pipeline mà không nhất thiết tạo sẵn một `List` chứa toàn bộ kết quả.
- Nếu gọi `toList()` trên kết quả đã làm phẳng, bộ nhớ của danh sách kết quả và các đối tượng mới thường tăng theo **số dòng sau làm phẳng**.
- `groupingBy` giữ trạng thái theo **số nhóm**, có thể lớn khi khóa quá chi tiết.
- Một bước `sorted` thường cần giữ dữ liệu đáng kể; `distinct` có thể cần lưu tập khóa đã thấy.
- Việc tạo nhiều record mới có overhead cấp phát/GC. Tránh thao tác I/O một lần trên mỗi item nếu có thể batch hoặc pushdown.
- `parallelStream()` có thể xử lý các nhóm song song trong một JVM, nhưng không tự tạo cơ chế phân tán hay checkpoint. Không mutate `ArrayList`/`HashMap` dùng chung từ lambda nếu muốn kết quả đúng trong môi trường song song.

Muốn hạn chế bộ nhớ, có thể đọc từng order từ database/file, chuyển dòng con và **cập nhật tổng theo khóa** ngay trong một bộ tích lũy. Nhưng phải quản lý rõ nơi lưu trạng thái, chính sách lỗi và khả năng khôi phục. Với dữ liệu rất lớn, việc làm phẳng sớm có thể tăng lưu lượng I/O/mạng; cần cân nhắc lọc theo cha, chọn trường cần thiết và chỉ làm phẳng ở nơi hợp lý.

## 10. Batch, streaming và phân tán: cùng phép làm phẳng, thêm trách nhiệm

### 10.1. Batch: một snapshot hữu hạn

Trong batch, có thể đọc tập file/đơn hàng của một ngày, kiểm tra cấu trúc, làm phẳng, join và tổng hợp thành báo cáo. Để chạy lại cho cùng kết quả cần cố định:

- Phiên bản/snapshot dữ liệu nguồn và bảng tham chiếu.
- Hợp đồng về collection rỗng/`null` và bản ghi sai.
- Khóa dòng con, version của đơn và quy tắc chống trùng.
- Quy tắc ghi đầu ra (ví dụ `UPSERT` theo `(day, region, snapshotId)`).

Khi lỗi xảy ra sau khi đã ghi một phần kết quả, việc chạy lại từ đầu có thể ghi trùng nếu sink không hỗ trợ idempotency hoặc không ghi đè đúng phiên bản.

### 10.2. Streaming: một sự kiện có thể sinh nhiều sự kiện con

Giả sử nguồn gửi `OrderPaid` chứa danh sách item. Khi làm phẳng, **một thông điệp nguồn có thể tạo nhiều thông điệp con**. Cần quyết định:

1. Giữ `eventId` cha và gắn thêm `lineId` hoặc vị trí phần tử để có khóa con ổn định.
2. Event time của dòng con lấy từ timestamp của đơn hay trường của chính dòng, và gắn vào cửa sổ nào.
3. Nếu một thông điệp nguồn bị phát lại, các dòng con phải được nhận diện để không cộng trùng.
4. Nếu một đơn được cập nhật, hoàn tiền hoặc thay thế danh sách dòng, có cần phát **retraction/tombstone** cho dòng cũ hay không.
5. Cách xử lý một dòng lỗi: cách ly riêng hay không xử lý toàn bộ sự kiện cha.

Ví dụ một `OrderPaid` lúc `09:59` đến sau `10:05`: các dòng con vẫn có thể thuộc cửa sổ event time `[09:55,10:00)`. **Watermark** và chính sách dữ liệu đến muộn quyết định có cập nhật kết quả đã công bố hay không.

State tổng hợp và state chống trùng cần được khôi phục nhất quán với tiến độ đọc; `flatMap` chỉ mô tả phép mở rộng, **không tự cung cấp replay, checkpoint hoặc exactly-once**.

### 10.3. Xử lý phân tán và fan-out

Trong hệ thống phân tán, một partition có các đơn hàng chứa hàng nghìn dòng có thể sinh lượng dữ liệu lớn hơn hẳn các partition khác, gây **skew** và chậm toàn job. Để aggregate theo `(day, region)`, các bản ghi cùng nhóm thường phải được gửi đến nơi tổng hợp hoặc kết hợp qua các bước partial aggregation.

- **Partition by orderId** thuận lợi để xử lý dòng con của một đơn và chống trùng cấp đơn.
- **Partition by (day, region)** thuận lợi để tổng hợp doanh thu theo khóa kết quả.
- Chuyển giữa các kiểu phân vùng có thể cần **shuffle** qua mạng.
- Nếu lưu state theo khóa/con, cần theo dõi kích thước state, TTL và áp lực lưu trữ.
- Khi tốc độ nguồn vượt tốc độ xử lý, cơ chế **backpressure/flow control** và giới hạn fan-out rất quan trọng.

Một pipeline có logic `flatMap` thuần túy dễ chạy lặp lại trên dữ liệu cố định, nhưng tính đúng toàn hệ thống còn phụ thuộc source offset, xử lý lỗi từng partition, snapshot, state và sink.

## 11. Kiểm chứng và quan sát kết quả

Bộ chỉ số nên tách **số bản ghi cha**, **số bản ghi con**, **lỗi**, **dòng đã join** và **kết quả tổng hợp**.

| Chỉ số | Ý nghĩa | Trong ví dụ |
|---|---|---:|
| `input_order_count` | Số đơn ở nguồn | 6 |
| `paid_order_count` | Số đơn đạt điều kiện nghiệp vụ | 5 |
| `flat_line_count` | Tổng số dòng con được đưa vào validate | 6 |
| `invalid_line_count` | Dòng con lỗi, cần cách ly | 1 |
| `valid_line_count` | Dòng con hợp lệ | 5 |
| `unmatched_line_count` | Dòng hợp lệ thiếu tham chiếu | 1 |
| `included_line_count` | Dòng vào tổng hợp | 4 |
| `report_group_count` | Số nhóm đầu ra | 2 |
| `report_quantity` | Tổng số đơn vị sản phẩm | 7 |
| `report_revenue` | Doanh thu của các dòng được tính | 180000 VND |

Nên thêm **tỷ lệ fan-out** (`flat_line_count / paid_order_count`), phân phối số item/đơn, max items/đơn, độ trễ xử lý, lỗi parse theo nguồn, số khóa join thiếu và số lần retry. Nếu luồng streaming, theo dõi thêm consumer lag, watermark lag và state size.

Các kiểm thử hữu ích:

1. Một danh sách lồng có các nhóm `[a,b]`, `[]`, `[c]` phải làm phẳng ra `[a,b,c]` theo thứ tự trong ví dụ tuần tự.
2. Đơn có `items=[]` phải không phát dòng con; nhưng vẫn được đếm trong thống kê cấp đơn.
3. Đơn có `items=null` phải bị từ chối theo hợp đồng hiện tại, không âm thầm biến thành 0 dòng.
4. Dòng cùng `lineId` nhưng ở **hai đơn khác nhau** phải được xem xét như hai khóa tổng hợp khác nhau `(orderId,lineId)`.
5. Bản ghi con sai giá cần có mã lỗi và không được âm thầm tính là 0 tiền.
6. Sau join, số dòng và tổng tiền trước/sau phải đối soát với các dòng không khớp.
7. Hai thứ tự duyệt khác nhau cần cho cùng **tổng theo nhóm** khi các phép cộng và chính sách chọn bản ghi không phụ thuộc thứ tự.
8. Phát lại một sự kiện cha trong streaming phải không làm đếm trùng các dòng con nếu hợp đồng yêu cầu chống trùng.
9. Với đơn thay đổi danh sách item, cần xác định kết quả sửa/thu hồi của các dòng cũ và mới.

## 12. Sai lầm phổ biến

- **Nhầm `map` với `flatMap`:** sau `map(Order::items)` vẫn là `Stream<List<Item>>`.
- **Đếm dòng thành đếm đơn:** `COUNT` sau làm phẳng thường đếm item/line, không đếm order.
- **Không giữ khóa cha:** mất `orderId` khiến không thể đối soát hoặc xử lý trùng theo đơn.
- **Đánh đồng rỗng với `null`:** dữ liệu thiếu bị bỏ đi âm thầm.
- **Chọn khóa trùng sai:** `lineId` có thể chỉ duy nhất trong một đơn.
- **Chấp nhận một phần mà không có hợp đồng:** loại một dòng tiền sai nhưng vẫn công bố doanh thu đơn như thể đầy đủ.
- **Join một-nhiều ngoài dự kiến:** nhân dòng và nhân doanh thu khi bảng tham chiếu có khóa trùng.
- **Làm phẳng quá sớm:** tăng số bản ghi phải truyền trước khi lọc các đơn không cần dùng.
- **Bỏ qua fan-out/skew:** vài đơn lớn gây áp lực bộ nhớ, mạng và state.
- **Quên xử lý cập nhật/hủy:** chỉ append thêm dòng con mới sẽ cộng trùng doanh thu cũ.

## 13. Bài tập thực hành

1. Cho `List<List<Integer>>` gồm `[1,2]`, `[]` và `[3,4]`. Hãy viết cả `map` và `flatMap`, nêu chính xác kiểu và số phần tử đầu ra.
2. Thêm một đơn `PAID` có ba dòng sản phẩm vào ví dụ. Hãy tính lại `flat_line_count` và `SUM(report.revenue)` trước khi chạy chương trình.
3. Hãy sửa pipeline để **toàn bộ đơn bị cách ly** nếu một `RawLine` sai giá; so sánh doanh thu mới với chính sách chấp nhận từng dòng.
4. Thiết kế cấu trúc `Customer → Orders → Items` và dùng hai cấp `flatMap` để tạo `CustomerItem(customerId, orderId, sku, quantity)`.
5. Nếu mỗi `eventId` chứa 10 dòng con và cùng message bị phát lại, hãy đề xuất khóa con dùng để chống trùng và giải thích ảnh hưởng khi chỉ sử dụng `lineId`.
6. Giả sử một đơn có 100.000 item, còn hầu hết đơn chỉ có 2 item. Cần theo dõi metric nào và nên chọn cách chia việc hay giới hạn fan-out ra sao?
7. Viết thêm chỉ số `orderCount` phân biệt theo `(day, region)` và kiểm tra nó có bằng `lineCount` hay không.
8. Nếu phải xử lý dữ liệu đến muộn theo event time, bạn sẽ truyền `occurredAt` từ đơn sang dòng con như thế nào để cửa sổ năm phút vẫn đúng?

**Ghi nhớ:** Làm phẳng bằng `flatMap` biến một phần tử chứa collection thành **0, 1 hoặc nhiều phần tử con**. Hãy xác định đơn vị bản ghi, giữ metadata cha, quy định rỗng/thiếu/trùng, đối soát số dòng và giá trị sau mỗi bước. Trong DATA_PROCESSING, phép làm phẳng thường đứng giữa **lọc/chuẩn hóa** và **join/gom nhóm/tổng hợp**; khi triển khai batch, streaming hoặc phân tán, cần bổ sung chính sách về fan-out, state, thời gian sự kiện, backpressure, lỗi và chạy lại.
