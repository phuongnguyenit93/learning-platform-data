# Cấu hình phạm vi quét và quy ước tìm lớp triển khai tùy chỉnh

Spring Data tạo Repository proxy từ các interface được phát hiện trong phạm vi quét đã cấu hình. Khi Repository cần thêm hành vi riêng, Spring Data còn phải tìm đúng lớp triển khai fragment hoặc lớp custom implementation theo quy ước tên. Vì vậy, cấu hình phạm vi quét và quy ước đặt tên implementation là hai phần liên quan trực tiếp đến việc Repository được tạo và ghép đúng thành phần.

Trong `SPRING_DATA_KEY_VALUE`, `@EnableMapRepositories` bật hạ tầng Repository cho Map adapter. Thuộc tính `basePackages` hoặc `basePackageClasses` xác định nơi tìm Repository interface; `repositoryImplementationPostfix` xác định hậu tố mặc định được dùng khi tìm lớp triển khai tùy chỉnh. Cấu hình đúng giúp Spring ghép Repository interface, custom fragment, `KeyValueTemplate` và adapter thành một bean proxy có thể sử dụng.

## 1. Repository scanner tìm những gì?

Khi ApplicationContext khởi động, repository infrastructure quét các package đã cấu hình để tìm interface phù hợp. Với mỗi Repository được nhận diện, Spring Data tạo factory bean và proxy runtime. Proxy kết hợp phần CRUD cơ bản, query method và custom fragment nếu có.

Ví dụ cấu trúc package:

```text
com.example.store
├── config
│   └── KeyValueRepositoryConfiguration.java
├── customer
│   ├── Customer.java
│   ├── repository
│   │   ├── CustomerRepository.java
│   │   ├── CustomerSearch.java
│   │   └── CustomerSearchImpl.java
│   └── service
│       └── CustomerService.java
└── order
    ├── Order.java
    └── repository
        └── OrderRepository.java
```

Nếu cấu hình quét `com.example.store.customer.repository`, scanner sẽ tìm `CustomerRepository` trong package đó. Nó không tự động đăng ký `OrderRepository` ở package khác nếu package đó nằm ngoài phạm vi quét.

Phạm vi quét cần được xác định có chủ ý. Quét quá hẹp khiến Repository bị bỏ sót; quét quá rộng có thể đăng ký các Repository thuộc module hoặc backend khác ngoài ý muốn.

## 2. Chọn package bằng `basePackages`

`basePackages` nhận một hoặc nhiều tên package cần quét. Ví dụ:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(
        basePackages = {
                "com.example.store.customer.repository",
                "com.example.store.order.repository"
        }
)
public class MapRepositoryConfiguration {
}
```

Trong ví dụ này, Spring Data tìm các Map Repository trong hai package đã khai báo. Có thể dùng `value` như alias của `basePackages`:

```java
@EnableMapRepositories("com.example.store.customer.repository")
```

Không nên khai báo đồng thời `value` và `basePackages` với các tập package khác nhau. Hãy chọn một cách để cấu hình rõ ràng và dễ bảo trì.

### Khi nào dùng nhiều package?

Dùng nhiều package khi các nhóm Repository thuộc những bounded context hoặc nhóm entity khác nhau nhưng cùng sử dụng một cấu hình Map repository. Nếu mỗi nhóm cần `KeyValueTemplate` hoặc adapter khác nhau, nên cân nhắc các cấu hình repository riêng, mỗi cấu hình có phạm vi quét không chồng lấn và tham chiếu đúng template.

## 3. Chọn package bằng `basePackageClasses`

Thay vì ghi tên package dưới dạng chuỗi, có thể dùng `basePackageClasses`. Spring Data lấy package chứa class được chỉ định làm điểm bắt đầu quét.

Ví dụ tạo marker class:

```java
package com.example.store.customer.repository;

public final class CustomerRepositoryPackage {
    private CustomerRepositoryPackage() {
    }
}
```

Cấu hình:

```java
import com.example.store.customer.repository.CustomerRepositoryPackage;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(basePackageClasses = CustomerRepositoryPackage.class)
public class CustomerMapRepositoryConfiguration {
}
```

Ưu điểm của cách này:

- Tránh lỗi chính tả trong tên package dạng chuỗi.
- IDE có thể hỗ trợ refactor package và class.
- Marker class thể hiện rõ package nào được cấu hình để quét.
- Không cần đưa một Repository interface cụ thể vào cấu hình chỉ để lấy package của nó.

Có thể truyền nhiều marker class nếu muốn quét nhiều package. Mỗi marker nên được đặt tại package đại diện cho nhóm Repository cần đăng ký.

## 4. Phạm vi mặc định khi không khai báo package

Nếu không chỉ định `basePackages` hoặc `basePackageClasses`, Spring Data thường dùng package của lớp cấu hình có `@EnableMapRepositories` làm package gốc để quét.

Ví dụ, nếu configuration nằm tại `com.example.store.config`, phạm vi mặc định bắt đầu từ package đó theo cơ chế scanner. Nếu Repository nằm ở `com.example.store.customer.repository`, package này có thể nằm ngoài phạm vi mặc định tùy cấu trúc package và cách scanner áp dụng tìm kiếm.

Để tránh phụ thuộc vào vị trí lớp cấu hình, nên khai báo package rõ ràng hoặc dùng marker class khi Repository nằm ở package khác. Khi di chuyển configuration class, hãy kiểm tra lại phạm vi quét để tránh Repository biến mất hoặc bị đăng ký trùng.

## 5. Lọc interface bằng include và exclude filters

Ngoài package, cấu hình repository scanning có thể dùng `includeFilters` và `excludeFilters` để giới hạn loại interface được xét. Cơ chế filter tương tự component scanning của Spring.

Ví dụ loại trừ một nhóm Repository bằng annotation tùy chỉnh:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Target(ElementType.TYPE)
@Retention(RetentionPolicy.RUNTIME)
public @interface DoNotRegisterMapRepository {
}
```

```java
import org.springframework.context.annotation.ComponentScan;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.FilterType;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(
        basePackages = "com.example.store",
        excludeFilters = @ComponentScan.Filter(
                type = FilterType.ANNOTATION,
                classes = DoNotRegisterMapRepository.class
        )
)
public class MapRepositoryConfiguration {
}
```

Repository interface được đánh dấu `@DoNotRegisterMapRepository` sẽ bị loại khỏi lần quét này. Các kiểu filter thường dùng gồm:

| Filter type | Cách chọn |
|---|---|
| `ANNOTATION` | Chọn theo annotation trên interface |
| `ASSIGNABLE_TYPE` | Chọn theo kiểu hoặc interface cụ thể |
| `REGEX` | Chọn theo biểu thức chính quy của tên class |
| `ASPECTJ` | Chọn theo AspectJ type pattern |
| `CUSTOM` | Dùng filter do ứng dụng triển khai |

Filter hữu ích khi một package chứa nhiều nhóm Repository nhưng chỉ một nhóm thuộc cấu hình hiện tại. Tuy nhiên, nhiều filter phức tạp làm cấu hình khó hiểu; nếu có thể, hãy tách package theo backend hoặc bounded context trước.

## 6. Repository lồng bên trong class

Mặc định, Repository scanner không nhất thiết đăng ký các interface Repository lồng bên trong class. Thuộc tính `considerNestedRepositories` cho phép bật việc xem xét các Repository interface lồng nhau.

Ví dụ:

```java
import org.springframework.data.repository.CrudRepository;

public class CustomerRepositories {

    public interface InternalCustomerRepository
            extends CrudRepository<Customer, String> {
    }
}
```

Nếu ứng dụng thật sự tổ chức Repository theo cách này, có thể cấu hình:

```java
@EnableMapRepositories(
        basePackages = "com.example.store.customer",
        considerNestedRepositories = true
)
```

Trong phần lớn ứng dụng, Repository top-level dễ tìm kiếm và bảo trì hơn. Chỉ bật `considerNestedRepositories` khi có chủ đích sử dụng interface lồng nhau và đã kiểm tra kết quả scanner.

## 7. Quy ước hậu tố implementation mặc định

Spring Data dùng quy ước tên để tìm lớp triển khai tùy chỉnh. Với cấu hình Repository, `repositoryImplementationPostfix` xác định hậu tố được nối vào tên interface/fragment để tìm implementation. Giá trị mặc định thường là `Impl`.

Ví dụ fragment interface:

```java
import java.util.List;

public interface CustomerSearch {
    List<Customer> searchByNamePrefix(String prefix);
}
```

Implementation theo hậu tố mặc định:

```java
public class CustomerSearchImpl implements CustomerSearch {

    @Override
    public List<Customer> searchByNamePrefix(String prefix) {
        // Cài đặt truy vấn riêng phù hợp với adapter.
        throw new UnsupportedOperationException("Implement the adapter-specific query");
    }
}
```

Với tên interface `CustomerSearch`, Spring Data tìm lớp triển khai theo tên `CustomerSearchImpl` trong phạm vi package được dùng để tìm custom implementation.

Có thể đổi hậu tố:

```java
@EnableMapRepositories(
        basePackages = "com.example.store.customer.repository",
        repositoryImplementationPostfix = "CustomImpl"
)
```

Khi dùng cấu hình này, implementation tương ứng cần mang tên `CustomerSearchCustomImpl`. Nếu lớp vẫn tên `CustomerSearchImpl`, Spring Data không tìm được lớp theo hậu tố mới thông qua quy ước tên.

Hãy giữ hậu tố nhất quán trong toàn bộ nhóm Repository dùng chung cấu hình. Thay đổi hậu tố là thay đổi quy ước tìm lớp; cần đổi tên các implementation tương ứng hoặc giữ cấu hình cũ.

## 8. Mô hình custom repository fragment được khuyến nghị

Với Spring Data hiện đại, cách mở rộng linh hoạt là tách phần hành vi tùy chỉnh thành fragment interface và implementation riêng. Repository chính kế thừa cả CRUD interface lẫn fragment.

```java
import java.util.List;

public interface CustomerSearch {
    List<Customer> searchByNamePrefix(String prefix);
}
```

```java
import org.springframework.data.repository.CrudRepository;

public interface CustomerRepository
        extends CrudRepository<Customer, String>, CustomerSearch {
}
```

```java
import java.util.List;

import org.springframework.data.keyvalue.core.KeyValueOperations;

public class CustomerSearchImpl implements CustomerSearch {

    private final KeyValueOperations operations;

    public CustomerSearchImpl(KeyValueOperations operations) {
        this.operations = operations;
    }

    @Override
    public List<Customer> searchByNamePrefix(String prefix) {
        // Tạo query và thực thi theo khả năng của KeyValue adapter.
        // Phần triển khai cụ thể phụ thuộc query abstraction đang dùng.
        throw new UnsupportedOperationException("Implement the adapter-specific query");
    }
}
```

Khi Spring Data tạo `CustomerRepository`, repository composition ghép fragment `CustomerSearch` với implementation `CustomerSearchImpl`. CRUD vẫn do base repository xử lý; phương thức `searchByNamePrefix` được chuyển tới fragment implementation.

Tên `CustomerSearchImpl` tuân theo hậu tố mặc định `Impl`. Nếu cấu hình `repositoryImplementationPostfix = "CustomImpl"`, lớp cần đổi tên thành `CustomerSearchCustomImpl`.

Fragment implementation có thể inject `KeyValueOperations`, Repository khác hoặc bean dịch vụ phù hợp. Nếu dùng `KeyValueOperations` trực tiếp, implementation cần truyền đúng keyspace, kiểu entity và query mà adapter hỗ trợ.

## 9. Mô hình implementation cũ gắn trực tiếp với Repository

Spring Data cũng hỗ trợ quy ước custom implementation gắn trực tiếp với tên Repository interface. Ví dụ:

```java
import java.util.List;

public interface CustomerRepositoryCustom {
    List<Customer> searchByNamePrefix(String prefix);
}
```

Implementation theo quy ước hậu tố mặc định:

```java
import java.util.List;

public class CustomerRepositoryImpl implements CustomerRepositoryCustom {
    @Override
    public List<Customer> searchByNamePrefix(String prefix) {
        // Triển khai truy vấn tùy chỉnh theo adapter đang sử dụng.
        throw new UnsupportedOperationException("Implement the custom query");
    }
}
```

Repository chính kế thừa custom interface:

```java
import org.springframework.data.repository.CrudRepository;

public interface CustomerRepository
        extends CrudRepository<Customer, String>, CustomerRepositoryCustom {
}
```

Trong mô hình cũ, một custom interface riêng thường được Repository chính kế thừa, còn lớp implementation có tên dựa trên tên Repository chính cộng hậu tố. Ví dụ, `CustomerRepository` có thể ghép với `CustomerRepositoryImpl`.

Mô hình này có thể hoạt động trong các dự án cũ, nhưng khi Repository có nhiều phần mở rộng độc lập, fragment riêng giúp phân tách trách nhiệm và tái sử dụng tốt hơn. Tránh trộn lẫn nhiều implementation cùng tên hoặc vừa dùng quy ước legacy vừa dùng fragment mà không hiểu thứ tự ghép repository composition.

## 10. Vị trí package của fragment và implementation

Spring Data cần tìm thấy implementation theo quy ước đặt tên. Cách tổ chức dễ kiểm soát là đặt fragment interface và lớp implementation cùng package hoặc package con gần Repository chính.

Ví dụ:

```text
com.example.store.customer.repository
├── CustomerRepository.java
├── CustomerSearch.java
└── CustomerSearchImpl.java
```

Nếu implementation được đặt ở package hoàn toàn khác, scanner có thể không phát hiện theo quy ước mặc định. Khi cần tách package, hãy kiểm tra cơ chế tìm implementation của phiên bản Spring Data đang dùng và cân nhắc đăng ký bean thủ công theo quy ước mà repository composition nhận diện.

Không nên đổi package hoặc hậu tố implementation mà không kiểm tra khởi động ApplicationContext. Repository có thể vẫn được tạo nếu fragment không được ghép, nhưng khi gọi phương thức tùy chỉnh sẽ gặp lỗi không tìm thấy implementation.

## 11. Phân biệt fragment implementation với custom base repository class

Hai cơ chế này giải quyết hai nhu cầu khác nhau:

| Cơ chế | Phạm vi tác động | Mục đích |
|---|---|---|
| Custom repository fragment | Một nhóm Repository cụ thể hoặc những Repository chủ động kế thừa fragment | Thêm một nhóm phương thức chuyên biệt |
| Custom repository base class | Các Repository được factory cấu hình sử dụng base class đó | Thay đổi hoặc bổ sung hành vi nền tảng dùng chung |

Nếu chỉ cần thêm một phương thức tìm kiếm đặc thù cho khách hàng, fragment là lựa chọn phù hợp. Nếu muốn thay đổi hành vi chung của nhiều Repository, có thể cần custom base class và cấu hình factory tương ứng. Không nên dùng fragment để thay thế cơ chế base class khi yêu cầu thực sự là thay đổi CRUD nền tảng cho toàn bộ repository.

## 12. Kết hợp phạm vi quét với `keyValueTemplateRef`

Phạm vi quét quyết định Repository interface nào được đăng ký; `keyValueTemplateRef` quyết định template nào được dùng cho nhóm Repository đó. Hai cấu hình này độc lập nhưng phải khớp với kiến trúc lưu trữ.

Ví dụ:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.map.MapKeyValueAdapter;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(
        basePackageClasses = CustomerRepositoryPackage.class,
        keyValueTemplateRef = "customerMapTemplate",
        repositoryImplementationPostfix = "Impl"
)
public class CustomerMapRepositoryConfiguration {

    @Bean
    public KeyValueTemplate customerMapTemplate() {
        return new KeyValueTemplate(new MapKeyValueAdapter());
    }
}
```

Trong ví dụ:

- `basePackageClasses` xác định package chứa Customer Repository.
- `keyValueTemplateRef` chọn bean `customerMapTemplate`.
- `repositoryImplementationPostfix` giữ hậu tố implementation là `Impl`.
- Template dùng `MapKeyValueAdapter` làm backend trong bộ nhớ.

Nếu có nhiều cấu hình `@EnableMapRepositories`, tránh để các package quét chồng lấn trừ khi đã chủ đích kiểm soát việc đăng ký. Mỗi nhóm Repository cần tham chiếu đúng template; đổi `keyValueTemplateRef` không tự thay đổi package scan hoặc quy ước tìm custom implementation.

## 13. Những lỗi cấu hình thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Repository không được inject | Package không nằm trong phạm vi quét | Kiểm tra `basePackages`, `basePackageClasses` và package của configuration |
| Repository bị đăng ký hai lần hoặc xung đột bean | Nhiều cấu hình quét chồng lấn | Thu hẹp package hoặc phân chia cấu hình theo nhóm rõ ràng |
| CRUD hoạt động nhưng custom method lỗi | Fragment implementation không được phát hiện hoặc không ghép | Kiểm tra tên interface, hậu tố và package implementation |
| Đổi hậu tố nhưng implementation cũ vẫn giữ tên | `repositoryImplementationPostfix` không khớp tên class | Đồng bộ cấu hình và tên lớp, ví dụ `SearchCustomImpl` |
| Custom fragment không được gọi | Repository chính chưa kế thừa fragment interface | Kiểm tra `extends` của Repository |
| Repository lồng không được tạo | `considerNestedRepositories` chưa bật | Bật thuộc tính nếu thực sự dùng nested interface |
| Repository dùng nhầm Map template | `keyValueTemplateRef` trỏ tới bean khác | Kiểm tra tên bean và cấu hình repository tương ứng |
| Query custom chạy nhưng không trả đúng dữ liệu | Fragment dùng sai keyspace hoặc query không được adapter hỗ trợ | Kiểm tra `KeyValueOperations`, keyspace và query capability |

Khi debug, nên xác minh lần lượt: interface có được scanner tìm thấy không, proxy có được tạo không, fragment có được ghép không, và template được chọn có đúng không. Bốn bước này giúp phân biệt lỗi scanning với lỗi implementation hoặc lỗi lưu trữ.

## 14. Kiểm thử cấu hình Repository

Một test khởi động ApplicationContext có thể xác nhận repository scanner và factory tạo được bean. Sau đó cần gọi cả CRUD và custom method để xác minh các thành phần đã được ghép đúng.

Checklist kiểm thử:

1. Repository nằm trong package đã khai báo được đăng ký và inject thành công.
2. Repository nằm ngoài phạm vi quét không bị đăng ký ngoài ý muốn.
3. Marker class trong `basePackageClasses` trỏ đúng package sau khi refactor.
4. Include/exclude filters chọn đúng Repository interface.
5. Nested Repository chỉ được đăng ký khi cấu hình cho phép.
6. Custom fragment implementation được tìm thấy với hậu tố đã cấu hình.
7. Repository chính kế thừa fragment interface và gọi được phương thức tùy chỉnh.
8. Nếu dùng nhiều cấu hình, mỗi Repository được gắn đúng `KeyValueTemplate`.
9. Một thao tác lưu/đọc qua proxy xác nhận adapter được sử dụng đúng.

Unit test của fragment có thể mock `KeyValueOperations` để kiểm tra logic riêng. Integration test với ApplicationContext và `MapKeyValueAdapter` mới xác minh package scanning, repository composition và đường gọi thật. Test với Map chỉ chứng minh hành vi trong bộ nhớ, không chứng minh độ bền sau khi tiến trình dừng.

## 15. Ghi nhớ

- `@EnableMapRepositories` xác định nhóm package cần quét và kích hoạt hạ tầng tạo Map Repository proxy.
- `basePackages` dùng tên package dạng chuỗi; `basePackageClasses` dùng marker class để tránh lỗi refactor package.
- Nếu không chỉ định package, Spring Data thường quét từ package của lớp cấu hình có annotation.
- Include/exclude filters và `considerNestedRepositories` giúp kiểm soát interface được đăng ký.
- `repositoryImplementationPostfix` mặc định thường là `Impl`; đổi hậu tố thì phải đồng bộ tên lớp implementation.
- Mô hình custom repository fragment tách interface mở rộng và implementation riêng; Repository chính phải kế thừa fragment interface.
- Mô hình implementation gắn trực tiếp với Repository là quy ước legacy vẫn có thể gặp trong dự án cũ; fragment thường dễ mở rộng hơn khi có nhiều phần tùy chỉnh.
- Phạm vi package scan, quy ước implementation và `keyValueTemplateRef` là ba cấu hình khác nhau; cần xác minh cả ba khi Repository không hoạt động đúng.

