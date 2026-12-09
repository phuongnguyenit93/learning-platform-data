# Kiểm tra SQL sinh ra, kiểu dữ liệu và tính đúng đắn của ánh xạ

Khi dùng ORM hoặc query DSL trong Java, người viết thường truy vấn theo entity, thuộc tính và quan hệ đối tượng. Provider chuyển mô tả đó thành SQL, JDBC bind tham số và đọc các hàng kết quả, sau đó ORM ánh xạ chúng thành entity hoặc DTO. Mỗi bước đều có thể tạo ra lỗi mà câu truy vấn Java nhìn qua không thể hiện.

Một truy vấn chạy không báo lỗi chưa đủ chứng minh kết quả đúng. SQL có thể lọc sai cột, bind tham số sai kiểu, join làm nhân bản hàng, hoặc ORM ánh xạ một giá trị vào thuộc tính không tương ứng. Ngược lại, mapping entity có thể đúng khi đọc một hàng nhưng sai khi ghi, khi xử lý NULL hoặc khi chuyển kiểu dữ liệu.

Vì vậy, cần kiểm chứng ba lớp:

1. **SQL và tham số thực tế:** provider đã sinh câu SQL nào, dùng bảng/cột nào, join và điều kiện ra sao, bind giá trị cùng kiểu JDBC nào?
2. **Hợp đồng kiểu dữ liệu:** kiểu Java, kiểu JDBC và kiểu cột trong DBMS có tương thích về miền giá trị, độ chính xác, NULL và thời gian không?
3. **Ánh xạ kết quả:** mỗi cột có được gán đúng thuộc tính, quan hệ, constructor hoặc DTO theo đúng quy tắc ORM không?

## 1. Từ truy vấn đối tượng đến hàng dữ liệu

Ví dụ một truy vấn JPQL trong Spring Data JPA:

~~~java
@Query("""
    select o
    from Order o
    where o.status = :status
      and o.createdAt >= :cutoff
    """)
List<Order> findRecent(
    @Param("status") OrderStatus status,
    @Param("cutoff") Instant cutoff
);
~~~

JPQL dùng tên entity Order và thuộc tính status, createdAt. Nó không nhất thiết dùng tên bảng và tên cột trong cơ sở dữ liệu. Provider đọc metadata mapping, dịch truy vấn sang SQL theo dialect, bind tham số qua JDBC, nhận ResultSet rồi ánh xạ các hàng về entity.

~~~text
JPQL / Criteria / Query DSL
          |
          v
 ORM hoặc query provider
  - phân tích entity và thuộc tính
  - áp dụng mapping và dialect
          |
          v
 SQL + tham số bind
          |
          v
 JDBC driver
          |
          v
 DBMS: optimizer và executor
          |
          v
 ResultSet + kiểu JDBC
          |
          v
 ORM ánh xạ entity / DTO
          |
          v
 Đối tượng Java mà ứng dụng sử dụng
~~~

SQL được sinh ra là bằng chứng về điều DBMS thực sự nhận. Metadata entity là bằng chứng về điều ORM tin rằng dữ liệu có ý nghĩa gì. Cả hai cần khớp với schema đang chạy và yêu cầu nghiệp vụ.

## 2. Kiểm tra SQL thực tế được sinh ra

### Bật SQL logging trong môi trường phù hợp

Với Hibernate 6, có thể bật log câu SQL và log giá trị tham số bind bằng cấu hình logging:

~~~properties
logging.level.org.hibernate.SQL=DEBUG
logging.level.org.hibernate.orm.jdbc.bind=TRACE
~~~

Trong một số phiên bản Hibernate 5, logger tham số bind thường dùng category org.hibernate.type.descriptor.sql.BasicBinder. Tên logger thay đổi theo phiên bản, vì vậy hãy đối chiếu tài liệu đúng phiên bản đang dùng.

Nếu cần định dạng SQL dễ đọc, có thể bật hibernate.format_sql trong môi trường phát triển. Không nên bật log bind chi tiết một cách mặc định ở production: giá trị tham số có thể chứa thông tin cá nhân, token, dữ liệu tài chính hoặc nội dung nhạy cảm. Hãy giới hạn phạm vi, thời gian lưu và quyền truy cập log.

### Đọc SQL cùng tham số bind

Giả sử log cho thấy truy vấn gần như sau:

~~~sql
select
    o.id,
    o.status,
    o.created_at,
    o.amount
from orders o
where o.status = ?
  and o.created_at >= ?
~~~

Phần SQL có dấu ? cho biết vị trí tham số. Log bind cần giúp xác nhận:

- Tham số thứ nhất mang giá trị trạng thái mong đợi và được bind dưới kiểu tương thích với cột status.
- Tham số thứ hai mang đúng thời điểm, độ chính xác và cách chuyển đổi múi giờ dự kiến.
- Giá trị tenant, user scope hoặc điều kiện phân quyền có được thêm vào khi yêu cầu hay không.
- Truy vấn có điều kiện lọc, join, sort, limit hoặc pagination đúng như ý định không?

Đừng chỉ nhìn câu SQL đã thay dấu ? bằng chuỗi minh họa rồi kết luận. Cần kiểm tra cả kiểu bind. Ví dụ một chuỗi "42" có thể trông giống số nguyên nhưng vẫn khác với tham số JDBC INTEGER; DBMS có thể phải ép kiểu hoặc chọn kế hoạch khác.

### Kiểm tra số lượng và cấu trúc truy vấn

Khi đối chiếu SQL, hãy kiểm tra:

- **FROM và JOIN:** đúng bảng, đúng khóa nối và đúng loại join chưa?
- **WHERE:** điều kiện có được đưa xuống DBMS hay còn bị lọc trong Java?
- **SELECT:** có lấy thừa toàn bộ cột/entity trong khi chỉ cần DTO nhỏ không?
- **ORDER BY và giới hạn hàng:** thứ tự và pagination có được thực hiện ở DBMS không?
- **GROUP BY và aggregate:** phép nhóm có đúng khóa, điều kiện HAVING và kiểu kết quả không?
- **Số truy vấn:** một thao tác nghiệp vụ có phát sinh nhiều câu SQL ngoài dự kiến không?

SQL log cũng giúp phát hiện N+1: một truy vấn tải danh sách chính rồi nhiều truy vấn tương tự được chạy theo từng entity khi ứng dụng truy cập quan hệ lazy.

## 3. Kiểm tra mapping entity với schema

ORM ánh xạ thuộc tính Java vào cột và quan hệ của schema. Không nên dựa hoàn toàn vào tên thuộc tính hoặc naming convention; hãy kiểm tra metadata và schema thực tế.

~~~java
@Entity
@Table(name = "orders")
@Access(AccessType.FIELD)
public class Order {
    @Id
    @GeneratedValue
    private Long id;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", nullable = false, length = 24)
    private OrderStatus status;

    @Column(name = "amount", precision = 19, scale = 4)
    private BigDecimal amount;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;
}
~~~

Trong ví dụ, cần xác minh schema thật có bảng orders, các cột status, amount, created_at, customer_id và các kiểu dữ liệu tương ứng. @Column(nullable = false) hoặc @JoinColumn(nullable = false) mô tả metadata mapping và có thể ảnh hưởng DDL do ORM sinh ra; chúng không chứng minh constraint trong database hiện tại đã tồn tại. Migration và schema đang triển khai mới là căn cứ về constraint thực tế.

### Tên bảng, tên cột và naming strategy

Nếu entity có thuộc tính createdAt, naming strategy có thể ánh xạ thành created_at. Nếu schema dùng tên khác, cần khai báo rõ @Column(name = "..."). Kiểm tra cả schema/catalog nếu DBMS có nhiều schema hoặc bảng cùng tên.

### Field access và property access

JPA xác định cách truy cập mặc định dựa trên vị trí đặt annotation định danh như @Id: trên field thường là field access, trên getter thường là property access. Trộn hai kiểu mà không dùng @Access rõ ràng có thể khiến ORM đọc/ghi khác với kỳ vọng, đặc biệt khi getter/setter có logic chuyển đổi.

### Quan hệ và phía sở hữu

Với quan hệ hai chiều, phía sở hữu (owning side) quyết định mapping khóa ngoại trong JPA. Ví dụ @ManyToOne thường sở hữu khóa ngoại, còn @OneToMany(mappedBy = "customer") là phía nghịch đảo. Nếu cập nhật collection ở phía nghịch đảo mà không cập nhật owning side, thay đổi quan hệ có thể không được ghi như mong đợi.

Kiểm tra:

- @JoinColumn trỏ đúng cột khóa ngoại.
- mappedBy trỏ đúng tên thuộc tính Java ở phía sở hữu.
- Kiểu khóa và kiểu thuộc tính tham chiếu tương thích.
- Nullability và unique constraint phù hợp với quan hệ một-một, một-nhiều hoặc nhiều-nhiều.
- Cascade và orphan removal có đúng vòng đời nghiệp vụ không.

## 4. Kiểm tra kiểu dữ liệu Java, JDBC và DBMS

Một thuộc tính thường đi qua ba lớp kiểu:

| Lớp | Ví dụ | Câu hỏi cần kiểm tra |
|---|---|---|
| Java | Long, BigDecimal, Instant, OrderStatus | Miền giá trị, nullability, precision và ý nghĩa kiểu có đúng không? |
| JDBC | BIGINT, DECIMAL, TIMESTAMP, VARCHAR | Driver bind và đọc kiểu nào? Có ép kiểu không? |
| DBMS | bigint, numeric(19,4), timestamp, varchar(24) | Kiểu cột, precision/scale, timezone và constraint thực tế là gì? |

Tên kiểu giữa các DBMS không nhất thiết giống nhau. JDBC driver và dialect chịu trách nhiệm chuyển đổi; hãy kiểm tra đúng tổ hợp DBMS, driver, ORM và phiên bản.

### Số nguyên và kiểu nullable

int và long trong Java là kiểu primitive, không thể biểu diễn NULL. Integer và Long là wrapper, có thể nhận NULL. Nếu cột có thể NULL nhưng entity dùng primitive, khi hydrate dữ liệu có thể gặp lỗi hoặc phải có quy tắc mặc định không đúng nghiệp vụ.

Với khóa định danh, kiểm tra độ rộng và dấu của kiểu số. Không ánh xạ cột BIGINT vào Integer nếu miền giá trị có thể vượt giới hạn 32 bit.

### DECIMAL/NUMERIC và BigDecimal

Với tiền hoặc số cần độ chính xác thập phân, thường dùng BigDecimal cùng cột DECIMAL hoặc NUMERIC có precision và scale phù hợp. Ví dụ:

~~~sql
amount NUMERIC(19, 4) NOT NULL
~~~

~~~java
@Column(name = "amount", precision = 19, scale = 4, nullable = false)
private BigDecimal amount;
~~~

precision là tổng số chữ số, scale là số chữ số sau dấu thập phân. Cần xác định nghiệp vụ cho phép bao nhiêu chữ số và cách làm tròn khi dữ liệu vượt scale. DBMS có thể làm tròn hoặc báo lỗi tùy kiểu cột, biểu thức và hệ quản trị.

Tránh đổi sang double chỉ để tiện tính toán tiền. double dùng biểu diễn nhị phân dấu phẩy động, có thể không biểu diễn chính xác nhiều phân số thập phân. Ngoài ra, kết quả SUM, phép chia và biểu thức số học trong SQL có quy tắc kiểu kết quả riêng; hãy xác minh kiểu mà provider nhận về.

### Enum: STRING hay ORDINAL

~~~java
@Enumerated(EnumType.STRING)
private OrderStatus status;
~~~

Với EnumType.STRING, ORM lưu tên enum như PAID; đổi tên hằng enum có thể làm dữ liệu cũ không còn ánh xạ được. Với EnumType.ORDINAL, ORM lưu vị trí số của hằng enum; chèn hoặc sắp xếp lại hằng có thể khiến dữ liệu cũ được diễn giải thành trạng thái khác. Cần chọn quy ước có chủ đích và quản lý migration khi thay đổi.

Nếu cần mã lưu trữ ổn định không phụ thuộc tên hằng, có thể dùng AttributeConverter để ánh xạ enum sang mã nghiệp vụ rõ ràng.

### Ngày giờ và múi giờ

Phân biệt Instant, LocalDate, LocalDateTime và OffsetDateTime:

- Instant biểu diễn một thời điểm trên timeline.
- LocalDate chỉ biểu diễn ngày, không có giờ hay múi giờ.
- LocalDateTime là ngày giờ địa phương, không tự xác định một thời điểm duy nhất nếu thiếu múi giờ.
- OffsetDateTime chứa offset UTC tại thời điểm biểu diễn.

DBMS có kiểu timestamp và quy tắc chuyển đổi khác nhau. PostgreSQL phân biệt timestamp without time zone và timestamp with time zone; kiểu thứ hai lưu thời điểm và hiển thị theo timezone phiên làm việc, không lưu nguyên tên múi giờ ban đầu. Các DBMS khác có quy tắc riêng. Kiểm tra timezone của JVM, JDBC driver, DB session và dữ liệu migration để tránh lệch giờ hoặc mất offset.

### Chuỗi, độ dài và collation

Đối chiếu VARCHAR(n) với String, giới hạn độ dài, encoding và collation. Collation có thể ảnh hưởng so sánh, sắp xếp và tính duy nhất, ví dụ phân biệt chữ hoa/thường hoặc dấu. Một giá trị Java hợp lệ về độ dài ký tự có thể vẫn vượt giới hạn byte hoặc quy tắc của schema tùy encoding và DBMS.

### Boolean và kiểu đặc thù

Một số DBMS lưu Boolean trực tiếp; hệ khác dùng kiểu số hoặc kiểu tương đương. Kiểm tra cách dialect ánh xạ. Với UUID, JSON, ARRAY, enum database, spatial hoặc kiểu riêng của DBMS, cần xác minh hỗ trợ của driver và ORM, đặc biệt khi dùng native query.

## 5. NULL, default và converter

### NULL khác giá trị mặc định

Nếu cột cho phép NULL, entity nên dùng kiểu có thể biểu diễn NULL hoặc quy tắc chuyển đổi rõ ràng. Không nên tự thay NULL bằng 0, chuỗi rỗng hay một enum mặc định trừ khi nghiệp vụ định nghĩa như vậy.

@Column(nullable = false) là metadata mapping; constraint NOT NULL trong schema cần được tạo và xác minh riêng. Tương tự, giá trị default của database không nhất thiết được dùng nếu ORM luôn gửi cột với giá trị NULL trong INSERT.

### AttributeConverter

Converter cho phép ánh xạ kiểu miền nghiệp vụ sang kiểu cơ bản mà JPA provider hỗ trợ:

~~~java
@Convert(converter = CurrencyCodeConverter.class)
@Column(name = "currency_code", length = 3)
private Currency currency;

@Converter
public class CurrencyCodeConverter
        implements AttributeConverter<Currency, String> {

    @Override
    public String convertToDatabaseColumn(Currency value) {
        return value == null ? null : value.getCurrencyCode();
    }

    @Override
    public Currency convertToEntityAttribute(String value) {
        return value == null ? null : Currency.getInstance(value);
    }
}
~~~

Khi dùng converter, kiểm tra cả hai chiều:

- Giá trị Java được ghi thành đúng biểu diễn trong cột.
- Giá trị đọc từ DB được chuyển thành đúng đối tượng Java.
- NULL được xử lý theo đúng hợp đồng.
- Dữ liệu cũ hoặc mã không hợp lệ được xử lý có chủ đích.

Không nên giả định converter tự áp dụng cho mọi native query, function hoặc kiểu trả về tùy biến. Cách áp dụng phụ thuộc mapping và API truy vấn.

## 6. Entity mapping và DTO projection có hợp đồng khác nhau

### Entity mapping

Khi truy vấn select o from Order o, provider thường lấy các cột cần thiết để hydrate entity theo mapping. Entity có identity trong persistence context; nhiều hàng cùng định danh có thể được biểu diễn bằng cùng một instance quản lý trong một persistence context.

Kiểm tra:

- Khóa chính được ánh xạ đúng và ổn định.
- Các cột bắt buộc có giá trị hợp lệ.
- Quan hệ được hydrate theo fetch strategy dự kiến.
- Trường version dùng optimistic locking được ánh xạ đúng.
- Entity không vô tình ghi đè dữ liệu khi detached/merge hoặc khi có trigger/default ở database.

### DTO constructor projection

JPQL có thể tạo DTO bằng constructor expression:

~~~java
@Query("""
    select new com.example.dto.OrderSummary(
        o.id, o.status, o.amount, o.createdAt
    )
    from Order o
    where o.customer.id = :customerId
    """)
List<OrderSummary> findSummaries(
    @Param("customerId") Long customerId
);
~~~

~~~java
public record OrderSummary(
    Long id,
    OrderStatus status,
    BigDecimal amount,
    Instant createdAt
) {}
~~~

Thứ tự và kiểu đối số trong constructor phải tương thích với biểu thức SELECT và kiểu kết quả JPQL. Một thay đổi trong projection mà không cập nhật DTO có thể làm truy vấn lỗi khi khởi tạo kết quả hoặc chuyển đổi kiểu.

### Native query mapping

Native SQL làm việc trực tiếp với tên bảng, cột và cú pháp của DBMS. Kiểu kết quả scalar do JDBC driver trả về có thể khác kiểu Java mong đợi, đặc biệt với số tổng hợp, UUID, timestamp và kiểu riêng của DBMS. Nếu ánh xạ entity, các cột cần thiết cho mapping phải có tên/alias tương thích. Với DTO, dùng result set mapping hoặc API projection mà provider hỗ trợ; đừng giả định tên alias tự động bảo đảm kiểu chính xác.

### Kiểu trả về của aggregate

Trong JPQL, các aggregate có quy tắc kiểu kết quả được đặc tả. Ví dụ COUNT trả Long; AVG trả Double; SUM có kiểu trả về phụ thuộc kiểu đối số, chẳng hạn SUM(BigDecimal) trả BigDecimal. Native SQL chịu thêm quy tắc kiểu của DBMS và driver. Hãy xác minh kiểu runtime khi ánh xạ aggregate sang DTO.

## 7. Quan hệ, fetch và số hàng trả về

Mapping quan hệ có thể khiến SQL được sinh ra khác nhiều so với truy vấn nhìn thấy trong Java.

~~~java
@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "customer_id")
private Customer customer;

@OneToMany(mappedBy = "customer")
private List<Order> orders;
~~~

Nếu truy vấn danh sách khách hàng rồi truy cập customer.getOrders() cho từng khách hàng, provider có thể phát sinh thêm truy vấn lazy. Kiểm tra SQL log để phát hiện N+1. Có thể cân nhắc projection, fetch join, EntityGraph hoặc batch fetching, nhưng phải kiểm tra số hàng sau join và tác động tới pagination.

Một join tới collection có thể nhân bản hàng SQL cho mỗi phần tử con. ORM có thể tái sử dụng entity theo identity, nhưng số hàng DBMS trả về và số phần tử trong collection/result list là hai khái niệm khác nhau. Hãy kiểm tra cardinality, DISTINCT, cách provider xử lý kết quả và giới hạn pagination.

Ngoài ra, fetch eager không có nghĩa mọi quan hệ luôn được tải bằng một JOIN duy nhất. Provider có thể dùng truy vấn phụ hoặc chiến lược khác. Cần quan sát SQL và đo số truy vấn thay vì suy luận chỉ từ FetchType.

## 8. Kiểm tra schema và migration

Mapping chỉ đúng khi khớp schema thực tế ở môi trường triển khai. Cần đối chiếu:

- Tên schema, bảng, cột và constraint.
- Kiểu cột, precision, scale, độ dài và nullability.
- Primary key, foreign key, unique constraint và index.
- Default, generated identity, sequence và trigger.
- Enum/check constraint, collation và timezone.
- Phiên bản migration đã được áp dụng ở môi trường đang kiểm tra.

Không nên dựa vào schema tự sinh của ORM làm bằng chứng duy nhất. Trong hệ thống dùng migration, migration là nguồn thay đổi schema có kiểm soát; kiểm tra schema sau khi migration chạy và đối chiếu với mapping. Có thể bật chế độ validate của ORM để phát hiện một số sai khác, nhưng validation không thay thế kiểm thử dữ liệu, constraint và hành vi thực tế.

## 9. Kiểm thử mapping bằng cơ sở dữ liệu thật hoặc tương thích

Unit test thuần Java không thể chứng minh provider sinh SQL đúng với dialect và driver thực tế. Nên có integration test dùng cùng loại DBMS với production, hoặc môi trường tương thích sát về phiên bản và extension.

Một bộ kiểm thử có thể bao gồm:

1. **Schema test:** chạy migration, xác minh bảng/cột/constraint và ORM validation.
2. **Round-trip test:** tạo entity, flush, clear persistence context rồi đọc lại; so sánh các giá trị quan trọng.
3. **Query result test:** thêm dữ liệu đại diện và xác minh WHERE, JOIN, GROUP BY, ORDER BY và pagination.
4. **Type boundary test:** kiểm tra NULL, số lớn, scale thập phân, chuỗi tối đa, enum và thời điểm gần ranh giới ngày/múi giờ.
5. **Relationship test:** kiểm tra owning side, foreign key, cascade, lazy/eager và số truy vấn.
6. **DTO/native query test:** xác minh alias, thứ tự constructor, kiểu runtime và giá trị aggregate.
7. **Concurrency/transaction test:** kiểm tra version, isolation và dữ liệu quan sát được nếu nghiệp vụ phụ thuộc giao dịch.

Ví dụ round-trip test với JPA:

~~~java
entityManager.persist(order);
entityManager.flush();
entityManager.clear();

Order reloaded = entityManager.find(Order.class, order.getId());
assertEquals(order.getStatus(), reloaded.getStatus());
assertEquals(0, order.getAmount().compareTo(reloaded.getAmount()));
assertEquals(order.getCreatedAt(), reloaded.getCreatedAt());
~~~

flush() buộc provider gửi thay đổi xuống database; clear() loại entity khỏi persistence context để lần find tiếp theo phải đọc lại. Khi kiểm tra timestamp, cần tính đến precision mà DBMS hỗ trợ: một số cột làm tròn hoặc cắt phần nano giây. Test nên so sánh theo precision thực tế và quy tắc nghiệp vụ, không yêu cầu độ chính xác mà schema không lưu được.

### Vì sao nên dùng đúng DBMS trong integration test?

H2 hoặc một DBMS thay thế có thể khác PostgreSQL, MySQL hay SQL Server về kiểu dữ liệu, cú pháp, collation, NULL, sequence, JSON, timestamp, locking và optimizer. Test chạy xanh trên H2 chưa chứng minh SQL production chạy đúng. Testcontainers hoặc môi trường CI chuyên biệt có thể khởi chạy đúng loại DBMS để kiểm thử migration, mapping và truy vấn.

## 10. Quy trình điều tra khi kết quả ánh xạ sai

Khi một thuộc tính entity hoặc DTO có giá trị bất thường, hãy lần theo đường đi của dữ liệu:

1. **Xác nhận dữ liệu trong DBMS:** đọc trực tiếp hàng và kiểu cột bằng công cụ SQL, trong đúng transaction/schema.
2. **Xem SQL được sinh:** xác nhận bảng, cột, join, điều kiện, alias, sort và pagination.
3. **Xem bind parameter:** xác nhận giá trị và kiểu JDBC của từng tham số.
4. **Kiểm tra ResultSet:** xác nhận DBMS trả hàng/cột nào, alias và kiểu dữ liệu thực tế.
5. **Kiểm tra mapping metadata:** annotation, access strategy, converter, enum, relationship, constructor projection.
6. **Kiểm tra driver và dialect:** xác nhận chuyển đổi JDBC/Java và hỗ trợ kiểu dữ liệu theo phiên bản.
7. **Tạo integration test tái hiện:** dùng dữ liệu biên và schema giống môi trường lỗi.
8. **Sửa một nguyên nhân và chạy lại:** xác nhận cả kết quả đọc, ghi và truy vấn liên quan.

| Triệu chứng | Nơi cần kiểm tra đầu tiên |
|---|---|
| Thuộc tính luôn NULL | Tên cột/alias, field-property access, converter và giá trị thực trong DB. |
| Enum không đọc được hoặc sai trạng thái | EnumType, converter và dữ liệu lưu STRING/ORDINAL. |
| Số tiền sai phần thập phân | DECIMAL precision/scale, kiểu aggregate và phép làm tròn. |
| Thời điểm lệch giờ | Java time type, SQL timestamp type, JDBC timezone và DB session timezone. |
| Entity bị thiếu hoặc nhân đôi | JOIN, khóa chính, cardinality, DISTINCT và cách hydrate kết quả. |
| Truy vấn chạy nhiều lần | Lazy loading, N+1, flush tự động hoặc vòng lặp gọi repository. |
| Chỉ lỗi trên production | Schema migration, dialect/driver version, collation, dữ liệu và cấu hình môi trường. |
| DTO projection lỗi kiểu | Thứ tự constructor, kiểu aggregate, alias và kiểu scalar do driver trả về. |

## 11. Checklist trước khi tin vào một truy vấn đối tượng

- [ ] SQL sinh ra khớp với ý định truy vấn và không tải dữ liệu thừa.
- [ ] Tham số bind đúng giá trị, kiểu và thứ tự.
- [ ] Tên bảng/cột, schema và khóa join khớp migration đang triển khai.
- [ ] Kiểu Java, JDBC và DBMS tương thích về miền giá trị, NULL, precision và timezone.
- [ ] Enum, converter và field/property access có quy tắc rõ ràng.
- [ ] Entity, relationship và DTO projection ánh xạ đúng cột, khóa và constructor.
- [ ] Số lượng hàng, trùng lặp, sort và pagination đúng yêu cầu.
- [ ] Không có N+1 hoặc truy vấn phụ ngoài dự kiến.
- [ ] Integration test chạy trên DBMS tương thích với production.
- [ ] Log và dữ liệu kiểm thử không làm lộ thông tin nhạy cảm.

## Ghi nhớ

Truy vấn đối tượng là một chuỗi chuyển đổi từ entity/DTO qua provider, SQL, JDBC và ResultSet rồi trở lại Java. Để xác nhận tính đúng đắn, hãy xem SQL thực tế cùng tham số bind, đối chiếu kiểu Java/JDBC/cột DBMS, kiểm tra mapping entity và projection, rồi xác minh bằng integration test trên hệ quản trị tương thích. Khi kết quả sai, lần theo từng ranh giới chuyển đổi sẽ giúp tìm đúng nguyên nhân thay vì chỉ sửa câu JPQL hoặc annotation theo phỏng đoán.
