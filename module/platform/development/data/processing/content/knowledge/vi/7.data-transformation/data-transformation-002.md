# Tách một bản ghi thành nhiều phần tử

Trong pipeline **DATA_PROCESSING**, dữ liệu đầu vào không phải lúc nào cũng có dạng “mỗi bản ghi tương ứng với đúng một phần tử đầu ra”. Một đơn hàng chứa nhiều dòng sản phẩm; một bài viết có nhiều thẻ; một thông điệp chứa nhiều phép đo; một file chứa nhiều giao dịch. Khi cần xử lý độc lập từng dòng sản phẩm, thẻ hoặc phép đo, pipeline phải **tách một bản ghi thành nhiều phần tử**.

Trong chương **Biến đổi dữ liệu**, thao tác này thường được gọi là **expand**, **explode**, **unnest** hoặc **one-to-many transformation**; với Java Stream API, công cụ quen thuộc nhất là **`flatMap`**. Việc tách dữ liệu nằm giữa các bước đọc, chuẩn hóa, lọc, join, gom nhóm và tổng hợp. Nó đặc biệt quan trọng khi hệ thống chạy batch, streaming hoặc phân tán vì số phần tử tăng thêm ảnh hưởng trực tiếp tới tính đúng đắn, định danh, trạng thái, cửa sổ thời gian và tài nguyên.

## 1. Bản chất của phép biến đổi một thành nhiều

Giả sử nguồn cung cấp ba đơn hàng:

```json
[
  {
    "orderId": "O-101",
    "items": [
      {"sku": "PEN", "quantity": 2, "unitPrice": 100},
      {"sku": "BOOK", "quantity": 1, "unitPrice": 50}
    ]
  },
  {
    "orderId": "O-102",
    "items": []
  },
  {
    "orderId": "O-103",
    "items": [
      {"sku": "PEN", "quantity": 1, "unitPrice": 100}
    ]
  }
]
```

Đầu ra cần đưa về một phần tử cho mỗi **dòng sản phẩm**:

| orderId | lineIndex | sku | quantity | unitPrice | lineAmount |
|---|---:|---|---:|---:|---:|
| O-101 | 0 | PEN | 2 | 100 | 200 |
| O-101 | 1 | BOOK | 1 | 50 | 50 |
| O-103 | 0 | PEN | 1 | 100 | 100 |

Đơn `O-102` có danh sách `items=[]` nên tạo **0 dòng**. Tổng ba đơn đầu vào tạo ra ba dòng đầu ra, nhưng kết quả không giữ nguyên số đơn hay số dòng của mỗi đơn.

Đây là ánh xạ **một bản ghi sang 0..N phần tử**:

```text
Order O-101 ----+--> (O-101, PEN,  2, 100)
                +--> (O-101, BOOK, 1,  50)

Order O-102 --------> (không tạo phần tử)

Order O-103 --------> (O-103, PEN,  1, 100)
```

Ký hiệu:

- Gọi `N` là số bản ghi đầu vào.
- Gọi `k(i)` là số phần tử con hợp lệ được tạo từ bản ghi thứ `i`.
- Khi không có quy tắc lọc hoặc sinh thêm, số phần tử đầu ra là **`M = Σ k(i)`**.

Ví dụ: `k(O-101)=2`, `k(O-102)=0`, `k(O-103)=1` nên `M=3`.

Không được suy ra rằng “3 bản ghi đầu vào” luôn tạo “3 bản ghi đầu ra”; nếu 100.000 bản ghi có trung bình 20 phần tử con, pipeline sẽ tạo khoảng **2.000.000 phần tử**. Mức tăng này còn ảnh hưởng tới bộ nhớ, network shuffle, tốc độ ghi và chi phí xử lý.

### Đâu là “một phần tử” sau khi tách?

Đơn vị nghiệp vụ phải được định nghĩa trước khi triển khai:

| Đầu vào | Đơn vị đầu ra có thể chọn | Câu hỏi nghiệp vụ |
|---|---|---|
| Đơn hàng chứa nhiều dòng hàng | Một dòng hàng | Doanh thu theo SKU là bao nhiêu? |
| Bài viết có nhiều thẻ | Một cặp bài viết–thẻ | Mỗi thẻ được gắn cho bao nhiêu bài? |
| Lô cảm biến chứa nhiều mẫu | Một mẫu đo | Nhiệt độ tại từng thời điểm thế nào? |
| Sự kiện có danh sách người nhận | Một cặp sự kiện–người nhận | Người nhận nào cần xử lý? |
| Cấu trúc JSON có nhiều cấp mảng | Một phần tử lá và đường dẫn gốc | Tổng hợp theo loại phần tử nào? |

Tách quá sớm hoặc tách sai mức có thể làm **nhân bản dữ liệu cha** và gây sai tổng hợp. Ví dụ, nếu sao chép `orderTotal=250` của `O-101` xuống cả hai dòng hàng rồi cộng theo dòng, tổng từ đơn này sẽ thành `500`. Muốn tổng hợp doanh thu theo SKU, hãy tính `quantity × unitPrice` ở từng dòng, hoặc dùng quy tắc phân bổ có định nghĩa rõ.

## 2. Phân biệt `map` và `flatMap` trong Java Stream API

`map` biến **mỗi phần tử thành một giá trị**, kể cả giá trị đó là một danh sách. `flatMap` biến **mỗi phần tử thành một stream**, sau đó nối các stream con thành một stream đầu ra duy nhất.

```java
import java.util.List;
import java.util.stream.Stream;

record Order(String id, List<String> skus) {}

List<Order> orders = List.of(
    new Order("O-101", List.of("PEN", "BOOK")),
    new Order("O-102", List.of()),
    new Order("O-103", List.of("PEN"))
);

// Giữ cấu trúc lồng nhau:
Stream<List<String>> nested =
    orders.stream().map(Order::skus);

// Trải phẳng thành từng SKU:
Stream<String> flattened =
    orders.stream().flatMap(order -> order.skus().stream());
```

Hình dạng dữ liệu:

```text
map:
[["PEN", "BOOK"], [], ["PEN"]]
   |         |       |
   v         v       v
Stream<List<String>>  // 3 danh sách

flatMap:
["PEN", "BOOK", "PEN"]
   |
   v
Stream<String>        // 3 phần tử con
```

Kiểu của `flatMap` trong Stream API về bản chất là một hàm `T → Stream<R>`, nối tất cả stream con thành `Stream<R>`. Nếu không có con, trả `Stream.empty()`. **Không nên dùng `null` để ngầm diễn đạt “không có con”** trong hợp đồng dữ liệu; hãy dùng tập rỗng hoặc xử lý trạng thái thiếu dữ liệu tường minh.

Nếu chỉ cần biến một bản ghi thành đúng một bản ghi, `map` phù hợp hơn. Nếu cần từ một sang 0 hoặc 1, `Optional.stream()` cũng hữu ích. Nếu cần từ một sang nhiều, `flatMap` là cách diễn đạt trực tiếp.

## 3. Ví dụ hoàn chỉnh với Java 17: đơn hàng thành dòng hàng

Yêu cầu nghiệp vụ:

1. Nhận các đơn hàng chứa danh sách dòng sản phẩm.
2. Mỗi dòng đầu ra giữ `orderId`, `occurredAt`, vị trí dòng và SKU để truy nguồn.
3. Tính tiền dòng bằng `quantity × unitPrice`.
4. Đơn rỗng không tạo dòng; các trường bắt buộc bị thiếu cần được phát hiện thay vì âm thầm bỏ qua.
5. Gom nhóm theo SKU để tính doanh thu.

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.TreeMap;
import java.util.stream.Collectors;
import java.util.stream.IntStream;
import java.util.stream.Stream;

public final class OrderLineExpansion {

    record Line(String sku, int quantity, BigDecimal unitPrice) {
        Line {
            Objects.requireNonNull(sku, "sku");
            Objects.requireNonNull(unitPrice, "unitPrice");
            if (sku.isBlank()) {
                throw new IllegalArgumentException("sku must not be blank");
            }
            if (quantity <= 0 || unitPrice.signum() < 0) {
                throw new IllegalArgumentException(
                        "quantity must be positive and price nonnegative");
            }
        }
    }

    record Order(String orderId, Instant occurredAt, List<Line> lines) {
        Order {
            Objects.requireNonNull(orderId, "orderId");
            Objects.requireNonNull(occurredAt, "occurredAt");
            lines = List.copyOf(
                    Objects.requireNonNull(lines, "lines"));
        }
    }

    record ExpandedLine(
            String eventId,
            String orderId,
            Instant occurredAt,
            int lineIndex,
            String sku,
            int quantity,
            BigDecimal lineAmount) {}

    static Stream<ExpandedLine> expand(Order order) {
        return IntStream.range(0, order.lines().size())
                .mapToObj(index -> {
                    Line line = order.lines().get(index);
                    return new ExpandedLine(
                            order.orderId() + "#" + index,
                            order.orderId(),
                            order.occurredAt(),
                            index,
                            line.sku(),
                            line.quantity(),
                            line.unitPrice().multiply(
                                    BigDecimal.valueOf(line.quantity())));
                });
    }

    public static void main(String[] args) {
        Instant t = Instant.parse("2026-11-29T03:00:00Z");

        List<Order> orders = List.of(
                new Order("O-101", t, List.of(
                        new Line("PEN", 2, new BigDecimal("100")),
                        new Line("BOOK", 1, new BigDecimal("50")))),
                new Order("O-102", t, List.of()),
                new Order("O-103", t, List.of(
                        new Line("PEN", 1, new BigDecimal("100"))))
        );

        // Chỉ materialize vào List trong ví dụ dữ liệu nhỏ này.
        List<ExpandedLine> expanded = orders.stream()
                .flatMap(OrderLineExpansion::expand)
                .toList();

        Map<String, BigDecimal> salesBySku = expanded.stream()
                .collect(Collectors.groupingBy(
                        ExpandedLine::sku,
                        TreeMap::new,
                        Collectors.reducing(
                                BigDecimal.ZERO,
                                ExpandedLine::lineAmount,
                                BigDecimal::add)));

        expanded.forEach(System.out::println);
        System.out.println("Input orders: " + orders.size());
        System.out.println("Output lines: " + expanded.size());
        System.out.println("Sales by SKU: " + salesBySku);
    }
}
```

Kết quả tổng hợp:

```text
Input orders: 3
Output lines: 3
Sales by SKU: {BOOK=50, PEN=300}
```

Đoạn mã minh họa dùng **`BigDecimal` để tính tiền**; không sử dụng `double` cho phép tính cần độ chính xác thập phân. Bản ghi `Order` sao chép danh sách bằng `List.copyOf` nhằm tránh dữ liệu con bị thay đổi trong khi stream chạy. Việc một đơn có `lines=[]` là hợp lệ trong ví dụ; ngược lại `lines=null` bị coi là **không hợp lệ**, không được tự biến thành danh sách rỗng.

`eventId = orderId + "#" + lineIndex` chỉ ổn định nếu thứ tự và nội dung danh sách của cùng phiên bản đơn không đổi. Trong hệ thống thực, nên dùng `lineId` bền vững do nguồn cấp hoặc kết hợp `orderId + version + lineId`. Nếu reorder danh sách rồi replay, chỉ số dòng có thể trỏ sang sản phẩm khác, gây cập nhật sai hoặc ghi trùng.

### Tại sao cần giữ trường của bản ghi cha?

Nếu `flatMap(order -> order.lines().stream())` chỉ đưa ra `Line`, thông tin `orderId`, thời điểm và nguồn gốc có thể bị mất. Khi cần:

- kiểm toán “dòng hàng này xuất phát từ đơn nào?”;
- gộp đúng theo khách hàng, ngày nghiệp vụ, nguồn;
- xử lý lỗi riêng từng dòng nhưng vẫn biết bản ghi cha;
- deduplicate khi replay;
- xác định event time cho cửa sổ;

thì bản ghi đầu ra nên chứa **khóa cha và định danh phần tử con**. Giữ các trường cần thiết; đừng chép toàn bộ payload cha khổng lồ vào mọi phần tử nếu downstream không sử dụng.

## 4. Tách chuỗi hoặc mảng lồng nhau: kỹ thuật và bẫy thường gặp

Một dạng dữ liệu phổ biến là trường có nhiều nhãn:

```json
{"articleId": "A-42", "tags": "java; streams; data"}
```

Nếu **hợp đồng định dạng khẳng định** dấu chấm phẩy luôn là dấu phân cách và không được xuất hiện trong giá trị nhãn, có thể tách:

```java
import java.util.Arrays;
import java.util.List;

record Article(String articleId, String tags) {}
record ArticleTag(String articleId, String tag) {}

List<ArticleTag> result = List.of(
        new Article("A-42", "java; streams; data"),
        new Article("A-43", "java;; java")
    ).stream()
    .flatMap(article -> Arrays.stream(article.tags().split(";", -1))
        .map(String::trim)
        .filter(tag -> !tag.isEmpty())
        .map(tag -> new ArticleTag(article.articleId(), tag)))
    .toList();
```

Đầu ra có các cặp `(A-42,java)`, `(A-42,streams)`, `(A-42,data)` và **hai cặp `(A-43,java)`** vì nguồn chứa hai lần. Nếu nghiệp vụ định nghĩa “mỗi tag chỉ xuất hiện một lần trên một bài”, hãy loại trùng **trong phạm vi một bài** trước khi tạo phần tử con; không gọi `distinct()` trên toàn stream chỉ theo tên tag, vì sẽ làm mất quan hệ bài–tag.

Nếu nguồn là CSV có trường quote/escape, giá trị có thể chứa delimiter và xuống dòng hợp lệ. `String.split` không phải parser CSV tổng quát. Với JSON, nên parse danh sách thành cấu trúc dữ liệu bằng parser đúng schema thay vì tự tách chuỗi dựa trên dấu phẩy, dấu ngoặc.

### Một mức và nhiều mức lồng nhau

Một đơn hàng có thể chứa `shipments[]`, mỗi shipment chứa `packages[]`, mỗi package chứa `items[]`. Muốn đi tới phần tử `item` cần triển khai phép trải phẳng theo **từng cấp** và giữ tuyến nguồn:

```text
Order
  ├── Shipment S1
  │     ├── Package P1
  │     │     ├── Item X
  │     │     └── Item Y
  │     └── Package P2
  │           └── Item Z
  └── Shipment S2
        └── Package P3
              └── Item W

Đầu ra cấp Item:
(Order, S1, P1, X)
(Order, S1, P1, Y)
(Order, S1, P2, Z)
(Order, S2, P3, W)
```

Ví dụ ý tưởng tổng quát:

```java
orders.stream()
    .flatMap(order -> order.shipments().stream()
        .flatMap(shipment -> shipment.packages().stream()
            .flatMap(pkg -> pkg.items().stream()
                .map(item -> new ItemRow(
                    order.id(), shipment.id(), pkg.id(), item)))));
```

Đây là **mã minh họa cấu trúc**: các kiểu `orders`, `ItemRow`, `shipments`, `packages` được giả định đã định nghĩa. Nó cho thấy cách kết hợp nhiều `flatMap`; dự án thật phải có schema, validation, định danh và cơ chế giới hạn kích thước.

Ở mỗi tầng cần hỏi: phần tử rỗng có cần giữ lại một “hàng đại diện” hay không? `flatMap` với stream rỗng sẽ tạo **0 hàng**; “giữ cha dù không có con” là một ngữ nghĩa khác, thường phải thiết kế riêng.

## 5. Xử lý thiếu dữ liệu, danh sách rỗng và lỗi phần tử con

Ba trường hợp nhìn gần giống nhau nhưng có ý nghĩa khác:

| Dữ liệu nguồn | Diễn giải đề xuất | Hành vi tham khảo |
|---|---|---|
| `items=[]` | Danh sách con hợp lệ, số lượng bằng 0 | Tạo 0 phần tử; vẫn tính một bản ghi cha đã đọc |
| `items=null` hoặc không có field | Chưa biết/thiếu dữ liệu, tùy schema | Validate, reject/quarantine hoặc chính sách fallback **được khai báo** |
| `items=[valid, invalid, valid]` | Có hai phần tử tốt và một phần tử lỗi | Theo chính sách atomic per parent hoặc partial success có báo cáo rõ |

Không nên viết `Optional.ofNullable(order.lines()).orElse(List.of())` cho mọi nguồn rồi coi như đã giải quyết thiếu dữ liệu. Điều đó âm thầm biến “không được cung cấp danh sách” thành “danh sách hợp lệ có 0 phần tử” và có thể làm mất doanh thu.

Có hai chính sách phổ biến khi một phần tử con lỗi:

1. **Atomic theo bản ghi cha:** toàn bộ đơn bị reject/quarantine nếu một dòng sai, tránh xuất một hóa đơn thiếu dòng. Đơn giản để đối soát; phải khôi phục hoặc sửa nguồn theo chính sách.
2. **Partial success có kiểm toán:** xử lý các dòng hợp lệ, đưa dòng lỗi vào side output/dead-letter kèm `orderId` và `lineId`, gắn trạng thái kết quả còn thiếu. Phù hợp một số luồng dữ liệu quan sát; với tiền và báo cáo chính thức cần hết sức cẩn thận.

Chính sách phải định nghĩa **số bản ghi cha**, **số dòng con quan sát được**, **số dòng được chấp nhận**, **số dòng lỗi** và **số phần tử thực sự commit**. Đừng báo “xử lý 100%” chỉ vì stream kết thúc mà có bản ghi bị bỏ qua.

## 6. Bảo toàn quan hệ cha–con, định danh và tính đúng đắn

Việc nhân bản khóa cha là bình thường: nhiều `ExpandedLine` cùng mang `orderId`. Điều nguy hiểm là đánh đồng **khóa bản ghi cha** với **khóa phần tử con**, hoặc làm mất thông tin cần để tái xử lý.

| Thuộc tính | Vai trò | Lưu ý |
|---|---|---|
| `parentId` / `orderId` | Liên kết phần tử với bản ghi gốc | Có thể xuất hiện nhiều lần sau tách |
| `childId` / `lineId` | Nhận diện phần tử con bền vững | Nên ổn định qua retry/replay |
| `parentVersion` | Phân biệt nhiều phiên bản của cùng bản ghi cha | Cần thiết nếu nguồn gửi bản cập nhật |
| `eventTime` | Chọn cửa sổ thời gian đúng nghiệp vụ | Thường kế thừa từ cha, trừ khi con có thời gian riêng |
| `sourcePosition` | Phục hồi/đối soát vị trí đọc | Ví dụ file offset, broker partition + offset |
| `sourcePath` | Truy vết phần tử sâu trong JSON | Ví dụ `items[1]` hoặc `shipments[0].packages[1].items[2]` |

Với một đơn hàng có thể cập nhật danh sách dòng, cần quyết định **bản cập nhật thay thế toàn bộ danh sách** hay chỉ phát phần chênh lệch. Nếu bản cập nhật loại bỏ một dòng, hệ thống chỉ biết **thêm** các dòng được tách ra sẽ không tự xóa dòng cũ khỏi bảng tổng hợp. Có thể cần record tombstone, upsert, retraction hoặc tính chênh lệch giữa các phiên bản.

### Không lẫn “tách bản ghi” với “join làm nhân dữ liệu”

`flatMap` một cha ra nhiều con là chủ đích. **Join** có thể cũng làm tăng số hàng nếu một khóa ghép với nhiều phần tử phía kia. Ví dụ 2 dòng hàng cùng SKU join với 3 khuyến mại của SKU đó tạo **6 hàng**, và nếu cộng lại giá trị dòng trên từng hàng sẽ nhân doanh thu 3 lần.

Vì thế:

- Chọn rõ tính đa trị của quan hệ join (1–1, 1–N hay N–N).
- Nếu chỉ cần một bản ghi tham chiếu, chọn phiên bản hợp lệ hoặc aggregate phía tham chiếu trước khi join.
- Đếm bản ghi trước/sau **từng** bước tách và join, không chỉ ở đầu và cuối pipeline.
- Xác minh quy tắc cộng dồn dựa trên **đơn vị hạt dữ liệu** (*grain*): theo đơn, theo dòng, theo kiện hay theo sự kiện.

## 7. Thứ tự triển khai trong pipeline chuẩn hóa → lọc → biến đổi → tổng hợp

Không có một thứ tự đúng cho mọi bài toán. Quyết định phụ thuộc vào **bộ lọc áp dụng ở cấp cha hay cấp con**.

Ví dụ:

```text
[Đọc Order]
     |
     v
[Validate Order, chuẩn hóa metadata]
     |
     v
[Lọc Order theo trạng thái hợp lệ]
     |
     v
[flatMap Order -> Line]
     |
     v
[Validate, chuẩn hóa và lọc Line]
     |
     v
[Enrich/Join SKU với danh mục]
     |
     v
[Gom nhóm theo SKU / event time]
     |
     v
[Tổng hợp, ghi kết quả]
```

- **Lọc trước khi tách** giúp tránh sinh các dòng từ những đơn không thuộc phạm vi, ví dụ đơn đã bị hủy theo quy tắc không ghi nhận doanh thu.
- **Lọc sau khi tách** cần thiết khi tiêu chí dựa trên thuộc tính dòng, ví dụ chỉ lấy sản phẩm thuộc một ngành.
- **Chuẩn hóa trước khi tách** bảo đảm schema và danh sách con hợp lệ; **chuẩn hóa sau khi tách** bảo đảm SKU, đơn vị đo và giá từng dòng đúng.
- **Join sau khi tách** phù hợp khi join theo `sku`; join ở cấp đơn phù hợp dữ liệu khách hàng theo `customerId`. Cần đánh giá cardinality của mỗi join.
- **Aggregate sau khi tách** phù hợp doanh thu theo SKU; aggregate ở cấp đơn có thể làm mất chi tiết SKU mà bước sau cần.

Một tối ưu thường có ích là lọc cha trước, nhưng **không được đưa một phép lọc lên trước `flatMap` nếu làm thay đổi ý nghĩa**. Ví dụ “chỉ giữ đơn có ít nhất một sản phẩm PEN” khác với “chỉ giữ các dòng PEN”.

## 8. Batch: mở rộng có kiểm soát và đối soát

Trong batch hữu hạn, có thể đọc một tệp JSON Lines hoặc nhiều trang từ database, parse thành các đối tượng `Order` rồi tách từng bản ghi. Tuy nhiên **không nên mặc định đưa tất cả đầu vào và đầu ra vào bộ nhớ**.

Nếu có 1 triệu đơn, trung bình 40 dòng mỗi đơn, dữ liệu đầu ra khoảng **40 triệu dòng**. Dù `flatMap` hỗ trợ đánh giá lười, lệnh `.toList()` sẽ giữ toàn bộ kết quả trong RAM và có thể gây `OutOfMemoryError`.

Một mẫu xử lý theo chunk:

```text
Đọc một chunk có giới hạn
       |
Validate các Order
       |
flatMap từng Order thành Line
       |
Ghi/flush kết quả của chunk vào sink
       |
Commit hoặc ghi checkpoint sau khi sink ổn định
       |
Đọc chunk kế tiếp cho tới EOF hợp lệ
```

Đối với file lớn, có thể dùng iterator, streaming parser, `BufferedReader` hoặc `Files.lines` trong `try-with-resources`, kết hợp sink ghi từng dòng hoặc từng batch. Không dùng `toList()` nếu kích thước đầu ra có thể vượt ngân sách RAM.

### Những phép đối soát quan trọng

Ví dụ batch có:

- `parent_read_total = 1000` đơn.
- `child_declared_total = 2500` dòng, lấy từ các đơn parse hợp lệ.
- `child_rejected_total = 20` dòng theo chính sách loại riêng dòng lỗi.
- `child_emitted_total = 2480` dòng.
- `child_committed_total = 2480` dòng sau khi sink ghi thành công.

Khi chính sách là xử lý một phần và **mỗi dòng hợp lệ tạo đúng một dòng đầu ra**, phải kiểm tra:

```text
child_declared_total
  = child_rejected_total + child_emitted_total

child_committed_total = child_emitted_total
    (khi batch đã commit thành công)
```

Nếu còn bộ lọc nghiệp vụ hoặc số dòng được sinh thêm, phải bổ sung chúng vào phương trình đối soát, không được áp dụng công thức đơn giản một cách máy móc. Phần tử “0 con” vẫn tính vào `parent_read_total` nhưng không làm tăng `child_emitted_total`.

### Stream API không tự quản lý giao dịch

`flatMap` là phép biến đổi dữ liệu trong tiến trình Java. Nó **không** tự cung cấp transaction, checkpoint, ghi sink atomically hoặc bảo đảm exactly-once. Với job batch cần phục hồi, phải phối hợp vị trí đọc, ID bản ghi con, trạng thái commit và cơ chế ghi lại an toàn (idempotent upsert hoặc giao dịch phù hợp).

## 9. Streaming: một sự kiện đầu vào có thể phát nhiều sự kiện đầu ra

Trong streaming, một bản ghi cha có thể là **một lô sự kiện** chứa hàng chục hoặc hàng nghìn phần tử. Khi tách:

- Event đầu vào số lượng nhỏ vẫn có thể tạo **burst** lớn ở đầu ra.
- Mỗi phần tử con có thể được phân phối tới partition khác nhau theo key; số message và chi phí serialize/network tăng.
- Nhiều con có thể được xử lý ở các thời điểm khác nhau; không giả định toàn bộ con luôn commit cùng lúc.
- Replay sự kiện cha có thể phát lại **toàn bộ** sự kiện con, nên cần ID con ổn định và chiến lược chống trùng.
- Backpressure phải được tính theo **số lượng/byte phần tử đầu ra**, không chỉ theo số bản ghi đầu vào.
- Chính sách xử lý lỗi phải mô tả nếu một phần tử con thất bại thì xử lý phần còn lại và checkpoint nguồn thế nào.

Ví dụ một message chứa 10.000 mẫu IoT. Nếu consumer chỉ dự trù buffer cho 100 message, mỗi message đều có 10.000 mẫu, hàng đợi mở rộng có thể chứa **1 triệu mẫu**. Giới hạn 100 message hoàn toàn không tương đương giới hạn 100 phần tử đầu ra. Cần tính giới hạn theo byte hoặc số con sau expand.

### Event time và cửa sổ khi tách phần tử

Giả sử sự kiện cha `sensorBatch` có thời điểm nhận `10:05:00`, nhưng mỗi mẫu con có timestamp đo khác nhau:

```json
{
  "batchId": "B-77",
  "receivedAt": "2026-11-29T03:05:00Z",
  "samples": [
    {"sampleId": "s1", "measuredAt": "2026-11-29T03:02:10Z", "value": 23},
    {"sampleId": "s2", "measuredAt": "2026-11-29T03:04:55Z", "value": 24}
  ]
}
```

Nếu nghiệp vụ tổng hợp nhiệt độ theo **phút đo**, mỗi phần tử con phải dùng `measuredAt` của chính nó, không nhất thiết kế thừa `receivedAt` của cha. Hai phần tử tách ra từ một message có thể thuộc **hai cửa sổ event time khác nhau**.

Nếu hệ thống sử dụng watermark, dữ liệu ở các cửa sổ cũ có thể bị xem là late tùy thời điểm nhận và chính sách lateness. Vì vậy phép expand cần chuyển nguyên vẹn hoặc xác định rõ timestamp con, event ID và đặc tính cập nhật kết quả. Một record cha đã xử lý đúng hạn không bảo đảm mọi cửa sổ con đều được cập nhật đúng nếu watermark đã tiến quá xa.

## 10. Phân tán: cardinality, partition và dữ liệu lệch tải

Sau khi tách, dữ liệu có thể phải **shuffle** để gom theo khóa, ví dụ `sku`. Tốc độ mở rộng phụ thuộc vào số con thực tế, và phân phối có thể không đều:

| Tình huống | Rủi ro | Hướng xử lý |
|---|---|---|
| Một bản ghi chứa 100.000 phần tử con | Một worker chiếm nhiều CPU, queue hoặc RAM | Phát phần tử theo chunk/iterator, phân tải theo khả năng framework |
| Một SKU chiếm 80% dòng | Hot key khi `groupByKey` | Local aggregation, phân hoạch phụ theo mô hình có thể kết hợp, kiểm chứng tính đúng |
| Join sau expand với bảng tham chiếu nhiều phiên bản | Nhân số dòng ngoài ý muốn | Chọn phiên bản hợp lệ hoặc chuẩn hóa key tham chiếu trước |
| Tách làm tăng dữ liệu truyền giữa workers | Network shuffle và serialize tăng | Lọc sớm, giảm thuộc tính thừa, kết hợp cục bộ khi phép toán cho phép |
| Worker restart sau ghi một phần | Replay sinh lại một số dòng đã ghi | Stable child ID, idempotent sink, checkpoint/transaction phù hợp |

**Không** thể chữa mọi hot key chỉ bằng tăng số partition. Nếu tất cả sự kiện cùng khóa `PEN` phải đi vào một phép tổng hợp duy nhất, chúng vẫn có thể tập trung ở cùng nơi. Với phép cộng có tính kết hợp, có thể gộp cục bộ từng partition rồi cộng các tổng trung gian. Với phép toán không kết hợp hoặc phụ thuộc thứ tự, cần thiết kế khác và kiểm chứng kỹ.

### Dữ liệu cha không được hoàn tất sớm

Khi một record cha tạo 50 record con và chỉ 49 con đã ghi thành công, việc checkpoint offset của cha có thể làm **mất con còn lại** nếu tiến độ được xác nhận trước khi khôi phục con lỗi. Cần một trong các phương án phù hợp:

- Hợp đồng xử lý cha nguyên tử: tất cả con và commit đầu ra thành công trước checkpoint.
- Ghi phần tử con vào một log/queue bền vững theo transaction đủ mạnh, sau đó xử lý con độc lập.
- Dùng child ID bền vững, theo dõi con thất bại và cơ chế retry bù không mất dữ liệu.

Tùy nền tảng, exactly-once đòi hỏi phối hợp source, state và sink; **`flatMap` tự nó không tạo bảo đảm này**.

## 11. Tối ưu bộ nhớ và lựa chọn toán tử Java

### `flatMap` thường phù hợp khi muốn tạo một stream con

```java
Stream<ExpandedLine> lines = orders.stream()
        .flatMap(OrderLineExpansion::expand);
```

Tạo ra các phần tử trong quá trình đi qua stream, không nhất thiết giữ tất cả phần tử đầu ra cùng lúc. Tuy nhiên, một terminal operation như `toList()` hoặc collector gom mọi phần tử vẫn có thể tăng bộ nhớ theo **toàn bộ kích thước đầu ra**.

Các điều cần cân nhắc:

1. **Đừng thu toàn bộ dữ liệu nếu không cần:** ghi ra sink theo chunk hoặc tổng hợp trực tiếp nếu bài toán cho phép.
2. **Giữ giới hạn số con mỗi cha:** validate kích thước danh sách trước khi expand; với payload quá lớn có thể reject hoặc chuyển xử lý phân đoạn.
3. **Không tạo cấu trúc trung gian không cần thiết:** ví dụ `stream().map(...).toList().stream()` trong mỗi `flatMap`.
4. **Sử dụng tuần tự trước khi thêm song song:** `parallelStream()` không bảo đảm nhanh hơn; sự khác biệt chi phí tạo phần tử, đồng bộ collector và GC có thể làm giảm hiệu năng.
5. **Không dựa vào side effect trong `map`/`flatMap`:** Stream API có thể tối ưu hoặc thực thi song song; ghi I/O và thay đổi state bên ngoài dễ tạo điều kiện tranh chấp.
6. **Khi cần đóng tài nguyên:** stream gắn với file, DB cursor hoặc network resource cần được đóng theo hợp đồng (ví dụ `try-with-resources`), kể cả khi xử lý lỗi giữa chừng.

### `mapMulti` (Java 16+) là một lựa chọn

Khi mỗi phần tử cha phát số lượng con thay đổi và muốn tránh tạo một `Stream` con cho từng cha, `mapMulti` có thể phù hợp:

```java
List<ExpandedLine> expanded = orders.stream()
        .<ExpandedLine>mapMulti((order, emit) -> {
            for (int i = 0; i < order.lines().size(); i++) {
                Line line = order.lines().get(i);
                emit.accept(new ExpandedLine(
                        order.orderId() + "#" + i,
                        order.orderId(),
                        order.occurredAt(),
                        i,
                        line.sku(),
                        line.quantity(),
                        line.unitPrice().multiply(
                                BigDecimal.valueOf(line.quantity()))));
            }
        })
        .toList();
```

Ví dụ trên giả định các `record` đã khai báo trong lớp `OrderLineExpansion` ở mục trước, vì vậy có thể đặt nó **trong cùng lớp** để dùng các kiểu đó. `mapMulti` và `flatMap` có thể diễn đạt cùng quy tắc một thành nhiều; sự khác biệt chủ yếu là giao diện phát phần tử và chi phí triển khai. Đo hiệu năng thực tế trước khi quyết định thay toán tử.

### Thứ tự và phép toán phụ thuộc thứ tự

Với `List`, `orders.stream()` và stream con tuần tự, encounter order có thể được bảo toàn. Tuy nhiên:

- Nguồn không có encounter order (ví dụ một số `Set` hoặc kết quả query không `ORDER BY`) không có thứ tự ổn định để dựa vào.
- `parallel()` và `forEach()` có thể khiến tác dụng phụ xuất hiện theo thứ tự khác mong đợi.
- Trong xử lý phân tán, thứ tự toàn cục hiếm khi được bảo đảm trừ khi thiết kế và trả chi phí để duy trì.

Nếu ID con dùng `lineIndex`, phải xác nhận thứ tự danh sách con là **ổn định trong dữ liệu gốc**, không chỉ trong một lần chạy.

## 12. Tương đương trong SQL và công cụ dữ liệu

Trong SQL, phép tách mảng thành hàng có thể xuất hiện dưới tên **`UNNEST`**, **`EXPLODE`**, **`LATERAL`** hoặc biến thể khác tùy database/engine.

Ví dụ ý tưởng (cú pháp thay đổi theo hệ quản trị):

```sql
SELECT
    o.order_id,
    item.sku,
    item.quantity,
    item.unit_price
FROM orders AS o
CROSS JOIN UNNEST(o.items) AS t(item);
```

Với `CROSS JOIN UNNEST`, bản ghi có mảng rỗng thường tạo **0 hàng**. Một số engine hỗ trợ dạng `LEFT JOIN UNNEST ... ON TRUE` để giữ lại bản ghi cha không có con, với các trường con `NULL`. Điều này **khác ngữ nghĩa** với Java `flatMap` trả stream rỗng.

Trong Spark, Flink hoặc các hệ thống xử lý phân tán, toán tử cụ thể và chính sách phát hàng null khi mảng rỗng cũng phụ thuộc API. Trước khi chuyển pipeline giữa hai nền tảng, cần xác nhận:

- Mảng rỗng, mảng null, phần tử null được xử lý thế nào.
- Thứ tự phần tử có được giữ hay không.
- Có hỗ trợ lấy vị trí/index của phần tử con hay không.
- Event time/watermark và partitioning của record con được gắn ra sao.
- Có thể phát/commit các phần tử con theo cách nào khi upstream restart.

## 13. Kiểm chứng số liệu trước và sau phép tách

Để bảo đảm triển khai đúng, nên thiết kế phép kiểm chứng theo **tập dữ liệu gốc** và **quy tắc số phần tử**.

### Các bất biến có thể kiểm tra

Khi nguồn đã được validate và một dòng con tạo đúng một dòng đầu ra:

```text
số_dòng_đầu_ra = tổng_số_phần_tử_con_trong_mọi_bản_ghi_cha

số_dòng_đầu_ra_theo_cha[p] = kích_thước_danh_sách_con[p]

tổng_tiền_theo_SKU
    = tổng(line.quantity × line.unitPrice) của mọi dòng hợp lệ
```

Nếu có filter, reject, hoặc sinh thêm dòng, phương trình phải phản ánh các nhánh đó. Không đối soát bằng tổng tiền cha nhân số dòng con.

### Tình huống kiểm thử

| Tình huống | Đầu vào | Kỳ vọng |
|---|---|---|
| 0 phần tử con | `items=[]` | Không có dòng đầu ra; parent vẫn được tính là đã đọc |
| 1 phần tử con | Một dòng SKU PEN | Chính xác một dòng với parent ID và child ID |
| Nhiều phần tử con | Hai dòng SKU khác nhau | Hai dòng; giữ đúng giá trị và tuyến nguồn |
| Cùng SKU trong một đơn | Hai dòng PEN độc lập | Không tự loại trùng; tổng hợp theo yêu cầu |
| Trường `items` thiếu/null | Schema không hợp lệ hoặc tùy chọn | Áp dụng đúng chính sách reject/fallback |
| Phần tử con sai | Một dòng thiếu SKU | Atomic reject hoặc side output như đã khai báo |
| Dữ liệu lồng nhiều cấp | Shipment → package → item | Đủ đường dẫn cha–con, đúng số item |
| Duplicate/replay | Cùng `orderId` và cùng version xử lý hai lần | Không ghi/tổng hợp trùng ngoài ngữ nghĩa đã chọn |
| Child list bị reorder | Thứ tự dòng thay đổi giữa hai phiên bản | ID con vẫn ổn định nếu hợp đồng yêu cầu |
| Tải cao | Nhiều cha với hàng nghìn con | Không vượt hạn mức RAM, queue, network |
| Join sau khi tách | Một SKU khớp nhiều hàng tham chiếu | Phát hiện nguy cơ tăng cardinality và nhân tổng |
| Dữ liệu muộn | Một batch chứa nhiều measuredAt | Mỗi con thuộc đúng event-time window |
| Worker crash giữa commit | Một phần child đã ghi | Khôi phục không mất hoặc nhân đôi dữ liệu |

Để kiểm thử có ý nghĩa, phải xem **cả đầu ra lẫn trạng thái commit**; chỉ kiểm tra `stream.count()` chưa đủ để xác nhận pipeline đã ghi an toàn.

### Metric hữu ích

| Metric | Điều quan sát |
|---|---|
| `parent_records_total` | Số bản ghi nguồn đọc được |
| `children_declared_total` | Tổng số phần tử con theo dữ liệu đã parse |
| `children_emitted_total` | Số phần tử sau expand/filter |
| `children_rejected_total` | Phần tử con không hợp lệ |
| `zero_child_parent_total` | Bản ghi cha có danh sách con rỗng hợp lệ |
| `expansion_factor` | Tỉ lệ số phần tử đầu ra / số bản ghi cha trong kỳ đo |
| `children_per_parent` | Phân bố số con, đặc biệt p95/p99/max |
| `expansion_latency_seconds` | Thời gian tách dữ liệu |
| `sink_commit_latency_seconds` | Thời gian ghi/commit dòng được sinh ra |
| `output_queue_depth` / `backpressure_time_seconds` | Nghẽn đầu ra sau tách |

Nếu số cha bằng 0, **`expansion_factor` không xác định**; không chia cho 0 hoặc ghi thành số 0 mà không giải thích. Tránh gắn `orderId` hay `childId` vào nhãn metric vì cardinality quá lớn; dùng log/trace để truy vết bản ghi cụ thể.

## 14. Lỗi thường gặp

1. **Dùng `map` rồi quên trải phẳng.** Kết quả là `Stream<List<Line>>` thay vì `Stream<Line>`.
2. **Làm rơi metadata cha.** Không thể đối soát hoặc xác định ID khi replay.
3. **Nhầm danh sách null với danh sách rỗng.** Khiến dữ liệu lỗi bị tính thành “không có phần tử con”.
4. **Tính tổng thuộc tính cha ở cấp con.** Làm nhân doanh thu/số lượng theo số dòng đã tách.
5. **Tự loại trùng sau expand.** Có thể xóa các dòng giống nhau nhưng là giao dịch hợp lệ.
6. **Materialize toàn bộ phần tử.** `toList()` với tập cực lớn có thể làm đầy heap.
7. **Dựa vào chỉ số con luôn ổn định.** Khi nguồn đổi thứ tự mảng, khóa con có thể đổi.
8. **Cho rằng một record nguồn = một record downstream.** Sai budget cho queue, throughput, checkpoint và cảnh báo.
9. **Đánh dấu cha thành công trước khi mọi con được xử lý theo hợp đồng.** Crash có thể làm mất con chưa commit.
10. **Không đo cardinality ở các bước join sau expand.** Làm tăng hàng ngoài dự tính và sai phép tổng hợp.
11. **Dùng timestamp nhận của cha cho mọi con dù con có event time riêng.** Phân sai cửa sổ nghiệp vụ.
12. **Dùng `parallelStream()` mặc định.** Chi phí song song và cạnh tranh tài nguyên có thể lớn hơn lợi ích.

## 15. Checklist khi thiết kế phép tách bản ghi

- [ ] Đã xác định đầu vào, **đơn vị đầu ra** và quy tắc 0..N cho từng loại bản ghi.
- [ ] Đã xác định cách xử lý danh sách rỗng, null, phần tử null và phần tử sai schema.
- [ ] Mỗi phần tử con giữ đủ parent ID, child ID, version, timestamp và nguồn gốc cần cho nghiệp vụ.
- [ ] Các bộ lọc cấp cha, bộ lọc cấp con và các bước join đặt đúng vị trí.
- [ ] Đã xác định trường tính toán cấp cha nào **không được nhân bản để cộng lại**.
- [ ] Có dự toán cardinality, giới hạn phần tử con lớn nhất, RAM, CPU, network, queue và sink.
- [ ] Với batch, có đối soát input–output và cơ chế ghi kết quả có thể phục hồi.
- [ ] Với streaming, có backpressure, child ID ổn định, checkpoint và chính sách lỗi một phần.
- [ ] Với event-time window, biết mỗi con dùng timestamp cha hay timestamp con; có xử lý dữ liệu đến muộn.
- [ ] Với phân tán, kiểm tra partition, hot key, shuffle và chi phí join sau expand.
- [ ] Đã kiểm thử trường hợp 0, 1, nhiều con; duplicate, reorder, replay, sink lỗi và dữ liệu quá lớn.

**Ghi nhớ:** “Tách một bản ghi thành nhiều phần tử” thay đổi **độ hạt của dữ liệu**. Trong Java Stream API, `flatMap` (hoặc `mapMulti`) giúp triển khai phép biến đổi 0..N, nhưng tính đúng của pipeline DATA_PROCESSING còn dựa vào cách giữ quan hệ cha–con, xử lý bản ghi rỗng/lỗi, giới hạn số con, quản lý event time và bảo toàn kết quả qua batch, streaming, phân tán.
