# Kiểm thử fragment và bảo đảm cấu hình được áp dụng

Một lớp fragment có thể chạy đúng khi được tạo bằng `new`, nhưng repository của ứng dụng vẫn gọi sai implementation hoặc không tìm thấy fragment. Ngược lại, một context khởi động thành công chưa chứng minh truy vấn, transaction và persistence unit được chọn đúng. Kiểm thử custom repository cần có bằng chứng cho cả hành vi lẫn đường lắp ghép.

Trong Spring Data JPA, fragment là một phần của repository composition. Vì vậy, điểm vào quan trọng của integration test là repository proxy mà service thực sự sử dụng. Bài này dùng Spring Data JPA 3.5, Spring Boot 3.5, Spring Framework 6.2 và JUnit Jupiter làm mốc cho các ví dụ.

## 1. Tách ba mục tiêu kiểm thử

| Lớp kiểm thử | Điều cần chứng minh | Điều chưa chứng minh |
|---|---|---|
| Unit test fragment | Validation, chuẩn hóa input, nhánh logic độc lập. | Discovery, repository composition, transaction proxy. |
| JPA integration test qua repository | Query thật, mapping, dữ liệu trả về và fragment được ghép. | Toàn bộ profile, cấu hình triển khai và dependency ứng dụng. |
| Application configuration test | Cấu hình thật được nạp, đúng bean, persistence unit và chính sách cần thiết. | Mọi điều kiện mạng hoặc database production. |

Không cần lặp mọi ca unit ở full application context. Chọn một số integration test có dữ liệu làm lộ sai sót và một smoke test phù hợp cho các điểm cấu hình quan trọng.

Một câu hỏi hữu ích trước mỗi test là: “Nếu bỏ cấu hình fragment hoặc trỏ sang implementation sai, test này có thất bại đúng lý do không?”. Nếu test vẫn đậu vì nó tự tạo implementation, nó chưa kiểm tra wiring đó.

## 2. Hợp đồng fragment minh họa

Giả sử cần đọc những đơn đã thanh toán của một tenant, mới nhất trước, có giới hạn số hàng. Hợp đồng:

```text
Chỉ tenant được yêu cầu.
Chỉ trạng thái PAID.
Sắp xếp createdAt DESC, id DESC.
Số hàng tối đa theo maxResults, trong khoảng 1..100.
Trả DTO, không cần tải toàn bộ graph entity.
```

DTO và fragment interface:

```java
import java.math.BigDecimal;

public record OrderSummary(Long id, String orderNumber, BigDecimal totalAmount) {
}
```

```java
import java.util.List;

public interface PurchaseOrderReports {
    List<OrderSummary> listPaidSummaries(Long tenantId, int maxResults);
}
```

Repository công khai fragment:

```java
import org.springframework.data.jpa.repository.JpaRepository;

public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long>, PurchaseOrderReports {
}
```

Method `listPaidSummaries` được thiết kế là custom operation, không dựa vào một tên derived query để diễn đạt toàn bộ hợp đồng.

## 3. Implementation và cấu hình có chủ đích

Giả sử các kiểu nằm trong package `com.example.orders.persistence`. Dự án chọn hậu tố implementation `Jpa` thay vì mặc định `Impl`:

```java
package com.example.orders.persistence;

import java.util.List;

import jakarta.persistence.EntityManager;
import org.springframework.transaction.annotation.Transactional;

public class PurchaseOrderReportsJpa implements PurchaseOrderReports {

    private final EntityManager entityManager;

    public PurchaseOrderReportsJpa(EntityManager entityManager) {
        this.entityManager = entityManager;
    }

    @Override
    @Transactional(readOnly = true)
    public List<OrderSummary> listPaidSummaries(
            Long tenantId,
            int maxResults) {
        if (tenantId == null || maxResults < 1 || maxResults > 100) {
            throw new IllegalArgumentException("Invalid report request");
        }

        return entityManager.createQuery("""
                select new com.example.orders.persistence.OrderSummary(
                    o.id, o.orderNumber, o.totalAmount)
                from PurchaseOrder o
                where o.tenantId = :tenantId
                  and o.status = :status
                order by o.createdAt desc, o.id desc
                """, OrderSummary.class)
                .setParameter("tenantId", tenantId)
                .setParameter("status", OrderStatus.PAID)
                .setMaxResults(maxResults)
                .getResultList();
    }
}
```

Cấu hình production tương ứng:

```java
package com.example.orders.persistence;

import org.springframework.context.annotation.Configuration;
import org.springframework.data.jpa.repository.config.EnableJpaRepositories;

@Configuration(proxyBeanMethods = false)
@EnableJpaRepositories(
        basePackageClasses = PurchaseOrderRepository.class,
        repositoryImplementationPostfix = "Jpa")
public class OrderPersistenceConfiguration {
}
```

Cấu hình này giả định hạ tầng JPA, entity scanning và transaction manager đã được ứng dụng cung cấp. Không khai báo trùng nhiều cấu hình scan cùng nhóm repository ngoài ý định.

Spring Data tìm implementation fragment theo phạm vi và convention cấu hình. Mặc định hậu tố là `Impl`; thay `repositoryImplementationPostfix` sẽ thay tên implementation mà hạ tầng mong tìm. [Spring Data JPA 3.5: Fragment Configuration](https://docs.spring.io/spring-data/jpa/reference/3.5/repositories/custom-implementations.html#repositories.custom-implementations.configuration).

Chọn hậu tố khác không phải khuyến nghị phải tùy biến mọi dự án. Ở đây nó tạo một yêu cầu cấu hình cụ thể mà bộ test cần chứng minh đã áp dụng.

## 4. Entity tối thiểu cho ví dụ persistence

```java
package com.example.orders.persistence;

import java.math.BigDecimal;
import java.time.Instant;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "tenant_id", nullable = false)
    private Long tenantId;

    @Column(name = "order_number", nullable = false)
    private String orderNumber;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private OrderStatus status;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @Column(name = "total_amount", nullable = false, precision = 19, scale = 2)
    private BigDecimal totalAmount;

    protected PurchaseOrder() {
    }

    public PurchaseOrder(
            Long tenantId,
            String orderNumber,
            OrderStatus status,
            Instant createdAt,
            BigDecimal totalAmount) {
        this.tenantId = tenantId;
        this.orderNumber = orderNumber;
        this.status = status;
        this.createdAt = createdAt;
        this.totalAmount = totalAmount;
    }

    public Long getId() {
        return id;
    }
}
```

```java
package com.example.orders.persistence;

public enum OrderStatus {
    PENDING, PAID, CANCELLED
}
```

Entity lược bớt nghiệp vụ để tập trung vào kiểm thử fragment. Schema thật vẫn phải được quản lý theo quy trình dự án, gồm kiểu dữ liệu, constraint và index cần cho truy vấn.

## 5. Unit test: kiểm tra điều có thể cô lập

Validation input nên được kiểm tra nhanh mà không cần database:

```java
import jakarta.persistence.EntityManager;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

import static org.assertj.core.api.Assertions.assertThatIllegalArgumentException;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verifyNoInteractions;

class PurchaseOrderReportsUnitTest {

    @Test
    void rejectsMissingTenantBeforeTouchingPersistence() {
        EntityManager entityManager = mock(EntityManager.class);
        PurchaseOrderReportsJpa fragment =
                new PurchaseOrderReportsJpa(entityManager);

        assertThatIllegalArgumentException().isThrownBy(() ->
                fragment.listPaidSummaries(null, 10));

        verifyNoInteractions(entityManager);
    }

    @ParameterizedTest
    @ValueSource(ints = {-1, 0, 101})
    void rejectsInvalidLimitBeforeTouchingPersistence(int limit) {
        EntityManager entityManager = mock(EntityManager.class);
        PurchaseOrderReportsJpa fragment =
                new PurchaseOrderReportsJpa(entityManager);

        assertThatIllegalArgumentException().isThrownBy(() ->
                fragment.listPaidSummaries(10L, limit));

        verifyNoInteractions(entityManager);
    }
}
```

Nếu test đặt ở package khác, thêm import các kiểu của ví dụ. Các test này chứng minh input sai bị chặn trước khi thực hiện persistence operation.

Chúng không chứng minh annotation `@Transactional` có hiệu lực: object vừa được tạo bằng `new` không tự có proxy Spring. Chúng cũng không chứng minh repository đã tìm được class hậu tố `Jpa`.

Không mock toàn bộ chuỗi `createQuery`, `setParameter`, `setMaxResults`, `getResultList` rồi coi đó là bằng chứng JPQL chạy đúng. Một query sai tên entity hoặc sai constructor vẫn có thể vượt qua chuỗi mock được dựng sẵn.

## 6. Integration test: gọi qua repository được inject

Một slice test có thể import chính cấu hình production:

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;

import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.junit.jupiter.api.Test;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.context.annotation.Import;
import org.springframework.test.context.bean.override.mockito.MockitoSpyBean;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.verify;

@DataJpaTest
@Import(OrderPersistenceConfiguration.class)
class PurchaseOrderReportsIntegrationTest {

    @Autowired
    PurchaseOrderRepository repository;

    @PersistenceContext
    EntityManager entityManager;

    @MockitoSpyBean(name = "purchaseOrderReportsJpa")
    PurchaseOrderReportsJpa fragment;

    @Test
    void delegatesToConfiguredFragmentAndReturnsExpectedRows() {
        persist(10L, "A", OrderStatus.PAID, "2026-01-01T12:00:00Z", "100.00");
        persist(10L, "B", OrderStatus.PENDING, "2026-01-01T14:00:00Z", "200.00");
        persist(20L, "C", OrderStatus.PAID, "2026-01-01T15:00:00Z", "300.00");
        persist(10L, "D", OrderStatus.PAID, "2026-01-01T11:00:00Z", "50.00");
        persist(10L, "E", OrderStatus.PAID, "2026-01-01T10:00:00Z", "25.00");
        entityManager.flush();
        entityManager.clear();

        List<OrderSummary> rows = repository.listPaidSummaries(10L, 2);

        assertThat(rows)
                .extracting(OrderSummary::orderNumber)
                .containsExactly("A", "D");
        assertThat(rows.get(0).totalAmount())
                .isEqualByComparingTo("100.00");
        verify(fragment).listPaidSummaries(10L, 2);
    }

    private void persist(
            Long tenantId,
            String number,
            OrderStatus status,
            String createdAt,
            String totalAmount) {
        entityManager.persist(new PurchaseOrder(
                tenantId,
                number,
                status,
                Instant.parse(createdAt),
                new BigDecimal(totalAmount)));
    }
}
```

Test giả định package và primary configuration cho phép tìm entity của ví dụ, dependency test/JPA đã có và database kiểm thử được chuẩn bị. Nếu ứng dụng đã import cấu hình này theo cách khác, tránh tạo một cấu hình scan cạnh tranh chỉ để test vượt qua.

Dữ liệu đối chứng có chủ đích:

- B mới hơn nhưng chưa PAID, nên phải bị loại.
- C mới hơn nhưng tenant khác, nên phải bị loại.
- E hợp lệ nhưng nằm ngoài giới hạn hai hàng.
- A và D kiểm tra thứ tự cùng DTO mapping.

Flush/clear giúp bài kiểm tra đi qua trạng thái persistence thật thay vì chỉ xác nhận dữ liệu vừa nằm trong bộ nhớ. Đối với lỗi dialect, schema hoặc native SQL, cần database đại diện chứ không chỉ database nhúng.

## 7. Spy có vai trò gì và không nên dùng thế nào?

Trong ví dụ, spy được gắn lên bean fragment đã tồn tại. Nó giữ implementation thật và giúp xác nhận lời gọi public repository thực sự tới fragment mong muốn.

`@MockitoSpyBean` yêu cầu bean phù hợp có sẵn để wrap, khác với cơ chế mock có thể thay hoặc tạo bean. Đây là điểm hữu ích khi mục tiêu là kiểm tra discovery. Cần chọn đúng bean name hoặc qualifier nếu có nhiều implementation. [Spring Framework 6.2: MockitoSpyBean](https://docs.spring.io/spring-framework/reference/6.2/testing/annotations/integration-spring/annotation-mockitobean.html).

Không stub method đang cần kiểm tra thành một kết quả cố định. Nếu viết:

```text
Khi fragment.listPaidSummaries(...) được gọi,
luôn trả hai DTO đã chuẩn bị.
```

thì test không còn kiểm tra query implementation thật, dù `verify` vẫn đậu.

Spy là bằng chứng bổ sung cho một yêu cầu wiring cụ thể. Không cần dùng spy cho mọi fragment nếu kết quả hành vi và configuration test đã đủ. Tránh biến toàn bộ test thành danh sách kiểm tra các lời gọi nội bộ không thuộc hợp đồng.

Khi proxy transaction hoặc advice khác tham gia, kiểm tra cách công cụ spy của phiên bản framework xử lý bean được proxy. Không unwrap target rồi gọi trực tiếp nó trong integration test cần kiểm tra advice.

## 8. Dùng @DataJpaTest đúng phạm vi

`@DataJpaTest` tập trung vào JPA, không scan mọi component và cấu hình ứng dụng như một full context. Mặc định các test loại này chạy trong transaction và rollback sau mỗi method. Có thể cần import cấu hình hoặc collaborator phù hợp mà slice không tự nạp. [Spring Boot 3.5: Data JPA Tests](https://docs.spring.io/spring-boot/3.5/reference/testing/spring-boot-applications.html#testing.spring-boot-applications.autoconfigured-spring-data-jpa).

Cần phân biệt hai thao tác:

```text
Import cấu hình repository production
    -> kiểm tra cấu hình đó trong phạm vi slice

Tạo một cấu hình repository mới chỉ trong test
    -> kiểm tra cấu hình mới, chưa chứng minh production dùng nó
```

Một test tự khai báo `@Bean PurchaseOrderReportsJpa` có thể có ích khi kiểm tra bean độc lập, nhưng nếu mục tiêu là convention discovery thì nó đã đi đường tắt. Hạ tầng không còn cần tự tìm implementation theo cùng cách production mong muốn.

Tương tự, thay `repositoryImplementationPostfix="Jpa"` bằng `Impl` trong một cấu hình test và đổi tên class test cho khớp không chứng minh ứng dụng production có cấu hình đúng.

## 9. Bảo đảm cấu hình áp dụng bằng hành vi phân biệt được

Một assertion “context không lỗi” thường quá yếu nếu có nhiều đường fallback. Cần chọn một đặc điểm chỉ đúng khi cấu hình quan trọng đã được áp dụng.

| Cấu hình cần kiểm tra | Bằng chứng hành vi phù hợp |
|---|---|
| Hậu tố fragment tùy chỉnh | Gọi method custom qua repository và xác nhận implementation thật. |
| Chọn giữa nhiều fragment cùng chữ ký | Kết quả thể hiện chính sách mong muốn, có thể thêm spy chọn lọc. |
| Base repository class tùy chỉnh | Gọi một hành vi public được base class đó thay đổi và kiểm tra kết quả. |
| Giới hạn cấu hình qua property | Dùng một giá trị test khác mặc định rồi kiểm tra giới hạn có hiệu lực. |
| Chọn EntityManagerFactory | Dữ liệu sentinel chỉ có ở persistence unit mong muốn được trả về. |
| Chọn transaction manager | Kiểm tra ranh giới và rollback trên đúng tài nguyên liên quan. |
| Named bean hoặc qualifier | Không có ambiguity và lời gọi dùng đúng collaborator. |

Không chỉ assert tên lớp proxy cuối cùng. Tên runtime có thể thay đổi giữa JDK, cấu hình AOP hoặc phiên bản; hợp đồng public thường bền hơn.

Một test “giá trị bằng mặc định” cũng chưa chứng minh external configuration được bind. Nếu property bị bỏ qua mà fallback trùng kỳ vọng, test vẫn xanh. Chọn giá trị sentinel hợp lệ để làm sự khác nhau quan sát được.

## 10. Transaction mặc định của test có thể che lỗi fragment

Trong integration test phía trên, transaction test đã hoạt động trước lúc gọi fragment. Vì vậy, nó phù hợp kiểm tra query nhưng không đủ chứng minh `@Transactional(readOnly=true)` của fragment tự mở transaction khi caller không có transaction ngoài.

Ngay cả khi bỏ annotation ở implementation, query đọc vẫn có thể chạy hoặc tham gia transaction test sẵn có. Test xanh không có nghĩa metadata transaction của fragment đã được xác nhận.

Nếu mục tiêu là transaction behavior, cần một bài kiểm tra riêng không chạy dưới transaction test, ví dụ dùng:

```java
@Transactional(propagation = Propagation.NOT_SUPPORTED)
```

trên method/lớp test phù hợp. Khi đó, fixture phải được chuẩn bị và cleanup bằng những transaction có chủ đích, chẳng hạn `TransactionTemplate`, vì không còn rollback test tự động bao toàn bộ. Spring Test hỗ trợ NOT_SUPPORTED hoặc NEVER để không chạy test trong test-managed transaction. [Spring Framework: Test-managed Transactions](https://docs.spring.io/spring-framework/reference/6.2/testing/testcontext-framework/tx.html).

Bài kiểm tra transaction có thể cần:

1. Xác nhận caller không có transaction đang hoạt động.
2. Gọi qua repository proxy.
3. Quan sát trạng thái transaction ở bên trong collaborator/đường thực thi thích hợp.
4. Với operation ghi, tạo lỗi sau thay đổi và xác nhận rollback theo hợp đồng.
5. Kiểm tra dữ liệu kết quả từ một context/transaction đọc riêng.

Đừng đo read-only chỉ bằng cách thử ghi rồi mong mọi database phải từ chối. Read-only có thể là hint với những tối ưu riêng, không phải cơ chế cấm ghi phổ quát.

Khi có transaction service ngoài, các thuộc tính của transaction đang tham gia cũng ảnh hưởng hành vi. Test riêng fragment và test unit of work nghiệp vụ có mục tiêu khác nhau.

## 11. Cần thêm full application configuration test khi nào?

Slice test import đúng cấu hình production vẫn không chứng minh entry point của ứng dụng thật đã nạp cấu hình đó. Nó cũng có thể không mang cùng profile, conditional bean hoặc lựa chọn persistence unit.

Nên có một số test khởi động ứng dụng thật với `@SpringBootTest` khi:

- Có nhiều nhóm repository hoặc persistence unit.
- Cấu hình phụ thuộc profile hoặc property.
- Có custom base class, factory hoặc post-processor.
- Có nhiều implementation và qualifier quan trọng.
- Cần xác nhận cấu hình thật được component scan/import đúng.

Ví dụ khung test:

```java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.NONE)
@ActiveProfiles("repository-contract")
class RepositoryApplicationConfigurationTest {
    // Inject repository từ entry point ứng dụng thật.
    // Chuẩn bị dữ liệu trong database kiểm thử biệt lập.
    // Gọi custom operation qua repository và assert hợp đồng cần kiểm tra.
}
```

Khung trên chưa phải một test hoàn chỉnh; cần khai báo dependency, dữ liệu và cleanup tương ứng. Điểm quan trọng là không tự import một đường thay thế để bù cho việc cấu hình production chưa được nạp nếu mục tiêu chính là kiểm tra đường nạp đó.

Không kết hợp `@DataJpaTest` và `@SpringBootTest` trên cùng một lớp để cố được cả hai phạm vi. Chọn một bootstrap model phù hợp cho từng mục tiêu.

## 12. Nhiều persistence unit cần dữ liệu chứng minh đường đi

Nếu hai database đều có bảng `purchase_orders`, một fragment dùng nhầm `EntityManager` vẫn có thể chạy mà không báo lỗi. Dữ liệu test giống nhau ở cả hai bên khiến lỗi bị che.

Chuẩn bị dữ liệu sentinel khác nhau:

```text
Database orders: một đơn PAID với số ORDERS-SENTINEL
Database archive: một đơn PAID với số ARCHIVE-SENTINEL
```

Sau đó gọi operation qua repository thuộc nhóm orders và xác nhận chỉ nhận dữ liệu được quy định từ đúng nguồn.

Kiểm tra các điểm:

- Repository scan thuộc đúng base package.
- `entityManagerFactoryRef` và `transactionManagerRef` được chọn theo nhóm.
- Fragment nhận đúng EntityManager/qualifier/persistence unit.
- Transaction test hoặc fixture không vô tình che lỗi chọn nguồn.

Không chỉ assert bean có một field khác null. Một reference hợp lệ nhưng trỏ sai tài nguyên vẫn là lỗi cấu hình.

## 13. Database test và schema phải phản ánh mục tiêu

Database nhúng phù hợp cho nhiều kiểm tra JPQL đơn giản, nhưng không tự chứng minh tính đúng của native SQL, locking hoặc cú pháp database đặc thù.

Nếu dùng database container hoặc database test riêng:

- Dùng driver và phiên bản đại diện cho môi trường đích.
- Chạy migration thực khi mục tiêu là tương thích schema.
- Cấp URL và credentials test qua cơ chế cấu hình phù hợp.
- Xác nhận test framework không thay DataSource ngoài ý định.
- Tách dữ liệu test và cleanup có thể dự đoán.

Nếu chỉ để Hibernate tự tạo schema từ entity, test có thể không phát hiện migration production thiếu cột hoặc tên index sai. Ngược lại, test query behavior không nhất thiết cần assert mọi index nếu đó không phải mục tiêu của nó.

Đừng dùng database chia sẻ của lập trình viên hoặc một hệ thống production chỉ để chứng minh fragment discovery.

## 14. Những ca dữ liệu thường đáng kiểm tra

Với fragment đọc như ví dụ, nên chọn theo rủi ro:

| Ca dữ liệu | Điều nó bảo vệ |
|---|---|
| Tenant khác vẫn thỏa status | Điều kiện scope không bị bỏ sót. |
| Status khác nhưng ngày mới hơn | Filter trước giới hạn kết quả được đúng ý định. |
| Nhiều hàng hợp lệ hơn giới hạn | Giới hạn thực sự được áp dụng. |
| Hai hàng cùng createdAt | Tie-breaker theo ID có ổn định không. |
| Không có kết quả | Trả collection rỗng đúng hợp đồng. |
| Amount có scale hoặc null theo schema | Constructor/result mapping có phù hợp. |
| Fixture không đủ điều kiện | Không tạo kết quả chỉ vì query bỏ filter. |

Với fragment ghi, cần thêm kiểm tra:

- Số hàng bị ảnh hưởng và trạng thái database sau commit/rollback.
- Validation trước side effect.
- Trạng thái persistence context sau bulk operation.
- Version/optimistic locking hoặc lock khi thuộc hợp đồng.
- Idempotency hoặc điều kiện concurrency nếu use case cần.

Không kiểm tra SQL bằng nguyên văn chuỗi ở mọi test nếu provider có thể tạo alias khác mà semantics vẫn đúng. Khi mục tiêu là hiệu năng hoặc số query, có thể dùng instrumentation riêng với phạm vi và cấu hình cache đã được kiểm soát.

## 15. Các nguồn test xanh giả phổ biến

| Cách làm | Vì sao chưa đủ |
|---|---|
| `new FragmentImpl(...)` rồi query đậu | Không qua discovery hoặc repository composition. |
| Mock chính repository/fragment cần kiểm tra | Có thể chỉ đang kiểm tra dữ liệu stub. |
| Tự khai báo bean để chữa thiếu implementation | Che lỗi convention hoặc cấu hình scan. |
| Chỉ assert context khởi động | Có thể chưa gọi method hoặc metadata còn lazy. |
| Test mọi input trên cùng một tập dữ liệu đồng nhất | Không có đối chứng phát hiện thiếu filter. |
| Luôn chạy dưới transaction test | Che thiếu transaction hoặc sai ranh giới của fragment. |
| Đọc lại cùng entity vừa sửa | Có thể chỉ nhìn trạng thái persistence context, chưa kiểm tra SQL/mapping. |
| H2 đậu nên kết luận native SQL production đúng | Dialect và schema có thể khác. |
| Assert một property trùng giá trị mặc định | Không biết external configuration có được áp dụng không. |
| Test tạo cấu hình khác production | Chỉ chứng minh cấu hình test hoạt động. |

Một test không cần cố tình phá hệ thống ở mọi lần chạy. Nhưng khi thiết kế, nên tự kiểm tra bằng suy luận xem những lỗi cấu hình quan trọng có thực sự bị bộ test phân biệt được hay không.

## 16. Chẩn đoán khi fragment test thất bại

```text
Context chưa khởi động
    -> scan, entity mapping, query parsing, hạ tầng JPA, fragment discovery

Context có nhưng custom method không tới đúng implementation
    -> composition, tên/postfix, bean name, chữ ký, qualifier

Đúng implementation nhưng kết quả sai
    -> JPQL/Criteria/SQL, dữ liệu, parameter, limit, sort, DTO mapping

Kết quả đậu nhưng transaction sai
    -> ambient transaction, proxy, metadata, transaction manager

Slice đậu nhưng application test lỗi
    -> profile, conditional configuration, imports, nhiều persistence unit
```

Giữ stack trace nguyên nhân gốc và request/input test đủ rõ. Một lỗi “No property ... found” ở custom method có thể cho thấy method bị coi là derived query vì fragment không được ghép, không nhất thiết entity cần thêm một property theo tên lỗi.

Nếu spy báo không có bean để wrap, kiểm tra bean tồn tại theo discovery thật trước khi đổi sang mock tạo mới. Đổi công cụ để context chạy được có thể xóa mất khả năng kiểm tra điều đang sai.

## 17. Tự kiểm tra cách hiểu

**Unit test gọi trực tiếp fragment có đủ chứng minh postfix được cấu hình đúng không?**

Không. Nó bỏ qua hạ tầng tìm implementation và ghép repository. Cần gọi repository proxy trong context phù hợp.

**Vì sao integration test nên có dữ liệu tenant khác nhưng cùng trạng thái?**

Để phát hiện filter phạm vi bị bỏ sót. Dữ liệu chỉ có một tenant không phân biệt được nhiều lỗi query.

**Spy implementation có thay thế việc kiểm tra kết quả database không?**

Không. Verify cho biết đường gọi, nhưng query vẫn có thể sai. Cần assertion hành vi bên cạnh yêu cầu wiring.

**Vì sao @DataJpaTest có thể che việc fragment thiếu @Transactional?**

Vì test thường đã có transaction ngoài. Method có thể chạy trong transaction đó mà không chứng minh metadata của chính fragment tạo ranh giới đúng.

**Import cấu hình repository thật vào slice có chứng minh main application nạp cấu hình đó không?**

Chưa. Slice đã chủ động import; cần full configuration test nếu đường nạp production là rủi ro cần bảo vệ.

**Với hai database cùng schema, chỉ cần query không lỗi là đã đúng persistence unit chưa?**

Chưa. Dùng dữ liệu sentinel khác nhau và kiểm tra hành vi trên nguồn được chỉ định.

**Khi nào một test giá trị cấu hình là mạnh hơn?**

Khi nó chọn giá trị khác fallback và kiểm tra tác động observable, thay vì chỉ xác nhận một field tồn tại hoặc luôn bằng mặc định.

Kiểm thử fragment tốt giữ một đường bằng chứng từ repository public tới implementation, query và tài nguyên đúng. Khi tách logic, composition và cấu hình ứng dụng thành những mục tiêu rõ ràng, bộ test sẽ phát hiện lỗi thật thay vì chỉ xác nhận một implementation được tạo thủ công có thể chạy.