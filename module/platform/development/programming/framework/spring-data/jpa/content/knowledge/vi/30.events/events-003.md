# Phương thức Repository có tham gia công bố sự kiện và các ngoại lệ

Trong Spring Data JPA, việc gắn `@DomainEvents` hoặc kế thừa `AbstractAggregateRoot` mới chỉ là một nửa cơ chế công bố sự kiện miền. Nửa còn lại phụ thuộc hoàn toàn vào việc ứng dụng có gọi đúng phương thức trên Spring Data repository proxy hay không. Nếu thao tác ghi hoặc xóa rơi vào các trường hợp ngoại lệ, sự kiện sẽ âm thầm nằm lại trong bộ nhớ của aggregate và không bao giờ được phát hành tới bất kỳ listener nào.

Hiểu rõ danh sách phương thức được hỗ trợ cùng các ngoại lệ giúp tránh mất sự kiện khi xóa theo ID, khi dùng JPA dirty checking mà quên gọi `save(...)`, hoặc khi thực thi câu lệnh bulk update/delete.

## 1. Vì sao việc công bố phụ thuộc vào phương thức Repository?

Spring Data triển khai cơ chế công bố domain event thông qua `EventPublishingRepositoryProxyPostProcessor` (thuộc Spring Data Commons). Khi khởi tạo repository bean, hạ tầng tạo một lớp bọc proxy xung quanh cài đặt thực tế (như `SimpleJpaRepository`).

Khi ứng dụng gọi một phương thức thuộc tập quy ước được proxy theo dõi, luồng xử lý diễn ra theo trình tự:

1. Cho phép phương thức repository thực thi thao tác lưu hoặc xóa đối tượng aggregate được truyền vào.
2. Đọc các sự kiện từ phương thức gắn `@DomainEvents` trên từng aggregate root ở tham số truyền vào.
3. Phát từng sự kiện thông qua `ApplicationEventPublisher` của Spring.
4. Gọi phương thức gắn `@AfterDomainEventPublication` trên aggregate để dọn danh sách sự kiện.

Do cơ chế này bám vào **Spring Data repository proxy** và **tham số là aggregate instance**, bất kỳ thao tác nào bỏ qua lớp proxy ngoài cùng hoặc không truyền aggregate root làm đối số đều không kích hoạt bước thu thập và phát sự kiện.

## 2. Các phương thức Repository tham gia công bố sự kiện

Theo tài liệu chuẩn của Spring Data JPA 3.x, proxy hỗ trợ thu thập và công bố `@DomainEvents` với các phương thức thao tác trên aggregate root hoặc tập hợp aggregate root:

| Phương thức Repository | Kiểu tham số | Có công bố `@DomainEvents`? | Ghi chú thực thi |
| --- | --- | --- | --- |
| `save(entity)` | Một aggregate root | Có | Phát các sự kiện đã đăng ký trên `entity`. |
| `saveAll(entities)` | `Iterable` các aggregate | Có | Duyệt qua từng aggregate trong `entities` để phát sự kiện. |
| `saveAndFlush(entity)` | Một aggregate root | Có | Thuộc nhóm `save*` nhận một aggregate; flush ngay sau lưu và phát sự kiện qua proxy. |
| `saveAllAndFlush(entities)` | `Iterable` các aggregate | Có | Thuộc nhóm `save*` nhận tập hợp aggregate; flush và phát sự kiện. |
| `delete(entity)` | Một aggregate root | Có | Phát sự kiện đăng ký trên `entity` trước/khi hoàn tất thao tác xóa qua proxy. |
| `deleteAll(entities)` | `Iterable` các aggregate | Có | Duyệt qua từng phần tử trong `entities` để thu thập và phát sự kiện. |
| `deleteAllInBatch(entities)` | `Iterable` các aggregate | Có | Xóa batch ở tầng SQL nhưng proxy vẫn đọc được danh sách `entities` được truyền vào để phát sự kiện. |
| `deleteInBatch(entities)` | `Iterable` các aggregate | Có | Đã deprecated từ Spring Data JPA 2.5+, nên chuyển sang `deleteAllInBatch(entities)`. |

Điểm chung của tất cả phương thức trên là lời gọi đi trực tiếp qua repository interface proxy và truyền vào thể hiện aggregate đang giữ danh sách sự kiện trong bộ nhớ.

## 3. Các ngoại lệ không tự động công bố sự kiện

Nhiều lỗi trong dự án thực tế xuất phát từ giả định rằng "cứ thay đổi hoặc xóa bản ghi qua JPA/Spring Data thì domain event tự phát". Dưới đây là những ngoại lệ quan trọng nhất.

### 3.1. Xóa theo khóa chính: `deleteById`, `deleteAllById`, `deleteAllByIdInBatch`

Các phương thức xóa chỉ nhận ID như `deleteById(id)`, `deleteAllById(ids)` và `deleteAllByIdInBatch(ids)` **không kích hoạt** `@DomainEvents`.

Lý do có hai lớp:

- Chữ ký phương thức chỉ nhận ID (hoặc tập ID), hoàn toàn không có aggregate instance nào để proxy đọc `@DomainEvents`.
- Ngay cả khi bên trong `SimpleJpaRepository.deleteById(id)` có gọi `findById(id)` rồi gọi nội bộ `delete(entity)`, lời gọi nội bộ (`this.delete(entity)`) diễn ra trực tiếp trên target bean chứ **không quay lại lớp proxy** của Spring Data. Do đó interceptor công bố sự kiện không được gọi.

Cách làm đúng khi xóa một aggregate cần phát sự kiện:

```java
@Transactional
public void cancelOrder(Long orderId, String reason) {
    PurchaseOrder order = orders.findById(orderId)
            .orElseThrow(() -> new IllegalArgumentException("Order not found: " + orderId));

    order.cancel(reason); // Đăng ký sự kiện OrderCancelled trên aggregate
    orders.delete(order); // Truyền aggregate instance qua proxy để phát sự kiện
}
```

### 3.2. Xóa không tham số: `deleteAll()` và `deleteAllInBatch()`

`deleteAll()` (không đối số) và `deleteAllInBatch()` (không đối số) không nhận bất kỳ aggregate root nào làm tham số. Tương tự `deleteById`, lời gọi nội bộ trong `SimpleJpaRepository` (nếu có) không đi ngược ra repository proxy, nên không có `@DomainEvents` nào được phát ra.

### 3.3. Dirty checking trên managed entity mà không gọi `save(...)`

Trong JPA, khi entity đã ở trạng thái *managed* bên trong một `@Transactional`, chỉ cần gọi setter hoặc phương thức nghiệp vụ làm thay đổi field thì Hibernate sẽ tự động `UPDATE` xuống database khi flush/commit (cơ chế *dirty checking*).

Tuy nhiên, **Spring Data không can thiệp vào Hibernate dirty checking**. Nếu ứng dụng chỉ làm như sau:

```java
@Transactional
public void confirmWithoutSave(Long orderId) {
    PurchaseOrder order = orders.findById(orderId).orElseThrow();
    order.confirm(); // Gọi registerEvent(new OrderConfirmed(...))
    // Không gọi orders.save(order)!
}
```

Kết quả:

- Database vẫn được `UPDATE` trạng thái mới khi transaction flush.
- Phương thức `orders.save(...)` không bao giờ được gọi, nên proxy không thu thập `@DomainEvents`.
- Sự kiện `OrderConfirmed` nằm lại trong bộ nhớ của object `order` và biến mất khi persistence context kết thúc.

**Quy tắc bắt buộc:** mỗi khi phương thức nghiệp vụ của aggregate đăng ký domain event, service phải gọi `repository.save(aggregate)` một cách tường minh, kể cả khi entity đang ở trạng thái managed.

### 3.4. Truy vấn `@Modifying` (JPQL / Native SQL) và Derived Delete Query

Các phương thức sửa đổi hàng loạt như:

```java
@Modifying
@Query("update PurchaseOrder o set o.status = :status where o.createdAt < :cutoff")
int expireOldOrders(@Param("status") OrderStatus status, @Param("cutoff") Instant cutoff);
```

hoặc phương thức xóa theo quy ước tên như `long deleteByStatus(OrderStatus status)` đều thực thi trực tiếp truy vấn xuống database hoặc xóa thông qua implementation nội bộ của query method mà không nhận aggregate instance chứa `@DomainEvents`.

Nếu một tác vụ bulk bắt buộc phải phát thông báo nghiệp vụ (ví dụ báo cáo các đơn hàng đã hết hạn), ứng dụng cần:

- Hoặc đọc danh sách aggregate theo từng batch nhỏ, gọi phương thức domain và `saveAll(batch)` / `deleteAll(batch)`,
- Hoặc chủ động tạo event DTO và công bố qua `ApplicationEventPublisher` / ghi trực tiếp vào bảng `outbox_event` trong cùng transaction.

### 3.5. Dùng trực tiếp `EntityManager`, JDBC hoặc Custom Fragment Method

Các thao tác dưới đây hoàn toàn bỏ qua `EventPublishingRepositoryProxyPostProcessor`:

- Gọi `entityManager.persist(entity)`, `entityManager.merge(entity)`, `entityManager.remove(entity)`.
- Dùng `JdbcTemplate`, `JdbcClient` hoặc `NamedParameterJdbcTemplate`.
- Viết phương thức trong custom repository fragment (ví dụ `CustomOrderRepositoryImpl.archiveOrder(PurchaseOrder)`). Nếu đặt tên không khớp quy ước `save*`/`delete*` trên repository interface hoặc thực thi bằng `EntityManager` bên trong fragment, proxy sẽ không thu thập `@DomainEvents`, trừ khi chính custom implementation inject `ApplicationEventPublisher` hoặc gọi lại Spring Data CRUD method qua repository proxy.

## 4. Lưu ý tinh tế khi dùng `save(entity)` với detached entity và sinh khóa

### 4.1. Dùng instance nào sau khi `save(entity)`?

Khi lưu một *detached* entity bằng `SimpleJpaRepository.save(entity)`, JPA thực hiện `entityManager.merge(entity)` và trả về **một thể hiện managed khác** (`saved`), trong khi `EventPublishingRepositoryProxyPostProcessor` đọc `@DomainEvents` và gọi `@AfterDomainEventPublication` trên **đối số truyền vào** (`entity`).

Vì vậy:

- Luôn sử dụng biến trả về `PurchaseOrder saved = orders.save(order)` cho các bước xử lý tiếp theo trong cùng transaction.
- Nếu tiếp tục thay đổi nghiệp vụ trên đối tượng vừa lưu, hãy thao tác trên `saved` và gọi `orders.save(saved)` lần nữa; tránh tiếp tục gọi method nghiệp vụ trên instance `order` cũ đã detached.

### 4.2. Giá trị `@Id` khi tạo sự kiện trước khi gọi `save(entity)`

Với entity mới dùng `@GeneratedValue(strategy = GenerationType.IDENTITY)`, trường `id` vẫn còn `null` cho tới khi Hibernate thực thi lệnh `INSERT` trong lúc `save(...)`.

Nếu tạo `new OrderPlaced(this.id)` ngay trong constructor hoặc method domain trước lúc `save(...)`:

- Tại thời điểm gọi `orders.save(order)`, proxy thực thi `SimpleJpaRepository.save(order)` trước rồi mới đọc `@DomainEvents`.
- Tuy nhiên, nếu `this.id` đã bị chụp vào một event record tại thời điểm `id == null` (trước khi `persist` gán giá trị vào field `id`), payload của event vẫn mang `orderId = null`!

Giải pháp an toàn:

- Hoặc cấp phát ID phía ứng dụng (`UUID` gán ngay trong constructor của aggregate),
- Hoặc dùng `GenerationType.SEQUENCE` để Hibernate cấp ID trước khi insert, hoặc tạo event payload lấy ID sau khi entity đã có ID hợp lệ.

## 5. Ví dụ hoàn chỉnh và kiểm thử đối chiếu

### 5.1. Aggregate root và Repository

```java
package com.example.orders;

import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import org.springframework.data.domain.AbstractAggregateRoot;

@Entity
public class PurchaseOrder extends AbstractAggregateRoot<PurchaseOrder> {

    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    @Enumerated(EnumType.STRING)
    private OrderStatus status = OrderStatus.DRAFT;

    protected PurchaseOrder() {
    }

    public Long getId() {
        return id;
    }

    public OrderStatus getStatus() {
        return status;
    }

    public void confirm() {
        if (this.status != OrderStatus.DRAFT) {
            throw new IllegalStateException("Only draft orders can be confirmed");
        }
        this.status = OrderStatus.CONFIRMED;
        registerEvent(new OrderConfirmedEvent(this.id));
    }

    public void cancel() {
        if (this.status == OrderStatus.CANCELLED) {
            return;
        }
        this.status = OrderStatus.CANCELLED;
        registerEvent(new OrderCancelledEvent(this.id));
    }
}
```

```java
package com.example.orders;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface PurchaseOrderRepository extends JpaRepository<PurchaseOrder, Long> {

    @Modifying
    @Query("update PurchaseOrder o set o.status = :status where o.id = :id")
    int updateStatusDirectly(@Param("id") Long id, @Param("status") OrderStatus status);
}
```

```java
package com.example.orders;

public record OrderConfirmedEvent(Long orderId) {
}
```

```java
package com.example.orders;

public record OrderCancelledEvent(Long orderId) {
}
```

### 5.2. Kiểm thử hành vi công bố và ngoại lệ bằng `@RecordApplicationEvents`

Spring Test cung cấp `@RecordApplicationEvents` và bean `ApplicationEvents` để đếm chính xác những sự kiện thực sự được công bố trong từng ca kiểm thử:

```java
package com.example.orders;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.test.context.event.ApplicationEvents;
import org.springframework.test.context.event.RecordApplicationEvents;

@DataJpaTest
@RecordApplicationEvents
class RepositoryEventPublicationTest {

    @Autowired
    private PurchaseOrderRepository orders;

    @Autowired
    private ApplicationEvents events;

    @Test
    void savePublishesDomainEvent() {
        PurchaseOrder order = orders.save(new PurchaseOrder());
        order.confirm();

        orders.save(order);

        assertThat(events.stream(OrderConfirmedEvent.class))
                .extracting(OrderConfirmedEvent::orderId)
                .containsExactly(order.getId());
    }

    @Test
    void dirtyCheckingWithoutSaveDoesNotPublishEvent() {
        PurchaseOrder order = orders.saveAndFlush(new PurchaseOrder());
        order.confirm(); // Chỉ sửa managed entity, không gọi orders.save(order)
        orders.flush();

        assertThat(events.stream(OrderConfirmedEvent.class)).isEmpty();
    }

    @Test
    void deleteWithAggregatePublishesButDeleteByIdDoesNot() {
        PurchaseOrder first = orders.save(new PurchaseOrder());
        first.cancel();
        orders.delete(first);

        assertThat(events.stream(OrderCancelledEvent.class))
                .extracting(OrderCancelledEvent::orderId)
                .containsExactly(first.getId());

        events.clear();

        PurchaseOrder second = orders.save(new PurchaseOrder());
        orders.deleteById(second.getId());

        assertThat(events.stream(OrderCancelledEvent.class)).isEmpty();
    }

    @Test
    void bulkModifyingQueryDoesNotPublishEvent() {
        PurchaseOrder order = orders.save(new PurchaseOrder());

        orders.updateStatusDirectly(order.getId(), OrderStatus.CANCELLED);

        assertThat(events.stream(OrderCancelledEvent.class)).isEmpty();
    }
}
```

Lưu ý khi áp dụng test trên:

- Trong `@DataJpaTest`, mỗi `@Test` chạy trong một transaction mặc định tự rollback sau khi test xong. `ApplicationEvents` vẫn ghi nhận được sự kiện đã publish vào `ApplicationContext` vì việc publish diễn ra ngay trong lời gọi repository, trước khi transaction kết thúc.
- Để kiểm tra listener `@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)`, cần test ở ranh giới commit thật bằng `TransactionTemplate` (không rollback tự động).

## 6. Bảng tổng hợp xử lý tình huống thực tế

| Tình huống trong nghiệp vụ | Có tự phát `@DomainEvents` không? | Giải pháp thay thế an toàn |
| --- | --- | --- |
| Tạo mới hoặc cập nhật aggregate rồi gọi `save(entity)` | Có | Giữ nguyên; bảo đảm ID có giá trị trước khi tạo event payload. |
| Sửa nhiều aggregate rồi gọi `saveAll(entities)` | Có | Giữ nguyên; tránh đặt nghiệp vụ nặng bên trong `@EventListener` đồng bộ. |
| Sửa managed entity trong `@Transactional` và bỏ qua `save(...)` | Không | Luôn gọi `repository.save(entity)` tường minh sau hành vi domain. |
| Xóa theo ID bằng `deleteById(id)` hoặc `deleteAllById(ids)` | Không | Tải aggregate (`findById`), gọi hành vi domain đánh dấu xóa, rồi gọi `delete(entity)`. |
| Xóa không tham số `deleteAll()` / `deleteAllInBatch()` | Không | Nếu cần event, tải từng batch aggregate rồi gọi `deleteAll(batch)` / `deleteAllInBatch(batch)`. |
| Dùng `@Modifying @Query` hoặc native SQL | Không | Chủ động phát event DTO qua `ApplicationEventPublisher` hoặc ghi vào bảng outbox trong cùng transaction. |
| Cần bảo đảm không mất sự kiện khi process crash sau commit | Không (chỉ là event in-memory) | Kết hợp mẫu transactional outbox thay vì chỉ dựa vào `ApplicationEventPublisher`. |

## 7. Checklist rà soát trong code review

- [ ] Mọi luồng nghiệp vụ gọi phương thức thay đổi trạng thái có đăng ký `@DomainEvents` đều gọi tường minh `repository.save(...)` hoặc `saveAll(...)`, không dựa vào dirty checking ngầm.
- [ ] Không dùng `deleteById(...)`, `deleteAllById(...)`, `deleteAll()` hoặc `deleteAllInBatch()` (0 tham số) ở nơi yêu cầu phát sự kiện xóa aggregate.
- [ ] Khi thay đổi dữ liệu bằng `@Modifying` query hoặc `EntityManager`/`JdbcClient`, có phương án phát sự kiện hoặc ghi outbox tường minh nếu module khác cần biết.
- [ ] Với entity dùng `merge` (detached), code luôn giữ lại tham chiếu trả về từ `save(...)` và bảo đảm `@Id` đã có trước khi khởi tạo payload sự kiện.
- [ ] Có unit/integration test (`@RecordApplicationEvents`) xác nhận cả ca có gọi `save`/`delete` lẫn ca ngoại lệ không vô tình bỏ sót event.

## Tài liệu tham khảo

- [Spring Data JPA — Publishing Events from Aggregate Roots](https://docs.spring.io/spring-data/jpa/reference/repositories/core-domain-events.html) — danh sách phương thức repository tham gia công bố sự kiện và quy ước `@DomainEvents` / `@AfterDomainEventPublication`.
- [Spring Data Commons — Publishing Events from Aggregate Roots](https://docs.spring.io/spring-data/commons/reference/repositories/core-domain-events.html) — cơ chế `EventPublishingRepositoryProxyPostProcessor` của Spring Data repository proxy.
- [Spring Framework — Testing with ApplicationEvents](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/application-events.html) — hướng dẫn kiểm thử sự kiện bằng `@RecordApplicationEvents`.
