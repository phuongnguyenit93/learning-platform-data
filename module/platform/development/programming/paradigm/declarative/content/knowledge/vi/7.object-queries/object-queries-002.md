# JPQL: thực thể, thuộc tính và ý nghĩa kết quả truy vấn

JPQL (Jakarta Persistence Query Language) là ngôn ngữ truy vấn khai báo làm việc trên **mô hình đối tượng được ánh xạ bởi Jakarta Persistence**. Thay vì viết tên bảng và cột vật lý, người viết truy vấn bằng tên thực thể, thuộc tính bền vững và quan hệ giữa các thực thể. Persistence provider diễn giải JPQL, xây dựng kế hoạch và chuyển nó thành câu lệnh phù hợp với hệ quản trị cơ sở dữ liệu.

Điều đó có nghĩa là JPQL không đơn thuần là SQL được viết bằng cú pháp khác. Tên trong truy vấn thuộc về mô hình đối tượng; kiểu kết quả có thể là một thực thể được quản lý, một giá trị vô hướng hoặc một đối tượng chiếu dữ liệu; và các phép điều hướng quan hệ dựa trên mapping trong entity model. Muốn hiểu đúng một truy vấn, cần trả lời ba câu hỏi:

1. Truy vấn đang tham chiếu **thực thể và thuộc tính nào** trong mô hình persistence?
2. Các đường dẫn và phép nối đang chọn những đối tượng nào?
3. Kết quả là **entity**, giá trị vô hướng hay một cấu trúc projection?

Đây là phần cốt lõi của tư duy khai báo: truy vấn mô tả dữ liệu cần lấy theo mô hình nghiệp vụ; provider chịu trách nhiệm ánh xạ yêu cầu đó xuống cơ sở dữ liệu.

## 1. JPQL truy vấn mô hình đối tượng, không truy vấn tên bảng

Giả sử ứng dụng có entity khách hàng:

~~~java
@Entity
@Table(name = "customer")
public class Customer {
    @Id
    private Long id;

    @Column(name = "customer_name")
    private String name;

    @Enumerated(EnumType.STRING)
    private CustomerStatus status;

    // getters, setters, constructors
}
~~~

Mapping cho biết lớp Customer tương ứng với bảng customer, thuộc tính name tương ứng với cột customer_name và status được lưu theo cách đã khai báo. Nhưng JPQL sử dụng tên entity và thuộc tính Java:

~~~sql
SELECT c
FROM Customer c
WHERE c.status = :status
~~~

Trong truy vấn:

- Customer là entity name.
- c là identification variable (alias) đại diện cho một entity trong phạm vi truy vấn.
- c.status là persistent attribute của entity.
- :status là named parameter được gán giá trị khi thực thi.

JPQL không yêu cầu người viết biết bảng thực tế tên customer hay cột vật lý tên customer_name. Provider sử dụng metadata mapping để tạo SQL tương ứng.

### Entity name được xác định như thế nào?

Nếu không chỉ định tên riêng, entity name mặc định là tên lớp entity không kèm package. Có thể đặt tên trong annotation:

~~~java
@Entity(name = "CustomerRecord")
@Table(name = "customer")
public class Customer {
    // persistent attributes
}
~~~

Khi đó JPQL tham chiếu CustomerRecord:

~~~sql
SELECT c
FROM CustomerRecord c
~~~

Tên entity trong JPQL là tên logic của mô hình persistence, không nhất thiết trùng với tên lớp, tên bảng hoặc tên view trong database. Khi đổi entity name, các truy vấn JPQL dùng tên cũ cần được cập nhật.

### Thuộc tính persistent và cách truy cập field/property

JPQL tham chiếu các thuộc tính được persistence mapping nhận diện. Với field access, mapping thường được đặt trên field; với property access, mapping thường được đặt trên getter. Vị trí của annotation @Id thường quyết định access type mặc định, trừ khi ứng dụng khai báo @Access rõ ràng.

Ví dụ, nếu mapping được đặt trên getter:

~~~java
@Entity
public class Customer {
    private Long id;
    private String displayName;

    @Id
    public Long getId() {
        return id;
    }

    @Column(name = "customer_name")
    public String getDisplayName() {
        return displayName;
    }
}
~~~

JPQL dùng displayName, không dùng tên cột customer_name. Thuộc tính Java không được ánh xạ bền vững, chẳng hạn một field có @Transient, không phải là state field có thể truy vấn như dữ liệu lưu trữ.

## 2. FROM, alias và phạm vi entity

Một truy vấn JPQL thường bắt đầu bằng FROM để khai báo nguồn entity:

~~~sql
SELECT c
FROM Customer c
WHERE c.status = :status
~~~

FROM Customer c tạo một identification variable tên c. Alias này dùng trong SELECT, WHERE, ORDER BY, JOIN và các biểu thức khác. Tên alias nên ngắn nhưng thể hiện rõ vai trò.

Có thể khai báo nhiều nguồn độc lập:

~~~sql
SELECT c, o
FROM Customer c, Order o
WHERE o.customer = c
~~~

Hai range variable được kết hợp theo dạng tích Descartes trước khi điều kiện WHERE lọc các cặp phù hợp. Trong trường hợp quan hệ đã được mapping, join tường minh thường dễ đọc và thể hiện ý định rõ hơn:

~~~sql
SELECT c, o
FROM Customer c
JOIN c.orders o
~~~

JPQL thường truy vấn một entity type theo cách đa hình: các thực thể thuộc lớp con phù hợp cũng có thể xuất hiện trong kết quả, tùy mapping kế thừa. Khi cần giới hạn kiểu cụ thể, có thể sử dụng các biểu thức kiểu như TYPE hoặc TREAT theo khả năng và phiên bản Jakarta Persistence được dùng.

## 3. Ý nghĩa của SELECT: entity, scalar và projection

Một điểm quan trọng của JPQL là phần SELECT quyết định kiểu dữ liệu của kết quả. Cùng một nguồn entity có thể tạo ra nhiều loại kết quả khác nhau.

### Chọn entity

~~~sql
SELECT c
FROM Customer c
WHERE c.status = :status
~~~

Khi chọn entity, kết quả là các đối tượng Customer được persistence context quản lý trong phạm vi transaction/context tương ứng. Provider chịu trách nhiệm đồng nhất identity của entity trong persistence context: cùng một persistent identity được tham chiếu trong cùng context tương ứng với cùng managed instance.

Điều này hữu ích khi ứng dụng cần đọc hoặc cập nhật entity theo cơ chế dirty checking. Tuy nhiên, truy vấn entity có thể kéo theo việc tải thêm quan hệ khi mapping hoặc cách truy cập yêu cầu; cần cân nhắc fetch plan và nguy cơ N+1 query.

Ví dụ thực thi bằng EntityManager:

~~~java
TypedQuery<Customer> query = entityManager.createQuery(
    "SELECT c FROM Customer c WHERE c.status = :status",
    Customer.class
);

query.setParameter("status", CustomerStatus.ACTIVE);
List<Customer> customers = query.getResultList();
~~~

### Chọn một thuộc tính vô hướng

~~~sql
SELECT c.name
FROM Customer c
WHERE c.status = :status
~~~

Kết quả là các giá trị String, không phải Customer entity. Các giá trị vô hướng như String, Long, BigDecimal, enum, ngày giờ hoặc boolean có thể được chọn tùy kiểu thuộc tính và biểu thức.

~~~java
TypedQuery<String> query = entityManager.createQuery(
    "SELECT c.name FROM Customer c WHERE c.status = :status",
    String.class
);
query.setParameter("status", CustomerStatus.ACTIVE);
List<String> names = query.getResultList();
~~~

Kết quả scalar không phải managed entity. Thay đổi một String trong danh sách không làm thay đổi entity Customer trong persistence context.

### Chọn nhiều biểu thức

~~~sql
SELECT c.id, c.name
FROM Customer c
WHERE c.status = :status
~~~

Khi một truy vấn JPQL chọn nhiều biểu thức mà không dùng constructor expression, mỗi dòng kết quả thường được biểu diễn bằng Object[] theo thứ tự các biểu thức trong SELECT. Người gọi phải biết vị trí và kiểu của từng phần tử.

~~~java
TypedQuery<Object[]> query = entityManager.createQuery(
    "SELECT c.id, c.name FROM Customer c WHERE c.status = :status",
    Object[].class
);

for (Object[] row : query.getResultList()) {
    Long id = (Long) row[0];
    String name = (String) row[1];
}
~~~

Cách này có thể hữu ích cho truy vấn nhỏ, nhưng dễ phát sinh lỗi khi thứ tự cột thay đổi hoặc kiểu dữ liệu không được xử lý đúng. Với kết quả được dùng rộng rãi trong ứng dụng, DTO projection thường rõ ràng hơn.

### Constructor expression để tạo DTO

JPQL hỗ trợ biểu thức SELECT NEW để gọi constructor của một lớp:

~~~sql
SELECT NEW com.example.dto.CustomerSummary(c.id, c.name)
FROM Customer c
WHERE c.status = :status
ORDER BY c.name, c.id
~~~

DTO cần có constructor phù hợp với thứ tự và kiểu của các biểu thức:

~~~java
public class CustomerSummary {
    private final Long id;
    private final String name;

    public CustomerSummary(Long id, String name) {
        this.id = id;
        this.name = name;
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }
}
~~~

Constructor expression yêu cầu tên lớp đầy đủ (fully qualified class name). Đối tượng DTO được tạo để mang dữ liệu; nó không tự động trở thành managed entity. Cách này giảm lượng dữ liệu cần lấy và tách mô hình đọc khỏi entity có thể cập nhật.

### Chọn kiểu kết quả nào?

| Nhu cầu | Kiểu SELECT | Ý nghĩa |
|---|---|---|
| Đọc hoặc cập nhật entity | SELECT c | Trả về entity được quản lý |
| Lấy một giá trị | SELECT c.name | Trả về scalar value |
| Lấy vài cột rời | SELECT c.id, c.name | Thường trả Object[] cho mỗi dòng |
| Tạo mô hình đọc chuyên biệt | SELECT NEW ... | Trả DTO qua constructor |
| Tính toán tổng hợp | SELECT COUNT(c), SUM(...) | Trả giá trị tổng hợp scalar |

Chọn entity chỉ khi bước sau thực sự cần entity. Nếu màn hình chỉ hiển thị id, tên và trạng thái, DTO projection có thể tránh tải các thuộc tính hoặc quan hệ không cần thiết.

## 4. Path expression: điều hướng thuộc tính và quan hệ

JPQL cho phép đi theo đường dẫn thuộc tính bằng dấu chấm:

~~~sql
SELECT c.department.name
FROM Customer c
WHERE c.status = :status
~~~

Ở đây c.department là quan hệ từ Customer đến Department, còn name là thuộc tính của Department. Path expression giúp truy vấn gần với mô hình đối tượng và không cần viết điều kiện nối khóa ngoại thủ công.

Tuy nhiên, điều hướng qua quan hệ có ý nghĩa về join. Với một quan hệ đơn trị, điều hướng ngầm thường có ngữ nghĩa inner join. Nếu customer không có department, đường dẫn c.department.name không tạo ra giá trị name cho dòng đó và customer có thể không xuất hiện trong kết quả.

Nếu cần giữ cả khách hàng chưa có phòng ban, hãy dùng LEFT JOIN tường minh:

~~~sql
SELECT c.name, d.name
FROM Customer c
LEFT JOIN c.department d
~~~

Kết quả có thể chứa khách hàng với giá trị d.name là null khi không có Department tương ứng.

### Thuộc tính đơn trị và collection-valued path

Path expression có thể đi qua thuộc tính đơn trị như customer.department hoặc thuộc tính cơ bản như customer.name. Quan hệ collection như customer.orders cần được xử lý bằng JOIN hoặc các biểu thức dành cho collection.

Ví dụ:

~~~sql
SELECT c
FROM Customer c
JOIN c.orders o
WHERE o.status = :status
~~~

Mỗi order phù hợp tạo ra một cặp join với customer. Nếu một customer có nhiều order phù hợp, cùng một customer có thể xuất hiện nhiều lần trong bag kết quả. Khi mục tiêu là danh sách customer duy nhất, có thể dùng DISTINCT:

~~~sql
SELECT DISTINCT c
FROM Customer c
JOIN c.orders o
WHERE o.status = :status
~~~

Đây là khác biệt quan trọng giữa ý nghĩa entity và số dòng kết quả: một entity có thể tham gia nhiều dòng join. Không nên giả định join collection luôn trả về một dòng cho mỗi entity gốc.

### Kiểm tra collection

JPQL cung cấp các biểu thức để kiểm tra quan hệ collection:

~~~sql
SELECT c
FROM Customer c
WHERE c.orders IS EMPTY
~~~

Truy vấn trên chọn khách hàng chưa có đơn hàng. Có thể kiểm tra một phần tử có thuộc collection:

~~~sql
SELECT c
FROM Customer c
WHERE :order MEMBER OF c.orders
~~~

SIZE(c.orders) trả số phần tử trong collection theo ngữ nghĩa JPQL:

~~~sql
SELECT c
FROM Customer c
WHERE SIZE(c.orders) >= 3
~~~

Các biểu thức collection giúp nêu trực tiếp điều kiện nghiệp vụ mà không phải tự viết truy vấn đếm hoặc join ở mọi trường hợp. Tuy nhiên, hiệu năng thực tế vẫn phụ thuộc provider, mapping và SQL được sinh ra.

## 5. JOIN và ON: biểu đạt quan hệ một cách tường minh

JPQL hỗ trợ các phép nối trên association đã mapping:

~~~sql
SELECT o
FROM Order o
JOIN o.customer c
WHERE c.status = :status
~~~

JOIN không có từ khóa LEFT mặc định là inner join. Chỉ các Order có customer phù hợp mới được giữ lại. Dùng LEFT JOIN khi muốn giữ đối tượng bên trái dù không có quan hệ phù hợp:

~~~sql
SELECT o, c
FROM Order o
LEFT JOIN o.customer c
~~~

Từ Jakarta Persistence 2.1, JPQL hỗ trợ điều kiện ON cho association join:

~~~sql
SELECT c, o
FROM Customer c
LEFT JOIN c.orders o ON o.status = :status
~~~

Điều kiện ON giới hạn những order được nối mà vẫn giữ customer không có order phù hợp. Nếu chuyển điều kiện đó xuống WHERE:

~~~sql
SELECT c, o
FROM Customer c
LEFT JOIN c.orders o
WHERE o.status = :status
~~~

những dòng có o là null sẽ không thỏa điều kiện WHERE; kết quả vì thế có thể mang ngữ nghĩa gần như inner join đối với điều kiện này. Vị trí đặt điều kiện là một phần của ý nghĩa truy vấn, không chỉ là cách viết.

## 6. JOIN FETCH và chiến lược tải quan hệ

JPQL thông thường chọn entity hoặc projection. Khi chọn entity có quan hệ lazy, việc truy cập quan hệ sau đó có thể gây ra nhiều truy vấn bổ sung. Tình huống này thường được gọi là N+1 query: một truy vấn lấy danh sách cha, sau đó mỗi entity cha phát sinh thêm một truy vấn để lấy collection hoặc quan hệ.

JOIN FETCH yêu cầu provider tải quan hệ cùng với entity gốc trong truy vấn:

~~~sql
SELECT c
FROM Customer c
LEFT JOIN FETCH c.orders
WHERE c.status = :status
~~~

Fetch join là chỉ dẫn về việc tải association; nó không phải cách lấy thêm một cột tùy ý trong kết quả. Mục tiêu là tránh truy vấn bổ sung khi ứng dụng cần sử dụng orders của các Customer đã chọn.

Một số điểm cần lưu ý:

- Fetch join thường chỉ phù hợp khi association được cần ngay trong use case hiện tại.
- Fetch collection có thể nhân số dòng SQL do một customer có nhiều order.
- Kết quả entity có thể cần DISTINCT để loại các bản sao entity trong danh sách theo ngữ nghĩa truy vấn.
- Theo đặc tả Jakarta Persistence, áp dụng setFirstResult hoặc setMaxResults cho truy vấn có fetch join trên collection có hành vi không được xác định. Một số provider cảnh báo hoặc tải nhiều dòng rồi phân trang trong bộ nhớ; cần kiểm tra tài liệu provider và chọn chiến lược phân trang khác nếu cần tính đúng đắn, hiệu năng ổn định.
- Không nên fetch nhiều collection lớn trong một truy vấn vì tích số dòng có thể làm kết quả phình to.

Nếu cần phân trang entity gốc và tải collection, một chiến lược thường dùng là truy vấn trang ID trước, sau đó truy vấn fetch theo tập ID đó; hoặc dùng batch fetching/entity graph tùy provider. Phải giữ thứ tự trang ở truy vấn cuối cùng bằng ORDER BY rõ ràng vì IN (:ids) không tự bảo đảm thứ tự.

## 7. WHERE, tham số và biểu thức

WHERE lọc các entity hoặc dòng kết quả theo điều kiện. Có thể kết hợp toán tử so sánh, logic, BETWEEN, IN, LIKE, EXISTS và các biểu thức khác.

~~~sql
SELECT o
FROM Order o
WHERE o.amount BETWEEN :minAmount AND :maxAmount
  AND o.status IN :statuses
  AND o.customer.name LIKE :namePattern
~~~

### Named và positional parameters

Named parameter bắt đầu bằng dấu hai chấm:

~~~sql
SELECT o
FROM Order o
WHERE o.status = :status
  AND o.createdAt >= :fromDate
~~~

Gán giá trị bằng API:

~~~java
TypedQuery<Order> query = entityManager.createQuery(
    "SELECT o FROM Order o " +
    "WHERE o.status = :status AND o.createdAt >= :fromDate",
    Order.class
);

query.setParameter("status", OrderStatus.PAID);
query.setParameter("fromDate", fromDate);
List<Order> result = query.getResultList();
~~~

JPQL cũng hỗ trợ positional parameter dạng ?1, ?2:

~~~sql
SELECT o
FROM Order o
WHERE o.status = ?1
~~~

Không nối chuỗi đầu vào của người dùng trực tiếp vào JPQL. Parameter binding giúp provider xử lý giá trị đúng kiểu và tránh biến dữ liệu đầu vào thành cú pháp truy vấn. Tham số dùng cho giá trị biểu thức; không thể thay tên entity, tên thuộc tính hoặc từ khóa bằng một parameter.

### LIKE và wildcard

~~~sql
SELECT c
FROM Customer c
WHERE LOWER(c.name) LIKE LOWER(:pattern)
~~~

Ứng dụng có thể truyền pattern như %an%. Nếu giá trị tìm kiếm do người dùng nhập có chứa ký tự wildcard và nghiệp vụ muốn coi chúng là ký tự thường, cần escape theo cú pháp LIKE và quy tắc escape được hỗ trợ.

### Hàm và biểu thức có sẵn

JPQL định nghĩa nhiều hàm chuẩn, ví dụ:

- Chuỗi: CONCAT, SUBSTRING, TRIM, LOWER, UPPER, LENGTH, LOCATE.
- Số học: ABS, SQRT, MOD, SIZE.
- Ngày giờ: CURRENT_DATE, CURRENT_TIME, CURRENT_TIMESTAMP.
- Giá trị: COALESCE, NULLIF.
- Điều kiện: CASE WHEN ... THEN ... ELSE ... END.

Ví dụ:

~~~sql
SELECT c.id,
       CASE WHEN c.status = :active THEN 'ACTIVE'
            ELSE 'OTHER'
       END
FROM Customer c
~~~

Một số database có hàm riêng. Có thể dùng function(...) trong các phiên bản Jakarta Persistence hỗ trợ biểu thức này hoặc cơ chế mở rộng của provider, nhưng truy vấn khi đó phụ thuộc nhiều hơn vào dialect/implementation. Nếu cần tính di động, ưu tiên biểu thức chuẩn và kiểm thử trên provider mục tiêu.

## 8. NULL và logic ba giá trị

JPQL tuân theo ngữ nghĩa NULL của SQL. So sánh một giá trị với NULL bằng = hoặc <> không cho kết quả true/false thông thường mà cho unknown. Vì thế, để kiểm tra null phải dùng IS NULL hoặc IS NOT NULL:

~~~sql
SELECT c
FROM Customer c
WHERE c.department IS NULL
~~~

Điều kiện WHERE chỉ giữ dòng mà biểu thức là true; false và unknown đều bị loại. Điều này ảnh hưởng đến phép phủ định và các biểu thức kết hợp AND/OR.

Ví dụ, điều kiện:

~~~sql
WHERE c.status <> :inactive
~~~

sẽ không giữ entity có status là null. Nếu nghiệp vụ muốn coi null là “không phải inactive”, cần biểu đạt rõ:

~~~sql
WHERE c.status <> :inactive OR c.status IS NULL
~~~

Không nên dùng COALESCE để thay null bằng giá trị mặc định nếu giá trị mặc định đó có thể trùng với một giá trị nghiệp vụ thật mà không cân nhắc hệ quả.

## 9. GROUP BY, HAVING và aggregate

JPQL hỗ trợ các phép tổng hợp phổ biến:

- COUNT: đếm.
- SUM: tính tổng.
- AVG: tính trung bình.
- MIN và MAX: giá trị nhỏ nhất/lớn nhất.

Ví dụ, tính doanh thu theo khách hàng:

~~~sql
SELECT o.customer.id, SUM(o.amount), COUNT(o)
FROM Order o
WHERE o.status = :status
GROUP BY o.customer.id
HAVING SUM(o.amount) >= :minimum
ORDER BY SUM(o.amount) DESC
~~~

WHERE lọc từng Order trước khi nhóm; GROUP BY xác định nhóm; HAVING lọc kết quả sau tổng hợp. Đây là khác biệt quan trọng: điều kiện trên từng bản ghi thường nằm ở WHERE, còn điều kiện trên giá trị tổng hợp nằm ở HAVING.

Kết quả aggregate thường là scalar hoặc nhiều scalar. Nếu chọn nhiều biểu thức, người gọi cần xử lý kiểu kết quả tương ứng, hoặc dùng constructor expression để tạo DTO thống kê.

~~~sql
SELECT NEW com.example.dto.CustomerRevenue(
    o.customer.id,
    SUM(o.amount),
    COUNT(o)
)
FROM Order o
WHERE o.status = :status
GROUP BY o.customer.id
~~~

Khi dùng GROUP BY, các biểu thức được chọn không tổng hợp thường phải tuân thủ quy tắc grouping của JPQL. Không dựa vào việc một database cụ thể cho phép chọn thêm cột ngoài GROUP BY; provider có thể sinh SQL không portable hoặc truy vấn bị từ chối.

## 10. DISTINCT, thứ tự và số lượng kết quả

JPQL có thể trả kết quả có phần tử lặp, đặc biệt khi join collection. Nếu mục tiêu là các entity gốc duy nhất, có thể dùng:

~~~sql
SELECT DISTINCT c
FROM Customer c
JOIN c.orders o
WHERE o.status = :status
~~~

DISTINCT thuộc ngữ nghĩa kết quả truy vấn. Nó có thể làm tăng chi phí do provider/database phải loại trùng. Không nên thêm DISTINCT theo thói quen để che một join không đúng hoặc để biến một projection thành duy nhất khi các bản ghi trùng vẫn có ý nghĩa.

Nếu cần thứ tự, dùng ORDER BY:

~~~sql
SELECT c
FROM Customer c
WHERE c.status = :status
ORDER BY c.name ASC, c.id ASC
~~~

Thêm khóa duy nhất như id giúp xác định thứ tự giữa các khách hàng có cùng tên. Không có ORDER BY, không được giả định thứ tự kết quả dựa trên thứ tự chèn, khóa chính hoặc kế hoạch SQL.

### Giới hạn số kết quả bằng API

JPQL chuẩn không dùng LIMIT trong chuỗi truy vấn như nhiều dialect SQL. Có thể giới hạn bằng API:

~~~java
TypedQuery<Customer> query = entityManager.createQuery(
    "SELECT c FROM Customer c ORDER BY c.name, c.id",
    Customer.class
);
query.setFirstResult(0);
query.setMaxResults(20);
List<Customer> firstPage = query.getResultList();
~~~

setFirstResult đặt vị trí bắt đầu (zero-based), setMaxResults đặt số kết quả tối đa. Với phân trang ổn định, truy vấn cần ORDER BY đủ xác định. Pagination kết hợp fetch join collection cần đặc biệt thận trọng như đã nêu ở phần trước.

## 11. Bulk UPDATE và DELETE: JPQL vẫn có tác dụng phụ

JPQL không chỉ đọc dữ liệu. Có thể cập nhật hoặc xóa hàng loạt:

~~~sql
UPDATE Customer c
SET c.status = :inactive
WHERE c.lastActiveAt < :cutoff
~~~

Thực thi bằng:

~~~java
int updated = entityManager.createQuery(
    "UPDATE Customer c SET c.status = :inactive " +
    "WHERE c.lastActiveAt < :cutoff"
)
.setParameter("inactive", CustomerStatus.INACTIVE)
.setParameter("cutoff", cutoff)
.executeUpdate();
~~~

Bulk update/delete được thực thi trực tiếp trên dữ liệu lưu trữ và không đi qua cơ chế cập nhật từng entity managed thông thường. Persistence context không tự đồng bộ trạng thái của các entity đang được quản lý với thay đổi bulk; vì vậy, những object đã load có thể trở nên stale. Ứng dụng thường cần flush trước khi chạy bulk operation khi có thay đổi pending, sau đó clear hoặc refresh phù hợp để tránh đọc trạng thái cũ.

Bulk operations cũng không áp dụng đầy đủ vòng đời entity như thao tác remove/update từng instance: không nên giả định entity callbacks, cascade remove hoặc dirty checking được thực hiện như khi thao tác từng entity. Theo hợp đồng Jakarta Persistence, bulk update/delete phải được thực hiện trong transaction và cần được xem như lệnh thay đổi dữ liệu có phạm vi rộng.

Điều này nhắc rằng ngôn ngữ khai báo không đồng nghĩa với không có tác dụng phụ. SELECT mô tả dữ liệu cần đọc; UPDATE và DELETE mô tả thay đổi dữ liệu cần áp dụng. Cần hiểu rõ transaction, persistence context và lifecycle khi dùng các truy vấn ghi.

## 12. JPQL khác SQL ở đâu?

| Khía cạnh | JPQL | SQL |
|---|---|---|
| Mô hình truy vấn | Entity, persistent attribute, association | Table, view, column |
| Tên tham chiếu | Entity name và thuộc tính mapping | Tên đối tượng database |
| Điều hướng quan hệ | Path expression và association join | Join qua điều kiện cột |
| Kết quả | Entity, scalar, Object[] hoặc DTO projection | Dòng/cột dữ liệu |
| Ánh xạ | Provider dựa trên metadata entity | Ứng dụng hoặc ORM ánh xạ kết quả |
| Tính di động | Theo chuẩn Jakarta Persistence, giới hạn bởi tính năng provider | Theo chuẩn SQL và khác biệt dialect |
| Tối ưu thực thi | Provider chuyển JPQL thành SQL rồi database tối ưu | Database tối ưu trực tiếp SQL |

JPQL phù hợp khi ứng dụng muốn truy vấn theo mô hình domain/entity và tận dụng persistence context. Native SQL phù hợp khi cần tính năng đặc thù của database, truy vấn phức tạp chưa được JPQL biểu đạt thuận tiện hoặc kiểm soát trực tiếp SQL. Lựa chọn nên dựa trên yêu cầu và chi phí phụ thuộc provider/database.

## 13. Kiểm thử truy vấn theo ý nghĩa kết quả

Kiểm thử JPQL cần xác nhận cả câu truy vấn lẫn kiểu kết quả mà ứng dụng sử dụng:

1. **Entity result:** entity có đúng loại, đúng identity và trạng thái managed như mong đợi không?
2. **Scalar result:** kiểu dữ liệu và giá trị có đúng không? Null có được xử lý đúng không?
3. **DTO projection:** constructor, thứ tự tham số và kiểu dữ liệu có khớp không?
4. **Join:** entity không có association có bị loại ngoài ý muốn không? Join collection có nhân số dòng không?
5. **Distinct:** có thực sự cần loại trùng không, và việc loại trùng có làm mất thông tin không?
6. **Aggregate:** dữ liệu rỗng, nhóm không có bản ghi và giá trị null có kết quả đúng không?
7. **Pagination:** có ORDER BY đủ xác định không? Fetch join collection có gây vấn đề không?
8. **Bulk operation:** persistence context có được đồng bộ lại và transaction có được kiểm soát không?

Nên chạy integration test trên persistence provider và database gần với môi trường triển khai. Một JPQL hợp lệ có thể được provider chuyển thành SQL khác nhau; kiểm thử chỉ với mock repository không chứng minh được mapping, join, null semantics hay kiểu kết quả thực tế.

## 14. Quy trình đọc và viết một truy vấn JPQL

Khi bắt đầu một truy vấn mới, hãy đi theo thứ tự:

1. Xác định entity root theo entity name.
2. Xác định thuộc tính persistent cần lọc, sắp xếp hoặc hiển thị.
3. Xác định association nào cần điều hướng và chọn JOIN, LEFT JOIN hay fetch join phù hợp.
4. Chọn kiểu kết quả: entity, scalar, nhiều cột hay DTO.
5. Viết điều kiện bằng parameter binding, kiểm tra NULL và collection semantics.
6. Nếu tổng hợp, xác định GROUP BY và HAVING.
7. Nếu cần thứ tự hoặc phân trang, viết ORDER BY đủ xác định và giới hạn kết quả qua API.
8. Kiểm tra SQL được sinh, số truy vấn, lượng dữ liệu tải và trạng thái persistence context.

Một truy vấn tốt thể hiện rõ ý định nghiệp vụ, trả đúng kiểu dữ liệu cần dùng và tránh tải thừa. Khi có vấn đề hiệu năng, hãy xem SQL thực tế, execution plan, số lần round-trip và fetch strategy thay vì chỉ nhìn độ ngắn của chuỗi JPQL.

## Kết luận

JPQL mô tả truy vấn trên entity name, persistent attribute và association trong mô hình đối tượng. Phần SELECT quyết định kết quả là entity được quản lý, scalar, Object[] hay DTO; JOIN và path expression quyết định cách các quan hệ tham gia; parameter, NULL, aggregate, DISTINCT và ORDER BY định hình hợp đồng truy vấn. Hiểu đúng những ngữ nghĩa này giúp ứng dụng tách logic nghiệp vụ khỏi cấu trúc bảng vật lý, đồng thời kiểm soát được lượng dữ liệu tải, trạng thái persistence context và tác dụng phụ của các truy vấn ghi.
