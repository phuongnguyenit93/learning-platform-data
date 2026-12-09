# Đặc tả truy vấn trên mô hình đối tượng và ánh xạ sang quan hệ

Trong ứng dụng hướng đối tượng, dữ liệu thường được biểu diễn bằng các đối tượng có thuộc tính và tham chiếu đến nhau. Một đơn hàng tham chiếu khách hàng, chứa các dòng hàng; mỗi dòng hàng lại tham chiếu sản phẩm. Khi cần tìm dữ liệu, ta muốn diễn đạt điều kiện trên mô hình quen thuộc đó thay vì phải tự viết từng bước đọc bảng, nối khóa ngoại, tạo đối tượng và lắp lại đồ thị tham chiếu.

Các công nghệ ánh xạ đối tượng-quan hệ (Object-Relational Mapping, ORM) cung cấp ngôn ngữ truy vấn trên mô hình đối tượng. Với Java Persistence API (JPA), JPQL cho phép truy vấn entity và thuộc tính persistent của chúng. Nhà cung cấp JPA (persistence provider) phân tích truy vấn, ánh xạ tên entity và đường dẫn thuộc tính sang bảng/cột, sinh SQL rồi chuyển các dòng kết quả trở lại entity hoặc DTO. Người viết mô tả dữ liệu cần lấy; provider và database đảm nhận nhiều chi tiết thực thi.

Để hiểu cách này hoạt động, cần phân biệt ba lớp: mô hình đối tượng trong ứng dụng, mô hình quan hệ được lưu trong database và ngôn ngữ truy vấn nằm giữa hai mô hình đó.

## 1. Bắt đầu từ một mô hình đối tượng

Giả sử hệ thống bán hàng có các khái niệm sau:

- `Customer`: khách hàng có mã và tên.
- `PurchaseOrder`: đơn hàng có mã, trạng thái, thời điểm tạo và tham chiếu đến một khách hàng.
- `OrderLine`: dòng hàng thuộc một đơn hàng, tham chiếu đến một sản phẩm, có số lượng và đơn giá.
- `Product`: sản phẩm có mã và tên.

Quan hệ giữa các đối tượng có thể hình dung như sau:

```text
Customer 1 -------- * PurchaseOrder
                         |
                         | 1
                         |
                         *
                     OrderLine * -------- 1 Product
```

Trong Java, quan hệ này có thể được biểu diễn bằng tham chiếu và collection:

```java
class Customer {
    Long id;
    String name;
    List<PurchaseOrder> orders;
}

class PurchaseOrder {
    Long id;
    OrderStatus status;
    Instant createdAt;
    Customer customer;
    List<OrderLine> lines;
}

class OrderLine {
    Long id;
    PurchaseOrder order;
    Product product;
    int quantity;
    BigDecimal unitPrice;
}

class Product {
    Long id;
    String name;
}
```

Đồ thị đối tượng cho phép đi từ đơn hàng đến khách hàng qua `order.customer`, hoặc từ đơn hàng đến các dòng hàng qua `order.lines`. Đây là cách nhìn theo miền nghiệp vụ: đối tượng có danh tính, thuộc tính và quan hệ.

## 2. Mô hình đối tượng được lưu thành các quan hệ như thế nào?

Database quan hệ lưu dữ liệu dưới dạng bảng và khóa. Một cách ánh xạ phổ biến cho mô hình trên là:

| Bảng | Cột chính | Vai trò |
|---|---|---|
| `customer` | `id`, `name` | Một dòng cho mỗi khách hàng |
| `purchase_order` | `id`, `customer_id`, `status`, `created_at` | `customer_id` là khóa ngoại đến `customer.id` |
| `order_line` | `id`, `order_id`, `product_id`, `quantity`, `unit_price` | Hai khóa ngoại nối dòng hàng với đơn và sản phẩm |
| `product` | `id`, `name` | Một dòng cho mỗi sản phẩm |

Quan hệ một-nhiều thường được lưu bằng khóa ngoại ở phía nhiều. `PurchaseOrder.customer` là tham chiếu đến một khách hàng; trong bảng `purchase_order`, nó trở thành cột `customer_id`. `Customer.orders` là collection ở phía một; nó được tạo ra bằng cách tìm các dòng `purchase_order` có `customer_id` tương ứng.

Với JPA, một phần mapping có thể viết như sau (lược bỏ constructor, getter và các import):

```java
@Entity
@Table(name = "customer")
class Customer {
    @Id
    Long id;

    String name;

    @OneToMany(mappedBy = "customer")
    List<PurchaseOrder> orders = new ArrayList<>();
}

@Entity
@Table(name = "purchase_order")
class PurchaseOrder {
    @Id
    Long id;

    @Enumerated(EnumType.STRING)
    OrderStatus status;

    Instant createdAt;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "customer_id")
    Customer customer;

    @OneToMany(mappedBy = "order")
    List<OrderLine> lines = new ArrayList<>();
}
```

`mappedBy = "customer"` cho biết collection `Customer.orders` là phía nghịch đảo của quan hệ được ánh xạ bởi thuộc tính `PurchaseOrder.customer`. Khóa ngoại nằm ở bảng phía nhiều. Với `@ManyToMany`, mapping thường cần một bảng nối riêng. Một thuộc tính giá trị đơn giản có thể được ánh xạ trực tiếp sang cột; nhóm thuộc tính giá trị có thể dùng `@Embeddable` và `@Embedded`.

Trong JPA, `@ManyToOne` mặc định là `EAGER`, còn `@OneToMany` mặc định là `LAZY`. Ví dụ đặt `fetch = FetchType.LAZY` cho `customer` để trì hoãn việc tải quan hệ; với một số quan hệ đơn trị, `LAZY` được đặc tả như một gợi ý cho provider và khả năng trì hoãn thực tế phụ thuộc provider cùng cách tạo proxy/bytecode enhancement.

Tên entity và tên thuộc tính persistent trong JPQL thuộc mô hình JPA. Chúng có thể khác tên bảng và cột vật lý. Ví dụ, JPQL dùng `PurchaseOrder` và `createdAt`, còn database có thể lưu ở `purchase_order` và `created_at`. Annotation `@Table`, `@Column`, `@JoinColumn` hoặc cấu hình mapping xác định mối liên hệ đó.

## 3. JPQL truy vấn entity và thuộc tính, không truy vấn tên bảng trực tiếp

Nếu cần tìm các đơn đã thanh toán của một khách hàng, JPQL có thể viết:

```java
String jpql = """
    SELECT o
    FROM PurchaseOrder o
    JOIN o.customer c
    WHERE c.id = :customerId
      AND o.status = :status
    ORDER BY o.createdAt DESC, o.id DESC
    """;

List<PurchaseOrder> result = entityManager
    .createQuery(jpql, PurchaseOrder.class)
    .setParameter("customerId", customerId)
    .setParameter("status", OrderStatus.PAID)
    .getResultList();
```

Truy vấn mô tả entity cần lấy, quan hệ cần nối, điều kiện lọc và thứ tự kết quả. `PurchaseOrder` là tên entity, `o.customer` là thuộc tính quan hệ, `c.id` và `o.status` là thuộc tính persistent. `:customerId` và `:status` là tham số có tên được gán giá trị riêng.

Provider có thể dịch truy vấn này thành SQL gần tương đương:

```sql
SELECT o.id, o.customer_id, o.status, o.created_at
FROM purchase_order o
JOIN customer c ON c.id = o.customer_id
WHERE c.id = ?
  AND o.status = ?
ORDER BY o.created_at DESC, o.id DESC;
```

SQL thực tế có thể chọn thêm cột, dùng alias khác, thêm điều kiện discriminator hoặc thực hiện nhiều truy vấn tùy mapping và provider. Đoạn SQL chỉ minh họa quan hệ giữa hai cách diễn đạt; không phải cam kết về chuỗi SQL chính xác.

JPQL cho phép người viết tập trung vào mô hình ứng dụng. Provider đảm nhiệm việc chuyển tên thuộc tính thành cột, nối khóa ngoại và ánh xạ kết quả thành object. Database tiếp tục chọn kế hoạch vật lý như index scan, table scan, join algorithm và thứ tự join.

## 4. Điều hướng quan hệ và JOIN

JPQL hỗ trợ điều hướng từ một entity qua thuộc tính quan hệ. Ví dụ `o.customer.name` truy cập tên khách hàng từ đơn hàng. Với quan hệ đơn trị, điều hướng đường dẫn có thể tạo phép nối ngầm; nếu muốn nhìn rõ cấu trúc truy vấn hoặc đặt điều kiện trên alias, nên viết `JOIN` tường minh:

```jpql
SELECT o
FROM PurchaseOrder o
JOIN o.customer c
WHERE c.name = :customerName
```

`JOIN` mặc định là inner join: đơn hàng không có khách hàng phù hợp sẽ không xuất hiện trong kết quả. Nếu cần giữ các entity phía trái ngay cả khi không có quan hệ phù hợp, dùng `LEFT JOIN`:

```jpql
SELECT c
FROM Customer c
LEFT JOIN c.orders o ON o.status = :status
WHERE c.id = :customerId
```

Trong ví dụ này, khách hàng vẫn có thể xuất hiện dù không có đơn ở trạng thái được chọn. Điều kiện trạng thái được đặt trong `ON`, nên nó giới hạn các đơn được nối. Nếu chuyển điều kiện `o.status = :status` sang `WHERE`, các dòng mở rộng có `o.status` là `NULL` có thể bị loại, làm mất tác dụng giữ hàng của outer join. Điều kiện `ON` cho association join được hỗ trợ từ JPA 2.1; nếu dùng phiên bản cũ hơn, cần kiểm tra cú pháp và khả năng tương thích của provider.

Với collection, một đơn hàng có thể có nhiều dòng hàng. Truy vấn:

```jpql
SELECT o
FROM PurchaseOrder o
JOIN o.lines line
WHERE line.product.id = :productId
```

có thể tạo nhiều dòng kết quả quan hệ cho cùng một đơn nếu nhiều dòng hàng của đơn cùng thỏa điều kiện. Nếu hợp đồng muốn mỗi đơn xuất hiện một lần trong danh sách entity, dùng `SELECT DISTINCT o`. Cần phân biệt số dòng sau join với số entity gốc: phép nối có thể nhân số dòng mà không tạo thêm đơn hàng thực tế.

## 5. Entity query và DTO projection phục vụ hai mục đích khác nhau

`SELECT o` trả về entity `PurchaseOrder`. Entity được quản lý bởi persistence context trong phạm vi ngữ cảnh persistence phù hợp. Nếu cùng một entity identity được nạp nhiều lần trong cùng persistence context, JPA thường duy trì cùng một instance managed cho identity đó.

Nhưng nhiều màn hình chỉ cần một vài trường, không cần toàn bộ entity và quan hệ. Khi đó, DTO projection giúp xác định chính xác dữ liệu đầu ra:

```java
public record OrderSummary(
    Long orderId,
    String customerName,
    BigDecimal total
) {}
```

```jpql
SELECT new com.example.OrderSummary(
    o.id,
    c.name,
    SUM(line.quantity * line.unitPrice)
)
FROM PurchaseOrder o
JOIN o.customer c
JOIN o.lines line
WHERE o.status = :status
GROUP BY o.id, c.name
ORDER BY SUM(line.quantity * line.unitPrice) DESC, o.id
```

JPQL constructor expression `new` gọi constructor DTO phù hợp với danh sách biểu thức được chọn. Lớp DTO phải có constructor tương thích; record có thể dùng constructor canonical nếu phiên bản Java/JPA provider hỗ trợ kiểu projection này. Truy vấn nhóm theo đơn và tên khách hàng, sau đó tính tổng từ các dòng hàng.

DTO projection phù hợp cho báo cáo, danh sách đọc và API response vì chỉ lấy dữ liệu cần thiết, giảm việc nạp entity và tránh vô tình kích hoạt quan hệ lazy. Đổi lại, DTO không phải entity managed; thay đổi DTO không tự được JPA theo dõi để ghi ngược vào database.

## 6. Fetching quan hệ: JOIN không đồng nghĩa với FETCH JOIN

Một truy vấn có thể dùng `JOIN` để lọc theo quan hệ nhưng vẫn chỉ chọn entity gốc. Nếu sau đó mã ứng dụng đọc `order.customer`, provider có thể tải khách hàng theo chiến lược fetch đã cấu hình. Để yêu cầu nạp quan hệ trong cùng truy vấn, JPQL có `JOIN FETCH`:

```jpql
SELECT o
FROM PurchaseOrder o
JOIN FETCH o.customer
WHERE o.status = :status
```

Truy vấn này vừa chọn đơn hàng vừa yêu cầu nạp khách hàng liên quan. Nó hữu ích khi biết chắc phần xử lý tiếp theo cần `customer` và muốn tránh truy vấn bổ sung cho từng đơn.

Quan hệ collection cần thận trọng hơn:

```jpql
SELECT DISTINCT o
FROM PurchaseOrder o
LEFT JOIN FETCH o.lines
WHERE o.id = :orderId
```

Một đơn có nhiều dòng hàng làm hàng kết quả SQL bị nhân lên. `DISTINCT` có thể cần thiết để loại trùng entity gốc ở kết quả JPQL, nhưng không xóa chi phí truyền và xử lý các dòng đã nhân lên ở database/provider.

Không nên fetch join một collection lớn trong truy vấn có phân trang nếu chưa hiểu rõ hành vi của provider. Join collection làm thay đổi số dòng vật lý, nên database khó áp dụng giới hạn dòng theo cách tương đương với giới hạn số đơn. Một số provider cảnh báo, từ chối hoặc phải phân trang trong bộ nhớ. Với danh sách lớn, cân nhắc truy vấn ID theo trang rồi nạp quan hệ theo batch, dùng entity graph hoặc truy vấn DTO phù hợp.

## 7. Lazy loading và lỗi N+1

ORM thường cho phép trì hoãn việc tải quan hệ đến khi ứng dụng truy cập. Điều này giúp không phải nạp toàn bộ object graph cho mọi truy vấn. Nhưng nếu truy cập một quan hệ lazy bên trong vòng lặp, ứng dụng có thể vô tình tạo ra nhiều truy vấn.

Ví dụ:

```java
List<PurchaseOrder> orders = entityManager
    .createQuery(
        "SELECT o FROM PurchaseOrder o WHERE o.status = :status",
        PurchaseOrder.class
    )
    .setParameter("status", OrderStatus.PAID)
    .getResultList();

for (PurchaseOrder order : orders) {
    System.out.println(order.customer.name);
}
```

Nếu khách hàng chưa được nạp và provider tải riêng từng khách hàng, một truy vấn lấy danh sách đơn cộng thêm nhiều truy vấn lấy khách hàng có thể xuất hiện. Đây là vấn đề N+1: một truy vấn chính và N truy vấn bổ sung.

Có thể giải quyết bằng fetch join, entity graph, batch fetching hoặc DTO projection, tùy nhu cầu. Không nên mặc định mọi quan hệ phải eager; nạp quá nhiều dữ liệu cũng làm tăng chi phí bộ nhớ, băng thông và thời gian xử lý. Hãy thiết kế fetch plan theo trường hợp sử dụng cụ thể.

Lazy association thường chỉ có thể được tải khi persistence context còn hoạt động. Nếu truy cập quan hệ sau khi entity manager/session đã đóng, có thể gặp `LazyInitializationException` hoặc lỗi tương đương tùy provider. Vì vậy, cần xác định ranh giới giao dịch và chuyển dữ liệu cần thiết thành DTO trước khi rời khỏi lớp truy cập dữ liệu.

## 8. Truy vấn động và Criteria API

JPQL dạng chuỗi phù hợp khi cấu trúc truy vấn tương đối cố định. Nếu bộ lọc thay đổi theo nhiều điều kiện tùy chọn, nối chuỗi SQL/JPQL bằng cách ghép giá trị đầu vào dễ dẫn đến lỗi và rủi ro injection. Có thể xây dựng truy vấn bằng Criteria API:

```java
CriteriaBuilder cb = entityManager.getCriteriaBuilder();
CriteriaQuery<PurchaseOrder> query =
    cb.createQuery(PurchaseOrder.class);
Root<PurchaseOrder> order = query.from(PurchaseOrder.class);
Join<PurchaseOrder, Customer> customer =
    order.join("customer", JoinType.INNER);

List<Predicate> conditions = new ArrayList<>();
conditions.add(cb.equal(customer.get("id"), customerId));

if (status != null) {
    conditions.add(cb.equal(order.get("status"), status));
}

query.select(order)
    .where(conditions.toArray(Predicate[]::new))
    .orderBy(cb.desc(order.get("createdAt")), cb.desc(order.get("id")));

List<PurchaseOrder> result = entityManager
    .createQuery(query)
    .getResultList();
```

Criteria API biểu diễn truy vấn bằng đối tượng có kiểu và có thể ghép predicate theo điều kiện. Ví dụ dùng tên thuộc tính dạng chuỗi để ngắn gọn; có thể dùng static metamodel do công cụ sinh để kiểm tra thuộc tính ở thời điểm biên dịch. Dù dùng JPQL hay Criteria, giá trị đầu vào vẫn nên được truyền dưới dạng parameter thay vì ghép trực tiếp vào câu truy vấn.

## 9. Tham số hóa và an toàn truy vấn

Không nối trực tiếp dữ liệu người dùng vào JPQL:

```java
// Không nên: ghép chuỗi đầu vào thành cú pháp truy vấn
String jpql = "SELECT o FROM PurchaseOrder o WHERE o.status = '"
    + userInput + "'";
```

Hãy dùng tham số:

```java
TypedQuery<PurchaseOrder> query = entityManager.createQuery(
    "SELECT o FROM PurchaseOrder o WHERE o.status = :status",
    PurchaseOrder.class
);
query.setParameter("status", status);
```

Parameter binding giữ giá trị tách khỏi cú pháp truy vấn, giúp provider xử lý kiểu dữ liệu và giảm nguy cơ injection. Tên bảng, tên thuộc tính hoặc hướng sắp xếp thường không thể truyền như một value parameter; nếu cần chọn động các cấu trúc đó, hãy ánh xạ input qua danh sách cho phép (allowlist) do ứng dụng kiểm soát.

## 10. Provider dịch truy vấn và database tối ưu kế hoạch

Khi nhận JPQL, provider thường thực hiện các bước khái quát:

1. Phân tích cú pháp và kiểm tra tên entity, thuộc tính, hàm và kiểu biểu thức.
2. Dựa vào metadata mapping để xác định bảng, cột, khóa ngoại, discriminator và join cần thiết.
3. Sinh SQL phù hợp với dialect của database và gắn tham số.
4. Database phân tích SQL, chọn kế hoạch vật lý và thực thi.
5. Provider đọc các dòng kết quả, tạo entity hoặc DTO, quản lý identity và trạng thái persistence context.

JPQL không quy định database phải join theo thứ tự nào, dùng index nào hoặc đọc bảng bằng thuật toán nào. Query planner có thể thay đổi kế hoạch khi thống kê, dữ liệu, index hoặc phiên bản database thay đổi. Miễn là kết quả vẫn thỏa ngữ nghĩa truy vấn, kế hoạch vật lý có thể khác nhau.

Vì vậy, một truy vấn JPQL ngắn không bảo đảm SQL sinh ra luôn rẻ. Join nhiều collection, fetch quá nhiều cột, điều kiện không dùng được index hoặc lazy loading trong vòng lặp vẫn có thể tạo chi phí lớn. Khi hiệu năng quan trọng, hãy xem SQL thực tế, số lượng truy vấn, số dòng trả về và execution plan của database.

## 11. Null, collection rỗng và tính đa hình

Trong mô hình đối tượng, một tham chiếu quan hệ có thể là `null`, còn collection thường có thể rỗng. Hai trạng thái này cần được xử lý rõ trong truy vấn:

- `JOIN` (inner join) loại entity không có quan hệ phù hợp.
- `LEFT JOIN` giữ entity bên trái dù quan hệ bên phải không tồn tại.
- Điều kiện so sánh với `NULL` cần dùng `IS NULL` hoặc `IS NOT NULL`; `= NULL` không phải cách kiểm tra đúng.
- Điều hướng qua một quan hệ có thể làm phát sinh join ngầm và loại các dòng không có quan hệ, vì vậy hãy viết join tường minh khi ngữ nghĩa cần rõ ràng.

JPA hỗ trợ truy vấn đa hình trên entity hierarchy. Truy vấn một entity cha thường có thể trả về các instance thuộc lớp con phù hợp với mapping. Điều này giúp câu truy vấn làm việc với kiểu miền thay vì phải tự liệt kê mọi bảng con, nhưng cách lưu trữ inheritance (single table, joined hoặc table per class) ảnh hưởng đến SQL được sinh.

## 12. Bulk update/delete và trạng thái persistence context

JPQL cũng hỗ trợ bulk update và delete, ví dụ:

```jpql
UPDATE PurchaseOrder o
SET o.status = :newStatus
WHERE o.createdAt < :cutoff
  AND o.status = :oldStatus
```

Bulk operation được thực hiện trực tiếp trên dữ liệu database và không cập nhật từng entity managed trong persistence context như khi sửa từng object rồi flush. Vì vậy, các entity đã được nạp trước đó có thể trở nên stale so với database. Sau bulk update/delete, ứng dụng thường cần flush trước nếu có thay đổi pending và clear hoặc refresh persistence context phù hợp để tránh đọc trạng thái cũ. Bulk operation cũng không có cùng vòng đời callback/cascade như thao tác thay đổi từng entity; hãy kiểm tra ngữ nghĩa JPA trước khi dùng.

## 13. Khi nào dùng JPQL, Criteria hay native SQL?

| Cách truy vấn | Phù hợp khi | Đánh đổi cần biết |
|---|---|---|
| JPQL | Truy vấn ổn định, làm việc trên entity và thuộc tính | Cần hiểu mapping và fetch plan |
| Criteria API | Bộ lọc và cấu trúc truy vấn được ghép động | Mã dài và nhiều đối tượng truy vấn hơn |
| DTO projection | Chỉ cần một tập trường cụ thể cho báo cáo/API | Kết quả không phải entity managed |
| Native SQL | Cần tính năng đặc thù database, CTE, window function hoặc tối ưu đặc biệt | Gắn chặt hơn với schema và dialect; mapping kết quả cần rõ |

Không phải mọi truy vấn đều nên trả về entity. Truy vấn đọc danh sách lớn thường phù hợp với DTO projection; thao tác cập nhật domain có thể cần entity managed để giữ invariant và lifecycle. Chọn hình thức truy vấn theo mục tiêu sử dụng dữ liệu.

## 14. Kiểm thử và đo lường truy vấn đối tượng

Một truy vấn đúng về cú pháp vẫn có thể sai về ngữ nghĩa hoặc gây ra chi phí không mong muốn. Bộ kiểm thử nên bao gồm:

1. Entity không có quan hệ tùy chọn để xác nhận inner join và left join khác nhau như dự kiến.
2. Entity có nhiều phần tử trong collection để kiểm tra nhân dòng và `DISTINCT`.
3. Dữ liệu có quan hệ null và collection rỗng.
4. Điều kiện lọc có và không có tham số tùy chọn.
5. Projection có giá trị `NULL`, aggregate và grouping.
6. Truy vấn phân trang kết hợp fetch plan để phát hiện hành vi phân trang trên collection join.
7. Persistence context có entity đã nạp trước khi chạy bulk update/delete.

Đối với hiệu năng, ghi nhận số SQL được thực thi, số lần tải quan hệ, số dòng trả về và thời gian database. Bật logging SQL trong môi trường phát triển hoặc dùng công cụ quan sát của provider. Với truy vấn chậm, xem execution plan và kiểm tra index trên khóa ngoại, cột lọc và cột sắp xếp. Dùng dữ liệu gần quy mô thực tế; một truy vấn chạy nhanh trên vài dòng thử nghiệm có thể rất chậm khi dữ liệu tăng.

## 15. Cách đọc một truy vấn đối tượng như đặc tả

Khi đọc một JPQL hoặc Criteria query, hãy xác định:

1. **Entity gốc:** đối tượng nào là đơn vị kết quả chính?
2. **Quan hệ:** truy vấn điều hướng qua tham chiếu đơn trị hay collection? Dùng inner join hay outer join?
3. **Điều kiện:** điều kiện nằm ở `WHERE` hay `ON`, và có làm mất các entity không có quan hệ không?
4. **Hình dạng kết quả:** trả entity, scalar, aggregate hay DTO projection?
5. **Multiplicity:** join collection có thể làm lặp entity gốc không? Có cần `DISTINCT` không?
6. **Fetch plan:** quan hệ nào được tải ngay, quan hệ nào có thể gây lazy query về sau?
7. **Thứ tự và phân trang:** có `ORDER BY` đầy đủ và khóa phá hòa chưa? Phân trang có tương thích với fetch join không?
8. **Chi phí:** provider sinh bao nhiêu SQL, database chọn kế hoạch nào và có nguy cơ N+1 không?

Truy vấn trên mô hình đối tượng cho phép mô tả dữ liệu theo entity và quan hệ gần với ngôn ngữ miền. Ánh xạ ORM chuyển đặc tả đó thành thao tác quan hệ và tạo lại entity hoặc DTO từ kết quả. Hiểu cả hai phía giúp tận dụng tính khai báo mà vẫn kiểm soát được join, số lượng truy vấn, vòng đời object và hiệu năng database.
