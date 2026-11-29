# Ghép theo khóa đơn hoặc khóa ghép

## 1. Vì sao chọn đúng khóa quan trọng hơn cú pháp JOIN?

Trong **DATA_PROCESSING**, sau khi đọc, chuẩn hóa và lọc dữ liệu, pipeline thường phải **ghép (join)** dữ liệu giao dịch với một nguồn thông tin khác để **làm giàu (enrichment)**, sau đó mới gom nhóm và tổng hợp. Java Collections, Stream API, SQL và các engine xử lý batch/streaming/phân tán đều hỗ trợ phép ghép; tuy nhiên, một câu lệnh chạy thành công chưa chắc tạo kết quả đúng nghiệp vụ.

Ví dụ, bảng đơn hàng chỉ lưu mã khách, còn bảng khách hàng lưu hạng thành viên. Muốn tính giá trị đơn theo hạng, pipeline cần tra hạng khách cho từng đơn. Nếu hệ thống nhiều tenant, mã `C01` có thể đồng thời tồn tại ở tenant A và tenant B. Ghép chỉ theo `customerId` sẽ gán nhầm hạng hoặc **nhân đôi số dòng**, từ đó làm sai doanh thu.

Câu hỏi then chốt không phải “viết JOIN như thế nào?” mà là:

1. **Mỗi dòng đại diện cho đối tượng gì?** Một đơn, một lần giao, một sự kiện hay một phiên bản lịch sử?
2. **Trường nào cùng định danh một đối tượng ở hai nguồn?** Một khóa đơn có đủ duy nhất không, hay cần tổ hợp nhiều trường?
3. **Mỗi khóa được phép khớp bao nhiêu dòng?** Một–một, nhiều–một, một–nhiều hay nhiều–nhiều?
4. **Đơn vị dữ liệu nào phải được giữ nếu không có kết quả khớp?** Bỏ khỏi đầu ra, giữ với trạng thái “chưa làm giàu” hay đưa vào nhánh lỗi?
5. **Dữ liệu tham chiếu có thay đổi theo thời gian không?** Nếu có, cần thêm quy tắc phiên bản hoặc khoảng thời gian hiệu lực, không thể chỉ lấy bản ghi “mới nhất”.

**Hợp đồng ghép** (*join contract*) cần quy định các điều kiện đó trước khi dữ liệu đi vào phép tổng hợp.

## 2. Khóa đơn và khóa ghép

### 2.1. Khóa đơn (single-column key)

Một khóa đơn chỉ gồm **một thuộc tính**, ví dụ `countryCode`, `eventId` hoặc `productSku`, và được dùng khi giá trị đó đủ để xác định đúng thực thể trong phạm vi đã thỏa thuận.

Ví dụ, giả sử danh mục sản phẩm có **mỗi `sku` duy nhất trên toàn hệ thống**:

~~~text
order_item.sku = product.sku
~~~

Nếu `sku` thực sự mang phạm vi duy nhất như trên, ghép theo khóa đơn là đủ. Nhưng nếu cùng SKU có thể tái sử dụng theo cửa hàng hoặc nhà cung cấp, điều kiện này không còn đúng.

### 2.2. Khóa ghép (composite key)

Một khóa ghép dùng **nhiều thuộc tính kết hợp**, chẳng hạn:

\[
K_{\text{customer}}=(tenantId,\ customerId)
\]

Hai bản ghi được coi là có cùng khóa khi **từng thành phần tương ứng đều bằng nhau** theo quy tắc so sánh đã định nghĩa:

\[
K(a)=K(b)\iff
a.tenantId=b.tenantId \land
a.customerId=b.customerId
\]

Ví dụ `(A, C01)` và `(B, C01)` là **hai khách khác nhau**, dù cùng `customerId`. Khóa ghép phải đầy đủ: chỉ so `tenantId` sẽ trộn mọi khách trong một tenant; chỉ so `customerId` sẽ trộn khách giữa các tenant.

Một số khóa ghép khác thường gặp:

| Bài toán | Khóa tiềm năng | Vì sao cần nhiều thành phần? |
| --- | --- | --- |
| Khách trong hệ thống nhiều tenant | `(tenantId, customerId)` | ID khách chỉ duy nhất trong từng tenant |
| Chi tiết từng đơn | `(tenantId, orderId, lineNo)` | Mỗi đơn có nhiều dòng sản phẩm |
| Số đo thiết bị theo thời điểm | `(deviceId, eventTime, sequence)` | Một thiết bị có nhiều số đo, thậm chí cùng thời gian |
| Tỷ giá theo loại tiền và ngày | `(currencyCode, businessDate)` | Một loại tiền có nhiều tỷ giá theo ngày |
| Thuộc tính sản phẩm theo thị trường | `(marketId, productSku)` | SKU có thể được tái sử dụng hoặc có ý nghĩa khác giữa thị trường |

Đây là **những khóa gợi ý**, không tự chứng minh tính duy nhất. Cần đối chiếu hợp đồng của hệ thống nguồn. Ví dụ `eventTime` có thể không đủ chính xác để làm khóa nếu nhiều sự kiện cùng timestamp.

### 2.3. Không tự tạo khóa ghép bằng nối chuỗi thiếu quy tắc

Cách làm sau rất dễ gây va chạm:

~~~java
String key = tenantId + customerId;
~~~

Ví dụ `("AB", "C")` và `("A", "BC")` đều thành `"ABC"`. Thêm dấu phân cách vẫn chưa an toàn nếu giá trị có thể chứa dấu đó:

~~~text
("A|B", "C")  -> "A|B|C"
("A", "B|C")  -> "A|B|C"
~~~

Có thể dùng tuple/record, hoặc một cơ chế mã hóa chiều dài và escape có quy ước rõ. Trong Java 17, `record CustomerKey(String tenantId, String customerId)` cung cấp `equals()` và `hashCode()` dựa trên **từng thành phần**, phù hợp làm khóa của `HashMap`. Cần bảo đảm các thành phần là **giá trị bất biến và đã được chuẩn hóa**.

## 3. Trước JOIN phải xác định bội số khớp (cardinality)

Đặt `L` là tập dòng phía trái (*fact* hoặc giao dịch), `R` là tập dòng phải (*dimension* hoặc danh mục). Với mỗi dòng `l`, gọi `m(l)` là số dòng của R khớp khóa của nó.

- Với **INNER JOIN**, số dòng kết quả là tổng `m(l)` trên mọi dòng trái.
- Với **LEFT JOIN**, mỗi dòng trái tạo `max(1, m(l))` dòng kết quả.
- Nếu mỗi khóa bên phải **duy nhất** thì `m(l)` chỉ có thể là 0 hoặc 1. Vì thế LEFT JOIN giữ đúng **một dòng trên mỗi dòng trái**.
- Nếu bên phải có nhiều dòng cùng khóa, một fact có thể bị **nhân lên**. Dữ liệu đầu ra có thể nhiều hơn đầu vào dù tất cả cú pháp đều đúng.

| Quan hệ giữa hai nguồn | Ví dụ | Điều kiện để an toàn |
| --- | --- | --- |
| Một–một (1:1) | Một đơn ghép với bản ghi thanh toán đã chốt | Cả hai phía có ràng buộc duy nhất phù hợp |
| Nhiều–một (N:1) | Nhiều đơn ghép với một khách | Phía khách phải duy nhất theo khóa join |
| Một–nhiều (1:N) | Một đơn ghép với nhiều dòng sản phẩm | Đầu ra chuyển sang **grain dòng sản phẩm**, hoặc phải gom trước |
| Nhiều–nhiều (N:M) | Nhiều sự kiện ghép nhiều phiên bản danh mục | Cần giải thích mọi kết hợp hoặc đổi thiết kế để tránh nhân bản |

Trong luồng làm giàu đơn hàng, quan hệ thường mong muốn là **nhiều đơn → một dòng khách**. Nếu bảng khách không duy nhất, pipeline phải **báo lỗi, chọn phiên bản hợp lệ theo quy tắc đã chốt, hoặc tái cấu trúc nguồn**, không tùy ý lấy phần tử đầu tiên.

### 3.1. Một dòng tham chiếu “trùng” không có nghĩa có thể bỏ qua

Giả sử bảng khách có hai dòng cùng khóa `(A, C01)` nhưng hạng khác nhau: `GOLD` và `SILVER`. Chọn ngẫu nhiên một dòng sẽ làm kết quả phụ thuộc thứ tự đọc. Ngay cả khi hai dòng giống nhau, việc lặng lẽ giữ một bản có thể che lỗi nguồn; hãy định nghĩa rõ có cho phép **dedup bản sao hoàn toàn giống** hay cần từ chối mọi khóa trùng.

Với nguồn có nhiều phiên bản, **tính duy nhất phải được xét trong lát cắt dữ liệu có hiệu lực**, không nhất thiết trên toàn bộ bảng lịch sử. Chủ đề này được làm rõ ở phần ghép theo thời gian.

## 4. Ví dụ xuyên suốt: cùng customerId giữa hai tenant

Giả sử có **bốn đơn** đã được chuẩn hóa. Một `orderId` chỉ duy nhất **bên trong tenant**, vì vậy khóa đơn cũng là `(tenantId, orderId)`.

**Bảng đơn hàng (fact):**

| tenantId | orderId | customerId | amountDong |
| --- | --- | --- | ---: |
| A | DH01 | C01 | 100000 |
| A | DH02 | C02 | 200000 |
| B | DH01 | C01 | 300000 |
| B | DH03 | C03 | 400000 |

**Bảng khách hàng (dimension):**

| tenantId | customerId | tier |
| --- | --- | --- |
| A | C01 | GOLD |
| A | C02 | SILVER |
| B | C01 | STANDARD |

Mục tiêu: **giữ mọi đơn hàng**, gắn hạng khách khi tra được, và đánh dấu đơn chưa có khách tương ứng để đối soát.

### 4.1. Sai: ghép chỉ theo customerId

Nếu dùng điều kiện `orders.customerId = customers.customerId`:

- Đơn `A/DH01` có `C01` sẽ khớp **hai** khách `A/C01` và `B/C01`.
- Đơn `B/DH01` cũng khớp **hai** khách đó.
- Đơn `A/DH02` khớp một khách.
- Đơn `B/DH03` không khớp, nhưng LEFT JOIN vẫn giữ một dòng với thuộc tính khách null.

Tổng dòng sau **LEFT JOIN sai** là `2 + 1 + 2 + 1 = 6`, thay vì bốn đơn. Nếu cộng `amountDong` trên cả sáu dòng, kết quả là **1400000 VND**, trong khi tổng đầu vào chỉ là **1000000 VND**. Hai đơn thuộc `C01` còn bị gắn hạng khách của tenant khác, tức sai cả **danh tính và quyền tách biệt dữ liệu**.

### 4.2. Đúng: ghép theo (tenantId, customerId)

Điều kiện đúng là:

\[
o.tenantId=c.tenantId \land o.customerId=c.customerId
\]

Kết quả **LEFT JOIN khóa ghép**:

| Đơn | Khóa khách | tier | matched | amountDong |
| --- | --- | --- | --- | ---: |
| A/DH01 | (A, C01) | GOLD | true | 100000 |
| A/DH02 | (A, C02) | SILVER | true | 200000 |
| B/DH01 | (B, C01) | STANDARD | true | 300000 |
| B/DH03 | (B, C03) | null | false | 400000 |

Kết quả có **4 dòng**, **3 dòng khớp**, **1 dòng không khớp** và giữ nguyên tổng **1000000 VND**.

Lưu ý `tier = null` ở dòng chưa khớp là **trạng thái làm giàu chưa hoàn tất**, không có nghĩa khách thật sự có hạng null. Nếu hạng khách **có thể null hợp lệ**, cần thêm cờ `matched` hoặc trạng thái `joinStatus` để phân biệt “khớp khách có tier null” với “không tìm thấy khách”.

### 4.3. Phân biệt loại JOIN

| Kiểu | Với ví dụ này | Phù hợp khi |
| --- | --- | --- |
| **INNER JOIN** | Trả 3 đơn đã khớp, bỏ `B/DH03` | Chỉ quan tâm đơn có khách tham chiếu |
| **LEFT JOIN** | Giữ cả 4 đơn, dòng chưa khớp có cờ thiếu dimension | Làm giàu và đo chất lượng đầy đủ của fact |
| **SEMI JOIN** | Chỉ giữ 3 đơn có tồn tại khóa khách, không mang thêm cột dimension | Kiểm tra điều kiện tồn tại |
| **ANTI JOIN** | Chỉ trả `B/DH03` | Đối soát các khóa không có dimension |
| **FULL OUTER JOIN** | Giữ cả khóa chỉ có ở fact hoặc chỉ có ở dimension | Đối soát hai tập dữ liệu theo cả hai phía |

Không được dùng INNER JOIN khi mục tiêu là “giữ toàn bộ đơn rồi gắn hạng”, bởi nó sẽ **âm thầm thay mẫu số** khi tính tỷ lệ đơn hợp lệ hoặc tổng doanh thu.

## 5. Cú pháp SQL minh họa và điểm đặt điều kiện

Với dữ liệu đã chuẩn hóa và schema dùng trong ví dụ, ghép đúng khóa ghép:

~~~sql
SELECT
    o.tenant_id,
    o.order_id,
    o.customer_id,
    o.amount_dong,
    c.tier,
    CASE WHEN c.customer_id IS NULL THEN FALSE ELSE TRUE END AS matched
FROM orders AS o
LEFT JOIN customers AS c
    ON o.tenant_id = c.tenant_id
   AND o.customer_id = c.customer_id;
~~~

Ví dụ giả định `customers.customer_id` là **NOT NULL** và khóa `(tenant_id, customer_id)` là duy nhất. Nếu cột tham chiếu được phép null, nên dùng một cột định danh không-null hoặc biện pháp kiểm tra khớp khác để tạo cờ `matched`.

### 5.1. Đừng biến LEFT JOIN thành INNER JOIN ngoài ý muốn

Sai khi muốn giữ tất cả đơn:

~~~sql
SELECT o.order_id, c.tier
FROM orders o
LEFT JOIN customers c
  ON o.tenant_id = c.tenant_id
 AND o.customer_id = c.customer_id
WHERE c.tier = 'GOLD';
~~~

`WHERE c.tier = 'GOLD'` loại luôn các dòng **không khớp** (vì điều kiện là UNKNOWN/không TRUE trên null), và cả các dòng khớp nhưng tier khác GOLD. Câu truy vấn này có thể phù hợp nếu mục tiêu là “chỉ chọn đơn có khách GOLD”; nó **không** phù hợp nếu mục tiêu là “giữ toàn bộ đơn và chỉ tra thông tin GOLD”.

Nếu muốn giữ mọi đơn, chỉ làm giàu khách GOLD khi có:

~~~sql
SELECT o.tenant_id, o.order_id, c.tier
FROM orders o
LEFT JOIN customers c
  ON o.tenant_id = c.tenant_id
 AND o.customer_id = c.customer_id
 AND c.tier = 'GOLD';
~~~

Hai câu truy vấn mang **hai ý nghĩa khác nhau**. Trường tier null ở ví dụ thứ hai có thể nghĩa là “không có khách GOLD”, dù khách thuộc SILVER/ STANDARD vẫn tồn tại; vì vậy trạng thái kết quả phải được đặt tên theo **điều kiện thực tế được kiểm tra**.

### 5.2. Null trong khóa join

Trong SQL thông thường, `NULL = NULL` không trả TRUE, nên hai khóa null **không tự khớp** khi join bằng `=`. Một số cơ sở dữ liệu có phép so sánh null-safe, nhưng sử dụng phép đó chỉ hợp lý nếu **null mang ý nghĩa khóa tương ứng** theo hợp đồng.

Trong Java, khóa `record` có thể chứa trường null và `Objects.equals` của record có thể coi hai giá trị null bằng nhau. Điều này **khác** hành vi SQL `=` với NULL. Đối với khóa khách bắt buộc, nên **từ chối hoặc cách ly** trường thiếu/null, thay vì coi hai khóa null thuộc cùng khách.

Một cách khác cũng dễ gây lỗi là dùng `COALESCE(customer_id, 'UNKNOWN')` trên cả hai phía: tất cả bản ghi thiếu ID có thể bị ghép nhầm vào một khách `UNKNOWN`. Chỉ dùng sentinel khi miền giá trị, không va chạm và ngữ nghĩa thay thế đã được quy định chặt chẽ.

## 6. Java 17: tra cứu bằng khóa ghép có cấu trúc

Với dữ liệu dimension vừa đủ để lập chỉ mục trong bộ nhớ, có thể xây `Map<CustomerKey, Customer>` rồi tra một lần cho mỗi đơn. Java `record` giữ từng thành phần của khóa, tránh va chạm do nối chuỗi.

Hợp đồng của ví dụ: input đã chuẩn hóa; mỗi khách chỉ có **một** dòng theo khóa `(tenantId, customerId)`; mỗi đơn chỉ có một dòng theo `(tenantId, orderId)`; amount không âm; khi không tìm thấy khách, giữ fact với `matched=false`, **không tự gán tier giả**.

~~~java
import java.util.*;
import java.util.stream.Collectors;

public final class CompositeKeyJoin {
    private CompositeKeyJoin() {}

    public record CustomerKey(String tenantId, String customerId) {}
    public record OrderKey(String tenantId, String orderId) {}

    public record Order(
            String tenantId, String orderId,
            String customerId, long amountDong) {}

    public record Customer(
            String tenantId, String customerId, String tier) {}

    public record EnrichedOrder(
            String tenantId, String orderId, String customerId,
            long amountDong, String tier, boolean matched) {}

    private static void requireId(String value, String field) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Invalid " + field);
        }
    }

    public static List<EnrichedOrder> leftJoin(
            List<Order> orders, List<Customer> customers) {

        Objects.requireNonNull(orders, "orders");
        Objects.requireNonNull(customers, "customers");

        Map<CustomerKey, Customer> index = new HashMap<>();
        for (Customer c : customers) {
            Objects.requireNonNull(c, "customer");
            requireId(c.tenantId(), "customer tenantId");
            requireId(c.customerId(), "customer customerId");
            requireId(c.tier(), "customer tier");
            CustomerKey key =
                    new CustomerKey(c.tenantId(), c.customerId());

            if (index.putIfAbsent(key, c) != null) {
                throw new IllegalArgumentException(
                        "Duplicate dimension key: " + key);
            }
        }

        Set<OrderKey> seenOrders = new HashSet<>();
        List<EnrichedOrder> result = new ArrayList<>();
        for (Order o : orders) {
            Objects.requireNonNull(o, "order");
            requireId(o.tenantId(), "order tenantId");
            requireId(o.orderId(), "order orderId");
            requireId(o.customerId(), "order customerId");
            if (o.amountDong() < 0) {
                throw new IllegalArgumentException("Negative amount");
            }
            OrderKey orderKey = new OrderKey(
                    o.tenantId(), o.orderId());
            if (!seenOrders.add(orderKey)) {
                throw new IllegalArgumentException(
                        "Duplicate order key: " + orderKey);
            }

            Customer customer = index.get(
                    new CustomerKey(o.tenantId(), o.customerId()));
            result.add(new EnrichedOrder(
                    o.tenantId(), o.orderId(), o.customerId(),
                    o.amountDong(),
                    customer == null ? null : customer.tier(),
                    customer != null));
        }

        return List.copyOf(result);
    }

    public static void main(String[] args) {
        List<Order> orders = List.of(
                new Order("A", "DH01", "C01", 100000),
                new Order("A", "DH02", "C02", 200000),
                new Order("B", "DH01", "C01", 300000),
                new Order("B", "DH03", "C03", 400000));

        List<Customer> customers = List.of(
                new Customer("A", "C01", "GOLD"),
                new Customer("A", "C02", "SILVER"),
                new Customer("B", "C01", "STANDARD"));

        List<EnrichedOrder> enriched =
                leftJoin(orders, customers);
        enriched.forEach(e -> System.out.println(
                e.tenantId() + "/" + e.orderId()
                + " -> " + e.tier()
                + ", matched=" + e.matched()));

        Map<Boolean, Long> counts = enriched.stream()
                .collect(Collectors.groupingBy(
                        EnrichedOrder::matched,
                        Collectors.counting()));

        long sourceTotal = orders.stream()
                .mapToLong(Order::amountDong).sum();
        long outputTotal = enriched.stream()
                .mapToLong(EnrichedOrder::amountDong).sum();

        System.out.println(counts);                // {false=1, true=3}
        System.out.println(sourceTotal);           // 1000000
        System.out.println(outputTotal);           // 1000000
    }
}
~~~

Ở ví dụ trên, `CustomerKey("A", "C01")` khác `CustomerKey("B", "C01")`. Bộ lọc không hề loại dòng thiếu dimension: `B/DH03` vẫn xuất với `matched=false`. `List.copyOf` trả danh sách không thể chỉnh sửa trực tiếp; các record dùng trong ví dụ là bất biến ở mức các trường đã khai báo.

**Giới hạn của minh họa:** không tự chuẩn hóa mã, không đọc database hay kiểm tra quyền tenant, không giải quyết bảng dimension nhiều phiên bản. Nó giả định danh sách khách đủ nhỏ để tạo `HashMap` trong bộ nhớ; với dữ liệu lớn cần giải pháp join phù hợp. `long` cũng có thể tràn khi cộng tổng tiền trong thực tế; ví dụ chỉ sử dụng các số nhỏ đã kiểm soát. Hệ thống sản xuất nên dùng `Math.addExact`, `BigInteger` hoặc kiểu dữ liệu tài chính đã chốt.

### 6.1. Nếu chỉ dùng khóa đơn, lỗi xuất hiện thế nào?

Đoạn mã nguy hiểm:

~~~java
Map<String, List<Customer>> wrongIndex = customers.stream()
        .collect(Collectors.groupingBy(Customer::customerId));
// wrongIndex.get("C01") có cả khách A/C01 và B/C01.
~~~

Lấy phần tử đầu danh sách `C01` sẽ có nguy cơ **gán nhầm hạng**; duyệt hết danh sách để ghép sẽ làm **nhân đôi dòng fact**. Muốn tránh, không chỉ sửa cách tra cứu mà phải xác định đúng khóa của thực thể ngay trong hợp đồng.

### 6.2. Join trong Stream API không phải chỉ là filter

Một `stream.filter(...)` có thể kiểm tra sự tồn tại của khách nhưng không tự đem các thuộc tính `tier` vào bản ghi. Muốn làm giàu, cần **lookup** rồi **map** tạo bản ghi mới như ví dụ. Có thể dùng `Collectors.toMap` để tạo index với merge function ném lỗi khi khóa dimension trùng, nhưng phải tránh `(a,b) -> a` nếu điều kiện một khóa–một khách là bắt buộc: nó âm thầm che giấu dữ liệu bất thường.

## 7. Khóa ghép với thời gian hiệu lực: trường hợp không thể chỉ tra một dòng

Bảng khách hàng có thể lưu **lịch sử hạng thành viên**: khách `(A,C01)` là SILVER trước một mốc và GOLD từ mốc đó trở đi. Khi đó khóa `(tenantId, customerId)` **không duy nhất trên toàn bảng lịch sử**, nhưng có thể duy nhất **tại một thời điểm hiệu lực**.

Giả sử:

| tenantId | customerId | tier | validFrom (UTC) | validTo (UTC) |
| --- | --- | --- | --- | --- |
| A | C01 | SILVER | 01/11/2026 00:00 | 20/11/2026 00:00 |
| A | C01 | GOLD | 20/11/2026 00:00 | Không có |

Với yêu cầu “gắn hạng khách **tại thời điểm đặt đơn**”, một đơn lúc 19/11/2026 phải nhận **SILVER**, một đơn lúc 21/11/2026 nhận **GOLD**. Ghép chỉ trên khóa `(A,C01)` sẽ khớp cả hai dòng và tạo bản sao; chọn hạng “mới nhất” sẽ gắn GOLD sai cho đơn ngày 19/11.

Dùng **temporal join** với khoảng hiệu lực nửa mở:

\[
validFrom \le orderTime < validTo
\]

Nếu `validTo` null có nghĩa hiệu lực vô thời hạn, có thể viết SQL:

~~~sql
SELECT o.tenant_id, o.order_id, o.order_time, c.tier
FROM orders o
LEFT JOIN customer_tier_history c
  ON o.tenant_id = c.tenant_id
 AND o.customer_id = c.customer_id
 AND o.order_time >= c.valid_from
 AND (c.valid_to IS NULL OR o.order_time < c.valid_to);
~~~

Điều kiện bắt buộc: các khoảng hiệu lực của **cùng khóa khách** không được chồng nhau tại một thời điểm nếu hợp đồng yêu cầu một hạng duy nhất. Hai khoảng cùng bao trùm `orderTime` sẽ nhân đôi đơn. Nếu có khoảng trống trong lịch sử, LEFT JOIN giữ đơn với trạng thái không tìm được hạng tại thời điểm đó.

**Khóa ghép thông thường** xác định thực thể; **điều kiện hiệu lực thời gian** xác định phiên bản tham chiếu thích hợp. Có thể coi đây là một hợp đồng ghép nhiều điều kiện, nhưng không được tùy tiện nhét thời gian vào khóa equality nếu bài toán là ghép theo khoảng.

Nếu kết quả cần dựa trên “hạng khách tại thời điểm lập báo cáo” thay vì lúc đặt đơn, mốc `asOf` phải được lưu cùng phiên bản báo cáo. Hai ý nghĩa “as-at event time” và “as-of reporting time” có thể cho kết quả khác nhau mà không bên nào sai nếu hợp đồng tương ứng khác nhau.

## 8. Quy trình thiết kế JOIN trong pipeline DATA_PROCESSING

Một luồng xử lý gợi ý:

~~~mermaid
flowchart TD
    A["Fact và dimension từ nguồn"] --> B["Parse / validate schema và khóa"]
    B --> C["Chuẩn hóa mã, đơn vị, thời gian"]
    C --> D["Kiểm tra khóa duy nhất hoặc version có hiệu lực"]
    D --> E{"Đủ điều kiện JOIN?"}
    E -- "Không" --> F["Quarantine / báo lỗi / đối soát"]
    E -- "Có" --> G["JOIN khóa đơn/khóa ghép + thời gian nếu cần"]
    G --> H["Phân loại matched / unmatched / conflicted"]
    H --> I["Kiểm tra số dòng và mẫu số"]
    I --> J["GroupBy / aggregate / công bố"]
~~~

Thứ tự này giúp phát hiện lỗi **trước khi** tổng hợp, nơi các sai lệch có thể bị che đi bởi một con số cuối cùng.

### 8.1. Chuẩn hóa khóa ở cả hai nguồn, nhưng không tự hợp nhất thực thể

Nếu fact có `tenantId = "A"`, dimension có `tenantId = " A "`, có thể cần chuẩn hóa khoảng trắng trước khi so khóa. Tuy nhiên, việc chuyển `customerId = "c01"` thành `"C01"` chỉ đúng nếu nguồn định nghĩa ID **không phân biệt chữ hoa/thường**. Không được “giúp khớp nhiều hơn” bằng quy tắc xóa dấu, bỏ dấu gạch hoặc cắt số 0 đầu mà chưa xác nhận.

Các trường join cần thống nhất **kiểu, đơn vị và quy tắc biểu diễn**. `customerId` là chuỗi `"0012"` có thể khác số 12; nếu ép sang số sẽ mất số 0 có ý nghĩa. Nếu join theo ngày, phải chốt múi giờ và khái niệm ngày nghiệp vụ. Nếu join theo tỷ giá/giá sản phẩm, phải chốt đơn vị tiền tệ và thời điểm hiệu lực.

### 8.2. Bảo vệ grain trước và sau JOIN

Với LEFT JOIN **N:1** dự kiến:

- Mỗi dòng fact hợp lệ phải xuất hiện **đúng một lần** trong đầu ra.
- Tổng số dòng sau join bằng tổng số dòng fact hợp lệ.
- Khóa fact vẫn duy nhất, ví dụ `(tenantId, orderId)`.
- Trường số đo của fact như `amountDong` không thay đổi khi chỉ thêm thuộc tính dimension.
- Tổng fact sau join bằng tổng fact trước join, nếu cùng tập và không tràn số.

Với INNER JOIN, số dòng có thể giảm do không có dimension. Số dòng trước–sau phải được đối soát với `matchedCount`; không được coi mọi dòng bị mất là “không cần thiết” nếu KPI vẫn dùng chúng trong mẫu số.

Với 1:N chủ đích, các bất biến trên phải được **điều chỉnh theo grain**. Ví dụ một đơn ghép ba dòng sản phẩm tạo ba dòng; muốn tổng tiền đơn sau join, có thể cần tổng hợp dòng sản phẩm về đơn trước, hoặc tính số đo ở đúng cấp dòng sản phẩm thay vì cộng lại số tiền đơn trên từng dòng.

## 9. Batch, streaming và phân tán: cùng khóa nhưng khác điều kiện vận hành

### 9.1. Batch: ảnh nguồn và tái lập

Trong batch, fact và dimension nên được chốt **cùng phiên bản dữ liệu phù hợp**. Nếu chạy lại báo cáo tuần cũ nhưng tra bảng khách “mới nhất”, một khách đã đổi tier có thể làm báo cáo lịch sử khác dù fact không đổi.

Cần ghi `sourceSnapshot`, `dimensionVersion` hoặc quy tắc temporal join, `joinRuleVersion`, phiên bản chuẩn hóa khóa và tham số thời gian. Một lần backfill với dimension khác phiên bản có thể hợp lệ nhưng phải được xem là **tính lại có chủ đích**, không phải retry kỳ vọng cùng kết quả.

Kiểm tra ràng buộc duy nhất ở phía dimension trước join. Nếu có dimension thiếu, định nghĩa rõ việc giữ fact chờ bổ sung hay cách ly. Không ghi đè dữ liệu đầu ra đã công bố mà không có phiên bản hoặc cơ chế commit an toàn.

### 9.2. Streaming: trạng thái hai phía và bản đến muộn

Trong streaming, fact và dimension có thể đến **khác thời điểm**. Ví dụ sự kiện đơn `B/DH03` đến trước sự kiện tạo khách `B/C03`. Một phép lookup tại thời điểm nhận đơn sẽ thấy **không khớp**, dù ít phút sau dimension có mặt.

Các phương án đều cần hợp đồng rõ:

- **Stream–table lookup:** dùng ảnh dimension hiện có; chấp nhận kết quả theo thời điểm lookup hoặc lưu trạng thái để điều chỉnh khi dimension cập nhật.
- **Stream–stream join:** lưu state cho cả hai phía theo khóa, ghép khi đủ điều kiện và giải quyết **cửa sổ thời gian** nếu nghiệp vụ yêu cầu. Khoảng chờ/TTL phải đủ cho mức trễ đã cam kết.
- **Temporal/as-of join:** ghép sự kiện với dimension có hiệu lực tại event time hoặc tại mốc đã quy định; cần lịch sử dimension tương ứng, không chỉ giá trị mới nhất.
- **Phát lại (replay):** khi cùng event đến hai lần, khóa sự kiện và trạng thái sink phải ngăn làm giàu và ghi trùng ngoài ý muốn.

**Watermark** giúp xác định tiến độ event time và chính sách chấp nhận sự kiện muộn; nó **không xác nhận tính duy nhất của khóa ghép** và cũng không thay thế việc lưu state. Nếu dimension đến sau thời điểm watermark hoặc sau TTL, pipeline phải có chính sách: bỏ qua, làm lại, phát đính chính hoặc đưa vào hàng chờ điều tra.

Khi một đơn từng được gắn tier SILVER rồi cập nhật thành GOLD theo quy tắc báo cáo, downstream tổng hợp theo tier cần **rút đóng góp khỏi SILVER** và cộng sang GOLD, không chỉ thêm một dòng GOLD mới.

### 9.3. Xử lý phân tán: phân vùng, shuffle và dữ liệu lệch

Với join theo khóa ghép, các worker cần **đồng nhất cách chuẩn hóa và hash toàn bộ bộ khóa**. Nếu fact được phân vùng chỉ theo `customerId` còn dimension theo `(tenantId, customerId)`, một phép co-partitioned join có thể không đưa bản ghi tương ứng về cùng task. Engine có thể cần **shuffle** theo cùng khóa hoặc broadcast dimension đủ nhỏ.

Các lựa chọn phổ biến:

| Chiến lược | Mô tả | Điểm cần đánh giá |
| --- | --- | --- |
| Hash join/shuffle join | Phân vùng cả hai phía theo cùng khóa | Chi phí mạng, bộ nhớ, lệch phân phối khóa |
| Broadcast join | Gửi dimension nhỏ đến các worker xử lý fact | Kích thước dimension và phiên bản nhất quán |
| Sort-merge join | Hai phía được phân chia/sort theo khóa, sau đó ghép | Quy tắc so sánh và chi phí sort/shuffle |
| Lookup join | Tra dimension ở kho dữ liệu ngoài | Độ trễ, giới hạn tải, snapshot và timeout |

Nếu một khóa xuất hiện cực nhiều (**data skew**), worker sở hữu khóa đó có thể quá tải. Thay đổi cách chia partition hoặc thêm salt có thể giúp cân bằng tải, nhưng **không được** làm đổi ngữ nghĩa khóa join hoặc bỏ sót cặp khớp. Kỹ thuật salting yêu cầu xử lý tương ứng ở **cả hai phía**, đặc biệt với join N:1.

**Backpressure** và lỗi tra cứu không nên bị biến thành “không tìm thấy khách”. Timeout hoặc lỗi kết nối là **lỗi kỹ thuật**, khác với kết quả tra cứu thành công nhưng không có khóa. Phân biệt ít nhất `MATCHED`, `NOT_FOUND`, `INVALID_KEY`, `LOOKUP_ERROR` để retry và báo cáo đúng.

## 10. Kiểm thử JOIN theo khóa đơn và khóa ghép

### 10.1. Ma trận kiểm thử

| Tình huống | Điều kiện PASS |
| --- | --- |
| Khóa đơn duy nhất toàn miền | Join theo một trường cho đúng thực thể |
| ID lặp giữa hai tenant | Không bao giờ ghép nhầm chéo tenant |
| Khóa ghép khác một thành phần | Không được coi là cùng khóa |
| Hai chuỗi nối tạo cùng text | Dùng record/tuple nên không va chạm |
| Dimension không có khách | LEFT JOIN vẫn giữ fact và báo `NOT_FOUND` |
| Dimension trùng cùng khóa | Phát hiện lỗi hoặc giải quyết version theo hợp đồng |
| Bản fact lặp do retry | Dedup theo đơn vị nguồn trước khi tính KPI |
| Một–nhiều ngoài dự kiến | Phát hiện số dòng phình và tổng tiền thay đổi |
| Null/thiếu một thành phần khóa | Không ghép nhầm vào khóa “không xác định” |
| Sai kiểu hoặc mã chưa chuẩn hóa | Validation/normalization theo phiên bản luật |
| Dim có tier null hợp lệ | Cờ matched vẫn phân biệt với không tìm thấy |
| INNER vs LEFT | Số dòng khớp và không khớp đúng với hợp đồng |
| Điều kiện dimension ở ON vs WHERE | Không vô tình loại fact cần được giữ |
| Dimension lịch sử không chồng khoảng | Mỗi fact có tối đa một phiên bản hiệu lực |
| Sự kiện dimension đến muộn | Hành vi chờ/đính chính/TTL đúng chính sách |
| Chia lại partition hoặc đổi số worker | Cùng tập bản ghi enriched và các chỉ số |
| Retry sau ghi output | Không nhân đôi đơn hoặc tổng tiền |

### 10.2. Các bất biến nên đo trong vận hành

Với hợp đồng LEFT JOIN N:1:

\[
N_{\text{output}}=N_{\text{facts}}
\]

\[
N_{\text{matched}}+N_{\text{unmatched}}=N_{\text{facts}}
\]

Nếu chỉ thêm thuộc tính từ dimension, không lọc hoặc thay đổi tiền:

\[
\sum amount_{\text{output}}=\sum amount_{\text{facts}}
\]

Với bộ dữ liệu minh họa:

~~~text
facts=4, dimensions=3
matched=3, unmatched=1
outputRows=4
factAmountSum=1000000
outputAmountSum=1000000
~~~

Các bất biến này chỉ đúng với **grain, phạm vi dữ liệu và kiểu join đã định nghĩa**. Nếu pipeline cố ý chuyển từ grain đơn sang dòng sản phẩm, không được dùng công thức số dòng `N_output = N_facts` một cách máy móc; thay bằng điều kiện phù hợp với cardinality dự kiến.

Ngoài các con số tổng, nên so sánh **từng khóa fact** sau join. Hai phép tính có thể cùng tổng tiền nhưng một đơn bị nhân đôi và một đơn khác bị mất. Đối soát theo khóa sẽ phát hiện sai lệch này.

### 10.3. Ví dụ kiểm thử Java

~~~java
// Đặt trong một phương thức kiểm thử có danh sách orders/customers
// như ví dụ ở phần 6.
var output = CompositeKeyJoin.leftJoin(orders, customers);

if (output.size() != orders.size()) {
    throw new AssertionError("LEFT JOIN changed fact row count");
}
long matched = output.stream()
        .filter(CompositeKeyJoin.EnrichedOrder::matched)
        .count();
if (matched != 3L) {
    throw new AssertionError("Wrong matched count");
}
var tenantB = output.stream()
        .filter(e -> e.tenantId().equals("B")
                && e.orderId().equals("DH01"))
        .findFirst().orElseThrow();
if (!"STANDARD".equals(tenantB.tier())) {
    throw new AssertionError("Cross-tenant join detected");
}
var missing = output.stream()
        .filter(e -> e.orderId().equals("DH03"))
        .findFirst().orElseThrow();
if (missing.matched()) {
    throw new AssertionError("Missing dimension was not detected");
}
~~~

Trong dự án thực, nên dùng JUnit hoặc framework tương đương và bổ sung ca trùng khóa dimension, trường null, dữ liệu đến muộn, temporal interval chồng nhau, retry và thay đổi partition. Đoạn mã minh họa không thay thế vòng kiểm định chuyên môn hay kiểm thử tích hợp với database/engine thực tế.

## 11. Bài thực hành tự kiểm tra

Giả sử một hệ thống bán hàng có fact:

~~~text
tenant=A, product=P01, amount=100
tenant=B, product=P01, amount=200
tenant=A, product=P02, amount=300
~~~

Dimension:

~~~text
tenant=A, product=P01, category=BOOK
tenant=B, product=P01, category=TOY
tenant=A, product=P02, category=OFFICE
~~~

**Câu hỏi 1.** Ghép chỉ theo `product` có đủ không? — **Không**, vì `P01` có nghĩa khác nhau giữa tenant A và B; hai dòng fact P01 mỗi dòng sẽ khớp hai dòng dimension, vừa sai category vừa nhân dòng.

**Câu hỏi 2.** Khóa đúng là gì? — `(tenant, product)` sau khi đã chuẩn hóa kiểu và giá trị theo hợp đồng nguồn.

**Câu hỏi 3.** Nếu dimension thiếu `(A,P02)` và mục tiêu là giữ mọi fact để báo cáo, dùng join nào? — **LEFT JOIN**, đồng thời gắn trạng thái `NOT_FOUND` để phân biệt đơn chưa làm giàu với đơn đã ghép.

**Câu hỏi 4.** Nếu dimension có hai phiên bản của `(A,P01)`, làm sao chọn? — Cần mốc thời gian và quy tắc version có thẩm quyền, ví dụ khoảng `validFrom <= eventTime < validTo`; kiểm tra không có hai phiên bản cùng hiệu lực.

**Câu hỏi 5.** Nếu LEFT JOIN mong muốn N:1 nhưng số dòng tăng từ 3 lên 5, nên kiểm tra điều gì? — Kiểm tra **khóa dimension bị trùng**, điều kiện khóa ghép thiếu thành phần, join lịch sử không lọc thời gian, và khả năng fact đã có bản sao. Không tiếp tục tính tổng cho đến khi giải quyết nguyên nhân.

**Câu hỏi 6.** Trong xử lý phân tán, hai phía dùng cùng dữ liệu và khóa nhưng số partition khác nhau, kết quả nghiệp vụ có được thay đổi không? — **Không**, nếu pipeline thực hiện join đúng, đầy đủ và xử lý retry nhất quán. Có thể cần shuffle hoặc broadcast, nhưng partition không được làm thay đổi quan hệ khớp.

Khi thiết kế bước **ghép và làm giàu**, hãy ghi rõ **grain của từng nguồn, khóa đơn hay khóa ghép, phạm vi duy nhất, bội số khớp, xử lý không khớp, quy tắc phiên bản và điều kiện thời gian**. Chỉ sau khi các điều kiện ấy được kiểm tra, phép join bằng Java Stream, SQL, batch, streaming hoặc engine phân tán mới có thể làm giàu dữ liệu mà không nhân bản bản ghi, rò rỉ ngữ cảnh tenant hay làm sai kết quả tổng hợp.
