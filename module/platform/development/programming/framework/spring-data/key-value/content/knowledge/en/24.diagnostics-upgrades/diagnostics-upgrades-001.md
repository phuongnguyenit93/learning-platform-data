# Không tạo được repository do phạm vi quét hoặc cấu hình kích hoạt

## Bối cảnh

Khi tích hợp Spring Data KeyValue vào ứng dụng Spring Boot, một repository interface có thể biên dịch bình thường nhưng không xuất hiện thành Spring bean lúc khởi động. Khi đó, service inject repository sẽ gặp lỗi `NoSuchBeanDefinitionException` hoặc `No qualifying bean of type ... available`.

Với Map repositories, Spring Data cần được kích hoạt bằng `@EnableMapRepositories` và phải quét đúng package chứa repository interface. Phạm vi quét repository là một cấu hình riêng; việc ứng dụng có `@SpringBootApplication`, `@ComponentScan` hoặc entity có `@KeySpace` không tự động chứng minh repository đã được đăng ký.

Module `SPRING_DATA_KEY_VALUE` tập trung vào entity, keyspace, `KeyValueTemplate`, repository và Map adapter. Bài này hướng dẫn kiểm tra annotation kích hoạt, package scan, điều kiện để interface được nhận diện, cấu hình template, nhiều application context và cách chẩn đoán khi repository bean không được tạo.

## 1. Phân biệt component scan và repository scan

Spring Boot dùng component scan để tìm các bean thông thường như `@Component`, `@Service`, `@Controller` và các class `@Configuration`. Spring Data dùng repository configuration để tìm interface kế thừa `Repository` và tạo implementation proxy cho chúng.

Hai cơ chế có liên quan nhưng không giống nhau:

| Cơ chế | Tìm loại thành phần | Cấu hình thường gặp |
| --- | --- | --- |
| Component scan | Configuration class, service, controller, component | `@SpringBootApplication`, `@ComponentScan` |
| Repository scan | Interface repository của Spring Data | `@EnableMapRepositories` |
| Entity mapping | Kiểu domain, ID, keyspace và property metadata | Mapping context, `@Id`, `@KeySpace` |

`@ComponentScan` không thay thế `@EnableMapRepositories`. Repository interface thường không cần gắn `@Component` hoặc `@Repository` để được tạo; repository factory sẽ đăng ký bean dựa trên interface và metadata.

Tương tự, `@KeySpace("customers")` mô tả namespace dùng để lưu entity. Annotation này không kích hoạt repository scanning và không làm cho interface nằm ngoài phạm vi quét tự động xuất hiện.

## 2. Kích hoạt Map repositories bằng @EnableMapRepositories

Với Map adapter, annotation kích hoạt repository infrastructure là:

```java
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@SpringBootApplication
@EnableMapRepositories
public class KeyValueApplication {

    public static void main(String[] args) {
        SpringApplication.run(KeyValueApplication.class, args);
    }
}
```

`@EnableMapRepositories` đăng ký infrastructure cần thiết để tạo Map repository. Nếu không có annotation này hoặc một cấu hình tương đương được import vào application context, interface `CrudRepository` không tự trở thành Map repository.

Hãy chọn annotation phù hợp với store. `@EnableJpaRepositories` kích hoạt JPA repository infrastructure, còn `@EnableMapRepositories` dành cho Map adapter. Dùng annotation của một module khác có thể khiến repository được xử lý bởi factory không phù hợp hoặc không được xử lý như Map repository.

Đặt annotation trên class cấu hình được Spring nạp vào context. Có thể đặt trực tiếp trên class ứng dụng như ví dụ, hoặc tách ra một `@Configuration` riêng. Nếu class cấu hình nằm ngoài phạm vi component scan và cũng không được import, annotation trên class đó sẽ không được xử lý.

## 3. Phạm vi quét mặc định

Nếu không khai báo `basePackages` hoặc `basePackageClasses`, Spring Data dùng package của class được gắn `@EnableMapRepositories` làm điểm bắt đầu quét repository.

Ví dụ cấu trúc package:

```text
com.example.application
├── KeyValueApplication.java
├── customer
│   ├── Customer.java
│   ├── CustomerRepository.java
│   └── CustomerService.java
└── order
    ├── Order.java
    └── OrderRepository.java
```

Nếu `@EnableMapRepositories` nằm trên `com.example.application.KeyValueApplication`, package mặc định bao phủ các package con `customer` và `order`. Nếu annotation nằm trên class cấu hình trong `com.example.config`, phạm vi mặc định sẽ bắt đầu từ `com.example.config`, có thể không bao gồm `com.example.application.customer`.

Đây là nguyên nhân phổ biến: developer nhìn vào package của `@SpringBootApplication` rồi cho rằng mọi repository đều nằm trong phạm vi của `@EnableMapRepositories`, trong khi annotation thực tế được đặt trên một class cấu hình khác.

## 4. Khai báo package scan rõ ràng

Có thể chỉ định package bằng `basePackages`:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(basePackages = {
        "com.example.customer.repository",
        "com.example.order.repository"
})
class KeyValueRepositoryConfiguration {
}
```

Thuộc tính `value` là alias của `basePackages`, vì vậy có thể viết ngắn:

```java
@EnableMapRepositories("com.example.customer.repository")
```

Tên package phải là package Java, không phải đường dẫn filesystem. Ví dụ đúng là `com.example.customer.repository`; các dạng `src/main/java/com/example/...` hoặc `com/example/...` không phải giá trị package hợp lệ.

Khi repository được chuyển sang package mới, hãy cập nhật cấu hình scan tương ứng. Một interface có thể vẫn biên dịch dù package mới đã nằm ngoài vùng quét.

## 5. Dùng basePackageClasses để tránh package string

`basePackageClasses` cho phép chỉ định một class làm marker. Spring dùng package của class đó làm package scan:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(basePackageClasses = CustomerRepository.class)
class CustomerRepositoryConfiguration {
}
```

Cách này giúp refactor package an toàn hơn vì compiler kiểm tra class marker. Có thể tạo một class marker chuyên dụng nếu không muốn cấu hình phụ thuộc trực tiếp vào repository interface:

```java
package com.example.customer.repository;

public final class CustomerRepositoryPackage {
    private CustomerRepositoryPackage() {
    }
}
```

Sau đó:

```java
@EnableMapRepositories(basePackageClasses = CustomerRepositoryPackage.class)
```

Khi có nhiều package repository độc lập, truyền nhiều class marker hoặc nhiều package string theo cấu trúc ứng dụng.

## 6. Kiểm tra repository interface có đủ điều kiện

Repository scanner tìm các interface thuộc hệ Spring Data Repository. Một interface thông thường có thể kế thừa `CrudRepository`:

```java
import org.springframework.data.repository.CrudRepository;

public interface CustomerRepository
        extends CrudRepository<Customer, String> {
}
```

Kiểm tra các điểm sau:

- Interface kế thừa `Repository<T, ID>` hoặc một interface con như `CrudRepository<T, ID>`.
- Kiểu `T` là domain type cụ thể, không còn generic chưa được giải quyết.
- Kiểu `ID` khớp với kiểu thuộc tính `@Id` của entity.
- Repository nằm trong package được `@EnableMapRepositories` quét.
- Repository không bị filter loại trừ.
- Interface không phải một nested repository bị tắt theo cấu hình mặc định.

`@Repository` trên interface không phải điều kiện thay thế cho việc kế thừa `Repository` và cũng không thay thế `@EnableMapRepositories`.

## 7. Generic base repository và @NoRepositoryBean

Ứng dụng có thể tạo một interface cơ sở để chia sẻ phương thức:

```java
import org.springframework.data.repository.CrudRepository;
import org.springframework.data.repository.NoRepositoryBean;

@NoRepositoryBean
public interface BaseKeyValueRepository<T, ID>
        extends CrudRepository<T, ID> {

    // Các phương thức dùng chung cho repository cụ thể.
}
```

Repository cụ thể khai báo domain và ID:

```java
public interface CustomerRepository
        extends BaseKeyValueRepository<Customer, String> {
}
```

`@NoRepositoryBean` báo cho Spring Data rằng interface generic cơ sở không phải repository bean độc lập. Nếu thiếu annotation này, scanner có thể cố tạo repository từ một interface chưa xác định domain type cụ thể, dẫn tới lỗi khởi tạo hoặc lỗi phân giải generic. Hãy đặt annotation trên base interface dùng chung và để interface domain cụ thể kế thừa nó.

## 8. Nested repository không được quét mặc định

`@EnableMapRepositories` có thuộc tính `considerNestedRepositories`, mặc định là `false`. Nếu repository interface được khai báo lồng trong một class, scanner có thể bỏ qua nó theo cấu hình mặc định.

Ví dụ:

```java
public class CustomerPersistenceTypes {

    public interface Repository
            extends CrudRepository<Customer, String> {
    }
}
```

Nếu thực sự cần cấu trúc này, có thể bật:

```java
@EnableMapRepositories(
        basePackageClasses = CustomerPersistenceTypes.class,
        considerNestedRepositories = true)
```

Thông thường, repository top-level dễ tìm, dễ test và ít phụ thuộc cấu hình hơn. Chỉ bật nested scanning khi có lý do tổ chức mã rõ ràng.

## 9. Kiểm tra includeFilters và excludeFilters

`@EnableMapRepositories` hỗ trợ include/exclude filter. Filter có thể làm repository bị bỏ qua dù package đã đúng.

Ví dụ loại trừ một interface theo tên:

```java
import org.springframework.context.annotation.ComponentScan;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.FilterType;

@Configuration
@EnableMapRepositories(
        basePackages = "com.example",
        excludeFilters = @ComponentScan.Filter(
                type = FilterType.REGEX,
                pattern = "com\\.example\\.legacy\\..*"))
class FilteredKeyValueRepositoryConfiguration {
}
```

Khi gặp repository không được tạo, kiểm tra toàn bộ filter trong cấu hình và các annotation meta/configuration liên quan. Một include filter quá hẹp có thể chỉ cho phép một nhóm repository; exclude filter có thể loại cả package con ngoài dự kiến.

Không thêm filter để “sửa” scan trước khi xác định repository có thật sự cần được bao gồm hay không. Filter chỉ điều chỉnh tập candidate, không sửa lỗi domain mapping hoặc thiếu dependency.

## 10. Cấu hình KeyValueTemplate được tham chiếu

Map repositories cần `KeyValueOperations`/`KeyValueTemplate` tương ứng để thực hiện CRUD. `@EnableMapRepositories` có thuộc tính `keyValueTemplateRef`, mặc định tham chiếu bean tên `keyValueTemplate`.

Nếu dùng template tùy chỉnh, tên bean và thuộc tính tham chiếu phải khớp:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.map.MapKeyValueAdapter;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(
        basePackageClasses = CustomerRepository.class,
        keyValueTemplateRef = "customerKeyValueTemplate")
class CustomerRepositoryConfiguration {

    @Bean("customerKeyValueTemplate")
    KeyValueTemplate customerKeyValueTemplate() {
        return new KeyValueTemplate(new MapKeyValueAdapter());
    }
}
```

Nếu `keyValueTemplateRef` trỏ tới tên không có bean tương ứng, repository có thể được phát hiện nhưng quá trình tạo bean repository thất bại do thiếu dependency. Đây là tình huống khác với package scan không tìm thấy interface.

Khi dùng cấu hình mặc định của Map repository infrastructure, không cần tự tạo thêm template nếu không có nhu cầu. Khi override template, bảo đảm adapter và template có lifecycle rõ ràng, đồng thời tránh tạo hai Map store riêng khiến repository và service nhìn thấy dữ liệu khác nhau.

## 11. Phân biệt “không tìm thấy repository” và “repository tạo thất bại”

Hai nhóm lỗi thường có triệu chứng khác nhau:

| Triệu chứng | Khả năng cao | Hướng kiểm tra |
| --- | --- | --- |
| Không có bean tên `customerRepository` và log báo tìm thấy 0 repository | Scan không bao phủ package, annotation không được nạp hoặc filter loại interface | Kiểm tra `@EnableMapRepositories`, base package và log scanning |
| Không có bean repository nhưng log báo phát hiện interface | Repository bean definition có thể không được đăng ký hoàn tất hoặc context khác đang được kiểm tra | Xem lỗi khởi tạo trước đó, factory configuration và application context |
| `NoSuchBeanDefinitionException` cho `KeyValueTemplate`/`KeyValueOperations` | Template bean thiếu hoặc `keyValueTemplateRef` sai | Kiểm tra bean name và cấu hình adapter/template |
| `UnsatisfiedDependencyException` khi tạo repository | Dependency của factory, template hoặc mapping bean thiếu | Đọc root cause sâu nhất trong stack trace |
| Repository bean có nhưng gọi query lỗi | Lỗi query creator, entity metadata, property hoặc adapter | Kiểm tra domain mapping và query method |
| Chỉ custom method bị thiếu | Fragment implementation không được phát hiện hoặc postfix/package sai | Kiểm tra repository fragment và `repositoryImplementationPostfix` |

Không kết luận scan sai chỉ từ thông báo injection failure. Hãy xác định repository interface đã được phát hiện chưa và bean definition có tạo thành công không.

## 12. Component scan không nạp cấu hình repository

Một lỗi khác là đặt `@EnableMapRepositories` trên class `@Configuration` nhưng class cấu hình đó nằm ngoài package được component scan và không được import.

Ví dụ:

```text
com.example.app
├── Application.java                 (@SpringBootApplication)
└── customer
    └── CustomerRepository.java

com.example.persistence
└── KeyValueRepositoryConfig.java    (@Configuration, @EnableMapRepositories)
```

Nếu component scan bắt đầu từ `com.example.app`, class cấu hình trong `com.example.persistence` có thể không được nạp. Khi đó `@EnableMapRepositories` trên class kia không có tác dụng vì configuration class chưa tham gia application context.

Có thể sửa bằng một trong các cách:

- Đặt configuration class trong package con của application root.
- Import configuration rõ ràng bằng `@Import(KeyValueRepositoryConfig.class)`.
- Điều chỉnh `@ComponentScan` để bao phủ package cấu hình, nếu phù hợp với cấu trúc ứng dụng.
- Đặt `@EnableMapRepositories` trực tiếp trên class ứng dụng.

Không mở component scan toàn bộ root package một cách tùy tiện nếu điều đó kéo theo nhiều bean không liên quan hoặc tạo xung đột cấu hình.

## 13. Nhiều @EnableMapRepositories và nhiều application context

Khi ứng dụng có nhiều cấu hình repository, cần kiểm tra vùng package giữa chúng:

- Hai cấu hình quét cùng package có thể cố đăng ký cùng repository bean, gây trùng bean definition hoặc phụ thuộc vào chính sách bean overriding.
- Hai cấu hình dùng template khác nhau có thể vô tình tạo hai repository cùng domain nhưng truy cập hai store khác nhau.
- Trong ứng dụng parent/child context, bean repository được tạo ở child context không thể được bean ở parent context tra cứu ngược lên. Child context có thể nhìn thấy bean của parent, nhưng parent không nhìn thấy bean chỉ có trong child.
- Nếu repository chỉ được tạo trong test context hoặc profile riêng, context production có thể không có bean tương ứng.
- Configuration class mang `@EnableMapRepositories` có thể bị vô hiệu hóa bởi `@Profile`, `@Conditional` hoặc điều kiện cấu hình khác; khi đó annotation không được áp dụng trong context hiện tại.

Hãy gán mỗi package repository cho một cấu hình rõ ràng, xác định template được tham chiếu và kiểm tra đúng context nơi service được tạo.

## 14. Entity mapping không phải điều kiện scan repository

Repository interface được phát hiện nhờ repository scanner và marker interface. Mapping context xử lý entity metadata khi repository được cấu hình và sử dụng.

Ví dụ entity:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    private String email;

    protected Customer() {
    }

    public Customer(String id, String email) {
        this.id = id;
        this.email = email;
    }
}
```

`@KeySpace` xác định keyspace cho dữ liệu và `@Id` đánh dấu thuộc tính định danh. Thiếu hoặc cấu hình sai metadata có thể gây lỗi khi lưu/đọc, nhưng không nên nhầm với package scan: interface repository vẫn có thể được đăng ký dù thao tác mapping sau đó thất bại.

Nếu không khai báo `@KeySpace`, hành vi keyspace mặc định phụ thuộc mapping strategy của Spring Data KeyValue và phiên bản đang dùng. Hãy kiểm tra mapping metadata thay vì thêm annotation vào repository để cố khắc phục lỗi scan.

## 15. Dependency và phiên bản

Để dùng Map repository, runtime classpath phải có Spring Data KeyValue tương thích với Spring Data Commons của ứng dụng. `@EnableMapRepositories`, `MapKeyValueAdapter` và các lớp liên quan thuộc module Spring Data KeyValue.

Các điểm cần kiểm tra:

- Dependency `org.springframework.data:spring-data-keyvalue` có trên compile/runtime classpath.
- Không ép một phiên bản Spring Data KeyValue khác release train so với Spring Data Commons do Spring Boot quản lý.
- Không trộn nhiều phiên bản `spring-data-commons` hoặc `spring-data-keyvalue` trong dependency graph.
- Import đúng `org.springframework.data.map.repository.config.EnableMapRepositories`.
- Với custom repository factory hoặc template, bảo đảm API được dùng tồn tại ở phiên bản project.

Nếu annotation không resolve khi biên dịch, đó thường là lỗi dependency/import hoặc phiên bản. Nếu annotation biên dịch nhưng không có repository bean, hãy chuyển sang kiểm tra configuration loading và package scan.

## 16. Chẩn đoán bằng log repository scanning

Khi khởi động ứng dụng, Spring Data ghi log quá trình bootstrapping và repository scanning. Tạm thời tăng log level:

```yaml
logging:
  level:
    org.springframework.data.repository.config: DEBUG
    org.springframework.data.keyvalue: DEBUG
    org.springframework.context.annotation.ClassPathScanningCandidateComponentProvider: TRACE
```

Tìm các thông tin:

- Repository infrastructure có được kích hoạt không?
- Scan bắt đầu từ package nào?
- Bao nhiêu repository interface được phát hiện?
- Interface nào bị bỏ qua vì không phải candidate hoặc bị filter?
- Có lỗi tạo repository bean sau khi phát hiện interface không?

Log TRACE có thể rất nhiều; chỉ bật trong lúc chẩn đoán và tắt lại sau khi tìm được nguyên nhân. Không bật lâu dài ở production nếu không cần thiết.

## 17. Kiểm tra bean trong ApplicationContext

Có thể kiểm tra trực tiếp bean name và kiểu repository:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;

@SpringBootTest
class CustomerRepositoryRegistrationTest {

    @Autowired
    private ApplicationContext context;

    @Test
    void registersCustomerRepository() {
        String[] beanNames = context.getBeanNamesForType(CustomerRepository.class);

        assertThat(beanNames).isNotEmpty();
        assertThat(context.getBean(CustomerRepository.class)).isNotNull();
    }
}
```

Test này xác nhận repository bean có mặt trong đúng application context. Nếu cần kiểm tra wiring dữ liệu, thêm test lưu và đọc entity:

```java
@Autowired
private CustomerRepository customers;

@Test
void repositoryCanStoreAndLoadCustomer() {
    Customer customer = new Customer("customer-42", "an@example.com");

    customers.save(customer);

    assertThat(customers.findById("customer-42")).isPresent();
}
```

Test lưu/đọc giúp phân biệt lỗi đăng ký bean với lỗi adapter hoặc entity mapping. Nên dùng context và store cô lập để test không phụ thuộc dữ liệu từ test khác.

## 18. Checklist xử lý khi repository không được tạo

Thực hiện theo thứ tự để khoanh vùng nhanh:

1. Xác nhận lỗi thực sự là thiếu bean repository, không phải lỗi khi gọi method.
2. Kiểm tra `@EnableMapRepositories` có được đặt trên configuration class đang được nạp không.
3. Xác định package của class chứa annotation.
4. Xác nhận package repository nằm trong `basePackages`/`basePackageClasses` hoặc package mặc định.
5. Kiểm tra `includeFilters`, `excludeFilters` và `considerNestedRepositories`.
6. Xác nhận interface kế thừa `Repository`/`CrudRepository` với domain và ID cụ thể.
7. Kiểm tra generic base interface có `@NoRepositoryBean`.
8. Xác nhận `keyValueTemplateRef` trỏ tới bean có thật.
9. Kiểm tra đúng application context và profile đang chạy.
10. Đọc root cause khi repository bean definition được phát hiện nhưng khởi tạo thất bại.
11. Kiểm tra dependency tree và phiên bản Spring Data.
12. Viết context test để xác nhận bean được đăng ký và thao tác lưu/đọc hoạt động.

## 19. Ví dụ cấu hình hoàn chỉnh tối thiểu

Một cấu trúc đơn giản có thể dùng application class làm điểm kích hoạt và marker class làm package scan:

```text
com.example.keyvalue
├── KeyValueApplication.java
└── customer
    ├── Customer.java
    └── CustomerRepository.java
```

Application:

```java
package com.example.keyvalue;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.data.map.repository.config.EnableMapRepositories;

import com.example.keyvalue.customer.CustomerRepository;

@SpringBootApplication
@EnableMapRepositories(basePackageClasses = CustomerRepository.class)
public class KeyValueApplication {

    public static void main(String[] args) {
        SpringApplication.run(KeyValueApplication.class, args);
    }
}
```

Repository:

```java
package com.example.keyvalue.customer;

import org.springframework.data.repository.CrudRepository;

public interface CustomerRepository
        extends CrudRepository<Customer, String> {
}
```

Cấu hình này nêu rõ package cần quét, tránh phụ thuộc vào package mặc định. Nếu repository được chuyển sang package khác, class marker đi cùng repository giúp compiler và refactor tool cập nhật tham chiếu.

## Kết luận

Khi Spring Data KeyValue không tạo repository bean, cần kiểm tra riêng việc kích hoạt repository infrastructure, phạm vi package scan, điều kiện candidate của interface và wiring `KeyValueTemplate`. `@EnableMapRepositories` là điểm kích hoạt Map repositories; nếu không khai báo package, scanner dùng package của class mang annotation làm điểm bắt đầu. `basePackages` hoặc `basePackageClasses` giúp cấu hình phạm vi rõ ràng.

Phân biệt repository scan với component scan và entity mapping. Kiểm tra nested repository, filter, generic base interface, nhiều application context, `keyValueTemplateRef` và dependency/version. Log repository scanning cùng context test sẽ cho biết interface chưa được phát hiện hay repository bean đã được phát hiện nhưng thất bại trong quá trình khởi tạo.

## Tài liệu tham khảo

- [Spring Data KeyValue — Map Repositories](https://docs.spring.io/spring-data/keyvalue/reference/keyvalue/repository/map-repositories.html)
- [EnableMapRepositories API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/map/repository/config/EnableMapRepositories.html)
- [Spring Data Commons — Repository Configuration](https://docs.spring.io/spring-data/commons/reference/repositories/create-instances.html)
- [Spring Boot — Structuring Your Code](https://docs.spring.io/spring-boot/reference/using/structuring-your-code.html)
