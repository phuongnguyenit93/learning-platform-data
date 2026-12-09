# Quan sát giao dịch hoặc truy vấn sinh ra từ khai báo trong Spring

Trong Spring, ta thường mô tả thao tác dữ liệu bằng repository method, JPQL, Criteria API hoặc Specification. Ta cũng khai báo ranh giới giao dịch bằng annotation như @Transactional. Spring Data, JPA provider và transaction manager phối hợp để biến các khai báo này thành SQL, bind parameter, mở transaction, flush thay đổi và commit hoặc rollback.

Muốn hiểu một khai báo thực sự làm gì, hãy quan sát cả đường đi:

1. Repository method hoặc domain operation được gọi.
2. Spring áp dụng proxy và transaction metadata.
3. JPA provider tạo query hoặc theo dõi thay đổi entity.
4. Hibernate phát SQL và bind parameter qua JDBC.
5. Database thực thi statement trong transaction.
6. Transaction manager hoàn tất bằng commit hoặc rollback.

Bài thực hành dùng Spring Boot 3, Spring Data JPA, Hibernate 6 và H2 để quan sát đường đi này. Các bước tập trung vào truy vấn khai báo, transaction, flush, rollback và cách đọc log. SQL minh họa có thể khác alias, kiểu dữ liệu hoặc cú pháp giữa H2, PostgreSQL và các dialect khác.

## 1. Mục tiêu và kết quả cần đạt

Sau bài thực hành, bạn có thể:

- Bật và tắt log SQL, bind parameter và transaction theo từng mục đích.
- Quan sát SQL được sinh từ derived query, JPQL và Specification.
- Phân biệt câu query được khai báo với SQL thực tế được gửi qua JDBC.
- Nhận biết transaction bắt đầu, tham gia, flush, commit và rollback.
- Giải thích vì sao SQL UPDATE có thể xuất hiện lúc flush hoặc commit thay vì ngay tại setter.
- Phát hiện query lặp và N+1.
- Dùng EXPLAIN để xem kế hoạch thực thi ở database.
- Thu thập bằng chứng đủ để debug mà không làm lộ dữ liệu nhạy cảm.

## 2. Bức tranh cần quan sát

~~~mermaid
flowchart TD
    A[Application service] --> B[Spring transaction proxy]
    B --> C[Repository declaration]
    C --> D[JPA / Hibernate]
    D --> E[JDBC statement and bind values]
    E --> F[Database]
    B --> G[Transaction manager]
    G --> H[Begin / Commit / Rollback]
    F --> I[Rows and execution plan]
~~~

Mỗi lớp trả lời một câu hỏi khác nhau:

| Lớp | Điều cần quan sát | Công cụ hoặc tín hiệu |
|---|---|---|
| Application | Use case gọi method nào? | Application log, breakpoint |
| Transaction | Có transaction không, bắt đầu/kết thúc lúc nào? | Spring transaction log |
| Repository | Khai báo query hoặc specification nào? | Source code, test |
| ORM | Hibernate tạo SQL gì? | Hibernate SQL logger |
| JDBC | Parameter nào được bind vào placeholder? | Hibernate bind logger hoặc JDBC proxy |
| Database | Query plan, index, lock và thời gian? | EXPLAIN, database monitoring |

SQL log không cho biết đầy đủ query plan. Transaction log cũng không cho biết một câu SELECT có dùng index hay không. Cần kết hợp đúng loại bằng chứng cho câu hỏi đang điều tra.

## 3. Chuẩn bị project Spring Boot

Tạo ứng dụng Spring Boot 3.x với các dependency:

- Spring Web nếu muốn gọi endpoint qua HTTP.
- Spring Data JPA.
- H2 Database để chạy lab cục bộ.
- Spring Boot Test.

Spring Boot 3.x sử dụng Hibernate 6 trong cấu hình phổ biến. Nếu project dùng Spring Boot 2.x/Hibernate 5, tên logger bind parameter sẽ khác; phần sau có ghi chú riêng.

Ví dụ dependency Maven:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-data-jpa</artifactId>
    </dependency>
    <dependency>
        <groupId>com.h2database</groupId>
        <artifactId>h2</artifactId>
        <scope>runtime</scope>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

Không cần thêm phiên bản Hibernate riêng nếu Spring Boot dependency management đã quản lý phiên bản tương thích.

## 4. Cấu hình database và log

Tạo application.yml:

~~~yaml
spring:
  datasource:
    url: jdbc:h2:mem:declarative_lab;DB_CLOSE_DELAY=-1
    username: sa
    password:
  jpa:
    open-in-view: false
    hibernate:
      ddl-auto: create-drop
    properties:
      hibernate:
        format_sql: true

logging:
  level:
    org.hibernate.SQL: DEBUG
    org.hibernate.orm.jdbc.bind: TRACE
    org.springframework.transaction.interceptor: TRACE
    org.springframework.orm.jpa.JpaTransactionManager: DEBUG
~~~

Trong lab, bind logger được bật để nhìn parameter. Khi chạy trên dữ liệu thật, không nên để TRACE lâu dài vì giá trị bind có thể chứa email, token, thông tin khách hàng hoặc dữ liệu bí mật.

Không cần bật spring.jpa.show-sql nếu đã dùng logger org.hibernate.SQL. Bật cả hai thường tạo log SQL trùng và khó đọc.

### Logger theo phiên bản Hibernate

| Phiên bản | SQL | Bind parameter |
|---|---|---|
| Hibernate 6 | org.hibernate.SQL | org.hibernate.orm.jdbc.bind |
| Hibernate 5 | org.hibernate.SQL | org.hibernate.type.descriptor.sql.BasicBinder |

Tên category có thể thay đổi giữa các bản phát hành. Nếu logger không xuất hiện, kiểm tra Hibernate version thực tế trong dependency tree và tài liệu tương ứng.

### Bật log theo nhu cầu

Chỉ xem SQL:

~~~yaml
logging:
  level:
    org.hibernate.SQL: DEBUG
~~~

Xem SQL và bind parameter trong môi trường lab:

~~~yaml
logging:
  level:
    org.hibernate.SQL: DEBUG
    org.hibernate.orm.jdbc.bind: TRACE
~~~

Xem transaction boundary:

~~~yaml
logging:
  level:
    org.springframework.transaction.interceptor: TRACE
    org.springframework.orm.jpa.JpaTransactionManager: DEBUG
~~~

Có thể bật các category tạm thời qua logging configuration hoặc management endpoint được bảo vệ, nếu ứng dụng đã cấu hình hỗ trợ. Không mở endpoint thay đổi log level cho mạng công khai.

## 5. Tạo mô hình dữ liệu tối thiểu

Dùng hai entity Customer và PurchaseOrder. Quan hệ nhiều đơn hàng tới một khách hàng giúp quan sát cả truy vấn quan hệ và N+1.

~~~java
@Entity
@Table(name = "customer")
public class Customer {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false)
    private String name;

    protected Customer() {}

    public Customer(String name) {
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

Order dùng tên bảng purchase_order để tránh trùng từ khóa SQL phổ biến:

~~~java
@Entity
@Table(name = "purchase_order")
public class PurchaseOrder {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false, length = 20)
    private OrderStatus status;

    @Column(nullable = false, precision = 12, scale = 2)
    private BigDecimal total;

    @Version
    private Long version;

    protected PurchaseOrder() {}

    public PurchaseOrder(
            Customer customer,
            OrderStatus status,
            BigDecimal total) {
        this.customer = customer;
        this.status = status;
        this.total = total;
    }

    public Long getId() {
        return id;
    }

    public Customer getCustomer() {
        return customer;
    }

    public OrderStatus getStatus() {
        return status;
    }

    public BigDecimal getTotal() {
        return total;
    }

    public void markPaid() {
        if (status != OrderStatus.PENDING) {
            throw new IllegalStateException("Order is not pending");
        }
        status = OrderStatus.PAID;
    }
}
~~~

Enum:

~~~java
public enum OrderStatus {
    PENDING,
    PAID,
    CANCELLED
}
~~~

Field version được Hibernate dùng cho optimistic locking. Khi cập nhật entity có @Version, SQL UPDATE thường kiểm tra version cũ và tăng version mới. Chi tiết câu SQL phụ thuộc dialect và mapping.

## 6. Khai báo repository theo ba cách

Repository:

~~~java
public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long>,
                JpaSpecificationExecutor<PurchaseOrder> {

    List<PurchaseOrder>
    findByCustomer_IdAndStatusOrderByIdDesc(
        Long customerId,
        OrderStatus status
    );

    List<PurchaseOrder> findByStatusOrderByIdDesc(OrderStatus status);

    @Query("""
        select p
        from PurchaseOrder p
        where p.customer.id = :customerId
          and p.total >= :minimum
        order by p.id
        """)
    List<PurchaseOrder> findLargeOrders(
        @Param("customerId") Long customerId,
        @Param("minimum") BigDecimal minimum
    );

    @EntityGraph(attributePaths = "customer")
    List<PurchaseOrder> findWithCustomerByStatus(OrderStatus status);
}
~~~

Repository cho Customer:

~~~java
public interface CustomerRepository
        extends JpaRepository<Customer, Long> {
}
~~~

Ba cách biểu diễn:

| Cách | Ví dụ | Ai xây dựng predicate? |
|---|---|---|
| Derived query | findByCustomer_IdAndStatus... | Spring Data phân tích tên method |
| JPQL @Query | findLargeOrders | Người viết JPQL; Hibernate dịch sang SQL |
| Specification | Predicate từ CriteriaBuilder | Code xây expression tree qua Criteria API |

Derived query và JPQL đều là khai báo. Ta mô tả điều kiện và kết quả cần lấy; Spring Data/JPA provider tạo SQL tương ứng.

### Specification cho truy vấn có điều kiện động

~~~java
public final class PurchaseOrderSpecs {
    private PurchaseOrderSpecs() {}

    public static Specification<PurchaseOrder> forCustomer(Long customerId) {
        return (root, query, cb) ->
            cb.equal(root.get("customer").get("id"), customerId);
    }

    public static Specification<PurchaseOrder> minimumTotal(
            BigDecimal minimum) {
        return (root, query, cb) ->
            cb.greaterThanOrEqualTo(root.get("total"), minimum);
    }
}
~~~

Ghép điều kiện:

~~~java
Specification<PurchaseOrder> spec =
    PurchaseOrderSpecs.forCustomer(customerId)
        .and(PurchaseOrderSpecs.minimumTotal(new BigDecimal("100.00")));

List<PurchaseOrder> result = repository.findAll(spec);
~~~

Hibernate nhận Criteria tree và sinh SQL. Hãy quan sát xem hai điều kiện được ghép thành AND và parameter được bind ra sao.

## 7. Seed dữ liệu cho bài lab

Tạo dữ liệu qua repository để Hibernate sinh câu INSERT:

~~~java
@Component
class LabDataLoader implements CommandLineRunner {
    private final CustomerRepository customers;
    private final PurchaseOrderRepository orders;

    LabDataLoader(
            CustomerRepository customers,
            PurchaseOrderRepository orders) {
        this.customers = customers;
        this.orders = orders;
    }

    @Override
    public void run(String... args) {
        Customer lan = customers.save(new Customer("Lan"));
        Customer minh = customers.save(new Customer("Minh"));

        orders.saveAll(List.of(
            new PurchaseOrder(lan, OrderStatus.PENDING,
                new BigDecimal("120.00")),
            new PurchaseOrder(lan, OrderStatus.PAID,
                new BigDecimal("250.00")),
            new PurchaseOrder(lan, OrderStatus.PENDING,
                new BigDecimal("80.00")),
            new PurchaseOrder(minh, OrderStatus.PENDING,
                new BigDecimal("175.00"))
        ));
    }
}
~~~

Để bài lab dễ lặp lại, dùng database in-memory và create-drop. Mỗi lần khởi động ứng dụng sẽ tạo schema và seed lại dữ liệu.

Quan sát log startup: Hibernate phát DDL, sau đó INSERT. IDENTITY generation có thể khiến INSERT xảy ra sớm để lấy generated ID; batching và thời điểm flush tùy chiến lược ID và provider.

## 8. Gọi derived query và đọc SQL sinh ra

Tạo application service:

~~~java
@Service
class OrderQueryService {
    private final PurchaseOrderRepository orders;

    OrderQueryService(PurchaseOrderRepository orders) {
        this.orders = orders;
    }

    @Transactional(readOnly = true)
    public List<PurchaseOrder> pendingOrders(Long customerId) {
        return orders.findByCustomer_IdAndStatusOrderByIdDesc(
            customerId, OrderStatus.PENDING);
    }
}
~~~

readOnly=true là hint để transaction manager/provider tối ưu một số thao tác đọc; nó không phải cơ chế bảo mật hoặc cam kết tuyệt đối rằng mọi câu ghi đều bị chặn. Nếu cần bảo đảm không ghi, hãy dùng quyền database, API và kiểm tra phù hợp.

Gọi method với customerId của Lan. Log SQL có thể có dạng gần như:

~~~sql
select
    p1_0.id,
    p1_0.customer_id,
    p1_0.status,
    p1_0.total,
    p1_0.version
from purchase_order p1_0
where p1_0.customer_id = ?
  and p1_0.status = ?
order by p1_0.id desc
~~~

Tên alias, thứ tự cột và cú pháp có thể khác theo Hibernate/dialect. Điều cần xác nhận:

- Có predicate theo customer_id.
- Có predicate theo status.
- ORDER BY theo id giảm dần.
- Parameter được bind đúng giá trị.

Trong Hibernate 6, bind logger có thể hiển thị tương tự:

~~~text
binding parameter (1:BIGINT) <- [1]
binding parameter (2:VARCHAR) <- [PENDING]
~~~

Đây là ví dụ minh họa. Thứ tự parameter phụ thuộc query đã sinh.

### Bài tập quan sát 1

1. Chạy query với customerId của Lan.
2. Chạy lại với customerId của Minh.
3. Thay status từ PENDING sang PAID.
4. Đối chiếu SQL có thay đổi không.
5. Đối chiếu parameter thay đổi nhưng cấu trúc SQL giữ nguyên hay không.

Ghi lại method declaration, SQL, parameter và số hàng trả về. Nếu cấu trúc SQL không như dự kiến, kiểm tra property path trong method name và mapping quan hệ.

## 9. Quan sát JPQL @Query

Gọi findLargeOrders với customerId của Lan và minimum 100.00.

JPQL khai báo entity và property:

~~~sql
select p
from PurchaseOrder p
where p.customer.id = :customerId
  and p.total >= :minimum
order by p.id
~~~

Hibernate chuyển nó sang SQL dùng bảng và cột vật lý. SQL minh họa:

~~~sql
select
    p1_0.id,
    p1_0.customer_id,
    p1_0.status,
    p1_0.total,
    p1_0.version
from purchase_order p1_0
where p1_0.customer_id = ?
  and p1_0.total >= ?
order by p1_0.id
~~~

JPQL không phải SQL. Nó tham chiếu entity PurchaseOrder và property customer.id; Hibernate chịu trách nhiệm ánh xạ chúng thành purchase_order và customer_id.

### Bài tập quan sát 2

- Đổi điều kiện minimum từ 100.00 thành 200.00.
- Xác nhận query structure có giữ nguyên và bind value thay đổi.
- Bỏ ORDER BY trong JPQL ở một nhánh thử nghiệm.
- Quan sát SQL có ORDER BY hay không.
- Giải thích vì sao không được dựa vào thứ tự hàng khi query không có ORDER BY.

## 10. Quan sát Specification và Criteria API

Gọi findAll với Specification đã ghép ở mục 6. SQL dự kiến có hai predicate:

~~~sql
select
    p1_0.id,
    p1_0.customer_id,
    p1_0.status,
    p1_0.total,
    p1_0.version
from purchase_order p1_0
where p1_0.customer_id = ?
  and p1_0.total >= ?
~~~

Điểm cần quan sát:

- Specification tạo Criteria predicate.
- .and(...) trở thành điều kiện AND.
- Field path được chuyển thành cột SQL.
- Literal/giá trị đầu vào được bind qua parameter.

Không nối trực tiếp user input vào chuỗi SQL. Criteria API và bind parameter giúp tách cấu trúc query khỏi giá trị dữ liệu.

### Bài tập quan sát 3

1. Chỉ dùng forCustomer.
2. Chỉ dùng minimumTotal.
3. Ghép hai Specification bằng and.
4. Thử ghép bằng or.
5. So sánh SQL và kết quả.

Đặt câu hỏi: khi thêm một predicate AND, tập kết quả có thể lớn hơn tập ban đầu không? Dùng dữ liệu lab để kiểm chứng tính chất này.

## 11. Bật log transaction và xác định ranh giới

Tạo service cập nhật trạng thái:

~~~java
@Service
class OrderCommandService {
    private final PurchaseOrderRepository orders;

    OrderCommandService(PurchaseOrderRepository orders) {
        this.orders = orders;
    }

    @Transactional
    public void markPaid(Long id) {
        PurchaseOrder order = orders.findById(id)
            .orElseThrow();
        order.markPaid();
        orders.flush();
    }
}
~~~

Gọi markPaid từ một bean khác hoặc qua HTTP controller. Đừng gọi method transactional bằng self-invocation trong cùng instance khi đang kiểm tra proxy behavior.

Transaction log có thể thể hiện các thông tin tương tự:

~~~text
Getting transaction for [OrderCommandService.markPaid]
Creating new transaction with name [OrderCommandService.markPaid]
Opened new EntityManager
Initiating transaction commit
Committing JPA transaction
Closing JPA EntityManager
~~~

Đây là dạng log minh họa, không phải chuỗi cố định. Tên logger và câu chữ phụ thuộc Spring version, transaction manager và log level.
Nếu method tham gia transaction có sẵn, log có thể thể hiện việc tham gia thay vì tạo transaction mới.

### Bài tập quan sát 4

- Gọi markPaid cho một order PENDING.
- Xác định log mở transaction.
- Tìm SELECT tải entity.
- Tìm UPDATE phát ra khi flush.
- Tìm log commit.
- Gọi lại cho order đã PAID và ghi nhận lỗi domain.

@Transactional thường được áp dụng qua Spring proxy. Khi method được gọi từ bean khác, proxy có thể mở transaction trước khi vào method. Gọi trực tiếp method khác trong cùng object thường bỏ qua proxy, do đó annotation trên method được gọi nội bộ có thể không tạo transaction mới.

## 12. Flush không đồng nghĩa commit

JPA dùng persistence context để theo dõi entity. Khi gọi setter hoặc method đổi state, Hibernate thường chỉ đánh dấu entity dirty. SQL UPDATE có thể được gửi sau đó khi:

- EntityManager flush được gọi.
- Transaction commit kích hoạt flush.
- Query chạy trong FlushMode AUTO và provider cần đồng bộ thay đổi để query phản ánh đúng state.

orders.flush() trong ví dụ buộc Hibernate gửi SQL trước khi method kết thúc. Nhưng flush không commit transaction.

~~~mermaid
sequenceDiagram
    participant App as Application
    participant EM as EntityManager
    participant DB as Database
    App->>EM: Load order
    EM->>DB: SELECT
    DB-->>EM: Row
    App->>EM: markPaid()
    Note over EM: Entity becomes dirty
    App->>EM: flush()
    EM->>DB: UPDATE
    Note over DB: Still inside transaction
    App->>EM: commit()
    EM->>DB: COMMIT
~~~

Nếu UPDATE đã xuất hiện trong log nhưng transaction rollback, database vẫn có thể khôi phục trạng thái cũ. SQL log chỉ cho biết statement được gửi; cần transaction log hoặc truy vấn trạng thái sau rollback để biết thay đổi có được commit hay không.

## 13. Thực hành rollback

Thêm method thử nghiệm:

~~~java
@Transactional
public void markPaidThenFail(Long id) {
    PurchaseOrder order = orders.findById(id).orElseThrow();
    order.markPaid();
    orders.flush();
    throw new IllegalStateException("rollback demonstration");
}
~~~

Gọi method từ một bean khác và bắt exception ở caller. Sau đó mở transaction mới để đọc order:

~~~java
@Transactional(readOnly = true)
public OrderStatus statusOf(Long id) {
    return orders.findById(id).orElseThrow().getStatus();
}
~~~

Kết quả kỳ vọng: SQL UPDATE đã được flush trong transaction đầu tiên, nhưng vì exception không được xử lý bên trong transaction và là RuntimeException, Spring mặc định rollback. Đọc bằng transaction mới cho thấy status vẫn PENDING.

Lưu ý:

- Spring mặc định rollback với RuntimeException và Error.
- Checked exception không tự động rollback theo mặc định; có thể cấu hình rollbackFor.
- Nếu code bắt exception bên trong transactional method và không đánh dấu rollback-only, transaction có thể commit.
- Nếu database constraint hoặc lỗi SQL làm transaction rollback-only, commit cuối có thể thất bại dù code đã bắt exception.

### Bài tập quan sát 5

1. Gọi markPaidThenFail.
2. Xác nhận UPDATE xuất hiện.
3. Xác nhận rollback xuất hiện.
4. Đọc lại status trong transaction mới.
5. Thử thay IllegalStateException bằng checked exception được khai báo và quan sát khác biệt.
6. Thêm rollbackFor cho checked exception rồi chạy lại.

## 14. REQUIRED và REQUIRES_NEW trong lời gọi lồng nhau

Propagation xác định method mới xử lý transaction hiện có như thế nào.

| Propagation | Hành vi phổ biến |
|---|---|
| REQUIRED | Tham gia transaction hiện có; nếu chưa có thì tạo mới |
| REQUIRES_NEW | Tạm treo transaction hiện có và mở transaction độc lập |
| SUPPORTS | Tham gia nếu có; nếu không thì chạy không transaction |
| MANDATORY | Yêu cầu phải có transaction |
| NOT_SUPPORTED | Tạm treo transaction hiện có và chạy không transaction |
| NEVER | Báo lỗi nếu đang có transaction |

Bài tập:

1. Tạo service ngoài có @Transactional.
2. Tạo service ghi audit với @Transactional(propagation = REQUIRES_NEW).
3. Gọi audit service rồi làm outer service ném RuntimeException.
4. Đọc lại cả dữ liệu nghiệp vụ và audit record.

Nếu cả hai transaction hoạt động như thiết kế, outer transaction rollback nhưng transaction audit độc lập có thể đã commit. Dùng một bean riêng cho audit service để lời gọi đi qua proxy. Không gọi method REQUIRES_NEW bằng self-invocation rồi kết luận propagation không hoạt động.

REQUIRES_NEW có thể giữ connection thứ hai trong khi transaction ngoài bị treo. Dùng nó có chủ đích vì connection pool nhỏ hoặc transaction lồng nhiều tầng có thể gây cạn connection.

## 15. Quan sát N+1 query với quan hệ LAZY

Method findByStatusOrderByIdDesc trả các PurchaseOrder thuộc nhiều khách hàng. Quan hệ customer được khai báo LAZY. Nếu code duyệt kết quả rồi gọi getCustomer().getName() cho từng order, Hibernate có thể phát một SELECT customer cho mỗi customer chưa được nạp.

Ví dụ:

~~~java
@Service
class CustomerNameQueryService {
    private final PurchaseOrderRepository repository;

    CustomerNameQueryService(PurchaseOrderRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    public List<String> namesWithLazyLoading() {
        List<PurchaseOrder> result =
            repository.findByStatusOrderByIdDesc(OrderStatus.PENDING);
        return result.stream()
            .map(order -> order.getCustomer().getName())
            .toList();
    }

    @Transactional(readOnly = true)
    public List<String> namesWithEntityGraph() {
        return repository.findWithCustomerByStatus(OrderStatus.PENDING)
            .stream()
            .map(order -> order.getCustomer().getName())
            .toList();
    }

    @Transactional(readOnly = true)
    public List<String> namesWithFetchJoin() {
        return repository.findWithCustomerByStatusFetchJoin(OrderStatus.PENDING)
            .stream()
            .map(order -> order.getCustomer().getName())
            .toList();
    }
}
~~~

Với dữ liệu seed, kết quả có order của cả Lan và Minh. Query đầu tiên tải order; khi truy cập customer LAZY, Hibernate có thể phát thêm SELECT cho từng customer chưa được nạp. Số query thực tế còn phụ thuộc persistence context và cache.

Có thể dùng EntityGraph:

~~~java
@EntityGraph(attributePaths = "customer")
List<PurchaseOrder> findWithCustomerByStatus(OrderStatus status);
~~~

Hoặc dùng fetch join trong JPQL khi phù hợp:

~~~java
@Query("""
    select p
    from PurchaseOrder p
    join fetch p.customer
    where p.status = :status
    """)
List<PurchaseOrder> findWithCustomerByStatusFetchJoin(
    @Param("status") OrderStatus status);
~~~

Đây là hai cách thay thế nhau cho cùng mục đích; có thể đặt chúng dưới hai method name khác nhau để so sánh trong một repository. Chạy lazy loading, EntityGraph và fetch join trong cùng một transaction rồi đếm SELECT. EntityGraph hoặc fetch join có thể làm SQL join; kết quả cụ thể phụ thuộc mapping, pagination và provider. Với collection fetch join và pagination, cần đặc biệt kiểm tra vì có thể tạo duplicate row hoặc pagination sai/không hiệu quả.

## 16. Từ SQL log đến query plan

SQL log cho biết statement được gửi. Nó không chứng minh database chọn index nào, ước lượng bao nhiêu hàng hay thực hiện join theo thứ tự nào.

Để xem query plan, lấy câu SELECT tương ứng và chạy EXPLAIN trên database:

~~~sql
EXPLAIN
SELECT id, customer_id, status, total
FROM purchase_order
WHERE customer_id = 1
  AND status = 'PENDING'
ORDER BY id DESC;
~~~

Trong PostgreSQL có thể dùng EXPLAIN (ANALYZE, BUFFERS) cho truy vấn đọc trên dữ liệu lab để xem số liệu thực thi. ANALYZE thực sự chạy statement; không áp dụng tùy tiện cho DML hoặc truy vấn có side effect.

Đọc các thông tin:

- Scan type: sequential scan, index scan hoặc bitmap scan.
- Index được chọn và cột index.
- Estimated rows và actual rows.
- Filter rows bị loại.
- Join algorithm.
- Sort operation.
- Execution time và buffer read.

Một index phù hợp cho filter có thể là composite index theo customer_id và status, nhưng thứ tự cột cần dựa vào workload, selectivity và ORDER BY. Không tạo index chỉ vì một query lab chạy chậm trên vài hàng.

## 17. Phân biệt thời gian query với thời gian transaction

Một transaction có thể chứa:

- Nhiều SELECT/UPDATE.
- Thời gian xử lý CPU giữa các statement.
- Chờ lock hoặc connection.
- Gọi remote service nếu code đặt sai ranh giới.
- Flush và commit.

Thời gian một câu SQL không bằng tổng thời gian transaction. Nếu transaction kéo dài, hãy xem cả thời gian giữa các query và công việc ngoài database.

Không giữ transaction mở trong lúc chờ người dùng hoặc gọi network chậm nếu không có lý do rõ ràng. Transaction dài có thể giữ lock, connection và snapshot lâu hơn cần thiết.

## 18. Dùng JDBC proxy khi cần nhìn ở tầng JDBC

Hibernate SQL logger rất hữu ích, nhưng đôi lúc cần quan sát statement tại JDBC boundary, ví dụ khi có nhiều thư viện truy cập database hoặc muốn đo thời gian execute qua DataSource.

Có thể dùng thư viện như datasource-proxy hoặc P6Spy trong profile lab:

- Ghi nhận PreparedStatement.
- Ghi nhận parameter binding.
- Đo thời gian thực thi.
- Gắn query với connection hoặc transaction context nếu cấu hình hỗ trợ.

JDBC proxy không thay thế database query plan. Nó quan sát lời gọi JDBC; database vẫn có thể parse, optimize, cache plan hoặc thực thi theo cách riêng.

Chỉ bật giá trị parameter ở môi trường lab với dữ liệu giả. Nếu log final SQL đã thay literal vào statement, nguy cơ lộ PII/secret càng cao.

## 19. Test cũng có thể làm thay đổi cách quan sát transaction

Spring Boot test slice như @DataJpaTest thường chạy test trong transaction và rollback sau test. Điều đó thuận tiện để cô lập dữ liệu nhưng có thể làm bạn không thấy commit như ở production.

Nếu cần quan sát commit:

- Dùng test không tự bọc transaction.
- Hoặc chủ động kết thúc test transaction bằng API test transaction phù hợp.
- Hoặc gọi use case qua transaction proxy từ một test context không có outer test transaction.

Không chỉ dựa vào log commit của repository call khi test đang nằm trong transaction do test framework mở. Transaction service có thể chỉ tham gia transaction test và không commit ở cuối method.

### Ví dụ kiểm tra transaction bằng integration test

~~~java
@SpringBootTest
class OrderTransactionTest {
    @Autowired
    OrderCommandService commands;

    @Autowired
    PurchaseOrderRepository orders;

    @Test
    void commitsPaidStatus() {
        Long id = createPendingOrder();

        commands.markPaid(id);

        assertThat(orders.findById(id).orElseThrow().getStatus())
            .isEqualTo(OrderStatus.PAID);
    }
}
~~~

Test này minh họa gọi service qua Spring context. Trong project thật cần chuẩn bị fixture độc lập và đảm bảo không có test-level transaction bao quanh nếu muốn quan sát commit thật.

## 20. Đọc log theo một chuỗi sự kiện

Khi debug, lọc log theo timestamp, thread và request/correlation ID nếu ứng dụng có MDC. Sau đó ghép:

1. Request hoặc message bắt đầu use case.
2. Application service được gọi.
3. Transaction proxy mở hoặc tham gia transaction.
4. Repository method được gọi.
5. Hibernate phát SQL.
6. JDBC bind parameter.
7. Database trả kết quả hoặc update count.
8. Transaction commit hoặc rollback.
9. Response hoặc event được phát.

Log SQL không phải lúc nào cũng chứa correlation ID. Có thể bổ sung application log trước và sau repository call; nếu cần gắn context sâu hơn, dùng datasource proxy hoặc tracing instrumentation đã được cấu hình.

Tránh thêm log trong mọi getter/setter hoặc mọi lambda. Chỉ ghi ở ranh giới có ý nghĩa và tránh làm log thay đổi timing đến mức che giấu race condition.

## 21. Troubleshooting: dấu hiệu và hướng kiểm tra

| Dấu hiệu | Nguyên nhân có thể | Kiểm tra |
|---|---|---|
| Không thấy SQL | Logger sai category, query chưa chạy, log level thấp | Kiểm tra Hibernate version và repository invocation |
| Thấy SQL nhưng không thấy parameter | Bind logger sai version hoặc log level | Hibernate 6/5 logger category |
| UPDATE xuất hiện muộn | Dirty checking và flush theo commit/query | Tìm flush hoặc commit boundary |
| UPDATE xuất hiện nhưng dữ liệu không đổi | Transaction rollback | Kiểm tra rollback log và đọc lại trong transaction mới |
| Nhiều SELECT tương tự | N+1, vòng lặp gọi repository, lazy loading | Đếm query theo request và inspect relation access |
| Transaction không mở | Method không qua proxy, không có transaction manager phù hợp | Kiểm tra public entry point, bean boundary và wiring |
| Transaction đã mở nhưng không commit | Outer transaction còn hoạt động hoặc rollback-only | Theo dõi propagation và exception |
| Query nhanh ở local nhưng chậm ở production | Dữ liệu, index, statistics, lock hoặc plan khác | EXPLAIN và database metrics |
| Parameter khác mong đợi | Mapping, converter, timezone hoặc input sai | Bind log trong lab và inspect value source |
| Log lộ thông tin | Bind TRACE hoặc proxy ghi literal | Tắt bind logging, mask và giới hạn quyền truy cập |

## 22. Bảo vệ dữ liệu khi quan sát SQL

Bind parameter có thể chứa:

- Email, số điện thoại, địa chỉ.
- Mã khách hàng hoặc thông tin thanh toán.
- Access token, password hoặc secret.
- Dữ liệu cá nhân hoặc dữ liệu nghiệp vụ nhạy cảm.

Quy tắc vận hành:

- Chỉ bật bind TRACE trong môi trường lab hoặc điều tra có kiểm soát.
- Ưu tiên dữ liệu giả đã seed.
- Không gửi log thô chứa secret vào ticket/chat.
- Giới hạn thời gian bật log và tự động tắt sau khi điều tra.
- Giới hạn quyền đọc log và thời gian lưu.
- Dùng masking/redaction ở tầng logging nếu cần.
- Không log toàn bộ entity bằng toString nếu có field nhạy cảm.

Trong production, thường ưu tiên query count, latency, error rate, transaction duration và trace metadata thay vì giá trị bind.

## 23. Bài thực hành tổng hợp

Thực hiện theo thứ tự:

### Phần A — Truy vấn khai báo

1. Chạy derived query cho customer Lan và status PENDING.
2. Ghi SQL, bind parameter và kết quả.
3. Chạy JPQL query với minimum total.
4. Chạy Specification chỉ có customer predicate.
5. Ghép Specification bằng AND rồi bằng OR.
6. So sánh số predicate và tập kết quả.

### Phần B — Transaction

1. Gọi markPaid cho một order PENDING.
2. Xác định transaction begin và commit.
3. Xác định thời điểm UPDATE được phát.
4. Gọi markPaidThenFail.
5. Xác nhận UPDATE được flush nhưng transaction rollback.
6. Đọc trạng thái bằng transaction mới.

### Phần C — Hiệu năng

1. Chạy query lấy nhiều order.
2. Đọc customer name trong vòng lặp.
3. Đếm SELECT phát sinh.
4. Thêm EntityGraph hoặc fetch join.
5. So sánh số query và kết quả.
6. Chạy EXPLAIN cho query filter theo customer và status.

### Phần D — Ghi nhận bằng chứng

Tạo bảng kết quả:

| Thí nghiệm | Khai báo | SQL quan sát | Transaction | Kết luận |
|---|---|---|---|---|
| Derived query | Method name | Ghi lại predicate | Read-only | ... |
| JPQL | @Query | Ghi lại join/filter | Read-only | ... |
| Specification | Criteria tree | Ghi lại AND/OR | Read-only | ... |
| Update | Entity transition | UPDATE khi flush | Commit | ... |
| Forced failure | Entity transition | UPDATE rồi rollback | Rollback | ... |
| N+1 | Lazy relationship | Nhiều SELECT | Read-only | ... |

Không cần chép toàn bộ log. Chọn đoạn đại diện có timestamp, SQL, parameter đã được làm sạch và transaction outcome.

## 24. Câu hỏi phân tích sau thực hành

Trả lời các câu hỏi:

1. Derived query, JPQL và Specification khác nhau ở đâu?
2. Vì sao JPQL không phải SQL?
3. Hibernate lấy metadata nào để chuyển property thành table/column?
4. Vì sao query structure có thể giữ nguyên trong khi bind parameter thay đổi?
5. Khi nào Hibernate flush entity dirty?
6. Vì sao flush không đồng nghĩa commit?
7. Vì sao UPDATE xuất hiện trong log vẫn có thể bị rollback?
8. @Transactional được áp dụng qua cơ chế nào trong Spring?
9. Vì sao self-invocation có thể làm transaction annotation không hoạt động như kỳ vọng?
10. REQUIRED và REQUIRES_NEW khác nhau thế nào?
11. Vì sao readOnly=true không phải bảo đảm tuyệt đối rằng không có write?
12. Làm sao phân biệt N+1 với một query có nhiều join?
13. SQL log cho biết điều gì và không cho biết điều gì về query plan?
14. Khi nào nên dùng EXPLAIN ANALYZE?
15. Vì sao bind parameter TRACE không phù hợp để bật thường trực trong production?

## 25. Mở rộng: so sánh khai báo với SQL viết tay

Chọn cùng một truy vấn lọc order theo customer, status và minimum total. Viết một phiên bản bằng JPQL/Specification và một phiên bản SQL trực tiếp trong database console.

So sánh:

- Predicate và toán tử có tương đương không?
- Null semantics có giống nhau không?
- Duplicate và ordering có giống nhau không?
- Bind type có tương thích không?
- Query plan và index có khác không?
- ORM có tải thêm cột hoặc relationship không cần thiết không?

Không kết luận hai cách tương đương chỉ vì cùng trả một tập kết quả với fixture nhỏ. Thử thêm NULL, duplicate, dữ liệu biên và dataset lớn hơn.

## 26. Liên hệ với lập trình khai báo

Spring Data JPA và Spring transaction cho thấy hai dạng khai báo khác nhau:

| Khai báo | Điều được mô tả | Engine/framework thực hiện |
|---|---|---|
| Derived repository method | Điều kiện lọc, sắp xếp và projection | Spring Data phân tích method và tạo query |
| JPQL @Query | Truy vấn trên entity/property | Hibernate dịch sang SQL |
| Specification | Cây predicate có thể ghép | Criteria API và Hibernate tạo SQL |
| @Transactional | Ranh giới và policy transaction | Spring proxy và transaction manager |
| Entity state change | Trạng thái domain mong muốn | Persistence context phát hiện dirty state và flush |

Người viết mô tả điều kiện và ranh giới. Framework quyết định SQL cụ thể, thời điểm flush và cách quản lý transaction theo metadata cùng runtime context. Quan sát log giúp xác nhận engine đã diễn giải khai báo ra sao; EXPLAIN và database metrics giúp hiểu bước thực thi bên dưới.

## 27. Checklist khi điều tra query hoặc transaction trong Spring

Trước khi kết luận, hãy xác nhận:

1. Đang chạy Spring Boot và Hibernate version nào?
2. Repository method, JPQL hoặc Specification nào được gọi?
3. SQL logger đã bật đúng category chưa?
4. Bind logger có phù hợp Hibernate version không?
5. SQL có đúng predicate, join và ORDER BY không?
6. Parameter có đúng kiểu và giá trị mong đợi không?
7. Transaction có được mở qua Spring proxy không?
8. Method đang tạo transaction mới hay tham gia transaction hiện có?
9. Có flush trước commit không?
10. Kết quả cuối là commit hay rollback?
11. Có lazy loading hoặc N+1 không?
12. Query plan có dùng index phù hợp không?
13. Có lock wait hoặc transaction duration bất thường không?
14. Log có lộ dữ liệu cá nhân hoặc secret không?
15. Đã tắt mức log chẩn đoán sau khi hoàn thành chưa?

## 28. Thử thách cuối bài

Một endpoint tìm các đơn hàng PENDING có tổng tiền trên 100 của một khách hàng. Endpoint trả về tên khách hàng và tổng tiền. Một endpoint khác đánh dấu đơn hàng PAID và phát event OrderPaid.

Hãy thực hiện:

- Viết derived query và Specification cho endpoint tìm kiếm.
- Quan sát SQL và parameter được bind.
- Thêm cách tải Customer để tránh N+1.
- Dùng EXPLAIN kiểm tra query plan.
- Đặt @Transactional(readOnly = true) cho use case đọc.
- Đặt transaction cho use case cập nhật trạng thái.
- Quan sát UPDATE, flush và commit.
- Cố ý ném RuntimeException sau flush để xác minh rollback.
- Ghi OrderPaid vào outbox cùng transaction với cập nhật order.
- Phân biệt log SQL, log transaction và event publisher log.
- Tắt bind TRACE và xác nhận log không còn dữ liệu nhạy cảm.

Giải thích vì sao event không nên được phát trước khi transaction lưu order commit thành công, và vì sao outbox giúp nối trạng thái database với việc phát event đáng tin cậy hơn.

Quan sát truy vấn và giao dịch sinh ra từ khai báo là cách kiểm chứng ranh giới giữa mô tả và thực thi. Khi biết đọc SQL, bind parameter, flush, commit, rollback và query plan, ta có thể giải thích hành vi của Spring bằng bằng chứng cụ thể, phát hiện vấn đề hiệu năng và giữ cho việc gỡ lỗi không làm lộ dữ liệu của hệ thống.
