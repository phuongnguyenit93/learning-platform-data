# Định nghĩa repository với kiểu entity và kiểu ID

Spring Data KeyValue cho phép khai báo repository bằng một interface có hai tham số kiểu: kiểu entity được quản lý và kiểu ID dùng để định danh entity. Ví dụ, `KeyValueRepository<Product, String>` mô tả repository quản lý đối tượng `Product`, trong đó ID có kiểu `String`.

Hai tham số generic này tạo ra hợp đồng kiểu cho các thao tác đọc, lưu và xóa. Để repository hoạt động đúng, kiểu ID trong khai báo cần khớp với thuộc tính định danh của entity, còn entity cần được ánh xạ vào keyspace phù hợp. Spring tạo implementation cho interface thông qua hạ tầng repository và kết nối nó với KeyValueTemplate cùng adapter được cấu hình.

## 1. Entity có ID và keyspace

Một entity KeyValue thường có một thuộc tính định danh được đánh dấu bằng `@Id`. Annotation `@KeySpace` xác định vùng dữ liệu logic mà entity thuộc về.

~~~java
import java.math.BigDecimal;

import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private String id;

    private String name;
    private BigDecimal price;
    private boolean active;

    protected Product() {
    }

    public Product(
            String id,
            String name,
            BigDecimal price,
            boolean active) {
        this.id = id;
        this.name = name;
        this.price = price;
        this.active = active;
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

    public boolean isActive() {
        return active;
    }
}
~~~

Trong ví dụ:

- `Product` là kiểu entity.
- `id` là thuộc tính định danh và có kiểu `String`.
- `products` là tên keyspace.
- Một sản phẩm được định vị bằng cặp keyspace và ID.

ID nên ổn định trong suốt vòng đời bản ghi và duy nhất trong phạm vi keyspace. Nếu hai entity dùng chung keyspace, chúng cũng cần chia sẻ quy tắc định danh để tránh ghi đè cùng một vị trí. Không nên dùng một trường mô tả có thể thay đổi, như tên sản phẩm, làm ID nếu nghiệp vụ cho phép đổi tên.

Spring Data cần có khả năng đọc và ghi thuộc tính ID thông qua mapping metadata. Vì vậy, hãy bảo đảm entity có constructor và accessor phù hợp với cơ chế mapping của phiên bản Spring Data đang dùng. Ví dụ dùng field private cùng constructor không tham số được bảo vệ và getter để minh họa mô hình đơn giản.

## 2. Khai báo repository bằng hai kiểu generic

Định nghĩa repository bằng cách kế thừa `KeyValueRepository<T, ID>`:

~~~java
import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface ProductRepository
        extends KeyValueRepository<Product, String> {
}
~~~

Hai tham số có ý nghĩa:

| Tham số | Giá trị ví dụ | Vai trò |
|---|---|---|
| `T` | `Product` | Kiểu entity mà repository lưu và truy xuất |
| `ID` | `String` | Kiểu của giá trị định danh entity |

Với khai báo này, các API repository được định kiểu theo Product và String. Ví dụ, `findById` nhận một String và trả về `Optional<Product>`; `save` nhận và trả về entity Product.

Nếu entity dùng ID kiểu `Long`, khai báo repository tương ứng là `KeyValueRepository<Product, Long>`. Nếu dùng `UUID`, có thể khai báo `KeyValueRepository<Product, UUID>` khi mapping context và adapter được cấu hình hỗ trợ kiểu đó. Không nên khai báo repository với kiểu ID khác thuộc tính được đánh dấu `@Id`, vì điều đó làm hợp đồng API không nhất quán và có thể dẫn đến lỗi chuyển đổi hoặc truy vấn.

Một interface repository thông thường không cần tự viết class implementation. Spring Data tạo proxy dựa trên metadata entity, generic type và cấu hình repository khi ứng dụng khởi động.

## 3. Bật hạ tầng repository

Với Map-backed store, ứng dụng có thể bật Map repositories bằng `@EnableMapRepositories`:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories
public class KeyValueRepositoryConfiguration {
}
~~~

Hạ tầng Map repositories quét các interface repository trong phạm vi package cấu hình và tạo bean tương ứng. Nếu repository nằm ngoài package được quét mặc định, cấu hình phạm vi quét tường minh, chẳng hạn bằng `basePackages` hoặc `basePackageClasses` theo API annotation của phiên bản đang dùng.

Trong ví dụ trên, cấu hình Map repository sử dụng hạ tầng Map adapter mặc định. Nếu ứng dụng tự khai báo adapter hoặc KeyValueTemplate, cần bảo đảm repository được nối với đúng template/operations và không tạo hai cấu hình quét trùng nhau cho cùng interface.

Với một adapter KeyValue khác, cần dùng cơ chế cấu hình repository tương ứng với module tích hợp đó. Interface `KeyValueRepository` là hợp đồng repository; bản thân nó không tự chọn Redis, Map hay một kho lưu trữ khác.

## 4. Thao tác CRUD qua repository

Sau khi hạ tầng repository được cấu hình và bean đã được tạo, có thể inject repository vào service bằng constructor injection:

~~~java
import java.util.Optional;

import org.springframework.stereotype.Service;

@Service
public class ProductService {

    private final ProductRepository products;

    public ProductService(ProductRepository products) {
        this.products = products;
    }

    public Product create(Product product) {
        return products.save(product);
    }

    public Optional<Product> find(String id) {
        return products.findById(id);
    }

    public boolean exists(String id) {
        return products.existsById(id);
    }

    public void delete(String id) {
        products.deleteById(id);
    }
}
~~~

Các thao tác phổ biến được kế thừa từ repository CRUD:

| Thao tác | API | Ý nghĩa |
|---|---|---|
| Lưu | `save(entity)` | Ghi entity vào keyspace tương ứng theo ID |
| Tìm một bản ghi | `findById(id)` | Tìm theo ID và trả về `Optional` |
| Kiểm tra tồn tại | `existsById(id)` | Kiểm tra có bản ghi với ID đó hay không |
| Đếm | `count()` | Đếm bản ghi trong phạm vi repository |
| Lấy danh sách | `findAll()` | Đọc các entity trong phạm vi repository |
| Xóa một bản ghi | `deleteById(id)` | Xóa bản ghi theo ID |
| Xóa toàn bộ | `deleteAll()` | Xóa dữ liệu thuộc phạm vi repository/keyspace của entity |

Phạm vi của `deleteAll()` cần được hiểu theo keyspace mà entity được ánh xạ tới. Nếu nhiều kiểu entity cùng dùng một keyspace, thao tác xóa toàn bộ của repository có thể ảnh hưởng đến dữ liệu của các kiểu đó. Chỉ dùng khi đã xác định rõ phạm vi dữ liệu.

`save` là thao tác lưu theo hợp đồng repository. Không nên suy ra rằng mọi adapter đều có cùng cơ chế tạo ID, transaction hoặc kiểm soát đồng thời như một cơ sở dữ liệu quan hệ. Nếu ứng dụng cần sinh ID, hãy chủ động tạo ID hoặc cấu hình cơ chế phù hợp; nếu cần bảo đảm duy nhất nguyên tử, hãy xác minh khả năng của adapter.

## 5. Tạo query method theo tên phương thức

Ngoài CRUD, Spring Data có thể tạo truy vấn từ tên method repository. Ví dụ:

~~~java
import java.util.List;

import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface ProductRepository
        extends KeyValueRepository<Product, String> {

    List<Product> findByName(String name);

    List<Product> findByActiveTrue();
}
~~~

Tên method mô tả thuộc tính cần truy vấn:

- `findByName` tìm các Product có thuộc tính name phù hợp với tham số.
- `findByActiveTrue` tìm các Product có thuộc tính active bằng true.

Việc phân tích tên method dựa trên metadata entity và query engine của Spring Data KeyValue. Khả năng thực thi cụ thể còn phụ thuộc adapter, mapping và các toán tử truy vấn mà store hỗ trợ. Với Map adapter, nên kiểm thử query method quan trọng trên phiên bản Spring Data đang sử dụng, đặc biệt với toán tử so sánh, chuỗi, sắp xếp hoặc truy vấn trên thuộc tính lồng nhau.

Không nên coi query method là ngôn ngữ truy vấn đầy đủ như SQL. Nếu truy vấn cần join, aggregation hoặc chỉ mục phức tạp, hãy đánh giá liệu KeyValue store có phù hợp hay cần dùng kho dữ liệu khác.

## 6. Repository kết nối với template và adapter như thế nào?

Repository là API ở tầng ứng dụng. Hạ tầng Spring Data tạo implementation và ủy quyền các thao tác xuống KeyValueTemplate/KeyValueOperations, sau đó adapter thực hiện thao tác trên backing store.

~~~mermaid
flowchart TD
    A[ProductService] --> B[ProductRepository proxy]
    B --> C[KeyValueTemplate / KeyValueOperations]
    C --> D[KeyValueAdapter]
    D --> E[(Map hoặc kho lưu trữ khác)]
    E --> F[Keyspace products, ID]
~~~

Các thành phần có vai trò khác nhau:

- **Repository:** cung cấp API theo entity và ID, phù hợp với nhu cầu CRUD và query method của ứng dụng.
- **KeyValueTemplate:** cung cấp API thao tác trực tiếp khi cần kiểm soát chi tiết hơn.
- **KeyValueOperations:** định nghĩa hợp đồng thao tác KeyValue mà template và repository sử dụng.
- **KeyValueAdapter:** kết nối hợp đồng KeyValue với cấu trúc lưu trữ cụ thể.
- **Backing store:** nơi dữ liệu thực sự được giữ, chẳng hạn Map trong bộ nhớ hoặc một kho bên ngoài.

Dùng repository khi API CRUD theo entity đáp ứng nhu cầu. Dùng template khi cần thao tác trực tiếp theo keyspace, kiểu entity hoặc query. Không cần tạo một template riêng cho mỗi repository nếu các repository có thể chia sẻ cùng hạ tầng và cùng adapter.

## 7. Kiểm thử repository cơ bản

Một kiểm thử repository nên xác nhận cả định danh, kiểu entity và hành vi lưu trữ. Ví dụ sau minh họa một bài test với Map-backed repository:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.math.BigDecimal;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class ProductRepositoryTest {

    @Autowired
    private ProductRepository products;

    @Test
    void savesAndFindsProductByStringId() {
        Product product = new Product(
            "p-100",
            "Bàn phím cơ",
            new BigDecimal("1250000"),
            true
        );

        products.save(product);

        Product loaded = products.findById("p-100").orElseThrow();

        assertThat(loaded.getId()).isEqualTo("p-100");
        assertThat(loaded.getName()).isEqualTo("Bàn phím cơ");
    }
}
~~~

Ví dụ dùng Spring Boot test để minh họa việc lấy repository bean từ application context. Nếu dự án không dùng Spring Boot, có thể dùng test context Spring phù hợp với cấu hình repository. Cần bảo đảm mỗi test có store độc lập hoặc dọn dữ liệu sau khi chạy để tránh kết quả phụ thuộc thứ tự test.

Các tình huống nên kiểm tra:

1. Lưu entity và tìm lại bằng đúng kiểu ID.
2. Tìm ID không tồn tại và xác nhận kết quả rỗng.
3. Cập nhật entity với ID hiện có và kiểm tra dữ liệu sau khi đọc.
4. Xóa theo ID và xác nhận bản ghi không còn.
5. Chạy query method với dữ liệu nhiều giá trị khác nhau.
6. Kiểm tra hành vi khi nhiều entity dùng chung keyspace.
7. Xác nhận repository được nối với adapter dự kiến.

## 8. Những lỗi khai báo thường gặp

**Sai kiểu ID trong generic.** Entity có `@Id Long id` nhưng repository khai báo `KeyValueRepository<Product, String>`. Hãy đồng bộ kiểu ID giữa entity và repository.

**Thiếu metadata ID.** Entity không có thuộc tính được nhận diện là ID hoặc mapping không đọc được giá trị ID. Hãy khai báo `@Id` và bảo đảm mapping context nhận diện đúng.

**Repository không được quét.** Interface tồn tại nhưng không có bean khi inject. Kiểm tra `@EnableMapRepositories`, package scan và cấu hình adapter/template.

**Nhầm repository với adapter.** Kế thừa `KeyValueRepository` không tự chọn nơi lưu trữ. Cần có hạ tầng repository và adapter tương ứng.

**Dùng keyspace chung nhưng ID không duy nhất.** Hai loại entity có thể ghi đè cùng vị trí nếu dùng cùng ID trong một keyspace. Hãy tách keyspace hoặc chuẩn hóa ID.

**Giả định query method luôn hỗ trợ mọi biểu thức.** Kiểm tra khả năng của query engine và adapter bằng test thay vì giả định mọi toán tử đều có thể chạy.

## 9. Checklist định nghĩa repository

- [ ] Entity có thuộc tính ID được mapping nhận diện, thường đánh dấu bằng `@Id`.
- [ ] Entity được ánh xạ vào keyspace có chủ đích.
- [ ] Generic đầu tiên của repository là đúng kiểu entity.
- [ ] Generic thứ hai của repository khớp kiểu thuộc tính ID.
- [ ] Repository được bật và nằm trong phạm vi package scan.
- [ ] Repository sử dụng đúng KeyValueTemplate/adapter.
- [ ] Query method chỉ dùng các thuộc tính tồn tại và được query engine hỗ trợ.
- [ ] Đã kiểm tra phạm vi của `deleteAll()` khi keyspace được chia sẻ.
- [ ] Đã viết test cho lưu, tìm, cập nhật, xóa và query.

Khi định nghĩa đúng kiểu entity và kiểu ID, repository trở thành hợp đồng rõ ràng giữa tầng dịch vụ và hạ tầng lưu trữ. Spring Data đảm nhiệm việc tạo implementation và kết nối thao tác với KeyValueTemplate cùng adapter, còn ứng dụng giữ được API có kiểu an toàn theo mô hình dữ liệu của mình.

