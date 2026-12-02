# Giới hạn quét repository bằng basePackages và basePackageClasses

`@EnableMapRepositories` yêu cầu Spring Data KeyValue tìm các interface repository trong những package được chỉ định và đăng ký bean tương ứng trong Spring `ApplicationContext`. Hai thuộc tính `basePackages` và `basePackageClasses` cho phép giới hạn phạm vi tìm kiếm. Cấu hình đúng phạm vi giúp ứng dụng chỉ khởi tạo những repository thuộc module cần thiết, tránh quét nhầm package và làm cho ranh giới giữa các phần của ứng dụng rõ ràng hơn.

`basePackages` nhận tên package dưới dạng chuỗi. `basePackageClasses` nhận các class làm mốc và sử dụng package chứa từng class đó. Cả hai đều có thể chỉ định nhiều package. Nếu không khai báo thuộc tính nào, Spring Data dùng package của class cấu hình mang `@EnableMapRepositories` làm điểm bắt đầu quét.

## 1. `@EnableMapRepositories` làm gì?

Spring Data KeyValue cung cấp repository abstraction để lớp nghiệp vụ thao tác với entity thông qua các interface như `CrudRepository`. Với Map repositories, ứng dụng bật cơ chế đăng ký repository bằng `@EnableMapRepositories`:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories
public class MapRepositoryConfiguration {
}
```

Khi Spring xử lý cấu hình này, repository registrar của Spring Data quét package được chỉ định, nhận diện các interface repository phù hợp và đăng ký bean factory để tạo implementation cho chúng. Ví dụ, interface sau có thể được đăng ký thành một repository bean:

```java
import org.springframework.data.repository.CrudRepository;

public interface SessionRepository extends CrudRepository<Session, String> {
}
```

Ứng dụng sau đó có thể inject repository vào service:

```java
import org.springframework.stereotype.Service;

@Service
public class SessionService {

    private final SessionRepository sessions;

    public SessionService(SessionRepository sessions) {
        this.sessions = sessions;
    }
}
```

Phạm vi quét là phạm vi package nơi Spring Data tìm repository interface. Nó không phải là danh sách package của entity và cũng không phải danh sách package để Spring component scan tìm mọi `@Component`. Entity được mapping theo metadata và cấu hình của KeyValue; service, controller và component thông thường vẫn được xử lý bởi cơ chế component scan tương ứng.

## 2. Cách hoạt động của phạm vi package

Một package gốc được đưa vào cấu hình sẽ bao gồm package đó và các package con của nó. Ví dụ, khi cấu hình `com.example.store`, Spring Data có thể tìm repository trong:

```text
com.example.store
├── session
│   └── repository
│       └── SessionRepository.java
├── catalog
│   └── repository
│       └── ProductRepository.java
└── audit
    └── repository
        └── AuditRepository.java
```

Do đó, đặt một package gốc quá cao như `com.example` có thể khiến Spring Data quét cả repository thuộc các module khác nằm bên dưới. Đặt package quá hẹp, chẳng hạn `com.example.store.session.repository` trong khi cần cả repository của catalog, sẽ khiến các interface ở package khác không được đăng ký.

Nên chọn các package gốc phản ánh ranh giới repository mà ứng dụng muốn bật. Nếu một ứng dụng có nhiều module lưu trữ, hãy xác định rõ repository nào thuộc Map adapter và repository nào thuộc module Spring Data khác. Mỗi cơ chế repository nên quét đúng phần package mà nó sở hữu.

## 3. Dùng `basePackages` để khai báo tên package

`basePackages` nhận một mảng chuỗi chứa tên package đầy đủ. Cách này trực quan khi package đã được quy định rõ trong cấu trúc dự án:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(basePackages = {
        "com.example.store.session.repository",
        "com.example.store.catalog.repository"
})
public class MapRepositoryConfiguration {
}
```

Spring Data sẽ tìm repository trong hai package đã nêu và các package con của chúng. `SessionRepository` và `ProductRepository` được phát hiện nếu chúng nằm trong những vùng đó; `AuditRepository` nằm ngoài phạm vi sẽ không được đăng ký bởi cấu hình này.

Có thể dùng `basePackages` khi:

- Package đã được cố định theo quy ước kiến trúc và tên package dễ đọc.
- Cấu hình cần chỉ rõ package của nhiều module tách biệt.
- Muốn kiểm tra phạm vi quét trực tiếp từ annotation mà không cần tạo class đánh dấu.

Nhược điểm của cách khai báo chuỗi là tên package chỉ được kiểm tra khi ứng dụng thực hiện quét. Nếu package bị đổi tên nhưng chuỗi cấu hình không được cập nhật, repository có thể không được phát hiện. IDE hoặc compiler không thể bảo đảm tính đúng đắn của một tên package được lưu dưới dạng chuỗi.

## 4. Dùng `basePackageClasses` để khai báo class làm mốc

`basePackageClasses` nhận một mảng `Class<?>`. Spring Data lấy package chứa từng class làm package gốc để quét. Thực tế, nên tạo các marker type nhỏ, không cần có hành vi nghiệp vụ, trong đúng package repository:

```text
com.example.store.session.repository
├── SessionRepository.java
└── SessionRepositoryPackage.java

com.example.store.catalog.repository
├── ProductRepository.java
└── CatalogRepositoryPackage.java
```

Marker type có thể là interface rỗng:

```java
package com.example.store.session.repository;

/** Marker for the package containing session repositories. */
public interface SessionRepositoryPackage {
}
```

```java
package com.example.store.catalog.repository;

/** Marker for the package containing catalog repositories. */
public interface CatalogRepositoryPackage {
}
```

Cấu hình sử dụng các class đó:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

import com.example.store.catalog.repository.CatalogRepositoryPackage;
import com.example.store.session.repository.SessionRepositoryPackage;

@Configuration
@EnableMapRepositories(basePackageClasses = {
        SessionRepositoryPackage.class,
        CatalogRepositoryPackage.class
})
public class MapRepositoryConfiguration {
}
```

Spring Data lấy package của `SessionRepositoryPackage` và `CatalogRepositoryPackage`, sau đó quét hai package đó cùng các package con. Tên marker không cần theo một interface đặc biệt của Spring Data; điều quan trọng là class nằm trong package cần quét và có thể được tham chiếu từ cấu hình.

Ưu điểm của cách này là compiler kiểm tra được class tham chiếu. Khi package được đổi tên trong IDE có hỗ trợ refactor, import và tham chiếu class thường được cập nhật cùng nhau. Marker type cũng ghi lại ý định của package bằng một tên có nghĩa, thay vì để một chuỗi package rải rác trong cấu hình.

## 5. So sánh hai thuộc tính

| Tiêu chí | `basePackages` | `basePackageClasses` |
| --- | --- | --- |
| Giá trị truyền vào | Tên package dạng `String` | Class hoặc interface làm mốc |
| Cách xác định package | Ghi trực tiếp tên đầy đủ | Lấy package chứa class |
| Kiểm tra khi biên dịch | Không kiểm tra được package string | Compiler kiểm tra class tham chiếu |
| Refactor đổi package | Cần cập nhật chuỗi cấu hình | IDE thường cập nhật import và tham chiếu class |
| Phù hợp khi | Package đơn giản, tên ổn định, muốn cấu hình trực tiếp | Muốn cấu hình an toàn kiểu và thể hiện ranh giới module |

Hai thuộc tính có thể cùng xuất hiện trong một cấu hình. Khi đó, các package được chỉ định bằng chuỗi và các package chứa class mốc đều được tính vào phạm vi quét. Tuy nhiên, trong một cấu hình thông thường nên chọn một cách diễn đạt nhất quán để người đọc dễ nhận biết nguồn gốc của các package được quét. Không cần khai báo đồng thời cùng một package theo cả hai cách.

## 6. Điều gì xảy ra nếu không chỉ định package?

Khi `basePackages` và `basePackageClasses` đều để mặc định rỗng, Spring Data dùng package của class cấu hình có `@EnableMapRepositories` làm package gốc.

Ví dụ, nếu cấu hình nằm ở:

```text
com.example.application.config.MapRepositoryConfiguration
```

thì package mặc định để quét là `com.example.application.config` và các package con. Repository nằm ở `com.example.application.repository` không phải package con của `config`, vì vậy có thể không được phát hiện.

Đây là nguyên nhân thường gặp khi ứng dụng khởi động nhưng inject repository thất bại với lỗi không tìm thấy bean. Class cấu hình có thể được Spring component scan phát hiện bình thường, trong khi repository nằm ngoài phạm vi quét của `@EnableMapRepositories`.

Nếu muốn dựa vào mặc định, hãy đặt class cấu hình ở package gốc có chứa các package repository. Nếu cấu trúc dự án không phù hợp, khai báo `basePackages` hoặc `basePackageClasses` một cách tường minh.

## 7. Ví dụ tổ chức package theo module

Giả sử ứng dụng quản lý phiên đăng nhập và danh mục sản phẩm bằng Map repositories:

```text
com.example.shop
├── ShopApplication.java
├── session
│   ├── domain
│   │   └── Session.java
│   └── repository
│       ├── SessionRepository.java
│       └── SessionRepositoryPackage.java
├── catalog
│   ├── domain
│   │   └── Product.java
│   └── repository
│       ├── ProductRepository.java
│       └── CatalogRepositoryPackage.java
└── infrastructure
    └── keyvalue
        └── MapRepositoryConfiguration.java
```

Cấu hình ở package `infrastructure.keyvalue` có thể dùng marker type của hai module:

```java
package com.example.shop.infrastructure.keyvalue;

import com.example.shop.catalog.repository.CatalogRepositoryPackage;
import com.example.shop.session.repository.SessionRepositoryPackage;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(basePackageClasses = {
        SessionRepositoryPackage.class,
        CatalogRepositoryPackage.class
})
public class MapRepositoryConfiguration {
}
```

Cấu hình này giữ trách nhiệm đăng ký repository ở lớp infrastructure, còn từng module nghiệp vụ sở hữu interface repository và marker package của mình. Khi thêm module mới, nhóm phát triển chỉ cần quyết định module đó có thuộc phạm vi Map repositories hay không rồi bổ sung marker tương ứng.

Nếu dự án có một package gốc chung chỉ chứa các Map repository, có thể dùng một marker ở package đó để giảm số class mốc. Ngược lại, nếu các repository nằm trong nhiều bounded context riêng, nhiều marker giúp thể hiện rõ các package được phép quét.

## 8. Phân biệt repository scan với component scan

`@SpringBootApplication` thường kích hoạt component scan cho các bean thông thường như `@Service`, `@Component`, `@Controller` và các class cấu hình. Cơ chế đó không thay thế việc cấu hình repository infrastructure cho Map repositories.

| Cơ chế | Tìm kiếm | Kết quả chính |
| --- | --- | --- |
| `@ComponentScan` hoặc component scan từ `@SpringBootApplication` | Class mang stereotype component và các bean cấu hình phù hợp | Đăng ký bean ứng dụng như service, controller, component. |
| `@EnableMapRepositories` | Interface repository trong phạm vi package đã cấu hình | Đăng ký repository bean thông qua repository factory. |

Vì vậy, khi một service đã được inject nhưng `SessionRepository` không được tìm thấy, cần kiểm tra cấu hình `@EnableMapRepositories` và package của interface. Mở rộng `@ComponentScan` không nhất thiết sửa được lỗi repository scan.

## 9. Lỗi cấu hình thường gặp và cách kiểm tra

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| `NoSuchBeanDefinitionException` khi inject repository | Package chứa repository nằm ngoài phạm vi quét | Kiểm tra package khai báo và thêm package gốc phù hợp. |
| Repository ở module A được tạo nhưng module B không có bean | Chỉ khai báo package của A | Thêm package B vào `basePackages` hoặc marker B vào `basePackageClasses`. |
| Nhiều repository ngoài ý muốn được đăng ký | Chọn package gốc quá rộng | Thu hẹp phạm vi tới package repository cần thiết. |
| Đổi package khiến repository biến mất | Chuỗi trong `basePackages` không được cập nhật | Dùng `basePackageClasses` hoặc cập nhật chuỗi package. |
| Một repository có thể bị đăng ký từ nhiều cấu hình | Các cấu hình quét package chồng lấn | Hợp nhất phạm vi trong một cấu hình hoặc bảo đảm các vùng quét không chồng lấn. |
| Cấu hình không tìm thấy repository dù class cấu hình đã được nạp | Nhầm component scan với repository scan | Xác minh `@EnableMapRepositories` có được xử lý và package repository có nằm trong phạm vi hay không. |

Có thể kiểm tra repository bean trong một test Spring context:

```java
package com.example.shop;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;

import com.example.shop.catalog.repository.ProductRepository;
import com.example.shop.session.repository.SessionRepository;

@SpringBootTest
class MapRepositoryScanTest {

    @Autowired
    ApplicationContext context;

    @Test
    void registersRepositoriesFromConfiguredPackages() {
        assertThat(context.getBean(SessionRepository.class)).isNotNull();
        assertThat(context.getBean(ProductRepository.class)).isNotNull();
    }
}
```

Ví dụ giả định cấu hình test đã bật `@EnableMapRepositories` và hai interface nằm trong package được chỉ định. Nếu test context không khởi động, hãy đọc nguyên nhân đầu tiên trong chuỗi lỗi; lỗi inject thường chỉ là hệ quả cuối cùng của việc repository không được đăng ký hoặc cấu hình adapter không hoàn chỉnh.

Ngoài kiểm tra bean tồn tại, nên thử một thao tác đơn giản trên repository để xác nhận bean được tạo với KeyValue infrastructure mong muốn. Việc bean xuất hiện mới xác nhận quá trình scan và đăng ký; nó chưa chứng minh toàn bộ query method hoặc semantics của backend đều hoạt động như yêu cầu.

## 10. Quy tắc chọn phạm vi quét

- Chỉ định package chứa repository, không cần đưa package entity hoặc service vào danh sách trừ khi chúng cũng chứa repository interface.
- Chọn package gốc đủ rộng để chứa repository cần đăng ký và đủ hẹp để không quét sang module khác.
- Ưu tiên `basePackageClasses` khi muốn tham chiếu package an toàn kiểu và hỗ trợ refactor.
- Dùng `basePackages` khi cấu hình bằng tên package rõ ràng và ổn định là phù hợp.
- Khi cần nhiều package, khai báo chúng trong cùng một annotation thay vì tạo nhiều cấu hình có phạm vi chồng lấn.
- Nếu bỏ qua cả hai thuộc tính, kiểm tra kỹ package của class cấu hình vì đó là gốc quét mặc định.
- Phân biệt repository scan với component scan để tìm đúng nguyên nhân khi thiếu bean.

`basePackages` và `basePackageClasses` chỉ quyết định Spring Data tìm repository ở đâu. Chúng không thay đổi keyspace, ID, cách mapping entity hay độ bền của dữ liệu. Sau khi repository được đăng ký, hành vi lưu trữ vẫn do `KeyValueTemplate`, adapter và backend được cấu hình quyết định.
