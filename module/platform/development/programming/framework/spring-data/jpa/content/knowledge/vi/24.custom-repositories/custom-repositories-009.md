# Phối hợp JPA với JDBC cho thao tác đặc thù trong cùng giao dịch

Một repository có thể dùng JPA cho mapping, lifecycle và truy vấn entity, nhưng cần JDBC cho một câu SQL đặc thù: cập nhật có điều kiện, thao tác theo lô hoặc chức năng database mà JPQL không diễn tả thuận tiện. Hai cách truy cập có thể tham gia cùng một giao dịch local nếu được cấu hình trên cùng tài nguyên và cùng cơ chế quản lý transaction.

Điểm khó không chỉ là thêm `JdbcTemplate`. JPA giữ trạng thái trong persistence context và có thể chưa gửi SQL, trong khi JDBC thực thi trực tiếp trên database. Sau JDBC, những entity đã load cũng không tự được cập nhật theo dữ liệu mới.

Bài học thiết kế một repository fragment cập nhật tồn kho bằng cả JPA lẫn JDBC, rồi kiểm tra commit/rollback và sự nhất quán của entity. Ví dụ giả định Spring Boot 3.x, Hibernate, một datasource quan hệ và `JpaTransactionManager` phù hợp.

## 1. Khi nào cần phối hợp hai cách truy cập?

| Công việc | Khả năng nên đánh giá |
|---|---|
| CRUD và quan hệ entity thông thường | JPA/repository chuẩn |
| Query đơn giản diễn tả bằng JPQL | @Query hoặc derived query |
| Query phức tạp cần SQL đích | Native query hoặc JDBC theo nhu cầu mapping |
| Cập nhật điều kiện, cần kiểm tra số hàng ảnh hưởng | JPQL bulk update hoặc JDBC có hợp đồng rõ |
| Nhập dữ liệu rất lớn, không cần đầy đủ lifecycle entity | JDBC batch/staging/bulk load phù hợp |

Không chuyển một thao tác sang JDBC chỉ vì nó chạy chậm mà chưa đo nguyên nhân. N+1, index thiếu, transaction quá dài hoặc fetching không phù hợp không tự được giải quyết bằng việc đổi API truy cập.

Khi chọn phối hợp, ghi rõ phần nào cần entity managed và phần nào cố ý đi thẳng vào SQL.

## 2. Điều kiện để thực sự cùng một giao dịch

Với mô hình một database trong bài:

1. EntityManagerFactory và JdbcTemplate dùng cùng datasource/tài nguyên được quản lý.
2. Giao dịch được mở bằng JpaTransactionManager gắn với EntityManagerFactory đó.
3. JpaDialect của provider hỗ trợ công bố JDBC Connection từ giao dịch JPA.
4. JDBC lấy connection theo cơ chế nhận biết Spring transaction, chẳng hạn JdbcTemplate.
5. Lời gọi chạy trong cùng phạm vi transaction/thread theo mô hình imperative đang dùng.

`JpaTransactionManager` hỗ trợ direct JDBC access cùng datasource và cung cấp connection từ EntityManager qua cơ chế tích hợp phù hợp. [API JpaTransactionManager](https://docs.spring.io/spring-framework/docs/6.2.8/javadoc-api/org/springframework/orm/jpa/JpaTransactionManager.html)

Chỉ có cùng JDBC URL là chưa đủ. Hai pool/datasource độc lập, hai transaction manager riêng hoặc một connection lấy ngoài cơ chế Spring có thể tạo các transaction khác nhau.

Không tạo một JdbcTransactionManager riêng cho phần JDBC rồi cho rằng hai annotation `@Transactional` tự phối hợp thành một commit atomic với JPA. Nhiều tài nguyên giao dịch độc lập là một bài toán khác cần cơ chế điều phối phù hợp.

## 3. JdbcTemplate giữ việc lấy và trả connection đúng lớp

Trong ứng dụng Spring dùng datasource được quản lý, `JdbcTemplate` phối hợp với cơ chế resource synchronization. Nó không yêu cầu mã nghiệp vụ tự commit/rollback connection cho mỗi câu lệnh.

Ưu tiên:

```java
jdbcTemplate.update(
        "update inventory_item set available_quantity = ? where sku = ?",
        quantity,
        sku);
```

Tránh tự lấy một connection mới bằng `DriverManager`, tự đổi auto-commit hoặc tự gọi `commit()` trong một method đang tham gia Spring transaction.

Nếu phải dùng API connection mức thấp, cần `DataSourceUtils` hoặc cơ chế transaction-aware thích hợp cùng quy tắc giải phóng tài nguyên đúng. Các template Spring xử lý việc lookup này cho ứng dụng. [Synchronizing resources with transactions](https://docs.spring.io/spring/reference/7.0/data-access/transaction/tx-resource-synchronization.html)

Một transaction imperative thường gắn tài nguyên với thread hiện tại. Đẩy JDBC sang một thread mới hoặc `@Async` không tự mang theo transaction JPA của caller. Tương tự, `REQUIRES_NEW` tạo một ranh giới khác; nó không còn là thao tác chung atomic với transaction ngoài.

## 4. Hai vấn đề nhất quán cần xử lý riêng

```text
JPA thay đổi entity trong bộ nhớ
  → cần flush trước khi JDBC phụ thuộc thay đổi đó

JDBC thay đổi database
  → cần đồng bộ lại entity/cache mà JPA đang giữ
```

| Hướng | Lỗi có thể gặp | Cơ chế cần đánh giá |
|---|---|---|
| JPA → JDBC | JDBC không thấy INSERT/UPDATE còn pending | `EntityManager.flush()` tại ranh giới rõ |
| JDBC → JPA | `findById` trả entity cũ từ context | `refresh`, hoặc flush/clear rồi load theo thiết kế |
| JDBC → optimistic locking | Version không được cập nhật/kiểm tra | SQL quản lý version theo hợp đồng |
| JDBC → lifecycle/cache | Không chạy callback, cache cũ | Auditing/invalidation riêng khi cần |

Cùng connection giải quyết tính atomic của dữ liệu DB, nhưng không tự giải quyết những bản sao trong bộ nhớ.

## 5. Ví dụ nghiệp vụ và entity tồn kho

Giả sử một lần giữ chỗ tồn kho cần:

- Ghi tham chiếu yêu cầu giữ chỗ thông qua entity.
- Trừ số lượng bằng một câu SQL có điều kiện để không âm.
- Tăng version và trả lại snapshot nhất quán.
- Nếu bất kỳ bước nào thất bại, rollback toàn bộ.

Entity minh họa:

```java
package com.example.inventory;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

@Entity
@Table(name = "inventory_item")
public class InventoryItem {
    @Id
    @Column(name = "sku", nullable = false, length = 40)
    private String sku;

    @Column(name = "available_quantity", nullable = false)
    private int availableQuantity;

    @Column(name = "last_reservation_ref", length = 80)
    private String lastReservationReference;

    @Version
    @Column(name = "version", nullable = false)
    private Long version;

    protected InventoryItem() {
    }

    public InventoryItem(String sku, int initialQuantity) {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("sku is required");
        }
        if (initialQuantity < 0) {
            throw new IllegalArgumentException("initialQuantity must not be negative");
        }
        this.sku = sku;
        this.availableQuantity = initialQuantity;
    }

    public void recordReservationReference(String reference) {
        if (reference == null || reference.isBlank()) {
            throw new IllegalArgumentException("reference is required");
        }
        this.lastReservationReference = reference;
    }

    public String getSku() {
        return sku;
    }

    public int getAvailableQuantity() {
        return availableQuantity;
    }

    public String getLastReservationReference() {
        return lastReservationReference;
    }

    public Long getVersion() {
        return version;
    }
}
```

Schema minh họa:

```sql
create table inventory_item (
    sku varchar(40) primary key,
    available_quantity integer not null,
    last_reservation_ref varchar(80),
    version bigint not null,
    constraint ck_inventory_quantity_nonnegative check (available_quantity >= 0)
);
```

Check DB là lớp bảo vệ bổ sung. Tham chiếu cuối không phải sổ lịch sử hay cơ chế idempotency hoàn chỉnh; hệ thống giữ chỗ thực tế có thể cần bảng reservation, khóa duy nhất và quy tắc retry riêng.

## 6. Định nghĩa repository fragment

Kết quả trả ra:

```java
package com.example.inventory;

public record ReservationSnapshot(
        String sku,
        int availableQuantity,
        String reservationReference,
        Long version) {
}
```

Interface khả năng:

```java
package com.example.inventory;

public interface InventoryOperations {
    ReservationSnapshot reserve(String sku, int quantity, String reference);
}
```

Repository:

```java
package com.example.inventory;

import org.springframework.data.jpa.repository.JpaRepository;

public interface InventoryRepository
        extends JpaRepository<InventoryItem, String>, InventoryOperations {
}
```

Fragment giữ SQL đặc thù tồn kho ngoài một base repository generic. Các entity khác không cần nhận thêm một method reserve không có ý nghĩa với chúng.

## 7. Implementation phối hợp flush, JDBC và refresh

```java
package com.example.inventory;

import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityNotFoundException;
import jakarta.persistence.PersistenceContext;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.annotation.Transactional;

public class InventoryOperationsImpl implements InventoryOperations {
    @PersistenceContext
    private EntityManager entityManager;

    private final JdbcTemplate jdbcTemplate;

    public InventoryOperationsImpl(JdbcTemplate jdbcTemplate) {
        this.jdbcTemplate = jdbcTemplate;
    }

    @Override
    @Transactional
    public ReservationSnapshot reserve(String sku, int quantity, String reference) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }

        InventoryItem item = entityManager.find(InventoryItem.class, sku);
        if (item == null) {
            throw new EntityNotFoundException("inventory item not found");
        }

        item.recordReservationReference(reference);
        entityManager.flush();
        Long expectedVersion = item.getVersion();

        int updated = jdbcTemplate.update("""
                update inventory_item
                set available_quantity = available_quantity - ?,
                    version = version + 1
                where sku = ?
                  and available_quantity >= ?
                  and version = ?
                """,
                quantity,
                sku,
                quantity,
                expectedVersion);

        if (updated != 1) {
            throw new IllegalStateException("reservation could not be applied");
        }

        entityManager.refresh(item);
        return new ReservationSnapshot(
                item.getSku(),
                item.getAvailableQuantity(),
                item.getLastReservationReference(),
                item.getVersion());
    }
}
```

Theo quy ước fragment thông thường, implementation mang tên interface cộng hậu tố `Impl`, nằm trong phạm vi discovery phù hợp của repository. Nếu dự án đã đổi postfix hoặc đăng ký fragment bằng cách khác, dùng cấu hình tương ứng.

Ví dụ giả định một datasource, một JpaTransactionManager và JdbcTemplate được cấu hình đúng. Method có transaction ghi; nếu đã có transaction phù hợp ở service thì nó tham gia transaction đó.

Ở một dự án nhiều datasource, constructor cần nhận đúng JdbcTemplate và `@PersistenceContext` cần chỉ đúng persistence unit. Một template mặc định trỏ nhầm pool có thể làm mọi giả định trên sai.

## 8. Vì sao flush trước JDBC?

`recordReservationReference` chỉ thay đổi state trong entity. Nếu không flush, JPA có thể chưa UPDATE `last_reservation_ref` và version trước lúc câu JDBC chạy.

Trong ví dụ, flush có hai mục đích:

1. Ghi state JPA đang chờ trước thao tác SQL trực tiếp.
2. Lấy version hiện tại do provider quản lý sau bước JPA đó.

Không dựa vào một lần JDBC update/query để kỳ vọng Hibernate tự phát hiện và auto-flush theo cùng quy tắc như một JPQL query. JdbcTemplate không tự biết những entity pending trong persistence context.

Flush áp dụng cho những thay đổi cần đồng bộ trong context, không chỉ một field của item đang xét. Vì vậy phải hiểu ranh giới unit of work; đừng rải flush không có mục đích trong mọi helper.

Flush không commit. Nếu JDBC cập nhật zero hàng và method ném exception, thay đổi tham chiếu vừa flush vẫn nằm trong cùng transaction và có thể rollback cùng nó.

## 9. Vì sao refresh sau JDBC?

JDBC đã trừ số lượng và tăng version trong bảng, nhưng `item` vẫn là đối tượng managed có state trước câu SQL. Một lần `find` cùng ID trong cùng context có thể trả lại chính object đó, không tự đọc lại hàng.

`refresh(item)` yêu cầu nạp state DB vào managed instance. Nó có thể ghi đè các thay đổi chưa được đồng bộ trên entity, nên chỉ gọi sau khi đã xử lý phần thay đổi cần giữ. Jakarta Persistence mô tả rõ ngữ nghĩa ghi đè của refresh. [Refreshing an entity instance](https://jakarta.ee/specifications/persistence/3.1/jakarta-persistence-spec-3.1.html)

Các lựa chọn khác:

| Cách | Phù hợp khi | Đánh đổi |
|---|---|---|
| Refresh entity cụ thể | Số entity ít và biết rõ đối tượng bị tác động | Có thêm đọc DB, có thể overwrite state chưa lưu |
| Flush rồi clear và load lại | Bulk SQL tác động nhiều entity | Detach toàn context, phải quản lý reference và state khác |
| Tách luồng JDBC rồi mới load entity | Có thể bố trí thứ tự unit of work | Cần giữ hợp đồng service rõ ràng |
| Trả DTO từ SQL | Không cần tiếp tục dùng entity managed | Vẫn phải xử lý những entity/cache đã load trước đó nếu có |

Không gọi clear trước flush rồi kỳ vọng dữ liệu dirty vẫn được lưu. Cũng không coi refresh là thao tác hợp lệ cho một entity chưa managed hoặc đã bị detach.

## 10. Version trong SQL trực tiếp phải được thiết kế rõ

`@Version` giúp provider quản lý optimistic locking cho đường cập nhật JPA. JdbcTemplate không tự đọc annotation đó để thêm điều kiện hoặc tăng version.

Trong ví dụ SQL:

```text
WHERE version = expectedVersion
SET version = version + 1
```

Hai phần phục vụ hai mục tiêu:

- Điều kiện version bảo vệ kỳ vọng state mà thao tác đang dựa vào.
- Tăng version làm những bản sao cũ có thể bị phát hiện ở lần ghi optimistic-lock tiếp theo.

Sau đó refresh đồng bộ version mới vào entity đang giữ. Nếu bỏ bước đồng bộ, một lần flush JPA sau đó có thể dùng version cũ và phát sinh lỗi optimistic locking hoặc hành vi khác ngoài ý định.

Một số thao tác cập nhật điều kiện không cần dựa trên toàn state trước đó có thể chọn hợp đồng concurrency khác. Nhưng phải nêu rõ việc không dùng expected version có nghĩa gì; không mặc định SQL raw tự có cùng bảo vệ như `EntityManager`.

Số hàng ảnh hưởng bằng zero có thể do thiếu tồn kho, hàng không tồn tại hoặc version không khớp theo điều kiện cụ thể. Nếu API cần phân loại chi tiết, thiết kế cách phân biệt phù hợp thay vì tùy tiện coi mọi zero là một nguyên nhân duy nhất.

## 11. Chọn transaction manager và datasource đúng

Trong ứng dụng Spring Boot một datasource cùng Hibernate, auto-configuration thông thường có thể cung cấp JpaTransactionManager và JdbcTemplate phù hợp. Cần kiểm tra bean thật thay vì chỉ nhìn dependency đã cài.

Nếu cấu hình thủ công với Hibernate, thành phần transaction manager có thể được biểu diễn như sau:

```java
@Bean
JpaTransactionManager transactionManager(
        EntityManagerFactory entityManagerFactory,
        DataSource dataSource) {
    JpaTransactionManager manager = new JpaTransactionManager(entityManagerFactory);
    manager.setDataSource(dataSource);
    manager.setJpaDialect(new HibernateJpaDialect());
    return manager;
}
```

Đoạn trích cần các import tương ứng từ `jakarta.persistence`, `javax.sql`, `org.springframework.orm.jpa` và `org.springframework.orm.jpa.vendor`, cùng cấu hình EntityManagerFactory/JdbcTemplate dùng chính datasource đó. Đây là cách minh họa cấu hình thủ công cho Hibernate, không phải yêu cầu tạo thêm một bean trùng với cấu hình Boot đã có.

Với nhiều transaction manager, chỉ rõ manager của use case và datasource/template liên quan bằng qualifier/configuration phù hợp. Một annotation không chỉ rõ manager có thể chọn khác ý định nếu dự án đã thay bean mặc định.

Không tự gọi `connection.commit()` trong fragment. Commit thuộc ranh giới giao dịch bao quanh, không thuộc một câu JDBC riêng lẻ.

## 12. Rollback cần được chứng minh bằng dữ liệu

Theo cấu hình Spring thông thường, unchecked exception đi ra khỏi transactional boundary làm rollback. `DataAccessException` của JdbcTemplate là unchecked; checked exception hoặc rule đã tùy biến cần chính sách rollback tương ứng.

Những lỗi thường làm mất tính atomic mong muốn:

- Bắt exception JDBC rồi trả response thành công.
- Chạy JDBC trên một datasource/connection khác đã auto-commit.
- Gọi method transactional bằng self-invocation ngoài proxy rồi tưởng đã mở transaction.
- Chuyển một phần việc sang thread khác.
- Dùng REQUIRES_NEW cho một nhánh nhưng vẫn yêu cầu nó rollback theo transaction ngoài.

Đừng chỉ kiểm tra “đã ném exception”. Cần kiểm tra dữ liệu JPA và JDBC đều trở lại trạng thái trước giao dịch trong một lần đọc mới.

Sau lỗi DB làm transaction thất bại, không tiếp tục dùng cùng transaction như một cách retry. Thực hiện retry có giới hạn ở ranh giới phù hợp với context mới và điều kiện idempotency rõ ràng.

## 13. Kiểm thử commit/rollback ngoài transaction bao quanh của test

Ví dụ integration test sau yêu cầu test datasource/schema đã được cấu hình. Nó dùng TransactionTemplate để chủ động tạo các transaction, tránh một transaction test tự động che ranh giới cần xác minh.

```java
import java.util.UUID;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.transaction.support.TransactionTemplate;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@SpringBootTest
@Transactional(propagation = Propagation.NOT_SUPPORTED)
class MixedJpaJdbcTransactionTest {
    @Autowired
    InventoryRepository repository;

    @Autowired
    JdbcTemplate jdbcTemplate;

    @Autowired
    PlatformTransactionManager transactionManager;

    TransactionTemplate transactions;
    String sku;

    @BeforeEach
    void seedCommittedItem() {
        transactions = new TransactionTemplate(transactionManager);
        sku = "SKU-" + UUID.randomUUID();
        transactions.executeWithoutResult(status ->
                repository.save(new InventoryItem(sku, 10)));
    }

    @AfterEach
    void cleanUp() {
        if (sku != null) {
            transactions.executeWithoutResult(status ->
                    jdbcTemplate.update("delete from inventory_item where sku = ?", sku));
        }
    }

    @Test
    void commitsJpaAndJdbcChangesTogether() {
        ReservationSnapshot result = transactions.execute(status ->
                repository.reserve(sku, 4, "R-COMMIT"));

        assertThat(result).isNotNull();
        assertThat(result.availableQuantity()).isEqualTo(6);
        assertThat(result.reservationReference()).isEqualTo("R-COMMIT");

        assertThat(jdbcTemplate.queryForObject(
                "select available_quantity from inventory_item where sku = ?",
                Integer.class, sku)).isEqualTo(6);
        assertThat(jdbcTemplate.queryForObject(
                "select last_reservation_ref from inventory_item where sku = ?",
                String.class, sku)).isEqualTo("R-COMMIT");
    }

    @Test
    void rollsBackBothPathsAfterSuccessfulSql() {
        assertThatThrownBy(() -> transactions.executeWithoutResult(status -> {
            repository.reserve(sku, 4, "R-ROLLBACK");
            assertThat(jdbcTemplate.queryForObject(
                    "select available_quantity from inventory_item where sku = ?",
                    Integer.class, sku)).isEqualTo(6);
            throw new IllegalStateException("force rollback after both writes");
        }))
                .isInstanceOf(IllegalStateException.class)
                .hasMessage("force rollback after both writes");

        assertThat(jdbcTemplate.queryForObject(
                "select available_quantity from inventory_item where sku = ?",
                Integer.class, sku)).isEqualTo(10);
        assertThat(jdbcTemplate.queryForObject(
                "select last_reservation_ref from inventory_item where sku = ?",
                String.class, sku)).isNull();
    }
}
```

Test phải dùng đúng JpaTransactionManager của datasource đang xét. Nếu có nhiều manager, inject bằng qualifier thay vì để kiểu chung được chọn ngoài ý định.

Sau rollback, các JDBC query chạy ngoài transaction vừa kết thúc để kiểm tra dữ liệu đã lưu, không dựa vào object cũ. Cleanup có transaction rõ vì test này không dùng rollback tự động để dọn mọi dữ liệu đã commit.

Ngoài các assertion trên, nên đọc lại entity trong một transaction mới để đối chiếu quantity/version và kiểm tra tình huống concurrent update. Không assert cứng version bằng một con số nếu điều cần bảo vệ là sự thay đổi và đồng bộ đúng của nó.

## 14. Cache và entity callbacks không tự đi theo JDBC

JDBC trực tiếp không kích hoạt entity callbacks, entity listeners hoặc auditing của Spring Data JPA như một lần cập nhật entity bình thường.

Trong ví dụ, JPA callback có thể chạy cho lần flush tham chiếu. Phần trừ tồn kho bằng JDBC không tự tạo thêm callback tương ứng. Nếu cần audit cả việc thay đổi quantity, thiết kế audit/outbox/DB trigger hoặc cơ chế ghi nhận phù hợp một cách tường minh.

Tương tự:

- Clear chỉ xử lý first-level persistence context hiện tại.
- Cache cấp hai hoặc query cache có thể còn dữ liệu cũ.
- Những instance ứng dụng khác không được thông báo chỉ vì JdbcTemplate chạy trong transaction.

Ví dụ giả định không dựa vào cache cấp hai/query cache cho state tồn kho này. Nếu hệ thống có cache, cần chiến lược đồng bộ/invalidation đúng thời điểm commit và đúng phạm vi. Một lệnh evict tùy tiện trước commit cũng có thể để reader khác nạp lại dữ liệu cũ.

Không dùng “cùng transaction” như lý do bỏ qua cache hoặc auditing; atomic DB và nhất quán các bản sao là hai yêu cầu liên quan nhưng khác nhau.

## 15. Các biến thể thao tác đặc thù

### JDBC đọc dữ liệu vừa tạo bằng JPA

Nếu JPA vừa persist một entity, gọi flush trước khi câu JDBC phụ thuộc hàng đó. ID đã được gán chưa chứng minh INSERT đã được gửi.

### JDBC cập nhật nhiều hàng

Refresh từng entity có thể không phù hợp. Đánh giá cách thực thi bulk trước khi load các entity bị ảnh hưởng, hoặc flush/clear theo một ranh giới đã được service quản lý.

### JDBC đọc projection

Trả DTO/projection trực tiếp có thể tránh tạo nhiều entity managed. Nếu query cần nhìn các thay đổi JPA pending trong cùng giao dịch, vẫn phải xét flush.

### Stored procedure hoặc chức năng đặc thù DB

Kiểm tra procedure có tự commit, dùng transaction riêng hoặc sửa các bảng mà context đang giữ không. Không mặc định mọi callable SQL đều giữ đúng hợp đồng local transaction của ứng dụng.

### JDBC batch trong cùng transaction

Batch là cách gửi/thực thi nhiều câu lệnh, không phải commit theo từng batch. Cần giữ chính sách flush JPA, lỗi giữa batch và rollback của toàn unit of work rõ ràng.

## 16. Isolation và đồng thời vẫn thuộc hợp đồng DB

Cùng transaction không có nghĩa mọi reader khác ngay lập tức thấy các thay đổi. Visibility phụ thuộc isolation và commit của database.

Một câu `UPDATE ... WHERE available_quantity >= ?` giúp đưa điều kiện cùng thao tác giảm vào một câu SQL. Tuy nhiên, toàn use case vẫn cần xét:

- Version hoặc khóa khi có state đọc trước đó.
- Thứ tự khóa giữa nhiều SKU để giảm deadlock.
- Retry deadlock/optimistic lock có giới hạn.
- Tính idempotent khi client không biết lần giữ chỗ trước đã commit hay chưa.
- Ràng buộc dữ liệu như quantity không âm.

Không chạy thêm SELECT trước rồi coi nó loại trừ race giữa SELECT và UPDATE. Nếu cần cơ chế khóa khác, chọn theo workload và kiểm chứng với hai transaction độc lập.

## 17. Ma trận kiểm chứng cần có

| Trường hợp | Điều cần xác nhận |
|---|---|
| JPA dirty rồi JDBC đọc/cập nhật | Flush xảy ra ở ranh giới cần thiết |
| JDBC update thành công | Entity được refresh hoặc quản lý state theo chính sách |
| Thiếu tồn kho | Không giữ lại thay đổi JPA của lần giữ chỗ thất bại |
| Exception sau cả hai lần ghi | Cả dữ liệu JPA lẫn JDBC rollback |
| Commit thành công | Reader mới thấy cả hai phần thay đổi |
| Version thay đổi đồng thời | Không ghi đè state cũ ngoài hợp đồng |
| Nhiều datasource | Template/EntityManager/manager cùng tài nguyên dự kiến |
| Có cache | Reader không nhận dữ liệu cũ ngoài chính sách |
| Có auditing | SQL trực tiếp được ghi nhận theo thiết kế |
| Retry | Không giữ chỗ hai lần cho cùng một ý định nghiệp vụ |

Để xác minh thật, dùng database đích và transaction boundary thực tế. Một unit test mock cả EntityManager lẫn JdbcTemplate chỉ chứng minh thứ tự lời gọi mong muốn, không chứng minh chúng dùng chung connection hoặc rollback cùng nhau.

## 18. Các lỗi thường gặp

| Lỗi | Hậu quả | Hướng xử lý |
|---|---|---|
| Hai datasource cùng URL nên được coi là một transaction | JDBC có thể auto-commit hoặc dùng tài nguyên khác | Kiểm tra cấu hình tài nguyên và transaction-aware lookup |
| Tạo hai local manager cho hai nhánh | Commit/rollback không atomic như kỳ vọng | Dùng manager chung phù hợp với JPA+JDBC một datasource |
| Không flush trước JDBC | SQL không thấy thay đổi pending hoặc dùng version cũ | Đặt flush tại ranh giới phối hợp |
| FindById sau JDBC được coi là reload | Nhận lại entity cũ trong context | Refresh hoặc clear/load có chủ đích |
| Refresh trước khi giữ các thay đổi dirty | Mất state chưa lưu | Xác định phần cần flush trước |
| JDBC bỏ qua version | Entity cũ có thể ghi đè hoặc lỗi khó hiểu | Quản lý version/concurrency rõ trong SQL |
| Bắt lỗi rồi trả thành công | Giao dịch có thể không rollback như nghiệp vụ yêu cầu | Để lỗi đi qua boundary hoặc đánh dấu rollback theo thiết kế |
| Đẩy JDBC sang Async | Mất transaction thread-bound | Giữ cùng luồng hoặc thiết kế đơn vị công việc khác |
| Tin auditing/cache ORM tự cập nhật | Thiếu audit hoặc đọc state cũ | Thiết kế riêng cho đường SQL trực tiếp |
| Test chỉ ném exception, không đọc DB sau đó | Chưa chứng minh rollback cả hai đường | Kiểm tra committed state ở ranh giới mới |

## 19. Bài thực hành

Dùng ví dụ tồn kho trong môi trường test:

1. Xác nhận bean JpaTransactionManager, EntityManagerFactory và JdbcTemplate cùng datasource.
2. Giữ chỗ thành công và đối chiếu quantity/reference/version qua cả JPA và JDBC.
3. Bỏ refresh trong một nhánh lab để quan sát entity có thể giữ state cũ, rồi khôi phục.
4. Gây lỗi sau khi JDBC thành công, kiểm tra toàn bộ thay đổi rollback.
5. Thử số lượng vượt tồn kho, xác nhận reference JPA không bị lưu riêng.
6. Thử hai transaction cạnh tranh một SKU và ghi nhận chính sách lỗi/retry.
7. Đánh giá điều cần bổ sung nếu bật cache hoặc yêu cầu audit đầy đủ.

Không dùng việc in connection object hoặc thấy annotation transaction làm bằng chứng duy nhất. Kết quả dữ liệu và rollback ở các đường đọc mới là phần kiểm chứng quan trọng.

## 20. Tiêu chí hoàn thành

Sau bài học, cần làm được:

- Nêu đúng điều kiện để JPA/JDBC tham gia một local transaction.
- Dùng JdbcTemplate theo datasource và transaction manager phù hợp.
- Flush JPA trước SQL trực tiếp khi có phụ thuộc dữ liệu.
- Đồng bộ entity sau JDBC, hiểu khác biệt refresh với clear.
- Giữ hợp đồng version, concurrency và số hàng ảnh hưởng rõ ràng.
- Kiểm thử commit/rollback thực, không chỉ thứ tự method calls.
- Nhận diện phần JDBC không tự tham gia vào callback, auditing và cache ORM.
- Chọn fragment/service có trách nhiệm rõ để đóng gói thao tác đặc thù.

Phối hợp JPA và JDBC hữu ích khi mỗi công cụ được dùng cho phần việc phù hợp. Tính đúng đắn đến từ một transaction thống nhất cùng các ranh giới flush, đồng bộ state và kiểm chứng rollback được thiết kế rõ ràng.