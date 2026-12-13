# Vì sao mock repository không kiểm chứng mapping JPA hoặc câu truy vấn

## 1. Một unit test xanh không có nghĩa là repository đã truy vấn đúng

Trong ứng dụng Spring Boot dùng Spring Data JPA, service thường nhận repository qua constructor:

```java
public final class PurchaseOrderService {
    private final PurchaseOrderRepository repository;

    public PurchaseOrderService(PurchaseOrderRepository repository) {
        this.repository = repository;
    }

    // Các phương thức nghiệp vụ sử dụng repository.
}
```

Để cô lập phụ thuộc, unit test có thể dùng Mockito:

```java
@Mock
PurchaseOrderRepository repository;

when(repository.findByOrderNumber("PO-100"))
        .thenReturn(Optional.of(expectedOrder));
```

Khi SUT gọi `findByOrderNumber("PO-100")`, Mockito trả chính object mà test đã chuẩn bị. **Không có Spring Data JPA thực sự phân tích tên phương thức, không có Hibernate ánh xạ entity và không có SQL được chạy chỉ vì lời gọi trên mock này.**

Vì vậy, unit test có thể xanh ngay cả khi:

- `@Column(name = "...")` trỏ tới tên cột không tồn tại trong database thật.
- Một `@Query` có JPQL sai thuộc tính hoặc native SQL dùng cú pháp không tương thích.
- Tên phương thức derived query không tương ứng với thuộc tính entity.
- Quan hệ `@JoinColumn`, khóa ngoại, enum mapping hoặc quy tắc cascade chưa đúng.
- Schema production và entity đang lệch nhau.
- Truy vấn trả dữ liệu theo thứ tự, tiêu chí lọc hoặc kiểu cột khác kỳ vọng.

**Nguyên tắc trung tâm:** Mock repository kiểm tra cách **service sử dụng hợp đồng repository**, không phải cách **repository thực hiện hợp đồng bằng JPA và database**.

Bài thuộc chương **Kết hợp Spring**, trong module thực hành test double/Mockito. Mục tiêu là chọn đúng tầng kiểm thử: unit test nhanh cho nghiệp vụ, persistence integration test để xác nhận mapping và query, rồi thêm kiểm thử với hệ quản trị database giống production khi cần.

## 2. Hai đường thực thi hoàn toàn khác nhau

### 2.1. Khi dependency là Mockito mock

```mermaid
flowchart TD
    A["JUnit: tạo @Mock PurchaseOrderRepository"] --> B["when(...).thenReturn(order)"]
    B --> C["Service thật gọi repository.findByOrderNumber"]
    C --> D["Mockito trả object đã stub"]
    D --> E["Assert kết quả của service"]
```

Không cần:

- Spring `ApplicationContext`.
- `EntityManager` hoặc persistence context.
- Hibernate mapping, generated SQL hay `@Query`.
- JDBC connection, transaction hoặc bảng dữ liệu.

Test double có thể được coi là một **stub** khi cấp dữ liệu cho SUT và là một **mock** khi ta dùng `verify(...)` kiểm tra lời gọi. Dù dùng vai trò nào, nó vẫn không phải implementation Spring Data JPA thật.

### 2.2. Khi dependency là Spring Data JPA repository thật

```mermaid
flowchart TD
    A["@DataJpaTest mở Spring test context"] --> B["Spring Data tạo repository thật"]
    B --> C["Repository xử lý derived query hoặc @Query"]
    C --> D["JPA/Hibernate dùng entity metadata"]
    D --> E["JDBC gửi SQL đến database test"]
    E --> F["Database thực thi và trả rows"]
    F --> G["JPA chuyển rows thành entity"]
    G --> H["JUnit assert kết quả và lỗi mapping/query"]
```

Đường thứ hai mới thực sự đi qua **JPA provider, SQL và database**. Vì thế nó có khả năng phát hiện lỗi mà Mockito không thể tự phát hiện. Tuy nhiên, nó vẫn chỉ kiểm chứng **database và schema mà test đang dùng**; một test chạy H2 chưa đủ kết luận PostgreSQL production sẽ hoạt động giống hệt.

## 3. Bảng ranh giới năng lực kiểm thử

| Điều muốn kiểm tra | Mockito mock repository | `@DataJpaTest` với DB test | Test với schema/DB tương đương production |
| --- | --- | --- | --- |
| Service xử lý `Optional.empty()` đúng | **Có** | Có thể, nhưng chậm hơn và không cần thiết | Có thể, nhưng không tối ưu |
| Service tạo response DTO đúng từ entity đã trả | **Có** | Có thể | Có thể |
| Service gọi đúng phương thức repository và ID | **Có**, dùng `verify` | Quan sát qua output/spy khi thực sự cần | Có thể |
| Spring Data phân tích tên phương thức derived query | **Không** | **Có** | **Có** |
| JPQL của `@Query` hợp lệ khi repository thật được tạo/chạy | **Không** | **Có**, khi context/query chạy phù hợp | **Có** |
| Hibernate ánh xạ entity ↔ cột và kiểu dữ liệu | **Không** | **Có**, đối với schema DB test | **Có**, trên schema mục tiêu |
| Unique/FK/not-null thực sự được DB áp dụng | **Không** | **Có**, nếu schema test chứa ràng buộc và flush/commit thích hợp | **Có**, nếu dùng schema tương ứng |
| Native SQL/dialect đặc thù PostgreSQL | **Không** | **Không bảo đảm** nếu DB test là H2 | **Có**, khi chạy PostgreSQL tương ứng |
| Flyway/Liquibase migration tương thích production | **Không** | Chỉ nếu chạy đúng migration/schema tương ứng | Nên kiểm tra với đúng migration + DB mục tiêu |
| Transaction commit, isolation, lock/concurrency thật | **Không** | Tùy cấu hình transaction/DB; rollback test có thể che vấn đề | Cần test tích hợp chuyên biệt |

Một sai lầm phổ biến là coi `verify(repository).save(entity)` như bằng chứng đã **ghi thành công vào bảng**. Mockito chỉ chứng minh **mock nhận lời gọi `save`**, hoàn toàn không chứng minh Hibernate đã sinh SQL `INSERT`, DB chấp nhận constraint hay transaction commit.

## 4. Ví dụ tự chứa: Entity, Repository và Service

Các ví dụ Java bên dưới dùng Java 17, Spring Boot **3.5.x**, Spring Data JPA, Jakarta Persistence, Mockito 5 và JUnit Jupiter. Phần cuối sẽ giải thích thay đổi package `@DataJpaTest` trong Spring Boot 4.x.

Giả sử nghiệp vụ cần:

1. Tìm đơn bằng `orderNumber`.
2. Chỉ trả thông tin đơn khi trạng thái là `PAID`.
3. Truy vấn danh sách đơn đã thanh toán có tiền hàng từ ngưỡng chỉ định, sắp giảm dần theo số tiền.

Entity được lưu trong bảng `purchase_orders` gồm các cột `order_number`, `buyer_email`, `status` và `amount_vnd`.

### 4.1. Enum trạng thái

File `src/main/java/com/example/orders/OrderStatus.java`:

```java
package com.example.orders;

public enum OrderStatus {
    PENDING,
    PAID
}
```

### 4.2. Entity JPA có mapping thật

File `src/main/java/com/example/orders/PurchaseOrder.java`:

```java
package com.example.orders;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

import java.util.Objects;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "order_number", nullable = false,
            unique = true, length = 30)
    private String orderNumber;

    @Column(name = "buyer_email", nullable = false, length = 255)
    private String buyerEmail;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", nullable = false, length = 20)
    private OrderStatus status;

    @Column(name = "amount_vnd", nullable = false)
    private long amountVnd;

    protected PurchaseOrder() {
        // JPA cần no-arg constructor có visibility hợp lệ.
    }

    public PurchaseOrder(String orderNumber, String buyerEmail,
                         OrderStatus status, long amountVnd) {
        this.orderNumber = Objects.requireNonNull(orderNumber);
        this.buyerEmail = Objects.requireNonNull(buyerEmail);
        this.status = Objects.requireNonNull(status);
        if (orderNumber.isBlank() || buyerEmail.isBlank()
                || amountVnd <= 0) {
            throw new IllegalArgumentException("Invalid order");
        }
        this.amountVnd = amountVnd;
    }

    public Long getId() {
        return id;
    }

    public String getOrderNumber() {
        return orderNumber;
    }

    public String getBuyerEmail() {
        return buyerEmail;
    }

    public OrderStatus getStatus() {
        return status;
    }

    public long getAmountVnd() {
        return amountVnd;
    }
}
```

Ý nghĩa của annotation trong ví dụ:

- `@Table(name = "purchase_orders")` khai báo tên bảng vật lý.
- `@Column(name = "buyer_email")` khai báo tên cột khác tên field Java `buyerEmail`.
- `@Enumerated(EnumType.STRING)` yêu cầu lưu chuỗi `PAID`/`PENDING` thay vì số thứ tự enum.
- `@GeneratedValue(strategy = IDENTITY)` yêu cầu một cơ chế sinh khóa tương thích DB.
- `@Column(nullable = false, unique = true)` mô tả ràng buộc phục vụ tạo schema/metadata; mức bảo đảm thực tế phụ thuộc **schema hiện hữu** và cách triển khai/migration.

Nếu chỉ tạo `new PurchaseOrder(...)` trong unit test, không annotation nào ở trên tự động mở DB hay phát sinh SQL.

### 4.3. Repository Spring Data JPA

File `src/main/java/com/example/orders/PurchaseOrderRepository.java`:

```java
package com.example.orders;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import java.util.List;
import java.util.Optional;

public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    // Spring Data phân tích tên method để sinh truy vấn thật.
    Optional<PurchaseOrder> findByOrderNumber(String orderNumber);

    // Đây là JPQL: dùng tên entity/field Java, KHÔNG dùng tên bảng/cột.
    @Query("""
           select o from PurchaseOrder o
           where o.status = :status
             and o.amountVnd >= :minimumVnd
           order by o.amountVnd desc
           """)
    List<PurchaseOrder> findLargeByStatus(
            @Param("status") OrderStatus status,
            @Param("minimumVnd") long minimumVnd);
}
```

Trong JPQL `o.amountVnd` là **thuộc tính của entity**, không phải cột `amount_vnd`. Spring Data JPA và Hibernate chuyển JPQL sang SQL theo mapping. Mockito mock của interface này **không** phân tích `findByOrderNumber`, `@Query` hay `@Param`.

### 4.4. Service chỉ xử lý nghiệp vụ

Đặt `PaidOrderView.java` và `PurchaseOrderService.java` cùng package:

```java
// PaidOrderView.java
package com.example.orders;

public record PaidOrderView(
        String orderNumber,
        String buyerEmail,
        long amountVnd) {}
```

```java
// PurchaseOrderService.java
package com.example.orders;

import java.util.Objects;
import java.util.Optional;

public final class PurchaseOrderService {
    private final PurchaseOrderRepository repository;

    public PurchaseOrderService(PurchaseOrderRepository repository) {
        this.repository = Objects.requireNonNull(repository);
    }

    public Optional<PaidOrderView> findPaid(String orderNumber) {
        if (orderNumber == null || orderNumber.isBlank()) {
            throw new IllegalArgumentException("orderNumber is required");
        }

        return repository.findByOrderNumber(orderNumber)
                .filter(order -> order.getStatus() == OrderStatus.PAID)
                .map(order -> new PaidOrderView(
                        order.getOrderNumber(),
                        order.getBuyerEmail(),
                        order.getAmountVnd()));
    }
}
```

Đây là ranh giới thích hợp cho Mockito unit test: xác minh service từ chối input sai, lọc đơn chưa thanh toán và tạo DTO đúng. Phần đọc/ghi database thuộc trách nhiệm repository thực.

## 5. Unit test Mockito: kiểm tra service, không kiểm tra JPA

File `src/test/java/com/example/orders/PurchaseOrderServiceTest.java`:

```java
package com.example.orders;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import java.util.Optional;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class PurchaseOrderServiceTest {
    @Mock PurchaseOrderRepository repository;

    private PurchaseOrderService service;

    @BeforeEach
    void setUp() {
        service = new PurchaseOrderService(repository);
    }

    @Test
    void mapsPaidOrderReturnedByRepositoryToView() {
        PurchaseOrder order = new PurchaseOrder(
                "PO-100", "lan@example.test", OrderStatus.PAID, 120_000L);

        when(repository.findByOrderNumber("PO-100"))
                .thenReturn(Optional.of(order));

        Optional<PaidOrderView> actual = service.findPaid("PO-100");

        assertEquals(new PaidOrderView(
                "PO-100", "lan@example.test", 120_000L),
                actual.orElseThrow());
        verify(repository).findByOrderNumber("PO-100");
    }

    @Test
    void hidesPendingOrderEvenWhenRepositoryReturnsOne() {
        when(repository.findByOrderNumber("PO-200"))
                .thenReturn(Optional.of(new PurchaseOrder(
                        "PO-200", "minh@example.test",
                        OrderStatus.PENDING, 200_000L)));

        assertTrue(service.findPaid("PO-200").isEmpty());
    }

    @Test
    void returnsEmptyWhenRepositoryFindsNothing() {
        when(repository.findByOrderNumber("PO-404"))
                .thenReturn(Optional.empty());

        assertTrue(service.findPaid("PO-404").isEmpty());
    }

    @Test
    void rejectsBlankNumberBeforeCallingRepository() {
        assertThrows(IllegalArgumentException.class,
                () -> service.findPaid(" "));
        verifyNoInteractions(repository);
    }
}
```

Các test này chứng minh:

- Service truyền đúng mã đơn vào dependency.
- Service xử lý `Optional` và trạng thái `PENDING/PAID`.
- Service tạo `PaidOrderView` đúng dữ liệu được cung cấp.
- Với mã đơn rỗng, service không truy cập collaborator.

Các test này **không chứng minh**:

- Có bảng `purchase_orders` trong database.
- `buyer_email` thực sự là tên cột tồn tại.
- `findByOrderNumber` có thể được Spring Data phân tích thành query hợp lệ.
- JPQL `findLargeByStatus` chạy trên một database.
- Hibernate có thể persist hoặc hydrate `PurchaseOrder`.

Lệnh `verify(repository).findByOrderNumber("PO-100")` chỉ xác minh lời gọi trên **mock**. Nó không phải bằng chứng SQL `SELECT` đã thực thi.

## 6. Thử làm hỏng mapping hoặc query: vì sao mock vẫn xanh?

Để kiểm tra ranh giới, tưởng tượng một lập trình viên vô tình sửa entity thành:

```java
@Column(name = "buyer_email_typo", nullable = false)
private String buyerEmail;
```

hoặc sửa JPQL:

```java
@Query("""
       select o from PurchaseOrder o
       where o.unknownProperty = :status
       """)
List<PurchaseOrder> broken(@Param("status") OrderStatus status);
```

**Hai đoạn trên là ví dụ lỗi cố ý, không được ghép vào mã production ở mục 4.**

Unit test của `PurchaseOrderService` vẫn có thể xanh, vì object trong mock được tạo bằng Java constructor, không thông qua JPA, và query string chưa từng được Hibernate phân tích/thực thi trong các lời gọi ấy.

Ngay cả nếu test kiểm tra:

```java
verify(repository).findByOrderNumber("PO-100");
```

thì `verify` cũng không biết mapping đúng hay sai; nó chỉ nhận ra đã có invocation trên một mock có cùng phương thức và đối số.

**Nuance:** Một ứng dụng Spring thật có thể phát hiện một số JPQL sai ngay khi khởi tạo repository bean, không nhất thiết phải đợi tới lần truy vấn đầu. Nhưng nếu bài test hoàn toàn dùng `@Mock`/`MockitoExtension` và không tạo context JPA thì cơ chế kiểm tra lúc khởi động đó không tham gia test.

## 7. Thay mock bằng `@DataJpaTest` để kiểm tra repository thật

`@DataJpaTest` là một **Spring Boot test slice** dành cho tầng JPA. Với Spring Boot 3.5.x, import:

```java
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
```

Nó thường chỉ cấu hình các thành phần cần cho entity/JPA repository thay vì khởi động toàn bộ ứng dụng. Khi có database nhúng thích hợp trong test classpath, Boot có thể dùng DB đó cho slice test; mặc định các test này có transaction và rollback sau mỗi lượt.

Để thực hiện được ví dụ cần có Spring Boot application config ở package gốc phù hợp (chẳng hạn `com.example` với `@SpringBootApplication`) hoặc cấu hình slice rõ ràng, dependencies Spring Data JPA và test, cùng một database test khả dụng.

### 7.1. Test đầy đủ cho mapping và derived query

File `src/test/java/com/example/orders/PurchaseOrderRepositoryJpaTest.java`:

```java
package com.example.orders;

import jakarta.persistence.EntityManager;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;

import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

@DataJpaTest
class PurchaseOrderRepositoryJpaTest {
    @Autowired PurchaseOrderRepository repository;
    @Autowired EntityManager entityManager;

    @Test
    void persistsAndReloadsMappedColumnsThroughDerivedQuery() {
        entityManager.persist(new PurchaseOrder(
                "PO-100", "lan@example.test",
                OrderStatus.PAID, 120_000L));

        // Đẩy INSERT vào DB và bỏ entity đang được quản lý khỏi cache cấp 1.
        entityManager.flush();
        entityManager.clear();

        PurchaseOrder actual =
                repository.findByOrderNumber("PO-100").orElseThrow();

        assertEquals("PO-100", actual.getOrderNumber());
        assertEquals("lan@example.test", actual.getBuyerEmail());
        assertEquals(OrderStatus.PAID, actual.getStatus());
        assertEquals(120_000L, actual.getAmountVnd());
    }

    @Test
    void executesJpqlWithCorrectFilterAndOrdering() {
        entityManager.persist(new PurchaseOrder(
                "PO-100", "a@example.test", OrderStatus.PAID, 120_000L));
        entityManager.persist(new PurchaseOrder(
                "PO-200", "b@example.test", OrderStatus.PENDING, 300_000L));
        entityManager.persist(new PurchaseOrder(
                "PO-300", "c@example.test", OrderStatus.PAID, 250_000L));
        entityManager.persist(new PurchaseOrder(
                "PO-400", "d@example.test", OrderStatus.PAID, 80_000L));

        entityManager.flush();
        entityManager.clear();

        List<PurchaseOrder> actual = repository.findLargeByStatus(
                OrderStatus.PAID, 100_000L);

        assertEquals(List.of("PO-300", "PO-100"),
                actual.stream().map(PurchaseOrder::getOrderNumber).toList());
    }

    @Test
    void returnsEmptyWhenDatabaseHasNoMatchingOrder() {
        assertTrue(repository.findByOrderNumber("PO-404").isEmpty());
    }
}
```

Các test này khác unit test Mockito ở chỗ **`repository` là bean Spring Data JPA thật**. Không có `@Mock`, `@MockitoBean` hoặc `when(...)` cho repository; dữ liệu được **persist thật vào DB test**, rồi các phương thức repository chạy thông qua Hibernate và JDBC.

### 7.2. Tại sao `flush()` và `clear()` quan trọng?

- `entityManager.persist(...)` đăng ký object mới trong persistence context; tùy chiến lược ID/JPA provider, SQL có thể chạy ngay hoặc được trì hoãn.
- `flush()` đồng bộ các thay đổi đang chờ với DB test, nhờ đó nhiều lỗi ràng buộc, SQL ghi và mapping xuất hiện ngay trong test.
- `clear()` xóa các entity được quản lý khỏi **persistence context cấp 1**, tránh test vô tình quan sát cùng một instance đã persist mà chưa buộc đọc lại theo luồng mong muốn.
- `repository.findByOrderNumber(...)` và `findLargeByStatus(...)` sau đó thực thi đường query thực trên database.

`flush()` **không đồng nghĩa `commit()`**. `@DataJpaTest` thường rollback transaction vào cuối lượt, nên kiểm chứng ghi/đọc trong transaction không tự chứng minh hành vi ở ranh giới commit, lock, isolation hoặc giao tiếp giữa nhiều transaction.

### 7.3. Những lỗi slice test có thể phát hiện

Nếu JPQL nhắc tới `o.unknownProperty`, tạo repository thật hoặc thực thi truy vấn có thể thất bại vì Hibernate không nhận diện thuộc tính. Nếu database schema test thiếu cột `buyer_email`, bước insert hoặc select có thể thất bại. Nếu `@Enumerated` không phù hợp với dữ liệu/schema, việc round-trip enum có thể sai hoặc ném lỗi.

Đặc biệt, `@DataJpaTest` tạo điều kiện để kiểm tra **lọc và sắp xếp bằng SQL thực**, thay vì tự dựng sẵn `List.of(expectedOrder)` trong mock. Nếu query vô tình dùng `<` thay cho `>=`, test dữ liệu ở đúng ngưỡng có thể phát hiện sai lệch.

Tuy vậy, nếu Hibernate tự tạo schema thử nghiệm từ chính annotation đang sai, schema test có thể chứa **cùng tên cột sai** và test vẫn pass. Vì thế khi mục tiêu là kiểm tra tương thích **schema production hiện hữu**, cần chạy đúng migration/schema mục tiêu thay vì chỉ dựa vào DDL sinh tự động từ entity.

## 8. Một test chạy H2 không bảo đảm chạy giống PostgreSQL

Với database nhúng như H2, `@DataJpaTest` có thể kiểm tra nhiều hành vi JPA phổ biến rất nhanh. Nhưng các hệ quản trị có khác biệt về:

- Kiểu cột: UUID, JSON/JSONB, array, enum native, timestamp/time zone.
- Hàm SQL, toán tử, cú pháp native query, `LIMIT/OFFSET` và dialect.
- Collation, so sánh không phân biệt hoa/thường, sắp xếp `NULL`.
- Độ nghiêm ngặt của constraint, index, unique với `NULL`.
- Locking, isolation, deadlock, transaction và kế hoạch thực thi.
- Sequence/identity generation và cách migration tạo schema.

| Mục tiêu | Database test nên chọn |
| --- | --- |
| Kiểm tra mapping/query JPA cơ bản, chạy nhanh | `@DataJpaTest` với DB nhúng phù hợp |
| Kiểm tra native SQL, PostgreSQL-specific functions, JSONB | PostgreSQL test qua Testcontainers hoặc DB disposable tương đương |
| Kiểm tra schema production từ Flyway/Liquibase | Chạy migration thật trên DB mục tiêu của test |
| Kiểm tra transaction isolation/locking hoặc index | Integration test riêng trên engine gần production |

**Ví dụ minh họa cấu hình Testcontainers (Spring Boot 3.x):**

```java
package com.example.orders;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.jdbc.AutoConfigureTestDatabase;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.junit.jupiter.api.Assertions.assertTrue;

@Testcontainers
@DataJpaTest
@AutoConfigureTestDatabase(
        replace = AutoConfigureTestDatabase.Replace.NONE)
class PurchaseOrderRepositoryPostgresTest {
    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired PurchaseOrderRepository repository;

    @Test
    void queriesRealPostgresSchema() {
        assertTrue(repository.findByOrderNumber("PO-NOT-EXIST").isEmpty());
    }
}
```

Đoạn này là **một cấu hình integration test gợi ý**, không tự thay thế hai test ghi/đọc ở mục 7: cần Docker khả dụng, driver PostgreSQL, các dependency Testcontainers/Spring Boot Testcontainers, schema/migration thích hợp và quyền chạy container. Đặc biệt, test chỉ query một ID không tồn tại là smoke test rất yếu; hãy chuyển các test persist–flush–clear–query và dữ liệu biên ở mục 7 sang PostgreSQL để có bằng chứng thực tế hơn.

Đối với production dùng migration, cần bảo đảm cấu hình test **thực sự chạy migration** và không để Hibernate tự tạo một schema thay thế hoàn toàn. Có thể dùng schema validation thay vì âm thầm tạo lại mọi bảng tùy theo chính sách dự án.

## 9. `@Mock`, `@MockitoBean` và `@DataJpaTest` không giống nhau

Trong test Spring, cách đưa mock vào phụ thuộc thường gây nhầm lẫn:

| Kỹ thuật | Object nhận được | Có repository JPA thật không? |
| --- | --- | --- |
| `@Mock PurchaseOrderRepository` + `MockitoExtension` | Mockito mock độc lập, không cần Spring context | **Không** |
| `@MockitoBean PurchaseOrderRepository` trong test Spring | Mockito mock được đăng ký/thay thế bean trong ApplicationContext | **Không**, đối với bean đã thay thế |
| `@Autowired PurchaseOrderRepository` trong `@DataJpaTest` | Spring Data repository thực kết nối JPA + DB test | **Có** |

Ví dụ trong một test load Spring context:

```java
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@MockitoBean
PurchaseOrderRepository repository;
```

Annotation này có ích khi muốn chạy service/controller trong Spring context nhưng thay repository bằng test double. **Nó không phải phép màu để kiểm chứng query hoặc mapping repository.** Dù context có thể khởi tạo các thành phần JPA khác và phát hiện một số lỗi cấu hình, bản thân phương thức của repository bị mock **không được chạy**.

**Lưu ý phiên bản:** Spring Boot 3.4 đã deprecate `@MockBean` của Boot để chuyển sang `@MockitoBean` thuộc Spring Framework; Spring Boot 4 loại bỏ API `@MockBean` cũ. Vì vậy, các ví dụ Spring mới nên dùng `org.springframework.test.context.bean.override.mockito.MockitoBean` nếu phiên bản hỗ trợ. Không nhầm `@MockitoBean` với `org.mockito.Mock`: một annotation thay bean trong context, annotation kia chỉ tạo mock cho test.

Tương tự, `@WebMvcTest` có thể sử dụng mock service/repository để kiểm tra controller, status code và JSON, nhưng điều đó không chứng minh JPA repository có query đúng. Một `@SpringBootTest` dùng repository mock cũng không kiểm tra thực thi query của bean đã bị thay thế.

## 10. Lưu ý thay đổi package trong Spring Boot 4

Code ở mục 7 và 8 chủ ý nhắm tới **Spring Boot 3.5.x**:

```java
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.boot.test.autoconfigure.jdbc.AutoConfigureTestDatabase;
```

Với **Spring Boot 4.x**, Spring Boot tổ chức lại module và package của các test slice. `@DataJpaTest` được đặt tại:

```java
import org.springframework.boot.data.jpa.test.autoconfigure.DataJpaTest;
```

Trong Spring Boot 4, cần bổ sung test module tương ứng (ví dụ `spring-boot-data-jpa-test` theo tài liệu Boot 4) và kiểm tra package các annotation/tiện ích test khác theo phiên bản đang dùng. Đừng chỉ đổi import rồi giả định mọi dependency của Boot 3 vẫn giữ nguyên.

**Thông điệp về ranh giới test không thay đổi theo phiên bản:** Mockito stub bypass JPA; một test repository thật phải kích hoạt Spring Data JPA/Hibernate với database thích hợp.

## 11. Những sai lầm phổ biến

| Biểu hiện | Nhận định sai | Cách sửa |
| --- | --- | --- |
| `when(repo.findById(...))` pass | “Query `findById` đã chạy đúng” | Đó chỉ là stub; thêm persistence test nếu cần |
| `verify(repo).save(order)` pass | “Đơn đã được INSERT và COMMIT” | Kiểm tra qua repository thật/DB, flush/commit khi phù hợp |
| SUT trả đúng DTO từ object giả | “Mapping `@Column` đúng” | Persist, clear, query và assert các field thật |
| Dùng `@MockitoBean` trong `@SpringBootTest` | “Full Spring context nghĩa là repository thật” | Mock đã thay bean; chạy `@DataJpaTest` không mock repo |
| Test H2 xanh | “Native SQL PostgreSQL chắc chắn đúng” | Dùng PostgreSQL Testcontainers nếu query phụ thuộc dialect |
| Test Hibernate auto-DDL xanh | “Schema migration production tương thích” | Chạy migration/schema thật và kiểm tra validation |
| Assert `repository.save(entity)` trả entity | “Database đã lưu thành công” | Mock `save` có thể trả object giả; chạy integration test |
| Test chỉ kiểm tra query trên DB rỗng | “Filter/order/query đã đúng” | Seed dữ liệu đối chứng gồm cả match/non-match, điều kiện biên |
| Đọc entity ngay sau `persist` mà không `clear` | “Đã kiểm tra hydrate từ DB” | Dùng `flush()`, `clear()` và truy vấn thật |
| Dùng `verifyNoMoreInteractions(repo)` trong mọi unit test | “Test càng nghiêm càng tốt” | Chỉ verify tương tác thuộc hợp đồng để tránh test dễ vỡ |

## 12. Một chiến lược kiểm thử nhiều tầng, không kiểm thử trùng lặp

Một feature Spring Data JPA điển hình có thể chia như sau:

1. **Unit test service với Mockito:** Trả entity hoặc `Optional.empty()` có chủ đích; assert xử lý nghiệp vụ, validation, mapping DTO và side effect quan trọng. Nhanh, không mở context.
2. **Repository integration test với `@DataJpaTest`:** Persist dữ liệu, flush/clear và gọi repository thật; kiểm tra named/derived query, JPQL, mapping cột, enum, điều kiện biên, thứ tự kết quả.
3. **Persistence test với DB/schema gần production:** Dùng PostgreSQL/MySQL/Testcontainers và migration thật khi cần kiểm tra dialect, native SQL, ràng buộc, khóa và transaction.
4. **End-to-end hoặc API integration test:** Chỉ dành cho hành trình cần bảo đảm nhiều tầng phối hợp; không thay thế những unit/repository test tập trung ở trên.

Ví dụ với yêu cầu **“trả đơn PAID theo mã đơn”**:

| Test | Dữ liệu kiểm thử | Phát hiện lỗi nào |
| --- | --- | --- |
| Unit service: repo trả `PENDING` | Mock trả entity PENDING | Service không được trả paid view |
| Unit service: mã đơn blank | Không stub, verify không tương tác | Validation và cách cô lập dependency |
| JPA derived query | DB có `PO-100` và `PO-200` | Repository trả đúng row theo `orderNumber` |
| JPA JPQL lọc/sort | PAID/PENDING, dưới/trên ngưỡng | Query lọc và sắp xếp đúng |
| DB production-like + migration | Schema/driver thật | Mapping, kiểu cột, SQL/constraint phù hợp môi trường mục tiêu |

Không cần viết 10.000 unit test mock repository để thay thế một integration test query có dữ liệu đối chứng tốt. Ngược lại, không cần khởi động PostgreSQL cho mọi nhánh validation thuần logic của service. **Đặt assertion vào tầng thực sự sở hữu trách nhiệm đó** là cách kết hợp tốc độ với độ tin cậy.

## 13. Bài tập thực hành

1. **Mock xanh giả:** Tạo unit test `findPaid("PO-100")`, stub `repository.findByOrderNumber(...)` trả đơn `PAID`. Đổi `@Column(name = "buyer_email")` thành `buyer_email_typo`. Vì sao unit test có thể vẫn pass?
2. **Query sai:** Sửa JPQL `o.amountVnd` thành `o.unknownProperty`. Phân biệt kết quả mong đợi của unit test mock và test dùng repository Spring Data JPA thật.
3. **Round-trip mapping:** Viết `@DataJpaTest` persist một đơn, `flush()`, `clear()` rồi `findByOrderNumber(...)`. Assert `buyerEmail`, `status` và `amountVnd`, giải thích vì sao không chỉ so sánh cùng object reference.
4. **Query có dữ liệu đối chứng:** Seed bốn đơn: hai đơn PAID trên ngưỡng, một PENDING trên ngưỡng, một PAID dưới ngưỡng. Dùng `findLargeByStatus(PAID, 100_000L)` để kiểm tra filter và sort.
5. **Sai lệch schema:** Cho Hibernate tự tạo schema với tên cột `buyer_email_typo` và quan sát test slice có thể vẫn xanh. Đề xuất cách dùng migration + DB test để phát hiện mismatch với bảng production.
6. **Chọn test double:** So sánh `@Mock`, `@MockitoBean` và `@Autowired` repository thật. Dùng mỗi loại trong tình huống nào?
7. **Chênh lệch DB:** Tìm một native query sử dụng hàm đặc thù PostgreSQL. Giải thích vì sao H2 không đủ bằng chứng, và thiết kế một Testcontainers test chạy trên PostgreSQL.
8. **Tránh oververification:** Trong unit test service, xóa những `verifyNoMoreInteractions(...)` không phản ánh hợp đồng. Giữ các assertion đầu ra và tương tác thực sự quan trọng.

### Checklist trước khi kết thúc

- [ ] Tôi biết Mockito mock repository không sinh SQL và không thực thi Hibernate mapping.
- [ ] Tôi phân biệt `@Mock`/`@MockitoBean` với repository được inject thật vào `@DataJpaTest`.
- [ ] Tôi biết kiểm tra query thật bằng dữ liệu lưu trong DB test, không chỉ `thenReturn(...)`.
- [ ] Tôi hiểu ý nghĩa của `flush()`, `clear()` và transaction rollback trong test JPA.
- [ ] Tôi không nhầm JPQL property Java với tên cột SQL vật lý.
- [ ] Tôi biết H2 và schema do Hibernate sinh không thay thế hoàn toàn database/migration production.
- [ ] Tôi có test cho điều kiện biên, lọc và sắp xếp thay vì chỉ test dữ liệu rỗng.
- [ ] Tôi dùng unit test để kiểm tra service và persistence test để kiểm tra repository.
- [ ] Tôi kiểm chứng tương tác vừa đủ, tránh khóa test vào chi tiết refactor không quan trọng.

## 14. Tài liệu tham khảo chính thức

- [Spring Data JPA — JPA Query Methods](https://docs.spring.io/spring-data/jpa/reference/jpa/query-methods.html): derived query, `@Query`, JPQL, tên tham số.
- [Spring Boot 3.5 — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/3.5/reference/testing/spring-boot-applications.html): `@DataJpaTest`, database nhúng, rollback và `TestEntityManager`.
- [Spring Boot 4 — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/4.0/reference/testing/spring-boot-applications.html): package/module mới cho JPA test slice.
- [Spring Framework — @MockitoBean / @MockitoSpyBean](https://docs.spring.io/spring-framework/reference/testing/annotations/integration-spring/annotation-mockitobean.html): bean override trong test context.
- [Spring Boot 3.4 — @MockBean API (deprecated)](https://docs.spring.io/spring-boot/3.4/api/java/org/springframework/boot/test/mock/mockito/MockBean.html): lý do chuyển sang `@MockitoBean`.

**Ghi nhớ:** `when(repository.find...()).thenReturn(...)` chỉ dạy **Mockito trả dữ liệu nào** cho service; nó không chạy repository thật và không kiểm tra mapping JPA, JPQL hay SQL. Dùng **unit test Mockito** để kiểm tra quyết định nghiệp vụ của service, **`@DataJpaTest`** để kiểm tra repository qua Hibernate và database test, và **database/schema gần production** khi cần bảo đảm tính tương thích thực tế. Kết hợp đúng các tầng giúp test đáng tin mà không phải kiểm chứng quá mức những chi tiết dễ thay đổi khi refactor.
