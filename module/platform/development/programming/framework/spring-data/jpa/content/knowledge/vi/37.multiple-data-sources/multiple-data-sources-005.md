# Giới hạn tính nguyên tử khi cập nhật nhiều nguồn dữ liệu

Một use case ghi đơn hàng vào database A và giữ hàng trong database B. Cả hai repository đều hoạt động đúng; mỗi database đều hỗ trợ transaction. Tuy nhiên, nếu B đã commit rồi A thất bại, hệ thống có thể giữ hàng cho một đơn hàng không tồn tại. Hai giao dịch đúng ở từng nơi không tự tạo thành một giao dịch nguyên tử cho toàn bộ use case.

Trong Spring Data JPA, cấu hình nhiều datasource giúp đặt repository vào đúng persistence unit và chọn đúng transaction manager. Nó không tự phối hợp commit giữa các nguồn. Cần xác định tài nguyên nào thực sự tham gia cùng giao dịch, bước nào có thể commit độc lập và hệ thống làm gì khi chỉ một phần công việc hoàn thành.

Bài học sử dụng Spring Framework 6.2, Spring Data JPA 3.5, Java 17 trở lên và JPA với `jakarta.persistence`. Phần thực nghiệm dùng hai `JpaTransactionManager` cục bộ, mỗi manager quản lý một `EntityManagerFactory` trỏ đến database riêng. Đây là mô hình cần phân biệt với JTA/XA và với quy trình nhất quán cuối cùng.

## 1. Tính nguyên tử phải gắn với một phạm vi cụ thể

Tính nguyên tử của một transaction nghĩa là các thay đổi thuộc transaction đó cùng được chấp nhận hoặc cùng bị hủy theo cơ chế tài nguyên và transaction manager. Không thể suy rộng phạm vi này chỉ từ việc nhiều câu lệnh nằm trong cùng một phương thức Java.

| Trường hợp | Điều cần xác định |
| --- | --- |
| Hai bảng trong cùng transaction database | Có thể cùng commit/rollback trong phạm vi database đó |
| Hai schema trên cùng server | Có thực sự dùng cùng transaction và database có hỗ trợ thao tác đó không? |
| Hai connection tới cùng URL | Không được mặc định coi là cùng transaction |
| Hai persistence unit với hai local manager | Mỗi manager có ranh giới tài nguyên riêng |
| Nhiều tài nguyên XA trong một transaction JTA | Cần coordinator và cấu hình tài nguyên cùng tham gia |
| Database cùng một lời gọi HTTP | Transaction JPA không tự bao trùm tác dụng phụ HTTP |

Một invariant nghiệp vụ có thể là: “Mỗi đơn được xác nhận phải có đúng một lần giữ hàng tương ứng”. Nếu invariant đó trải qua hai database, transaction cục bộ của riêng A không đủ để bảo vệ toàn bộ điều kiện.

Cũng cần phân biệt yêu cầu “không bao giờ quan sát được trạng thái trung gian” với “có thể xuất hiện trạng thái chờ, sau đó hệ thống phải hoàn tất hoặc bù”. Hai yêu cầu dẫn đến cách tổ chức dữ liệu, API và vận hành khác nhau.

## 2. JpaTransactionManager có giới hạn tài nguyên

`JpaTransactionManager` phù hợp với truy cập giao dịch qua một `EntityManagerFactory`. Để nhiều tài nguyên transactional cùng tham gia một giao dịch, Spring mô tả hướng phối hợp bằng JTA cùng cấu hình provider tương ứng. [Spring Framework: JpaTransactionManager](https://docs.spring.io/spring-framework/docs/6.0.0/javadoc-api/org/springframework/orm/jpa/JpaTransactionManager.html)

Một manager JPA còn có thể phối hợp truy cập JDBC trên cùng datasource trong cấu hình và cách lấy connection phù hợp. Điều đó không có nghĩa nó bao phủ tùy ý mọi datasource khác trong ứng dụng.

Giả sử có hai chuỗi cấu hình độc lập:

```text
SalesOrderRepository
        |
        v
ordersEntityManagerFactory
        |
        v
ordersDataSource -> Database A
        ^
        |
ordersTransactionManager

StockReservationRepository
        |
        v
inventoryEntityManagerFactory
        |
        v
inventoryDataSource -> Database B
        ^
        |
inventoryTransactionManager
```

Một thread có thể thực hiện công việc với cả hai chuỗi. Việc cùng thread, cùng request hoặc cùng application context không tự tạo coordinator cho hai lần commit.

`@Primary` chỉ giúp phân giải bean mặc định theo ngữ cảnh Spring; nó không biến manager được chọn thành người điều phối tất cả database. Tương tự, tên bean `transactionManager` không phải dấu hiệu của một global transaction.

## 3. Chọn manager đúng khác với phối hợp manager

Spring cho phép chọn transaction manager bằng tên bean hoặc qualifier trong `@Transactional`. [Spring Framework: Multiple Transaction Managers](https://docs.spring.io/spring/reference/6.2/data-access/transaction/declarative/annotations.html)

```java
@Transactional(transactionManager = "ordersTransactionManager")
public void updateOrder() {
    // Giao dịch được điều khiển bởi manager của orders.
}
```

Khai báo này chọn manager cho ranh giới phương thức. Nó không liệt kê thêm `inventoryTransactionManager` vào một transaction chung.

Repository cũng cần được gắn đúng `EntityManagerFactory` và manager. Với Java configuration, các thuộc tính tương ứng là `entityManagerFactoryRef` và `transactionManagerRef` của `@EnableJpaRepositories`. [Spring Data JPA: cấu hình repository](https://docs.spring.io/spring-data/jpa/reference/repositories/create-instances.html)

Ví dụ ánh xạ hai nhóm repository khi các EMF đã được cấu hình đúng datasource:

```java
@Configuration
@EnableJpaRepositories(
    basePackageClasses = SalesOrderRepository.class,
    entityManagerFactoryRef = "ordersEntityManagerFactory",
    transactionManagerRef = "ordersTransactionManager"
)
class OrdersRepositoryConfiguration {
}
```

```java
@Configuration
@EnableJpaRepositories(
    basePackageClasses = StockReservationRepository.class,
    entityManagerFactoryRef = "inventoryEntityManagerFactory",
    transactionManagerRef = "inventoryTransactionManager"
)
class InventoryRepositoryConfiguration {
}
```

Các annotation thuộc `org.springframework.context.annotation.Configuration` và `org.springframework.data.jpa.repository.config.EnableJpaRepositories`. Hai repository marker phải nằm ở hai package riêng, ví dụ `com.example.multidb.orders` và `com.example.multidb.inventory`, để không bị quét lẫn.

Hai manager cục bộ có thể được tạo từ hai EMF:

```java
@Bean("ordersTransactionManager")
PlatformTransactionManager ordersTransactionManager(
        @Qualifier("ordersEntityManagerFactory") EntityManagerFactory emf) {
    return new JpaTransactionManager(emf);
}

@Bean("inventoryTransactionManager")
PlatformTransactionManager inventoryTransactionManager(
        @Qualifier("inventoryEntityManagerFactory") EntityManagerFactory emf) {
    return new JpaTransactionManager(emf);
}
```

Các type là `jakarta.persistence.EntityManagerFactory`, `org.springframework.orm.jpa.JpaTransactionManager`, `org.springframework.transaction.PlatformTransactionManager`, cùng `@Bean` và `@Qualifier` của Spring. Đây là phần ràng buộc manager; mỗi EMF vẫn cần datasource, entity scan và cấu hình provider của chính nó.

Cấu hình đúng giúp tránh ghi nhầm database. Sau khi cấu hình đúng, giới hạn nguyên tử của hai local transaction vẫn còn nguyên.

## 4. Thực nghiệm một commit từng phần

### 4.1. Điều kiện của ví dụ

Chuẩn bị hai database thử nghiệm độc lập và hai EMF resource-local theo sơ đồ trên. EMF orders chỉ quản lý entity orders; EMF inventory chỉ quản lý entity inventory. Mỗi datasource có quyền và schema phù hợp với entity tương ứng.

Ví dụ chỉ ghi một đơn hàng và một bản ghi giữ hàng, không triển khai toàn bộ thuật toán tồn kho. Cùng một `operationId` được dùng để lần theo hai bản ghi. Giữ ID nghiệp vụ dạng giá trị giúp đối chiếu giữa hai nguồn; đây không phải một quan hệ JPA xuyên persistence unit.

### 4.2. Entity và repository của orders

```java
package com.example.multidb.orders;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;
import java.util.UUID;

@Entity
@Table(name = "sales_order")
public class SalesOrder {

    @Id
    private UUID operationId;

    @Column(nullable = false)
    private String status;

    @Version
    private Long revision;

    protected SalesOrder() {
    }

    public SalesOrder(UUID operationId) {
        this.operationId = operationId;
        this.status = "PENDING";
    }

    public UUID getOperationId() { return operationId; }
    public String getStatus() { return status; }
}
```

```java
package com.example.multidb.orders;

import java.util.UUID;
import org.springframework.data.jpa.repository.JpaRepository;

public interface SalesOrderRepository
        extends JpaRepository<SalesOrder, UUID> {
}
```

### 4.3. Entity và repository của inventory

```java
package com.example.multidb.inventory;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;
import java.util.UUID;

@Entity
@Table(name = "stock_reservation")
public class StockReservation {

    @Id
    private UUID operationId;

    @Column(nullable = false)
    private String sku;

    @Column(nullable = false)
    private int quantity;

    @Version
    private Long revision;

    protected StockReservation() {
    }

    public StockReservation(UUID operationId, String sku, int quantity) {
        this.operationId = operationId;
        this.sku = sku;
        this.quantity = quantity;
    }

    public UUID getOperationId() { return operationId; }
    public String getSku() { return sku; }
    public int getQuantity() { return quantity; }
}
```

```java
package com.example.multidb.inventory;

import java.util.UUID;
import org.springframework.data.jpa.repository.JpaRepository;

public interface StockReservationRepository
        extends JpaRepository<StockReservation, UUID> {
}
```

`revision` kiểu wrapper khởi đầu là null giúp Spring Data nhận diện entity mới theo chiến lược version mặc định khi ID đã được ứng dụng cấp. Version của mỗi entity chỉ bảo vệ cập nhật tương ứng ở nguồn đó; nó không tạo optimistic lock chung cho cả use case hai database.

### 4.4. Điều khiển hai local transaction một cách tường minh

Dùng `TransactionTemplate` giúp nhìn rõ phạm vi từng manager mà không trộn thêm vấn đề self-invocation. Phương thức sau cố ý gây lỗi sau khi nguồn inventory đã commit:

```java
package com.example.multidb.service;

import com.example.multidb.inventory.StockReservation;
import com.example.multidb.inventory.StockReservationRepository;
import com.example.multidb.orders.SalesOrder;
import com.example.multidb.orders.SalesOrderRepository;
import java.util.UUID;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

@Service
public class LocalDualWriteDemo {

    private final SalesOrderRepository orders;
    private final StockReservationRepository reservations;
    private final TransactionTemplate ordersTx;
    private final TransactionTemplate inventoryTx;

    public LocalDualWriteDemo(
            SalesOrderRepository orders,
            StockReservationRepository reservations,
            @Qualifier("ordersTransactionManager")
                PlatformTransactionManager ordersManager,
            @Qualifier("inventoryTransactionManager")
                PlatformTransactionManager inventoryManager) {
        this.orders = orders;
        this.reservations = reservations;
        this.ordersTx = new TransactionTemplate(ordersManager);
        this.inventoryTx = new TransactionTemplate(inventoryManager);
    }

    public void demonstratePartialCommit(UUID operationId) {
        ordersTx.executeWithoutResult(orderStatus -> {
            orders.saveAndFlush(new SalesOrder(operationId));

            inventoryTx.executeWithoutResult(inventoryStatus -> {
                reservations.saveAndFlush(new StockReservation(
                    operationId, "SKU-17", 2));
            });

            throw new IllegalStateException(
                "Lỗi thực nghiệm sau commit inventory");
        });
    }
}
```

Gọi từ bên ngoài khi không có transaction bao ngoài. Hai template dùng manager khác nhau và hai tài nguyên cục bộ độc lập. Trình tự kỳ vọng:

```text
ordersTx bắt đầu
    |
    +-- Ghi đơn hàng vào A, chưa commit A
    |
    +-- inventoryTx bắt đầu
    |       |
    |       +-- Ghi giữ hàng vào B
    |       |
    |       +-- COMMIT B thành công
    |
    +-- Ném IllegalStateException
    |
    +-- ROLLBACK A
```

Sau lời gọi, đọc lại bằng transaction mới ở từng nguồn:

| Nguồn | Trạng thái kỳ vọng |
| --- | --- |
| Orders A | Không có đơn hàng với operation ID đó |
| Inventory B | Có bản ghi giữ hàng với operation ID đó |

Đây là kết quả đúng với phạm vi từng local transaction, nhưng không đáp ứng yêu cầu nguyên tử của toàn bộ use case. `saveAndFlush()` ở A chỉ giúp gửi SQL trong transaction A; nó không commit A và không tạo khả năng rollback một commit đã hoàn tất ở B.

Nếu đảo thứ tự để commit A trước rồi mới ghi B, hướng bất nhất cũng đảo lại: có thể có đơn hàng mà không có giữ hàng. Chọn bên commit trước không loại bỏ khoảng lỗi, chỉ chọn trạng thái từng phần có thể xuất hiện.

### 4.5. Dùng annotation không thay đổi bản chất này

Một service orders dùng `@Transactional("ordersTransactionManager")` gọi sang bean inventory có `@Transactional("inventoryTransactionManager")` cũng cần được hiểu theo manager và tài nguyên thực tế. Không suy rằng propagation `REQUIRED` khiến mọi manager tham gia vào một transaction toàn cục duy nhất.

`REQUIRED` có ý nghĩa trong cơ chế giao dịch được manager lựa chọn quản lý. Một giao dịch inventory cục bộ có thể hoàn tất độc lập dù lời gọi diễn ra giữa một giao dịch orders đang mở.

Khi điều tra, cần theo dõi manager, EMF, datasource và thời điểm commit, thay vì chỉ đếm có bao nhiêu annotation `@Transactional` xuất hiện trong chuỗi gọi.

## 5. Những cách thường bị hiểu nhầm là tạo tính nguyên tử

### 5.1. Bao thêm một annotation ở phương thức ngoài

```java
@Transactional("ordersTransactionManager")
public void placeOrder() {
    // Gọi repository của orders và inventory.
}
```

Annotation ngoài không tự thu nhận transaction của mọi repository vào một quyết định commit chung. Repository inventory được cấu hình manager riêng có thể vẫn mở và hoàn tất công việc của nguồn đó. Cần biết wiring của repository, không chỉ manager ở service ngoài.

### 5.2. Thêm rollbackFor hoặc gọi setRollbackOnly

`rollbackFor` thay đổi quy tắc đánh dấu rollback của giao dịch được áp dụng. `setRollbackOnly()` đánh dấu transaction tương ứng không được commit. Chúng không có khả năng quay ngược một transaction nguồn khác đã commit.

Nếu exception xảy ra trước khi B commit và chưa bị catch, cả hai đường có thể cùng rollback trong một ca chạy. Điều đó chưa chứng minh toàn bộ cơ chế nguyên tử: phải thử cả trường hợp B đã commit rồi A mới thất bại.

### 5.3. Dùng REQUIRES_NEW hoặc NESTED

`REQUIRES_NEW` chủ đích tạo ranh giới giao dịch độc lập phù hợp với manager, nên không phải cách ghép hai lần ghi thành một commit chung. Ngay cả với một datasource, một giao dịch mới đã commit có thể còn tồn tại khi giao dịch ngoài rollback.

`NESTED` liên quan đến cơ chế transaction lồng/savepoint khi manager và tài nguyên hỗ trợ. Một savepoint trên connection A không rollback được connection B đã commit. Cũng không nên mặc định JPA hỗ trợ toàn bộ semantics của nested transaction cho entity state.

### 5.4. Flush cả hai trước rồi mới commit

Flush có thể giúp phát hiện sớm một số lỗi SQL, nhưng một số kiểm tra hoặc lỗi kết nối vẫn có thể xuất hiện tại commit. Sau khi commit bên đầu thành công, commit bên sau vẫn có thể thất bại.

Một vòng lặp thủ công gọi `commit(A)` rồi `commit(B)` cũng có khoảng này. Đổi thứ tự commit, bắt exception hoặc cố rollback bên còn lại không làm nó trở thành một giao thức commit nguyên tử.

### 5.5. Khóa một đoạn code hoặc dùng cùng thread

`synchronized` có thể điều phối thread trong một tiến trình theo phạm vi khóa Java. Nó không giữ được ý định giao dịch khi tiến trình dừng và không phối hợp các instance khác hay commit của hai database.

Cùng một thread giúp hạ tầng gắn tài nguyên vào ngữ cảnh, nhưng không phải bằng chứng các tài nguyên có một coordinator chung. Tính nguyên tử phụ thuộc vào giao thức transaction, không phụ thuộc vào việc hai lệnh nằm sát nhau trong code.

## 6. Khi nào có thể dùng một giao dịch database duy nhất?

Trước khi chọn giải pháp phân tán, hãy kiểm tra dữ liệu có thật sự cần nằm ở hai tài nguyên độc lập hay không. Nếu hai bảng thuộc cùng một ranh giới nghiệp vụ và có thể đặt trong cùng database transaction, thiết kế một nguồn ghi có thể đơn giản hóa invariant đáng kể.

Một hệ quản trị có thể hỗ trợ cập nhật nhiều schema hoặc database trong cùng connection/transaction theo quy tắc riêng. Nhưng điều đó phải được xác minh với hệ quản trị, topology và cách ứng dụng lấy connection. Hai datasource cùng trỏ một server không tự đủ điều kiện.

Nếu dùng JPA và JDBC cùng một datasource, cần lấy connection qua cơ chế được manager hỗ trợ để chúng thực sự cùng tham gia. Tự mở connection mới bằng đường khác có thể tạo transaction riêng dù URL giống nhau.

Đừng tách dữ liệu thành hai nguồn chỉ để rồi kỳ vọng annotation ở tầng service khôi phục tất cả đặc tính của một database transaction. Ranh giới dữ liệu là một quyết định ảnh hưởng trực tiếp đến các yêu cầu nhất quán mà ứng dụng phải tự xử lý.

## 7. JTA/XA: phối hợp nhiều tài nguyên trong một giao dịch

Nếu yêu cầu đòi hỏi một quyết định commit chung và các tài nguyên hỗ trợ, JTA với XA là một hướng phối hợp. Spring yêu cầu pool/resource có khả năng XA, tích hợp với coordinator và EMF được cấu hình tham gia JTA. Chỉ thay tên bean manager chưa đủ. [Spring Framework: JPA với JTA](https://docs.spring.io/spring-framework/reference/6.2/data-access/orm/jpa.html)

Mô hình khái niệm:

```text
Một transaction JTA
        |
        v
Coordinator
        |
        +-- XA resource A
        |
        +-- XA resource B
```

Ở mức khái niệm, giao thức commit hai pha gồm giai đoạn các tài nguyên chuẩn bị và giai đoạn coordinator đưa ra quyết định commit/rollback. Các tài nguyên cùng tham gia vào quyết định đó, thay vì ứng dụng tự commit lần lượt hai local transaction.

Spring Boot có khả năng tích hợp môi trường JTA và nâng các thành phần được cấu hình phù hợp để tham gia transaction phân tán. Khả năng tự cấu hình cụ thể phụ thuộc phiên bản và môi trường triển khai; cần theo tài liệu của stack đang dùng. [Spring Boot: Distributed Transactions With JTA](https://docs.spring.io/spring-boot/reference/io/jta.html)

### 7.1. Điều phải xác minh với một cấu hình XA

- Tất cả tài nguyên bắt buộc có thật sự XA-capable và được enlist vào cùng transaction không?
- Repository và EMF có dùng chế độ JTA đúng không, hay một nguồn vẫn commit resource-local?
- Coordinator có lưu thông tin phục hồi cần thiết và có thể tiếp tục sau restart không?
- Hệ thống xử lý transaction đang chờ quyết định, timeout và sự cố coordinator thế nào?
- Phạm vi được phối hợp có bao gồm toàn bộ tác dụng phụ cần bảo vệ không?

Các điểm này thuộc khả năng vận hành của giải pháp, không phải một danh sách cấu hình có thể suy ra từ `@Transactional`.

### 7.2. XA không làm mọi giới hạn khác biến mất

Tài nguyên có thể giữ khóa hoặc trạng thái chuẩn bị trong lúc chờ quyết định, ảnh hưởng khả năng phục vụ khi có sự cố. Cần kiểm thử phục hồi, không chỉ đường tất cả thành công. Các tình trạng chưa rõ kết quả hoặc xử lý ngoại lệ của coordinator cũng phải được nhận diện trong vận hành.

JTA/XA cũng không tự bao phủ một HTTP API bất kỳ, email đã gửi hoặc file đã ghi. Một giao thức commit chung cho A và B không có nghĩa mọi thứ được gọi trong method đều là một tài nguyên tham gia.

Ngoài ra, nguyên tử và cô lập là hai thuộc tính khác nhau. Không suy từ “cùng một quyết định commit” rằng mọi hệ thống đọc bên ngoài có một snapshot toàn cục theo bất kỳ kiểu truy vấn nào. Yêu cầu đọc và isolation vẫn cần thiết kế theo stack cụ thể.

## 8. Nhất quán cuối cùng: thừa nhận nhiều commit và quản lý tiến trình

Nếu dữ liệu cần ở các nguồn độc lập và không chọn một transaction phân tán, có thể tổ chức use case thành nhiều bước có trạng thái. Đây là thay đổi hợp đồng nghiệp vụ: có thể tồn tại trạng thái trung gian, nhưng hệ thống phải có cách hoàn tất, thử lại hoặc bù.

Ví dụ đơn hàng đi qua các trạng thái:

```text
PENDING_STOCK
      |
      +-- Giữ hàng thành công --> CONFIRMED
      |
      +-- Không đủ hàng ------> REJECTED
      |
      +-- Chưa rõ kết quả ----> Chờ xác minh / thử lại có kiểm soát
```

API không nên trả “đã xác nhận” khi mới chỉ commit đơn `PENDING_STOCK`. Người dùng và các thành phần phía sau cần hiểu trạng thái đang chờ và điều kiện để chuyển sang bước kế tiếp.

### 8.1. Lưu ý định bằng outbox ở nguồn khởi tạo

Một thiết kế có thể ghi cùng transaction A:

```text
Database A, transaction cục bộ
    |
    +-- INSERT đơn hàng PENDING_STOCK
    |
    +-- INSERT yêu cầu giữ hàng vào outbox
    |
    v
Commit cùng nhau
```

Worker hoặc relay đọc yêu cầu đã commit rồi gửi đến bên inventory. B xử lý bằng transaction cục bộ của B và ghi kết quả theo hợp đồng. Kết quả được chuyển về A để cập nhật đơn.

Outbox bảo vệ việc lưu dữ liệu và ý định phát trong cùng nguồn A. Nó không biến cập nhật B thành một phần của transaction A. Khoảng giữa commit A và xử lý B vẫn tồn tại, nhưng trở thành một trạng thái có dữ liệu để phục hồi thay vì một bước chỉ nằm trên call stack.

Một sự kiện chỉ tồn tại trong bộ nhớ hoặc callback `AFTER_COMMIT` không tự thay thế bản ghi outbox. Tiến trình có thể dừng sau commit nhưng trước callback. Nếu ý định bắt buộc phải tồn tại cùng đơn hàng, nó cần được ghi trong transaction khởi tạo.

### 8.2. Xử lý lặp bằng khóa nghiệp vụ ổn định

Relay có thể gửi thành công rồi dừng trước khi đánh dấu hoàn tất. Khi phục hồi, cùng yêu cầu có thể được gửi lại. Inventory cần một cách nhận diện rằng yêu cầu giữ hàng cho operation đó đã được xử lý.

`operationId` trong ví dụ là một điểm khởi đầu cho việc đối chiếu. Một thiết kế thực tế phải xác định khóa theo nghiệp vụ: một operation có một lần giữ hàng, nhiều dòng giữ hàng hay nhiều lần điều chỉnh? Ràng buộc duy nhất phải phản ánh đúng phạm vi đó.

Khi lưu dấu đã xử lý và thay đổi tồn kho cùng ở B, cần để chúng commit nguyên tử trong transaction B. Nếu đánh dấu thành công trước rồi mới giữ hàng bằng một transaction khác, sự cố giữa hai bước vẫn có thể làm mất công việc.

Retry phải giữ nguyên khóa của cùng một ý định xử lý. Tạo UUID mới cho mỗi lần gửi lại sẽ khiến cơ chế phát hiện lặp theo UUID cũ không còn tác dụng.

### 8.3. Timeout không chứng minh rollback ở nguồn kia

Giả sử B đã commit nhưng response về A bị mất. A thấy timeout; B có thể đã giữ hàng. Thử lại không có idempotency có thể giữ hàng hai lần. Bù ngay mà không xác minh có thể hủy một kết quả vẫn đang cần dùng.

Cần có cách truy vấn hoặc xử lý lại theo operation ID để xác định kết quả. Trạng thái `UNKNOWN` hoặc `PENDING_CONFIRMATION` có thể trung thực hơn một trạng thái thất bại chắc chắn khi chưa có bằng chứng.

Lỗi kết nối ở thời điểm commit cũng cần được phân biệt với lỗi được database xác nhận rollback. Exception trong ứng dụng không phải lúc nào cũng cho biết kết quả cuối cùng ở tài nguyên từ xa.

## 9. Bù nghiệp vụ khác rollback database

Trong thực nghiệm, B đã commit giữ hàng nhưng A rollback đơn hàng. Một hành động bù có thể là giải phóng lần giữ hàng đó bằng một transaction mới ở B.

```text
B đã commit RESERVATION_CREATED
        |
        v
Quy trình xác định cần hủy
        |
        v
Transaction mới ở B: RESERVATION_RELEASED
```

Đây không phải quay lại transaction B cũ. Các tiến trình khác có thể đã đọc bản ghi hoặc thực hiện bước tiếp theo. Hành động bù phải kiểm tra trạng thái hiện tại và quy tắc nghiệp vụ.

Ví dụ, nếu hàng đã chuyển sang giao thực tế, xóa một dòng giữ hàng không đồng nghĩa đã khôi phục toàn bộ trạng thái ban đầu. Có thể cần một quy trình khác. Dùng từ “rollback” cho mọi thao tác bù dễ che khuất sự khác nhau này.

Bản thân bù cũng có thể timeout hoặc thất bại. Vì vậy, thiết kế cần lưu trạng thái chờ bù, thử lại có idempotency và có đường xử lý những trường hợp không thể tự hoàn tất. Một khối `catch` gọi hàm hoàn tác đúng một lần không đủ để bảo đảm phục hồi sau crash.

Nếu dùng saga để điều phối chuỗi bước, cần mô tả:

- Bước nào commit ở nguồn nào và tạo trạng thái gì.
- Điều kiện tiến tiếp, dừng hoặc chuyển sang bù.
- Khóa nhận diện để retry không tạo tác dụng phụ lặp.
- Trạng thái bền vững giúp tiếp tục sau restart.
- Quy tắc khi một kết quả đến muộn sau khi đã bắt đầu bù.

Saga không cung cấp cùng semantics với một transaction database toàn cục. Nó quản lý một quy trình nhiều transaction và các trạng thái quan sát được giữa chúng.

## 10. Chọn giải pháp từ invariant, không từ annotation

| Yêu cầu hoặc điều kiện | Hướng có thể cân nhắc | Giới hạn cần nhìn rõ |
| --- | --- | --- |
| Các bảng có thể cùng một transaction database | Đặt cùng ranh giới nguồn ghi và manager phù hợp | Xác minh connection và khả năng hệ quản trị |
| Bắt buộc commit chung, tài nguyên hỗ trợ và có năng lực vận hành | JTA/XA với coordinator | Chi phí phối hợp, trạng thái chờ và phục hồi |
| Chấp nhận trạng thái chờ, cần phục hồi qua nhiều nguồn | Outbox và quy trình xử lý có trạng thái | Không có nguyên tử tức thời giữa A và B |
| Nhiều bước có thể cần đảo tác dụng nghiệp vụ | Saga và thao tác bù | Bù có semantics riêng và có thể thất bại |
| Dữ liệu thứ hai là bản sao có thể dựng lại | Một nguồn chuẩn, đồng bộ hoặc xây dựng lại bản sao | Độ trễ và chất lượng dữ liệu đọc phải được nêu rõ |

Một bản sao phục vụ tìm kiếm hoặc báo cáo không nhất thiết cần commit cùng nguồn chuẩn. Nhưng nếu nguồn thứ hai quyết định một invariant bắt buộc, không được bỏ qua lỗi của nó rồi coi use case đã thành công đầy đủ.

Cần hỏi rõ người sử dụng hệ thống cần nhìn thấy gì trong lúc chờ. Nếu dữ liệu A được dùng để xuất hàng ngay, trạng thái `PENDING_STOCK` phải ngăn đường xuất hàng trước khi có xác nhận đúng. Chỉ thêm một trường trạng thái nhưng các consumer vẫn bỏ qua nó thì invariant chưa được bảo vệ.

## 11. Kiểm thử tính nguyên tử bằng các trạng thái lưu thực tế

### 11.1. Đọc mỗi nguồn bằng transaction mới

Không dùng dữ liệu còn trong persistence context của thao tác thất bại để kết luận trạng thái database. Sau khi ranh giới ghi đã kết thúc, mở transaction mới với đúng manager cho từng nguồn và đọc lại.

Test cũng không nên mở sẵn một transaction bao ngoài làm thay đổi phạm vi của ví dụ. `@DataJpaTest`, một annotation `@Transactional` trên test hoặc việc thay datasource tự động có thể khiến bối cảnh khác cấu hình hai nguồn muốn kiểm tra.

### 11.2. Test tái hiện commit từng phần

Test dưới đây cần ứng dụng thực hành đã cấu hình hai EMF, hai manager và các bean của ví dụ. Class không gắn `@Transactional` ở lớp hoặc phương thức.

```java
package com.example.multidb;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import com.example.multidb.inventory.StockReservationRepository;
import com.example.multidb.orders.SalesOrderRepository;
import com.example.multidb.service.LocalDualWriteDemo;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

@SpringBootTest
class MultipleSourcesAtomicityTest {

    @Autowired LocalDualWriteDemo demo;
    @Autowired SalesOrderRepository orders;
    @Autowired StockReservationRepository reservations;

    @Autowired
    @Qualifier("ordersTransactionManager")
    PlatformTransactionManager ordersManager;

    @Autowired
    @Qualifier("inventoryTransactionManager")
    PlatformTransactionManager inventoryManager;

    @Test
    void inventoryCommitSurvivesOrdersRollback() {
        UUID operationId = UUID.randomUUID();
        TransactionTemplate ordersTx = new TransactionTemplate(ordersManager);
        TransactionTemplate inventoryTx =
            new TransactionTemplate(inventoryManager);

        try {
            assertThatThrownBy(() -> demo.demonstratePartialCommit(operationId))
                .isInstanceOf(IllegalStateException.class);

            Boolean orderExists = ordersTx.execute(status ->
                orders.existsById(operationId));
            Boolean reservationExists = inventoryTx.execute(status ->
                reservations.existsById(operationId));

            assertThat(orderExists).isFalse();
            assertThat(reservationExists).isTrue();
        } finally {
            inventoryTx.executeWithoutResult(status ->
                reservations.deleteById(operationId));
            ordersTx.executeWithoutResult(status ->
                orders.deleteById(operationId));
        }
    }
}
```

Phần `finally` dọn fixture bằng transaction riêng của từng nguồn, không phải một thuật toán bù dùng cho sản phẩm. Kết quả mong đợi của test là chứng minh giới hạn của hai local transaction, không phải xác nhận hệ thống đã đáp ứng invariant của đặt hàng.

Nếu test bất ngờ thấy cả hai dòng rollback, cần kiểm tra môi trường có thực sự dùng hai local manager độc lập không, có transaction test bao ngoài không và hai repository có bị gắn nhầm vào một EMF không. Một test chạy trên cấu hình đơn giản hóa sai topology không chứng minh hành vi của triển khai thật.

### 11.3. Ma trận lỗi quan trọng

| Điểm gây lỗi | Điều cần kiểm tra ở thiết kế local transaction |
| --- | --- |
| A lỗi trước khi gọi B | Không có thay đổi B ngoài dự kiến |
| B lỗi trước commit và exception thoát ra | A và B có kết quả rollback phù hợp với từng ranh giới |
| B commit xong, A ném lỗi | B có thể còn dữ liệu dù A rollback |
| A commit xong, B mới lỗi | A có thể còn dữ liệu dù B không hoàn tất |
| Mất phản hồi từ B sau commit | Không kết luận B chưa xử lý chỉ từ timeout |
| Tiến trình dừng giữa hai bước | Có dữ liệu nào để phục hồi tiến trình không? |
| Retry cùng operation | Không tạo thêm tác dụng phụ ngoài hợp đồng |
| Bù gặp lỗi hoặc chạy lại | Trạng thái và hành động bù có thể tiếp tục an toàn |

Với JTA/XA, thay các kỳ vọng theo hợp đồng coordinator và phải có ca kiểm tra phục hồi sau lỗi tài nguyên/coordinator. Chỉ chạy một test tất cả thành công không xác nhận cấu hình tài nguyên đã thực sự tham gia transaction chung.

Với outbox, kiểm tra cả tính nguyên tử ở A giữa dữ liệu nghiệp vụ và outbox, rồi kiểm tra độc lập relay, xử lý lặp ở B và áp dụng kết quả về A. Không gọi toàn bộ quy trình là một transaction chỉ vì nó được khởi tạo bởi một request.

### 11.4. Exception giả lập và lỗi commit là hai mức kiểm thử

Ném exception sau B như ví dụ là cách có kiểm soát để tái hiện trạng thái từng phần. Nó chưa bao phủ mọi lỗi ở thời điểm commit, lỗi mạng hoặc tiến trình bị dừng.

Khi đánh giá cơ chế phục hồi, cần thử đúng tình huống cần bảo đảm trên stack đại diện. Một cơ chế bắt exception trong Java có thể hoạt động khi thread còn sống nhưng không được chạy khi tiến trình bị dừng đột ngột.

## 12. Theo dõi vận hành và tự kiểm tra thiết kế

Dùng operation ID để liên kết các bước trên A, B, relay và thao tác bù. Phân biệt trạng thái bắt đầu, commit được xác nhận, kết quả chưa rõ, chờ thử lại và hoàn tất. Không ghi một dòng log “đã rollback toàn bộ” khi thực tế mới chỉ rollback transaction orders.

Với quy trình nhiều commit, cần quan sát thời gian ở trạng thái chờ, số lần thử và các trường hợp chờ bù hoặc cần xác minh. Log hữu ích cho chẩn đoán nhưng không tự thay cho trạng thái tiến trình bền vững mà worker có thể tiếp tục.

Những câu hỏi sau giúp kiểm tra một thiết kế nhiều nguồn:

1. Invariant nghiệp vụ cụ thể cần giữ là gì, và nó trải qua những tài nguyên nào?
2. Mỗi repository đang dùng EMF và manager nào?
3. Có bằng chứng các tài nguyên cùng tham gia một transaction, hay chỉ có cùng một phương thức Java?
4. Nếu nguồn đầu đã commit rồi nguồn sau lỗi, trạng thái nào sẽ tồn tại?
5. Vì sao `rollbackFor`, `setRollbackOnly()` hoặc `flush()` không đảo được commit đã hoàn tất ở nguồn khác?
6. Nếu dùng XA, coordinator phục hồi quyết định sau restart từ đâu?
7. Nếu dùng outbox, bản ghi ý định có commit cùng dữ liệu nguồn không?
8. Nếu timeout xảy ra, hệ thống xác định kết quả ở nguồn kia bằng cách nào?
9. Khóa nào giữ ổn định để retry không tạo giữ hàng hoặc tác dụng phụ lặp?
10. Thao tác bù có thể thất bại hoặc đến muộn thì tiến trình sẽ ở trạng thái gì?
11. Test có đọc lại từng nguồn bằng context mới và đúng manager không?
12. API đang hứa hoàn tất tức thời hay chỉ chấp nhận một công việc đang chờ?

Giới hạn quan trọng là ranh giới tài nguyên. Hai local transaction bảo vệ hai phạm vi cục bộ; cấu hình đúng nhiều datasource không tự mở rộng tính nguyên tử sang toàn bộ use case. Muốn bảo đảm mạnh hơn, cần chọn một transaction chung được hỗ trợ hoặc thiết kế rõ tiến trình nhiều commit với dữ liệu phục hồi, xử lý lặp và bù phù hợp.
