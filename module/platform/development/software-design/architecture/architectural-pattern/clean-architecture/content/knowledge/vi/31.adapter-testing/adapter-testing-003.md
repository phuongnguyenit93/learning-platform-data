# Kiểm thử persistence adapter với cơ sở dữ liệu phù hợp môi trường thực tế

Persistence adapter chuyển đổi giữa mô hình domain và cách lưu trữ cụ thể. Kiểm thử adapter cần xác nhận dữ liệu được ánh xạ đúng, truy vấn trả về đúng kết quả và các ràng buộc của database được thực thi như môi trường triển khai. Với Clean Architecture, test gọi repository port ở phía ứng dụng, để domain và use case không phải phụ thuộc JPA, SQL hay framework lưu trữ.

## 1. Chọn database kiểm thử sát với production

Ưu tiên chạy cùng hệ quản trị và phiên bản database với môi trường thực tế. PostgreSQL có hành vi khác H2 về kiểu dữ liệu, collation, JSON, sequence, khóa, transaction và cú pháp SQL. Một test chạy xanh trên H2 không bảo đảm truy vấn hoặc migration sẽ chạy đúng trên PostgreSQL.

Testcontainers có thể khởi chạy database dùng trong test và hủy container sau đó. Hãy pin phiên bản image tương ứng với production, nạp schema bằng cùng migration Flyway hoặc Liquibase, và cấu hình timezone, encoding, extension hoặc collation nếu ứng dụng phụ thuộc vào chúng.

| Cách kiểm thử | Phù hợp để xác minh | Giới hạn |
| --- | --- | --- |
| Unit test mapper | Chuyển đổi object domain và persistence | Không kiểm tra SQL hoặc database |
| Database thật qua Testcontainers | Mapping ORM, truy vấn, constraint, migration và transaction | Tốn thời gian khởi động container |
| H2 hoặc database giả lập | Một số kiểm tra nhanh, độc lập với SQL cụ thể | Có thể khác hành vi production |

## 2. Giữ persistence model bên trong adapter

Ví dụ một repository lưu khách hàng. Domain chỉ biết `CustomerRepository` và các kiểu domain; adapter dùng Spring Data JPA để làm việc với bảng `customers`.

```java
import java.util.Optional;
import java.util.UUID;

// Mô hình domain
record Email(String value) {}
record Customer(UUID id, Email email, String displayName) {}

interface CustomerRepository {
    Optional<Customer> findByEmail(Email email);
    void save(Customer customer);
}
```

Persistence entity và repository cụ thể thuộc adapter:

```java
import jakarta.persistence.*;
import java.util.UUID;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.stereotype.Repository;

@Entity
@Table(name = "customers")
class CustomerRow {
    @Id
    private UUID id;

    @Column(nullable = false, unique = true)
    private String email;

    @Column(name = "display_name", nullable = false)
    private String displayName;

    protected CustomerRow() {}

    CustomerRow(UUID id, String email, String displayName) {
        this.id = id;
        this.email = email;
        this.displayName = displayName;
    }

    UUID getId() { return id; }
    String getEmail() { return email; }
    String getDisplayName() { return displayName; }
}

interface CustomerJpaStore extends JpaRepository<CustomerRow, UUID> {
    Optional<CustomerRow> findByEmail(String email);
}

@Repository
class JpaCustomerRepository implements CustomerRepository {
    private final CustomerJpaStore store;

    JpaCustomerRepository(CustomerJpaStore store) {
        this.store = store;
    }

    @Override
    public Optional<Customer> findByEmail(Email email) {
        return store.findByEmail(email.value())
            .map(row -> new Customer(
                row.getId(), new Email(row.getEmail()), row.getDisplayName()
            ));
    }

    @Override
    public void save(Customer customer) {
        store.save(new CustomerRow(
            customer.id(), customer.email().value(), customer.displayName()
        ));
    }
}
```

Adapter chịu trách nhiệm ánh xạ hai chiều. Không trả `CustomerRow` ra khỏi adapter hoặc để use case nhận `JpaRepository`; như vậy chi tiết persistence sẽ lan qua boundary và làm việc thay database khó hơn.

## 3. Khởi chạy database thật trong integration test

Ví dụ sau dùng JUnit 5, Spring Boot Data JPA Test và Testcontainers PostgreSQL. Cấu hình datasource lấy trực tiếp từ container:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.Optional;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.jdbc.AutoConfigureTestDatabase;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.context.annotation.Import;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@DataJpaTest
@AutoConfigureTestDatabase(replace = AutoConfigureTestDatabase.Replace.NONE)
@Testcontainers
@Import(JpaCustomerRepository.class)
class JpaCustomerRepositoryIT {
    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired CustomerRepository customers;
    @Autowired CustomerJpaStore store;
    @Autowired org.springframework.boot.test.autoconfigure.orm.jpa.TestEntityManager entityManager;

    @Test
    void saves_and_reloads_domain_data() {
        var customer = new Customer(
            java.util.UUID.randomUUID(), new Email("an@example.com"), "An"
        );

        customers.save(customer);
        entityManager.flush();
        entityManager.clear();

        assertEquals(
            Optional.of(customer), customers.findByEmail(new Email("an@example.com"))
        );
    }

    @Test
    void returns_empty_when_email_does_not_exist() {
        assertTrue(customers.findByEmail(new Email("missing@example.com")).isEmpty());
    }

    @Test
    void database_enforces_unique_email_constraint() {
        customers.save(new Customer(
            java.util.UUID.randomUUID(), new Email("same@example.com"), "An"
        ));

        assertThrows(
            org.springframework.dao.DataIntegrityViolationException.class,
            () -> store.saveAndFlush(new CustomerRow(
                java.util.UUID.randomUUID(), "same@example.com", "Binh"
            ))
        );
    }
}
```

Ví dụ giả định migration tạo bảng `customers` và unique constraint cho email. Trong dự án thật, bật migration giống production cho test; tránh chỉ dựa vào Hibernate tự tạo schema nếu migration mới là hợp đồng triển khai.

## 4. Kiểm tra những hành vi persistence quan trọng

Một test round-trip nên ghi dữ liệu, flush, clear persistence context rồi đọc lại. `flush()` buộc ORM gửi lệnh xuống database; `clear()` tránh lấy lại object còn nằm trong bộ nhớ thay vì đọc dữ liệu đã lưu. Với mỗi adapter, cân nhắc các nhóm kiểm tra sau:

- **Mapping:** UUID, enum, tiền tệ, ngày giờ, quan hệ và giá trị null được lưu rồi đọc lại chính xác.
- **Truy vấn:** bộ lọc, phân trang, sắp xếp, join và điều kiện tìm kiếm trả đúng tập kết quả.
- **Ràng buộc:** unique, not-null, foreign key và check constraint từ chối dữ liệu không hợp lệ.
- **Transaction:** rollback không để lại dữ liệu dở dang; thao tác nhiều bản ghi giữ tính nguyên tử.
- **Đồng thời:** optimistic/pessimistic locking hoặc version field hoạt động như thiết kế.
- **Migration:** schema mới được nâng cấp từ phiên bản trước và tương thích với adapter hiện tại.

Đừng chỉ kiểm tra số lần gọi `save()` hoặc `findByEmail()`. Một mock có thể xác nhận use case gọi đúng port, nhưng không phát hiện lỗi tên cột, mapping sai, truy vấn SQL không tương thích hoặc constraint thiếu trong database.

## 5. Cô lập dữ liệu và giữ test lặp lại được

Mỗi test cần dữ liệu độc lập. Có thể dùng transaction rollback sau từng test khi framework hỗ trợ; với test kiểm tra commit, isolation hoặc nhiều kết nối, hãy tự tạo và dọn dữ liệu theo khóa riêng. Không phụ thuộc vào thứ tự chạy test hoặc dữ liệu còn sót từ lần chạy trước.

Tránh chia sẻ một database dùng chung cho nhiều test chạy song song nếu dữ liệu không được namespace hoặc cô lập. Dùng tên schema/container riêng hoặc khóa định danh duy nhất. Khi test thất bại, ghi lại log SQL và thông tin container đủ để điều tra, nhưng không đưa bí mật kết nối hoặc dữ liệu cá nhân thật vào log CI.

## 6. Checklist review persistence adapter

- Test dùng đúng hệ quản trị và phiên bản tương thích production.
- Migration thực tế được áp dụng để tạo schema kiểm thử.
- Test gọi repository port và xác nhận dữ liệu sau khi flush/clear.
- Có kiểm tra truy vấn, mapping, constraint và lỗi persistence quan trọng.
- Transaction rollback và hành vi đồng thời được kiểm tra khi adapter phụ trách chúng.
- Dữ liệu test được cô lập, dọn dẹp và không phụ thuộc thứ tự thực thi.

Persistence adapter được kiểm chứng khi nó chuyển đổi đúng mô hình domain và thực thi đúng hợp đồng lưu trữ trên database thực tế. Testcontainers giúp tái tạo hành vi của hệ quản trị gần với production, trong khi ranh giới repository giữ các chính sách nghiệp vụ độc lập với công nghệ persistence.
