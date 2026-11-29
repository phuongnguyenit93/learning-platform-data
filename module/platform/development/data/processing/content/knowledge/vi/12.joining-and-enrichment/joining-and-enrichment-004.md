# Quan hệ một–một, một–nhiều và nhiều–nhiều khi ghép

> **Ghép và làm giàu · DATA_PROCESSING** — Phép ghép (*join*) bổ sung thông tin từ nhiều nguồn vào một pipeline **chuẩn hóa → lọc → biến đổi → gom nhóm → tổng hợp**. Tuy nhiên, join không chỉ quyết định **trường nào xuất hiện** mà còn có thể thay đổi **số dòng và ý nghĩa của một dòng dữ liệu**. Để kết quả đúng trong Java Collections, Stream API, SQL, batch, streaming hoặc hệ thống phân tán, phải xác định quan hệ khóa là **một–một (1:1)**, **một–nhiều (1:N)**, **nhiều–một (N:1)** hay **nhiều–nhiều (N:M)** trước khi cộng tiền, đếm đơn hoặc xuất báo cáo.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **đơn vị bản ghi**, **khóa chính**, **khóa ngoại**, **khóa nghiệp vụ** và **cardinality** của một phép join.
2. Dự đoán số dòng của inner join, left join trên dữ liệu **1:1**, **1:N** và **N:M**, kể cả khi thiếu khóa hoặc có khóa tham chiếu trùng.
3. Phát hiện và ngăn lỗi **nhân doanh thu**, **đếm trùng**, **mất bản ghi sau inner join** và **nhân chéo hai tập con**.
4. Thiết kế biểu diễn một–nhiều với Java `Map<K,List<V>>` và nhiều–nhiều qua **bảng liên kết** (*bridge/junction table*) có khóa rõ ràng.
5. Viết ví dụ Java 17 sử dụng Collections, Stream API, `flatMap`, `groupingBy`, `toMap` và `BigDecimal` để ghép và kiểm chứng kết quả.
6. Giải thích khác biệt giữa join trên snapshot batch và join luồng sự kiện có state, event time, cửa sổ, watermark, replay và backpressure.

## 2. Join là gì và “số dòng” phụ thuộc vào điều gì?

Join kết hợp các bản ghi ở hai tập theo một **điều kiện khớp**. Ví dụ: `orders.customerId = customers.customerId` giúp gắn khu vực của khách vào mỗi đơn hàng.

- **Bên trái (left):** tập đơn hàng, một dòng đại diện một **đơn**.
- **Bên phải (right):** tập khách hàng, một dòng đại diện một **khách**.
- **Khóa ghép:** `customerId` xuất hiện ở cả hai phía.
- **Thuộc tính làm giàu:** `region` lấy từ bản ghi khách hàng.
- **Đơn vị đầu ra:** nếu khách hàng có một dòng duy nhất, mỗi đơn khớp tạo đúng một đơn đã làm giàu.

Một điều kiện `join` chỉ nói các bản ghi **có khóa bằng nhau**, chưa bảo đảm một khóa chỉ xuất hiện một lần trong mỗi tập. Nếu có hai dòng khách hàng cùng `customerId`, một đơn có thể tạo thành hai dòng sau join.

### 2.1. Cardinality không giống loại join

Có hai cách phân loại độc lập:

| Câu hỏi | Các trường hợp | Quy định điều gì? |
|---|---|---|
| **Cardinality** | 1:1, 1:N, N:1, N:M | Một khóa có bao nhiêu bản ghi ở mỗi phía? |
| **Kiểu join** | inner, left outer, right outer, full outer (tùy hệ thống) | Giữ hoặc bỏ các bản ghi **không khớp** như thế nào? |

Ví dụ **left join** trên quan hệ **1:N** vẫn có thể làm một đơn thành ba dòng, trong khi **inner join** trên quan hệ **1:1** có thể làm mất đơn không có bản ghi đối ứng. Hai chiều phân loại này không thay thế nhau.

### 2.2. Công thức số dòng ở từng khóa

Gọi `a(k)` là số dòng bên trái có khóa `k` và `b(k)` là số dòng bên phải có cùng khóa. Với **equality inner join** thông thường, số cặp kết quả tại khóa đó là:

\[
\operatorname{joinRows}(k)=a(k)\times b(k).
\]

Ví dụ:

| Khóa | Số dòng trái `a(k)` | Số dòng phải `b(k)` | Số dòng inner join |
|---|---:|---:|---:|
| C01 | 2 | 1 | 2 |
| C02 | 1 | 1 | 1 |
| C03 | 1 | 0 | 0 |
| C04 | 2 | 3 | 6 |

Tổng số dòng inner join là tổng các tích trên những khóa có match. Với **left outer join**, mỗi dòng trái **không khớp** sẽ còn một dòng đầu ra với cột bên phải là `NULL`; nếu khớp nhiều dòng, nó vẫn nở thành nhiều dòng.

Công thức trên giả định join theo một khóa bằng nhau với ngữ nghĩa so khớp đã xác định. SQL `NULL = NULL` không tạo match theo `=` thông thường; việc chuẩn hóa, so sánh khóa, collation và quy tắc thời gian có thể thay đổi tập cặp khớp.

## 3. Quan hệ một–một (1:1)

Hai bảng có quan hệ **1:1** khi mỗi bản ghi phía A liên hệ với **tối đa một** bản ghi phía B, và ngược lại. Ví dụ hợp đồng đơn giản:

- Bảng `orders`: mỗi `orderId` duy nhất.
- Bảng `receipts`: mỗi `orderId` xuất hiện **tối đa một** lần, đại diện hóa đơn/biên nhận cuối cùng của đơn.
- Có đơn chưa có biên nhận, nên ở chiều đơn → biên nhận quan hệ thực tế có thể là **0..1**, không mặc nhiên “chắc chắn một”.

```text
orders                   receipts
O-101 ────────────────>  O-101 / R-101
O-102 ────────────────>  O-102 / R-102
O-103                     (chưa có)
```

Nếu dùng **inner join**, `O-103` bị bỏ; nếu dùng **left join**, `O-103` được giữ với thông tin biên nhận vắng mặt. Có thể tạo lược đồ đầu ra `OrderWithOptionalReceipt` thể hiện biên nhận là tùy chọn.

### Ràng buộc quan trọng

Một quan hệ 1:1 đúng **không phải do chúng ta đặt tên như vậy**. Nó cần được bảo vệ bằng ràng buộc dữ liệu, ví dụ `UNIQUE(receipts.order_id)`, cùng ràng buộc định danh `orders.order_id`. Nếu chỉ có khóa ngoại mà không có tính duy nhất bên `receipts`, một đơn vẫn có thể match nhiều biên nhận.

Trong một ứng dụng Java dùng `Map<String,Receipt>`, map chỉ giữ một giá trị trên mỗi khóa; nếu đã có nhiều biên nhận khác nhau mà code dùng `(old,newValue)->old` để xây map, bản ghi bị bỏ **âm thầm**. Khi hợp đồng yêu cầu 1:1, nên **phát hiện và xử lý lỗi trùng khóa** thay vì chọn ngẫu nhiên.

## 4. Quan hệ một–nhiều (1:N) và nhiều–một (N:1)

Một đơn hàng có thể có nhiều dòng sản phẩm:

```text
order O-101 (một)
   ├── item L-1: PEN,  2 × 10000  = 20000
   └── item L-2: BOOK, 1 × 100000 = 100000

order O-102 (một)
   └── item L-1: BAG,  1 × 80000  = 80000
```

Ở đây:

- Từ `orders` sang `order_items`: **1:N**.
- Từ `order_items` sang `orders`: **N:1**.
- `order_items` thường cần khóa `(orderId,lineId)` nếu `lineId` chỉ duy nhất trong từng đơn.
- Một đơn có **0 dòng sản phẩm** có thể tồn tại theo một số trạng thái nghiệp vụ; làm inner join sẽ làm mất đơn đó.

### 4.1. Vì sao một–nhiều dễ làm nhân tiền?

Giả sử `orders.amount` đã là **tổng tiền cấp đơn**: đơn `O-101` có `amount=120000`. Nếu ghép với hai dòng sản phẩm:

| orderId | order.amount | lineId | item.lineAmount |
|---|---:|---|---:|
| O-101 | 120000 | L-1 | 20000 |
| O-101 | 120000 | L-2 | 100000 |

Sau join, nếu gọi `SUM(order.amount)` trên hai dòng, kết quả sai là `240000`. Nhưng nếu `SUM(item.lineAmount)`, ta được `120000` — trong điều kiện **các item có đủ, không bị trùng và cấu thành đúng tổng tiền đơn hàng**.

Phải xác định **grain (đơn vị dòng)** ở từng chặng:

| Chặng | Một dòng là gì? | Có thể cộng thuộc tính tiền nào? |
|---|---|---|
| `orders` trước join | Một đơn | `order.amount`, khi đơn duy nhất |
| `orders JOIN order_items` | Một dòng sản phẩm của một đơn | `item.lineAmount` nếu mỗi item duy nhất |
| `GROUP BY orderId` sau join | Một đơn đã tổng hợp từ items | Tổng `item.lineAmount`, đối soát với `order.amount` |
| `GROUP BY region` từ bảng đơn sạch | Một vùng | `SUM(order.amount)` từ tập **đơn** đã khử trùng |

**Quy tắc thực hành:** không cộng một trường số **cấp cha** sau khi cha đã bị nhân thành nhiều dòng con, trừ khi có logic phân bổ hoặc giảm trùng đúng hợp đồng.

### 4.2. Quan hệ đơn → khách hàng thường là N:1

Nhiều đơn có thể thuộc một khách, nhưng bảng khách chuẩn thường chỉ có một dòng cho mỗi `customerId` trong một snapshot. Nếu `customers` có khóa duy nhất, join đơn với khách sẽ **giữ nguyên số dòng của các đơn có match**.

Tuy nhiên, **N:1 về nghiệp vụ** không đảm bảo mọi bản ghi đều có match: `customerId=C99` có thể chưa tồn tại trong snapshot, dẫn đến mất dòng ở inner join. Vì vậy cần đo **matched** và **unmatched**, không chỉ đo tổng doanh thu cuối.

## 5. Quan hệ nhiều–nhiều (N:M) và bảng liên kết

Một đơn có thể dùng nhiều chương trình khuyến mại; một chương trình khuyến mại có thể áp dụng cho nhiều đơn. Đây là quan hệ **N:M**.

Thay vì nhét danh sách ID vào một trường rồi ghép khó kiểm soát, mô hình quan hệ thông thường dùng **bảng liên kết**:

```text
orders                       order_promotions                promotions
O-101 ───────────────┐       (O-101, P10)  ────────────────> P10
                     └─────> (O-101, P20)  ────────────────> P20
O-102 ─────────────────────> (O-102, P20)
O-103 ─────────────────────> (O-103, P10)
```

| orderId | promoId |
|---|---|
| O-101 | P10 |
| O-101 | P20 |
| O-102 | P20 |
| O-103 | P10 |

Khóa hợp lý của bảng liên kết trong ví dụ là `(orderId,promoId)`. Một hàng liên kết đại diện việc một khuyến mại áp dụng cho một đơn, **không đại diện một đơn mới**.

### 5.1. Chỉ số theo khuyến mại có thể chồng lấp

Giả sử ba đơn được chấp nhận có số tiền:

| orderId | amount | Các promo |
|---|---:|---|
| O-101 | 120000 | P10, P20 |
| O-102 | 80000 | P20 |
| O-103 | 50000 | P10 |

Nếu mỗi promo báo cáo **tổng doanh thu của các đơn có sử dụng promo đó**:

- `P10`: `120000 + 50000 = 170000`.
- `P20`: `120000 + 80000 = 200000`.
- Tổng hai chỉ số: `370000`, **lớn hơn** tổng doanh thu thực của ba đơn `250000`.

Đây chưa chắc là lỗi: báo cáo **doanh thu gắn với từng promo** có thể **đếm chồng lấp** vì `O-101` thuộc cả hai nhóm. Nhưng nếu công bố số `370000` như **tổng doanh thu không trùng** thì sai.

Muốn phân bổ không chồng lấp, phải có chính sách nghiệp vụ, ví dụ chia đều `O-101` cho hai promo: `60000` mỗi promo; khi đó `P10 = 60000 + 50000 = 110000`, `P20 = 60000 + 80000 = 140000` và tổng `250000`. Chia đều chỉ là **một quy tắc minh họa**; thực tế có thể dùng attribution theo thứ tự ưu tiên, tỷ trọng giảm giá hoặc quy định khác, kèm cách làm tròn và xử lý đơn không có promo.

### 5.2. Khi ghép hai nhánh con, xảy ra tích Descartes theo từng đơn

Đơn `O-101` có **2 dòng sản phẩm** và **2 liên kết promo**. Nếu cùng lúc join:

```text
orders
  JOIN order_items ON orders.id = order_items.order_id
  JOIN order_promotions ON orders.id = order_promotions.order_id
```

thì `O-101` tạo thành `2 × 2 = 4 dòng`:

| order | item | promo | item.lineAmount |
|---|---|---|---:|
| O-101 | L-1 | P10 | 20000 |
| O-101 | L-1 | P20 | 20000 |
| O-101 | L-2 | P10 | 100000 |
| O-101 | L-2 | P20 | 100000 |

Tổng `item.lineAmount` của bốn dòng là `240000`, gấp đôi tiền sản phẩm thực tế của `O-101`. Đây là **fan-out do ghép hai tập con độc lập**, thường bị nhầm thành lỗi của phép `SUM`.

**Giải pháp đúng phụ thuộc câu hỏi**: nếu cần doanh thu theo khu vực, hãy tổng hợp ở **cấp đơn hoặc cấp dòng sản phẩm duy nhất**, tránh ghép nhánh promo không cần thiết; nếu cần doanh thu attribution cho từng promo, hãy dùng quy tắc phân bổ rõ ràng **trước khi** tổng hợp.

## 6. So sánh loại join và hành vi khi không có match

| Loại join | Dòng trái không match | Dòng phải không match | Tình huống điển hình |
|---|---|---|---|
| **Inner join** | Bị loại | Bị loại | Chỉ tính đơn có khách hàng hợp lệ |
| **Left outer join** | Được giữ với trường phải `NULL` | Không giữ riêng | Giữ mọi đơn, dù chưa có biên nhận |
| **Right outer join** | Không giữ riêng | Được giữ với trường trái `NULL` | Giữ mọi bản ghi bên phải (tùy yêu cầu) |
| **Full outer join** | Được giữ | Được giữ | Đối soát hai nguồn, tìm bản không khớp cả hai phía |
| **Semi join / EXISTS** | Giữ tối đa một lần nếu có match | Không bổ sung dòng phải | Lọc đơn có ít nhất một promo, **không nhân đơn** |
| **Anti join / NOT EXISTS** | Giữ nếu không có match | Không bổ sung dòng phải | Tìm đơn thiếu biên nhận/khách tham chiếu |

Không phải Java Stream API có sẵn toàn bộ các loại join này; có thể dùng `Map`, `Set`, `flatMap` và `Optional` để triển khai trong bộ nhớ. Đối với dữ liệu lớn, SQL/engine chuyên dụng thường phù hợp hơn vì có optimizer, index, khả năng streaming hoặc join phân tán.

### Tránh hiểu sai `COUNT(*)` sau left join

Khi left join một đơn không có item, SQL vẫn có **một dòng đầu ra** đại diện đơn đó, với trường item `NULL`. Vì vậy:

- `COUNT(*)` đếm dòng đầu ra của join, bao gồm dòng không có item.
- `COUNT(item.line_id)` chỉ đếm dòng có ID item không `NULL`.
- `COUNT(DISTINCT order.order_id)` đếm số đơn phân biệt, nhưng **không tự bảo vệ `SUM(order.amount)`** khỏi nhân bản.

Khác biệt giữa `COUNT(*)`, `COUNT(nonNullColumn)` và `COUNT(DISTINCT key)` là điều phải công bố trong hợp đồng báo cáo.

## 7. Quy trình thiết kế join an toàn

```mermaid
flowchart LR
    A["Xác định grain<br/>và khóa mỗi nguồn"] --> B["Chuẩn hóa + validate<br/>khóa, kiểu, trạng thái"]
    B --> C["Kiểm tra duy nhất<br/>và version"]
    C --> D["Xác nhận cardinality<br/>1:1, 1:N, N:M"]
    D --> E["Chọn inner/outer/<br/>semi/anti join"]
    E --> F["Ghi matched, unmatched,<br/>fan-out, duplicate keys"]
    F --> G["Chọn grain tổng hợp"]
    G --> H["Đối soát số dòng,<br/>số đơn, số tiền"]
```

Các bước cần trả lời bằng **hợp đồng dữ liệu**, không chỉ bằng tên trường:

1. **Bản ghi đại diện cho điều gì?** Một đơn, một dòng sản phẩm, một sự kiện, một phiên bản khách hàng hay một liên kết?
2. **Khóa nào đủ để phân biệt bản ghi?** `orderId`, `(orderId,lineId)`, `eventId`, `(customerId,validFrom)`...?
3. **Khóa có duy nhất thật không?** Có ràng buộc ở database hay kiểm tra trong pipeline trước join?
4. **Thời điểm tham chiếu là lúc nào?** Join với snapshot hiện tại hay lịch sử có hiệu lực lúc giao dịch xảy ra?
5. **Khi không có match, bản ghi sẽ ra sao?** Bỏ, cách ly, gắn `UNKNOWN`, hoặc giữ với giá trị tùy chọn?
6. **Một match có thể tạo nhiều dòng không?** Nếu có, trường số nào được phép cộng và nhóm nào có thể chồng lấp?
7. **Nếu retry, có nhân đôi join hoặc ghi sink không?** Phải giữ ID, version và chính sách ghi lại.
8. **Kiểm chứng bằng gì?** Số bản ghi trái/phải, số khóa duy nhất, match, unmatched, fan-out trung bình/tối đa, tổng tiền đúng grain.

## 8. Ví dụ Java 17: ba kiểu quan hệ trong cùng một pipeline

Ta xây dựng một tập dữ liệu minh họa:

- `Order`: một dòng cấp đơn chứa tổng `amount`.
- `Customer`: một dòng trên mỗi `customerId`; join `Order → Customer` là **N:1**.
- `Receipt`: tối đa một dòng cho mỗi `orderId`; join `Order ↔ Receipt` là **0..1/1:1 từng phần**.
- `Item`: nhiều dòng trên mỗi đơn; join `Order → Item` là **1:N**.
- `OrderPromo`: bảng liên kết `(orderId,promoId)`; tạo quan hệ **N:M** giữa đơn và promo.

**Hợp đồng:** tính doanh thu đơn `PAID` có khu vực tham chiếu; `Order.amount` là tiền đã được đối soát từ các item cho ví dụ; mỗi ID đơn, khách, biên nhận và cặp liên kết là duy nhất đúng phạm vi. Trong môi trường thật cần thêm bước parse/normalize/validate, chọn phiên bản và dòng cách ly trước code dưới đây.

### 8.1. Đoạn mã Java 17 độc lập

```java
import java.math.BigDecimal;
import java.util.*;
import java.util.function.Function;
import java.util.stream.Collectors;

public class JoinCardinalityDemo {
    record Order(String orderId, String customerId,
                 String status, BigDecimal amount) {}
    record Customer(String customerId, String region) {}
    record Receipt(String orderId, String receiptNo) {}
    record Item(String orderId, String lineId, String sku,
                int quantity, BigDecimal unitPrice) {
        BigDecimal lineAmount() {
            return unitPrice.multiply(BigDecimal.valueOf(quantity));
        }
    }
    record OrderPromo(String orderId, String promoId) {}
    record EnrichedOrder(Order order, String region) {}
    record PromoShare(String promoId, String orderId,
                      BigDecimal orderAmount) {}

    record Totals(long orderCount, BigDecimal revenue) {
        static Totals add(Totals a, Totals b) {
            return new Totals(
                Math.addExact(a.orderCount(), b.orderCount()),
                a.revenue().add(b.revenue()));
        }
    }

    static BigDecimal amount(String value) {
        return new BigDecimal(value);
    }

    static BigDecimal sum(Collection<BigDecimal> amounts) {
        return amounts.stream()
            .reduce(BigDecimal.ZERO, BigDecimal::add);
    }

    public static void main(String[] args) {
        List<Order> orders = List.of(
            new Order("O-101", "C01", "PAID", amount("120000")),
            new Order("O-102", "C02", "PAID", amount("80000")),
            new Order("O-103", "C01", "PAID", amount("50000")),
            new Order("O-104", "C99", "PAID", amount("40000")),
            new Order("O-105", "C03", "CANCELLED", amount("60000"))
        );
        List<Customer> customers = List.of(
            new Customer("C01", "Bắc"),
            new Customer("C02", "Nam"),
            new Customer("C03", "Trung")
        );
        List<Receipt> receipts = List.of(
            new Receipt("O-101", "R-101"),
            new Receipt("O-102", "R-102"),
            new Receipt("O-104", "R-104")
        );
        List<Item> items = List.of(
            new Item("O-101", "L-1", "PEN", 2, amount("10000")),
            new Item("O-101", "L-2", "BOOK", 1, amount("100000")),
            new Item("O-102", "L-1", "BAG", 1, amount("80000")),
            new Item("O-103", "L-1", "BOOK", 1, amount("50000")),
            new Item("O-104", "L-1", "PEN", 2, amount("20000")),
            new Item("O-105", "L-1", "MUG", 1, amount("60000"))
        );
        List<OrderPromo> bridges = List.of(
            new OrderPromo("O-101", "P10"),
            new OrderPromo("O-101", "P20"),
            new OrderPromo("O-102", "P20"),
            new OrderPromo("O-103", "P10")
        );

        // Kiểm tra khóa cần duy nhất trước khi build Map.
        if (orders.stream().map(Order::orderId).distinct().count()
                != orders.size()) {
            throw new IllegalStateException("DUPLICATE_ORDER_ID");
        }
        if (bridges.stream().distinct().count() != bridges.size()) {
            throw new IllegalStateException("DUPLICATE_BRIDGE_PAIR");
        }
        record ItemKey(String orderId, String lineId) {}
        if (items.stream()
                .map(x -> new ItemKey(x.orderId(), x.lineId()))
                .distinct().count() != items.size()) {
            throw new IllegalStateException("DUPLICATE_ITEM_KEY");
        }

        // toMap không có merge function: khóa khách/biên nhận trùng
        // sẽ bị phát hiện thay vì âm thầm bỏ một dòng.
        Map<String, Customer> customerById = customers.stream()
            .collect(Collectors.toMap(
                Customer::customerId, Function.identity()));
        Map<String, Receipt> receiptByOrder = receipts.stream()
            .collect(Collectors.toMap(
                Receipt::orderId, Function.identity()));

        Map<String, List<Item>> itemsByOrder = items.stream()
            .collect(Collectors.groupingBy(Item::orderId));
        Map<String, List<OrderPromo>> promosByOrder = bridges.stream()
            .collect(Collectors.groupingBy(OrderPromo::orderId));

        List<Order> paid = orders.stream()
            .filter(order -> order.status().equals("PAID"))
            .toList();

        // N:1 Order -> Customer; inner join: một Order sinh 0 hoặc 1 dòng.
        List<EnrichedOrder> matched = paid.stream()
            .flatMap(order -> Optional.ofNullable(
                    customerById.get(order.customerId()))
                .map(customer ->
                    new EnrichedOrder(order, customer.region()))
                .stream())
            .toList();

        List<String> unmatched = paid.stream()
            .filter(order ->
                !customerById.containsKey(order.customerId()))
            .map(Order::orderId)
            .toList();

        Map<String, Totals> byRegion = matched.stream().collect(
            Collectors.toMap(
                EnrichedOrder::region,
                row -> new Totals(1, row.order().amount()),
                Totals::add,
                TreeMap::new
            )
        );

        // 1:1 từng phần: kiểm tra biên nhận trên các đơn đã match khách.
        long receiptMatched = matched.stream()
            .filter(row ->
                receiptByOrder.containsKey(row.order().orderId()))
            .count();
        long receiptMissing = matched.size() - receiptMatched;

        // 1:N Order -> Item: nên SUM(item.lineAmount),
        // KHÔNG SUM(order.amount) trên các dòng đã nhân.
        List<Item> matchedItems = matched.stream()
            .flatMap(row -> itemsByOrder
                .getOrDefault(row.order().orderId(), List.of())
                .stream())
            .toList();
        BigDecimal itemRevenue = sum(matchedItems.stream()
            .map(Item::lineAmount).toList());

        // N:M Order -> Promo qua bridge: một đơn có thể xuất hiện nhiều lần.
        List<PromoShare> promoRows = matched.stream()
            .flatMap(row -> promosByOrder
                .getOrDefault(row.order().orderId(), List.of())
                .stream()
                .map(link -> new PromoShare(
                    link.promoId(),
                    row.order().orderId(),
                    row.order().amount())))
            .toList();

        // Đây là doanh thu của các đơn CÓ promo, có chồng lấp giữa promo.
        Map<String, Totals> byPromo = promoRows.stream().collect(
            Collectors.toMap(
                PromoShare::promoId,
                row -> new Totals(1, row.orderAmount()),
                Totals::add,
                TreeMap::new
            )
        );

        BigDecimal repeatedOrderRevenue = sum(promoRows.stream()
            .map(PromoShare::orderAmount).toList());

        // Phản ví dụ: ghép đồng thời 2 nhánh con (items x promos).
        List<BigDecimal> crossChildAmounts = matched.stream()
            .flatMap(row -> itemsByOrder
                .getOrDefault(row.order().orderId(), List.of())
                .stream()
                .flatMap(item -> promosByOrder
                    .getOrDefault(row.order().orderId(), List.of())
                    .stream()
                    .map(promo -> item.lineAmount())))
            .toList();
        BigDecimal repeatedLineRevenue = sum(crossChildAmounts);

        System.out.printf(
            "rawOrders=%d paidOrders=%d customerMatched=%d " +
            "customerUnmatched=%d regions=%d%n",
            orders.size(), paid.size(), matched.size(),
            unmatched.size(), byRegion.size()
        );

        byRegion.forEach((region, total) ->
            System.out.printf(
                "REGION %s orders=%d revenue=%s%n",
                region, total.orderCount(),
                total.revenue().toPlainString()));

        System.out.printf(
            "ONE_TO_ONE_RECEIPT matched=%d missing=%d%n",
            receiptMatched, receiptMissing);

        System.out.printf(
            "ONE_TO_MANY_ITEMS lines=%d itemRevenue=%s%n",
            matchedItems.size(), itemRevenue.toPlainString());

        System.out.printf(
            "MANY_TO_MANY_PROMO rows=%d repeatedOrderRevenue=%s%n",
            promoRows.size(), repeatedOrderRevenue.toPlainString());

        System.out.printf(
            "CROSS_CHILDREN rows=%d repeatedLineRevenue=%s%n",
            crossChildAmounts.size(), repeatedLineRevenue.toPlainString());

        byPromo.forEach((promoId, total) ->
            System.out.printf(
                "PROMO %s orders=%d gross=%s%n",
                promoId, total.orderCount(),
                total.revenue().toPlainString()));

        unmatched.forEach(id ->
            System.out.println("UNMATCHED_CUSTOMER " + id));
    }
}
```

### 8.2. Kết quả dự kiến

```text
rawOrders=5 paidOrders=4 customerMatched=3 customerUnmatched=1 regions=2
REGION Bắc orders=2 revenue=170000
REGION Nam orders=1 revenue=80000
ONE_TO_ONE_RECEIPT matched=2 missing=1
ONE_TO_MANY_ITEMS lines=4 itemRevenue=250000
MANY_TO_MANY_PROMO rows=4 repeatedOrderRevenue=370000
CROSS_CHILDREN rows=6 repeatedLineRevenue=370000
PROMO P10 orders=2 gross=170000
PROMO P20 orders=2 gross=200000
UNMATCHED_CUSTOMER O-104
```

**Đọc kết quả theo grain:**

- **5 đơn nguồn**, gồm **4 đơn `PAID`**. `O-105` bị lọc theo nghiệp vụ.
- **3 đơn `PAID` match khách hàng**, `O-104` thiếu `C99` nên không vào báo cáo vùng: `120000+80000+50000=250000`.
- **Bắc** có `O-101` và `O-103` → `170000`; **Nam** có `O-102` → `80000`.
- Trong 3 đơn đã match khách hàng, 2 đơn có biên nhận (`O-101`, `O-102`), còn `O-103` không có.
- 3 đơn có **4 dòng sản phẩm**: `O-101` hai dòng, `O-102` một dòng, `O-103` một dòng. `SUM(item.lineAmount)=250000`, khớp `SUM(order.amount)` trong tập mẫu.
- Khi ghép promo, `O-101` xuất hiện hai lần; `SUM(order.amount)` trên **4 dòng promo** cho `370000`, nhưng **doanh thu đơn độc lập** vẫn `250000`.
- Khi ghép **cả items lẫn promos**, `O-101` tạo 4 dòng thay vì 2; toàn bộ kết quả có **6 dòng** và phép `SUM(item.lineAmount)` sai thành `370000`.
- Theo promo: `P10=170000` và `P20=200000` là **doanh thu có liên quan tới mỗi promo** (có chồng lấp), **không** được cộng lại và gọi là tổng doanh thu không trùng.

Code giữ dữ liệu trong `List` để minh họa rõ số dòng. Với đầu vào lớn, nên tránh phát sinh toàn bộ các dòng fan-out khi kết quả chỉ cần nhóm ở cấp đơn.

### 8.3. Kiểm chứng theo các đẳng thức

```text
rawOrders = paidOrders + cancelledOrders
          = 4 + 1 = 5

paidOrders = customerMatched + customerUnmatched
           = 3 + 1 = 4

SUM(byRegion.orderCount) = customerMatched = 3
SUM(byRegion.revenue) = 170000 + 80000 = 250000

matchedOrderAmount = 120000 + 80000 + 50000 = 250000
matchedItemAmount  = 20000 + 100000 + 80000 + 50000 = 250000

matchedOrders = receiptMatched + receiptMissing
              = 2 + 1 = 3

matchedItems = 2 + 1 + 1 = 4
promoRows = 2 + 1 + 1 = 4
crossRows = 2*2 + 1*1 + 1*1 = 6

promoGross(P10) + promoGross(P20) = 170000 + 200000 = 370000
370000 - 250000 = 120000  (O-101 được ghi vào hai promo)
```

Các bất biến này được xây trên **định nghĩa cụ thể của ví dụ**: khách hàng và biên nhận có khóa duy nhất, mỗi item có khóa `(orderId,lineId)`, mỗi bridge có khóa `(orderId,promoId)`. Nếu điều kiện đó không đúng, cần xem lại công thức đối soát thay vì cố coi `SUM` sau join là chính xác.

## 9. SQL: chọn đúng grain trước khi tổng hợp

### 9.1. Làm giàu đơn bằng bảng khách hàng N:1

```sql
SELECT
    o.order_id,
    o.customer_id,
    c.region,
    o.amount
FROM orders AS o
JOIN customers AS c
    ON c.customer_id = o.customer_id
WHERE o.status = 'PAID';
```

Đoạn này giữ một dòng trên mỗi đơn `PAID` **khớp khách** chỉ khi `customers.customer_id` là duy nhất. Nếu cần giữ đơn thiếu khách để đối soát:

```sql
SELECT
    o.order_id,
    o.customer_id,
    c.region
FROM orders AS o
LEFT JOIN customers AS c
    ON c.customer_id = o.customer_id
WHERE o.status = 'PAID';
```

Tập `c.region IS NULL` có thể bao gồm hai tình huống: **không có khách khớp** hoặc **khách khớp nhưng region chính nó NULL**. Để kiểm tra thiếu match chính xác, hãy kiểm tra một cột khóa bên phải đã biết `NOT NULL`, ví dụ `c.customer_id IS NULL`, chứ không mặc định `region IS NULL` đồng nghĩa không khớp.

### 9.2. Tổng hợp một–nhiều trước khi nối vào bảng cha

Nếu muốn kiểm tra tổng dòng sản phẩm theo đơn, hãy **nhóm trước ở khóa `order_id`**:

```sql
WITH item_totals AS (
    SELECT
        order_id,
        COUNT(*) AS item_rows,
        SUM(quantity * unit_price) AS item_amount
    FROM order_items
    GROUP BY order_id
)
SELECT
    o.order_id,
    o.amount AS order_amount,
    t.item_rows,
    t.item_amount
FROM orders AS o
LEFT JOIN item_totals AS t
    ON t.order_id = o.order_id;
```

Ở đây, `item_totals` có **tối đa một dòng trên mỗi `order_id`**, nên phép join trở lại cấp đơn sẽ không làm nhân số tiền đơn. Một đơn không có items trả `t.item_rows=NULL`; nếu nghiệp vụ muốn hiển thị 0, có thể dùng `COALESCE(t.item_rows,0)` sau khi đã phân biệt “chưa có dữ liệu” và “thực sự có 0 item”.

### 9.3. N:M qua bảng bridge: đếm đơn phân biệt và tránh link trùng

```sql
WITH eligible_orders AS (
    SELECT o.order_id, o.amount
    FROM orders AS o
    JOIN customers AS c
      ON c.customer_id = o.customer_id
    WHERE o.status = 'PAID'
),
unique_links AS (
    SELECT DISTINCT order_id, promo_id
    FROM order_promotions
)
SELECT
    b.promo_id,
    COUNT(*) AS participating_orders,
    SUM(o.amount) AS gross_associated_revenue
FROM eligible_orders AS o
JOIN unique_links AS b
  ON b.order_id = o.order_id
GROUP BY b.promo_id;
```

Ở ví dụ, `eligible_orders` có duy nhất một dòng trên mỗi `order_id`; nếu không, phải xử lý trùng/phiên bản **trước** khi tính. `unique_links` loại bản sao của **cặp liên kết** nhằm tránh nhân thêm dòng vô ý, nhưng không được dùng `DISTINCT` như một cách che giấu xung đột dữ liệu mà chưa điều tra.

Kết quả của mỗi promo là doanh thu **có liên quan** tới các đơn dùng promo đó, không phải doanh thu được phân bổ độc quyền. `COUNT(DISTINCT order_id)` hữu ích nếu một phép join khác có thể sinh nhiều dòng trên mỗi đơn, nhưng **không sửa được** `SUM(amount)` bị nhân trùng; muốn tổng hợp không chồng lấp phải thay đổi grain hoặc quy tắc phân bổ.

### 9.4. Semi join và anti join tránh fan-out không cần thiết

Nếu chỉ hỏi “đơn nào có ít nhất một promo?”, dùng `EXISTS` thay vì join nhiều link rồi `DISTINCT`:

```sql
SELECT o.order_id, o.amount
FROM orders AS o
WHERE o.status = 'PAID'
  AND EXISTS (
      SELECT 1
      FROM order_promotions AS p
      WHERE p.order_id = o.order_id
  );
```

Nếu muốn “đơn nào chưa có biên nhận?”, có thể dùng `NOT EXISTS` tương ứng. Hai kiểu truy vấn này phù hợp khi mục tiêu là **lọc tồn tại/không tồn tại**, không phải lấy từng bản ghi con.

## 10. Thiết kế mô hình dữ liệu để tránh lỗi join

### 10.1. Khóa phải đúng với đơn vị dữ liệu

| Tập dữ liệu | Grain | Khóa được đề xuất trong ví dụ |
|---|---|---|
| `orders` | Một trạng thái hiện hành của đơn | `orderId` |
| `customers` | Một khách trong snapshot | `customerId` |
| `receipts` | Tối đa một biên nhận cuối cho mỗi đơn | `orderId`, kèm định danh biên nhận |
| `order_items` | Một dòng sản phẩm của một đơn | `(orderId,lineId)` |
| `order_promotions` | Một cặp đơn–khuyến mại | `(orderId,promoId)` |
| `region_revenue` | Một vùng trong kỳ báo cáo | `(reportDate,region)` |

Nếu dữ liệu khách hàng có lịch sử nhiều phiên bản, `customerId` không còn duy nhất trong bảng lịch sử. Có thể dùng `(customerId,validFrom)` để định danh phiên bản, nhưng join phải có **điều kiện thời gian hiệu lực** chứ không được chỉ nối bằng ID.

### 10.2. Null và khóa không khớp

Đừng xử lý mọi `null` bằng cách gán `"UNKNOWN"` tùy tiện:

- `customerId=null`: không biết khách nào; không thể join xác định.
- `customerId=C99` nhưng thiếu khách trong snapshot: có khóa nhưng **unmatched**.
- Khách match nhưng `region=null`: có bản tham chiếu nhưng thuộc tính làm giàu **thiếu**.
- Một đơn không có item có thể là trạng thái hợp lệ hoặc là dữ liệu đồng bộ chưa hoàn tất; cần chính sách riêng.

Những tình huống này có thể đi tới luồng **quarantine**, danh sách chờ cập nhật tham chiếu hoặc nhóm `UNKNOWN` tùy nghiệp vụ, nhưng phải ghi mã lý do và ảnh hưởng đến báo cáo.

### 10.3. Chuẩn hóa khóa trước khi join

`" c01 "` và `"C01"` có thể được coi là cùng một mã nếu hệ thống công bố quy tắc `strip().toUpperCase(Locale.ROOT)`. Hãy áp dụng nhất quán **ở cả hai phía** trước khi xây map/partition, tránh tỷ lệ unmatched giả tạo.

Nhưng việc chuẩn hóa không được làm **gộp hai thực thể khác nhau**: một hệ thống có mã phân biệt chữ hoa/thường không nên tự động `toUpperCase`. Nếu hai ID thô khác nhau sau chuẩn hóa trở thành cùng khóa, cần phân biệt bản sao thực sự với xung đột khóa.

## 11. Batch: join trên snapshot, đo độ nở và chạy lại an toàn

Trong batch, dữ liệu thường đến từ file hoặc cơ sở dữ liệu theo một thời kỳ. Quy trình hữu ích:

1. Chốt `sourceSnapshotId`, `referenceSnapshotId` và `contractVersion` để lần chạy sau biết đang join những dữ liệu nào.
2. Chuẩn hóa và kiểm tra khóa từng nguồn; xác minh uniqueness đúng grain trước join.
3. Đo số dòng nguồn, số khóa phân biệt và phân phối **số bản ghi trên mỗi khóa**.
4. Chọn join type và chính sách khi thiếu match, dữ liệu lỗi hoặc bảng tham chiếu có nhiều phiên bản.
5. Sau join, kiểm tra **matched left records**, **unmatched left records**, **joined row count**, **fan-out ratio** và số lượng khóa bị nhân.
6. Tổng hợp ở đúng grain; không cộng tiền cấp cha nếu join đã biến nó thành nhiều dòng con.
7. Ghi đầu ra bằng khóa duy nhất/snapshot version để chạy lại không nhân bản.

Với dữ liệu lớn, tạo `Map<String,List<Item>>` như demo có thể tốn heap theo số dòng con. Database join với index, external sort/merge join, hash join có memory budget hoặc distributed engine có thể phù hợp hơn. **Pushdown filter** như `status='PAID'` giúp giảm dữ liệu phải join, nhưng chỉ được áp dụng khi không làm mất những bản ghi mà nghiệp vụ vẫn cần kiểm tra chất lượng/đối soát.

### Khi join một file 100 GB với bảng tham chiếu nhỏ

Có thể tải bảng tham chiếu nhỏ thành một `Map` read-only dùng chung, rồi đọc file lớn theo chunk hoặc stream, mỗi bản ghi tra cứu một lần. Cách này tương tự **broadcast lookup join**. Tuy nhiên:

- Bảng tham chiếu phải vừa bộ nhớ và có khóa đúng.
- Phiên bản bảng phải đủ nhất quán; tải lại map giữa chừng có thể làm cùng kỳ báo cáo dùng hai định nghĩa khu vực.
- Nếu một khóa phải có **nhiều bản ghi con**, dùng `Map<K,List<V>>` hoặc một nguồn join thích hợp; `Map<K,V>` đơn không thể biểu diễn đầy đủ 1:N.
- Nếu lookup phải gọi API mỗi dòng, có thể gặp N+1 I/O và rate limit; cần cache/batch fetch/snapshot có chính sách nhất quán.

## 12. Streaming: join trạng thái và ràng buộc thời gian

Join trong streaming phức tạp hơn join hai collection cố định, vì dữ liệu có thể **đến trễ, cập nhật, không có thứ tự tổng thể và tiếp tục đến vô hạn**.

### 12.1. Stream–table join: sự kiện với trạng thái tham chiếu

Ví dụ mỗi `OrderPaid` từ Kafka được làm giàu bằng vùng của khách hàng. Nếu bảng khách hàng có thể thay đổi, cần trả lời:

- Lấy **vùng hiện tại tại thời điểm xử lý** hay **vùng có hiệu lực lúc đơn được tạo**?
- Nếu sự kiện `OrderPaid` đến trước khi có bản ghi `CustomerCreated`, chờ, bỏ, cách ly hay phát bản kết quả tạm?
- Nếu vùng của khách thay đổi từ Bắc sang Nam, các đơn lịch sử có bị cập nhật lại báo cáo không?
- Nếu có hai phiên bản khách hàng cùng lúc trong state, tiêu chí chọn bản nào là đúng?

Nếu yêu cầu lịch sử, có thể cần **temporal/as-of join**: dùng `customerId` và khoảng hiệu lực, ví dụ `validFrom ≤ order.occurredAt < validTo`. Phải bảo đảm khoảng hiệu lực **không chồng lấn cho cùng khách**, nếu không một đơn có thể match nhiều phiên bản và nhân doanh thu. Engine có thể có semantics riêng cho temporal join; không suy ra khả năng này chỉ từ tên “stream–table join”.

### 12.2. Stream–stream join: cửa sổ và state hai phía

Khi join hai luồng, ví dụ `OrderCreated` với `PaymentCaptured`, hai sự kiện có thể đến ở thứ tự khác nhau. Hệ thống thường cần **giữ state từ hai bên** cho đến khi có match trong phạm vi thời gian do nghiệp vụ xác định.

```text
OrderCreated: orderId=O-101 at 09:00
PaymentCaptured: orderId=O-101 at 09:03

Join key: orderId
Join time condition: ví dụ paymentTime trong [orderTime, orderTime+10 phút]
```

Một điều kiện khóa bằng nhau **không đủ** để giới hạn state và số match: nếu cùng `orderId` có nhiều sự kiện thanh toán, join có thể cho **1:N** hoặc **N:M** theo số thông điệp. Hãy dùng `eventId`/`transactionId` và quy tắc nghiệp vụ để phân biệt phần thanh toán hợp lệ, retry và hoàn tiền.

### 12.3. Event time, watermark, late events

- **Event time:** thời điểm sự kiện xảy ra; thường dùng để xác định cửa sổ hoặc điều kiện temporal join.
- **Processing time:** lúc operator xử lý; có thể lệch nhiều do mạng/backpressure.
- **Watermark:** biểu diễn mức tiến triển ước tính của event time; không phải lời hứa rằng mọi sự kiện cũ đã đến.
- **Late event:** dữ liệu đến sau khi cửa sổ/điều kiện join được coi là đủ hoàn tất; chính sách quyết định có cập nhật, bỏ, cách ly hoặc phát hiệu chỉnh.

Nếu một đơn đã được báo **unmatched** nhưng sau đó nhận được thông tin khách trong thời hạn được cho phép, hệ thống có thể phải sửa trạng thái unmatched và **chuyển tiền vào nhóm khu vực**. Điều đó đòi hỏi cơ chế **upsert/retraction** hoặc kết quả có version, không chỉ append một dòng mới.

### 12.4. Checkpoint, replay và idempotency

Trong mô hình **at-least-once**, một sự kiện có thể được xử lý lại sau lỗi. Join nhiều nguồn có thể tạo bản kết quả lặp nếu không quản lý đúng state và offset. Cần:

1. Khóa sự kiện và khóa nghiệp vụ đủ để xác định một lần ghép có ý nghĩa.
2. State hai phía được khôi phục nhất quán với tiến độ đọc theo bảo đảm của engine.
3. Chính sách giữ state/TTL đủ cho trễ, retry và yêu cầu nghiệp vụ.
4. Sink có khả năng ghi lại an toàn (`UPSERT`, key ổn định hoặc transaction/outbox phù hợp).
5. Chỉ số unmatched, late matches, duplicates, retractions và lỗi quá hạn.

`java.util.stream.Stream` không tự cung cấp broker, watermark, state bền vững hay exactly-once. Một ứng dụng Java có thể dùng Kafka Streams hoặc engine khác để có các khả năng đó, nhưng vẫn cần kiểm tra phạm vi bảo đảm của connector và sink.

## 13. Phân tán, fan-out, skew và backpressure

Với join phân tán, các bản ghi cùng khóa có thể phải được đưa đến cùng worker hoặc một phía được broadcast:

| Chiến lược | Phù hợp khi | Rủi ro/chi phí |
|---|---|---|
| **Broadcast hash join** | Một phía nhỏ, ổn định, đủ RAM | Mỗi worker giữ một bản sao; cập nhật snapshot phải nhất quán |
| **Shuffle/hash partition join** | Hai phía lớn, partition theo khóa join | Tốn mạng, skew khi khóa quá nóng |
| **Sort-merge join** | Dữ liệu lớn và có thể sắp/chia phù hợp | Chi phí sort, I/O và chuẩn hóa khóa |
| **Stateful stream join** | Luồng liên tục, cần ghép theo key và thời gian | State, TTL, checkpoint, late events, replay |

**Skew:** nếu một `customerId` có hàng triệu đơn hoặc một mã promo áp dụng cho phần lớn đơn, worker xử lý khóa đó có thể quá tải. **Fan-out:** nếu mỗi đơn có 100 item và 20 promo, join đồng thời hai nhánh có thể tạo **2.000 dòng trên mỗi đơn**, dù đầu vào chỉ có 121 dòng liên quan ở ba tập (một đơn, 100 item, 20 bridge). Khi tốc độ nguồn vượt khả năng join/ghi kết quả, cần **backpressure**, hạn chế concurrency, giám sát queue lag, state size và lưu trữ.

Đừng dùng `parallelStream()` với một `HashMap` dùng chung và mutate trong lambda để “tăng tốc join” nếu không có giao thức đồng bộ đúng. Song song trong một JVM không thay thế phân phối dữ liệu, khôi phục worker hoặc giao thức checkpoint của hệ thống phân tán.

## 14. Kiểm chứng trước và sau join

Một bộ chỉ số tối thiểu cần nhìn được **mỗi ranh giới**:

| Chỉ số | Ý nghĩa | Ví dụ |
|---|---|---:|
| `source_order_count` | Tổng đơn nguồn | 5 |
| `eligible_paid_order_count` | Đơn đã thanh toán | 4 |
| `customer_matched_order_count` | Đơn PAID có đúng một khách match | 3 |
| `customer_unmatched_order_count` | Đơn PAID thiếu khách tham chiếu | 1 |
| `matched_order_revenue` | Doanh thu cấp đơn của ba đơn match | 250000 |
| `item_join_row_count` | Dòng item của ba đơn match | 4 |
| `matched_item_revenue` | Tổng thành tiền item đúng grain | 250000 |
| `promo_bridge_row_count` | Số liên kết promo cho ba đơn | 4 |
| `promo_associated_gross` | Tổng doanh thu theo từng liên kết promo (chồng lấp) | 370000 |
| `item_promo_cross_row_count` | Dòng khi join cả items và promos | 6 |
| `cross_join_naive_item_sum` | Tổng sai khi cộng item bị nhân | 370000 |
| `receipt_matched_count` | Đơn đã match khách và có biên nhận | 2 |
| `receipt_missing_count` | Đơn đã match khách nhưng thiếu biên nhận | 1 |

Ngoài số lượng, theo dõi **số khóa tham chiếu bị trùng**, **số dòng tối đa trên một khóa**, **fan-out bình quân và lớn nhất**, tổng doanh thu trước/sau join, tỷ lệ unmatched, và trong streaming là độ trễ ghép, state size, watermark, TTL eviction, replay/retraction.

### Các tình huống thử nghiệm bắt buộc

1. **1:1 đầy đủ:** mỗi đơn có đúng một biên nhận; join không nhân hoặc bỏ dòng.
2. **1:1 thiếu match:** một đơn chưa có biên nhận; so sánh inner với left join.
3. **Khóa bên phải trùng:** thêm biên nhận thứ hai cho cùng `orderId`; bộ dựng `Map<K,V>` phải báo lỗi thay vì giấu bản ghi.
4. **1:N:** một đơn có ba item, kiểm tra số dòng sau join và tiền cấp item.
5. **Đơn không có item:** inner join bỏ đơn, left join giữ đơn với item vắng; `COUNT(*)` khác `COUNT(itemId)`.
6. **N:M:** một đơn gắn hai promo, kiểm tra chỉ số từng promo chồng lấp nhưng tổng đơn không bị nhân.
7. **Hai nhánh con:** 2 item × 2 promo → 4 dòng; không dùng `SUM(itemAmount)` của kết quả đó làm tổng doanh thu thực.
8. **Thiếu khách:** `C99` được đếm vào `unmatched`; không biến mất âm thầm.
9. **Lịch sử tham chiếu:** hai phiên bản khách có thời gian hiệu lực liền nhau; mỗi sự kiện phải khớp đúng một phiên bản.
10. **Replay và sự kiện đến muộn:** thử khôi phục consumer ngay sau khi ghép nhưng trước ghi sink; đảm bảo idempotency và chính sách cập nhật kết quả đúng.

## 15. Sai lầm phổ biến

- **Đồng nhất 1:1 với inner join:** một chiều là cardinality, một chiều là cách giữ dòng không khớp.
- **Giả định tên khóa giống nhau nghĩa là duy nhất:** khóa tham chiếu trùng có thể nhân doanh thu.
- **Dùng `Map<K,V>` để che 1:N:** mất các bản ghi con khi chỉ giữ một giá trị.
- **Cộng `order.amount` sau join với items:** tiền cấp đơn bị lặp theo số item.
- **Ghép hai danh sách con rồi `SUM` trực tiếp:** mỗi item bị nhân theo số promo và ngược lại.
- **`COUNT(*)` sau left join là số item:** dòng đơn không có item vẫn được đếm.
- **Lấy `COUNT(DISTINCT orderId)` làm cách sửa mọi phép cộng:** `SUM(amount)` vẫn có thể bị nhân.
- **Cộng doanh thu của các promo chồng lấp:** tổng nhiều promo không mặc nhiên bằng tổng doanh thu thực.
- **Bỏ unmatched âm thầm:** inner join có thể làm mất giao dịch cần điều tra.
- **Gán `UNKNOWN` không có hợp đồng:** che giấu lỗi tham chiếu và thay đổi ý nghĩa báo cáo.
- **Lấy snapshot khách hiện tại cho mọi giao dịch lịch sử:** có thể sai vùng tại thời điểm phát sinh đơn.
- **Không kiểm tra thời gian hiệu lực chồng lấn:** as-of join có thể tạo nhiều match cho một sự kiện.
- **Quên dedup/replay trước join:** một event giao hai lần làm cả các nhánh join sinh thêm dòng.
- **Cho rằng checkpoint xử lý mọi side effect:** cần xét cả sink và trạng thái commit cụ thể.

## 16. Bài tập và câu hỏi tự kiểm tra

1. Với `orders` có hai dòng cùng `customerId=C01` và `customers` có ba dòng `C01`, inner join theo `customerId` sinh bao nhiêu dòng? Đây có còn là N:1 đúng hợp đồng không?
2. Phân biệt quan hệ `Order → Receipt` 0..1 với `Order → Item` 1:N. Nếu đơn không có biên nhận hoặc không có item, inner và left join trả gì?
3. Một đơn có `order.amount=100000` và bốn item. Vì sao `SUM(order.amount)` sau join sai? Nêu phép tổng hợp đúng grain.
4. Một đơn có ba item và hai promo. Join đồng thời tạo bao nhiêu dòng, và tại sao `DISTINCT` không phải cách chữa chung cho tất cả báo cáo?
5. Bảng liên kết `(orderId,promoId)` được dùng làm khóa duy nhất. Nếu cùng một cặp xuất hiện hai lần, nên xử lý và kiểm chứng thế nào?
6. Hãy tính doanh thu có liên quan đến `P10`, `P20` và tổng doanh thu **không trùng** của ví dụ. Vì sao hai tổng khác nhau?
7. Viết truy vấn SQL sử dụng `EXISTS` để tìm đơn có ít nhất một promo mà không làm tăng số dòng đơn hàng.
8. Một khách hàng đổi vùng từ Bắc sang Nam. Hãy thiết kế khóa và điều kiện `validFrom ≤ occurredAt < validTo` để join đơn theo khu vực tại thời điểm giao dịch.
9. Một sự kiện thanh toán đến trước sự kiện tạo đơn trong streaming. Cần giữ state, window và chính sách sự kiện đến muộn thế nào để join không bỏ sót hoặc nhân bản?
10. Hãy thiết kế phép đối soát: `paidOrders=4`, `customerMatched=3`, `customerUnmatched=1`, `matchedOrderRevenue=250000`, `itemRevenue=250000`, nhưng `promoGross=370000`. Chỉ số nào cảnh báo lỗi, chỉ số nào có thể đúng vì các nhóm chồng lấp?

**Ghi nhớ:** Join không chỉ nối cột mà còn quyết định **một bản ghi có thể thành bao nhiêu dòng**. Quan hệ **1:1** giữ tối đa một cặp trên mỗi khóa, **1:N** làm nở dòng con, **N:M** cần bảng liên kết và có thể tạo báo cáo chồng lấp. Luôn xác định **grain, khóa, tính duy nhất, loại join, xử lý unmatched và fan-out** trước khi đếm hoặc cộng tiền. Trong `DATA_PROCESSING`, từ Java Collections/Stream API đến batch, streaming và xử lý phân tán, việc đối soát cardinality, trạng thái, cửa sổ thời gian, backpressure và khả năng chạy lại là điều kiện để kết quả ghép và làm giàu vẫn chính xác.
