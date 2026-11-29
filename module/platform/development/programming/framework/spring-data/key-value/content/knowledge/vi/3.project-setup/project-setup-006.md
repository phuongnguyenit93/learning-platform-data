# Khởi tạo ứng dụng Spring với một entity và một Map repository

Spring Data KeyValue cung cấp mô hình lưu trữ chung dựa trên cặp keyspace và định danh. Để bắt đầu thực hành, ta có thể tạo một ứng dụng Spring Boot nhỏ, khai báo một entity `Product`, rồi dùng Map repository để lưu và đọc sản phẩm. Map adapter giữ dữ liệu trong bộ nhớ của ứng dụng, vì vậy cách thiết lập này phù hợp để học API và kiểm thử luồng repository mà không cần cài đặt một máy chủ cơ sở dữ liệu.

Bài thực hành xây dựng một ứng dụng tối giản với các thành phần sau:

```text
Ứng dụng Spring Boot
├── Product                 Entity, có @Id và @KeySpace
├── ProductRepository       Repository dựa trên KeyValue
└── Map adapter              Lưu các Product trong bộ nhớ
```

Sau khi hoàn thành, ứng dụng có thể lưu một sản phẩm, tìm lại sản phẩm theo ID và liệt kê các sản phẩm hiện có. Những thao tác này tạo nền tảng để tiếp tục học truy vấn, `KeyValueTemplate` và cách thay adapter ở các bài sau.

## 1. Tạo dự án Spring Boot

Tạo một dự án Java dùng Spring Boot bằng Spring Initializr hoặc cấu hình build hiện có của bạn. Chọn phiên bản Spring Boot đang được dự án sử dụng và một phiên bản Java tương thích. Các ví dụ dưới đây dùng Gradle; nếu dự án dùng Maven, phần dependency được trình bày ở mục tiếp theo.

Giả sử ứng dụng có package gốc `com.example.keyvalue` và cấu trúc mã nguồn như sau:

```text
src/main/java/com/example/keyvalue/
├── KeyValueApplication.java
└── product/
    ├── Product.java
    └── ProductRepository.java
```

Package gốc của lớp ứng dụng nên là package cha của các repository và component để cơ chế component scan của Spring Boot có thể tìm thấy chúng. Trong ví dụ này, `Product` và `ProductRepository` nằm trong package con `com.example.keyvalue.product`.

## 2. Thêm dependency Spring Data KeyValue

Map repository thuộc hệ sinh thái Spring Data KeyValue. Hãy thêm module `spring-data-keyvalue` vào dự án và để Spring Boot dependency management quản lý phiên bản tương thích với nền tảng Spring đang dùng.

Với Gradle:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter")
    implementation("org.springframework.data:spring-data-keyvalue")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
}
```

Nếu dùng Maven và dự án đã khai báo Spring Boot parent hoặc BOM, thêm dependency tương ứng:

```xml
<dependency>
    <groupId>org.springframework.data</groupId>
    <artifactId>spring-data-keyvalue</artifactId>
</dependency>
```

Không nên tự chọn một phiên bản Spring Data ngẫu nhiên bên cạnh phiên bản do Spring Boot quản lý. Các module Spring Data được phát hành theo một bộ phiên bản tương thích; dùng dependency management của Spring Boot giúp tránh trộn các phiên bản không cùng dòng phát hành.

Sau khi thêm dependency, đồng bộ Gradle hoặc Maven để IDE nhận diện được các lớp Spring Data KeyValue và Map repository. Nếu IDE chưa nhận ra `@EnableMapRepositories`, `@KeySpace` hoặc `KeyValueRepository`, hãy kiểm tra dependency đã được tải và phiên bản thư viện có tương thích với Spring Boot của dự án.

## 3. Khai báo entity Product

Entity mô tả dữ liệu mà ứng dụng muốn lưu. Với Spring Data KeyValue, ta đánh dấu thuộc tính định danh bằng `@Id` và khai báo keyspace bằng `@KeySpace`.

Tạo file `Product.java`:

```java
package com.example.keyvalue.product;

import java.math.BigDecimal;

import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private String id;

    private String name;

    private BigDecimal price;

    protected Product() {
        // Constructor mặc định phục vụ quá trình mapping.
    }

    public Product(String id, String name, BigDecimal price) {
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

    public BigDecimal getPrice() {
        return price;
    }

    @Override
    public String toString() {
        return "Product{" +
                "id='" + id + '\'' +
                ", name='" + name + '\'' +
                ", price=" + price +
                '}';
    }
}
```

Trong lớp này:

- `@KeySpace("products")` đặt các đối tượng `Product` vào keyspace có tên `products`.
- `@Id` đánh dấu `id` là định danh được repository sử dụng khi lưu và tìm một sản phẩm.
- `String` phù hợp cho ID dạng mã nghiệp vụ như `P-100`; ứng dụng chịu trách nhiệm cấp ID trong ví dụ này.
- `BigDecimal` biểu diễn giá tiền mà không gặp sai số biểu diễn nhị phân thường thấy ở `float` hoặc `double`.

Constructor mặc định được để ở mức `protected`, còn constructor có tham số giúp phần ứng dụng tạo đối tượng dễ dàng. Nếu dùng constructor mapping hoặc quy ước accessor khác, hãy điều chỉnh entity theo cấu hình mapping của dự án. Điểm quan trọng là Spring Data phải đọc được giá trị ID và các thuộc tính cần lưu.

## 4. Khai báo repository

Tạo `ProductRepository.java` trong cùng package:

```java
package com.example.keyvalue.product;

import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface ProductRepository
        extends KeyValueRepository<Product, String> {
}
```

`ProductRepository` khai báo hai kiểu tham số:

- `Product` là kiểu entity mà repository quản lý.
- `String` là kiểu của thuộc tính được đánh dấu `@Id`.

`KeyValueRepository` cung cấp các thao tác repository cơ bản như `save`, `findById`, `findAll`, `existsById`, `deleteById` và `deleteAll`. Ta chưa cần viết lớp triển khai repository; Spring Data tạo implementation trong quá trình khởi động ứng dụng dựa trên cấu hình repository và adapter.

Tên repository có thể đặt theo miền nghiệp vụ, chẳng hạn `ProductRepository`. Tránh khai báo repository với kiểu ID không khớp kiểu của thuộc tính `@Id`, vì điều đó sẽ gây sai lệch giữa API repository và metadata của entity.

## 5. Bật Map repositories

Map repository cần được bật trong cấu hình Spring. Cách đơn giản là đặt `@EnableMapRepositories` trên lớp ứng dụng hoặc một lớp `@Configuration` riêng.

Tạo `KeyValueApplication.java`:

```java
package com.example.keyvalue;

import java.math.BigDecimal;

import org.springframework.boot.CommandLineRunner;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;
import org.springframework.data.map.repository.config.EnableMapRepositories;

import com.example.keyvalue.product.Product;
import com.example.keyvalue.product.ProductRepository;

@SpringBootApplication
@EnableMapRepositories(basePackages = "com.example.keyvalue.product")
public class KeyValueApplication {

    public static void main(String[] args) {
        SpringApplication.run(KeyValueApplication.class, args);
    }

    @Bean
    CommandLineRunner loadSampleProduct(ProductRepository products) {
        return args -> {
            Product product = new Product(
                    "P-100",
                    "Ban phim co",
                    new BigDecimal("1290000.00")
            );

            products.save(product);

            Product loaded = products.findById("P-100")
                    .orElseThrow();

            System.out.println("Da luu: " + loaded);
            System.out.println("Tong so san pham: " + products.count());
        };
    }
}
```

`@EnableMapRepositories` yêu cầu Spring Data phát hiện repository trong package được chỉ định và thiết lập hạ tầng Map repository. Trong ví dụ này, Spring tạo bean `ProductRepository` để có thể inject vào `CommandLineRunner`.

`CommandLineRunner` chạy sau khi Spring Boot khởi tạo context. Ta dùng nó để kiểm tra nhanh luồng lưu và đọc dữ liệu ngay khi ứng dụng khởi động. Đây là mã minh họa cho bài thực hành; ở ứng dụng thực tế, thao tác dữ liệu thường được đặt trong service và được gọi từ controller hoặc một thành phần xử lý nghiệp vụ khác.

Nếu repository nằm trong package con của package chứa lớp `@EnableMapRepositories`, có thể dùng `basePackageClasses` để tránh ghi chuỗi package trực tiếp:

```java
@EnableMapRepositories(basePackageClasses = ProductRepository.class)
```

Cách này giúp IDE hỗ trợ đổi tên package an toàn hơn. Dùng một trong hai cách khai báo package, không cần khai báo cả hai cho cùng một phạm vi.

## 6. Chạy ứng dụng và quan sát kết quả

Chạy ứng dụng từ IDE hoặc dùng Gradle wrapper:

```bash
./gradlew bootRun
```

Trên Windows, có thể chạy:

```powershell
./gradlew.bat bootRun
```

Khi ứng dụng khởi động thành công, Spring tạo repository, `CommandLineRunner` lưu sản phẩm `P-100`, rồi tìm lại sản phẩm theo ID. Phần log do ứng dụng in ra có dạng tương tự:

```text
Da luu: Product{id='P-100', name='Ban phim co', price=1290000.00}
Tong so san pham: 1
```

Nội dung log thực tế có thể xen kẽ với log khởi động của Spring Boot. Nếu ứng dụng báo không tìm thấy bean `ProductRepository`, hãy kiểm tra package scan và cấu hình `@EnableMapRepositories`. Nếu gặp lỗi không tìm thấy lớp Map repository, kiểm tra dependency `spring-data-keyvalue` và phiên bản được quản lý trong build.

## 7. Thử các thao tác repository cơ bản

Sau khi repository được tạo, ta có thể thực hiện thêm các thao tác thông qua API kế thừa từ `KeyValueRepository`:

```java
Product second = new Product(
        "P-200",
        "Chuot khong day",
        new BigDecimal("450000.00")
);

products.save(second);

products.findById("P-200").ifPresent(System.out::println);

products.findAll().forEach(System.out::println);

boolean exists = products.existsById("P-100");
System.out.println("P-100 ton tai: " + exists);

products.deleteById("P-200");
```

Các thao tác này giúp xác nhận repository đang dùng đúng kiểu ID và keyspace của entity. `findById` trả về `Optional<Product>` vì bản ghi có thể không tồn tại. Hãy xử lý trường hợp vắng mặt thay vì giả định mọi ID đều có dữ liệu.

Khi lưu một đối tượng có ID đã tồn tại, hành vi cập nhật hoặc ghi đè phụ thuộc vào ngữ nghĩa repository và adapter. Với ví dụ Map, hãy xem một cặp keyspace và ID như một vị trí lưu trữ; nếu cần phân biệt thao tác tạo mới với cập nhật, ứng dụng nên kiểm tra sự tồn tại hoặc triển khai quy tắc nghiệp vụ riêng.

## 8. Kiểm thử repository

Một bài kiểm thử tích hợp nhỏ giúp xác nhận cấu hình Spring tạo được repository và Map adapter lưu, đọc dữ liệu đúng cách.

```java
package com.example.keyvalue.product;

import java.math.BigDecimal;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest
class ProductRepositoryTest {

    @Autowired
    private ProductRepository products;

    @BeforeEach
    void clearStore() {
        products.deleteAll();
    }

    @Test
    void savesAndFindsProductById() {
        Product product = new Product(
                "P-300",
                "Man hinh",
                new BigDecimal("3990000.00")
        );

        products.save(product);

        assertThat(products.findById("P-300"))
                .get()
                .extracting(Product::getName)
                .isEqualTo("Man hinh");
    }
}
```

`@SpringBootTest` khởi tạo application context theo cấu hình của ứng dụng, nhờ đó bài kiểm thử xác minh cả quá trình đăng ký repository. `deleteAll` giúp mỗi lượt kiểm thử bắt đầu với kho dữ liệu trống. Với Map adapter, dữ liệu có thể còn trong cùng application context giữa các lượt kiểm thử, vì vậy cần chủ động dọn trạng thái nếu kiểm thử phụ thuộc vào dữ liệu ban đầu.

Nếu dự án sử dụng cấu hình kiểm thử riêng, hãy bảo đảm cấu hình đó vẫn bật Map repositories và dùng cùng kiểu entity. Không nên thay kiểm thử tích hợp bằng cách tự tạo một `HashMap` trong bài kiểm thử, vì cách đó không kiểm tra được việc Spring Data đã kết nối repository với adapter hay chưa.

## 9. Hiểu vòng đời dữ liệu của Map adapter

Map adapter lưu dữ liệu trong bộ nhớ của tiến trình. Điều này có một số hệ quả cần ghi nhớ:

- Dữ liệu có thể được đọc lại trong khi ứng dụng còn sử dụng cùng vùng lưu trữ trong bộ nhớ.
- Khởi động lại tiến trình thường làm mất dữ liệu đã ghi trước đó.
- Nhiều instance ứng dụng có các vùng nhớ riêng, trừ khi được cấu hình dùng chung một cấu trúc lưu trữ phù hợp.
- Map adapter không tự cung cấp sao lưu, replication, transaction phân tán hay khả năng phục hồi dữ liệu sau sự cố.

Vì vậy, Map repository hữu ích cho bài học, prototype, dữ liệu tạm thời và kiểm thử các thao tác cơ bản. Nếu dữ liệu sản phẩm cần tồn tại sau khi ứng dụng dừng hoặc cần được chia sẻ giữa nhiều instance, hãy chọn một hệ thống lưu trữ bền vững và adapter phù hợp với yêu cầu đó.

Không nên suy ra rằng vì repository có API `save` giống các repository khác nên mọi adapter đều có cùng bảo đảm về độ bền, transaction hay tính nhất quán. Repository là API thao tác; adapter và hệ thống lưu trữ quyết định nhiều đặc tính vận hành bên dưới.

## 10. Lỗi khởi tạo thường gặp

| Hiện tượng | Nguyên nhân thường gặp | Cách kiểm tra |
|---|---|---|
| Không inject được `ProductRepository` | Chưa bật Map repositories hoặc package repository nằm ngoài phạm vi scan | Kiểm tra `@EnableMapRepositories` và package được chỉ định |
| Không resolve được `@KeySpace` hoặc `KeyValueRepository` | Thiếu dependency Spring Data KeyValue hoặc dependency chưa đồng bộ | Kiểm tra build file và dependency tree |
| ID repository không khớp ID entity | Tham số kiểu ID trong repository khác kiểu thuộc tính `@Id` | Đối chiếu `KeyValueRepository<Product, String>` với `String id` |
| Không tìm thấy bản ghi sau khi lưu | ID truyền vào `findById` khác ID đã lưu hoặc thao tác đang chạy với cấu hình repository khác | In ID trước khi lưu và khi tìm; kiểm tra keyspace của entity |
| Dữ liệu biến mất sau khi khởi động lại | Map adapter chỉ giữ dữ liệu trong bộ nhớ | Đây là vòng đời dự kiến của kho Map; chọn adapter bền vững nếu cần giữ dữ liệu |
| Kiểm thử ảnh hưởng lẫn nhau | Dữ liệu Map còn tồn tại trong context kiểm thử được tái sử dụng | Dọn dữ liệu trong `@BeforeEach` hoặc dùng context riêng khi cần |

## 11. Bài tập thực hành

1. Thêm thuộc tính `description` vào `Product`, lưu một sản phẩm có mô tả và đọc lại để xác nhận mapping.
2. Thêm một phương thức vào `CommandLineRunner` để lưu hai sản phẩm rồi in toàn bộ kết quả từ `findAll`.
3. Thử tìm một ID chưa tồn tại và xử lý `Optional.empty()` theo cách phù hợp.
4. Thêm kiểm thử cho `existsById` và `deleteById`.
5. Khởi động ứng dụng, lưu dữ liệu, dừng rồi khởi động lại. Quan sát sự khác biệt để xác nhận dữ liệu Map không được lưu bền vững qua vòng đời tiến trình.

Sau bài này, ứng dụng đã có một entity được mapping vào keyspace, một Map repository do Spring Data tạo và một luồng thao tác dữ liệu có thể chạy được. Các thành phần đó là điểm xuất phát để tìm hiểu sâu hơn cách `KeyValueTemplate` thực hiện thao tác, cách xây dựng truy vấn và cách thay đổi adapter khi yêu cầu lưu trữ thay đổi.
