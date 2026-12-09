# Criteria API để dựng truy vấn có cấu trúc bằng Java

Java Persistence API (JPA) cung cấp **Criteria API** để xây dựng truy vấn bằng các đối tượng Java. Thay vì ghép chuỗi JPQL hoặc SQL, ta mô tả truy vấn qua các thành phần có cấu trúc: nguồn dữ liệu, đường dẫn thuộc tính, điều kiện, phép nối, phép chiếu, nhóm và thứ tự. Provider JPA chuyển mô hình đó thành câu lệnh phù hợp với hệ quản trị cơ sở dữ liệu.

Criteria API đặc biệt hữu ích khi truy vấn thay đổi theo tham số hoặc lựa chọn của người dùng. Ví dụ, màn hình tìm kiếm đơn hàng có thể cho phép lọc theo trạng thái, khoảng thời gian, khách hàng và tổng tiền. Mỗi bộ lọc là một điều kiện có thể được thêm vào truy vấn khi cần. Cách tiếp cận này thể hiện tinh thần khai báo: chương trình mô tả dữ liệu cần tìm và các điều kiện phải thỏa mãn; provider quyết định cách tạo và thực thi truy vấn.

## 1. Criteria API nằm ở đâu trong JPA?

JPA ánh xạ lớp Java thành thực thể (entity), thuộc tính thành cột hoặc quan hệ, và cung cấp API để truy vấn dữ liệu. Có ba cách biểu đạt truy vấn thường gặp:

| Cách viết | Đặc điểm | Phù hợp khi |
|---|---|---|
| JPQL | Ngôn ngữ truy vấn hướng đối tượng, thường viết dưới dạng chuỗi | Truy vấn ổn định, dễ đọc và ít biến thể |
| Criteria API | Xây dựng truy vấn bằng các đối tượng và biểu thức Java | Điều kiện, phép chiếu hoặc cấu trúc truy vấn thay đổi động |
| Native SQL | Viết SQL theo hệ quản trị cơ sở dữ liệu | Cần tính năng riêng của DB hoặc kiểm soát SQL đặc thù |

JPQL tham chiếu entity và thuộc tính của entity thay vì tên bảng và cột vật lý. Criteria API cũng làm việc trên mô hình đối tượng đó, nhưng biểu diễn cấu trúc truy vấn bằng API.

Ví dụ JPQL:

~~~java
TypedQuery<Order> query = em.createQuery(
    "select o from Order o where o.status = :status",
    Order.class
);
query.setParameter("status", OrderStatus.PAID);
List<Order> orders = query.getResultList();
~~~

Truy vấn Criteria tương ứng:

~~~java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<Order> cq = cb.createQuery(Order.class);
Root<Order> order = cq.from(Order.class);

ParameterExpression<OrderStatus> status =
    cb.parameter(OrderStatus.class, "status");

cq.select(order)
  .where(cb.equal(order.get(Order_.status), status));

TypedQuery<Order> query = em.createQuery(cq);
query.setParameter("status", OrderStatus.PAID);
List<Order> orders = query.getResultList();
~~~

Ví dụ dùng static metamodel với lớp sinh tự động Order_. Phần tiếp theo giải thích cách tạo và sử dụng metamodel.

Criteria API là API chuẩn của JPA. Tùy phiên bản nền tảng, các import có thể dùng namespace **jakarta.persistence** hoặc namespace cũ **javax.persistence**. Các ví dụ trong bài dùng jakarta.persistence, phù hợp với các phiên bản Jakarta Persistence hiện đại. Các API Join.on, CriteriaUpdate và CriteriaDelete có từ JPA 2.1.

Một số đoạn mã dùng cú pháp Java mới: switch expression có từ Java 14, record có từ Java 16 và dạng tạo mảng bằng tham chiếu hàm trong toArray có từ Java 11. Nếu dự án dùng Java cũ hơn, thay switch expression bằng switch statement, record bằng lớp DTO thông thường và dùng predicates.toArray(new Predicate[0]).

## 2. Các thành phần cơ bản của một Criteria query

Một truy vấn chọn dữ liệu thường có các thành phần sau:

- **CriteriaBuilder:** tạo biểu thức, điều kiện, phép tổng hợp và đối tượng truy vấn.
- **CriteriaQuery<T>:** mô tả truy vấn chọn với kiểu kết quả T.
- **Root<T>:** khai báo entity làm nguồn chính của truy vấn, tương tự phần FROM.
- **Path<X>:** đường dẫn đến thuộc tính của entity hoặc quan hệ.
- **Predicate:** biểu thức điều kiện đúng/sai, thường dùng trong WHERE hoặc HAVING.
- **Join<Z, X>:** mô tả việc nối một quan hệ từ entity nguồn sang entity đích.
- **Selection<X> / Expression<X>:** biểu thức được chọn hoặc tính trong truy vấn.
- **TypedQuery<T>:** đối tượng thực thi truy vấn sau khi mô hình Criteria đã được tạo.

Một ví dụ hoàn chỉnh:

~~~java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<Order> cq = cb.createQuery(Order.class);

Root<Order> order = cq.from(Order.class);

Predicate paid = cb.equal(
    order.get(Order_.status),
    OrderStatus.PAID
);

cq.select(order)
  .where(paid)
  .orderBy(cb.desc(order.get(Order_.createdAt)));

List<Order> result = em.createQuery(cq).getResultList();
~~~

Có thể đọc cấu trúc trên như một đặc tả:

1. Nguồn là entity Order.
2. Chỉ lấy đơn có trạng thái PAID.
3. Trả về toàn bộ entity Order.
4. Sắp xếp theo thời điểm tạo giảm dần.

Provider chuyển cấu trúc này thành SQL phù hợp. Ta không cần chỉ định câu SQL phải dùng JOIN, chỉ mục hay thuật toán thực thi nào.

## 3. Root, Path và static metamodel

### 3.1. Root xác định nguồn dữ liệu

Root đại diện cho một entity trong mệnh đề FROM:

~~~java
Root<Order> order = cq.from(Order.class);
~~~

Nếu truy vấn cần hai entity độc lập, có thể khai báo hai Root. Tuy nhiên, hai Root tạo tích Descartes trước khi áp dụng điều kiện liên hệ; khi muốn đi theo quan hệ đã ánh xạ, thông thường nên dùng JOIN.

### 3.2. Path truy cập thuộc tính

Path cho phép đi từ entity đến thuộc tính:

~~~java
Path<OrderStatus> status = order.get(Order_.status);
Path<BigDecimal> total = order.get(Order_.total);
Path<Instant> createdAt = order.get(Order_.createdAt);
~~~

Các biểu thức này có kiểu Java tương ứng với thuộc tính. Vì vậy, compiler có thể phát hiện nhiều lỗi sai kiểu ngay khi biên dịch, chẳng hạn truyền một giá trị String vào điều kiện so sánh với thuộc tính thời gian.

### 3.3. Static metamodel tăng an toàn kiểu

Có thể truy cập thuộc tính bằng tên chuỗi:

~~~java
Path<OrderStatus> status = order.get("status");
~~~

Cách này ngắn nhưng tên thuộc tính sai chỉ được phát hiện khi chạy truy vấn. Nếu đổi tên thuộc tính trong entity mà quên cập nhật chuỗi, lỗi có thể xuất hiện muộn.

Static metamodel biểu diễn thuộc tính bằng các trường có kiểu:

~~~java
public class Order_ {
    public static volatile SingularAttribute<Order, Long> id;
    public static volatile SingularAttribute<Order, OrderStatus> status;
    public static volatile SingularAttribute<Order, Instant> createdAt;
    public static volatile SingularAttribute<Order, BigDecimal> total;
    public static volatile SingularAttribute<Order, Customer> customer;
    public static volatile SingularAttribute<Order, String> externalReference;
}
~~~

Đây chỉ là hình minh họa, danh sách thuộc tính được rút gọn; các thuộc tính khác dùng trong ví dụ phía sau cũng được khai báo trong metamodel tương ứng. Trong dự án thực tế, lớp metamodel thường được sinh tự động bởi annotation processor của provider hoặc công cụ tương thích JPA. Không nên tự duy trì lớp generated này nếu dự án đã có cơ chế sinh mã.

Khi sử dụng:

~~~java
order.get(Order_.status)
~~~

trình biên dịch biết thuộc tính có kiểu OrderStatus. Việc đổi tên hoặc đổi kiểu thuộc tính có thể làm lộ lỗi ở bước biên dịch thay vì đợi đến lúc truy vấn chạy.

Static metamodel hữu ích với truy vấn phức tạp hoặc mã được dùng lâu dài. Với truy vấn nhỏ, ít thay đổi, dùng tên chuỗi có thể đơn giản hơn nhưng phải kiểm thử cẩn thận.

## 4. Dựng điều kiện với CriteriaBuilder

CriteriaBuilder cung cấp các phương thức tạo Predicate và Expression. Một số điều kiện thường dùng:

| Ý nghĩa | Phương thức |
|---|---|
| Bằng nhau | equal |
| Khác nhau | notEqual |
| Lớn hơn / lớn hơn hoặc bằng | greaterThan / greaterThanOrEqualTo |
| Nhỏ hơn / nhỏ hơn hoặc bằng | lessThan / lessThanOrEqualTo |
| Nằm trong tập giá trị | in |
| Có giá trị NULL / không NULL | isNull / isNotNull |
| Khớp mẫu | like |
| Kết hợp AND / OR | and / or |
| Phủ định | not |

Ví dụ lọc theo khoảng tổng tiền:

~~~java
Predicate minTotal = cb.greaterThanOrEqualTo(
    order.get(Order_.total),
    new BigDecimal("500000")
);

Predicate maxTotal = cb.lessThanOrEqualTo(
    order.get(Order_.total),
    new BigDecimal("5000000")
);

cq.where(cb.and(minTotal, maxTotal));
~~~

Với điều kiện thời gian, có thể dùng khoảng nửa mở để tránh chồng lấn giữa các khoảng liên tiếp:

~~~java
Predicate fromInclusive = cb.greaterThanOrEqualTo(
    order.get(Order_.createdAt),
    from
);

Predicate toExclusive = cb.lessThan(
    order.get(Order_.createdAt),
    to
);

cq.where(cb.and(fromInclusive, toExclusive));
~~~

Đặc tả này có nghĩa from được bao gồm, còn to không được bao gồm. Nếu nghiệp vụ cần khoảng đóng ở cả hai đầu, phải dùng điều kiện tương ứng.

### 4.1. AND, OR và NOT

~~~java
Predicate paid = cb.equal(
    order.get(Order_.status),
    OrderStatus.PAID
);
Predicate shipped = cb.equal(
    order.get(Order_.status),
    OrderStatus.SHIPPED
);
Predicate highValue = cb.greaterThan(
    order.get(Order_.total),
    new BigDecimal("1000000")
);

cq.where(cb.and(cb.or(paid, shipped), highValue));
~~~

Điều kiện có nghĩa đơn hàng đã thanh toán hoặc đã giao, đồng thời tổng tiền lớn hơn một triệu. Khi biểu thức phức tạp, nên đặt tên Predicate và chia nhóm rõ ràng để người đọc dễ kiểm tra logic.

### 4.2. IN

~~~java
Predicate selectedStatuses = order.get(Order_.status)
    .in(OrderStatus.PAID, OrderStatus.SHIPPED);
~~~

Nếu danh sách giá trị đến từ người dùng, có thể truyền một Collection:

~~~java
Predicate selectedStatuses = order.get(Order_.status)
    .in(statuses);
~~~

Cần quyết định rõ trường hợp danh sách rỗng. Một bộ lọc không được chọn có thể có nghĩa “không áp dụng điều kiện”; nhưng một danh sách rỗng được chọn có thể có nghĩa “không có giá trị nào được phép”. Hai trường hợp này nên được phân biệt trước khi dựng Predicate.

### 4.3. LIKE và tìm kiếm không phân biệt hoa thường

Giả sử truy vấn đã có CriteriaBuilder cb, CriteriaQuery<Order> cq và Root<Order> order:

~~~java
ParameterExpression<String> pattern =
    cb.parameter(String.class, "pattern");

Join<Order, Customer> customer =
    order.join(Order_.customer, JoinType.INNER);

Predicate nameMatches = cb.like(
    cb.lower(customer.get(Customer_.name)),
    pattern
);

cq.select(order).where(nameMatches);
~~~

Khi gán tham số, truyền mẫu đã chuyển thành chữ thường, ví dụ %an%. Việc chuẩn hóa chữ hoa/thường và collation phụ thuộc hệ quản trị; nếu cần tìm kiếm Unicode hoặc ngôn ngữ cụ thể, phải xác định quy tắc so sánh phù hợp.

Tạo mẫu tìm kiếm từ đầu vào. Locale.ROOT giúp phép chuyển chữ hoa/thường không phụ thuộc locale mặc định của máy:

~~~java
String normalizedPattern =
    "%" + searchText.toLowerCase(Locale.ROOT) + "%";

TypedQuery<Order> query = em.createQuery(cq);
query.setParameter("pattern", normalizedPattern);
~~~

Các ký tự % và _ có ý nghĩa đặc biệt trong LIKE. Nếu chuỗi tìm kiếm đến trực tiếp từ người dùng và được hiểu là văn bản thường, cần escape các ký tự này theo quy tắc đã chọn, thay vì để chúng vô tình trở thành wildcard.

### 4.4. NULL

Không nên so sánh thuộc tính với NULL bằng equal:

~~~java
Predicate missingReference =
    cb.isNull(order.get(Order_.externalReference));
~~~

SQL dùng logic ba giá trị: TRUE, FALSE và UNKNOWN. Điều kiện so sánh thông thường với NULL thường cho UNKNOWN; trong WHERE, hàng chỉ được giữ khi điều kiện là TRUE. Criteria API cung cấp isNull và isNotNull để thể hiện rõ ý định.

## 5. Dựng truy vấn động từ các bộ lọc tùy chọn

Một màn hình tìm kiếm thường có các tham số không bắt buộc. Nếu dùng một chuỗi JPQL lớn với nhiều điều kiện kiểu “tham số null thì bỏ qua”, câu truy vấn có thể khó đọc. Criteria API cho phép chỉ thêm điều kiện khi tham số thực sự được cung cấp.

~~~java
public List<Order> searchOrders(
        EntityManager em,
        OrderStatus status,
        Instant from,
        Instant to,
        BigDecimal minTotal) {

    CriteriaBuilder cb = em.getCriteriaBuilder();
    CriteriaQuery<Order> cq = cb.createQuery(Order.class);
    Root<Order> order = cq.from(Order.class);

    List<Predicate> predicates = new ArrayList<>();

    if (status != null) {
        predicates.add(cb.equal(
            order.get(Order_.status),
            status
        ));
    }

    if (from != null) {
        predicates.add(cb.greaterThanOrEqualTo(
            order.get(Order_.createdAt),
            from
        ));
    }

    if (to != null) {
        predicates.add(cb.lessThan(
            order.get(Order_.createdAt),
            to
        ));
    }

    if (minTotal != null) {
        predicates.add(cb.greaterThanOrEqualTo(
            order.get(Order_.total),
            minTotal
        ));
    }

    cq.select(order)
      .where(predicates.toArray(Predicate[]::new))
      .orderBy(cb.desc(order.get(Order_.createdAt)));

    return em.createQuery(cq).getResultList();
}
~~~

Mỗi tham số chỉ bổ sung một điều kiện. Nếu không có bộ lọc nào, mảng Predicate rỗng được truyền vào where, tương đương không có điều kiện lọc trong truy vấn.

Trước khi thực thi, hàm vẫn cần xác thực quan hệ giữa các tham số. Ví dụ, nếu cả from và to đều có giá trị thì cần bảo đảm from nhỏ hơn to. Nếu không, yêu cầu có thể không hợp lệ hoặc trả kết quả rỗng theo cách khó hiểu.

### 5.1. Phân biệt không cung cấp bộ lọc và chọn giá trị rỗng

Đối với thuộc tính tùy chọn, có ít nhất ba ý nghĩa khác nhau:

1. Không truyền tham số: không lọc theo thuộc tính.
2. Truyền giá trị cụ thể: chỉ lấy bản ghi có giá trị tương ứng.
3. Chọn trạng thái “chưa có giá trị”: chỉ lấy bản ghi mà thuộc tính là NULL.

Không nên dùng một giá trị null duy nhất để biểu diễn cả ba ý nghĩa. Có thể dùng một kiểu đầu vào riêng hoặc cờ lựa chọn để thể hiện rõ người dùng có yêu cầu lọc NULL hay không.

### 5.2. Kết hợp các nhóm điều kiện

Giả sử màn hình tìm kiếm cho phép:

- Trạng thái phải thuộc danh sách được chọn.
- Tên khách hàng chứa từ khóa.
- Tổng tiền nằm trong khoảng.

Có thể tạo từng nhóm Predicate rồi kết hợp:

~~~java
Predicate statusGroup = order.get(Order_.status).in(statuses);
Join<Order, Customer> customer =
    order.join(Order_.customer, JoinType.INNER);
ParameterExpression<String> patternParameter =
    cb.parameter(String.class, "pattern");

Predicate nameGroup = cb.like(
    cb.lower(customer.get(Customer_.name)),
    patternParameter
);
Predicate totalGroup = cb.between(
    order.get(Order_.total),
    minTotal,
    maxTotal
);

cq.select(order)
  .where(cb.and(statusGroup, nameGroup, totalGroup));
~~~

Ví dụ giả định các biến cb, cq, order và em đã được tạo từ cùng một truy vấn; danh sách statuses không rỗng; minTotal và maxTotal đã được xác thực; và pattern được bind với mẫu tìm kiếm đã chuẩn hóa khi thực thi:

~~~java
TypedQuery<Order> query = em.createQuery(cq);
query.setParameter("pattern", normalizedPattern);
~~~

Nếu một nhóm có nhiều lựa chọn, hãy dùng OR bên trong nhóm và AND giữa các nhóm. Cách tổ chức này phản ánh đúng cấu trúc logic của biểu mẫu tìm kiếm.

## 6. JOIN theo quan hệ entity

Criteria API cho phép nối theo quan hệ đã khai báo trong entity:

~~~java
CriteriaQuery<Order> cq = cb.createQuery(Order.class);
Root<Order> order = cq.from(Order.class);

Join<Order, Customer> customer =
    order.join(Order_.customer, JoinType.INNER);

cq.select(order)
  .where(cb.equal(
      customer.get(Customer_.region),
      "SOUTH"
  ));
~~~

Đoạn mã nối Order với Customer thông qua thuộc tính customer. Điều kiện lọc theo region của khách hàng. Provider quyết định cách biểu diễn phép nối trong SQL.

### 6.1. INNER JOIN và LEFT JOIN

INNER JOIN chỉ giữ đơn hàng có khách hàng khớp. LEFT JOIN giữ các đơn hàng phía trái kể cả khi quan hệ khách hàng không có giá trị hoặc không có hàng tương ứng:

~~~java
Join<Order, Customer> customer =
    order.join(Order_.customer, JoinType.LEFT);
~~~

Nếu cần liệt kê mọi đơn hàng và thông tin khách hàng nếu có, LEFT JOIN phản ánh đúng ý định hơn. Nếu nghiệp vụ yêu cầu chỉ các đơn có khách hàng hợp lệ, INNER JOIN phù hợp hơn.

### 6.2. Điều kiện trên LEFT JOIN

Khi muốn giữ mọi đơn hàng nhưng chỉ ghép khách hàng thuộc một khu vực cụ thể, có thể đưa điều kiện vào ON:

~~~java
Join<Order, Customer> customer =
    order.join(Order_.customer, JoinType.LEFT);

customer.on(cb.equal(
    customer.get(Customer_.region),
    "SOUTH"
));

cq.select(order);
~~~

Điều kiện ON giới hạn những hàng phía phải được xem là khớp, trong khi vẫn giữ phía trái theo ngữ nghĩa LEFT JOIN. Nếu đặt điều kiện khu vực vào WHERE, những hàng không có khách hàng khớp sẽ bị loại vì thuộc tính phía phải là NULL. Kết quả khi đó có thể mất ý nghĩa outer join ban đầu.

### 6.3. JOIN qua quan hệ nhiều-nhiều

Giả sử Order có collection items và mỗi OrderItem tham chiếu Product. Có thể nối qua hai quan hệ:

~~~java
Join<Order, OrderItem> item =
    order.join(Order_.items, JoinType.INNER);

Join<OrderItem, Product> product =
    item.join(OrderItem_.product, JoinType.INNER);

cq.select(order)
  .where(cb.equal(
      product.get(Product_.category),
      "BOOKS"
  ))
  .distinct(true);
~~~

Một đơn có thể có nhiều dòng hàng thuộc cùng danh mục. JOIN collection có thể làm một Order xuất hiện nhiều lần trong tập kết quả SQL. Nếu kết quả mong muốn là mỗi Order một lần, distinct(true) thể hiện yêu cầu loại trùng ở mức kết quả entity.

Tuy nhiên, DISTINCT không sửa được điều kiện JOIN sai và không nên được thêm tùy tiện. Cần xác định cấp độ của kết quả: mỗi dòng hàng, mỗi sản phẩm hay mỗi đơn hàng.

## 7. Chọn kết quả: entity, thuộc tính, Tuple và DTO

Không phải truy vấn nào cũng cần tải toàn bộ entity. Nếu màn hình chỉ hiển thị mã đơn, tên khách hàng và tổng tiền, nên cân nhắc chiếu đúng các trường cần thiết.

### 7.1. Chọn một thuộc tính

~~~java
CriteriaQuery<BigDecimal> cq =
    cb.createQuery(BigDecimal.class);
Root<Order> order = cq.from(Order.class);

cq.select(order.get(Order_.total));
~~~

Kết quả là danh sách tổng tiền thay vì danh sách entity Order.

### 7.2. Tuple

Tuple cho phép lấy nhiều biểu thức với tên hoặc vị trí:

~~~java
CriteriaQuery<Tuple> cq = cb.createTupleQuery();
Root<Order> order = cq.from(Order.class);
Join<Order, Customer> customer =
    order.join(Order_.customer);

cq.multiselect(
    order.get(Order_.id).alias("orderId"),
    customer.get(Customer_.name).alias("customerName"),
    order.get(Order_.total).alias("total")
);

List<Tuple> rows = em.createQuery(cq).getResultList();

for (Tuple row : rows) {
    Long orderId = row.get("orderId", Long.class);
    String customerName = row.get("customerName", String.class);
    BigDecimal total = row.get("total", BigDecimal.class);
}
~~~

Tuple hữu ích khi kết quả gồm nhiều cột khác kiểu mà chưa cần một lớp DTO riêng.

### 7.3. DTO projection

Nếu kết quả được dùng thường xuyên, có thể tạo DTO:

~~~java
public record OrderSummary(
    Long orderId,
    String customerName,
    BigDecimal total
) {}
~~~

Criteria API có thể gọi constructor tương ứng:

~~~java
CriteriaQuery<OrderSummary> cq =
    cb.createQuery(OrderSummary.class);
Root<Order> order = cq.from(Order.class);
Join<Order, Customer> customer =
    order.join(Order_.customer);

cq.select(cb.construct(
    OrderSummary.class,
    order.get(Order_.id),
    customer.get(Customer_.name),
    order.get(Order_.total)
));
~~~

Thứ tự và kiểu đối số phải khớp constructor của DTO. Projection giúp giảm lượng dữ liệu cần tải và tránh đưa entity quản lý vào persistence context khi chỉ cần đọc báo cáo.

## 8. GROUP BY và HAVING

Criteria API hỗ trợ tổng hợp như count, sum, avg, min và max. Ví dụ đếm số đơn theo trạng thái:

~~~java
CriteriaQuery<Tuple> cq = cb.createTupleQuery();
Root<Order> order = cq.from(Order.class);

Path<OrderStatus> status = order.get(Order_.status);
Expression<Long> total = cb.count(order);

cq.multiselect(
    status.alias("status"),
    total.alias("orderCount")
)
 .groupBy(status)
 .having(cb.ge(total, 10L));
~~~

Ý nghĩa:

- Chia các đơn hàng thành nhóm theo trạng thái.
- Đếm số đơn trong mỗi nhóm.
- Chỉ giữ nhóm có ít nhất mười đơn.

WHERE lọc các hàng trước khi nhóm; HAVING lọc các nhóm sau khi tổng hợp. Nếu muốn chỉ tính đơn tạo từ đầu năm, điều kiện thời gian nên đặt trong WHERE. Nếu muốn chỉ hiển thị trạng thái có số đơn từ mười trở lên, điều kiện đếm phải đặt trong HAVING.

### 8.1. Tổng hợp theo khách hàng

~~~java
CriteriaQuery<Tuple> cq = cb.createTupleQuery();
Root<Order> order = cq.from(Order.class);
Join<Order, Customer> customer =
    order.join(Order_.customer);

Expression<BigDecimal> revenue =
    cb.sum(order.get(Order_.total));

cq.multiselect(
    customer.get(Customer_.id).alias("customerId"),
    customer.get(Customer_.name).alias("customerName"),
    revenue.alias("revenue")
)
 .groupBy(
    customer.get(Customer_.id),
    customer.get(Customer_.name)
 )
 .orderBy(cb.desc(revenue));
~~~

Truy vấn này tạo một hàng cho mỗi khách hàng có đơn hàng phù hợp. Nếu muốn hiển thị cả khách hàng chưa có đơn, cần bắt đầu từ Customer và LEFT JOIN sang Order; đồng thời xử lý NULL trong tổng hợp theo chính sách mong muốn.

## 9. Subquery và truy vấn tương quan

Subquery là truy vấn con được lồng trong truy vấn khác. Criteria API biểu diễn nó bằng Subquery<T>.

Một ví dụ tương quan rõ ràng là tìm khách hàng có ít nhất một đơn đã thanh toán:

~~~java
CriteriaQuery<Customer> cq =
    cb.createQuery(Customer.class);
Root<Customer> customer = cq.from(Customer.class);

Subquery<Integer> paidOrderExists =
    cq.subquery(Integer.class);
Root<Order> order = paidOrderExists.from(Order.class);

paidOrderExists.select(cb.literal(1))
    .where(
        cb.equal(order.get(Order_.customer), customer),
        cb.equal(order.get(Order_.status), OrderStatus.PAID)
    );

cq.select(customer)
  .where(cb.exists(paidOrderExists));
~~~

Subquery tham chiếu Root của truy vấn ngoài qua điều kiện customer. Đây là truy vấn tương quan (correlated subquery). EXISTS chỉ kiểm tra có ít nhất một đơn phù hợp, nên không nhân bản Customer khi khách hàng có nhiều đơn.

### 9.1. NOT EXISTS

Để tìm khách hàng chưa có đơn đã thanh toán:

~~~java
cq.select(customer)
  .where(cb.not(cb.exists(paidOrderExists)));
~~~

NOT EXISTS diễn đạt rõ điều kiện không tồn tại bản ghi liên quan. Nó thường phù hợp hơn việc JOIN rồi lọc NULL khi mục tiêu chỉ là kiểm tra có hay không.

## 10. Biểu thức CASE, COALESCE và hàm cơ bản

CriteriaBuilder hỗ trợ các biểu thức tính toán để tạo giá trị trong SELECT hoặc điều kiện.

### 10.1. CASE

~~~java
CriteriaBuilder.Case<String> priority = cb.selectCase();

Expression<String> priorityLabel = priority
    .when(
        cb.greaterThan(
            order.get(Order_.total),
            new BigDecimal("5000000")
        ),
        "HIGH"
    )
    .when(
        cb.greaterThan(
            order.get(Order_.total),
            new BigDecimal("1000000")
        ),
        "MEDIUM"
    )
    .otherwise("NORMAL");
~~~

CASE cho phép phân loại giá trị theo các nhánh điều kiện. Thứ tự các nhánh có ý nghĩa: điều kiện đầu tiên đúng sẽ quyết định kết quả.

### 10.2. COALESCE

~~~java
Expression<BigDecimal> effectiveDiscount =
    cb.coalesce(order.get(Order_.discount))
      .value(BigDecimal.ZERO);
~~~

COALESCE trả về giá trị đầu tiên khác NULL. Ví dụ trên coi discount NULL là 0. Chỉ nên làm vậy khi nghiệp vụ xác nhận NULL có nghĩa là không giảm giá; nếu NULL biểu thị chưa biết hoặc chưa được tính, thay bằng 0 sẽ làm mất thông tin.

### 10.3. Hàm chuỗi và biểu thức số

CriteriaBuilder có các hàm như lower, upper, length, concat, substring, abs và các phép toán số học. Có thể dùng chúng để xây biểu thức có kiểu:

~~~java
Expression<String> normalizedName =
    cb.lower(customer.get(Customer_.name));

Expression<BigDecimal> gross =
    cb.sum(order.get(Order_.total), order.get(Order_.shippingFee));
~~~

Một số hàm có hành vi phụ thuộc hệ quản trị hoặc kiểu cột. Khi dùng hàm riêng của DB, cân nhắc cb.function và hiểu rõ chi phí cũng như khả năng chuyển đổi giữa các hệ quản trị.

## 11. Tham số truy vấn và an toàn đầu vào

Giá trị do người dùng cung cấp nên được truyền dưới dạng tham số, không nối vào tên thuộc tính hoặc câu truy vấn.

~~~java
ParameterExpression<String> emailParam =
    cb.parameter(String.class, "email");

cq.select(customer)
  .where(cb.equal(customer.get(Customer_.email), emailParam));

TypedQuery<Customer> query = em.createQuery(cq);
query.setParameter("email", inputEmail);
~~~

Bind parameter giúp provider chuyển giá trị đúng kiểu và tránh việc dữ liệu đầu vào bị diễn giải như một phần cú pháp truy vấn.

Tuy nhiên, tham số hóa không áp dụng cho tên thuộc tính, tên entity, hướng sắp xếp hoặc toán tử. Nếu người dùng chọn trường sắp xếp, hãy ánh xạ lựa chọn từ một danh sách cho phép:

~~~java
Path<?> sortPath = switch (sortField) {
    case "createdAt" -> order.get(Order_.createdAt);
    case "total" -> order.get(Order_.total);
    case "status" -> order.get(Order_.status);
    default -> throw new IllegalArgumentException(
        "Trường sắp xếp không được hỗ trợ"
    );
};
~~~

Sau đó tạo Order theo hướng đã được xác thực. Không lấy trực tiếp chuỗi tên trường từ request rồi đưa vào truy vấn động.

Có thể áp dụng đường dẫn và hướng sắp xếp đã được xác thực như sau:

~~~java
cq.orderBy(
    ascending ? cb.asc(sortPath) : cb.desc(sortPath)
);
~~~

## 12. Sắp xếp, phân trang và truy vấn ổn định

CriteriaQuery hỗ trợ sắp xếp bằng orderBy:

~~~java
cq.orderBy(
    cb.desc(order.get(Order_.createdAt)),
    cb.asc(order.get(Order_.id))
);
~~~

Thêm khóa duy nhất làm tiêu chí phụ giúp thứ tự xác định khi nhiều hàng có cùng createdAt. Điều này đặc biệt quan trọng khi phân trang.

Có thể giới hạn kết quả bằng TypedQuery:

~~~java
TypedQuery<Order> query = em.createQuery(cq);
query.setFirstResult(offset);
query.setMaxResults(pageSize);
List<Order> page = query.getResultList();
~~~

CriteriaQuery không trực tiếp mang các giá trị offset và page size; chúng được đặt trên TypedQuery sau khi tạo truy vấn.

Phân trang bằng offset có thể tốn kém khi offset lớn. Ngoài ra, nếu dữ liệu thay đổi giữa hai lần lấy trang, hàng có thể bị lặp hoặc bị bỏ qua. Với tập dữ liệu lớn hoặc thay đổi thường xuyên, có thể cân nhắc keyset pagination dựa trên khóa sắp xếp ổn định.

### 12.1. Cẩn trọng khi phân trang với collection fetch join

Fetch join một collection có thể tạo nhiều hàng SQL cho cùng một entity cha. Nếu áp dụng giới hạn kết quả trực tiếp trên truy vấn fetch collection, provider có thể phải xử lý đặc biệt; một số provider cảnh báo, phân trang trong bộ nhớ hoặc không thể bảo đảm hiệu năng như mong đợi.

Một cách tiếp cận thường dùng là:

1. Truy vấn trang ID của entity cha với điều kiện và thứ tự ổn định.
2. Truy vấn dữ liệu chi tiết hoặc fetch các quan hệ cho danh sách ID đó.
3. Khôi phục thứ tự theo danh sách ID nếu truy vấn thứ hai không bảo đảm cùng thứ tự.

Lựa chọn cụ thể phụ thuộc provider và mô hình dữ liệu. Cần kiểm tra SQL được sinh ra và số lượng truy vấn thực tế.

## 13. CriteriaUpdate và CriteriaDelete

Criteria API không chỉ dùng để đọc dữ liệu. JPA còn hỗ trợ CriteriaUpdate và CriteriaDelete cho các thao tác cập nhật hoặc xóa hàng loạt.

Ví dụ cập nhật trạng thái các đơn đã quá hạn:

~~~java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaUpdate<Order> update =
    cb.createCriteriaUpdate(Order.class);
Root<Order> order = update.from(Order.class);

update.set(Order_.status, OrderStatus.EXPIRED);
update.where(
    cb.equal(order.get(Order_.status), OrderStatus.PENDING),
    cb.lessThan(order.get(Order_.expiresAt), now)
);

int affected = em.createQuery(update).executeUpdate();
~~~

CriteriaDelete có cách xây dựng tương tự:

~~~java
CriteriaDelete<AuditRecord> delete =
    cb.createCriteriaDelete(AuditRecord.class);
Root<AuditRecord> audit = delete.from(AuditRecord.class);

delete.where(cb.lessThan(
    audit.get(AuditRecord_.createdAt),
    retentionCutoff
));

int deleted = em.createQuery(delete).executeUpdate();
~~~

Các thao tác bulk update/delete tác động trực tiếp lên dữ liệu ở mức truy vấn. Chúng không xử lý từng entity như khi gọi setter rồi flush. Do đó:

- Persistence context hiện tại không tự đồng bộ với các hàng đã bị cập nhật hoặc xóa.
- Các callback vòng đời entity và cơ chế cascade thông thường không chạy theo cách thao tác entity từng đối tượng.
- Cần cân nhắc kiểm tra version và optimistic locking; bulk update không tự thực hiện đầy đủ quy trình kiểm soát phiên bản như cập nhật entity thông thường.
- Sau thao tác bulk, có thể cần flush trước và clear hoặc refresh persistence context để tránh đọc trạng thái cũ.

Ví dụ:

~~~java
em.flush();
int affected = em.createQuery(update).executeUpdate();
em.clear();
~~~

Chỉ dùng bulk operation khi hiểu rõ tác động lên persistence context, quan hệ cascade, audit và cơ chế khóa của ứng dụng.

## 14. Tái sử dụng và tổ chức bộ lọc

Khi nhiều màn hình dùng chung điều kiện, có thể tách logic tạo Predicate thành hàm:

~~~java
private Predicate hasStatus(
        CriteriaBuilder cb,
        Root<Order> order,
        OrderStatus status) {
    return cb.equal(order.get(Order_.status), status);
}
~~~

Hoặc tạo hàm cho từng nhóm điều kiện:

~~~java
private Predicate createdBetween(
        CriteriaBuilder cb,
        Root<Order> order,
        Instant from,
        Instant to) {
    return cb.and(
        cb.greaterThanOrEqualTo(
            order.get(Order_.createdAt), from
        ),
        cb.lessThan(
            order.get(Order_.createdAt), to
        )
    );
}
~~~

Không nên chia nhỏ đến mức mọi biểu thức đều bị che trong nhiều lớp helper khó lần theo. Mục tiêu là tái sử dụng quy tắc nghiệp vụ có tên rõ ràng và giúp truy vấn chính dễ đọc.

Với truy vấn động phức tạp, có thể tạo một đối tượng mô tả bộ lọc đầu vào (filter specification) rồi chuyển nó thành Predicate. Nếu dùng Spring Data JPA Specification, cần phân biệt đó là abstraction của Spring Data xây trên Criteria API, không phải bản thân JPA Criteria API.

## 15. Criteria API và cách provider thực thi

Criteria API mô tả cấu trúc truy vấn. Provider JPA thường thực hiện các bước:

1. Phân tích mô hình Criteria và kiểm tra các đường dẫn, kiểu và quan hệ.
2. Chuyển biểu thức đối tượng thành mô hình truy vấn nội bộ.
3. Chuyển mô hình truy vấn thành câu SQL phù hợp với dialect của hệ quản trị.
4. Bind tham số và gửi lệnh đến cơ sở dữ liệu.
5. Chuyển hàng kết quả thành entity, Tuple hoặc kiểu kết quả đã chọn.

Provider có thể tối ưu một số phần trong quá trình tạo truy vấn, nhưng kế hoạch thực thi vật lý như index scan, hash join, nested loop hoặc sort thường do bộ tối ưu của hệ quản trị cơ sở dữ liệu quyết định.

Criteria API không tự làm một truy vấn nhanh hơn JPQL. Nếu hai cách biểu đạt có cùng ngữ nghĩa, provider thường có thể sinh SQL tương đương. Hiệu năng phụ thuộc vào cấu trúc truy vấn, chỉ mục, thống kê, số hàng, cách phân trang và dữ liệu thực tế.

Khi truy vấn chậm:

- Bật log SQL và kiểm tra câu lệnh được sinh.
- Xác minh các điều kiện JOIN có đúng khóa và đúng lực lượng quan hệ.
- Xem kế hoạch thực thi bằng công cụ của hệ quản trị.
- Kiểm tra chỉ mục, điều kiện lọc và phép sắp xếp.
- Đo số truy vấn phát sinh, đặc biệt khi duyệt quan hệ lazy gây N+1.
- Kiểm tra số lượng hàng bị nhân bản khi JOIN collection.

Không nên giả định một truy vấn Criteria ngắn hoặc an toàn kiểu thì đương nhiên có kế hoạch SQL tốt.

## 16. Kiểm thử truy vấn Criteria

Một truy vấn nên được kiểm tra theo ngữ nghĩa, không chỉ theo việc nó có chạy được.

**Kiểm thử điều kiện tùy chọn:** thử không truyền bộ lọc, truyền từng bộ lọc riêng và kết hợp nhiều bộ lọc. Xác minh AND/OR đúng với yêu cầu.

**Kiểm thử trường hợp biên:** khoảng thời gian rỗng hoặc đảo ngược, danh sách IN rỗng, giá trị NULL, chuỗi có ký tự wildcard và giá trị số đúng tại ranh giới.

**Kiểm thử JOIN:** tạo entity cha không có entity con, có một con và có nhiều con. Xác minh INNER/LEFT JOIN giữ đúng số lượng và cấp độ kết quả.

**Kiểm thử nhóm và tổng hợp:** dùng dữ liệu có nhóm rỗng, một nhóm dưới ngưỡng và một nhóm đúng bằng ngưỡng HAVING. Đối chiếu COUNT, SUM và DISTINCT với kết quả tính độc lập.

**Kiểm thử phân trang:** tạo nhiều hàng có cùng giá trị sắp xếp để xác minh tiêu chí phụ làm thứ tự ổn định; kiểm tra không lặp và không bỏ sót khi dữ liệu không thay đổi.

**Kiểm thử bulk operation:** xác minh số hàng bị ảnh hưởng, trạng thái persistence context trước/sau, callback, version và transaction rollback theo chính sách của ứng dụng.

Nên chạy kiểm thử tích hợp trên hệ quản trị thực tế hoặc môi trường tương thích với dialect triển khai. Cơ sở dữ liệu giả lập trong bộ nhớ có thể khác về kiểu dữ liệu, collation, hàm và kế hoạch thực thi.

## 17. Khi nào nên dùng Criteria API?

Criteria API phù hợp khi:

- Nhiều bộ lọc có thể được bật/tắt tùy theo request.
- Các tổ hợp AND/OR hoặc nhóm điều kiện được xây dựng từ cấu hình.
- Trường chọn, phép tổng hợp hoặc JOIN thay đổi theo nhu cầu hợp lệ của người dùng.
- Cần static metamodel để tăng an toàn kiểu khi refactor entity.
- Muốn tái sử dụng các điều kiện có cấu trúc trong nhiều truy vấn.

JPQL thường dễ đọc hơn khi truy vấn ổn định và có cấu trúc rõ. Native SQL phù hợp khi cần tính năng đặc thù hoặc kiểm soát truy vấn vật lý mà JPA không biểu đạt thuận tiện.

Không nên dùng Criteria API chỉ vì truy vấn nào cũng có thể viết bằng Criteria. Một truy vấn ngắn, cố định có thể trở nên khó đọc hơn khi biểu diễn bằng nhiều đối tượng builder. Hãy chọn hình thức giúp thể hiện ý định nghiệp vụ rõ nhất.

## 18. Những lỗi thường gặp

**Dùng tên thuộc tính chuỗi ở khắp nơi.** Tên sai chỉ bị phát hiện khi chạy. Dùng static metamodel khi lợi ích an toàn kiểu đáng kể.

**Thêm Root cho entity liên quan thay vì JOIN.** Hai Root có thể tạo tích Descartes và làm số hàng tăng mạnh. Nếu quan hệ đã được ánh xạ, hãy nối theo quan hệ đó.

**Quên điều kiện lọc tùy chọn.** Một tham số null có thể mang nghĩa bỏ qua bộ lọc hoặc tìm giá trị NULL; cần phân biệt rõ.

**Đặt điều kiện LEFT JOIN trong WHERE.** Điều kiện có thể loại các hàng không khớp và làm mất ý nghĩa giữ phía trái.

**Quên distinct khi chọn entity qua collection join.** Một entity cha có thể xuất hiện nhiều lần do nhiều hàng con; xác định cấp độ kết quả trước khi loại trùng.

**Phân trang trực tiếp với collection fetch join.** Kết quả SQL có thể nhân hàng và làm phân trang sai hoặc tốn kém.

**Nối chuỗi dữ liệu người dùng vào cấu trúc truy vấn.** Bind giá trị bằng ParameterExpression; ánh xạ trường sắp xếp và tên thuộc tính qua danh sách cho phép.

**Dùng bulk update/delete như cập nhật entity thông thường.** Persistence context và callback không tự đồng bộ theo cùng quy trình; cần xử lý flush, clear và khóa.

**Cho rằng Criteria API đảm bảo hiệu năng.** API tạo cấu trúc truy vấn; chất lượng SQL và kế hoạch thực thi vẫn cần được đo và kiểm tra.

## 19. Quy trình dựng một truy vấn Criteria

Có thể dùng trình tự sau cho một yêu cầu truy vấn động:

1. Xác định entity nguồn và kiểu kết quả cần trả về.
2. Liệt kê các bộ lọc, phân biệt tham số không cung cấp với yêu cầu tìm NULL.
3. Xác định quan hệ cần JOIN và kiểu nối theo yêu cầu giữ/loại hàng.
4. Xác định cấp độ kết quả: entity, một thuộc tính, DTO, Tuple hay nhóm tổng hợp.
5. Tạo Predicate theo từng điều kiện và kết hợp AND/OR có chủ đích.
6. Bind giá trị đầu vào; whitelist các lựa chọn cấu trúc như trường sắp xếp.
7. Thêm GROUP BY, HAVING, ORDER BY và phân trang khi cần.
8. Kiểm thử dữ liệu rỗng, NULL, quan hệ một-nhiều và ranh giới điều kiện.
9. Kiểm tra SQL sinh ra, số truy vấn và kế hoạch thực thi trên dữ liệu gần thực tế.

## 20. Kết luận

Criteria API biến một truy vấn thành mô hình đối tượng có cấu trúc gồm Root, Path, Predicate, Join, Selection và các biểu thức tổng hợp. Cách biểu đạt này đặc biệt phù hợp khi truy vấn cần được dựng động từ nhiều bộ lọc hoặc lựa chọn khác nhau. Static metamodel có thể tăng an toàn kiểu; tham số hóa giúp tách giá trị đầu vào khỏi cấu trúc truy vấn; JOIN, GROUP BY và subquery cho phép mô tả các quan hệ nghiệp vụ phức tạp.

Criteria API vẫn cần được sử dụng theo đúng ngữ nghĩa dữ liệu: xác định cấp độ hàng, xử lý NULL, tránh nhân bản khi nối collection, phân trang có thứ tự ổn định và hiểu tác động của bulk update/delete lên persistence context. Khi đặc tả truy vấn rõ ràng, provider có thể chuyển nó thành SQL phù hợp, còn người phát triển có thể kiểm thử kết quả và đánh giá kế hoạch thực thi độc lập với cách viết truy vấn.
