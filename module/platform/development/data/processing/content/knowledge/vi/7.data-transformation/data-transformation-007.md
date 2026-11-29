# Dựng cấu trúc dữ liệu mới từ đầu vào phẳng

> **Chương:** Biến đổi dữ liệu  
> **Module:** DATA_PROCESSING  
> **Mục tiêu:** Dựng dữ liệu dạng cha–con từ bản ghi phẳng; chọn khóa, quy tắc xử lý bản lặp và xung đột; kết hợp chuẩn hóa, lọc, join, grouping, map và tổng hợp bằng Java Collections/Stream API; kiểm chứng tính đúng trong batch, streaming và xử lý phân tán.

Một bảng đơn hàng xuất dữ liệu theo từng **dòng hàng**, nên mã đơn và khách hàng bị lặp ở nhiều dòng. Trong khi đó, API thường cần **mỗi đơn hàng là một đối tượng** chứa danh sách sản phẩm và tổng tiền. Chuyển giữa hai mô hình này gọi là **biến đổi dữ liệu phẳng thành dữ liệu có cấu trúc** (*flat-to-nested transformation*).

Việc tạo danh sách con có vẻ đơn giản, nhưng nếu nhóm theo sai khóa hoặc cộng trước khi loại bản ghi lặp, kết quả có thể sai ngay cả khi chương trình không có lỗi cú pháp. Một pipeline DATA_PROCESSING tốt phải giữ đúng **quan hệ**, **số lượng thực thể**, **giá trị tổng hợp** và **chính sách cập nhật**.

## 1. Cùng một tập dữ liệu, hai cách biểu diễn

### 1.1. Đầu vào phẳng

Ví dụ dữ liệu bán hàng:

| Dòng | orderId | customerId | lineId | productId | quantity | unitPrice | currency |
| ---: | --- | --- | --- | --- | ---: | ---: | --- |
| 1 | O-01 | C-01 | L-10 | SP-A | 2 | 15.50 | USD |
| 2 | O-01 | C-01 | L-20 | SP-B | 1 | 8.00 | USD |
| 3 | O-02 | C-02 | L-10 | SP-A | 3 | 10.00 | USD |
| 4 | O-01 | C-01 | L-10 | SP-A | 2 | 15.50 | USD |

Dòng 4 là bản gửi lại y hệt dòng 1. Mỗi đơn có thể chứa nhiều dòng hàng. Khóa của một dòng hàng là **(orderId, lineId)**, vì mã L-10 có thể xuất hiện trong hai đơn khác nhau. Dùng riêng lineId để loại trùng sẽ làm mất một dòng hợp lệ; dùng riêng orderId để loại trùng sẽ làm mất các sản phẩm khác trong cùng một đơn.

### 1.2. Đầu ra dạng lồng nhau

~~~json
[
  {
    "orderId": "O-01",
    "customerId": "C-01",
    "currency": "USD",
    "items": [
      {
        "lineId": "L-10",
        "productId": "SP-A",
        "quantity": 2,
        "unitPrice": "15.50",
        "lineTotal": "31.00"
      },
      {
        "lineId": "L-20",
        "productId": "SP-B",
        "quantity": 1,
        "unitPrice": "8.00",
        "lineTotal": "8.00"
      }
    ],
    "total": "39.00"
  },
  {
    "orderId": "O-02",
    "customerId": "C-02",
    "currency": "USD",
    "items": [
      {
        "lineId": "L-10",
        "productId": "SP-A",
        "quantity": 3,
        "unitPrice": "10.00",
        "lineTotal": "30.00"
      }
    ],
    "total": "30.00"
  }
]
~~~

Bộ dữ liệu có **4 dòng đầu vào**, **3 dòng hàng duy nhất**, **2 đơn hàng** và tổng giá trị **69.00 USD**. Trong JSON trên, số tiền được ghi bằng chuỗi thập phân để minh họa một hợp đồng API bảo toàn biểu diễn decimal; hệ thống thực tế cần định nghĩa cách serialize và parse tiền một cách nhất quán.

~~~mermaid
flowchart LR
    A["4 dòng phẳng"] --> B["Parse + normalize"]
    B --> C["Dedup theo orderId + lineId"]
    C --> D["3 dòng hàng duy nhất"]
    D --> E["Group theo orderId"]
    E --> F["O-01: 2 items, total 39"]
    E --> G["O-02: 1 item, total 30"]
~~~

**Kết luận đầu tiên:** Đếm dòng khác đếm đơn. Đếm sự kiện khác đếm thực thể. Một dòng hàng lặp có thể mang cùng giá trị nhưng không được làm tăng số đơn hoặc doanh thu.

## 2. Khi nào cần dựng cấu trúc mới?

| Trường hợp | Dữ liệu nguồn | Cấu trúc đích |
| --- | --- | --- |
| API chi tiết đơn | Nhiều dòng hàng cùng orderId | Order chứa List items |
| Danh mục sản phẩm | categoryId, productId, variantId | Category → Product → Variant |
| Cây thư mục | nodeId, parentId | Node chứa các children |
| Phân quyền | userId, roleId | User chứa Set roles |
| Dữ liệu tìm kiếm | Một dòng cho mỗi thuộc tính sản phẩm | Product document có thuộc tính lồng nhau |
| Báo cáo | Event phẳng theo ngày/sản phẩm | Bảng tổng hợp theo nhóm |
| Thiết bị IoT | sensorId, timestamp, value | Nhóm sự kiện theo sensor và cửa sổ thời gian |

Không phải lúc nào cũng nên xây List cha–con. Nếu bài toán chỉ cần tổng tiền theo productId, việc groupingBy và reducing trực tiếp trên dòng hàng sạch thường đơn giản và tốn ít bộ nhớ hơn dựng toàn bộ OrderView. Hãy chọn **cấu trúc theo câu hỏi đầu ra phải trả lời**.

Với dữ liệu có quan hệ một–nhiều, cần biết cha và con là gì. Với dữ liệu nhiều cấp, có thể cần nhiều lượt group. Với dữ liệu dạng cây, phải phát hiện nút mồ côi và chu kỳ. Cùng một chữ “group” không thay thế được việc định nghĩa quan hệ nghiệp vụ.

## 3. Thiết kế khóa và ranh giới thực thể

| Cấp | Khóa | Các trường bắt buộc |
| --- | --- | --- |
| Order | orderId | customerId, currency |
| OrderLine | (orderId, lineId) | productId, quantity, unitPrice |
| Product tham chiếu | productId | name, category nếu cần join |
| Customer tham chiếu | customerId | name, region nếu cần join |

Trong ứng dụng đa tenant, nếu orderId chỉ duy nhất trong từng tenant, khóa cha phải mở rộng thành **(tenantId, orderId)**; khóa con có thể là **(tenantId, orderId, lineId)**.

Tập quy tắc dùng trong bài:

1. Một orderId tương ứng một customerId và một currency; mâu thuẫn phải được phát hiện.
2. Một cặp (orderId, lineId) xác định một dòng hàng trong snapshot này.
3. Cùng khóa và cùng payload chuẩn hóa là bản phát lại; chỉ giữ một bản.
4. Cùng khóa và payload khác là xung đột. Nếu nguồn biểu diễn cập nhật hợp lệ, phải có thêm version/eventId để áp quy tắc sửa đổi.
5. quantity là số nguyên dương; unitPrice là decimal không âm, tối đa hai chữ số phần lẻ khác 0 theo hợp đồng ví dụ.
6. lineTotal = quantity × unitPrice; orderTotal là tổng các dòng hàng hợp lệ duy nhất.
7. Kết quả sắp order theo orderId và item theo lineId để dễ so sánh. Nếu thứ tự dòng hàng có nghĩa nghiệp vụ, phải có trường position/sequence riêng.

**Không suy ra tính duy nhất từ tên trường.** Khóa phải lấy từ hợp đồng nguồn và phạm vi dữ liệu thực tế. Mã lineId không có ranh giới duy nhất toàn hệ thống thì không thể dùng riêng để dedup.

## 4. Quy trình biến đổi đúng

~~~mermaid
flowchart TB
    A["Raw rows"] --> B["Parse + chuẩn hóa"]
    B --> C{"Schema và kiểu hợp lệ?"}
    C -- "Không" --> X["Quarantine + reason"]
    C -- "Có" --> D["Dedup theo khóa con"]
    D --> E{"Trùng khóa khác payload?"}
    E -- "Có" --> Y["Conflict + kiểm tra nguồn"]
    E -- "Không" --> F["Group theo khóa cha"]
    F --> G["Validate metadata cha"]
    G --> H["Map rows sang child objects"]
    H --> I["Tính derived fields"]
    I --> J["Tạo parent objects"]
    J --> K["Đối soát + publish"]
~~~

### 4.1. Chuẩn hóa trước khi tạo khóa

Trường orderId có thể chứa khoảng trắng; unitPrice có thể ở dạng chuỗi. Chuẩn hóa theo quy tắc đã công bố trước khi dùng làm khóa Map. Ví dụ có thể trim orderId; **không tự chuyển hoa/thường** nếu hệ thống phân biệt chữ hoa.

Nếu đơn giá có tiền tệ khác nhau hoặc số lượng có đơn vị khác nhau, phải chuẩn hóa đơn vị và các quy tắc tiền tệ trước khi tổng hợp. Tránh dùng double nếu yêu cầu giữ số tiền decimal chính xác.

### 4.2. Khử trùng lặp ở đúng cấp

Phân biệt ba trường hợp:

- **Cùng orderId, khác lineId:** Hai item hợp lệ của một đơn; cần giữ cả hai.
- **Cùng (orderId, lineId), payload giống:** Replay theo hợp đồng của snapshot minh họa; chỉ giữ một.
- **Cùng (orderId, lineId), payload khác:** Có thể là dữ liệu lỗi hoặc update hợp lệ. Cần xem version, event type và quy tắc nguồn, không chọn bừa dòng đầu/cuối.

### 4.3. Nhóm, kiểm tra và dựng object

Sau khi dedup:

~~~text
O-01 -> [L-10, L-20]
O-02 -> [L-10]
~~~

Với từng nhóm, lấy metadata chung của cha **sau khi kiểm tra nhất quán**, map mỗi dòng thành OrderItem và tính orderTotal. Việc sắp xếp rõ ràng giúp snapshot được tái tạo dễ đối chiếu, dù bản thân thứ tự trong một Map không phải là thứ tự thời gian sự kiện.

### 4.4. Công bố đầu ra

Bản dữ liệu cha–con chưa chắc sẵn sàng khi nhận được dòng đầu tiên. Trong batch, có thể chốt nhóm sau khi đọc đủ snapshot. Trong streaming, cần **tín hiệu hoàn tất, cutoff hoặc chính sách cập nhật** để biết một Order có thể còn nhận thêm item hay không.

## 5. Java 17: xây Order chứa danh sách item

Ví dụ hoàn chỉnh dưới đây dùng Java Collections và Stream API. Các record phân biệt dòng đầu vào, dòng đã chuẩn hóa, item và OrderView. LinkedHashMap xử lý replay theo khóa ghép; groupingBy nhóm theo orderId; map tạo item; reduce tính tổng.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.*;
import java.util.stream.Collectors;

public class FlatToNestedOrders {
    record RawLine(
        String orderId, String customerId, String lineId,
        String productId, String quantityText,
        String unitPriceText, String currency
    ) {}

    record LineKey(String orderId, String lineId) {}

    record CleanLine(
        String orderId, String customerId, String lineId,
        String productId, int quantity,
        BigDecimal unitPrice, String currency
    ) {}

    record OrderItem(
        String lineId, String productId, int quantity,
        BigDecimal unitPrice, BigDecimal lineTotal
    ) {}

    record OrderView(
        String orderId, String customerId, String currency,
        List<OrderItem> items, BigDecimal total
    ) {
        OrderView {
            items = List.copyOf(items);
        }
    }

    static String required(String input, String name) {
        if (input == null || input.isBlank()) {
            throw new IllegalArgumentException("Missing " + name);
        }
        return input.trim();
    }

    static CleanLine normalize(RawLine raw) {
        Objects.requireNonNull(raw, "raw");

        String orderId = required(raw.orderId(), "orderId");
        String customerId = required(raw.customerId(), "customerId");
        String lineId = required(raw.lineId(), "lineId");
        String productId = required(raw.productId(), "productId");
        String currency = required(raw.currency(), "currency");

        if (!"USD".equals(currency)) {
            throw new IllegalArgumentException("Unsupported currency");
        }

        int quantity = Integer.parseInt(
            required(raw.quantityText(), "quantity")
        );
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }

        // Không chấp nhận làm tròn ngầm đơn giá.
        BigDecimal price = new BigDecimal(
            required(raw.unitPriceText(), "unitPrice")
        ).setScale(2, RoundingMode.UNNECESSARY);

        if (price.signum() < 0) {
            throw new IllegalArgumentException("Negative unit price");
        }

        return new CleanLine(
            orderId, customerId, lineId,
            productId, quantity, price, currency
        );
    }

    static List<OrderView> buildOrders(List<RawLine> raw) {
        // 1. Chuẩn hóa dữ liệu. Ví dụ này fail-fast khi sai.
        List<CleanLine> clean = raw.stream()
            .map(FlatToNestedOrders::normalize)
            .toList();

        // 2. Dedup với khóa con ghép (orderId, lineId).
        Map<LineKey, CleanLine> unique = new LinkedHashMap<>();
        for (CleanLine line : clean) {
            LineKey key = new LineKey(line.orderId(), line.lineId());
            CleanLine old = unique.putIfAbsent(key, line);
            if (old != null && !old.equals(line)) {
                throw new IllegalStateException(
                    "Conflicting order line: " + key
                );
            }
        }

        // 3. Group các dòng theo khóa cha.
        Map<String, List<CleanLine>> grouped =
            unique.values().stream().collect(
                Collectors.groupingBy(
                    CleanLine::orderId,
                    TreeMap::new,
                    Collectors.toList()
                )
            );

        // 4. Dựng parent + children + derived total.
        return grouped.entrySet().stream()
            .map(entry -> {
                List<CleanLine> lines = entry.getValue();
                CleanLine first = lines.get(0);

                boolean conflict = lines.stream().anyMatch(line ->
                    !line.customerId().equals(first.customerId())
                        || !line.currency().equals(first.currency())
                );
                if (conflict) {
                    throw new IllegalStateException(
                        "Conflicting order header: " + entry.getKey()
                    );
                }

                List<OrderItem> items = lines.stream()
                    .sorted(Comparator.comparing(CleanLine::lineId))
                    .map(line -> {
                        BigDecimal amount = line.unitPrice()
                            .multiply(
                                BigDecimal.valueOf(line.quantity())
                            );
                        return new OrderItem(
                            line.lineId(), line.productId(),
                            line.quantity(), line.unitPrice(), amount
                        );
                    })
                    .toList();

                BigDecimal total = items.stream()
                    .map(OrderItem::lineTotal)
                    .reduce(BigDecimal.ZERO, BigDecimal::add)
                    .setScale(2);

                return new OrderView(
                    entry.getKey(), first.customerId(),
                    first.currency(), items, total
                );
            })
            .toList();
    }

    public static void main(String[] args) {
        List<RawLine> raw = List.of(
            new RawLine(
                "O-01", "C-01", "L-10",
                "SP-A", "2", "15.50", "USD"
            ),
            new RawLine(
                "O-01", "C-01", "L-20",
                "SP-B", "1", "8.00", "USD"
            ),
            new RawLine(
                "O-02", "C-02", "L-10",
                "SP-A", "3", "10.00", "USD"
            ),
            new RawLine(
                "O-01", "C-01", "L-10",
                "SP-A", "2", "15.50", "USD"
            )
        );

        List<OrderView> orders = buildOrders(raw);
        orders.forEach(order -> System.out.println(
            order.orderId() + ": "
            + order.items().size() + " item(s), total="
            + order.total() + " " + order.currency()
        ));
    }
}
~~~

Kết quả:

~~~text
O-01: 2 item(s), total=39.00 USD
O-02: 1 item(s), total=30.00 USD
~~~

### Giải thích từng bước

- **RawLine → CleanLine:** Kiểm tra dữ liệu và chuyển quantity, unitPrice sang kiểu phù hợp. Java BigDecimal giữ phép tính decimal theo độ chính xác đã quy định, khác với double.
- **LineKey:** Khóa ghép tránh trộn L-10 của hai đơn. Nếu cùng khóa có nội dung mâu thuẫn thì phát hiện thay vì bỏ lặng lẽ.
- **groupingBy + TreeMap:** Gom các dòng duy nhất theo orderId; TreeMap cho thứ tự orderId ổn định.
- **Kiểm tra header:** Các dòng thuộc cùng order không được mâu thuẫn customerId/currency.
- **sorted + map:** Sắp thứ tự item theo lineId, rồi tạo OrderItem với lineTotal = quantity × unitPrice.
- **reduce:** Cộng các lineTotal để tạo OrderView.total.
- **List.copyOf:** Sao chép danh sách item thành List không thể sửa qua các thao tác add/remove.

**Giới hạn minh họa:** Hàm trên dừng khi gặp bản ghi sai hoặc conflict. Trong pipeline sản xuất, lỗi dữ liệu có thể được chuyển vào quarantine; nhưng phải có chính sách cho việc một Order có dòng con lỗi, vì xuất bản phần còn lại như thể đầy đủ có thể làm sai total. Trường hợp cập nhật dòng hàng hợp lệ phải có version/eventId và logic upsert/retract; không mặc định mọi giá trị khác nhau cùng LineKey là lỗi vĩnh viễn.

Đơn hàng không có dòng con sẽ **không xuất hiện** nếu chỉ dựng từ bảng OrderLine. Muốn giữ Order rỗng, cần đưa bảng/sự kiện cha vào mô hình và áp quy tắc tạo danh sách rỗng.

## 6. Biến thể của flat-to-nested transformation

| Kiểu dữ liệu | Cấu trúc mong muốn | Cách xử lý |
| --- | --- | --- |
| Một–nhiều | Order → Items | Group theo khóa Order |
| Nhiều cấp | Category → Products → Variants | Group lồng nhau theo từng cấp |
| Nhiều–nhiều | User → Set roles | Dedup cặp userId, roleId |
| Dữ liệu dạng cây | Node → Children | Index theo nodeId, gắn parent |
| Pivot | Region → doanh thu các tháng | Group rồi map theo cột/tháng |
| Tổng hợp | Product → tổng số lượng | Group và reduce, có thể không cần nested |
| Enrichment | Item → thông tin Product | Join tham chiếu rồi map object |

### 6.1. Dữ liệu nhiều cấp

Cho đầu vào:

~~~text
regionId storeId productId quantity
R1       S1      P1        2
R1       S1      P2        3
R1       S2      P3        1
R2       S3      P1        4
~~~

Có thể dựng cây quan hệ:

~~~text
R1
  S1
    P1 (2)
    P2 (3)
  S2
    P3 (1)
R2
  S3
    P1 (4)
~~~

Nếu storeId chỉ duy nhất trong region, khóa cửa hàng phải là (regionId, storeId). Cần group theo vùng, sau đó group theo cửa hàng rồi map sản phẩm. Tổng của vùng có thể tính từ tổng của cửa hàng **nếu** mỗi dòng hàng đã được chuẩn hóa và không bị đếm trùng.

### 6.2. Dựng cây từ parentId

Một nguồn khác:

~~~text
nodeId parentId title
A      null     Root
B      A        Child B
C      A        Child C
D      B        Grandchild D
~~~

Cách dựng:

1. Tạo Map nodeId → Node, kiểm tra khóa nodeId duy nhất.
2. Gắn node có parentId vào danh sách children của parent đã biết.
3. Xác định root là node không có parentId.
4. Phát hiện parentId không tồn tại (*orphan*), tự tham chiếu hoặc chu kỳ A→B→A.
5. Kiểm tra yêu cầu đầu ra là **một cây** hay **rừng nhiều root**.

Không tự giả định dữ liệu parentId luôn tạo thành cây hợp lệ. Với cấu trúc quá sâu, thuật toán đệ quy có thể tràn stack; duyệt lặp và kiểm soát chu kỳ là lựa chọn phù hợp khi cần.

## 7. SQL JOIN có thể nhân bản dòng hàng

Nguồn phẳng thường là kết quả của SQL JOIN:

~~~sql
SELECT
    o.order_id,
    o.customer_id,
    o.currency,
    i.line_id,
    i.product_id,
    i.quantity,
    i.unit_price
FROM orders o
JOIN order_items i
  ON i.order_id = o.order_id;
~~~

Trong quan hệ 1–n, việc thông tin order lặp lại theo item là **bình thường**. Nhưng khi JOIN nhiều quan hệ một–nhiều độc lập, số dòng có thể tăng theo tích số lượng phần tử.

Ví dụ O-01 có **2 item** và **3 note**. JOIN orders → items → notes có thể trả **2 × 3 = 6 dòng** cho O-01. Nếu SUM giá trị item trực tiếp trên kết quả JOIN, tổng thực tế 39.00 có thể bị tính thành **117.00 USD**.

Cần:

- Biết rõ cardinality của từng JOIN và khóa ở mỗi cấp.
- Aggregate theo item trước khi JOIN với một bảng nhiều dòng khác, hoặc lấy từng danh sách con bằng những truy vấn riêng.
- Nếu dùng DISTINCT, xác định DISTINCT theo **khóa nghiệp vụ**, không áp lên toàn bộ hàng để che lỗi thiết kế JOIN.
- Kiểm tra tổng số **khóa item duy nhất** cùng với số dòng sau JOIN.
- Nếu dùng JSON_ARRAYAGG hay hàm dựng cấu trúc tại SQL engine, vẫn phải bảo đảm kiểm tra trùng và conflict trước khi xuất bản.

## 8. Flatten ngược bằng flatMap

Dữ liệu lồng nhau có thể được trải lại thành các dòng để export CSV hoặc đưa vào một hệ thống khác. Java Stream API cung cấp flatMap cho mục đích này.

Tiếp tục dùng các record ở phần 5:

~~~java
List<RawLine> flattened = orders.stream()
    .flatMap(order -> order.items().stream()
        .map(item -> new RawLine(
            order.orderId(),
            order.customerId(),
            item.lineId(),
            item.productId(),
            Integer.toString(item.quantity()),
            item.unitPrice().toPlainString(),
            order.currency()
        )))
    .toList();
~~~

Kết quả có **3 dòng hợp lệ duy nhất**, vì thông tin replay đã được bỏ trong quá trình dựng OrderView. Định dạng gốc, khoảng trắng, thứ tự nguồn và các bản lặp thường không tái tạo được. Hợp đồng round-trip nên yêu cầu bảo toàn **ý nghĩa của dữ liệu chuẩn hóa**, không phải bảo toàn từng byte đầu vào.

Một Order không có item sẽ không tạo ra dòng khi flatMap. Nếu cần round-trip giữ được Order rỗng, phải có biểu diễn riêng cho bảng cha hoặc một hợp đồng xuất dữ liệu có thể giữ phần tử rỗng.

Các phép đối soát phù hợp: tập khóa con sau flatten, thuộc tính từng item, tổng theo order, số order và currency. Nếu thứ tự không có ý nghĩa nghiệp vụ, so Map theo khóa thay vì dựa trên thứ tự List.

## 9. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Phòng tránh |
| --- | --- | --- |
| Dedup theo orderId | Mất item thứ hai của một đơn | Dedup theo khóa con |
| Group theo lineId | Trộn item giữa các đơn | Group theo khóa cha |
| Không kiểm tra customerId lặp | Chọn metadata cha sai | Validate mọi dòng trong nhóm |
| SUM trên JOIN nhiều bảng 1–n | Nhân giá trị tiền | Pre-aggregate hoặc tách nhánh JOIN |
| Giữ Double cho tiền | Sai số biểu diễn | BigDecimal hoặc số nguyên có scale |
| Coi update cùng LineKey là replay | Mất bản chỉnh sửa hợp lệ | Dùng eventId/version |
| Không xử lý orphan | Dòng con bị bỏ hoặc gắn sai cha | Quarantine, defer hoặc reject theo hợp đồng |
| Dùng HashMap rồi phụ thuộc thứ tự | Output không ổn định | Sort theo trường nghiệp vụ |
| Dùng chung List có thể sửa | Các Order ảnh hưởng lẫn nhau | Bản sao bất biến |
| Xuất Order quá sớm | Thiếu item đến muộn | Completion marker, provisional/final |
| Gom tất cả dòng vào RAM | Tràn bộ nhớ | Sort, partition, state store hoặc SQL |
| Không kiểm tra currency | Cộng tiền các đơn vị khác nhau | Group theo currency hoặc hợp đồng tỷ giá |

Điểm cần lưu ý: một output có vẻ hợp lý vẫn có thể sai. Ví dụ tổng hai đơn vẫn là 69.00 nhưng hai item bị gắn nhầm vào đơn khác. Do đó kiểm chứng **cấu trúc** quan trọng ngang kiểm chứng tổng số.

## 10. Batch: dựng cấu trúc trên snapshot hữu hạn

Trong batch, các bước điển hình:

1. **Chốt input:** File checksum, snapshot database hoặc phạm vi offset, schema version và cutoff.
2. **Parse + normalize:** Chuyển dữ liệu nguồn sang kiểu chuẩn, kiểm tra trường bắt buộc.
3. **Phân loại:** Accepted, filtered, replay, invalid, conflict thành các nhóm được định nghĩa không chồng nhau.
4. **Dedup + join:** Kiểm tra khóa con, metadata cha, bảng tham chiếu sản phẩm/khách hàng nếu có.
5. **Build:** Group theo khóa cha, dựng danh sách item và tính giá trị dẫn xuất.
6. **Validate:** Đối soát số parent/child, total, orphan, conflict và snapshot tham chiếu.
7. **Publish:** Ghi staging rồi replace/upsert theo batch hoặc khóa cha; không phát hành kết quả dở dang.
8. **Retry:** Cùng input và phiên bản quy tắc cho cùng output; không append một Order mới mỗi lần chạy lại.

Với dữ liệu rất lớn, groupingBy toàn bộ vào List trong RAM có thể không phù hợp. Có thể sắp xếp trước theo orderId và xử lý từng nhóm, dùng external sort, chia partition, hoặc thực hiện group trong engine dữ liệu.

Tuy nhiên, **kết thúc một nhóm quá sớm** có thể làm mất item nếu dữ liệu chưa được sắp theo khóa hoặc nguồn có bản ghi đến muộn. Kỹ thuật tối ưu bộ nhớ cần đi kèm bảo đảm về sự hoàn chỉnh của nhóm.

### ETL và ELT

- **ETL:** Worker Java biến dòng phẳng thành OrderView rồi ghi vào document store hay bảng phục vụ.
- **ELT:** Nạp raw phẳng vào warehouse/lakehouse, sau đó biến đổi bằng SQL hoặc engine tại đích thành bảng nested/curated.
- Hai cách đều phải kiểm chứng cùng hợp đồng về khóa, snapshot, join, xung đột và khả năng chạy lại.

## 11. Streaming: parent chưa hoàn chỉnh khi nhận dòng đầu

Xét dòng sự kiện đến tuần tự:

| Arrival | Sự kiện | Nội dung |
| --- | --- | --- |
| 09:00:01 | E1 | O-01 / L-10 = 31.00 |
| 09:00:05 | E2 | O-02 / L-10 = 30.00 |
| 09:00:11 | E3 | O-01 / L-20 = 8.00 |
| 09:00:15 | E1 replay | O-01 / L-10 = 31.00 |

Ở 09:00:01, Order O-01 chỉ có **một** item và total tạm 31.00. Sau E3, Order O-01 có **hai** item, total 39.00. Nếu hệ thống công bố bản đầu như dữ liệu cuối, người dùng sẽ thấy thiếu item.

Vì vậy cần:

- **Provisional output:** Bản trạng thái tạm, có thể được cập nhật.
- **Completion semantics:** Dựa trên OrderClosed, expectedLineCount, giao dịch nguồn hoàn tất hoặc cutoff/window có hợp đồng.
- **Event time:** Dùng khi nhóm sự kiện theo cửa sổ, phân biệt với processing time.
- **Watermark:** Ước lượng tiến độ event time để xử lý/chốt cửa sổ; watermark không chứng minh một Order đã nhận đủ mọi item.
- **Allowed lateness:** Định nghĩa thời hạn nhận event muộn và hành vi sửa bản đã phát.
- **State TTL:** Không giữ state vô hạn; nhưng TTL không được ngắn hơn khả năng replay/correction cần hỗ trợ.

### 11.1. State của một Order

Một processor theo khóa (tenantId, orderId) có thể lưu:

~~~text
State:
  customerId
  currency
  itemsByLineId
  latestVersion
  completionMarker
  lastUpdatedAt
~~~

Mỗi event cần được kiểm tra, khử trùng lặp theo eventId/phiên bản, rồi áp tác động đúng loại: thêm item, sửa item, xóa item. Nếu một item từ 31.00 được sửa thành 29.00, delta của Order là **−2.00**, không phải +29.00. Có thể tính lại toàn bộ total từ state item hoặc rút tác động cũ rồi cộng tác động mới; cả hai phải được kiểm chứng.

Nếu dùng state store và sink có khả năng upsert theo orderId + version, phát lại event không nên làm tăng tổng hoặc tạo bản trùng. Một sự kiện **LineDeleted** phải gỡ item khỏi danh sách và rút lineTotal đã ghi nhận.

### 11.2. Sai thứ tự và sự kiện đến muộn

Nếu LineUpdated version 3 đến trước LineCreated version 1, lựa chọn áp dụng phụ thuộc hợp đồng:

- Với **full after-image**, có thể giữ bản mới nhất theo version và chặn bản cũ.
- Với **delta/patch**, có thể phải chờ đủ sự kiện hoặc khôi phục snapshot phù hợp trước khi áp.
- Với **delete**, phải giữ tombstone/version đủ lâu để bản cũ không làm hồi sinh item đã xóa.

Không dùng thời điểm xử lý làm thứ tự phiên bản khi nguồn có version đáng tin cậy. Một event đến sau không có nghĩa nó là bản sửa mới hơn.

## 12. Phân tán, backpressure và khôi phục

### 12.1. Phân vùng theo khóa phù hợp

Nếu muốn dựng OrderView hoàn chỉnh, các item của cùng order cần đi tới nơi giữ state của order hoặc được gom lại có kiểm soát. Partition theo orderId thường phù hợp cho bước này.

Nếu partition theo productId trước rồi dựng Order, các item cùng đơn có thể nằm ở nhiều worker; cần **shuffle/repartition** về khóa cha. Với hệ đa tenant, có thể dùng khóa ghép (tenantId, orderId).

Một đơn chứa số lượng item rất lớn là **hot key**, có thể khiến một worker quá tải. Có thể xử lý từng phần và gộp sau, nhưng phải quy định cách duy trì thứ tự, giới hạn kích thước object và kiểm tra tính hoàn chỉnh.

### 12.2. Backpressure

Khi nguồn nhanh hơn sink, hàng đợi item hoặc số Order đang mở có thể tăng quá giới hạn RAM. Dùng buffer hữu hạn, giới hạn số tác vụ đồng thời, backpressure và đo:

- Số Order đang mở, số item trong state, kích thước nhóm lớn nhất.
- Độ trễ ingest → materialized → published.
- Số event đến muộn, dedup/replay, conflict và orphan.
- Thời gian và dung lượng checkpoint.
- Tỷ lệ lỗi sink, retry và số Order chưa thể final.

Khi một Order quá lớn, không được tự cắt danh sách items rồi công bố như thể đầy đủ. Có thể dùng phân trang hoặc đánh dấu không thể hoàn tất theo giới hạn hợp đồng.

### 12.3. Crash sau khi ghi sink

Một worker đã ghi Order O-01 total 39.00 rồi dừng trước khi xác nhận offset. E3 được phát lại khi worker khởi động lại:

- Nếu chỉ cộng thêm 8.00 vào total mà không kiểm tra event, sai thành 47.00.
- Nếu áp sự kiện có dedup/version phù hợp và upsert trạng thái theo orderId, kết quả cuối có thể giữ 39.00.
- Nếu sink append không có khóa, người tiêu dùng có thể thấy nhiều Order O-01.

Bảo đảm **exactly-once effect** phụ thuộc phối hợp giữa nguồn, state, checkpoint/offset và sink; chỉ kích hoạt checkpoint trong engine chưa đủ nếu sink bên ngoài không hỗ trợ ngữ nghĩa giao dịch/idempotent thích hợp.

## 13. Kiểm chứng phép dựng cấu trúc

### 13.1. Đối soát số lượng

Nếu mọi dòng được phân loại vào một nhóm độc lập:

\[
N_{\text{raw}} =
N_{\text{accepted unique}} +
N_{\text{replay}} +
N_{\text{invalid}} +
N_{\text{filtered}} +
N_{\text{conflict}}
\]

Với fixture ban đầu:

~~~text
4 raw = 3 accepted unique lines + 1 replay
2 distinct orders
~~~

Không lấy số dòng raw, số dòng JOIN hoặc số lineId duy nhất toàn hệ thống làm số thực thể cha.

### 13.2. Đối soát tổng tiền

\[
\sum_{\text{orders}} \mathrm{orderTotal}
=
\sum_{\text{unique valid lines}}(\mathrm{quantity}\times\mathrm{unitPrice})
\]

Với dữ liệu mẫu: **39.00 + 30.00 = 31.00 + 8.00 + 30.00 = 69.00 USD**. Phép đối soát phải theo cùng currency, phiên bản dữ liệu và chính sách xử lý hoàn tiền/điều chỉnh.

### 13.3. Bộ tình huống cần thử

| Kiểm thử | Kết quả mong đợi |
| --- | --- |
| Một Order một item | Tạo một Order, một child |
| Một Order nhiều item | Giữ đủ các child |
| Hai Order cùng lineId | Không trộn item |
| Replay cùng LineKey và payload | Chỉ tính một lần |
| Cùng LineKey, payload khác | Báo conflict hoặc xử lý theo version |
| Header cha mâu thuẫn | Không chọn ngẫu nhiên customer/currency |
| Sai quantity/unitPrice | Quarantine, không công bố dữ liệu sai |
| Thiếu parent | Chính sách orphan rõ ràng |
| JOIN nhiều quan hệ 1–n | Không làm nhân bản tiền/item |
| Thay đổi thứ tự input | Kết quả cấu trúc tương đương sau sort |
| Order rỗng | Không bị mất nếu contract yêu cầu giữ |
| LineUpdated / LineDeleted | Sửa total và list item đúng |
| Event đến muộn | Có cập nhật hoặc chính sách finality |
| Crash/replay | Không nhân đôi Order/total |
| Nhiều worker | Kết quả giống bản một worker với cùng cutoff |

**So cấu trúc chứ không chỉ so tổng.** Hai item có thể bị chuyển nhầm giữa các đơn nhưng tổng toàn hệ thống vẫn là 69.00. Hãy kiểm tra tập khóa cha, tập khóa con, thuộc tính item, total mỗi Order và số dòng lỗi.

## 14. Bài thực hành theo độ khó tăng dần

### Bài 1 — Chọn khóa và dựng sơ đồ

Dựa trên bảng đầu vào ở phần 1, xác định khóa Order, khóa Item và quan hệ một–nhiều. Tính bằng tay số Order, số Item hợp lệ, lineTotal và orderTotal.

**Đạt khi:** Giải thích được vì sao hai đơn được phép dùng cùng lineId và vì sao replay không tạo item mới.

### Bài 2 — Dùng Collections và Stream API

Hoàn thiện ví dụ Java; bổ sung thống kê replay. Thử thêm một dòng cùng (orderId, lineId) nhưng khác giá để kiểm tra conflict, và một dòng có orderId khác nhưng lineId trùng.

**Đạt khi:** Tập dữ liệu gốc cho O-01=39.00 và O-02=30.00; dữ liệu xung đột được phát hiện.

### Bài 3 — Dựng nhiều cấp và JOIN

Thêm bảng Product và Category, tạo Order → Items → ProductInfo. Cho một productId không tìm thấy; kiểm thử cách xử lý missing dimension. JOIN thêm bảng OrderNote nhiều dòng để quan sát row multiplication.

**Đạt khi:** Số item thực tế không tăng do JOIN bảng phụ và có chính sách rõ cho product chưa tồn tại.

### Bài 4 — Round-trip với flatMap

Chuyển OrderView trở lại danh sách dòng hàng chuẩn bằng flatMap, so tập khóa (orderId, lineId) và các thuộc tính trước–sau. Bổ sung một Order rỗng để xác định dữ liệu cần mang thêm.

**Đạt khi:** Giải thích được trường nào được bảo toàn, trường nào (bản lặp, khoảng trắng, Order rỗng) không tái dựng được nếu thiếu dữ liệu bổ sung.

### Bài 5 — Streaming state và sửa dữ liệu

Mô phỏng các item đến ở nhiều thời điểm, bản replay, một sự kiện LineUpdated và LineDeleted. Dựng state theo orderId và phát OrderView provisional/final bằng upsert có version.

**Đạt khi:** Kết quả sau sửa khớp batch dựng lại từ cùng log/snapshot, không cộng lại bản replay.

### Bài 6 — Phân tán và phục hồi

Partition dữ liệu theo orderId, thử làm chậm sink và dừng worker sau khi ghi nhưng trước khi xác nhận offset. Đo queue depth, state size, lag, retry và kiểm chứng sau restart.

**Đạt khi:** Cùng input/cutoff cho cấu trúc và total như bản một worker; không mất hoặc nhân đôi item.

## 15. Checklist trước khi xuất bản

- [ ] Đã nêu rõ mục đích và schema dữ liệu lồng nhau.
- [ ] Khóa cha, khóa con và phạm vi tenant được định nghĩa.
- [ ] Quan hệ một–nhiều, nhiều–nhiều hoặc nhiều cấp đã được kiểm tra.
- [ ] Có quy tắc chuẩn hóa khóa, kiểu dữ liệu, tiền tệ/đơn vị.
- [ ] Dedup theo đúng cấp và phân biệt replay với update/correction.
- [ ] Metadata cha lặp phải nhất quán; conflict và orphan có chính sách.
- [ ] Tránh nhân bản dòng khi JOIN nhiều bảng một–nhiều.
- [ ] Item và parent được sắp theo trường có nghĩa, không dựa thứ tự Map bất định.
- [ ] Các giá trị dẫn xuất như lineTotal/orderTotal có phép đối soát.
- [ ] Nếu cần flatten ngược, đã xác định các thông tin phải bảo toàn.
- [ ] Batch có snapshot/cutoff và cơ chế publish idempotent.
- [ ] Streaming có state, completion semantics, TTL và late event policy.
- [ ] Partition theo khóa phù hợp, có kiểm soát hot key và backpressure.
- [ ] Checkpoint/replay và sink phối hợp để không làm tăng total sai.
- [ ] Kiểm thử gồm dòng trùng, khóa xung đột, dữ liệu sai, JOIN nhân dòng và crash.

**Điểm cốt lõi:** Dựng cấu trúc mới từ dữ liệu phẳng là phép **khôi phục quan hệ nghiệp vụ** giữa các dòng chứ không đơn thuần chuyển List sang JSON. Java Collections và Stream API giúp normalize, dedup, group, map, join và reduce để tạo cấu trúc có phân cấp. Với batch, streaming hay phân tán, phải tiếp tục giữ hợp đồng về khóa, độ đầy đủ, thứ tự, trạng thái, lỗi và phục hồi để cấu trúc kết quả vừa dễ sử dụng vừa kiểm chứng được.
