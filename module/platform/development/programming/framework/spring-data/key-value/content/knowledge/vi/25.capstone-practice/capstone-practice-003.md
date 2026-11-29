# Tách dữ liệu theo keyspace và kiểm chứng phạm vi định danh

Trong bài thực hành tổng hợp này, bạn xây dựng một catalog nhỏ bằng Spring Data KeyValue và Map-backed adapter. Catalog có hai loại dữ liệu: Product và ServicePlan. Cả hai cùng dùng ID dạng String, và cố ý có thể dùng cùng giá trị ID, nhưng được lưu trong hai keyspace riêng.

Mục tiêu là chứng minh một định danh trong Spring Data KeyValue không chỉ là ID. Vị trí của entity được xác định bởi cặp **keyspace + ID**. Khi keyspace tách biệt, cùng một ID có thể tồn tại độc lập. Khi hai loại entity dùng chung keyspace, cùng ID có thể va chạm và một thao tác xóa theo keyspace có thể ảnh hưởng đến nhiều loại dữ liệu.

Bạn sẽ cấu hình Map repositories, khai báo entity và repository, lưu rồi đọc lại dữ liệu, kiểm tra phạm vi đếm/xóa, sau đó tạo một tình huống dùng chung keyspace để quan sát lỗi khóa trùng.

## 1. Kết quả cần đạt

Sau khi hoàn thành, ứng dụng cần chứng minh được các hành vi sau:

1. Product và ServicePlan được ánh xạ vào hai keyspace riêng.
2. Hai entity có thể dùng cùng ID item-001 mà không ghi đè lẫn nhau.
3. Repository và KeyValueOperations đọc đúng entity theo ID và kiểu.
4. count, findAll và deleteAll được giới hạn theo keyspace của entity.
5. Xóa Product không làm mất ServicePlan có cùng ID.
6. Khi hai loại entity cố ý dùng chung keyspace và cùng ID, thao tác insert-only phát hiện khóa đã tồn tại.
7. Test có thể chạy lặp lại mà không phụ thuộc thứ tự hoặc dữ liệu còn sót.

Sơ đồ lưu trữ sau khi cấu hình đúng:

~~~text
catalog-products
└── item-001 -> Product("item-001", "Bàn phím cơ")

catalog-plans
└── item-001 -> ServicePlan("item-001", "Bảo hành mở rộng")
~~~

Cùng một giá trị ID xuất hiện ở hai keyspace, nhưng đó là hai entry khác nhau.

## 2. Khởi tạo cấu hình Map repositories

Tạo package ví dụ com.example.keyvalue.capstone. Bật Map repositories cho package chứa repository:

~~~java
package com.example.keyvalue.capstone;

import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(basePackageClasses = ProductRepository.class)
public class KeyValueConfiguration {
}
~~~

basePackageClasses yêu cầu Spring quét package chứa ProductRepository. Đặt ServicePlanRepository trong cùng package để cả hai repository được phát hiện.

Map adapter là lựa chọn phù hợp cho bài thực hành trong một JVM. Dữ liệu được giữ trong bộ nhớ của tiến trình và sẽ mất khi tiến trình kết thúc nếu ứng dụng không bổ sung persistence riêng.

## 3. Khai báo Product và ServicePlan

Mỗi entity có thuộc tính ID được đánh dấu bằng org.springframework.data.annotation.Id. Dùng @KeySpace để đặt tên keyspace tường minh:

~~~java
package com.example.keyvalue.capstone;

import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("catalog-products")
public class Product {

    @Id
    private String id;

    private String name;

    protected Product() {
    }

    public Product(String id, String name) {
        this.id = id;
        this.name = name;
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }
}
~~~

Entity thứ hai dùng cùng kiểu ID nhưng keyspace khác:

~~~java
package com.example.keyvalue.capstone;

import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("catalog-plans")
public class ServicePlan {

    @Id
    private String id;

    private String name;

    protected ServicePlan() {
    }

    public ServicePlan(String id, String name) {
        this.id = id;
        this.name = name;
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }
}
~~~

Hai entity cùng có ID String, nhưng mapping metadata cung cấp keyspace riêng:

| Entity | Thuộc tính ID | Keyspace |
|---|---|---|
| Product | String id | catalog-products |
| ServicePlan | String id | catalog-plans |

Không dùng tên class hoặc package làm quy tắc định danh ngầm trong code nghiệp vụ. Đặt keyspace rõ ràng giúp thay đổi tên class mà không vô tình thay đổi phạm vi lưu trữ.

## 4. Khai báo repository theo đúng kiểu ID

Mỗi repository khai báo entity type và ID type tương ứng:

~~~java
package com.example.keyvalue.capstone;

import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface ProductRepository
        extends KeyValueRepository<Product, String> {
}
~~~

~~~java
package com.example.keyvalue.capstone;

import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface ServicePlanRepository
        extends KeyValueRepository<ServicePlan, String> {
}
~~~

Tham số generic thứ nhất là kiểu entity; tham số thứ hai là kiểu của thuộc tính @Id. Nếu entity đổi ID sang UUID, repository cũng phải đổi generic ID và các lời gọi service cần dùng cùng kiểu.

## 5. Tạo service thao tác hai keyspace

Service nhận hai repository qua constructor injection. Các phương thức không cần tự ghép keyspace với ID; repository dùng mapping metadata của entity:

~~~java
package com.example.keyvalue.capstone;

import java.util.Optional;

import org.springframework.stereotype.Service;

@Service
public class CatalogService {

    private final ProductRepository products;
    private final ServicePlanRepository plans;

    public CatalogService(
            ProductRepository products,
            ServicePlanRepository plans) {
        this.products = products;
        this.plans = plans;
    }

    public Product saveProduct(Product product) {
        return products.save(product);
    }

    public ServicePlan savePlan(ServicePlan plan) {
        return plans.save(plan);
    }

    public Optional<Product> findProduct(String id) {
        return products.findById(id);
    }

    public Optional<ServicePlan> findPlan(String id) {
        return plans.findById(id);
    }

    public void deleteProduct(String id) {
        products.deleteById(id);
    }
}
~~~

Điểm cần chú ý: findById("item-001") ở ProductRepository và cùng lời gọi ở ServicePlanRepository không truy cập cùng một vùng lưu trữ. Mỗi repository biết kiểu entity mà nó quản lý và phân giải keyspace tương ứng.

## 6. Lưu cùng ID vào hai keyspace và đọc lại

Dùng cùng một ID cho cả hai entity:

~~~java
String id = "item-001";

Product savedProduct = catalogService.saveProduct(
    new Product(id, "Bàn phím cơ")
);

ServicePlan savedPlan = catalogService.savePlan(
    new ServicePlan(id, "Bảo hành mở rộng")
);

Product product = catalogService.findProduct(id).orElseThrow();
ServicePlan plan = catalogService.findPlan(id).orElseThrow();
~~~

Kết quả mong đợi:

~~~text
Product:
  id   = item-001
  name = Bàn phím cơ

ServicePlan:
  id   = item-001
  name = Bảo hành mở rộng
~~~

Hai bản ghi cùng tồn tại vì địa chỉ lưu trữ thực tế khác nhau:

- ("catalog-products", "item-001")
- ("catalog-plans", "item-001")

Không cần tạo ID khác nhau chỉ để tránh xung đột giữa hai keyspace độc lập. Tuy nhiên, ID vẫn phải duy nhất trong phạm vi keyspace mà entity sử dụng.

## 7. Kiểm chứng bằng KeyValueOperations

Repository phù hợp cho CRUD theo entity. Khi cần xác minh trực tiếp qua API template, có thể inject KeyValueOperations:

~~~java
package com.example.keyvalue.capstone;

import java.util.Optional;

import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.stereotype.Component;

@Component
public class CatalogInspector {

    private final KeyValueOperations operations;

    public CatalogInspector(KeyValueOperations operations) {
        this.operations = operations;
    }

    public Optional<Product> findProduct(String id) {
        return operations.findById(id, Product.class);
    }

    public Optional<ServicePlan> findPlan(String id) {
        return operations.findById(id, ServicePlan.class);
    }

    public long countProducts() {
        return operations.count(Product.class);
    }

    public long countPlans() {
        return operations.count(ServicePlan.class);
    }
}
~~~

Ở cấp KeyValueOperations, truyền kiểu entity để template phân giải keyspace và áp dụng mapping. Không truyền String.class chỉ vì ID có kiểu String; tham số Class<T> ở đây là kiểu entity cần đọc.

Có thể dùng inspector để kiểm tra cùng ID được tìm thấy độc lập qua hai kiểu:

~~~java
assertThat(inspector.findProduct("item-001")).isPresent();
assertThat(inspector.findPlan("item-001")).isPresent();
assertThat(inspector.countProducts()).isEqualTo(1L);
assertThat(inspector.countPlans()).isEqualTo(1L);
~~~

## 8. Kiểm tra phạm vi xóa

Xóa Product theo ID:

~~~java
catalogService.deleteProduct("item-001");
~~~

Sau đó kiểm tra:

~~~java
assertThat(products.findById("item-001")).isEmpty();
assertThat(plans.findById("item-001")).isPresent();
~~~

Product biến mất khỏi catalog-products, còn ServicePlan vẫn ở catalog-plans.

Tương tự, products.deleteAll() chỉ nên được dùng trong phạm vi keyspace mà ProductRepository quản lý. Vì hai entity đã được tách keyspace, dọn Product không xóa ServicePlan.

Không nhầm thao tác xóa theo entity với thao tác xóa toàn adapter. Ở cấp adapter, deleteAllOf(keyspace) xóa toàn bộ entry của keyspace được chỉ định; clear() xóa toàn bộ dữ liệu mà adapter quản lý. Chỉ dùng clear() trong test hoặc môi trường có thể reset toàn bộ store.

## 9. Tạo tình huống lỗi: hai entity dùng chung keyspace

Bây giờ tạo hai entity thử nghiệm cùng ánh xạ vào catalog-shared:

~~~java
package com.example.keyvalue.capstone;

import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("catalog-shared")
public class SharedProduct {

    @Id
    private String id;

    private String name;

    protected SharedProduct() {
    }

    public SharedProduct(String id, String name) {
        this.id = id;
        this.name = name;
    }

    public String getId() {
        return id;
    }
}
~~~

~~~java
package com.example.keyvalue.capstone;

import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("catalog-shared")
public class SharedServicePlan {

    @Id
    private String id;

    private String name;

    protected SharedServicePlan() {
    }

    public SharedServicePlan(String id, String name) {
        this.id = id;
        this.name = name;
    }

    public String getId() {
        return id;
    }
}
~~~

Hai kiểu entity giờ dùng chung keyspace. Nếu cả hai cùng dùng ID shared-001, chúng cạnh tranh cùng một vị trí lưu trữ. Để thể hiện create-only, dùng KeyValueOperations.insert(id, entity):

~~~java
String sharedId = "shared-001";

operations.insert(
    sharedId,
    new SharedProduct(sharedId, "Chuột")
);

assertThatThrownBy(() ->
    operations.insert(
        sharedId,
        new SharedServicePlan(sharedId, "Bảo hành")
    )
).isInstanceOf(DuplicateKeyException.class);
~~~

Lần insert thứ hai bị từ chối vì keyspace đã có ID đó. Đây là hành vi khác với save(): repository save dùng entity state detection để chọn insert hoặc update. Không dùng save như một cam kết create-only khi cần từ chối ID đã tồn tại.

Trong thiết kế thật, hãy chọn một trong hai hướng:

- Tách keyspace khi hai loại entity có vòng đời và quy tắc định danh riêng.
- Dùng chung keyspace khi chủ đích là cùng một namespace, đồng thời thiết kế ID duy nhất trên toàn namespace và quản lý type mapping rõ ràng.

## 10. Kiểm thử tích hợp cho phạm vi định danh

Test sau kiểm tra hai entity có thể dùng cùng ID ở hai keyspace riêng, và thao tác xóa một bên không ảnh hưởng bên còn lại:

~~~java
package com.example.keyvalue.capstone;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class KeyspaceIsolationIntegrationTest {

    @Autowired
    private ProductRepository products;

    @Autowired
    private ServicePlanRepository plans;

    @BeforeEach
    void clean() {
        products.deleteAll();
        plans.deleteAll();
    }

    @Test
    void sameIdIsIndependentAcrossDifferentKeyspaces() {
        String id = "item-001";

        products.save(new Product(id, "Bàn phím cơ"));
        plans.save(new ServicePlan(id, "Bảo hành mở rộng"));

        Product product = products.findById(id).orElseThrow();
        ServicePlan plan = plans.findById(id).orElseThrow();

        assertThat(product.getName()).isEqualTo("Bàn phím cơ");
        assertThat(plan.getName()).isEqualTo("Bảo hành mở rộng");
        assertThat(products.count()).isEqualTo(1L);
        assertThat(plans.count()).isEqualTo(1L);

        products.deleteById(id);

        assertThat(products.findById(id)).isEmpty();
        assertThat(plans.findById(id)).isPresent();
    }
}
~~~

Test cho trường hợp dùng chung keyspace:

~~~java
package com.example.keyvalue.capstone;

import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.dao.DuplicateKeyException;
import org.springframework.data.keyvalue.core.KeyValueOperations;

@SpringBootTest
class SharedKeyspaceCollisionTest {

    @Autowired
    private KeyValueOperations operations;

    @Test
    void insertRejectsDuplicateIdInSharedKeyspace() {
        String id = UUID.randomUUID().toString();

        operations.insert(id, new SharedProduct(id, "Chuột"));

        assertThatThrownBy(() ->
            operations.insert(
                id,
                new SharedServicePlan(id, "Bảo hành")
            )
        ).isInstanceOf(DuplicateKeyException.class);

        operations.delete(id, SharedProduct.class);
    }
}
~~~

Dùng ID ngẫu nhiên để test không phụ thuộc dữ liệu từ lần chạy trước. Test cần dùng cùng application context/adapter cho cả hai thao tác để thật sự kiểm tra cùng keyspace.

## 11. Chẩn đoán khi kết quả không như mong đợi

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Ghi Product nhưng đọc bằng ServicePlan trả rỗng | Hai entity dùng keyspace riêng | Đọc bằng đúng repository/entity type |
| Cùng ID nhưng hai entity ghi đè | Hai entity dùng chung keyspace | Kiểm tra @KeySpace và ID |
| Insert báo DuplicateKeyException | Cặp keyspace + ID đã tồn tại | Kiểm tra dữ liệu seed, test cleanup và generator |
| findById trả rỗng sau save | Sai keyspace, ID runtime type hoặc adapter instance | So sánh metadata lúc ghi/đọc và bean wiring |
| Xóa một loại làm mất loại khác | Hai loại cùng keyspace và thao tác xóa theo keyspace | Tách keyspace hoặc thiết kế quy tắc xóa theo type |
| Test chạy riêng thì pass, chạy cả suite thì fail | Store dùng chung giữa test hoặc dữ liệu chưa được dọn | Cô lập context/store và tạo ID duy nhất |

Khi log chẩn đoán, ghi đủ ba thông tin: entity type, keyspace đã phân giải và ID kèm runtime type. Chỉ log ID dạng chuỗi có thể che giấu trường hợp "42" và 42L là hai khóa khác nhau trong Map.

## 12. Mở rộng capstone

Sau khi test cơ bản chạy đúng, có thể mở rộng theo các hướng:

1. Thêm Customer với keyspace riêng và cố ý tái sử dụng ID item-001.
2. Thêm query method cho Product và xác nhận query chỉ chạy trên keyspace của Product.
3. Dùng KeyValueTemplate để đếm, đọc và xóa theo entity type.
4. Tạo test cho hai entity cùng keyspace nhưng khác ID để chứng minh chúng có thể cùng tồn tại.
5. Thử thay keyspace của ServicePlan rồi quan sát dữ liệu cũ không tự chuyển sang keyspace mới.
6. Thêm migration nhỏ đọc keyspace cũ và ghi sang keyspace mới, sau đó đối chiếu số lượng.
7. Chạy ứng dụng trong hai JVM riêng để xác nhận Map adapter không chia sẻ dữ liệu giữa process.

Với mỗi mở rộng, hãy viết trước điều kiện mong đợi rồi mới thay đổi code. Điều đó giúp phân biệt lỗi mapping, lỗi định danh và giới hạn vốn có của Map adapter.

## 13. Tiêu chí hoàn thành

- [ ] Có cấu hình @EnableMapRepositories quét đúng package.
- [ ] Product và ServicePlan có @Id và @KeySpace tường minh.
- [ ] Hai repository khai báo đúng generic entity và ID type.
- [ ] Lưu được hai entity cùng ID ở hai keyspace riêng.
- [ ] Đọc lại đúng entity qua repository và KeyValueOperations.
- [ ] Count của từng entity phản ánh đúng phạm vi.
- [ ] Xóa Product không ảnh hưởng ServicePlan.
- [ ] Biến thể dùng chung keyspace thể hiện được va chạm ID.
- [ ] Test duplicate insert xác nhận DuplicateKeyException.
- [ ] Test dọn dữ liệu và có thể chạy lặp lại.
- [ ] Có ghi chú rõ Map store là dữ liệu trong bộ nhớ của JVM.

Bài thực hành hoàn tất khi bạn giải thích được vì sao cùng một ID có thể hợp lệ ở hai keyspace khác nhau, nhưng có thể xung đột khi dùng chung keyspace. Đây là nền tảng để thiết kế namespace, chọn kiểu ID và giới hạn phạm vi thao tác trong Spring Data KeyValue.

## Tài liệu tham khảo

- [Spring Data KeyValue — Core Concepts](https://docs.spring.io/spring-data/keyvalue/reference/repositories/core-concepts.html)
- [Spring Data KeyValue — Map Repositories](https://docs.spring.io/spring-data/keyvalue/reference/4.1/keyvalue/repository/map-repositories.html)
- [KeyValueOperations API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/KeyValueOperations.html)
- [KeyValueTemplate API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/KeyValueTemplate.html)
- [KeyValueRepository API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/repository/KeyValueRepository.html)

