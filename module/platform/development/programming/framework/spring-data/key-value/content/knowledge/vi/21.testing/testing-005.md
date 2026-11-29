# Kiểm tra cách ly keyspace và entity có kế thừa

Kiểm thử Spring Data KeyValue cần xác minh cả cách entity được ánh xạ lẫn phạm vi dữ liệu mà repository truy cập. Hai câu hỏi quan trọng là: hai entity ở keyspace khác nhau có thể dùng cùng một ID mà không ghi đè nhau hay không; và thuộc tính định danh cùng các thuộc tính chung được khai báo ở lớp cha có được mapping đúng khi lưu/đọc lớp con hay không.

Có thể kiểm tra hai điều này trong cùng một bài test bằng một lớp cơ sở chứa `@Id` và thuộc tính dùng chung, cùng hai entity con có keyspace riêng. Test sẽ lưu hai entity với cùng ID, đọc lại qua repository tương ứng, xác minh các thuộc tính kế thừa và thuộc tính riêng, rồi xóa một entity để bảo đảm keyspace còn lại không bị ảnh hưởng.

## 1. Phân biệt keyspace và kế thừa Java

Một entity KeyValue được định vị theo cặp `(keyspace, ID)`:

```text
(keyspace, ID) -> entity value
```

Hai khái niệm này giải quyết hai việc khác nhau:

- **Kế thừa Java** cho phép lớp con dùng lại thuộc tính và hành vi từ lớp cha.
- **Keyspace** xác định vùng logic mà entity được lưu trong KeyValue store.

Kế thừa không tự động có nghĩa các lớp con phải dùng chung keyspace. Hai lớp con có thể kế thừa cùng một lớp cơ sở nhưng được ánh xạ tới hai keyspace riêng. Ngược lại, hai kiểu không có quan hệ kế thừa vẫn có thể được cấu hình dùng chung một keyspace; khi đó ID phải duy nhất trong toàn bộ vùng dùng chung.

Với bài kiểm thử này, ta dùng hai entity con có keyspace khác nhau và cùng kế thừa thuộc tính `id` từ một lớp cha. Điều đó cho phép xác minh đồng thời mapping property kế thừa và tính cách ly giữa keyspace.

## 2. Tạo lớp cơ sở chứa ID và thuộc tính chung

Đặt `@Id` trên thuộc tính ở lớp cơ sở để các entity con dùng chung định nghĩa định danh:

```java
import java.time.Instant;

import org.springframework.data.annotation.Id;

public abstract class BaseRecord {

    @Id
    private String id;

    private Instant createdAt;

    protected BaseRecord() {
    }

    protected BaseRecord(String id, Instant createdAt) {
        this.id = id;
        this.createdAt = createdAt;
    }

    public String getId() {
        return id;
    }

    public Instant getCreatedAt() {
        return createdAt;
    }
}
```

`BaseRecord` là lớp miền cơ sở, không phải repository cần lưu trực tiếp. Nó cung cấp ID và thời điểm tạo cho các kiểu cụ thể. Spring Data mapping metadata có thể nhận biết persistent property được kế thừa từ lớp cha; kiểm thử round-trip sẽ xác nhận hành vi đó trong cấu hình đang dùng.

Không khai báo một `@Id` thứ hai trong mỗi lớp con. Một entity chỉ nên có một định danh rõ ràng. Việc đặt annotation ở lớp cơ sở giúp tránh các định nghĩa ID không nhất quán giữa các kiểu.

## 3. Tạo hai entity con với keyspace riêng

Entity `Customer` kế thừa ID và `createdAt`, đồng thời bổ sung `name`:

```java
import java.time.Instant;

import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("customers")
public class Customer extends BaseRecord {

    private String name;

    protected Customer() {
    }

    public Customer(String id, Instant createdAt, String name) {
        super(id, createdAt);
        this.name = name;
    }

    public String getName() {
        return name;
    }
}
```

Entity `PurchaseOrder` cũng kế thừa lớp cơ sở nhưng được ánh xạ tới keyspace `orders`:

```java
import java.time.Instant;

import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("orders")
public class PurchaseOrder extends BaseRecord {

    private String customerId;
    private String status;

    protected PurchaseOrder() {
    }

    public PurchaseOrder(
            String id,
            Instant createdAt,
            String customerId,
            String status) {
        super(id, createdAt);
        this.customerId = customerId;
        this.status = status;
    }

    public String getCustomerId() {
        return customerId;
    }

    public String getStatus() {
        return status;
    }
}
```

Các lớp cụ thể khai báo `@KeySpace` tường minh. Vì vậy, địa chỉ của hai entity có thể là:

```text
customers / shared-101 -> Customer(...)
orders    / shared-101 -> PurchaseOrder(...)
```

Mặc dù ID giống nhau, cặp `(keyspace, ID)` khác nhau nên hai entity có địa chỉ logic riêng. Đây là điều cần kiểm chứng bằng integration test qua repository.

## 4. Khai báo repository cho từng entity

```java
import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface CustomerRepository
        extends KeyValueRepository<Customer, String> {
}
```

```java
import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface PurchaseOrderRepository
        extends KeyValueRepository<PurchaseOrder, String> {
}
```

Mỗi repository quản lý một kiểu entity cụ thể. Metadata của `Customer` xác định keyspace `customers`; metadata của `PurchaseOrder` xác định keyspace `orders`. Cả hai repository sử dụng ID kiểu `String` được kế thừa từ `BaseRecord`.

## 5. Cấu hình Map repository trong test context

Với Map adapter, có thể bật repository scanning bằng `@EnableMapRepositories`:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(basePackageClasses = {
    CustomerRepository.class,
    PurchaseOrderRepository.class
})
public class KeyValueTestConfiguration {
}
```

Test context cần nạp cấu hình này cùng các bean ứng dụng cần thiết. Trong một ứng dụng Spring Boot, cấu hình repository có thể đã được đặt ở lớp cấu hình chính; khi đó test dùng context ứng dụng hiện có và không cần đăng ký lại một cấu hình Map repository thứ hai.

Không nên tạo một `MapKeyValueAdapter` mới trong test cho từng repository. Nếu mỗi repository nhận một adapter/store riêng, test sẽ không còn kiểm tra hai keyspace trong cùng một KeyValue store. Hãy để Spring quản lý một cấu hình adapter dùng chung cho các repository đang được kiểm tra.

## 6. Kiểm thử cùng ID ở hai keyspace khác nhau

Test quan trọng nhất là lưu hai entity có cùng ID nhưng thuộc hai keyspace:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Instant;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class KeyspaceInheritanceIntegrationTest {

    @Autowired
    CustomerRepository customers;

    @Autowired
    PurchaseOrderRepository orders;

    @BeforeEach
    void cleanStores() {
        customers.deleteAll();
        orders.deleteAll();
    }

    @Test
    void sameIdIsIsolatedAcrossDifferentKeyspaces() {
        Instant createdAt = Instant.parse("2026-01-10T08:00:00Z");

        customers.save(new Customer("shared-101", createdAt, "An"));
        orders.save(new PurchaseOrder(
            "shared-101", createdAt, "customer-9", "NEW"
        ));

        assertThat(customers.findById("shared-101"))
            .hasValueSatisfying(customer -> {
                assertThat(customer.getId()).isEqualTo("shared-101");
                assertThat(customer.getName()).isEqualTo("An");
            });

        assertThat(orders.findById("shared-101"))
            .hasValueSatisfying(order -> {
                assertThat(order.getId()).isEqualTo("shared-101");
                assertThat(order.getStatus()).isEqualTo("NEW");
            });
    }
}
```

Nếu hai keyspace bị gộp nhầm hoặc metadata không được áp dụng như mong đợi, thao tác ghi thứ hai có thể làm test đọc lại sai value. Việc cả hai repository đọc đúng entity riêng với cùng ID xác nhận ranh giới keyspace đang hoạt động.

## 7. Xác minh thuộc tính `@Id` được kế thừa

Test ở trên đã gọi `findById` trên repository của cả hai lớp con. Điều đó kiểm tra gián tiếp rằng mapping nhận diện ID khai báo ở `BaseRecord`. Có thể kiểm tra thêm thuộc tính chung `createdAt` và thuộc tính riêng của từng lớp sau khi đọc lại:

```java
@Test
void inheritedAndSubclassPropertiesSurviveRoundTrip() {
    Instant createdAt = Instant.parse("2026-02-12T09:30:00Z");

    customers.save(new Customer("customer-201", createdAt, "Binh"));
    orders.save(new PurchaseOrder(
        "order-201", createdAt, "customer-201", "PAID"
    ));

    Customer customer = customers.findById("customer-201").orElseThrow();
    PurchaseOrder order = orders.findById("order-201").orElseThrow();

    assertThat(customer.getCreatedAt()).isEqualTo(createdAt);
    assertThat(customer.getName()).isEqualTo("Binh");

    assertThat(order.getCreatedAt()).isEqualTo(createdAt);
    assertThat(order.getCustomerId()).isEqualTo("customer-201");
    assertThat(order.getStatus()).isEqualTo("PAID");
}
```

Test round-trip xác minh cả property kế thừa lẫn property khai báo trong lớp con. Nếu ID đọc được nhưng thuộc tính lớp cha hoặc lớp con bị thiếu, cần xem lại constructor mapping, access strategy và converter của adapter.

## 8. Xác minh thao tác xóa không vượt keyspace

Kiểm tra cách ly không chỉ dừng ở `save` và `findById`. Thao tác xóa cũng phải giới hạn trong keyspace của repository:

```java
@Test
void deletingCustomerDoesNotDeleteOrderWithSameId() {
    Instant createdAt = Instant.parse("2026-03-01T10:00:00Z");

    customers.save(new Customer("shared-303", createdAt, "Chi"));
    orders.save(new PurchaseOrder(
        "shared-303", createdAt, "customer-303", "PROCESSING"
    ));

    customers.deleteById("shared-303");

    assertThat(customers.findById("shared-303")).isEmpty();
    assertThat(orders.findById("shared-303"))
        .hasValueSatisfying(order ->
            assertThat(order.getStatus()).isEqualTo("PROCESSING")
        );
}
```

Test này bắt lỗi adapter dùng ID mà quên keyspace khi xóa. Cặp `(keyspace, ID)` phải được dùng nhất quán trong các thao tác đọc, ghi, cập nhật và xóa.

## 9. Kiểm tra `findAll` theo repository

Khi mỗi entity có keyspace riêng, `findAll()` qua repository tương ứng cần trả dữ liệu thuộc phạm vi entity/keyspace đó:

```java
@Test
void eachRepositoryReadsItsOwnKeyspace() {
    Instant createdAt = Instant.parse("2026-04-01T00:00:00Z");

    customers.save(new Customer("c-1", createdAt, "Dung"));
    orders.save(new PurchaseOrder("o-1", createdAt, "c-1", "NEW"));

    assertThat(customers.findAll())
        .extracting(Customer::getId)
        .containsExactly("c-1");

    assertThat(orders.findAll())
        .extracting(PurchaseOrder::getId)
        .containsExactly("o-1");
}
```

Nếu adapter hoặc query engine không bảo đảm thứ tự kết quả, dùng assertion không phụ thuộc thứ tự như `containsExactlyInAnyOrder`. Test trên chỉ dùng `containsExactly` khi tập dữ liệu được kiểm soát và thứ tự một phần tử không gây mơ hồ; với nhiều entity nên ưu tiên assertion không giả định thứ tự.

## 10. Nếu nhiều entity con dùng chung keyspace

Một thiết kế khác là nhiều entity con cùng khai báo `@KeySpace("catalog-items")`. Khi đó, chúng dùng chung vùng lưu trữ và phải có ID duy nhất trên toàn keyspace:

```text
catalog-items / book-101   -> Book(...)
catalog-items / device-101 -> Device(...)
```

Không được giả định `Book` có ID `101` và `Device` cũng có ID `101` sẽ nằm ở hai vùng khác nhau nếu chúng cùng keyspace. Địa chỉ logic khi đó giống nhau và có nguy cơ ghi đè.

Nếu dùng repository theo từng lớp con nhưng cùng keyspace, cần kiểm tra thêm:

- Adapter có giữ được runtime type hoặc type metadata khi đọc lại không?
- Repository/query engine có lọc đúng kiểu entity khi `findAll` không?
- Converter có thể chuyển value về đúng lớp con không?
- ID có duy nhất trên toàn keyspace không?

Các hành vi đa hình này phụ thuộc mapping, converter và adapter. Không nên suy ra rằng repository theo kiểu con luôn tự lọc mọi value cùng keyspace trên tất cả implementation. Hãy viết integration test riêng cho adapter thực tế trước khi chọn mô hình chia sẻ keyspace.

## 11. Dọn dữ liệu để test độc lập

Map adapter thường giữ dữ liệu trong bộ nhớ của application context. Nhiều test dùng chung context có thể nhìn thấy dữ liệu do test trước tạo ra. Vì vậy, test cần chiến lược dọn dữ liệu rõ ràng.

Một cách đơn giản là xóa dữ liệu của từng repository trong `@BeforeEach`:

```java
@BeforeEach
void cleanStores() {
    customers.deleteAll();
    orders.deleteAll();
}
```

Có thể dùng ID duy nhất cho mỗi test, nhưng ID duy nhất không thay thế việc kiểm soát trạng thái chung nếu test cần xác nhận `findAll()` hoặc `count()`.

Lưu ý khi chạy test song song:

- Hai test cùng gọi `deleteAll()` trên một keyspace có thể xóa dữ liệu của nhau.
- Hai test dùng chung ID có thể ghi đè hoặc làm sai assertion.
- Test cleanup ở `@AfterEach` cũng có thể xóa dữ liệu mà test song song khác đang dùng.
- Có thể tắt parallel execution cho nhóm test dùng chung store, dùng namespace test riêng nếu mô hình hỗ trợ, hoặc tạo application context/store độc lập.

Không nên dựa vào `@Transactional` để rollback Map adapter nếu adapter không tham gia transaction manager tương ứng. Dùng cleanup tường minh và xác minh hành vi trên adapter mục tiêu.

## 12. Kiểm thử Map adapter và adapter triển khai

Map adapter là lựa chọn phù hợp để kiểm tra nhanh mapping keyspace, ID và hành vi repository trong một JVM. Tuy nhiên, test trên Map adapter không thay thế integration test cho backend triển khai thực tế.

| Loại test | Mục tiêu | Điều không thể kết luận thay |
|---|---|---|
| Unit test domain | Kiểm tra hành vi lớp cha/lớp con và invariant | Không xác minh mapping hoặc keyspace |
| Repository test với Map adapter | Kiểm tra keyspace, ID và repository proxy | Không xác minh transaction, durability hoặc type conversion của backend khác |
| Adapter integration test | Kiểm tra hành vi adapter và backend thực | Không tự bảo đảm toàn bộ use case đa instance |
| Concurrency test | Kiểm tra xung đột cập nhật và isolation | Không thay thế test persistence hoặc migration |

Nếu ứng dụng sẽ dùng adapter khác trong production, hãy lặp lại các kiểm thử cách ly keyspace và entity inheritance trên adapter đó. Những khác biệt về serializer, type metadata, transaction và quy tắc namespace có thể làm kết quả khác Map adapter.

## 13. Các trường hợp kiểm thử nên có

Checklist test tối thiểu:

1. Hai entity con kế thừa cùng lớp cơ sở được lưu vào hai keyspace khác nhau.
2. Hai entity dùng cùng ID nhưng vẫn đọc lại đúng value qua repository tương ứng.
3. `@Id` khai báo ở lớp cha được dùng làm ID cho từng lớp con.
4. Thuộc tính kế thừa và thuộc tính riêng đều giữ nguyên sau round-trip.
5. Xóa entity ở keyspace thứ nhất không ảnh hưởng entity cùng ID ở keyspace thứ hai.
6. `findAll` của repository không trộn dữ liệu của keyspace khác.
7. Cleanup giúp test độc lập khi application context được tái sử dụng.
8. Test chạy song song không xóa hoặc ghi đè dữ liệu của nhau.
9. Nếu nhiều kiểu dùng chung keyspace, test runtime type, converter và uniqueness của ID.
10. Chạy lại các test quan trọng trên adapter thực tế được dùng khi triển khai.

## 14. Lỗi thường gặp

**Cho rằng ID phải duy nhất trên toàn store.** ID cần duy nhất trong phạm vi keyspace; hai keyspace khác nhau có thể có cùng ID.

**Cho rằng kế thừa Java tự tạo keyspace.** Keyspace là metadata lưu trữ. Hãy khai báo rõ trên entity cụ thể khi cần kiểm soát namespace.

**Khai báo `@Id` lặp lại ở lớp con.** Đặt ID ở lớp cơ sở và xác minh mapping property kế thừa để tránh nhiều định danh cạnh tranh.

**Chỉ test `save` mà không đọc lại.** Round-trip qua repository mới xác minh cả ghi, keyspace, ID và mapping entity.

**Chỉ test đọc mà không test delete/update.** Lỗi bỏ qua keyspace có thể xuất hiện ở từng thao tác khác nhau.

**Tạo adapter riêng cho từng repository trong test.** Điều đó làm mất điều kiện kiểm tra cách ly giữa các keyspace trong cùng store.

**Dựa vào transaction rollback để dọn Map.** Map adapter không mặc nhiên có transaction; hãy dọn dữ liệu tường minh.

**Giả định repository theo lớp con tự lọc kiểu khi dùng chung keyspace.** Hành vi này phụ thuộc adapter, query engine và type metadata; phải kiểm thử.

## 15. Checklist thiết kế test

- Mỗi entity cụ thể có keyspace tường minh khi cần cách ly.
- ID được khai báo một lần ở lớp cơ sở và được nhận diện qua mapping.
- Repository được cấu hình dùng chung adapter/store trong test.
- Test dùng cùng ID ở các keyspace khác nhau.
- Assertion xác minh property kế thừa và property riêng.
- Có test xóa để bảo đảm thao tác không vượt keyspace.
- Có cleanup rõ ràng và không gây xung đột khi chạy song song.
- Không giả định Map adapter cung cấp transaction hoặc durability.
- Kiểm thử riêng type metadata nếu nhiều entity con chia sẻ keyspace.
- Lặp lại test tích hợp trên adapter production nếu khác Map adapter.

Kiểm thử cách ly keyspace và entity có kế thừa cần chứng minh hai điều: mapping nhận đúng các property kế thừa, và mọi thao tác repository được giới hạn trong keyspace của entity tương ứng. Sử dụng cùng ID ở hai keyspace, đọc lại các property và kiểm tra xóa chéo là cách trực tiếp để phát hiện lỗi mapping hoặc lỗi adapter.
