# readOnly là gợi ý tối ưu và giới hạn bảo vệ dữ liệu

Một API tra cứu sản phẩm được gắn `@Transactional(readOnly = true)`. Trong quá trình sửa mã, lập trình viên vô tình gọi setter trên entity vừa tải. Có ba kết quả dễ gây hiểu nhầm: object trả về đã đổi nhưng database vẫn giữ giá trị cũ; một lệnh cập nhật bị database từ chối; hoặc một đường ghi khác vẫn chạy được. Những kết quả này có thể xuất hiện trên các cấu hình khác nhau mà không làm thay đổi ý nghĩa cơ bản của annotation.

Trong Spring, `readOnly` diễn đạt ý định của đơn vị công việc và cung cấp thông tin để hạ tầng giao dịch tối ưu. Nó không tạo một hợp đồng chung rằng mọi thao tác ghi phải ném exception. Transaction manager không hỗ trợ thuộc tính này có thể bỏ qua nó. [Spring Framework: hợp đồng readOnly](https://docs.spring.io/spring-framework/docs/6.2.16/javadoc-api/org/springframework/transaction/annotation/Transactional.html#readOnly())

Bài học này đặt thuộc tính đó trong tầng truy cập dữ liệu của Spring Data JPA: cách chọn ranh giới đọc, ảnh hưởng đến Hibernate, tương tác với giao dịch bên ngoài và cách xác minh giới hạn bảo vệ dữ liệu. Ví dụ dùng Java 17 trở lên, Spring Framework 6.2, Spring Data JPA 3.5 và Hibernate ORM 6.6; mã entity sử dụng `jakarta.persistence`. Khi dùng phiên bản hoặc provider khác, cần kiểm tra lại phần tích hợp thay vì giả định toàn bộ cơ chế tối ưu giống nhau.

## 1. Một cờ, nhiều lớp xử lý

Không nên gom tất cả khái niệm “chỉ đọc” thành một cơ chế duy nhất:

| Lớp | Ý nghĩa cần phân biệt | Điều lớp đó chưa chứng minh |
| --- | --- | --- |
| Spring transaction | Đơn vị công việc được khai báo với ý định đọc | Database đã từ chối mọi lệnh ghi |
| Hibernate Session | Cách quản lý entity, dirty checking và flush | Java object trở thành bất biến |
| JDBC connection | Trạng thái được yêu cầu trên connection | Mọi driver xử lý yêu cầu giống nhau |
| Database transaction | Chế độ truy cập được hệ quản trị thực thi | Người gọi API đã có quyền nghiệp vụ phù hợp |
| Phân quyền | Ai được phép xem hoặc sửa loại dữ liệu nào | Truy vấn đã tối ưu về bộ nhớ, CPU |

Một ví dụ quan trọng là `TransactionSynchronizationManager.isCurrentTransactionReadOnly()`. Giá trị `true` mô tả ngữ cảnh giao dịch Spring đang quan sát. Nó không phải kết quả kiểm tra quyền `UPDATE` của tài khoản database.

Luồng khái niệm khi một phương thức được gọi qua proxy:

```text
Caller
  |
  v
Spring proxy đọc thuộc tính @Transactional
  |
  v
Transaction manager tạo mới hoặc tham gia giao dịch
  |
  +-- Tích hợp JPA có thể chuẩn bị EntityManager/Session
  |
  +-- Tích hợp JDBC có thể chuẩn bị connection
                              |
                              v
                       Driver và database
```

Đây là các điểm có thể xử lý cờ, không phải cam kết rằng mọi manager đều làm đủ các bước. Nếu phương thức tham gia giao dịch đã có, đặc tính của giao dịch bên ngoài còn có thể quyết định chế độ thực tế.

Khi điều tra một sự cố, hãy hỏi theo thứ tự: giao dịch được mở ở đâu, provider đã nhận cấu hình gì, SQL nào được gửi xuống, và database đã xử lý SQL đó thế nào. Đọc annotation ở phương thức cuối cùng trong chuỗi gọi chưa đủ.

## 2. Tối ưu của Hibernate liên quan đến điều gì?

### 2.1. Chi phí của entity được quản lý

Ở luồng cập nhật thông thường, JPA provider quản lý entity trong persistence context. Sau khi ứng dụng đổi trạng thái entity, provider có thể phát hiện thay đổi và tạo SQL khi flush. Hoạt động so sánh trạng thái, giữ thông tin phục vụ dirty checking và duyệt các entity đang quản lý có thể có chi phí đáng kể nếu tải nhiều dữ liệu.

Một tác vụ chỉ lấy dữ liệu để hiển thị không nhất thiết cần toàn bộ công việc chuẩn bị cho cập nhật đó. Với Hibernate, Spring Data JPA mô tả việc dùng flush mode `MANUAL` trong giao dịch chỉ đọc để giảm công việc liên quan đến đồng bộ và dirty checking. [Spring Data JPA 3.5: Transactionality](https://docs.spring.io/spring-data/jpa/reference/3.5/jpa/transactions.html)

Tuy nhiên, cần tách hai quyết định:

- Flush mode điều khiển thời điểm Hibernate tự đồng bộ thay đổi đang chờ.
- Trạng thái read-only của entity điều khiển việc theo dõi thay đổi của entity theo cơ chế Hibernate.

Hibernate có API đặt mặc định tải entity ở chế độ read-only và đặt trạng thái read-only cho từng entity. Các entity ở trạng thái đó có thể tránh dirty checking và snapshot phục vụ thao tác này. Object vẫn là object Java và vẫn có thể nhận lời gọi setter. [Hibernate ORM 6.6: Session](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/Session.html)

Tích hợp Spring với Hibernate có thể sử dụng các cơ chế này cùng nhau. Phạm vi áp dụng còn liên quan đến cách EntityManager được tạo, thời điểm tải entity và cấu hình tích hợp. Đặc biệt, không nên suy luận rằng mọi entity đã có trong một persistence context từ trước đều tự thay đổi trạng thái chỉ vì gọi thêm một phương thức được đánh dấu đọc.

### 2.2. Giá trị trong bộ nhớ khác với dữ liệu đã lưu

Xét ví dụ cố ý khai báo sai mục đích:

```java
@Transactional(readOnly = true)
public String tryRename(long productId) {
    Product product = repository.findById(productId).orElseThrow();
    product.rename("Tên dùng thử");
    return product.getName();
}
```

Lời gọi `rename()` có thể thay đổi field `name`. Phương thức sau đó có thể trả về `Tên dùng thử` dù database chưa đổi. Muốn biết dữ liệu đã lưu hay chưa, phải phân biệt ba bằng chứng:

1. Trạng thái object trong bộ nhớ.
2. Câu SQL thực sự được gửi trong giao dịch.
3. Dữ liệu đọc lại sau khi giao dịch kết thúc bằng một persistence context mới.

Không dùng hành vi “đổi entity nhưng không flush” để xây dựng chức năng xem trước. Với xem trước, hãy tính toán tên hiển thị trong DTO hoặc một object riêng. Khi đó, ý định không lưu dữ liệu được thể hiện bởi cấu trúc chương trình, không phụ thuộc vào một chi tiết tối ưu của provider.

### 2.3. Điều readOnly không tối ưu giúp

Thuộc tính này không tự thêm index, giảm dữ liệu trả về hay sửa N+1. Nếu một báo cáo tải hàng trăm nghìn entity chỉ để lấy ba cột, cần xem xét projection, phân trang và thiết kế truy vấn cùng với ranh giới giao dịch.

Với một truy vấn khóa chính rất nhỏ, thời gian mạng hoặc database có thể chiếm phần lớn độ trễ; việc giảm dirty checking không nhất thiết tạo ra khác biệt nhìn thấy được. Với truy vấn lớn, bộ nhớ và chi phí quản lý entity có thể quan trọng hơn. Kết luận cần dựa trên dữ liệu đo đại diện cho tải thực tế.

## 3. Một service đọc và ghi được khai báo rõ ràng

Ví dụ quản lý danh mục sản phẩm dưới đây sử dụng DTO cho tra cứu và entity cho cập nhật. Các public type thuộc package `com.example.catalog`, mỗi type đặt trong file Java tương ứng khi áp dụng vào dự án.

### 3.1. Entity và dữ liệu trả về

```java
package com.example.catalog;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import java.math.BigDecimal;

@Entity
@Table(name = "catalog_product")
public class Product {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, unique = true)
    private String sku;

    @Column(nullable = false)
    private String name;

    @Column(nullable = false, precision = 19, scale = 2)
    private BigDecimal price;

    protected Product() {
    }

    public Product(String sku, String name, BigDecimal price) {
        this.sku = sku;
        this.name = name;
        this.price = price;
    }

    public Long getId() {
        return id;
    }

    public String getSku() {
        return sku;
    }

    public String getName() {
        return name;
    }

    public BigDecimal getPrice() {
        return price;
    }

    public void rename(String newName) {
        if (newName == null || newName.isBlank()) {
            throw new IllegalArgumentException("Tên sản phẩm không được rỗng");
        }
        name = newName;
    }
}
```

```java
package com.example.catalog;

import java.math.BigDecimal;

public record ProductView(Long id, String sku,
                          String name, BigDecimal price) {
}
```

DTO này chỉ chứa giá trị cần cho màn hình. Caller không nhận một entity quản lý để tiếp tục sửa field hoặc truy cập quan hệ lazy. Quyết định trả DTO giúp biểu đạt giao diện đọc; bản thân DTO cũng không phải một cơ chế phân quyền database.

### 3.2. Repository

```java
package com.example.catalog;

import java.util.Optional;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface ProductRepository extends JpaRepository<Product, Long> {

    @Query("""
            select new com.example.catalog.ProductView(
                p.id, p.sku, p.name, p.price
            )
            from Product p
            where p.id = :id
            """)
    Optional<ProductView> findViewById(@Param("id") long id);
}
```

### 3.3. Mặc định đọc ở lớp, thao tác ghi khai báo tại phương thức

```java
package com.example.catalog;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
@Transactional(readOnly = true)
public class ProductService {

    private final ProductRepository repository;

    public ProductService(ProductRepository repository) {
        this.repository = repository;
    }

    public ProductView findView(long id) {
        return repository.findViewById(id)
            .orElseThrow(() -> new IllegalArgumentException(
                "Không tìm thấy sản phẩm: " + id));
    }

    @Transactional(readOnly = false)
    public void rename(long id, String newName) {
        Product product = repository.findById(id)
            .orElseThrow(() -> new IllegalArgumentException(
                "Không tìm thấy sản phẩm: " + id));
        product.rename(newName);
    }
}
```

Giả định caller là bean khác, gọi qua Spring proxy và chưa mở giao dịch. `findView()` nhận ý định chỉ đọc từ annotation ở lớp; `rename()` có khai báo riêng cho phép ghi. Entity được tìm và thay đổi trong cùng giao dịch ghi, nên ví dụ dựa vào dirty checking khi giao dịch đồng bộ trạng thái. Không cần gọi `save()` chỉ để khiến một entity đang managed trở thành managed lần nữa.

Nếu nhóm thấy mặc định ở lớp dễ khiến phương thức ghi mới bị bỏ sót annotation, có thể tách `ProductQueryService` và `ProductCommandService`. Cách tách này giúp đọc mã, nhưng vẫn phải xem giao dịch của caller để biết đặc tính thực tế.

Không gọi `rename()` từ một phương thức chỉ đọc bên trong chính `ProductService` rồi kỳ vọng annotation của `rename()` thay đổi giao dịch. Với cơ chế proxy thông thường, lời gọi nội bộ không đi qua transaction interceptor lần nữa. Đặt ranh giới ở public service được bean khác gọi và phù hợp với đơn vị công việc nghiệp vụ.

## 4. Repository không quyết định toàn bộ giao dịch của use case

Các phương thức CRUD đọc được kế thừa từ phần triển khai mặc định của Spring Data JPA có cấu hình giao dịch chỉ đọc; những phương thức CRUD khác dùng cấu hình giao dịch thông thường. Query method tự khai báo không tự có cùng cấu hình chỉ vì tên bắt đầu bằng `find`. [Spring Data JPA: cấu hình giao dịch repository](https://docs.spring.io/spring-data/jpa/reference/3.5/jpa/transactions.html)

Trong ví dụ trên, `findViewById()` chạy trong giao dịch của service. Ranh giới service có ý nghĩa là toàn bộ thao tác tra cứu cho một yêu cầu ứng dụng. Nếu sau này cần gọi hai repository để tạo DTO, service vẫn là nơi mô tả đơn vị công việc chung.

Ngược lại, việc đọc một annotation ở repository không đủ để biết giao dịch hiện tại cho phép ghi hay chỉ đọc. Một giao dịch bên ngoài có thể đã được mở trước khi gọi repository. Đây là lý do cần lần theo caller khi có sự cố “đã gắn readOnly nhưng vẫn cập nhật được”.

## 5. Giao dịch bên ngoài có thể quyết định chế độ thực tế

### 5.1. REQUIRED tham gia giao dịch đang có

Mặc định `@Transactional` dùng propagation `REQUIRED`: khi đã có giao dịch phù hợp, phương thức tham gia giao dịch đó. Trong chế độ mặc định, các thuộc tính cục bộ như read-only không tự thay đổi đặc tính của giao dịch vật lý đang tồn tại. [Spring Framework 6.2: Transaction Propagation](https://docs.spring.io/spring-framework/reference/6.2/data-access/transaction/declarative/tx-propagation.html)

Giả sử hai service là hai bean khác nhau và lời gọi đi qua proxy:

```java
@Service
public class CheckoutService {

    private final ProductService products;

    public CheckoutService(ProductService products) {
        this.products = products;
    }

    @Transactional
    public ProductView prepareCheckout(long productId) {
        return products.findView(productId);
    }
}
```

Giao dịch ngoài của `prepareCheckout()` cho phép ghi. `findView()` tham gia giao dịch đó; annotation chỉ đọc ở `ProductService` không tạo ra một giao dịch vật lý chỉ đọc mới. Nếu use case cần vừa đọc thông tin vừa tạo đơn hàng, một giao dịch ngoài cho phép ghi có thể chính là thiết kế phù hợp.

Bây giờ đảo chiều:

```java
@Transactional(readOnly = true)
public void inspectAndRename(long productId) {
    products.rename(productId, "Tên mới");
}
```

`rename()` có `readOnly = false`, nhưng vẫn dùng `REQUIRED`. Nó không tự nâng cấp giao dịch ngoài đang chỉ đọc. Kết quả ghi có thể không đúng kỳ vọng hoặc bị từ chối tùy cấu hình. Hướng xử lý là xem lại use case này có phải đơn vị công việc ghi hay không, thay vì cho rằng annotation gần câu setter nhất sẽ thắng.

| Trạng thái trước lời gọi | Thuộc tính của phương thức REQUIRED | Ý nghĩa khi tham gia hoặc tạo giao dịch |
| --- | --- | --- |
| Chưa có giao dịch | `readOnly = true` | Tạo mới với ý định chỉ đọc |
| Chưa có giao dịch | `readOnly = false` | Tạo mới cho phép ghi |
| Có giao dịch ghi | `readOnly = true` | Tham gia giao dịch ghi đang có |
| Có giao dịch chỉ đọc | `readOnly = false` | Không tự chuyển giao dịch ngoài thành ghi |

Bảng giả định transaction manager thông thường, không có cấu hình bổ sung từ chối việc tham gia. Nếu một phương thức không được intercept, ngay cả khai báo trong bảng cũng có thể chưa được áp dụng.

### 5.2. Phát hiện khai báo không nhất quán

Hạ tầng transaction của Spring có tùy chọn `validateExistingTransaction`. Khi manager hỗ trợ và được bật kiểm tra phù hợp, việc yêu cầu ghi nhưng tham gia giao dịch chỉ đọc có thể bị phát hiện thay vì chấp nhận âm thầm. Đây là cách phát hiện mâu thuẫn giữa các khai báo giao dịch, không biến annotation thành cơ chế cấp quyền dữ liệu. [Spring Framework: kiểm tra giao dịch hiện có](https://docs.spring.io/spring-framework/reference/6.2/data-access/transaction/declarative/tx-propagation.html)

Cần cấu hình đúng transaction manager thực sự phục vụ JPA datasource. Nếu ứng dụng có nhiều manager, thay đổi một manager không được chọn sẽ không ảnh hưởng luồng cần kiểm tra.

`REQUIRES_NEW` cho phép giao dịch độc lập nhưng thay đổi ranh giới commit/rollback và cần tài nguyên riêng. Ví dụ, một cập nhật ở giao dịch mới có thể commit dù công việc ngoài thất bại sau đó. Chỉ dùng khi nghiệp vụ cần sự độc lập này; không dùng như một mẹo chữa mọi trường hợp khai báo `readOnly` sai chỗ.

## 6. Giảm dirty checking không đồng nghĩa chặn mọi đường ghi

### 6.1. Entity mutation và bulk DML khác nhau

Thay đổi entity được quản lý thường đi qua cơ chế đồng bộ trạng thái:

```java
Product product = entityManager.find(Product.class, productId);
product.rename("Tên mới");
```

Đường này phụ thuộc vào việc provider theo dõi entity và tạo SQL cập nhật khi đồng bộ. Một tối ưu tác động đến flush hoặc dirty checking có thể ảnh hưởng trực tiếp đến kết quả.

Bulk JPQL yêu cầu thực hiện DML mà không cần gọi setter trên từng entity:

```java
int affected = entityManager.createQuery("""
        update Product p
        set p.name = :name
        where p.id = :id
        """)
    .setParameter("name", "Tên mới")
    .setParameter("id", productId)
    .executeUpdate();
```

Nếu chạy thử trong giao dịch chỉ đọc, database có thể từ chối hoặc có thể cho phép tùy cách chế độ chỉ đọc được áp dụng. Không thể suy ra kết quả của bulk DML từ việc setter trong một thí nghiệm khác không sinh SQL.

Native SQL, JDBC trực tiếp và các routine database cũng có đường thực thi cần kiểm tra riêng. Với bulk DML, còn phải chú ý persistence context: entity đã tải trước đó có thể không phản ánh giá trị đã được lệnh DML thay đổi. Một lần `find()` trong cùng context không bảo đảm là lần đọc database mới.

Các ví dụ cố tình ghi trong phạm vi chỉ đọc chỉ phục vụ quan sát cơ chế trên dữ liệu thử nghiệm. Trong mã nghiệp vụ, thao tác sửa dữ liệu phải nằm ở ranh giới giao dịch ghi phù hợp.

### 6.2. save và flush không sửa được ý định khai báo sai

Một entity đang managed trong giao dịch ghi có thể được cập nhật thông qua dirty checking mà không cần gọi lại `save()`. Ngược lại, gọi `save()` không có nghĩa transaction vật lý đang chỉ đọc được tự đổi thành ghi.

Thêm `saveAndFlush()` hoặc `entityManager.flush()` cũng không phải một giải pháp tổng quát. Nếu database đã thực thi chế độ chỉ đọc, lệnh ghi có thể bị từ chối. Nếu entity được tải ở trạng thái read-only và thay đổi field không được theo dõi, explicit flush cũng không có nghĩa mọi setter trước đó đều được chuyển thành SQL.

Cần sửa ranh giới giao dịch trước, rồi xác minh việc lưu sau commit. Đừng xây dựng luồng cập nhật phụ thuộc vào việc một kiểu ghi cụ thể tình cờ đi qua một cấu hình chỉ đọc.

### 6.3. Không có exception chưa phải thành công nghiệp vụ

| Kết quả quan sát | Kết luận phù hợp |
| --- | --- |
| Hàm trả về tên mới | Object hoặc DTO trả về chứa tên mới |
| Không thấy `UPDATE` | Đường chạy quan sát được chưa gửi câu cập nhật đó |
| Lệnh DML bị database từ chối | Database thực thi một giới hạn trên giao dịch hoặc tài khoản đang thử |
| Giao dịch kết thúc không lỗi | Chưa đủ để chứng minh một thay đổi cụ thể đã được lưu |
| Đọc mới sau commit thấy tên mới | Có bằng chứng dữ liệu cập nhật đã được lưu trong bối cảnh thử nghiệm |

Một phép thử đáng tin cậy cần gắn quan sát với đúng kết luận. Trộn trạng thái object, SQL và dữ liệu đã commit sẽ khiến lỗi “màn hình báo đổi tên nhưng mở lại thấy tên cũ” khó chẩn đoán hơn.

## 7. Cơ chế bảo vệ dữ liệu cần được thực thi ở đúng lớp

### 7.1. JDBC chỉ mô tả một phần hợp đồng

JDBC mô tả `Connection.setReadOnly(true)` là gợi ý cho driver nhằm hỗ trợ tối ưu. Không thể suy ra mọi driver đều biến lời gọi này thành cùng một thiết lập database hoặc từ chối cùng tập câu lệnh. [Java SE 21: Connection.setReadOnly](https://docs.oracle.com/en/java/javase/21/docs/api/java.sql/java/sql/Connection.html#setReadOnly(boolean))

Trong tích hợp JPA với Hibernate của Spring, `HibernateJpaDialect` có tùy chọn `prepareConnection`, mặc định được bật. Nếu tắt tùy chọn này, tích hợp không gọi `Connection.setReadOnly(true)` cho giao dịch chỉ đọc. Vì vậy, cấu hình dialect cũng có thể ảnh hưởng đến việc database có nhận chế độ chỉ đọc hay không. [Spring Framework: HibernateJpaDialect](https://docs.spring.io/spring-framework/docs/6.2.16/javadoc-api/org/springframework/orm/jpa/vendor/HibernateJpaDialect.html#setPrepareConnection(boolean))

Hãy để transaction manager và pool quản lý việc chuẩn bị, hoàn trả trạng thái connection. Tự gọi setter trên connection trong giữa phương thức nghiệp vụ để cho phép ghi có thể không được driver chấp nhận và làm sai trách nhiệm quản lý giao dịch.

### 7.2. Chế độ READ ONLY của database có giới hạn cụ thể

PostgreSQL hỗ trợ giao dịch `READ ONLY`. Chế độ này cấm nhiều thao tác ghi lên bảng không phải bảng tạm cùng một số thao tác thay đổi cấu trúc. Quy tắc có phạm vi cụ thể; nó không đồng nghĩa hệ thống không thực hiện bất kỳ ghi vật lý nào xuống đĩa. [PostgreSQL 17: SET TRANSACTION](https://www.postgresql.org/docs/17/sql-set-transaction.html)

Trong môi trường thực hành PostgreSQL, có thể kiểm tra:

```sql
SHOW transaction_read_only;
SHOW transaction_isolation;
```

Các câu lệnh cần chạy trên chính connection và giao dịch cần quan sát. Chạy trong công cụ SQL với một session khác chỉ cho biết trạng thái session của công cụ đó.

Cũng cần phân biệt chế độ giao dịch với quyền tài khoản. Nếu tài khoản vẫn có quyền ghi, cờ giao dịch ở một đường gọi không tự thu hồi quyền đó trên mọi đường khác. Ngược lại, một tài khoản bị cấm cập nhật bảng nghiệp vụ không được cấp thêm quyền chỉ vì ứng dụng dùng `readOnly = false`.

### 7.3. Ví dụ yêu cầu bảo vệ: tài khoản báo cáo

Giả sử chức năng xuất báo cáo chỉ được đọc bảng sản phẩm và không được sửa giá. Có thể kết hợp các quyết định sau theo kiến trúc ứng dụng:

- Tầng service biểu đạt đơn vị công việc đọc bằng transaction phù hợp.
- Dữ liệu trả về là projection hoặc DTO đúng nhu cầu báo cáo.
- Datasource dành cho phạm vi báo cáo dùng tài khoản có quyền hạn phù hợp.
- Cơ sở dữ liệu thực thi giới hạn cần thiết với bảng, view hoặc routine liên quan.
- Kiểm thử xác nhận những đường ghi bị cấm trên đúng tài khoản và database triển khai.

Phân quyền người gọi API vẫn là yêu cầu riêng. Người có quyền xem báo cáo không mặc nhiên có quyền xem mọi sản phẩm của mọi tổ chức. `readOnly` không thêm điều kiện tenant, không lọc các dòng người dùng được phép đọc và không thay thế việc kiểm tra quyền nghiệp vụ.

Cách kết hợp trên giúp tách lỗi rõ ràng: một annotation bị bỏ sót là lỗi khai báo ở ứng dụng; một tài khoản báo cáo có quyền cập nhật ngoài dự kiến là lỗi cấu hình quyền. Hai lỗi cần những bằng chứng và cách sửa khác nhau.

## 8. Những điều không thể suy ra từ readOnly

### Không tự chọn replica

Spring không tự tạo datasource đọc hoặc cấu hình replication chỉ vì thấy `readOnly = true`. Một hệ thống có thể có routing datasource riêng dựa trên thông tin giao dịch; khi đó cần kiểm chứng thời điểm router chọn connection, tài nguyên được giữ trong giao dịch và việc khôi phục trạng thái khi trả connection về pool.

Nếu đọc từ replica, độ trễ sao chép có thể ảnh hưởng yêu cầu “vừa sửa xong phải thấy ngay dữ liệu mới”. Cờ chỉ đọc không tự giải quyết yêu cầu nhất quán đó. Routing phải được thiết kế và kiểm thử theo luồng đọc sau ghi của ứng dụng.

### Không tự tăng isolation

Read-only mô tả ý định truy cập. Isolation mô tả các hiện tượng dữ liệu mà giao dịch có thể quan sát khi có giao dịch khác chạy đồng thời. Hai lần truy vấn có nhìn cùng một trạng thái hay không còn phụ thuộc isolation và database. Bật `readOnly` không tự đổi `READ COMMITTED` thành `REPEATABLE READ`.

### Không có nghĩa không khóa hoặc không giữ tài nguyên

Truy vấn vẫn dùng connection, CPU, bộ nhớ và cơ chế đồng thời của database. Hành vi khóa còn phụ thuộc SQL, lock mode và hệ quản trị. Một truy vấn yêu cầu khóa phục vụ cập nhật cũng có thể không phù hợp với chế độ chỉ đọc đang dùng.

Giao dịch báo cáo kéo dài có thể giữ tài nguyên hoặc snapshot lâu. Vẫn cần cân nhắc timeout, phân trang và thời gian giữ giao dịch. Giảm dirty checking không giải quyết được việc vừa giữ connection vừa chờ một dịch vụ mạng chậm.

### Không ngăn mọi tác dụng phụ của Java

Một phương thức chỉ đọc vẫn có thể gửi email, gọi HTTP, ghi file hoặc thay đổi cache. Nếu yêu cầu nghiệp vụ là thao tác tra cứu không có tác dụng phụ, thiết kế và kiểm thử phải bao phủ các tài nguyên đó. Annotation giao dịch JPA không làm toàn bộ phương thức trở thành một hàm thuần.

## 9. Thực hành kiểm chứng theo từng lớp

Mục tiêu thực hành là xác nhận hệ thống đang chạy có hành vi gì và cơ chế nào tạo ra hành vi đó. Không đặt trước một kỳ vọng phổ quát rằng mọi lần gọi `save()` trong giao dịch chỉ đọc đều phải ném exception.

Chuẩn bị một database thử nghiệm có cấu trúc `catalog_product` phù hợp với entity và một sản phẩm có tên ban đầu biết trước. Dùng driver, transaction manager và cấu hình đại diện cho ứng dụng triển khai nếu muốn kiểm chứng khả năng từ chối ghi của database.

### 9.1. Xác nhận ngữ cảnh Spring

Có thể tạm quan sát trong service:

```java
boolean active = TransactionSynchronizationManager
    .isActualTransactionActive();
boolean readOnly = TransactionSynchronizationManager
    .isCurrentTransactionReadOnly();
```

Class này thuộc `org.springframework.transaction.support`. Với lời gọi từ bean khác qua proxy và không có giao dịch bao ngoài, phương thức đọc dự kiến chạy trong giao dịch thực được đánh dấu chỉ đọc. Nếu không đúng, kiểm tra caller, proxy, propagation và transaction manager được chọn.

Khi thử trường hợp lồng nhau, đặt quan sát cả trước và trong lời gọi bên trong. Điều đó giúp thấy rõ rằng một phương thức đọc có thể đang tham gia giao dịch ghi. Không dùng kết quả cờ Spring để thay thế kết quả kiểm tra chế độ database.

### 9.2. Quan sát cơ chế Hibernate khi cần giải thích

Trong dự án dùng Hibernate, có thể chẩn đoán cấu hình Session:

```java
Session session = entityManager.unwrap(Session.class);
FlushMode flushMode = session.getHibernateFlushMode();
boolean defaultReadOnly = session.isDefaultReadOnly();
```

Các type là `org.hibernate.Session` và `org.hibernate.FlushMode`. Khi entity đang được Session quản lý, `session.isReadOnly(entity)` giúp quan sát trạng thái của chính entity đó. Thông tin này có ích khi cần giải thích vì sao một setter không tạo ra cập nhật.

Đây là phép quan sát phụ thuộc provider. Không cần đặt assertion về Hibernate flush mode vào mọi test nghiệp vụ. Nếu thay provider, hợp đồng nghiệp vụ vẫn cần được bảo toàn dù công cụ chẩn đoán thay đổi.

### 9.3. Tách các câu hỏi thành các ca thử riêng

| Ca thử | Cách gọi | Bằng chứng cần thu thập |
| --- | --- | --- |
| Đọc DTO | Caller không mở sẵn giao dịch gọi `findView()` | DTO đúng, cờ Spring đúng bối cảnh |
| Cập nhật hợp lệ | Caller tương tự gọi `rename()` | Dữ liệu mới sau commit, đọc bằng context mới |
| Sửa entity trong read-only | Phương thức thực nghiệm tải rồi đổi tên | Trạng thái object, SQL và dữ liệu sau giao dịch |
| Bulk DML trong read-only | Thực nghiệm DML trực tiếp | Lệnh có gửi đi không, database cho phép hay từ chối |
| Giao dịch ngoài ghi | Gọi phương thức đọc với REQUIRED | Chế độ của giao dịch đang tham gia |
| Giao dịch ngoài đọc | Gọi phương thức ghi với REQUIRED | Có phát hiện khai báo mâu thuẫn không, hành vi thực tế |
| Tài khoản bị hạn chế quyền | Thử cập nhật bảng thuộc phạm vi bị cấm | Database từ chối theo yêu cầu bảo vệ |

Các ca cố ý ghi sai phạm vi cần dùng dữ liệu thử nghiệm, không đưa vào API sản phẩm. Mỗi ca nên xác minh một cơ chế cụ thể thay vì dùng một kết quả duy nhất để kết luận đồng thời về proxy, Hibernate và database.

### 9.4. Tránh giao dịch của test che khuất service

`@DataJpaTest` thường chạy kiểm thử trong một transaction. Một test dùng `@Transactional` cũng có thể tạo giao dịch ngoài trước khi gọi service. Vì service dùng `REQUIRED`, nó tham gia giao dịch test; thuộc tính ở service có thể không còn quyết định giao dịch vật lý như người kiểm thử nghĩ.

Muốn kiểm tra ranh giới annotation của service, hãy dùng một caller không mở sẵn giao dịch. Ví dụ, một kiểm thử tích hợp với `@SpringBootTest` có thể gọi bean service từ test không gắn `@Transactional`, rồi đọc dữ liệu bằng một giao dịch mới. Cần chủ động chuẩn bị và dọn dữ liệu khi test không dựa vào rollback tự động của transaction ngoài.

Khi mục tiêu là thử một transaction được cấu hình bằng mã, có thể dùng `TransactionTemplate`:

```java
TransactionTemplate readTransaction =
    new TransactionTemplate(transactionManager);
readTransaction.setReadOnly(true);

ProductView view = readTransaction.execute(status ->
    repository.findViewById(productId).orElseThrow()
);
```

`TransactionTemplate` thuộc `org.springframework.transaction.support`; `transactionManager` phải quản lý đúng JPA datasource. Ví dụ giả định không có transaction bao ngoài, vì template mặc định cũng dùng `REQUIRED`. Cách này kiểm tra cấu hình transaction bằng mã, không tự chứng minh rằng annotation của một service đã được intercept.

### 9.5. Đọc lại sau commit bằng context mới

Sau lời gọi cập nhật, hãy để transaction nghiệp vụ kết thúc rồi đọc bằng transaction và persistence context mới. Nếu tiếp tục dùng context cũ, JPA có thể trả lại object đang có trong bộ nhớ, khiến phép thử tưởng đã kiểm tra dữ liệu database.

Một test luôn rollback giao dịch ngoài cũng chưa kiểm tra đường commit thật chỉ bằng việc gọi service và thấy field đã đổi. Khi điều cần xác minh là dữ liệu sau commit, cần chủ động mô tả ranh giới commit và đọc xác nhận tương ứng.

Nếu kiểm tra cơ chế cấm ghi của database, hãy xác minh trạng thái dữ liệu sau lỗi bằng một giao dịch độc lập phù hợp. Đừng tiếp tục sử dụng một transaction đã thất bại để làm bằng chứng rằng database giữ nguyên trạng thái.

### 9.6. Đo tối ưu bằng tải đại diện

So sánh hai cấu hình trên cùng truy vấn, cùng số dòng và dữ liệu đại diện. Ghi nhận các chỉ số liên quan đến nút thắt đang điều tra: số SQL, thời gian, bộ nhớ và lượng entity được quản lý. Nếu truy vấn đã trả DTO scalar, việc tránh tải entity có thể đã làm giảm một phần công việc mà người đo định quy cho `readOnly`.

Không suy ra từ một lần gọi nhanh hơn rằng annotation luôn cải thiện độ trễ. Cần loại trừ ảnh hưởng của cache, khởi tạo ban đầu và biến động database trong thiết kế phép đo.

## 10. Đọc triệu chứng để chọn hướng xử lý

### Đã gắn readOnly nhưng vẫn ghi được

Kiểm tra phương thức có đi qua proxy hay đang chạy trong giao dịch ghi bên ngoài. Tiếp theo, xác định đường ghi là entity mutation, bulk DML, native SQL hay JDBC. Nếu SQL đã đến database, quan sát chế độ transaction trên đúng connection và quyền tài khoản.

Nếu sản phẩm cần cấm ghi, thiết lập và kiểm thử cơ chế thực thi yêu cầu đó. Việc một đường ghi chạy thành công không chứng minh mọi tối ưu của `readOnly` đều không có tác dụng; nó chứng minh rằng đường ghi đang thử chưa bị chặn bởi cấu hình hiện tại.

### Đã sửa entity nhưng không lưu và không báo lỗi

Xác nhận giao dịch thực có cho phép ghi không, entity được tải trong bối cảnh nào và có SQL cập nhật hay không. Phân biệt không phát sinh SQL với có SQL nhưng transaction bị rollback. Sau khi sửa ranh giới ghi đúng ý định, đọc lại dữ liệu bằng context mới sau commit.

Không dùng hàng loạt lời gọi `flush()` để chữa triệu chứng trước khi hiểu transaction đang được ai mở.

### Chạy được ở môi trường này, lỗi chỉ đọc ở môi trường khác

Đối chiếu driver, database, tài khoản, transaction manager và cấu hình JPA dialect. Một môi trường có thể truyền cờ thành chế độ database thực thi; môi trường khác có thể chỉ dùng một phần gợi ý tối ưu.

Nếu thao tác là cập nhật hợp lệ, sửa khai báo giao dịch ở đơn vị công việc. Nếu thao tác phải chỉ đọc, lỗi có thể đang phát hiện một tác dụng phụ ngoài dự kiến cần loại bỏ.

### Thêm readOnly nhưng báo cáo vẫn chậm

Trước tiên xác nhận giao dịch bên ngoài không che khuất khai báo mới. Sau đó xem truy vấn, số dòng, số lượt truy cập quan hệ và thời gian chờ tài nguyên. Giảm chi phí dirty checking không giải quyết được một truy vấn thiếu index hoặc tải dữ liệu vượt nhu cầu.

## 11. Câu hỏi tự kiểm tra

1. Một object đổi tên được trong Java có chứng minh database đã đổi không? Cần thêm bằng chứng nào?
2. Flush mode và trạng thái read-only của entity điều khiển hai việc gì khác nhau?
3. Vì sao setter không sinh SQL chưa chứng minh bulk DML sẽ bị từ chối?
4. Phương thức đọc với REQUIRED tham gia giao dịch ghi thì chế độ nào được dùng?
5. `readOnly = false` ở phương thức trong có tự nâng cấp transaction chỉ đọc bên ngoài không?
6. Khi nào việc quan sát cờ Spring có thể không phản ánh điều bạn muốn kiểm tra ở service?
7. Muốn bảo đảm tài khoản báo cáo không sửa bảng nghiệp vụ, cần kiểm chứng thêm cơ chế nào?
8. Vì sao một test có transaction bao ngoài có thể cho kết luận sai về annotation ở service?
9. Để xác nhận cập nhật đã commit, tại sao phải tránh đọc lại object từ context cũ?
10. Nếu hệ thống có replica, những vấn đề nào vẫn cần thiết kế ngoài việc đặt `readOnly = true`?

Một cách trả lời nhất quán là luôn gắn yêu cầu với lớp chịu trách nhiệm. Dùng `readOnly` để diễn đạt công việc đọc và hỗ trợ tối ưu. Dùng ranh giới giao dịch phù hợp cho các thao tác cập nhật. Với yêu cầu bảo vệ dữ liệu, xác minh quyền và chế độ thực thi ở database cùng phân quyền ứng dụng; đừng lấy việc một setter không được flush làm bằng chứng thay thế.
