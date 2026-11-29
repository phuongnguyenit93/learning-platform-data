# Giới hạn của @Transactional với adapter Map không có giao dịch

`@Transactional` không tự biến mọi thao tác trong một phương thức Java thành giao dịch. Annotation này đánh dấu ranh giới giao dịch để Spring transaction infrastructure phối hợp với một `PlatformTransactionManager`. Chỉ những tài nguyên mà transaction manager quản lý hoặc có thể enlist vào giao dịch mới được hưởng các bảo đảm tương ứng.

`MapKeyValueAdapter` là adapter lưu dữ liệu trong cấu trúc Map ở bộ nhớ của tiến trình. Nó không tự cung cấp transaction manager, không enlist các thay đổi Map vào giao dịch JDBC/JPA và không có cơ chế undo để khôi phục entry khi phương thức bị rollback. Vì vậy, thêm `@Transactional` lên service đang dùng Map repository không làm cho thao tác Map trở nên transactional.

## 1. @Transactional thực sự làm gì?

Trong cấu hình transaction theo proxy mặc định, Spring tạo proxy quanh bean có phương thức được đánh dấu `@Transactional`. Khi một lời gọi đi qua proxy, transaction interceptor đọc metadata của annotation, tìm transaction manager phù hợp và yêu cầu manager bắt đầu hoặc tham gia giao dịch.

Luồng khái niệm:

```mermaid
sequenceDiagram
    participant C as Caller
    participant P as Spring proxy
    participant I as Transaction interceptor
    participant TM as PlatformTransactionManager
    participant S as Service method
    C->>P: gọi method @Transactional
    P->>I: đọc transaction metadata
    I->>TM: begin hoặc join transaction
    TM-->>I: transaction status
    I->>S: thực thi method
    alt method thành công
        S-->>I: return
        I->>TM: commit
    else method ném lỗi rollback rule
        S-->>I: exception
        I->>TM: rollback
    end
    I-->>P: kết quả hoặc exception
    P-->>C: trả kết quả
```

`@Transactional` mô tả ranh giới và chính sách giao dịch. `PlatformTransactionManager` mới là thành phần điều khiển giao dịch cho một loại tài nguyên cụ thể, ví dụ JDBC hoặc JPA. Annotation không tự cung cấp transaction manager và không tự biến một object hoặc collection bất kỳ thành tài nguyên có rollback.

## 2. MapKeyValueAdapter không tham gia transaction

Trong cấu hình học tập, Map repository thường được bật bằng `@EnableMapRepositories` và sử dụng `MapKeyValueAdapter`:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(basePackages = "com.example.catalog")
class KeyValueConfiguration {
}
```

Adapter Map thực hiện các thao tác đọc/ghi trên dữ liệu trong bộ nhớ. Nó không phải `PlatformTransactionManager`, không cung cấp transaction resource cho `DataSourceTransactionManager` hoặc `JpaTransactionManager`, và không tự ghi lại trạng thái cũ để hoàn tác.

Vì thế, nếu service gọi repository Map rồi ném exception, việc phương thức kết thúc bằng lỗi không đồng nghĩa entry Map được khôi phục. Thay đổi đã được adapter thực hiện vẫn có thể còn trong Map.

## 3. Hai tình huống cấu hình cần phân biệt

### 3.1. Chỉ có Map adapter, không có transaction manager

Nếu ứng dụng chỉ thêm Spring Data KeyValue/Map adapter mà không cấu hình transaction manager, `@Transactional` không có manager để điều khiển giao dịch.

- Nếu transaction annotation processing không được bật, annotation không tạo giao dịch.
- Nếu transaction management đã được bật và lời gọi đi qua proxy, Spring cần tìm một `PlatformTransactionManager`. Khi không có bean phù hợp, lời gọi có thể thất bại với lỗi không tìm thấy transaction manager.
- `@EnableTransactionManagement` chỉ bật cơ chế xử lý annotation; nó không tự tạo transaction manager cho Map.

Ví dụ:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class ProductService {

    private final ProductRepository products;

    ProductService(ProductRepository products) {
        this.products = products;
    }

    @Transactional
    public void changeQuantity(String id, int quantity) {
        Product product = products.findById(id).orElseThrow();
        product.setQuantity(quantity);
        products.save(product);
    }
}
```

Đoạn mã trên chỉ đánh dấu ranh giới transaction. Nó không khiến `ProductRepository` dùng Map có rollback. Nếu không có transaction manager và transaction interceptor thực sự hoạt động, ứng dụng có thể lỗi ngay khi gọi phương thức thay vì thực hiện một giao dịch Map.

### 3.2. Có transaction manager cho một backend khác

Một ứng dụng có thể vừa dùng Map repository vừa dùng JPA/JDBC repository. Khi đó Spring có thể có `JpaTransactionManager` hoặc `DataSourceTransactionManager`. Phương thức `@Transactional` có thể điều khiển giao dịch của JPA/JDBC, nhưng thao tác Map vẫn nằm ngoài giao dịch đó.

Ví dụ:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class OrderService {

    private final ProductRepository products; // Map adapter
    private final OrderJpaRepository orders;   // JPA backend

    OrderService(ProductRepository products, OrderJpaRepository orders) {
        this.products = products;
        this.orders = orders;
    }

    @Transactional
    public void placeOrder(Order order, Product changedProduct) {
        products.save(changedProduct); // Ghi vào Map ngay trong bộ nhớ.
        orders.save(order);             // Tham gia JPA transaction.

        throw new IllegalStateException("Simulated failure");
    }
}
```

Nếu `@Transactional` đang dùng JPA transaction manager và exception kích hoạt rollback:

- Thay đổi JPA có thể được rollback theo transaction manager.
- Thay đổi đã ghi qua Map adapter không được JPA transaction manager hoàn tác.
- Sau khi exception thoát khỏi phương thức, Map có thể vẫn chứa `changedProduct` trong khi order không được lưu.

Đây là tình huống dễ tạo trạng thái không nhất quán giữa hai kho. Có transaction manager trong ứng dụng không có nghĩa mọi repository bean đều tự động tham gia cùng một giao dịch.

## 4. Rollback rule không thể hoàn tác tài nguyên ngoài giao dịch

Theo mặc định, Spring rollback giao dịch cho `RuntimeException` và `Error`; checked exception không mặc định kích hoạt rollback trừ khi cấu hình `rollbackFor` phù hợp. Có thể khai báo:

```java
@Transactional(rollbackFor = Exception.class)
public void process() throws Exception {
    // Các thao tác nghiệp vụ.
}
```

`rollbackFor` chỉ thay đổi quyết định rollback của transaction interceptor/manager. Nó không bổ sung undo log cho Map và không khiến adapter Map bắt đầu tham gia giao dịch.

Ví dụ, nếu Map đã được cập nhật trước khi một checked exception xảy ra, cấu hình `rollbackFor = Exception.class` vẫn không tự khôi phục giá trị Map. Nó chỉ yêu cầu rollback các tài nguyên thuộc giao dịch do manager kiểm soát.

## 5. Đối chiếu với các thuộc tính ACID

| Thuộc tính | Ý nghĩa trong giao dịch | Map adapter mặc định cung cấp? |
|---|---|---|
| Atomicity | Nhóm nhiều thao tác thành một đơn vị: tất cả thành công hoặc tất cả bị hoàn tác | Không cung cấp transaction rollback cho nhóm thao tác Map. |
| Consistency | Duy trì invariant và constraint của dữ liệu qua giao dịch | Ứng dụng phải tự bảo vệ invariant; Map adapter không tự áp dụng transaction constraint. |
| Isolation | Giao dịch đồng thời không quan sát trạng thái trung gian theo mức isolation đã chọn | Không có isolation level transaction do Map adapter cung cấp. |
| Durability | Dữ liệu đã commit tồn tại qua sự cố/khởi động lại theo cam kết backend | Map trong bộ nhớ không bảo đảm durability sau khi tiến trình kết thúc. |

Không nên đồng nhất khả năng thực hiện `put`, `get` hoặc `remove` với ACID transaction. Một cấu trúc Map có thể thực hiện một thao tác đơn lẻ theo semantics của implementation, nhưng điều đó không tạo transaction cho chuỗi thao tác đọc-sửa-ghi hoặc nhiều entry.

## 6. @Transactional không tự cung cấp isolation hoặc khóa cho Map

Các thuộc tính như `isolation`, `timeout`, `readOnly` và `propagation` được diễn giải bởi transaction manager. Chúng không tự biến thao tác Map thành thao tác được khóa hoặc cô lập.

Ví dụ:

```java
@Transactional(isolation = Isolation.SERIALIZABLE)
public void transferStock(String sourceId, String targetId, int amount) {
    // Đọc hai sản phẩm, giảm tồn kho ở nguồn, tăng tồn kho ở đích.
}
```

Nếu phương thức chỉ thao tác với Map adapter, `Isolation.SERIALIZABLE` không tự bảo đảm hai lần chuyển kho đồng thời được tuần tự hóa. Không có transaction resource của Map để transaction manager áp dụng isolation level đó.

Tương tự, `readOnly = true` không tự ngăn code gọi `save` lên Map repository. `timeout` không tự hủy một phép tính Java hoặc Map operation khi hết thời gian. Hãy xem những thuộc tính này là chỉ dẫn cho transaction manager và backend có hỗ trợ.

## 7. Thread safety khác với transaction

Thread safety của cấu trúc Map và transaction là hai khái niệm khác nhau.

- Thread-safe Map có thể bảo vệ một số thao tác đơn lẻ trên cấu trúc key/value theo hợp đồng của implementation.
- Transaction cung cấp ranh giới nguyên tử, rollback, isolation và phối hợp tài nguyên theo hợp đồng của transaction manager.
- Một thao tác `get`, sau đó tính toán, rồi `put` là nhiều bước. Dù từng thao tác Map riêng lẻ an toàn luồng, cả chuỗi vẫn có thể bị xen kẽ bởi thread khác.
- Nếu value là object mutable, hai thread có thể cùng sửa object được tham chiếu; thread safety của Map không tự bảo vệ các field bên trong object.

Ví dụ race condition khi tăng số lượng:

```java
Product product = products.findById(id).orElseThrow();
int current = product.getQuantity();
product.setQuantity(current + 1);
products.save(product);
```

Hai thread có thể cùng đọc `current = 5`, rồi cả hai ghi `6`. Kết quả cuối là `6` thay vì `7`. `@Transactional` không khắc phục vấn đề này nếu Map không tham gia transaction.

## 8. Ví dụ kiểm thử để thấy Map không rollback

Một integration test có thể cố ý ném exception sau khi ghi Map:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class MapRollbackLimitationTest {

    @Autowired
    private ProductRepository products;

    @Autowired
    private MapWriteService service;

    @Test
    void mapChangeRemainsAfterServiceThrows() {
        products.save(new Product("p-1", "Coffee", 5));

        assertThrows(IllegalStateException.class,
                () -> service.changeThenFail("p-1", 9));

        Product stored = products.findById("p-1").orElseThrow();
        assertEquals(9, stored.getQuantity());
    }
}
```

Service được test có thể dùng một transaction manager cho backend khác, ví dụ JPA manager tên `transactionManager`:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class MapWriteService {

    private final ProductRepository products;

    MapWriteService(ProductRepository products) {
        this.products = products;
    }

    @Transactional("transactionManager")
    public void changeThenFail(String id, int quantity) {
        Product current = products.findById(id).orElseThrow();
        Product changed = new Product(id, current.getName(), quantity);
        products.save(changed);
        throw new IllegalStateException("Simulated failure");
    }
}
```

Trong ví dụ này, `transactionManager` phải là bean transaction manager thật được cấu hình cho một tài nguyên khác, chẳng hạn JPA. JPA transaction sẽ rollback theo exception, nhưng Map adapter không được enlist vào giao dịch đó nên thay đổi Map vẫn còn. Nếu ứng dụng chỉ có Map và không có transaction manager, hãy kiểm tra riêng trường hợp no-manager ở mục 3.1; không thể dùng ví dụ này để kết luận Map đã có transaction.

Nếu Map adapter giữ object reference, việc sửa object lấy từ `findById` còn có thể làm Map thay đổi trước cả lời gọi `save`. Vì thế, khi kiểm tra ranh giới ghi, nên tạo object mới hoặc snapshot để tránh nhầm lẫn giữa mutation trực tiếp và thao tác adapter.

## 9. Những lựa chọn thay thế tùy yêu cầu

### 9.1. Chỉ cần học API hoặc cache tạm thời

Map adapter phù hợp cho ví dụ, prototype, test hoặc dữ liệu tạm thời có thể tạo lại. Hãy thiết kế service chấp nhận rằng thay đổi không có rollback và dữ liệu mất khi tiến trình dừng. Không dùng nó cho invariant tài chính hoặc dữ liệu quan trọng cần khôi phục.

### 9.2. Cần ACID transaction

Chọn backend có transaction support và Spring Data module/transaction manager tương ứng. Đảm bảo thao tác repository thực sự dùng tài nguyên do manager quản lý. Ví dụ, JPA/JDBC transaction manager điều khiển tài nguyên JPA/JDBC được cấu hình, chứ không tự quản lý Map adapter.

### 9.3. Cần phối hợp Map với một backend transaction

Nếu vẫn cần Map như cache bên cạnh database:

- Xem database là nguồn dữ liệu chính.
- Cập nhật cache sau khi database transaction thành công, bằng cơ chế after-commit phù hợp.
- Có chiến lược invalidate/rebuild cache nếu cập nhật cache thất bại.
- Cân nhắc transactional outbox khi cần phát sự kiện bền vững sau commit.

Đây là mô hình đồng bộ cache, không phải giao dịch nguyên tử giữa Map và database. Cần chấp nhận và xử lý khả năng cache tạm thời lệch so với nguồn dữ liệu chính.

### 9.4. Cần rollback cho thao tác nhiều bước nhưng vẫn giữ Map

Ứng dụng có thể tự triển khai undo/compensation hoặc snapshot/restore, nhưng phải quản lý trạng thái cũ, thứ tự thao tác, lỗi trong lúc hoàn tác và truy cập đồng thời. Đây là logic ứng dụng, không phải tính năng tự có của `@Transactional`.

Một lock cục bộ hoặc `synchronized` có thể giúp tuần tự hóa một vùng code trong một JVM, nhưng không cung cấp rollback, durability hoặc phối hợp giữa nhiều instance. Nếu yêu cầu nghiệp vụ cần các bảo đảm đó, nên dùng backend transactional.

## 10. Các nhầm lẫn thường gặp

| Nhầm lẫn | Thực tế | Cách xử lý |
|---|---|---|
| Thêm `@Transactional` là Map tự rollback | Map adapter không enlist vào transaction manager | Dùng backend có transaction hoặc tự thiết kế compensation. |
| Có JPA transaction manager thì Map cũng rollback | Manager chỉ điều khiển tài nguyên JPA mà nó quản lý | Xem Map là tài nguyên ngoài giao dịch. |
| `rollbackFor` làm mọi thao tác được hoàn tác | Rollback rule chỉ tác động transaction do manager kiểm soát | Không dựa vào rollback rule cho Map. |
| `Isolation.SERIALIZABLE` khóa Map | Isolation do manager/backend thực thi | Dùng cơ chế concurrency phù hợp hoặc backend transactional. |
| Map thread-safe nghĩa là read-modify-write nguyên tử | Chuỗi nhiều thao tác có thể bị xen kẽ | Dùng atomic operation/lock thích hợp hoặc transaction backend. |
| `@EnableTransactionManagement` tạo transaction manager | Annotation này bật xử lý transaction metadata | Khai báo manager cho tài nguyên thực sự hỗ trợ transaction. |
| `After...Event` đồng nghĩa commit | Lifecycle event sau thao tác template không phải commit callback | Dùng transaction synchronization khi có transaction thật. |

## 11. Bài tập thực hành và checklist

**Bài 1 — Map-only:** tạo service dùng `ProductRepository` với Map adapter, đánh dấu phương thức bằng `@Transactional`. Kiểm tra cấu hình nào bật transaction interception và điều gì xảy ra khi không có `PlatformTransactionManager`.

**Bài 2 — Rollback giả định:** cập nhật một Product trong Map rồi ném `RuntimeException`. Đọc lại dữ liệu và giải thích vì sao thay đổi còn tồn tại.

**Bài 3 — Hai backend:** dùng Map repository cùng JPA repository trong một service có JPA transaction manager. Ghi cả hai, sau đó ném exception. Xác minh JPA rollback trong khi Map vẫn giữ thay đổi.

**Bài 4 — Read-modify-write:** chạy hai thread cùng tăng quantity. Quan sát lost update và giải thích vì sao thread safety của Map không đồng nghĩa transaction isolation.

**Bài 5 — Chọn kiến trúc:** với yêu cầu đặt hàng cần cập nhật tồn kho và lưu đơn hàng nguyên tử, đề xuất backend và transaction manager phù hợp. Nếu dùng Map làm cache, mô tả chiến lược cập nhật sau commit và phục hồi cache.

- [ ] Tôi giải thích được vai trò của `@Transactional`, proxy và `PlatformTransactionManager`.
- [ ] Tôi biết MapKeyValueAdapter không cung cấp transaction resource hoặc rollback.
- [ ] Tôi phân biệt trường hợp không có transaction manager với manager quản lý backend khác.
- [ ] Tôi hiểu `rollbackFor` không hoàn tác thay đổi Map.
- [ ] Tôi phân biệt ACID transaction với thread safety của Map.
- [ ] Tôi hiểu isolation/timeout/readOnly không tự áp dụng lên Map.
- [ ] Tôi kiểm thử được trạng thái Map sau exception.
- [ ] Tôi biết khi nào cần backend transactional, cache hoặc compensation logic.

Với adapter Map, hãy xem `@Transactional` là metadata không đủ để tạo transaction cho dữ liệu trong Map. Muốn có rollback và isolation, thao tác phải đi qua tài nguyên được transaction manager quản lý. Map phù hợp cho học tập và dữ liệu tạm; nếu nghiệp vụ yêu cầu nhiều thay đổi phải thành công hoặc thất bại cùng nhau, hãy dùng backend có transaction support hoặc thiết kế một cơ chế phối hợp riêng với các giới hạn được hiểu rõ.
