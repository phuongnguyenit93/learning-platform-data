# Cấu hình nhiều Template và tách phạm vi repository

Trong module **SPRING_DATA_KEY_VALUE**, `KeyValueTemplate` là lớp thao tác ở mức template trên một `KeyValueAdapter`, còn repository cung cấp API lưu và truy vấn theo mô hình Spring Data. Khi ứng dụng có nhiều nhóm dữ liệu, ta có thể cần cấu hình nhiều template hoặc giới hạn từng nhóm repository vào package riêng.

Thiết kế này giúp mỗi nhóm repository dùng đúng kho lưu trữ và cấu hình đã định. Ví dụ, ứng dụng có thể tách dữ liệu danh mục khỏi dữ liệu kiểm toán, hoặc để các repository của một module nghiệp vụ dùng adapter riêng. Cần hiểu rõ ba lớp cấu hình: **template** xác định cách thao tác, **adapter** quyết định nơi dữ liệu được lưu, còn **repository scan scope** quyết định những interface repository nào được đăng ký.

## 1. Quan hệ giữa Template, Adapter, keyspace và repository

Một `KeyValueTemplate` làm việc thông qua `KeyValueAdapter`. Adapter thực hiện các thao tác lưu trữ; template cung cấp API thao tác và chuyển đổi đối tượng theo mapping context. Repository được cấu hình sẽ sử dụng template được tham chiếu trong cấu hình repository.

```mermaid
flowchart TB
    PR[ProductRepository] --> PT[productKeyValueTemplate]
    AR[AuditRepository] --> AT[auditKeyValueTemplate]
    PT --> PA[Product MapKeyValueAdapter]
    AT --> AA[Audit MapKeyValueAdapter]
    PA --> PM[(Map lưu sản phẩm)]
    AA --> AM[(Map lưu kiểm toán)]
```

Trong sơ đồ, hai adapter là hai instance độc lập. Nếu mỗi adapter được tạo bằng `new MapKeyValueAdapter()`, dữ liệu được giữ trong hai vùng Map riêng. Cấu hình này phù hợp để minh họa hai kho dữ liệu độc lập trong cùng một tiến trình.

Các khái niệm có phạm vi khác nhau:

- **Template:** cung cấp API thao tác và dùng adapter được cấu hình.
- **Adapter:** kết nối thao tác với cấu trúc lưu trữ cụ thể, chẳng hạn Map trong bộ nhớ.
- **Keyspace:** phân nhóm dữ liệu theo tên không gian khóa trong một adapter. Entity có thể khai báo keyspace bằng `@KeySpace`.
- **Repository scan scope:** package hoặc nhóm package được quét để tìm interface repository và đăng ký bean.

Tạo nhiều template không tự động tạo nhiều kho dữ liệu. Nếu hai template cùng tham chiếu một adapter instance, chúng vẫn thao tác trên cùng backend. Ngược lại, hai adapter Map độc lập sẽ giữ dữ liệu riêng ngay cả khi entity có cùng kiểu và cùng giá trị ID.

## 2. Cấu hình hai Template với hai Map adapter riêng

Giả sử ứng dụng có hai nhóm nghiệp vụ:

- `catalog`: quản lý sản phẩm.
- `audit`: lưu các bản ghi sự kiện kiểm toán.

Ta tổ chức package repository riêng để mỗi cấu hình chỉ quét đúng nhóm của nó:

```text
com.example.app
├── catalog
│   ├── domain
│   │   └── Product.java
│   └── repository
│       └── ProductRepository.java
├── audit
│   ├── domain
│   │   └── AuditRecord.java
│   └── repository
│       └── AuditRecordRepository.java
└── config
    ├── CatalogKeyValueConfiguration.java
    └── AuditKeyValueConfiguration.java
```

### Template và repository cho catalog

```java
package com.example.app.config;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.keyvalue.core.MapKeyValueAdapter;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(
    basePackages = "com.example.app.catalog.repository",
    keyValueTemplateRef = "catalogKeyValueTemplate"
)
public class CatalogKeyValueConfiguration {

    @Bean
    KeyValueTemplate catalogKeyValueTemplate() {
        return new KeyValueTemplate(new MapKeyValueAdapter());
    }
}
```

`catalogKeyValueTemplate` là tên bean được tham chiếu bởi thuộc tính `keyValueTemplateRef`. Repository trong package `com.example.app.catalog.repository` sẽ được cấu hình để dùng template này.

### Template và repository cho audit

```java
package com.example.app.config;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.keyvalue.core.MapKeyValueAdapter;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(
    basePackages = "com.example.app.audit.repository",
    keyValueTemplateRef = "auditKeyValueTemplate"
)
public class AuditKeyValueConfiguration {

    @Bean
    KeyValueTemplate auditKeyValueTemplate() {
        return new KeyValueTemplate(new MapKeyValueAdapter());
    }
}
```

Hai cấu hình trên dùng hai tên bean khác nhau và hai adapter Map riêng. Khi ứng dụng khởi động, Spring đăng ký các repository tìm thấy trong từng package với template tương ứng.

Các ví dụ dùng `@EnableMapRepositories` của Spring Data Map. Tên package, thuộc tính annotation và cách cấu hình adapter cần được đối chiếu với phiên bản Spring Data mà dự án đang sử dụng. Nếu dùng một adapter khác, thay phần tạo adapter và giữ nguyên nguyên tắc tham chiếu đúng template.

## 3. Khai báo Entity và Repository theo từng phạm vi

Entity của nhóm catalog có thể dùng keyspace riêng:

```java
package com.example.app.catalog.domain;

import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("catalog-products")
public class Product {

    @Id
    private String id;

    private String name;
    private long priceInCents;

    // Constructor, getter và setter
}
```

Repository của nhóm catalog:

```java
package com.example.app.catalog.repository;

import com.example.app.catalog.domain.Product;
import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface ProductRepository
        extends KeyValueRepository<Product, String> {
}
```

Nhóm audit có entity và repository riêng:

```java
package com.example.app.audit.domain;

import java.time.Instant;
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("audit-records")
public class AuditRecord {

    @Id
    private String id;

    private String action;
    private Instant occurredAt;

    // Constructor, getter và setter
}
```

```java
package com.example.app.audit.repository;

import com.example.app.audit.domain.AuditRecord;
import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface AuditRecordRepository
        extends KeyValueRepository<AuditRecord, String> {
}
```

`@KeySpace` đặt tên nhóm dữ liệu bên trong adapter. Repository scan scope xác định interface repository nào được đăng ký. Hai cơ chế này bổ sung cho nhau: package riêng giúp quản lý cấu hình repository; keyspace riêng giúp phân biệt loại entity trong backend.

## 4. Tách repository scope bằng package scan

Thuộc tính `basePackages` giới hạn nơi Spring tìm interface repository. Mỗi cấu hình `@EnableMapRepositories` nên khai báo phạm vi rõ ràng:

```java
@EnableMapRepositories(
    basePackages = "com.example.app.catalog.repository",
    keyValueTemplateRef = "catalogKeyValueTemplate"
)
```

```java
@EnableMapRepositories(
    basePackages = "com.example.app.audit.repository",
    keyValueTemplateRef = "auditKeyValueTemplate"
)
```

Không để hai cấu hình cùng quét một package repository nếu không có chủ đích. Khi cùng một interface được nhiều cấu hình đăng ký, ứng dụng có thể gặp lỗi bean trùng tên hoặc repository được gắn với template ngoài dự kiến.

Với dự án muốn tránh chuỗi package dạng text, có thể dùng `basePackageClasses` cùng một class đánh dấu nằm trong package repository:

```java
@EnableMapRepositories(
    basePackageClasses = CatalogRepositoryMarker.class,
    keyValueTemplateRef = "catalogKeyValueTemplate"
)
```

`CatalogRepositoryMarker` chỉ cần là một kiểu nằm trong package cần quét. Cách này giúp IDE hỗ trợ refactor package an toàn hơn. Dùng `basePackages` hoặc `basePackageClasses` tùy quy ước tổ chức mã nguồn, nhưng cần bảo đảm các phạm vi quét không vô tình chồng lấn.

Nếu ứng dụng có nhiều nhóm repository dùng chung một kho dữ liệu, các cấu hình có thể tham chiếu cùng một template bean. Khi đó, package scan vẫn tách biệt nhưng dữ liệu vẫn được lưu trong cùng backend. Đây là cách tổ chức hợp lý khi muốn phân chia module mã nguồn mà không cần cô lập dữ liệu vật lý.

## 5. Chọn giữa nhiều Template và một Template dùng nhiều keyspace

Không phải cứ có nhiều nhóm entity là cần nhiều template. Hãy chọn cấu hình theo yêu cầu lưu trữ thực tế:

| Nhu cầu | Cấu hình phù hợp | Ý nghĩa |
|---|---|---|
| Nhiều loại entity cùng backend, cùng chính sách | Một template, nhiều keyspace | Dễ quản lý, dùng chung adapter |
| Nhiều package repository nhưng cùng backend | Một template được nhiều repository scope tham chiếu | Tách module mã nguồn, chia sẻ dữ liệu |
| Mỗi nhóm cần backend hoặc adapter khác nhau | Nhiều template, mỗi template tham chiếu adapter tương ứng | Tách cấu hình truy cập và nơi lưu trữ |
| Hai kho Map độc lập cho hai nhóm dữ liệu tạm | Hai template và hai `MapKeyValueAdapter` instance | Dữ liệu nằm ở hai Map riêng trong cùng tiến trình |
| Nhiều template cần truy cập cùng backend | Các template tham chiếu cùng adapter/backend instance | Chia sẻ dữ liệu; cần thống nhất mapping và chính sách truy cập |

Ví dụ, `Product`, `Category` và `Brand` có thể cùng nằm trong một adapter với các keyspace khác nhau. Nếu catalog và audit có yêu cầu lưu trữ khác nhau, chẳng hạn catalog dùng backend bền vững còn audit dùng một hệ thống chuyên ghi sự kiện, mỗi nhóm có thể dùng template và adapter phù hợp với backend tương ứng.

Keyspace là cách phân vùng logic, không phải ranh giới bảo mật. Việc tách package repository cũng không ngăn mã trong package khác gọi bean repository nếu bean đã được inject. Nếu cần phân quyền hoặc cô lập tenant, phải thực hiện kiểm soát ở tầng dịch vụ, bảo mật và backend; không dựa riêng vào tên package hoặc keyspace.

## 6. Inject đúng Template khi thao tác trực tiếp

Khi service cần dùng `KeyValueOperations` trực tiếp thay vì repository, hãy chỉ rõ bean bằng `@Qualifier` nếu ứng dụng có nhiều template:

```java
package com.example.app.catalog.service;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.stereotype.Service;

@Service
public class CatalogLookupService {

    private final KeyValueOperations catalogOperations;

    public CatalogLookupService(
            @Qualifier("catalogKeyValueTemplate")
            KeyValueOperations catalogOperations) {
        this.catalogOperations = catalogOperations;
    }

    // Dùng catalogOperations cho thao tác KeyValue của catalog
}
```

Nếu inject theo kiểu mà có nhiều bean cùng implement `KeyValueOperations` nhưng không có `@Qualifier` hoặc bean `@Primary`, Spring có thể báo lỗi không xác định được bean phù hợp. Đặt qualifier tường minh giúp ý định phụ thuộc rõ ràng và tránh việc một service vô tình dùng template của nhóm khác.

Có thể đánh dấu một template là `@Primary` để dùng làm lựa chọn mặc định khi inject theo kiểu. Tuy nhiên, với service cần truy cập một phạm vi cụ thể, vẫn nên dùng `@Qualifier` để thể hiện chính xác template cần sử dụng.

## 7. Quản lý vòng đời và tính nhất quán dữ liệu

Với Map adapter, mỗi instance thường giữ dữ liệu trong bộ nhớ của tiến trình. Hai adapter độc lập có hai vùng dữ liệu độc lập; khi ứng dụng khởi động lại, dữ liệu trong cả hai vùng có thể mất. Việc chia thành nhiều template không tạo ra persistence, backup hoặc cơ chế đồng bộ giữa các instance ứng dụng.

Khi thiết kế nhiều template, cần kiểm tra các điểm sau:

1. **Danh tính adapter:** xác định template nào dùng adapter nào; ghi rõ adapter có được chia sẻ giữa các template hay không.
2. **Tên bean:** dùng tên ổn định, có ý nghĩa theo phạm vi như `catalogKeyValueTemplate` và `auditKeyValueTemplate`.
3. **Repository scan:** mỗi cấu hình chỉ quét package cần quản lý; tránh đăng ký lặp interface repository.
4. **Keyspace và ID:** chọn keyspace rõ ràng, bảo đảm định danh phù hợp với phạm vi dữ liệu.
5. **Vòng đời:** quyết định khi nào dữ liệu được tạo, làm sạch hoặc nạp lại; kiểm soát dữ liệu tồn đọng trong test.
6. **Độ bền:** nếu dữ liệu cần tồn tại qua restart hoặc dùng chung nhiều instance, chọn backend đáp ứng yêu cầu đó.

Trong kiểm thử, có thể xác minh mỗi repository thao tác trên đúng template bằng cách lưu một bản ghi vào nhóm catalog và một bản ghi vào nhóm audit, sau đó đọc lại qua repository tương ứng. Nếu hai adapter được tạo độc lập, việc tìm ID của nhóm catalog trong repository audit không nên trả về bản ghi catalog. Bài kiểm thử này giúp phát hiện cấu hình tham chiếu nhầm template hoặc vô tình dùng chung adapter.

## 8. Lỗi thường gặp khi cấu hình nhiều Template

| Biểu hiện | Nguyên nhân thường gặp | Hướng kiểm tra |
|---|---|---|
| Không tìm thấy bean template khi khởi động | `keyValueTemplateRef` trỏ đến tên bean không tồn tại hoặc sai chính tả | Đối chiếu tên tham chiếu với tên `@Bean` |
| Repository dùng nhầm kho dữ liệu | Nhiều cấu hình cùng dùng một template ref hoặc cấu hình scan chồng lấn | Kiểm tra từng `@EnableMapRepositories` và adapter tương ứng |
| Lỗi bean repository trùng tên | Hai cấu hình quét cùng interface repository | Tách package hoặc điều chỉnh `basePackages`/`basePackageClasses` |
| Inject `KeyValueOperations` bị mơ hồ | Có nhiều template cùng kiểu mà không có qualifier phù hợp | Dùng `@Qualifier` hoặc xác định bean mặc định bằng `@Primary` |
| Dữ liệu không xuất hiện trong repository khác | Hai template dùng hai adapter độc lập | Xác minh đây là chủ đích hay cần chia sẻ adapter |
| Dữ liệu biến mất sau restart | Dữ liệu đang lưu trong Map của tiến trình | Dùng backend có độ bền nếu cần lưu lâu dài |
| Test ảnh hưởng lẫn nhau | Adapter hoặc Spring context được dùng chung giữa các test | Tạo mới hoặc làm sạch dữ liệu theo vòng đời test |

Khi gặp lỗi, hãy kiểm tra thứ tự: tên bean được tham chiếu, package repository được quét, adapter thực tế của template và keyspace của entity. Bốn điểm này thường giúp xác định lỗi cấu hình mà không phải thay đổi tùy tiện cấu trúc repository.

## 9. Quy trình triển khai cấu hình

Khi cần tách nhiều phạm vi lưu trữ trong Spring Data KeyValue, có thể thực hiện theo trình tự:

1. Liệt kê nhóm entity và repository theo từng module nghiệp vụ.
2. Quyết định nhóm nào dùng chung backend và nhóm nào cần adapter riêng.
3. Chọn keyspace cho từng loại entity; tránh dùng cùng keyspace cho những mô hình dữ liệu không tương thích.
4. Khai báo template bean với tên rõ nghĩa và gắn adapter phù hợp.
5. Tạo cấu hình repository riêng, chỉ rõ `basePackages` hoặc `basePackageClasses` và `keyValueTemplateRef`.
6. Dùng `@Qualifier` khi service inject trực tiếp template hoặc `KeyValueOperations`.
7. Kiểm thử việc lưu, tìm và xóa trong từng phạm vi; xác nhận dữ liệu được chia sẻ hoặc cô lập đúng như thiết kế.
8. Đánh giá vòng đời, giới hạn bộ nhớ, độ bền và nhu cầu chia sẻ dữ liệu giữa các instance.

Với Spring Data KeyValue, nhiều template và repository scope là công cụ tổ chức cách truy cập dữ liệu. Chất lượng cô lập và độ bền vẫn phụ thuộc vào adapter/backend thực tế, cách cấu hình package scan và quy tắc mà ứng dụng áp dụng cho entity, keyspace cùng định danh.
