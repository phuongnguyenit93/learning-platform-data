# Lựa chọn API truy vấn theo mức kiểm soát và khả năng bảo trì

Trong ứng dụng hướng đối tượng, dữ liệu thường được biểu diễn thành object như `Customer`, `Order`, `Product` hoặc `Invoice`. Khi cần tìm, lọc, kết hợp, sắp xếp và tổng hợp các object, ta có nhiều cách diễn đạt: gọi phương thức repository, viết JPQL, xây dựng Criteria API, dùng một query DSL, viết SQL trực tiếp hoặc xử lý collection bằng Java Stream.

Mỗi API tạo ra một điểm cân bằng khác nhau giữa **mức kiểm soát truy vấn** và **khả năng bảo trì**. API càng gần mô hình dữ liệu của ứng dụng thường dễ đọc và dễ tái sử dụng hơn cho nghiệp vụ phổ biến. API càng gần SQL thường cho phép tận dụng đầy đủ khả năng của hệ quản trị và kiểm soát kế hoạch dữ liệu tốt hơn. Không có API tốt nhất cho mọi tình huống: lựa chọn phụ thuộc độ phức tạp truy vấn, tính động của điều kiện, yêu cầu hiệu năng, tính di động, khả năng kiểm thử và kỹ năng của nhóm.

Điều quan trọng là chọn đúng nơi thực hiện truy vấn. Java Stream phù hợp với dữ liệu đã nằm trong bộ nhớ; SQL và các API ORM phù hợp khi cần để database lọc, nối, phân trang hoặc tổng hợp dữ liệu. Nếu tải hàng trăm nghìn hàng về ứng dụng rồi mới lọc, một pipeline Stream ngắn gọn vẫn có thể tạo ra thiết kế tốn bộ nhớ và chậm hơn nhiều so với một truy vấn được đẩy xuống database.

## 1. Hai câu hỏi trước khi chọn API

### Truy vấn chạy ở đâu?

Hãy xác định dữ liệu đang ở đâu tại thời điểm truy vấn:

- **Trong bộ nhớ:** collection hoặc object graph đã được tải vào JVM. Java Stream có thể lọc, biến đổi và tổng hợp các phần tử đó.
- **Trong cơ sở dữ liệu:** dữ liệu vẫn nằm ở database. SQL, JPQL, Criteria API, Query DSL hoặc repository sẽ mô tả truy vấn để database xử lý gần nơi dữ liệu được lưu.
- **Trong nhiều nguồn:** cần phối hợp dữ liệu từ database, dịch vụ, cache hoặc tệp. Có thể truy vấn từng nguồn bằng API phù hợp rồi kết hợp ở một tầng ứng dụng, hoặc dùng nền tảng tích hợp/chuyên biệt nếu yêu cầu lớn.

Vị trí thực thi ảnh hưởng đến lượng dữ liệu truyền qua mạng, bộ nhớ ứng dụng, khả năng dùng chỉ mục, transaction và cách tối ưu. Một phép `filter` trên Java Stream không tự động trở thành điều kiện `WHERE` ở database.

Ví dụ, nếu `orders` là một `List<Order>` đã có sẵn trong bộ nhớ, ta có thể viết:

```java
List<Order> recentPaid = orders.stream()
    .filter(order -> order.status() == Status.PAID)
    .filter(order -> !order.createdAt().isBefore(cutoff))
    .toList();
```

Nhưng nếu `orders` đại diện cho hàng triệu bản ghi trong database, tải toàn bộ rồi mới lọc thường là quyết định không phù hợp. Hãy để database thực hiện điều kiện và chỉ trả về các hàng cần thiết.

### Truy vấn đơn giản hay động và phức tạp?

Một truy vấn có thể là:

- Điều kiện cố định, dễ diễn đạt bằng tên phương thức.
- Một vài bộ lọc tùy chọn theo màn hình tìm kiếm.
- Nhiều phép join, subquery, aggregate, window function hoặc CTE.
- Truy vấn báo cáo cần projection, phân trang và thứ tự xác định.
- Truy vấn phụ thuộc dialect hoặc tính năng đặc thù của database.

Truy vấn càng động hoặc phức tạp, API cần càng đủ khả năng biểu đạt mà không làm mã trở nên khó đọc. Một tên phương thức repository rất tiện cho truy vấn ngắn nhưng có thể trở thành chuỗi tên dài khó bảo trì. Ngược lại, SQL tường minh rất mạnh nhưng có thể khiến logic truy vấn bị phân tán nếu không được đặt trong một module có trách nhiệm rõ.

## 2. Các mức API truy vấn phổ biến

Bảng sau là bản đồ định hướng. Các công nghệ cụ thể có thể khác nhau về cú pháp và tính năng, nhưng thường nằm ở những nhóm này.

| API | Mức kiểm soát | Điểm mạnh về bảo trì | Giới hạn thường gặp |
|---|---|---|---|
| Repository method derivation | Thấp đến vừa | Ngắn, gần ngôn ngữ nghiệp vụ, dễ dùng lại | Tên phương thức dài khi nhiều điều kiện; khó diễn đạt truy vấn phức tạp |
| Query by Example | Thấp | Nhanh cho tìm kiếm đơn giản theo mẫu object | Hạn chế với OR phức tạp, join, aggregate và điều kiện tùy biến sâu |
| JPQL/HQL | Vừa | Truy vấn trên entity và thuộc tính object; tương đối rõ | Phụ thuộc ORM; không biểu đạt trực tiếp mọi tính năng SQL |
| Criteria API / Specification | Vừa đến cao | Ghép điều kiện động có cấu trúc; phù hợp bộ lọc tùy chọn | Dài dòng, dễ phân mảnh thành nhiều lớp nhỏ khó theo dõi |
| Query DSL có kiểu | Cao | Fluent API, tái sử dụng predicate, hỗ trợ refactor | Cần thư viện/công cụ sinh kiểu; đội ngũ phải học DSL |
| Native SQL / JDBC | Rất cao | Kiểm soát SQL, projection, hint và tính năng database | Gắn với schema/dialect; mapping và bảo trì do nhóm tự quản nhiều hơn |
| Java Stream | Cao trong bộ nhớ | Biểu đạt pipeline biến đổi collection rõ ràng | Không thay thế truy vấn database; chỉ xử lý dữ liệu đã có trong JVM |

Mức kiểm soát ở đây nói về khả năng điều khiển biểu thức truy vấn, projection, join, tính năng database và cách truy cập dữ liệu. Nó không có nghĩa API có mức kiểm soát cao sẽ luôn nhanh hơn. Database vẫn có quyền chọn execution plan và cần được đo bằng số liệu thực tế.

## 3. Repository method derivation: lựa chọn tốt cho truy vấn phổ biến

Repository là ranh giới truy cập dữ liệu. Với các framework như Spring Data, ta có thể khai báo phương thức theo quy ước tên và framework suy ra truy vấn tương ứng.

```java
public interface OrderRepository extends
        JpaRepository<Order, Long>, JpaSpecificationExecutor<Order> {
    List<Order> findByCustomerIdAndStatus(
        Long customerId,
        OrderStatus status
    );

    Page<Order> findByStatusAndCreatedAtAfter(
        OrderStatus status,
        Instant cutoff,
        Pageable pageable
    );
}
```

Người đọc nhìn thấy mục đích truy vấn ngay trong tên phương thức. Repository che giấu chi tiết tạo câu SQL/JPQL, binding tham số và chuyển kết quả thành entity. Đây là mức trừu tượng hữu ích cho thao tác CRUD và các điều kiện đơn giản, ổn định.

### Khi nào nên dùng?

- Điều kiện có số lượng nhỏ và ít thay đổi.
- Truy vấn trả về entity hoặc projection đơn giản.
- Tên phương thức có thể diễn đạt rõ ý nghĩa nghiệp vụ.
- Nhóm muốn chuẩn hóa cách truy cập dữ liệu qua repository.

### Khi nào tên phương thức trở thành vấn đề?

Một truy vấn tìm đơn theo trạng thái, khách hàng, khoảng ngày, tổng tiền, vùng giao hàng, sắp xếp và nhiều điều kiện OR có thể tạo ra tên rất dài. Tên dài làm người đọc khó xác định nhóm điều kiện, khó tái sử dụng một phần predicate và khó thêm các bộ lọc tùy chọn.

Không nên tạo hàng chục overload chỉ để biểu diễn mọi tổ hợp bộ lọc. Khi truy vấn có nhiều nhánh hoặc điều kiện động, chuyển sang Specification, Criteria API, Query DSL hoặc một truy vấn được đặt tên rõ ràng thường dễ bảo trì hơn.

## 4. Query by Example: tìm theo mẫu object

Query by Example (QBE) cho phép tạo một object mẫu rồi tìm các bản ghi có thuộc tính khớp theo cấu hình matcher. Ví dụ với Spring Data:

```java
Customer probe = new Customer();
probe.setCity("Da Nang");
probe.setStatus(CustomerStatus.ACTIVE);

ExampleMatcher matcher = ExampleMatcher.matching()
    .withIgnoreNullValues()
    .withStringMatcher(ExampleMatcher.StringMatcher.CONTAINING)
    .withIgnoreCase();

Example<Customer> example = Example.of(probe, matcher);
List<Customer> matches = customerRepository.findAll(example);
```

Object mẫu diễn đạt các giá trị cần tìm. Cấu hình matcher quyết định cách so khớp chuỗi và cách xử lý thuộc tính null. Điều này phù hợp với màn hình tìm kiếm đơn giản có các trường tùy chọn.

QBE có giới hạn: nó không phải ngôn ngữ truy vấn tổng quát. Những điều kiện như `amount > x`, OR lồng nhau, join nhiều quan hệ, aggregate, subquery hoặc logic phức tạp thường không phù hợp. Cũng cần phân biệt “thuộc tính null nghĩa là bỏ qua điều kiện” với “tìm các bản ghi có thuộc tính thật sự NULL”; hai yêu cầu này khác nhau.

## 5. JPQL/HQL: truy vấn trên mô hình object

JPQL (Jakarta Persistence Query Language) truy vấn entity và thuộc tính của entity, thay vì bảng và cột vật lý. HQL là ngôn ngữ truy vấn của Hibernate, có nhiều điểm tương đồng với JPQL và có thể mở rộng thêm tính năng theo phiên bản.

Ví dụ:

```java
String jpql = """
    select o
    from Order o
    where o.customer.id = :customerId
      and o.status = :status
      and o.createdAt >= :cutoff
    order by o.createdAt desc, o.id desc
    """;

List<Order> result = entityManager.createQuery(jpql, Order.class)
    .setParameter("customerId", customerId)
    .setParameter("status", OrderStatus.PAID)
    .setParameter("cutoff", cutoff)
    .getResultList();
```

JPQL dùng `Order`, `customer`, `status`, `createdAt` theo mô hình entity. ORM chuyển truy vấn thành SQL phù hợp database. Người viết không cần gắn trực tiếp với tên bảng hoặc cột vật lý trong truy vấn.

### Ưu điểm

- Truy vấn gần với mô hình object và quan hệ entity.
- Có thể trả về entity hoặc projection.
- ORM quản lý mapping và tham số.
- Tương đối dễ đọc với truy vấn có cấu trúc vừa phải.

### Giới hạn

- Không phải mọi tính năng SQL đều có trong JPQL chuẩn.
- Truy vấn phức tạp có thể cần native SQL hoặc extension riêng của provider.
- Cần hiểu fetch strategy, lazy loading, persistence context và số câu SQL thực tế.
- Truy vấn trả entity có thể kéo theo nhiều dữ liệu hơn mức màn hình cần.

JPQL giúp trừu tượng hóa schema vật lý nhưng không loại bỏ nhu cầu hiểu SQL. Hãy xem câu SQL được sinh ra, số lần truy vấn, lượng hàng trả về và execution plan khi tối ưu hiệu năng.

## 6. Criteria API và Specification: xây dựng truy vấn động

Khi bộ lọc phụ thuộc vào lựa chọn người dùng, ta thường không biết trước tất cả điều kiện cần áp dụng. Criteria API cho phép xây dựng truy vấn bằng các đối tượng biểu diễn root, path, predicate, join, order và selection.

Ví dụ một truy vấn tìm đơn với các bộ lọc tùy chọn:

```java
CriteriaBuilder cb = entityManager.getCriteriaBuilder();
CriteriaQuery<Order> cq = cb.createQuery(Order.class);
Root<Order> order = cq.from(Order.class);

List<Predicate> predicates = new ArrayList<>();

if (customerId != null) {
    predicates.add(cb.equal(
        order.get("customer").get("id"), customerId
    ));
}

if (status != null) {
    predicates.add(cb.equal(order.get("status"), status));
}

if (from != null) {
    predicates.add(cb.greaterThanOrEqualTo(
        order.get("createdAt"), from
    ));
}

cq.select(order)
  .where(predicates.toArray(Predicate[]::new))
  .orderBy(cb.desc(order.get("createdAt")), cb.desc(order.get("id")));

List<Order> result = entityManager.createQuery(cq).getResultList();
```

Điều kiện chỉ được thêm khi tham số tương ứng có giá trị. Điều này tránh phải viết nhiều truy vấn gần giống nhau cho từng tổ hợp bộ lọc.

### Type safety của Criteria API

Ví dụ trên dùng tên thuộc tính dạng chuỗi (`"status"`, `"createdAt"`), nên lỗi chính tả có thể chỉ được phát hiện lúc chạy. JPA static metamodel có thể cung cấp tham chiếu thuộc tính có kiểu:

```java
predicates.add(cb.equal(order.get(Order_.status), status));
```

Metamodel thường được sinh trong quá trình build. Nó giúp phát hiện một số lỗi thuộc tính lúc biên dịch và hỗ trợ refactor. Tuy nhiên, Criteria API vẫn có thể dài dòng và khó đọc khi nhiều join, subquery và nhánh điều kiện được lắp ghép.

### Specification để tái sử dụng predicate

Với Spring Data JPA, `Specification<T>` cho phép đóng gói từng điều kiện rồi kết hợp bằng `and` hoặc `or`:

```java
public final class OrderSpecifications {
    public static Specification<Order> hasStatus(OrderStatus status) {
        return (root, query, cb) ->
            status == null ? cb.conjunction()
                           : cb.equal(root.get(Order_.status), status);
    }

    public static Specification<Order> belongsTo(Long customerId) {
        return (root, query, cb) ->
            customerId == null ? cb.conjunction()
                               : cb.equal(root.get(Order_.customer).get(Customer_.id), customerId);
    }
}
```

Khi gọi:

```java
Specification<Order> spec = Specification
    .where(OrderSpecifications.hasStatus(status))
    .and(OrderSpecifications.belongsTo(customerId));

Page<Order> page = orderRepository.findAll(spec, pageable);
```

Mỗi specification thể hiện một quy tắc có tên và có thể dùng lại. Tuy nhiên, không nên chia truy vấn thành quá nhiều specification nhỏ chỉ để tăng tính tái sử dụng. Nếu luồng đọc trở thành một chuỗi dài các lớp khó lần theo, hãy gom các điều kiện có quan hệ thành một đơn vị dễ hiểu.

### Khi nào Criteria/Specification phù hợp?

- Bộ lọc có nhiều tham số tùy chọn.
- Nhiều màn hình cần dùng lại một số điều kiện nghiệp vụ.
- Cần kết hợp predicate theo logic `AND`/`OR`.
- Muốn giữ truy vấn trong mô hình ORM mà không ghép chuỗi JPQL thủ công.

Nếu truy vấn cần nhiều tính năng SQL chuyên sâu, projection phức tạp hoặc tối ưu đặc thù, Criteria API có thể làm tăng độ phức tạp mà không đem lại đủ lợi ích.

## 7. Query DSL: biểu đạt truy vấn bằng API fluent có cấu trúc

Query DSL là một ngôn ngữ truy vấn chuyên biệt được thể hiện qua API hoặc cú pháp riêng. Trong Java, thư viện như Querydsl hoặc jOOQ cung cấp cách viết biểu thức truy vấn có kiểu, thường hỗ trợ hoàn thành mã và refactor tốt hơn việc nối chuỗi.

### Querydsl minh họa

Với các kiểu Q được sinh từ entity, truy vấn có thể viết:

```java
QOrder order = QOrder.order;

List<Order> result = queryFactory
    .selectFrom(order)
    .where(
        order.status.eq(OrderStatus.PAID),
        customerId == null ? null : order.customer.id.eq(customerId),
        cutoff == null ? null : order.createdAt.goe(cutoff)
    )
    .orderBy(order.createdAt.desc(), order.id.desc())
    .fetch();
```

Ví dụ thể hiện cách ghép predicate và điều kiện tùy chọn. Cú pháp cụ thể phụ thuộc phiên bản và tích hợp Querydsl đang dùng.

### jOOQ minh họa

jOOQ mô hình hóa SQL bằng DSL có kiểu, thường dựa trên code generation từ schema database:

```java
var result = dsl
    .select(ORDERS.ID, ORDERS.STATUS, ORDERS.CREATED_AT)
    .from(ORDERS)
    .where(ORDERS.STATUS.eq("PAID"))
    .and(ORDERS.CREATED_AT.ge(cutoff))
    .orderBy(ORDERS.CREATED_AT.desc(), ORDERS.ID.desc())
    .fetch();
```

jOOQ gần SQL hơn JPQL và có thể biểu đạt nhiều tính năng riêng của database. Đổi lại, mô hình dữ liệu và code generation cần được quản lý cùng schema.

### Điểm mạnh và chi phí

DSL có kiểu giúp phát hiện nhiều lỗi tên cột, kiểu dữ liệu và phép toán ngay khi biên dịch. Các biểu thức có thể được tách thành hàm, tái sử dụng và kết hợp. Cú pháp fluent thường dễ đọc hơn Criteria API khi truy vấn phức tạp.

Chi phí gồm phụ thuộc thư viện, quy trình sinh mã, kiến thức DSL và mức độ phụ thuộc database. Một DSL quá tổng quát hoặc bị bọc qua nhiều lớp có thể che mất SQL thực tế. Hãy giữ khả năng quan sát truy vấn sinh ra và kiểm tra execution plan.

## 8. Native SQL và JDBC: kiểm soát trực tiếp

Khi cần tính năng đặc thù, truy vấn báo cáo phức tạp hoặc tối ưu sâu, native SQL có thể là lựa chọn phù hợp.

```java
String sql = """
    select customer_id, sum(total_amount) as revenue
    from orders
    where status = ?
      and created_at >= ?
    group by customer_id
    having sum(total_amount) >= ?
    order by revenue desc, customer_id
    """;

List<CustomerRevenue> rows = jdbcTemplate.query(
    sql,
    (rs, rowNum) -> new CustomerRevenue(
        rs.getLong("customer_id"),
        rs.getBigDecimal("revenue")
    ),
    "PAID",
    Timestamp.from(cutoff),
    minimumRevenue
);
```

SQL cho phép kiểm soát join, CTE, window function, aggregate, projection và các tính năng của hệ quản trị. JDBC hoặc thư viện truy cập dữ liệu ánh xạ hàng thành DTO theo cách ứng dụng chỉ định.

### Khi native SQL là lựa chọn hợp lý

- Truy vấn có nhiều phép tổng hợp hoặc window function.
- Cần CTE đệ quy, JSON operator, full-text search hoặc tính năng riêng của database.
- Cần kiểm soát projection để tránh tải entity graph lớn.
- Cần dùng hint hoặc cú pháp tối ưu đặc thù đã được đo và xác nhận.
- Truy vấn ổn định, quan trọng về hiệu năng và cần quan sát SQL chính xác.

### Chi phí cần quản lý

- Tên bảng/cột và dialect có thể gắn chặt với schema/database.
- Mapping từ hàng sang DTO/entity do nhóm thiết kế.
- Schema migration có thể làm native query lỗi nếu không có kiểm thử.
- Query có thể bỏ qua một số hành vi tiện ích của ORM như dirty checking hoặc tự động áp dụng filter, tùy cách tích hợp.

Native SQL không tự động khó bảo trì. Một truy vấn SQL có tên, tham số rõ, projection nhỏ và integration test tốt có thể dễ hiểu hơn một Criteria API rất dài. Vấn đề là đặt SQL ở đúng nơi, quản lý dialect và giữ nó đồng bộ với schema.

### Bảo vệ truy vấn động

Giá trị đầu vào phải được bind bằng parameter. Không nối trực tiếp chuỗi do người dùng cung cấp vào SQL. Tham số thường không thể thay thế tên bảng, tên cột hoặc từ khóa `ORDER BY`; nếu cần chọn cột sắp xếp động, dùng danh sách cho phép (allowlist) ánh xạ từ lựa chọn giao diện sang biểu thức SQL cố định.

```java
Map<String, String> allowedSorts = Map.of(
    "created", "created_at",
    "revenue", "total_amount"
);

String sortColumn = allowedSorts.get(requestedSort);
if (sortColumn == null) {
    throw new IllegalArgumentException("Unsupported sort field");
}
```

Sau đó chỉ ghép tên cột đã được chọn từ allowlist; các giá trị lọc vẫn dùng bind parameter. Cũng cần giới hạn page size và kiểm tra quyền truy cập theo tenant/người dùng.

## 9. Java Stream: truy vấn trên dữ liệu đã nằm trong bộ nhớ

Java Stream rất phù hợp để biểu đạt các phép biến đổi trên collection:

```java
Map<OrderStatus, Long> counts = loadedOrders.stream()
    .filter(order -> order.createdAt().isAfter(cutoff))
    .collect(Collectors.groupingBy(
        Order::status,
        Collectors.counting()
    ));
```

Stream không tự truy vấn database. Nếu `loadedOrders` là một collection đã được tải, mọi phần tử cần xét đã nằm trong JVM. Điều này có thể hợp lý với một tập dữ liệu nhỏ, cache hoặc kết quả đã được lấy về cho một nghiệp vụ khác.

### Khi nào không nên dùng Stream thay cho SQL?

Giả sử database có một triệu đơn nhưng giao diện chỉ cần 20 đơn gần nhất của một khách hàng. Tải cả triệu đơn rồi dùng `.filter(...).sorted(...).limit(20)` là lãng phí mạng và bộ nhớ. SQL có thể áp dụng `WHERE`, `ORDER BY` và `LIMIT` ngay ở database, đồng thời tận dụng chỉ mục phù hợp.

Hãy đưa phép lọc, join, phân trang và tổng hợp xuống database nếu dữ liệu đang ở đó và database có thể thực hiện hiệu quả. Dùng Stream sau khi đã lấy một tập kết quả có kích thước phù hợp để áp dụng logic thuần hoặc biến đổi không tiện biểu đạt trong query API.

### Stream trên kết quả ORM và lazy loading

Một số API ORM có thể trả Stream hoặc cursor từ database. Đây không giống `collection.stream()` trên dữ liệu đã tải đầy đủ. Stream kiểu cursor có thể giữ connection, statement, result set hoặc transaction mở trong lúc duyệt. Cần đóng Stream đúng cách, giữ transaction trong phạm vi cần thiết và tránh để Stream sống lâu hơn persistence context.

Nếu mỗi phần tử trong Stream truy cập một quan hệ lazy chưa được tải, ORM có thể phát sinh thêm truy vấn cho từng phần tử — hiện tượng N+1. Giải pháp có thể là projection, fetch strategy phù hợp, batch fetching hoặc truy vấn join được thiết kế có chủ đích. Không thêm fetch join tùy tiện vào truy vấn phân trang vì join collection có thể làm nhân số hàng và gây vấn đề với giới hạn trang.

## 10. Projection, pagination và hiệu năng là một phần của lựa chọn API

### Chỉ lấy dữ liệu cần dùng

Nếu màn hình chỉ cần ID, tên khách hàng và tổng doanh thu, không nhất thiết phải tải toàn bộ entity cùng các quan hệ. Projection hoặc DTO giúp giảm lượng dữ liệu truyền và tránh kích hoạt lazy loading không cần thiết.

JPQL có thể tạo DTO projection:

```java
select new com.example.CustomerRevenue(
    o.customer.id,
    o.customer.name,
    sum(o.totalAmount)
)
from Order o
where o.status = :status
group by o.customer.id, o.customer.name
```

Native SQL/JDBC cũng có thể ánh xạ trực tiếp kết quả vào DTO. Lựa chọn phụ thuộc mức độ phức tạp truy vấn và yêu cầu mapping.

### Pagination cần thứ tự ổn định

Phân trang theo offset cần thứ tự xác định. Nếu chỉ sắp xếp theo thời gian mà nhiều hàng có cùng timestamp, các hàng có thể đổi vị trí giữa các trang. Thêm khóa duy nhất làm tie-breaker giúp kết quả ổn định hơn:

```sql
ORDER BY created_at DESC, order_id DESC
```

Với tập dữ liệu rất lớn hoặc dữ liệu thay đổi thường xuyên, keyset pagination (seek pagination) có thể phù hợp hơn offset. API repository, JPQL, Query DSL và native SQL đều có thể hỗ trợ các chiến lược phân trang khác nhau, nhưng cú pháp và mức kiểm soát không giống nhau.

### Đo truy vấn thay vì đo độ ngắn của mã

Đánh giá ít nhất:

- Số câu SQL được phát ra cho một request.
- Số hàng được đọc và trả về.
- Lượng dữ liệu truyền qua mạng.
- Thời gian database và thời gian mapping ở ứng dụng.
- Số lần lazy load và tình trạng N+1.
- Execution plan, chỉ mục và ước lượng cardinality.
- Bộ nhớ, thời gian giữ connection và transaction.

Một truy vấn repository chỉ có một dòng mã vẫn có thể phát sinh hàng trăm SQL. Một native query dài hơn có thể chỉ đọc một projection nhỏ. Đánh giá theo hành vi runtime mới cho thấy chi phí thực.

## 11. Ma trận chọn API theo tình huống

| Tình huống | API thường phù hợp | Lý do |
|---|---|---|
| Tìm entity theo một hoặc hai trường cố định | Repository derivation | Tên phương thức ngắn và rõ |
| Form tìm kiếm với vài trường tùy chọn | Specification/Criteria hoặc Query DSL | Có thể ghép predicate theo tham số |
| Truy vấn entity có join vừa phải | JPQL/HQL | Gần mô hình object, giảm phụ thuộc tên bảng |
| Nhiều điều kiện động và muốn type-safe fluent API | Querydsl hoặc DSL tương đương | Dễ tách và tái sử dụng biểu thức |
| Báo cáo với aggregate, window function hoặc tính năng database riêng | Native SQL hoặc jOOQ | Kiểm soát projection và tính năng SQL |
| Truy vấn đơn giản theo các trường của object mẫu | Query by Example | Ít mã cho bộ lọc cơ bản |
| Lọc/biến đổi tập kết quả nhỏ đã tải vào JVM | Java Stream | Phù hợp xử lý trong bộ nhớ |
| Tính toán trên hàng triệu bản ghi đang ở database | SQL/JPQL/DSL chạy tại database | Giảm dữ liệu truyền và tận dụng engine/index |

Ma trận chỉ là điểm xuất phát. Nếu nhóm đã chuẩn hóa một thư viện truy vấn và có năng lực vận hành tốt, việc dùng nhất quán thư viện đó có thể giảm chi phí bảo trì. Tuy nhiên, đừng ép mọi truy vấn vào một API nếu API đó làm mất khả năng biểu đạt hoặc khiến hiệu năng khó kiểm soát.

## 12. Quy trình lựa chọn và tổ chức mã truy vấn

### Bước 1: Viết ý định nghiệp vụ

Nêu rõ tập kết quả, điều kiện, thứ tự, phân trang, projection và hành vi với dữ liệu null. Xác định dữ liệu cần đọc nằm ở database hay đã có trong bộ nhớ.

### Bước 2: Chọn mức trừu tượng đơn giản nhất đáp ứng yêu cầu

Với truy vấn CRUD đơn giản, repository method thường đủ. Với bộ lọc tùy chọn, dùng Specification/Criteria hoặc Query DSL. Với truy vấn phức tạp hoặc tính năng đặc thù, cân nhắc JPQL mở rộng, jOOQ hoặc native SQL. Với dữ liệu đã nằm trong JVM, dùng Stream.

### Bước 3: Đặt truy vấn ở ranh giới truy cập dữ liệu

Không để SQL/JPQL rải rác trong controller hoặc giao diện. Tập trung truy vấn vào repository/query object hoặc module chuyên trách. Đặt tên theo ý nghĩa nghiệp vụ như `findOverdueOrders`, `calculateRevenueByRegion` thay vì tên quá chung chung như `getData`.

### Bước 4: Chọn projection và chiến lược tải quan hệ

Chỉ lấy các trường cần thiết. Xác định rõ quan hệ nào cần fetch, quan hệ nào có thể lazy và cách tránh N+1. Cẩn trọng với join collection và phân trang.

### Bước 5: Kiểm thử ngữ nghĩa

Kiểm tra dữ liệu rỗng, null, trùng lặp, biên thời gian, quyền tenant, điều kiện OR, thứ tự và phân trang. Với ORM, dùng integration test trên database tương thích để xác minh SQL thực tế và mapping.

### Bước 6: Đo hiệu năng và giữ bằng chứng

Ghi lại số truy vấn, execution plan, số hàng đọc, latency và bộ nhớ trên dữ liệu đại diện. Nếu thay API hoặc viết lại query, so sánh kết quả và số đo trước/sau. Không tối ưu chỉ vì mã ngắn hơn hoặc API có vẻ hiện đại hơn.

### Bước 7: Quản lý schema và phiên bản

Native SQL, code generation và metamodel cần được cập nhật cùng schema migration. Thêm integration test để phát hiện query hỏng khi đổi tên cột, thay kiểu dữ liệu hoặc đổi database. Nếu hỗ trợ nhiều hệ quản trị, kiểm tra từng dialect thay vì giả định cú pháp tương đương.

## 13. Những hiểu lầm thường gặp

**“ORM nghĩa là không cần biết SQL.”** Không đúng. ORM giúp ánh xạ object và quản lý truy vấn, nhưng SQL được sinh ra vẫn quyết định nhiều vấn đề hiệu năng và hành vi database.

**“Repository method luôn dễ bảo trì nhất.”** Không đúng. Tên phương thức dài và nhiều tổ hợp điều kiện có thể khó đọc hơn một Specification hoặc query DSL có cấu trúc.

**“Criteria API luôn type-safe.”** Không hoàn toàn. Truy cập thuộc tính bằng chuỗi vẫn có thể sai lúc chạy; static metamodel giúp tăng kiểm tra lúc biên dịch.

**“Java Stream có thể thay thế WHERE và JOIN.”** Không khi dữ liệu còn ở database. Stream chỉ xử lý nguồn dữ liệu mà nó nhận được; nó không tự đẩy phép lọc xuống database.

**“Native SQL khó bảo trì trong mọi trường hợp.”** Không đúng. SQL có tên, tham số, projection rõ và test tốt có thể dễ hiểu hơn một query builder quá phức tạp.

**“Query API type-safe sẽ bảo đảm truy vấn nhanh.”** Không đúng. Type safety giúp phát hiện lỗi cấu trúc lúc biên dịch; nó không bảo đảm chỉ mục phù hợp, cardinality tốt hoặc execution plan hiệu quả.

**“Tải entity đầy đủ luôn tiện hơn DTO.”** Không đúng. Tải cả object graph có thể tăng dữ liệu truyền, bộ nhớ và truy vấn lazy. Projection thường phù hợp hơn cho báo cáo hoặc màn hình chỉ cần một phần trường.

## 14. Tự kiểm tra mức độ hiểu

1. Vì sao một pipeline Java Stream lọc một triệu đơn đã tải về thường kém phù hợp hơn một câu SQL có `WHERE` và `ORDER BY`?
2. Khi nào repository method derivation trở nên khó bảo trì? Có thể thay bằng API nào?
3. JPQL khác SQL ở cách tham chiếu entity, thuộc tính và bảng/cột như thế nào?
4. Criteria API và Specification giải quyết vấn đề gì khi các bộ lọc là tùy chọn?
5. Query DSL có kiểu đem lại lợi ích gì so với nối chuỗi SQL hoặc JPQL? Chi phí nào cần chấp nhận?
6. Khi nào native SQL/JDBC là lựa chọn hợp lý dù ứng dụng đang dùng ORM?
7. Vì sao projection và chiến lược fetch ảnh hưởng đến số hàng, số truy vấn và bộ nhớ?
8. Tại sao truy vấn phân trang cần thứ tự ổn định và tiêu chí phụ duy nhất?
9. Nếu một API truy vấn có vẻ dễ đọc nhưng phát sinh N+1, cần quan sát những gì trước khi thay đổi?

Lựa chọn API truy vấn là quyết định về ranh giới giữa mô hình nghiệp vụ, ứng dụng và engine dữ liệu. Hãy dùng API đơn giản cho truy vấn đơn giản, dùng công cụ biểu đạt động cho bộ lọc động, và dùng SQL/DSL gần database khi cần kiểm soát truy vấn sâu. Dù chọn cách nào, vẫn phải kiểm tra dữ liệu thực sự được đọc, SQL thực thi, thứ tự kết quả, transaction và chi phí vận hành.
