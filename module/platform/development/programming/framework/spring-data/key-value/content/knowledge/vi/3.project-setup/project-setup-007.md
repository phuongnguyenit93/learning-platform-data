# Chạy ví dụ lưu, đọc, cập nhật và xóa đầu tiên

Spring Data KeyValue cung cấp mô hình làm việc chung cho dữ liệu dạng khóa–giá trị. Để bắt đầu, ta có thể dùng adapter dựa trên `Map`: mỗi entity được lưu trong một keyspace và được nhận diện bằng ID. Ví dụ dưới đây xây dựng một ứng dụng Spring Boot nhỏ để lưu sản phẩm, đọc lại sản phẩm theo ID, cập nhật thông tin và xóa dữ liệu.

Ví dụ tập trung vào vòng đời CRUD đầu tiên. `Map` phù hợp để học API và chạy thử nhanh vì không cần cài đặt máy chủ lưu trữ. Dữ liệu nằm trong bộ nhớ của tiến trình; khi ứng dụng dừng, dữ liệu có thể mất.

## 1. Tạo dự án và thêm dependency

Tạo một dự án Spring Boot với Java tương thích phiên bản Spring Boot đang dùng. Ví dụ cần Spring Boot cơ bản và Spring Data KeyValue. Nếu dự án dùng Spring Boot dependency management, để BOM quản lý phiên bản Spring Data nhằm giữ các thư viện tương thích với nhau.

Với Maven, thêm các dependency sau vào `pom.xml`:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.data</groupId>
        <artifactId>spring-data-keyvalue</artifactId>
    </dependency>
</dependencies>
```

Đoạn dependency giả định dự án đã khai báo Spring Boot parent hoặc cơ chế dependency management tương ứng. Nếu dự án không dùng BOM, cần khai báo phiên bản tương thích cho các thư viện Spring Boot và Spring Data theo cùng một bộ phát hành.

Không cần cấu hình URL kết nối, tài khoản hay cổng máy chủ cho ví dụ Map trong bộ nhớ. Phần cấu hình cần thiết là kích hoạt Map repositories để Spring Data tạo hạ tầng repository cho ứng dụng.

## 2. Tạo entity Product

Entity mô tả dữ liệu cần lưu. Dùng `@Id` để đánh dấu property làm khóa. Ví dụ có ba trường: `id`, `name` và `price`.

```java
package com.example.keyvalue.product;

import org.springframework.data.annotation.Id;

public class Product {

    @Id
    private String id;

    private String name;
    private long price;

    protected Product() {
    }

    public Product(String id, String name, long price) {
        this.id = id;
        this.name = name;
        this.price = price;
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    public long getPrice() {
        return price;
    }

    public void setPrice(long price) {
        this.price = price;
    }

    @Override
    public String toString() {
        return String.format(
                "Product{id='%s', name='%s', price=%d}", id, name, price
        );
    }
}
```

`@Id` đến từ Spring Data Commons. `id` xác định vị trí của entity trong keyspace; `name` và `price` là dữ liệu mô tả. Trong ví dụ này, ID được cung cấp khi tạo sản phẩm để các lần đọc, cập nhật và xóa đều dùng cùng một giá trị.

Constructor không tham số giúp framework tạo entity khi ánh xạ dữ liệu. Các getter và setter cho phép ứng dụng đọc và thay đổi thuộc tính. Có thể dùng constructor mapping hoặc Java record trong những thiết kế phù hợp, nhưng class đơn giản này giúp nhìn rõ từng bước CRUD.

## 3. Khai báo repository và bật Map repositories

Repository cung cấp các thao tác CRUD theo kiểu dữ liệu. Tạo `ProductRepository` trong cùng package với entity:

```java
package com.example.keyvalue.product;

import org.springframework.data.repository.CrudRepository;

public interface ProductRepository
        extends CrudRepository<Product, String> {
}
```

Hai tham số generic của `CrudRepository` lần lượt là kiểu entity và kiểu ID. Với khai báo trên, ứng dụng có các thao tác như `save`, `findById`, `existsById`, `findAll`, `deleteById` và `delete`.

Kích hoạt repository Map trong cấu hình Spring:

```java
package com.example.keyvalue;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@SpringBootApplication
@EnableMapRepositories(basePackages = "com.example.keyvalue.product")
public class KeyValueApplication {

    public static void main(String[] args) {
        SpringApplication.run(KeyValueApplication.class, args);
    }
}
```

`@SpringBootApplication` khởi động ứng dụng Spring Boot. `@EnableMapRepositories` yêu cầu Spring Data phát hiện repository trong package được chỉ định và cấu hình hạ tầng Map-backed repository. Đảm bảo package trong `basePackages` khớp với vị trí thực tế của `ProductRepository`.

Theo cấu hình mặc định, Map repositories dùng `KeyValueTemplate` với adapter dựa trên `ConcurrentHashMap`. Có thể thay đổi loại `Map` qua thuộc tính `mapType` của `@EnableMapRepositories`, hoặc cung cấp `KeyValueOperations`/`KeyValueTemplate` riêng khi cần tùy biến. Ví dụ này giữ cấu hình mặc định để tập trung vào các thao tác CRUD.

Nếu dùng adapter hoặc kho dữ liệu khác, cần kích hoạt cấu hình repository tương ứng với adapter đó. Không nên giả định rằng cấu hình Map có thể tự động kết nối đến một hệ thống lưu trữ bên ngoài.

## 4. Lưu sản phẩm mới

Inject `ProductRepository` vào service hoặc component cần thao tác dữ liệu. Gọi `save` với entity có ID:

```java
package com.example.keyvalue.product;

import org.springframework.stereotype.Service;

@Service
public class ProductService {

    private final ProductRepository repository;

    public ProductService(ProductRepository repository) {
        this.repository = repository;
    }

    public Product create(String id, String name, long price) {
        Product product = new Product(id, name, price);
        return repository.save(product);
    }
}
```

`save` trả về entity đã được lưu. Hãy dùng đối tượng trả về, nhất là khi một store có thể bổ sung hoặc thay đổi thông tin trong quá trình lưu. ID cần có giá trị và duy nhất trong phạm vi keyspace của entity để tránh ghi đè nhầm một sản phẩm khác.

Ví dụ gọi từ một `CommandLineRunner` khi ứng dụng khởi động:

```java
@Bean
CommandLineRunner createProduct(ProductService service) {
    return args -> {
        Product saved = service.create("p-100", "Keyboard", 890000);
        System.out.println("Saved: " + saved);
    };
}
```

Đặt bean này trong một lớp cấu hình hoặc lớp ứng dụng. Nếu runner được chạy nhiều lần trên cùng một kho dữ liệu còn tồn tại, `save` với cùng ID có thể thay thế dữ liệu đã lưu. Với Map trong bộ nhớ, việc chạy lại tiến trình thường bắt đầu với vùng dữ liệu mới.

## 5. Đọc sản phẩm theo ID

`findById` trả về `Optional<Product>` vì sản phẩm có thể không tồn tại:

```java
public Product getById(String id) {
    return repository.findById(id)
            .orElseThrow(() -> new IllegalArgumentException(
                    "Không tìm thấy sản phẩm: " + id
            ));
}
```

Ở tầng API, có thể chuyển trường hợp không tìm thấy thành HTTP `404`. Ở tầng nghiệp vụ, ứng dụng có thể dùng exception riêng để phân biệt lỗi không tìm thấy với lỗi hệ thống.

Để đọc toàn bộ dữ liệu trong ví dụ nhỏ:

```java
Iterable<Product> products = repository.findAll();
products.forEach(System.out::println);
```

`findAll` hữu ích khi dữ liệu thử nghiệm ít. Với tập dữ liệu lớn, cần xem xét khả năng phân trang và giới hạn của adapter đang sử dụng; không nên mặc định mọi KeyValue adapter đều cung cấp cùng cách phân trang hoặc hiệu năng.

## 6. Cập nhật sản phẩm

Với repository, `save` vừa dùng để lưu entity mới vừa dùng để lưu trạng thái mới của entity đã tồn tại. Để cập nhật an toàn, đọc entity trước, thay đổi các property cần thiết rồi gọi `save`:

```java
public Product updatePrice(String id, long newPrice) {
    Product product = repository.findById(id)
            .orElseThrow(() -> new IllegalArgumentException(
                    "Không tìm thấy sản phẩm: " + id
            ));

    product.setPrice(newPrice);
    return repository.save(product);
}
```

Ví dụ gọi:

```java
Product updated = productService.updatePrice("p-100", 950000);
System.out.println("Updated: " + updated);
```

ID được giữ nguyên nên entity vẫn được nhận diện là cùng một sản phẩm. Chỉ thay đổi `price` giúp các thuộc tính khác như `name` được giữ lại. Nếu tạo một entity mới chỉ chứa ID và một trường rồi gọi `save`, những property không được gán có thể trở thành giá trị mặc định hoặc `null`, tùy cách ánh xạ; vì vậy cần hiểu rõ ý nghĩa của thao tác cập nhật trong ứng dụng.

`save` không tự tạo ra quy tắc kiểm soát đồng thời cho nhiều luồng cùng sửa một entity. Nếu ứng dụng có nhiều writer, cần xác định chính sách ghi đè, khóa hoặc kiểm soát phiên bản phù hợp với adapter và yêu cầu nghiệp vụ.

## 7. Xóa sản phẩm

Khi biết ID, gọi `deleteById`:

```java
public void delete(String id) {
    if (!repository.existsById(id)) {
        throw new IllegalArgumentException(
                "Không tìm thấy sản phẩm: " + id
        );
    }

    repository.deleteById(id);
}
```

Kiểm tra tồn tại trước khi xóa giúp ví dụ thể hiện rõ trường hợp không có dữ liệu. Trong ứng dụng thực tế, việc kiểm tra rồi xóa là hai thao tác riêng; nếu có thay đổi đồng thời, entity có thể bị xóa giữa hai bước. Hãy chọn hành vi phù hợp với hợp đồng API và khả năng của adapter.

Có thể xóa trực tiếp entity đã đọc bằng `repository.delete(product)`. Dùng `deleteById` khi luồng xử lý chỉ có ID và không cần tải toàn bộ entity trước.

## 8. Chạy trọn vòng đời CRUD

Đoạn runner dưới đây thực hiện lần lượt lưu, đọc, cập nhật, đọc lại và xóa cùng một sản phẩm:

```java
@Bean
CommandLineRunner crudDemo(ProductRepository repository) {
    return args -> {
        // Create
        Product created = repository.save(
                new Product("p-100", "Keyboard", 890000)
        );
        System.out.println("CREATE: " + created);

        // Read
        Product found = repository.findById("p-100")
                .orElseThrow();
        System.out.println("READ: " + found);

        // Update
        found.setPrice(950000);
        Product updated = repository.save(found);
        System.out.println("UPDATE: " + updated);

        // Read after update
        repository.findById("p-100")
                .ifPresent(product -> System.out.println("AFTER UPDATE: " + product));

        // Delete
        repository.deleteById("p-100");
        System.out.println("EXISTS AFTER DELETE: "
                + repository.existsById("p-100"));
    };
}
```

Kết quả minh họa có dạng:

```text
CREATE: Product{id='p-100', name='Keyboard', price=890000}
READ: Product{id='p-100', name='Keyboard', price=890000}
UPDATE: Product{id='p-100', name='Keyboard', price=950000}
AFTER UPDATE: Product{id='p-100', name='Keyboard', price=950000}
EXISTS AFTER DELETE: false
```

Kết quả thực tế có thể khác về định dạng log hoặc cách hiển thị entity, nhưng các giá trị chính cần quan sát là: sản phẩm được tạo với giá ban đầu, lần đọc trả về giá đó, lần cập nhật trả về giá mới và sau khi xóa thì ID không còn tồn tại.

Không khai báo nhiều `CommandLineRunner` cùng tạo một ID nếu chúng có thể chạy trong cùng một lần khởi động; thứ tự thực thi giữa các runner không nên được dùng làm cơ chế điều phối dữ liệu demo. Có thể gộp toàn bộ luồng vào một runner như ví dụ trên.

## 9. Những điều cần nhớ khi dùng Map trong bộ nhớ

Map-backed repository giúp chạy thử nhanh nhưng có giới hạn rõ ràng:

- **Dữ liệu sống cùng tiến trình:** khi ứng dụng dừng hoặc khởi động lại, dữ liệu trong Map không được bảo đảm giữ lại.
- **Không thay thế kho bền vững:** không dùng ví dụ này làm nơi lưu dữ liệu nghiệp vụ cần tồn tại qua lần triển khai hoặc sự cố.
- **Phạm vi dữ liệu theo ứng dụng:** các instance ứng dụng riêng biệt có vùng Map riêng, trừ khi có cơ chế chia sẻ được bổ sung.
- **Khả năng truy vấn phụ thuộc adapter:** các query, sắp xếp, phân trang và đặc tính hiệu năng cần được xác minh với adapter thực tế.
- **ID phải được quản lý rõ ràng:** ID trùng trong cùng keyspace có thể khiến lần lưu sau thay thế giá trị trước.

Khi chuyển sang một adapter khác, phần lớn mô hình entity và hợp đồng repository có thể được giữ lại, nhưng cấu hình, kiểu truy vấn, giới hạn giao dịch, độ bền và cách vận hành phải được đánh giá theo store đích.

## 10. Tự kiểm tra sau khi chạy

Sau khi chạy ứng dụng, kiểm tra lần lượt các điểm sau:

1. Spring khởi động thành công và nhận diện `ProductRepository`.
2. Lệnh `save` tạo sản phẩm có ID `p-100`.
3. `findById("p-100")` trả về sản phẩm với tên `Keyboard` và giá `890000`.
4. Sau khi đổi giá và gọi `save`, lần đọc tiếp theo trả về giá `950000`.
5. Sau `deleteById("p-100")`, `existsById("p-100")` trả về `false`.
6. Khởi động lại ứng dụng và quan sát dữ liệu Map đã được tạo trong lần chạy trước không còn được bảo đảm tồn tại.

Khi các bước trên hoạt động, ta đã có vòng đời CRUD đầu tiên với Spring Data KeyValue. Đây là nền tảng để tiếp tục tìm hiểu `KeyValueTemplate`, truy vấn theo thuộc tính, keyspace, adapter và cách chọn kho lưu trữ phù hợp cho ứng dụng.
