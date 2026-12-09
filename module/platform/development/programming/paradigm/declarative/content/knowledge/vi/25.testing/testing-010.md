# Kiểm thử tích hợp dữ liệu, giao dịch và cấu hình framework

Một ứng dụng khai báo thường dựa vào nhiều cơ chế do framework và hạ tầng thực thi: ánh xạ đối tượng xuống bảng dữ liệu, truy vấn SQL hoặc repository, transaction manager, dependency injection, cấu hình theo môi trường, message broker và dịch vụ bên ngoài. Unit test có thể xác minh một hàm hoặc một quy tắc riêng lẻ, nhưng chưa chứng minh các thành phần này phối hợp đúng khi chạy cùng nhau.

Kiểm thử tích hợp (integration testing) xác minh hành vi tại ranh giới giữa các thành phần thực tế. Với dữ liệu, ta cần biết câu truy vấn có chạy đúng trên database mục tiêu không. Với giao dịch, ta cần biết commit, rollback và isolation có đúng theo hợp đồng không. Với cấu hình framework, ta cần biết property được bind, validate, override và inject vào đúng bean hay không.

Đây là phần quan trọng của lập trình khai báo: annotation, mapping, query, transaction boundary và cấu hình mô tả điều framework phải thực hiện. Kiểm thử tích hợp xác minh runtime thực sự diễn giải các khai báo đó theo cách ứng dụng mong đợi.

## 1. Kiểm thử tích hợp xác minh điều gì?

Một integration test thường chạy nhiều thành phần thật trong cùng một luồng:

~~~text
Test
 |
 v
Application Service
 |
 +----> Repository / ORM
 |             |
 |             v
 |          Database
 |
 +----> Transaction Manager
 |
 +----> Framework Configuration
 |
 +----> External Adapter / Message Broker
~~~

Ví dụ một use case tạo đơn hàng có thể:

1. Nhận yêu cầu từ application service.
2. Kiểm tra chính sách và dữ liệu đầu vào.
3. Lưu đơn hàng qua repository.
4. Ghi một outbox event trong cùng transaction.
5. Commit transaction.
6. Một publisher đọc outbox và gửi message.

Unit test có thể mock repository và publisher để kiểm tra logic điều phối. Integration test cần xác minh mapping, transaction và việc lưu outbox thực sự hoạt động trên database tương thích.

### 1.1. Phân biệt unit, integration và end-to-end test

| Loại test | Phạm vi | Câu hỏi chính |
|---|---|---|
| Unit test | Một hàm, class hoặc quy tắc | Logic cục bộ có đúng không? |
| Integration test | Một nhóm thành phần và ranh giới thật | Các thành phần có phối hợp đúng không? |
| End-to-end test | Luồng người dùng qua nhiều hệ thống | Hệ thống hoàn chỉnh có đáp ứng yêu cầu không? |

Integration test không nhất thiết phải khởi chạy toàn bộ hệ thống. Một test repository với database thật hoặc một test cấu hình Spring ApplicationContext đã có thể là integration test.

### 1.2. Chọn ranh giới cần kiểm tra

Nên chọn ranh giới dựa trên rủi ro:

- Repository và database: SQL, mapping, constraint, pagination.
- Transaction manager và database: commit, rollback, propagation, isolation.
- Framework và cấu hình: binding, validation, profile, overrides.
- Application service và adapter: thứ tự gọi, lỗi và retry.
- Outbox publisher và broker: giao message, duplicate và acknowledgment.

Không cần biến mọi unit test thành integration test. Chỉ dùng thành phần thật tại ranh giới mà hành vi của chúng cần được xác minh.

## 2. Kiểm thử với database thật hoặc engine tương thích

Repository và ORM thường dựa vào đặc tính cụ thể của database. Một test chạy trên database khác có thể qua nhưng ứng dụng production vẫn lỗi.

### 2.1. Vì sao database thay thế có thể cho kết quả khác?

Các hệ quản trị có thể khác nhau về:

- SQL dialect và cú pháp.
- Kiểu dữ liệu, JSON, UUID và timestamp.
- Quy tắc collation, so sánh chữ hoa/chữ thường và accent.
- Cách xử lý NULL và biểu thức.
- Sequence, identity và generated key.
- Unique constraint, foreign key và check constraint.
- Locking, deadlock và isolation.
- Index, execution plan và giới hạn truy vấn.
- Transactional DDL và hành vi migration.

Ví dụ, một truy vấn dùng toán tử JSON đặc thù có thể chạy trên PostgreSQL nhưng không chạy hoặc có ngữ nghĩa khác trên H2. Một test dùng H2 vì tiện có thể không phát hiện lỗi production.

### 2.2. Chọn chiến lược database test

| Chiến lược | Khi phù hợp | Giới hạn |
|---|---|---|
| Database thật dùng chung | Môi trường kiểm thử đã được quản lý | Dễ va chạm dữ liệu nếu không cô lập |
| Database container cho mỗi suite | Cần đúng engine và phiên bản | Khởi động tốn thời gian |
| H2 hoặc in-memory DB | Test mapping hoặc logic đơn giản không phụ thuộc dialect | Không đại diện đầy đủ cho database production |
| Mock repository | Test logic service | Không kiểm tra SQL, mapping hoặc transaction thật |

Nếu production dùng PostgreSQL, integration test quan trọng nên chạy trên PostgreSQL cùng phiên bản hoặc phiên bản được hỗ trợ. Tương tự với MySQL, SQL Server hay database khác.

### 2.3. Testcontainers

Testcontainers cho phép test khởi chạy database trong container và kết nối ứng dụng đến instance đó. Ví dụ với Java, JUnit 5 và PostgreSQL:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@SpringBootTest
@Testcontainers
class OrderRepositoryIntegrationTest {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16.6-alpine")
            .withDatabaseName("orders_test")
            .withUsername("test")
            .withPassword("test");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Test
    void contextStartsWithRealPostgres() {
        // Assertions are added by each repository test.
    }
}
~~~

Ví dụ minh họa cấu hình; dự án cần khai báo dependency Testcontainers tương ứng và chọn phiên bản image được tổ chức hỗ trợ. Trong CI cần pin tag phiên bản cụ thể hoặc digest image, rồi nâng cấp có chủ đích để kết quả có thể tái lập.

### 2.4. Test phải quản lý vòng đời container

Container có thể được khởi chạy một lần cho class hoặc suite tùy cách cấu hình. Cần xác định:

- Container có được tái sử dụng giữa các class không?
- Database có được reset trước mỗi test không?
- Schema được tạo bằng migration hay ORM auto-create?
- Test chạy song song có dùng chung database không?
- Log container có được giữ khi test thất bại không?

Tái sử dụng container nhanh hơn nhưng đòi hỏi dữ liệu và schema được cô lập tốt. Một container riêng cho mỗi test cô lập cao hơn nhưng thường tốn thời gian.

Với Spring Test, ApplicationContext có thể được cache giữa các test class. Nếu JUnit dừng static container sau một class nhưng context còn được tái sử dụng ở class tiếp theo, DataSource có thể vẫn trỏ đến container đã dừng. Cần thiết kế vòng đời container tương thích với context cache, chẳng hạn dùng singleton container sống suốt test suite hoặc cấu hình context/container theo cùng vòng đời.

## 3. Kiểm thử repository và truy vấn khai báo

Repository thường che giấu câu SQL hoặc chi tiết ORM. Integration test cần xác minh truy vấn thực sự trả về đúng tập dữ liệu, kể cả trường hợp biên.

### 3.1. Kiểm thử bằng fixture có chủ đích

Giả sử repository có phương thức tìm đơn hàng đã thanh toán của một khách hàng:

~~~java
interface OrderRepository extends JpaRepository<Order, Long> {
    List<Order> findByCustomerIdAndStatus(
        Long customerId,
        OrderStatus status
    );

    long countByCustomerIdAndStatus(
        Long customerId,
        OrderStatus status
    );
}
~~~

Test cần tạo dữ liệu đủ để phân biệt điều kiện:

- Một đơn PAID của khách hàng cần kiểm tra.
- Một đơn PENDING của cùng khách hàng.
- Một đơn PAID của khách hàng khác.
- Một trường hợp không có đơn hàng.

Ví dụ:

~~~java
@Test
void returnsOnlyPaidOrdersForRequestedCustomer() {
    Long customerId = 10L;
    Long otherCustomerId = 20L;

    orderRepository.save(order(customerId, OrderStatus.PAID));
    orderRepository.save(order(customerId, OrderStatus.PENDING));
    orderRepository.save(order(otherCustomerId, OrderStatus.PAID));

    List<Order> result =
        orderRepository.findByCustomerIdAndStatus(
            customerId,
            OrderStatus.PAID
        );

    assertThat(result).hasSize(1);
    assertThat(result.get(0).getCustomerId()).isEqualTo(customerId);
    assertThat(result.get(0).getStatus()).isEqualTo(OrderStatus.PAID);
}
~~~

Test xác minh cả điều kiện customerId lẫn status. Chỉ tạo một bản ghi phù hợp rồi kiểm tra size bằng 1 chưa đủ để phát hiện truy vấn bỏ sót một predicate.

### 3.2. Kiểm tra NULL và dữ liệu thiếu

Nếu truy vấn có điều kiện nullable, cần tạo dữ liệu NULL để xác minh semantics thực tế:

~~~sql
SELECT *
FROM orders
WHERE discount_code <> 'VIP';
~~~

Trong SQL, phép so sánh với NULL tạo UNKNOWN. Hàng có discount_code NULL không tự động được chọn bởi điều kiện trên. Nếu nghiệp vụ muốn bao gồm NULL, truy vấn phải diễn đạt rõ:

~~~sql
WHERE discount_code <> 'VIP'
   OR discount_code IS NULL
~~~

Integration test nên có trường hợp NULL thay vì chỉ kiểm thử dữ liệu đầy đủ.

### 3.3. Kiểm tra duplicate và join

Join một-nhiều có thể làm một đối tượng xuất hiện nhiều hàng. Nếu repository trả về DTO hoặc kết quả aggregate, cần xác minh:

- Số hàng và số đối tượng thực tế.
- Duplicate có được giữ hay loại bỏ theo hợp đồng.
- Aggregate có đếm đúng khi join nhiều bảng không.
- Pagination có áp dụng trước hay sau join theo ngữ nghĩa mong muốn.

Không nên thêm DISTINCT chỉ để làm test qua nếu nghiệp vụ cần giữ các dòng trùng hợp lệ.

### 3.4. Pagination và sorting

Test pagination nên tạo nhiều bản ghi hơn page size, kiểm tra:

- Tổng số phần tử.
- Số trang.
- Không trùng hoặc mất bản ghi giữa các trang.
- Thứ tự sắp xếp ổn định.

Nếu sort theo một cột không duy nhất, nên thêm khóa phụ để tạo thứ tự xác định, ví dụ createdAt DESC, id DESC. Nếu không, hai hàng có cùng createdAt có thể đổi vị trí giữa các lần truy vấn.

### 3.5. Flush và clear persistence context

ORM có thể giữ entity trong persistence context. Test chỉ đọc lại cùng entity từ context có thể không chứng minh dữ liệu đã được ghi và đọc đúng từ database.

Với JPA, có thể flush và clear trước khi truy vấn lại:

~~~java
entityManager.flush();
entityManager.clear();

Order reloaded = orderRepository.findById(orderId).orElseThrow();
assertThat(reloaded.getStatus()).isEqualTo(OrderStatus.PAID);
~~~

flush() đẩy thay đổi xuống database; clear() bỏ entity đang được quản lý để lần đọc tiếp theo phải lấy lại dữ liệu. Điều này giúp phát hiện lỗi mapping và constraint mà việc đọc lại từ cache có thể che giấu.

## 4. Kiểm thử transaction: commit và rollback

Transaction là ranh giới bảo đảm một nhóm thay đổi dữ liệu được xử lý theo hợp đồng. Integration test cần xác minh kết quả sau khi transaction thực sự kết thúc.

### 4.1. Kiểm tra commit

Một test có thể gọi service transactional rồi đọc dữ liệu trong transaction độc lập:

~~~java
@Test
void savesOrderWhenOperationSucceeds() {
    Long orderId = orderService.createOrder(validCommand());

    Order persisted = transactionTemplate.execute(status ->
        orderRepository.findById(orderId).orElseThrow()
    );

    assertThat(persisted.getStatus()).isEqualTo(OrderStatus.CREATED);
}
~~~

Chi tiết quản lý transaction của test phụ thuộc cấu hình. Điều quan trọng là phép đọc xác minh phải quan sát trạng thái sau commit, không chỉ đọc lại trong cùng persistence context hoặc cùng transaction chưa kết thúc.

### 4.2. Kiểm tra rollback khi có lỗi

Giả sử service lưu đơn hàng rồi một bước sau đó ném exception:

~~~java
@Transactional
public Long createOrderThenFail(CreateOrderCommand command) {
    Order order = orderRepository.save(toOrder(command));
    reserveInventory(order);
    throw new IllegalStateException("Simulated failure");
}
~~~

Test cần xác minh cả đơn hàng và reservation được quản lý trong transaction đã rollback:

~~~java
@Test
void rollsBackDatabaseChangesWhenOperationFails() {
    Long testCustomerId = uniqueCustomerId();

    assertThatThrownBy(() ->
        orderService.createOrderThenFail(
            validCommandFor(testCustomerId)
        )
    ).isInstanceOf(IllegalStateException.class);

    Long count = transactionTemplate.execute(status ->
        orderRepository.countByCustomerIdAndStatus(
            testCustomerId,
            OrderStatus.CREATED
        )
    );

    assertThat(count).isZero();
}
~~~

Ví dụ giả định repository và service dùng cùng transaction manager và cùng database transaction; uniqueCustomerId và validCommandFor là helper của test. Truy vấn kiểm tra theo định danh riêng giúp test không bị ảnh hưởng bởi dữ liệu từ test khác. Nếu reservation là lời gọi đến hệ thống ngoài, rollback database không thể tự hoàn tác hệ thống đó.

### 4.3. Quy tắc rollback của Spring

Theo quy tắc rollback mặc định phổ biến của Spring, transaction được đánh dấu rollback khi RuntimeException hoặc Error thoát khỏi phương thức transactional. Checked exception không tự động kích hoạt rollback theo quy tắc này. Ứng dụng có thể cấu hình rollback rule toàn cục hoặc theo phương thức; cần kiểm tra phiên bản và cấu hình thực tế trước khi kết luận.

Nếu nghiệp vụ yêu cầu rollback với checked exception, có thể cấu hình:

~~~java
@Transactional(rollbackFor = IOException.class)
public void importOrders() throws IOException {
    // Read and persist imported orders.
}
~~~

Test phải xác minh chính sách rollback đã chọn. Không nên giả định mọi exception đều có cùng hành vi.

## 5. Những bẫy của test chạy trong transaction bao ngoài

Spring Test có thể tự mở transaction cho test method khi dùng @Transactional. Mặc định, transaction test thường được rollback sau khi test kết thúc.

Điều này hữu ích để dọn dữ liệu, nhưng có thể che giấu lỗi transaction thực tế.

### 5.1. Test rollback cuối test không chứng minh service rollback

Giả sử test gọi service, service không rollback khi gặp lỗi, nhưng test transaction cuối cùng vẫn rollback. Dữ liệu không còn sau test, khiến test có thể kết luận sai rằng service rollback đúng.

Muốn kiểm tra ranh giới transaction của service, cần quan sát trạng thái từ transaction khác sau khi transaction service kết thúc, hoặc chủ động điều khiển transaction test để xác minh commit/rollback.

### 5.2. Transaction trong test và transaction của service

Nếu test method đã có transaction, service dùng propagation REQUIRED thường tham gia transaction hiện có. Khi đó test không kiểm tra được một transaction độc lập của service.

Để kiểm tra đúng ranh giới:

- Không mở transaction bao ngoài nếu mục tiêu là xác minh transaction của service.
- Hoặc dùng TestTransaction/TransactionTemplate để kết thúc transaction test có chủ đích.
- Đọc lại dữ liệu qua transaction mới.
- Xác minh trạng thái sau khi commit hoặc rollback thật.

### 5.3. Thread khác không tự tham gia transaction của test

Transaction thường gắn với thread hoặc execution context mà transaction manager quản lý. Một tác vụ chạy trong executor, @Async hoặc consumer message thường không tự tham gia transaction của test thread.

Test dùng @Transactional không thể giả định dữ liệu do thread khác ghi sẽ bị rollback cùng transaction của test. Cần cleanup riêng hoặc dùng database/schema cô lập.

## 6. Propagation và ranh giới transaction

Spring cung cấp các propagation mode để quy định cách một phương thức tham gia transaction hiện có.

| Propagation | Ý nghĩa khái quát | Điều cần kiểm thử |
|---|---|---|
| REQUIRED | Tham gia transaction hiện có hoặc tạo transaction mới | Hai thao tác có cùng commit/rollback không |
| REQUIRES_NEW | Tạm treo transaction hiện tại và tạo transaction mới | Giao dịch mới có commit độc lập không |
| SUPPORTS | Tham gia nếu có, nếu không chạy không transaction | Hành vi ở cả hai trường hợp |
| MANDATORY | Yêu cầu phải có transaction | Gọi ngoài transaction phải thất bại |
| NOT_SUPPORTED | Tạm treo transaction và chạy không transaction | Thay đổi nào còn tồn tại khi transaction ngoài rollback |
| NEVER | Yêu cầu không có transaction | Gọi trong transaction phải thất bại |
| NESTED | Có thể dùng savepoint trong transaction hiện tại nếu manager hỗ trợ | Rollback nested có giữ thay đổi bên ngoài savepoint không |

Hành vi chính xác còn phụ thuộc transaction manager và database. Đặc biệt, NESTED không được hỗ trợ giống nhau ở mọi manager.

### 6.1. Kiểm thử REQUIRES_NEW

Một thao tác audit có thể cần commit độc lập với thao tác nghiệp vụ. Nếu transaction ngoài rollback, audit transaction REQUIRES_NEW có thể vẫn commit.

Test cần:

1. Bắt đầu transaction ngoài.
2. Gọi thao tác audit REQUIRES_NEW.
3. Đánh dấu transaction ngoài rollback.
4. Đọc từ transaction mới.
5. Xác minh audit còn tồn tại và dữ liệu nghiệp vụ đã rollback.

Test này nên chạy trên transaction manager/database thật vì mock không xác minh được suspend/resume và commit thực tế.

### 6.2. Self-invocation và proxy

Spring thường áp dụng @Transactional thông qua proxy. Nếu một phương thức trong cùng class gọi trực tiếp phương thức khác có @Transactional, lời gọi nội bộ có thể không đi qua proxy và annotation của phương thức được gọi không được áp dụng như mong đợi.

Test context thật giúp phát hiện cấu hình proxy và transaction boundary. Thiết kế service nên làm ranh giới transaction rõ, tránh dựa vào self-invocation để mở transaction mới.

## 7. Isolation và kiểm thử đồng thời

Isolation quy định các transaction đồng thời nhìn thấy thay đổi của nhau như thế nào. Test đơn luồng không đủ để xác minh các vấn đề cạnh tranh.

### 7.1. Các anomaly cần hiểu

- Dirty read: đọc dữ liệu chưa commit từ transaction khác.
- Non-repeatable read: cùng một hàng được đọc hai lần nhưng giá trị khác vì transaction khác đã commit.
- Phantom read: truy vấn cùng điều kiện trả về tập hàng khác do transaction khác thêm hoặc xóa hàng phù hợp.
- Lost update: hai transaction cùng cập nhật dựa trên giá trị cũ và một cập nhật bị ghi đè.

Mức isolation và hành vi cụ thể khác theo database. Một số hệ quản trị dùng MVCC; một số kết hợp locking theo cách khác.

### 7.2. Kiểm thử race condition

Ví dụ hai request cùng mua đơn vị hàng cuối cùng. Cả hai đọc tồn kho bằng 1 trước khi một request trừ số lượng. Nếu không có atomic update, lock hoặc constraint phù hợp, cả hai có thể cùng thành công.

Test nên điều khiển hai transaction chạy đồng thời bằng barrier hoặc latch thay vì Thread.sleep():

~~~text
Transaction A              Transaction B
     |                          |
     v                          v
Read stock = 1             Read stock = 1
     |                          |
     +------ rendezvous --------+
     |                          |
     v                          v
Attempt reserve             Attempt reserve
     |                          |
     +------ database ----------+
                |
                v
        Exactly one succeeds
~~~

Kết quả mong đợi phụ thuộc thiết kế, nhưng nếu chỉ còn một đơn vị thì không được có hai reservation thành công.

### 7.3. Không dùng sleep để đồng bộ test

Thread.sleep() chỉ trì hoãn thread trong một khoảng ước lượng; nó không bảo đảm transaction kia đã đến đúng điểm cần kiểm tra. Dùng CountDownLatch, CyclicBarrier, Phaser hoặc hook đồng bộ rõ ràng để tạo thứ tự kiểm thử.

Test đồng thời có thể vẫn nhạy với scheduler và database. Nên đặt timeout có giới hạn, cleanup chắc chắn và tránh phụ thuộc thứ tự thread không được kiểm soát.

## 8. Kiểm thử cấu hình framework

Cấu hình framework cũng là một phần của chương trình. Một property sai kiểu, thiếu giá trị hoặc được override ngoài dự kiến có thể khiến ứng dụng chạy sai dù unit test của domain logic vẫn qua.

### 8.1. Kiểm thử property binding

Với Spring Boot, @ConfigurationProperties ánh xạ cấu hình vào object có kiểu:

~~~java
@ConfigurationProperties(prefix = "checkout")
@Validated
public record CheckoutProperties(
    @NotNull Duration timeout,
    @Min(1) int maximumItems,
    @NotNull BigDecimal minimumAmount
) {}
~~~

Ví dụ dùng record (Java 16 trở lên), Jakarta Bean Validation và Spring Boot. Các import tương ứng gồm ConfigurationProperties, Validated, NotNull, Min, Duration và BigDecimal; dự án cũng cần dependency validation và đăng ký configuration properties.

Test cần xác minh:

- Property được bind đúng field.
- Kiểu dữ liệu được chuyển đổi đúng.
- Giá trị mặc định được áp dụng khi thiếu nếu có khai báo.
- Thiếu property bắt buộc gây lỗi khởi tạo.
- Giá trị ngoài miền bị validation từ chối.
- Prefix và tên property được dùng đúng.

Ví dụ:

~~~java
@SpringBootTest(properties = {
    "checkout.timeout=2s",
    "checkout.maximum-items=20",
    "checkout.minimum-amount=100000"
})
class CheckoutPropertiesIntegrationTest {

    @Autowired
    CheckoutProperties properties;

    @Test
    void bindsTypedProperties() {
        assertThat(properties.timeout())
            .isEqualTo(Duration.ofSeconds(2));
        assertThat(properties.maximumItems()).isEqualTo(20);
        assertThat(properties.minimumAmount())
            .isEqualByComparingTo("100000");
    }
}
~~~

Ví dụ giả định đã bật configuration properties scanning hoặc đăng ký class cấu hình tương ứng.

### 8.2. Kiểm thử validation cấu hình

Không chỉ kiểm tra giá trị hợp lệ. Cần kiểm tra context không khởi động khi cấu hình sai:

- Timeout bằng 0 hoặc âm.
- Maximum items bằng 0.
- Amount âm.
- URI không đúng định dạng.
- Hai tham số mâu thuẫn, chẳng hạn min lớn hơn max.

Nếu dùng ApplicationContextRunner, có thể kiểm tra context startup/failure trong phạm vi nhỏ hơn toàn bộ ứng dụng. Với @SpringBootTest, test xác minh wiring gần với ứng dụng thực hơn nhưng tốn thời gian hơn.

### 8.3. Property source precedence

Spring Boot có nhiều nguồn cấu hình: file cấu hình, profile-specific file, environment variables, system properties, command-line arguments và test properties. Thứ tự ưu tiên quyết định giá trị cuối cùng.

Test nên xác minh những override quan trọng:

~~~java
@SpringBootTest(properties = {
    "checkout.maximum-items=15"
})
class CheckoutOverrideTest {
    @Autowired
    CheckoutProperties properties;

    @Test
    void testPropertyOverridesBaseConfiguration() {
        assertThat(properties.maximumItems()).isEqualTo(15);
    }
}
~~~

Không nên giả định thứ tự ưu tiên dựa trên trí nhớ. Dùng tài liệu của phiên bản framework và test context thực tế.

### 8.4. Profiles

Profile có thể thay đổi bean hoặc cấu hình:

~~~java
@Configuration
@Profile("test")
class TestClockConfiguration {
    @Bean
    Clock clock() {
        return Clock.fixed(
            Instant.parse("2026-01-01T00:00:00Z"),
            ZoneOffset.UTC
        );
    }
}
~~~

Test cần xác minh profile mong muốn thực sự được kích hoạt và bean phù hợp được inject. Cũng cần kiểm tra rằng cấu hình test không vô tình được nạp trong profile production.

## 9. Kiểm thử dependency injection và auto-configuration

Framework có thể tạo bean tự động dựa trên classpath, property, profile hoặc điều kiện. Integration test cần xác minh bean graph thực tế.

Các câu hỏi nên kiểm tra:

- Có đúng implementation được inject không?
- Có bean nào bị thiếu hoặc trùng?
- Qualifier và primary có chọn đúng bean?
- Transaction manager có gắn với đúng DataSource?
- Repository có được scan đúng package?
- Auto-configuration có bị điều kiện loại bỏ không?
- Profile có thay thế bean dự kiến không?

Ví dụ có hai DataSource, một cho nghiệp vụ và một cho audit. Test nên xác minh repository nghiệp vụ dùng đúng transaction manager và datasource tương ứng. Nếu cấu hình nhầm, unit test service mock repository sẽ không phát hiện.

### 9.1. Context test nhỏ và full context test

| Cách kiểm thử | Phạm vi | Khi phù hợp |
|---|---|---|
| ApplicationContextRunner | Một nhóm auto-configuration hoặc bean | Kiểm tra điều kiện và property |
| @DataJpaTest | Repository/JPA slice | Mapping, query và persistence |
| @WebMvcTest | MVC slice | Controller, binding và validation HTTP |
| @SpringBootTest | Gần toàn bộ application context | Wiring, transaction và tích hợp nhiều layer |

Slice test nhanh hơn nhưng có thể không nạp các bean production khác. Full context test xác minh nhiều wiring hơn nhưng khó xác định lỗi và chậm hơn. Chọn phạm vi theo ranh giới cần kiểm tra.

### 9.2. Kiểm tra cấu hình transaction manager

Với nhiều database hoặc nhiều transaction manager, cần kiểm tra:

- Annotation @Transactional chọn đúng manager.
- Repository và service dùng cùng tài nguyên khi cần atomicity.
- Chỉ định transactionManager hoặc qualifier đúng.
- Transaction manager không vô tình quản lý một DataSource khác.

Atomicity chỉ có trong phạm vi tài nguyên được transaction manager quản lý. Hai DataSource độc lập không tự trở thành một transaction chỉ vì cùng nằm trong một phương thức Java.

## 10. Kiểm thử schema migration

Ứng dụng thường dùng Flyway, Liquibase hoặc cơ chế migration khác để tiến hóa schema. Integration test nên chạy migration từ trạng thái schema sạch.

Kiểm tra:

- Migration chạy theo đúng thứ tự.
- Schema cuối có bảng, cột, index và constraint mong đợi.
- Dữ liệu cũ được chuyển đổi đúng.
- Migration có thể chạy trên database mục tiêu.
- Ứng dụng đọc/ghi được với schema mới.
- Rollback hoặc recovery theo chính sách triển khai nếu công cụ hỗ trợ.

Không nên chỉ dùng Hibernate ddl-auto=create để thay thế migration test nếu production dùng migration scripts. Hai cách tạo schema có thể cho kết quả khác nhau.

### 10.1. Test nâng cấp từ schema cũ

Ngoài test từ database rỗng, nên có test nâng cấp từ phiên bản schema trước. Điều này phát hiện migration giả định bảng luôn rỗng hoặc bỏ qua dữ liệu đã tồn tại.

Fixture nâng cấp cần đại diện cho dữ liệu cũ, bao gồm NULL, giá trị biên và bản ghi quan hệ.

## 11. Transaction và lời gọi bên ngoài

Một transaction database không tự bao phủ HTTP API, email, file system hoặc message broker thông thường.

Ví dụ:

~~~text
BEGIN DATABASE TRANSACTION
    Insert order
    Call payment API
    Send confirmation email
COMMIT
~~~

Nếu payment API đã chấp nhận thanh toán rồi database rollback, khoản thanh toán bên ngoài không tự biến mất. Integration test cần xác minh cách ứng dụng xử lý ranh giới này.

### 11.1. Dùng fake server hoặc container cho dịch vụ ngoài

Với HTTP API, có thể dùng mock server như WireMock hoặc một service container tương thích để kiểm tra:

- Request method, path, header và body.
- Timeout và retry.
- Mã lỗi và response không hợp lệ.
- Idempotency key.
- Hành vi khi kết nối bị ngắt.

Mock server kiểm tra giao thức và cách adapter tích hợp. Nó không chứng minh dịch vụ bên ngoài production hoạt động đúng; hợp đồng API vẫn cần được quản lý riêng.

### 11.2. Outbox và message broker

Nếu ứng dụng ghi dữ liệu và cần phát event, outbox pattern ghi business data và outbox record trong cùng database transaction:

~~~text
Database transaction
    |
    +--> Insert order
    |
    +--> Insert outbox event
    |
    +--> COMMIT
             |
             v
       Outbox publisher
             |
             v
        Message broker
~~~

Integration test nên xác minh:

- Order và outbox record cùng commit.
- Cả hai cùng rollback khi transaction thất bại.
- Publisher gửi message sau commit.
- Lỗi gửi message được retry theo chính sách.
- Message có thể bị gửi trùng và consumer xử lý idempotent.

Nếu dùng broker thật trong test, nên kiểm tra acknowledgment, serialization, routing key/topic và consumer group theo cấu hình gần production.

## 12. Dữ liệu test và cô lập giữa các test

Integration test dễ thất bại ngẫu nhiên nếu các test chia sẻ dữ liệu hoặc thứ tự chạy.

### 12.1. Tạo fixture rõ ràng

Fixture nên thể hiện điều kiện nghiệp vụ:

- Tên builder phản ánh trạng thái.
- Dữ liệu liên quan được tạo đầy đủ.
- Giá trị mặc định không che giấu field quan trọng.
- ID hoặc key được quản lý để tránh trùng.

Ví dụ paidOrderFor(customer) rõ hơn một builder có hàng chục tham số boolean.

### 12.2. Cleanup

Có thể cô lập dữ liệu bằng:

- Transaction rollback khi toàn bộ thao tác nằm trong cùng transaction test.
- Xóa dữ liệu theo foreign key order.
- Tạo schema hoặc database riêng cho test.
- Dùng container riêng.
- Dùng unique namespace cho mỗi test.

Rollback cuối test không đủ nếu test có REQUIRES_NEW, thread khác, async worker hoặc thao tác bên ngoài transaction.

### 12.3. Không phụ thuộc thứ tự test

Mỗi test phải tự chuẩn bị dữ liệu và không dựa vào test chạy trước. Test suite cần có khả năng chạy riêng lẻ, chạy song song hoặc chạy lại sau failure mà không bị dữ liệu cũ ảnh hưởng.

### 12.4. Thời gian và dữ liệu không xác định

Nếu logic phụ thuộc thời gian, inject Clock để test dùng thời điểm cố định. Nếu logic phụ thuộc random, inject generator hoặc seed có thể tái lập. Không nên chờ thời gian thật hoặc dựa vào NOW() trong database mà không kiểm soát.

## 13. Kiểm thử cấu hình an toàn

Cấu hình có thể chứa mật khẩu, token, private key hoặc URL nội bộ.

Nguyên tắc kiểm thử:

- Dùng secret giả dành riêng cho test.
- Không commit secret production vào repository.
- Không in giá trị bí mật trong assertion failure hoặc log.
- Xác minh thiếu secret bắt buộc làm ứng dụng fail fast theo hợp đồng.
- Xác minh profile test không tải secret production.
- Kiểm tra endpoint hoặc credential được inject đúng nguồn.

Test có thể xác minh rằng một bean dùng secret provider hoặc environment binding đúng, nhưng không nên yêu cầu credential production để chạy CI.

## 14. Kiểm thử framework khi nâng phiên bản

Framework có thể thay đổi cách bind property, tạo bean, xử lý transaction hoặc scan repository giữa các phiên bản.

Khi nâng phiên bản:

- Chạy integration test trên phiên bản framework mục tiêu.
- Kiểm tra property deprecation hoặc rename.
- Kiểm tra auto-configuration conditions.
- Kiểm tra transaction propagation và exception rollback.
- Kiểm tra ORM dialect và generated SQL.
- Kiểm tra migration và schema validation.
- Kiểm tra context startup với từng profile quan trọng.

Không nên chỉ dựa vào compile success. Một cấu hình hợp lệ về cú pháp có thể đổi semantics khi framework thay đổi.

## 15. Tổ chức test suite

Một cấu trúc có thể phân nhóm:

~~~text
src/test
  unit/
    domain/
    policy/
  integration/
    repository/
    transaction/
    configuration/
    messaging/
  e2e/
    checkout/
~~~

Tên thư mục và cách chạy phụ thuộc build tool. Điều quan trọng là CI có thể chọn đúng nhóm test và cung cấp dependency cần thiết.

### 15.1. Phân tầng pipeline CI

Một pipeline có thể chạy:

1. Unit test nhanh ở mỗi thay đổi.
2. Integration test với database/container.
3. Migration test.
4. Contract test với adapter ngoài.
5. End-to-end test ở môi trường tích hợp.

Test cần thiết cho độ tin cậy không nên bị bỏ qua chỉ vì chậm. Có thể chạy song song hoặc tách job, nhưng kết quả phải là điều kiện của pipeline phù hợp.

### 15.2. Lưu bằng chứng khi test thất bại

Đối với integration test, log hữu ích gồm:

- SQL hoặc query log đã được che dữ liệu nhạy cảm.
- Database/container logs.
- Application context failure report.
- Transaction status và exception chain.
- Message broker test logs.
- Profile và nguồn cấu hình đã nạp, không bao gồm secret.

Diagnostics nên đủ để tái hiện lỗi nhưng không làm lộ dữ liệu production.

## 16. Các ví dụ kiểm thử tích hợp điển hình

### 16.1. Repository và constraint

Test ghi một bản ghi có foreign key không tồn tại và xác minh database từ chối. Test này chứng minh constraint được áp dụng ở database, không chỉ trong validation Java.

### 16.2. Transaction rollback

Gọi service tạo hai bản ghi rồi cố ý gây lỗi giữa chừng. Đọc từ transaction mới và xác minh cả hai thay đổi chưa commit đều không tồn tại.

### 16.3. Configuration binding

Khởi động context với checkout.maximum-items=0 và xác minh context không khởi động do validation. Sau đó khởi động với giá trị hợp lệ và xác minh bean nhận đúng kiểu và giá trị.

### 16.4. Transaction propagation

Tạo transaction ngoài, gọi service REQUIRES_NEW, sau đó rollback transaction ngoài. Đọc lại từ transaction độc lập để xác minh phần dữ liệu thuộc transaction mới vẫn tồn tại theo hợp đồng.

### 16.5. Outbox

Gọi service tạo đơn và xác minh order cùng outbox event xuất hiện sau commit. Sau đó mô phỏng publisher lỗi và xác minh event vẫn còn để retry.

## 17. Quy trình thiết kế một integration test

1. Xác định ranh giới tích hợp cần xác minh.
2. Chọn dependency thật, container hoặc fake server phù hợp.
3. Dùng database engine tương thích production cho test SQL/transaction quan trọng.
4. Chuẩn bị fixture đủ để phân biệt kết quả đúng và sai.
5. Khởi động framework với cấu hình/profile mục tiêu.
6. Thực hiện hành động qua public application boundary.
7. Flush/commit khi cần để kiểm tra trạng thái thật.
8. Đọc lại qua transaction hoặc context độc lập.
9. Xác minh cả kết quả, constraint, side effect và trạng thái lỗi.
10. Cleanup dữ liệu và tài nguyên.
11. Chạy test riêng lẻ, song song và trong CI.
12. Giữ log đủ chẩn đoán nhưng không lộ secret.

## 18. Những lỗi thường gặp

**Dùng database khác production cho mọi test.** Test có thể bỏ sót khác biệt dialect, locking hoặc constraint.

**Chỉ kiểm tra số lượng kết quả.** Một truy vấn sai predicate vẫn có thể trả đúng số hàng trong fixture quá đơn giản.

**Đọc entity từ persistence context và nghĩ database đã ghi đúng.** Cache ORM có thể che lỗi flush hoặc mapping.

**Để test transaction rollback che lỗi service.** Transaction bao ngoài có thể rollback dù service không thực hiện rollback theo hợp đồng.

**Giả định checked exception luôn rollback trong Spring.** Mặc định rollback phổ biến tập trung vào RuntimeException và Error.

**Cho rằng thread async tham gia transaction của test.** Thread hoặc consumer khác thường có transaction riêng.

**Dùng sleep để test concurrency.** Sleep không đồng bộ chính xác các transaction.

**Không test property validation và precedence.** Cấu hình sai có thể chỉ xuất hiện khi deploy.

**Chỉ test một profile.** Bean graph và property có thể khác giữa test, staging và production.

**Dùng mock để chứng minh transaction hoặc SQL.** Mock không thực thi database transaction hay query thật.

**Không cleanup REQUIRES_NEW và async data.** Dữ liệu còn lại làm test sau thất bại ngẫu nhiên.

**Dùng secret production trong CI.** Test trở nên khó tái lập và tạo rủi ro lộ credential.

## 19. Nhìn theo lập trình khai báo

Mapping, query, transaction annotation và framework configuration đều là những khai báo về cách ứng dụng cần hoạt động. Integration test xác minh runtime kết hợp các khai báo này đúng cách:

- Repository ánh xạ đúng dữ liệu và truy vấn đúng ngữ nghĩa.
- Transaction manager commit hoặc rollback đúng ranh giới.
- Isolation và propagation phù hợp với thao tác đồng thời.
- Framework bind và validate cấu hình theo đúng nguồn.
- Dependency injection chọn đúng bean và resource.
- Side effect bên ngoài được xử lý bằng outbox, retry hoặc compensation phù hợp.

Một integration test tốt quan sát trạng thái qua ranh giới thực, chẳng hạn đọc từ transaction mới sau commit, kiểm tra constraint ở database hoặc khởi động ApplicationContext với property source thật. Nó giúp phát hiện lỗi mà unit test hoặc mock không thể chứng minh.

## 20. Kết luận

Kiểm thử tích hợp dữ liệu, giao dịch và cấu hình framework cần xác minh cách các thành phần thực sự phối hợp, thay vì chỉ xác minh từng hàm riêng lẻ. Database tương thích production giúp kiểm tra SQL, mapping, constraint và isolation; transaction test phải quan sát commit/rollback ở đúng ranh giới; configuration test phải xác minh binding, validation, profile, precedence và bean wiring.

Các bẫy quan trọng gồm database giả khác engine thật, persistence context che dữ liệu chưa flush, transaction bao ngoài che lỗi rollback, async work không tham gia transaction của test và side effect bên ngoài không được database rollback. Khi test dùng fixture rõ ràng, dependency được cô lập và trạng thái được đọc lại qua ranh giới độc lập, kết quả integration test trở thành bằng chứng đáng tin cậy rằng các khai báo của framework đang được thực thi đúng hợp đồng.
