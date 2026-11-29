# Tách cấu hình lưu trữ thử nghiệm khỏi cấu hình môi trường thực

Ứng dụng Spring Data KeyValue thường cần nhiều cấu hình lưu trữ theo môi trường. Khi chạy unit test hoặc repository integration test, Map adapter trong bộ nhớ giúp kiểm thử nhanh và không phụ thuộc hạ tầng bên ngoài. Khi chạy staging hoặc production, ứng dụng có thể cần một adapter kết nối store thật, cùng endpoint, thông tin xác thực và giới hạn tài nguyên riêng.

Hai cấu hình cần được tách rõ để test không vô tình kết nối production, còn production không khởi động với Map adapter chỉ tồn tại trong bộ nhớ. Spring Profiles, cấu hình Java tách biệt và property source theo môi trường là những cơ chế phù hợp để chọn đúng adapter tại thời điểm tạo ApplicationContext.

Trong module `SPRING_DATA_KEY_VALUE`, entity được ánh xạ vào keyspace và được thao tác qua `KeyValueTemplate` hoặc repository. Bài học này trình bày cách dùng Map repositories trong test, cấu hình adapter thật trong môi trường triển khai, kích hoạt profile, cô lập dữ liệu kiểm thử và xác minh ứng dụng đã nạp đúng cấu hình.

## 1. Tách cấu hình theo trách nhiệm

Một ứng dụng có thể chia cấu hình thành ba phần:

| Phần cấu hình | Nội dung | Ví dụ |
|---|---|---|
| Cấu hình chung | Bean và thành phần không phụ thuộc môi trường | Service, controller, validation, mapping |
| Cấu hình test | Adapter và repository dùng trong kiểm thử | `MapKeyValueAdapter`, keyspace trong bộ nhớ |
| Cấu hình môi trường thực | Adapter và thông tin kết nối store thật | Endpoint, credential, timeout, pool và retry |

Không đặt thông tin kết nối production trong cấu hình test. Cũng không dùng một bean `KeyValueOperations` duy nhất rồi thay đổi ngầm adapter theo trạng thái runtime của test. Chọn cấu hình tường minh giúp xác định adapter ngay khi Spring tạo ApplicationContext.

Một cấu trúc package có thể tổ chức như sau:

```text
com.example.keyvalue
├── application
│   └── ProductService.java
├── domain
│   └── Product.java
├── repository
│   └── ProductRepository.java
└── config
    ├── CommonConfiguration.java
    ├── TestKeyValueConfiguration.java
    └── ProductionKeyValueConfiguration.java
```

`CommonConfiguration` chứa các bean dùng chung. Hai lớp cấu hình lưu trữ được kích hoạt theo profile tương ứng và cùng tạo ra hợp đồng mà service cần, ví dụ `ProductRepository` hoặc `KeyValueOperations`.

## 2. Dùng Spring Profiles để chọn adapter

Spring Profile cho phép đăng ký bean hoặc cấu hình chỉ khi profile tương ứng đang hoạt động. Có thể dùng `@Profile("test")` cho cấu hình Map và `@Profile("prod")` cho cấu hình adapter production.

Ví dụ cấu hình Map dành cho test:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration(proxyBeanMethods = false)
@Profile("test")
@EnableMapRepositories(basePackageClasses = ProductRepository.class)
public class TestKeyValueConfiguration {
}
```

`@EnableMapRepositories` kích hoạt Map repository infrastructure trong phạm vi package chứa `ProductRepository`. Map adapter cung cấp store trong bộ nhớ để test thao tác qua repository thật.

Với môi trường production, dùng cấu hình riêng cho adapter được chọn. Nếu adapter triển khai trên abstraction KeyValue chung, có thể đăng ký `KeyValueOperations` bằng `KeyValueTemplate`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;
import org.springframework.data.keyvalue.core.KeyValueAdapter;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.keyvalue.repository.config.EnableKeyValueRepositories;

@Configuration(proxyBeanMethods = false)
@Profile("prod")
@EnableKeyValueRepositories(basePackageClasses = ProductRepository.class)
public class ProductionKeyValueConfiguration {

    @Bean
    KeyValueTemplate keyValueTemplate(KeyValueAdapter productionAdapter) {
        return new KeyValueTemplate(productionAdapter);
    }
}
```

`productionAdapter` là bean `KeyValueAdapter` do integration của store thực tế cung cấp. Bean được đặt tên `keyValueTemplate` theo tham chiếu mặc định mà KeyValue repository configuration sử dụng. Ví dụ không gắn với một nhà cung cấp cụ thể; khi triển khai, thêm dependency và cấu hình adapter tương ứng, rồi kiểm tra hướng dẫn của adapter về transaction, mapping, query và connection lifecycle.

Hai cấu hình cần được thiết kế để không cùng đăng ký hai bộ repository/adapter cho cùng repository interface trong một ApplicationContext. Nếu cấu hình store cụ thể có annotation enable repository riêng, dùng đúng annotation mà integration đó yêu cầu và giới hạn package scan để tránh đăng ký trùng.

## 3. Đặt cấu hình property theo môi trường

Spring Boot tự nạp file cấu hình profile-specific như `application-test.yml` khi profile `test` đang hoạt động. Cấu hình chung có thể giữ những giá trị không nhạy cảm:

```yaml
# application.yml
spring:
  application:
    name: keyvalue-sample

app:
  keyvalue:
    # Các thuộc tính chung, không chứa credential production.
    log-operations: false
```

File test có thể đặt các giá trị phục vụ kiểm thử:

```yaml
# application-test.yml
app:
  keyvalue:
    mode: map
    seed-test-data: false

logging:
  level:
    org.springframework.data: INFO
```

File production chứa tên biến môi trường cho thông tin kết nối:

```yaml
# application-prod.yml
app:
  keyvalue:
    mode: external
    endpoint: ${KEYVALUE_ENDPOINT}
    username: ${KEYVALUE_USERNAME:}
    password: ${KEYVALUE_PASSWORD}
```

Các thuộc tính `app.keyvalue.*` trong ví dụ chỉ có tác dụng khi ứng dụng bind và sử dụng chúng, chẳng hạn qua `@ConfigurationProperties`. Không thêm property chỉ để mô tả nếu không có code tiêu thụ nó. Credential thật được truyền qua biến môi trường hoặc secret manager của môi trường triển khai; không commit giá trị bí mật vào repository.

Không cần khai báo `spring.profiles.active` bên trong `application-test.yml` hoặc `application-prod.yml`. Profile cần được chọn từ bên ngoài file profile-specific, ví dụ `@ActiveProfiles` trong test, biến môi trường `SPRING_PROFILES_ACTIVE`, tham số dòng lệnh hoặc cấu hình của nền tảng triển khai.

## 4. Kích hoạt test profile trong Spring Test

Với repository integration test, `@ActiveProfiles("test")` yêu cầu Spring Test tạo ApplicationContext với profile `test`:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
@ActiveProfiles("test")
class ProductRepositoryIntegrationTest {

    @Autowired
    private ProductRepository repository;

    @Test
    void shouldSaveAndLoadProduct() {
        Product product = new Product("p-test-01", "Keyboard");

        repository.save(product);

        assertEquals(
                "Keyboard",
                repository.findById("p-test-01").orElseThrow().getName()
        );
    }
}
```

`@SpringBootTest` nạp cấu hình ứng dụng Spring Boot rộng hơn, phù hợp khi cần xác minh cả service, repository và các bean liên quan. Nếu chỉ cần một Spring context nhỏ cho repository, có thể dùng `@SpringJUnitConfig(TestKeyValueConfiguration.class)` kết hợp `@ActiveProfiles("test")`; cách này không yêu cầu khởi động toàn bộ ứng dụng Boot.

`@ActiveProfiles` áp dụng cho Spring TestContext. Khi chạy ứng dụng từ terminal hoặc container, profile thường được chọn qua môi trường:

```text
SPRING_PROFILES_ACTIVE=prod
```

Hoặc tham số dòng lệnh:

```text
java -jar app.jar --spring.profiles.active=prod
```

Không dựa vào profile mặc định của IDE để quyết định adapter production. Cấu hình triển khai cần chỉ định profile một cách tường minh.

## 5. Dùng @TestConfiguration khi chỉ test cần bean bổ sung

`@TestConfiguration` phù hợp để khai báo bean chỉ phục vụ test mà không làm thay đổi component scanning của ứng dụng. Lớp này cần được import hoặc khai báo như nested test configuration theo cơ chế Spring Boot Test.

Ví dụ:

```java
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Profile;

@TestConfiguration(proxyBeanMethods = false)
@Profile("test")
public class ProductTestSupportConfiguration {

    @Bean
    ProductFixtureFactory productFixtureFactory() {
        return new ProductFixtureFactory();
    }
}
```

Import cấu hình hỗ trợ trong test:

```java
@SpringBootTest
@ActiveProfiles("test")
@Import(ProductTestSupportConfiguration.class)
class ProductServiceIntegrationTest {
}
```

`@TestConfiguration` không được component scan như một cấu hình ứng dụng thông thường. Import tường minh giúp người đọc biết bean nào được bổ sung riêng cho test. Không đặt adapter production trong test configuration và không dùng `@Primary` để che giấu hai adapter đang cùng tồn tại nếu thiết kế thực sự chỉ cần một adapter.

## 6. Override property trong từng test

Khi chỉ một test cần thay đổi property, có thể dùng `@TestPropertySource`:

```java
@SpringBootTest
@ActiveProfiles("test")
@TestPropertySource(properties = {
        "app.keyvalue.seed-test-data=false",
        "app.keyvalue.log-operations=true"
})
class ProductDiagnosticsTest {
}
```

Các property inline này có độ ưu tiên cao hơn file cấu hình thông thường được nạp cho test context. Chỉ override những giá trị test cần thay đổi; tránh nhân bản toàn bộ `application-test.yml` vào nhiều test class.

Nếu test cần địa chỉ endpoint được cấp động, chẳng hạn khi chạy store thật trong container, có thể dùng `@DynamicPropertySource` để đăng ký property trước khi ApplicationContext khởi tạo:

```java
@DynamicPropertySource
static void registerStoreProperties(DynamicPropertyRegistry registry) {
    registry.add("app.keyvalue.endpoint", storeContainer::getEndpoint);
}
```

Đây là ví dụ khung; `storeContainer` phải được khởi động bởi test infrastructure và cung cấp endpoint thật. `@DynamicPropertySource` hữu ích cho integration test với store bên ngoài, không cần thiết cho Map adapter trong bộ nhớ.

## 7. Cô lập dữ liệu và vòng đời Map store

Map adapter giữ dữ liệu trong bộ nhớ của tiến trình. Trong test, dữ liệu thường tồn tại cùng instance adapter/Map được tạo trong ApplicationContext. Spring Test có thể cache và tái sử dụng context giữa nhiều test class, vì vậy không nên mặc định mỗi test method nhận một Map mới.

Có thể dọn keyspace trước mỗi test:

```java
@BeforeEach
void clearProducts() {
    productRepository.deleteAll();
}
```

Hoặc tạo dữ liệu có ID riêng theo test để tránh va chạm. Khi nhiều repository dùng chung store, chỉ gọi `deleteAll()` trên repository của entity tương ứng; tránh xóa dữ liệu của test khác.

`@DirtiesContext` có thể yêu cầu Spring loại context khỏi cache và tạo lại sau test, nhưng việc tạo lại context tốn thời gian. Chỉ dùng khi test thay đổi trạng thái cấu hình/bean mà không thể khôi phục an toàn bằng cleanup. Với dữ liệu Map thông thường, dọn keyspace thường đơn giản hơn.

Nếu bật parallel test execution, các test dùng cùng context và cùng Map có thể đọc/ghi cùng dữ liệu. Cần dùng store/context riêng hoặc thiết kế test data có namespace riêng. Việc một Map implementation hỗ trợ một số thao tác đồng thời không làm toàn bộ chuỗi CRUD hay quy tắc nghiệp vụ trở thành atomic.

## 8. Bảo đảm test không nạp nhầm cấu hình production

Một số kiểm tra có thể được thêm vào test để phát hiện profile sai ngay khi khởi động:

```java
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.core.env.Environment;
import org.springframework.core.env.Profiles;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;

@SpringBootTest
@ActiveProfiles("test")
class ActiveProfileTest {

    @Autowired
    Environment environment;

    @Test
    void shouldRunWithTestProfile() {
        assertTrue(environment.acceptsProfiles(Profiles.of("test")));
    }
}
```

Ngoài profile, có thể kiểm tra loại bean hoặc adapter đang được inject nếu ứng dụng công khai bean đó. Với Map repositories, mục tiêu là xác nhận repository test dùng Map adapter trong cùng context. Với production integration test, mục tiêu là xác nhận adapter thật được cấu hình với endpoint của môi trường kiểm thử.

Không chỉ dựa vào tên file `application-test.yml` để kết luận test profile đang hoạt động. File profile-specific chỉ được nạp khi profile tương ứng được kích hoạt. Nếu profile không được bật, Spring có thể dùng cấu hình mặc định hoặc cấu hình khác trong classpath.

## 9. Tách test nhanh và integration test với store thật

Không phải mọi test đều cần cùng một adapter:

| Nhóm test | Adapter | Mục tiêu |
|---|---|---|
| Unit test service | Mock/fake repository | Kiểm tra quyết định nghiệp vụ nhanh |
| Repository integration test | Map adapter | Kiểm tra repository, mapping cơ bản và CRUD trong bộ nhớ |
| Adapter integration test | Adapter/store thực tế, thường trong môi trường test riêng | Kiểm tra query, durability, transaction, timeout và lỗi của store |
| Deployment smoke test | Cấu hình gần production | Xác minh kết nối, credential và bean được khởi tạo đúng |

Map test nhanh và hữu ích, nhưng không chứng minh adapter production hỗ trợ cùng query keyword, sort, paging, transaction hoặc concurrency. Những đặc tính đó phải được kiểm thử trên adapter thực tế.

Nếu production adapter cần container, chạy integration test với endpoint động và dữ liệu riêng. Không trỏ integration test vào production data chỉ để xác minh kết nối; dùng một instance hoặc database/keyspace kiểm thử riêng.

## 10. Quản lý secrets và cấu hình kết nối

Các thông tin sau không nên nằm trong file cấu hình được commit:

- Password hoặc token truy cập store.
- Private key, certificate hoặc credential cloud.
- Endpoint nội bộ chỉ dùng trong mạng production nếu đó là thông tin nhạy cảm.
- Thông tin định danh người dùng dịch vụ.

Thay vào đó, dùng biến môi trường hoặc secret manager của nền tảng. Có thể bind bằng `@ConfigurationProperties` và bật validation để ứng dụng dừng sớm nếu production thiếu cấu hình bắt buộc.

Ví dụ property binding:

```java
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@Validated
@ConfigurationProperties(prefix = "app.keyvalue")
public record KeyValueConnectionProperties(
        String endpoint,
        String username,
        String password
) {
}
```

Đăng ký record bằng `@ConfigurationPropertiesScan` trên class ứng dụng hoặc `@EnableConfigurationProperties(KeyValueConnectionProperties.class)` trên cấu hình tương ứng. Với production, có thể bổ sung `@NotBlank` cho endpoint và credential bắt buộc theo store. Với test Map, không nên yêu cầu credential production nếu Map adapter không dùng chúng. Nếu validation hiện áp dụng cho mọi profile, hãy tách property class hoặc điều kiện validation sao cho test không phải khai báo giá trị giả chỉ để vượt qua kiểm tra production.

## 11. Các lỗi thường gặp

**Không kích hoạt test profile.** `application-test.yml` không tự có hiệu lực nếu `test` chưa được kích hoạt. Dùng `@ActiveProfiles("test")` hoặc cấu hình test runner rõ ràng.

**Đặt `spring.profiles.active` trong file profile-specific.** Chọn profile từ môi trường chạy, `@ActiveProfiles` hoặc dòng lệnh; không để file `application-test.yml` tự kích hoạt chính nó.

**Cả cấu hình test và production cùng tạo repository.** Giới hạn profile và package scanning để chỉ có một repository infrastructure cho cùng interface trong mỗi context.

**Dùng Map test để kết luận production store có durability.** Map giữ dữ liệu trong bộ nhớ; restart tiến trình sẽ làm mất dữ liệu. Durability phải được xác minh với adapter/store thật.

**Dùng `@DirtiesContext` cho mọi test.** Tạo lại context làm test suite chậm. Ưu tiên cleanup dữ liệu nếu có thể.

**Commit credential vào YAML.** Dùng environment variable hoặc secret manager, và không log giá trị nhạy cảm.

**Để test chạy song song trên cùng keyspace.** Dùng store/context riêng hoặc namespace dữ liệu; không gọi `deleteAll()` đồng thời trên cùng store dùng chung.

**Giả định mọi adapter có cùng query semantics.** Kiểm tra keyword, sort, paging, transaction và concurrency trên adapter production bằng integration test riêng.

## 12. Quy trình thiết lập môi trường

Khi đưa Spring Data KeyValue vào ứng dụng, có thể triển khai theo thứ tự:

1. Tạo cấu hình chung cho service, controller và thành phần không phụ thuộc store.
2. Tạo `TestKeyValueConfiguration` với `@Profile("test")` và `@EnableMapRepositories`.
3. Tạo cấu hình production riêng với `@Profile("prod")`, adapter thật và `KeyValueOperations`/`KeyValueTemplate` tương ứng.
4. Giới hạn repository scan để mỗi ApplicationContext chỉ đăng ký một repository infrastructure phù hợp.
5. Tách `application-test.yml` và `application-prod.yml`; giữ credential ngoài source control.
6. Dùng `@ActiveProfiles("test")` trong repository integration test.
7. Dọn keyspace hoặc cô lập Map store giữa test method/class.
8. Thêm test kiểm tra profile và adapter đang được sử dụng.
9. Chạy integration test riêng với store thật nếu cần xác minh query, transaction, durability hoặc connection behavior.
10. Cấu hình profile production tường minh trong môi trường triển khai và kiểm tra ứng dụng fail fast khi thiếu property bắt buộc.

## 13. Checklist trước khi triển khai

- [ ] Test profile luôn được kích hoạt tường minh.
- [ ] Map adapter chỉ được đăng ký trong test context hoặc môi trường phù hợp.
- [ ] Production profile đăng ký adapter thật và đúng repository infrastructure.
- [ ] Hai cấu hình không tạo bean repository trùng lặp.
- [ ] Repository scan chỉ bao phủ các package dự kiến.
- [ ] Dữ liệu Map được dọn hoặc cô lập giữa các test.
- [ ] Test không dùng transaction rollback như cơ chế cleanup mặc định cho Map.
- [ ] Credential được lấy từ biến môi trường hoặc secret manager.
- [ ] Integration test của adapter thật dùng store và dữ liệu kiểm thử riêng.
- [ ] Query, sort, paging, concurrency và durability được kiểm chứng trên adapter sẽ triển khai.
- [ ] Production profile được chỉ định tường minh khi chạy ứng dụng.

Tách cấu hình test khỏi cấu hình môi trường thực giúp repository được kiểm thử nhanh với Map adapter trong khi production dùng đúng store được chọn. Profile, property source và repository scanning cần phối hợp nhất quán; sau đó mỗi adapter vẫn cần được kiểm chứng theo khả năng và giới hạn riêng của nó.
