# ArchUnit và kiểm chứng quy tắc kiến trúc từ cấu trúc bytecode

## Mục tiêu học tập

Một hệ thống Java có thể biên dịch và chạy qua toàn bộ unit test nhưng vẫn vi phạm kiến trúc mà nhóm đã thống nhất: tầng domain gọi trực tiếp JDBC, controller truy cập repository bỏ qua service, hoặc hai module nghiệp vụ phụ thuộc vòng tròn. Đây không nhất thiết là lỗi cú pháp hoặc lỗi được một unit test nghiệp vụ phát hiện. Đó là **vi phạm ranh giới phụ thuộc**, có thể làm mã khó thay đổi, khó kiểm thử và kéo các quyết định hạ tầng vào nơi đáng ra chỉ chứa quy tắc nghiệp vụ.

**ArchUnit** là thư viện giúp viết những quy tắc kiến trúc thành **test Java có thể chạy tự động**. Công cụ phân tích **bytecode đã biên dịch** để tạo mô hình lớp, package, phương thức và quan hệ phụ thuộc, rồi đối chiếu chúng với quy tắc do nhóm định nghĩa. Nhờ đó, lời hứa “domain không phụ thuộc infrastructure” có thể trở thành một điều kiện mà CI kiểm tra ở mỗi thay đổi mã. Tuy nhiên, ArchUnit **không tự suy ra kiến trúc đúng**, cũng không chứng minh tất cả hành vi runtime hoặc tính đúng nghiệp vụ.

Bài thuộc chương **Công cụ Java**, học phần **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**: học cách phân tích tĩnh mã nguồn và bytecode, đọc cảnh báo, đánh giá false positive và tích hợp kiểm tra vào IDE, build, CI.

Sau bài này, bạn có thể:

- Giải thích đường đi **Java source → class file → ArchUnit import → ArchRule → kết quả test**.
- Viết test kiểm tra hướng phụ thuộc package, ranh giới tầng, quy ước đặt tên và chu trình giữa các nhóm package.
- Thiết lập ArchUnit với **JUnit 5**, Maven hoặc Gradle và hiểu giai đoạn cần có bytecode.
- Sử dụng `ClassFileImporter`, `JavaClasses`, `ArchRuleDefinition`, `@AnalyzeClasses`, `@ArchTest`, `layeredArchitecture()` và `slices()` ở mức nền tảng.
- Phân biệt lỗi kiến trúc có thật với cảnh báo do **phạm vi import, package pattern hoặc mô hình phụ thuộc** không phù hợp.
- Quản lý nợ kiến trúc bằng rule có lý do, ngoại lệ hẹp và `FreezingArchRule` thay vì tắt kiểm tra toàn bộ.
- Ghi bằng chứng từ một bài architecture test thất bại và đưa test vào quy trình review/CI.

## 1. Vì sao cần kiểm chứng kiến trúc như kiểm thử mã?

Xét một dự án Java được chia thành các package:

```text
com.example.shop
├── web               # HTTP controller / REST endpoint
├── application       # Điều phối use case
├── domain            # Mô hình và quy tắc nghiệp vụ
└── infrastructure    # Database, HTTP client, file system
```

Nhóm thống nhất rằng **domain không biết infrastructure**: các đối tượng nghiệp vụ không nên nhập một repository implementation cụ thể hay gọi JDBC. Nhưng một developer có thể thêm:

```java
// Ví dụ về vi phạm, đặt trong package com.example.shop.domain
import com.example.shop.infrastructure.JpaOrderRepository;

public final class OrderPolicy {
    private final JpaOrderRepository repository;

    public OrderPolicy(JpaOrderRepository repository) {
        this.repository = repository;
    }
}
```

Đoạn code có thể hoàn toàn hợp lệ với `javac` nếu class và dependency tồn tại. Một unit test chỉ kiểm tra kết quả tính phí có thể vẫn pass. Tuy nhiên, **mũi tên phụ thuộc từ domain tới infrastructure đã xuất hiện**.

ArchUnit có thể biến quy tắc kiến trúc thành điều kiện kiểm tra có thể lặp lại:

```text
Không có class trong com.example.shop.domain..
được phụ thuộc vào class trong com.example.shop.infrastructure..
```

Khi bytecode chứa dependency bị cấm, architecture test sẽ báo vi phạm. Đây là **hợp đồng cấu trúc** của codebase, không phải hợp đồng về giá trị đầu ra của method.

### 1.1. Đồ thị phụ thuộc mong muốn và đồ thị quan sát được

```mermaid
flowchart TB
    subgraph Allowed["Chiều phụ thuộc dự kiến"]
      W["web"] --> A["application"]
      A --> D["domain"]
      I["infrastructure"] --> D
    end
    subgraph Violation["Vi phạm cần ngăn"]
      D2["domain"] -->|"Không cho phép"| I2["infrastructure"]
    end
```

Mũi tên biểu diễn **code ở package nguồn sử dụng kiểu/thành viên từ package đích**; nó không mặc nhiên là hướng luồng request hoặc hướng dữ liệu chạy trong hệ thống.

Với kiến trúc ports-and-adapters, infrastructure có thể triển khai interface do domain hoặc application sở hữu. Vì vậy, **dependency trong bytecode có thể đi từ adapter vào abstraction**, dù request lúc chạy đi theo chiều ngược qua interface.

### 1.2. Quy tắc kiến trúc phải được nhóm chọn trước

ArchUnit không biết liệu dự án của bạn nên là layered architecture, onion architecture, modular monolith hay một cấu trúc khác. Hai quy tắc trái nhau đều có thể biểu diễn thành test Java; **chỉ một quy tắc đúng với hợp đồng kiến trúc đã thống nhất**.

Trước khi viết test, hãy mô tả:

- Thành phần/package nào giữ trách nhiệm gì?
- Dependency được phép theo chiều nào?
- Dependency nào bị cấm tuyệt đối?
- Có ngoại lệ đã được review không?
- Generated code, test code, migration code nằm trong phạm vi nào?
- Rule có cần áp dụng cho cả source module khác, dependency JAR hoặc chỉ class nội bộ?

## 2. ArchUnit nhìn thấy gì khi đọc bytecode?

Quy trình khái niệm:

```mermaid
flowchart LR
    S[".java"] --> J["javac / build"]
    J --> B[".class hoặc JAR"]
    B --> C["ClassFileImporter"]
    C --> M["JavaClasses / JavaClass / dependencies"]
    M --> R["ArchRule"]
    R --> T{"Rule thỏa?"}
    T -->|"Có"| P["Test pass"]
    T -->|"Không"| F["Test fail + violation details"]
```

ArchUnit đọc các **class file Java đã được biên dịch** và xây mô hình có thể truy vấn. Ví dụ về những quan hệ thường hữu ích:

| Phần tử bytecode | Ví dụ | Quy tắc có thể đặt |
| --- | --- | --- |
| Lớp và package | `OrderService` thuộc `..application..` | Class thuộc đúng package |
| Kiểu field/tham số/return | Field kiểu `JpaOrderRepository` | Domain không dùng kiểu infrastructure |
| Kế thừa/interface | `RepositoryAdapter implements OrderPort` | Implementation tuân thủ ranh giới |
| Gọi method/constructor | `new SqlClient()` hoặc lời gọi method | Không gọi API cấm từ package này |
| Truy cập field | Class A đọc field của class B | Không có access vượt ranh giới |
| Annotation còn hiện diện trong class file | `@Service` hoặc annotation tương ứng | Kiểm tra quy ước placement |
| Quan hệ giữa package/slice | `order → payment → order` | Không có dependency cycle |

**Ranh giới quan trọng:** ArchUnit kiểm tra cấu trúc có thể suy ra từ bytecode mà nó import. Một dòng `import` trong source **không tạo dependency chỉ vì xuất hiện trong text** nếu import đó không được sử dụng để sinh bytecode liên quan. Ngược lại, code do annotation processor hoặc compiler sinh ra có thể tạo dependency không hiển thị rõ trong source ban đầu.

### 2.1. ArchUnit không chạy toàn bộ ứng dụng để tìm dependency

Nó không cần mở HTTP server, kết nối database hoặc chạy một giao dịch nghiệp vụ để kiểm tra kiểu phụ thuộc tĩnh. Điều này giúp architecture test nhanh hơn một số integration test, nhưng cũng tạo giới hạn:

- Reflection theo tên class/chuỗi động có thể không được biểu diễn thành cạnh gọi tĩnh tương ứng.
- Dependency injection qua interface có thể giữ **quan hệ runtime giữa abstraction và implementation** mà bytecode của caller chỉ thấy interface.
- Proxy, plugin, service loader, class được tải động hoặc native method có thể làm đồ thị thực tế phức tạp hơn.
- Một dependency có trong bytecode **chưa chắc được thực thi** trên mọi đường runtime.
- Một rule package pass **không chứng minh** code đúng nghiệp vụ, thread-safe, tránh SQL injection hoặc không có NPE.

Vì vậy, ArchUnit phù hợp để kiểm chứng **phụ thuộc tĩnh và quy ước kiến trúc**, không thay thế CFG/data-flow analysis chuyên sâu, kiểm thử hành vi hoặc kiểm tra bảo mật.

## 3. Bộ khái niệm quan trọng

ArchUnit chia các API thực hành thành ba lớp:

| Nhóm API | Vai trò | Ví dụ |
| --- | --- | --- |
| **Core** | Import và biểu diễn lớp/phụ thuộc từ bytecode | `ClassFileImporter`, `JavaClasses`, `JavaClass` |
| **Lang** | Biểu diễn điều kiện kiểm tra dưới dạng rule có thể chạy | `ArchRule`, `classes()`, `noClasses()` |
| **Library** | Quy tắc kiến trúc phổ biến ở mức cao | `layeredArchitecture()`, `onionArchitecture()`, `slices()` |

Một `ArchRule` trả lời câu hỏi: **trong tập class đã import, quan hệ cấu trúc có thỏa mô tả này không?** Nếu không, quá trình kiểm tra đưa ra các vi phạm có thể đối chiếu về nơi phát sinh dependency.

### 3.1. `JavaClasses` và `JavaClass` là mô hình, không phải object nghiệp vụ

```java
JavaClasses imported = new ClassFileImporter()
        .importPackages("com.example.shop");
```

`imported` đại diện cho các class mà importer tìm được trong phạm vi đã chọn. Nó không chứa instance `Order` được tạo trong một request thật, cũng không mô phỏng toàn bộ trạng thái heap đang chạy.

### 3.2. `ArchRule` là tiêu chí được viết bằng Java

```java
ArchRule rule = noClasses()
        .that().resideInAPackage("..domain..")
        .should().dependOnClassesThat()
        .resideInAPackage("..infrastructure..");

rule.check(imported);
```

Đoạn trên là phần cốt lõi của kiểm tra: **không class nào trong domain được có dependency tới infrastructure**. Khi kiểm tra thất bại, rule cung cấp thông tin về vi phạm; trong JUnit, thất bại thường khiến test không đạt.

### 3.3. Package pattern không phải regex thông thường

ArchUnit dùng cú pháp **package identifiers**, trong đó `..` biểu diễn một đoạn tên package qua nhiều mức, còn `(*)`/`(**)` trong `slices()` tạo nhóm capture. Ví dụ:

```text
..domain..             các package có đoạn domain phù hợp
com.example.shop..     nhóm package dưới root đã chọn
com.example.shop.(*).. các slice theo một đoạn package ngay sau root
```

Hãy kiểm tra pattern với **package thực tế**. Một tên package khác dự kiến có thể khiến class nằm ngoài rule. Cũng không nên coi một pattern là regex Java thông thường chỉ vì nó chứa dấu chấm.

## 4. Thêm ArchUnit vào dự án Java

Ví dụ dưới đây dùng **JUnit 5**. Tài liệu ArchUnit chính thức có ví dụ `archunit-junit5` phiên bản `1.5.1`; hãy đối chiếu phiên bản khả dụng, JDK và dependency của project trước khi áp dụng vào build thực.

### 4.1. Maven

Trong `pom.xml`:

```xml
<dependency>
    <groupId>com.tngtech.archunit</groupId>
    <artifactId>archunit-junit5</artifactId>
    <version>1.5.1</version>
    <scope>test</scope>
</dependency>
```

`archunit-junit5` là artifact tiện ích chứa thành phần API và JUnit TestEngine tương ứng. Dự án còn cần cấu hình chạy **JUnit Platform** phù hợp để các architecture test được phát hiện và thực thi. Nếu tổ chức quản lý phiên bản tập trung qua dependency management, nên theo chính sách đó thay vì nhân bản version khắp các module.

### 4.2. Gradle với Groovy DSL

Trong `build.gradle`:

```groovy
dependencies {
    testImplementation 'com.tngtech.archunit:archunit-junit5:1.5.1'
}

test {
    useJUnitPlatform()
}
```

Nếu dự án đã dùng JUnit Platform, không thêm cấu hình trùng lặp một cách máy móc. Tương tự, project Kotlin DSL cần cú pháp `build.gradle.kts` tương ứng.

### 4.3. Đặt file test ở đâu?

Một cách tổ chức:

```text
src/
├── main/java/com/example/shop/...
└── test/java/com/example/shop/ArchitectureTest.java
```

Dù đặt trong `src/test/java`, các rule có thể phân tích **class của mã production**. Điều quyết định là **phạm vi import**, không phải việc file test nằm ở thư mục nào.

### 4.4. Vì sao không chỉ thêm dependency?

Thêm artifact vào classpath chưa có nghĩa architecture test sẽ chạy. Cần:

1. Có class file đã biên dịch.
2. Có test định nghĩa `ArchRule` và xác định lớp cần import.
3. Có test engine hoặc phương thức gọi `rule.check(...)` phù hợp.
4. Có Maven/Gradle task thực sự chạy test trong IDE và CI.
5. Kiểm tra danh sách test được phát hiện, không chỉ nhìn “build succeeded”.

## 5. Cách một: dùng `ClassFileImporter` trong test JUnit thông thường

Đây là cách dễ thấy đường đi từ import tới check. Ví dụ đầy đủ:

```java
package com.example.shop;

import com.tngtech.archunit.core.domain.JavaClasses;
import com.tngtech.archunit.core.importer.ClassFileImporter;
import com.tngtech.archunit.lang.ArchRule;
import org.junit.jupiter.api.Test;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

class ArchitectureImportTest {

    @Test
    void domainMustNotDependOnInfrastructure() {
        JavaClasses imported = new ClassFileImporter()
                .importPackages("com.example.shop");

        ArchRule rule = noClasses()
                .that().resideInAPackage("..domain..")
                .should().dependOnClassesThat()
                .resideInAPackage("..infrastructure..")
                .because("Domain phải độc lập với chi tiết lưu trữ");

        rule.check(imported);
    }
}
```

Đọc lần lượt:

- `ClassFileImporter` chọn class dựa trên classpath/package.
- `noClasses().that()` chọn **nhóm class nguồn** mà ta muốn cấm một quan hệ.
- `dependOnClassesThat()` xác định **loại quan hệ cần cấm**.
- `resideInAPackage("..infrastructure..")` chọn **nhóm class đích**.
- `because(...)` ghi lý do kiến trúc trong mô tả rule.
- `check(imported)` thực hiện đánh giá và báo vi phạm nếu có.

### 5.1. Quy tắc cấm khác với quy tắc yêu cầu

Hai mục tiêu sau khác nhau:

```text
Cấm domain -> infrastructure.
Yêu cầu mọi class domain phải có một dependency cụ thể.
```

`noClasses()...should().dependOnClassesThat()` là dạng **cấm quan hệ**. Nó không có nghĩa “mỗi class domain buộc phải dùng interface X”. Khi viết rule, hãy xác định mình đang kiểm tra **không tồn tại dependency bị cấm** hay **tồn tại thuộc tính được yêu cầu**.

### 5.2. ArchUnit không bắt buộc dùng annotation `@ArchTest`

Bạn có thể import rồi gọi `rule.check(imported)` trong một `@Test` thông thường. `@ArchTest` chỉ là tích hợp JUnit thuận tiện, cho phép ArchUnit tự import và cache tập class theo cấu hình test.

## 6. Cách hai: `@AnalyzeClasses` và `@ArchTest` của JUnit 5

Trong dự án có nhiều rule, mô hình annotation thường gọn hơn:

```java
package com.example.shop;

import com.tngtech.archunit.core.importer.ImportOption.DoNotIncludeTests;
import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

@AnalyzeClasses(
        packages = "com.example.shop",
        importOptions = DoNotIncludeTests.class
)
public class ArchitectureTest {

    @ArchTest
    public static final ArchRule domain_does_not_depend_on_infrastructure =
            noClasses()
                    .that().resideInAPackage("..domain..")
                    .should().dependOnClassesThat()
                    .resideInAPackage("..infrastructure..")
                    .because("Kiến trúc phụ thuộc vào abstraction, không vào adapter");
}
```

Với `archunit-junit5` và JUnit Platform hoạt động, test engine xử lý thành viên `@ArchTest`. Không cần thêm `@Test` vào field. Cách này giảm phần lặp lại khi nhiều rule dùng cùng tập class.

### 6.1. Vì sao `@AnalyzeClasses` quan trọng?

Nó xác định **bằng chứng đầu vào** cho rule:

- `packages = "com.example.shop"`: import các class trong các package phù hợp.
- `packagesOf = SomeApplicationClass.class`: có thể gắn phạm vi theo package của class đã biết để giảm sai sót khi refactor.
- `importOptions = DoNotIncludeTests.class`: loại các class từ vị trí test theo chính sách import.
- `wholeClasspath = true`: có thể import phạm vi rất rộng; không nên dùng nếu chưa hiểu chi phí và phạm vi.

Nếu phạm vi import không chứa module `infrastructure` hoặc `domain` mong muốn, rule có thể không kiểm tra đúng điều cần bảo vệ.

### 6.2. Có thể viết `@ArchTest` dưới dạng method

```java
@ArchTest
static void checkDomain(JavaClasses classes) {
    ArchRule rule = noClasses()
            .that().resideInAPackage("..domain..")
            .should().dependOnClassesThat()
            .resideInAPackage("..infrastructure..");

    rule.check(classes);
}
```

Method được ArchUnit cung cấp tham số `JavaClasses` từ tập đã import. Ví dụ này cần nằm trong test class có `@AnalyzeClasses` và các import Java tương ứng.

### 6.3. Caching giúp giảm chi phí nhưng không thay độ bao phủ

ArchUnit JUnit support có cơ chế cache tập class đã import. Nhờ vậy, nhiều rule trên cùng package không phải import bytecode lặp lại không cần thiết. Tuy nhiên, **cache không tự mở rộng phạm vi quét**. Nếu package target sai hoặc module chưa compile, kết quả vẫn không bao phủ mục tiêu.

## 7. Kiểm tra dependency direction bằng một ca vi phạm cụ thể

Giả sử mã nghiệp vụ phụ thuộc adapter lưu trữ:

```java
// src/main/java/com/example/shop/domain/OrderPolicy.java
package com.example.shop.domain;

import com.example.shop.infrastructure.SqlOrderStore;

public final class OrderPolicy {
    private final SqlOrderStore store;

    public OrderPolicy(SqlOrderStore store) {
        this.store = store;
    }
}
```

Đường phụ thuộc tĩnh:

```text
com.example.shop.domain.OrderPolicy
    -> com.example.shop.infrastructure.SqlOrderStore
```

Quy tắc `domain_does_not_depend_on_infrastructure` sẽ coi đây là vi phạm nếu class ở cả hai đầu được import/mô hình hóa đủ. **Không cần chạy `OrderPolicy` trong một request thật** để thấy field/constructor tham chiếu kiểu từ package bị cấm.

### 7.1. Sửa bằng đảo chiều phụ thuộc

Đưa abstraction về phía lõi:

```java
// com.example.shop.domain.OrderStore
package com.example.shop.domain;

public interface OrderStore {
    void save(Order order);
}
```

Service dùng interface:

```java
// com.example.shop.application.PlaceOrder
package com.example.shop.application;

import com.example.shop.domain.Order;
import com.example.shop.domain.OrderStore;

public final class PlaceOrder {
    private final OrderStore orders;

    public PlaceOrder(OrderStore orders) {
        this.orders = orders;
    }

    public void execute(Order order) {
        orders.save(order);
    }
}
```

Adapter triển khai interface:

```java
// com.example.shop.infrastructure.SqlOrderStore
package com.example.shop.infrastructure;

import com.example.shop.domain.Order;
import com.example.shop.domain.OrderStore;

public final class SqlOrderStore implements OrderStore {
    @Override
    public void save(Order order) {
        // Sử dụng JDBC/JPA theo thiết kế ứng dụng.
    }
}
```

Bây giờ các dependency kiểu tĩnh chủ yếu là:

```text
application -> domain.OrderStore
infrastructure -> domain.OrderStore
domain -X-> infrastructure
```

Composition root hoặc framework cấu hình dependency injection quyết định instance adapter nào được cấp cho service lúc chạy. ArchUnit kiểm tra **hướng dependency** của code; nó không tự chứng minh Spring/Jakarta DI đã đăng ký bean đúng, giao dịch DB hoạt động hoặc `save` đúng nghiệp vụ.

## 8. Quy tắc phân tầng với `layeredArchitecture()`

Khi dự án theo cấu trúc ba tầng truyền thống:

```text
com.example.shop.controller..
com.example.shop.service..
com.example.shop.persistence..
```

ta có thể dùng API Library:

```java
package com.example.shop;

import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;

import static com.tngtech.archunit.library.Architectures.layeredArchitecture;

@AnalyzeClasses(packages = "com.example.shop")
public class LayeredArchitectureTest {

    @ArchTest
    static final ArchRule layers_are_respected =
            layeredArchitecture()
                    .consideringAllDependencies()
                    .layer("Controller").definedBy("..controller..")
                    .layer("Service").definedBy("..service..")
                    .layer("Persistence").definedBy("..persistence..")
                    .whereLayer("Controller")
                        .mayNotBeAccessedByAnyLayer()
                    .whereLayer("Service")
                        .mayOnlyBeAccessedByLayers("Controller")
                    .whereLayer("Persistence")
                        .mayOnlyBeAccessedByLayers("Service");
}
```

Mô hình này chủ yếu quy định **tầng nào được phép truy cập tầng nào**:

- Không có tầng nào được truy cập ngược vào Controller.
- Service chỉ được truy cập từ Controller theo chính sách ví dụ.
- Persistence chỉ được truy cập từ Service theo chính sách ví dụ.

Các ràng buộc này là **một lựa chọn kiến trúc**, không phải quy tắc Java bắt buộc cho mọi dự án. Service có thể được dùng bởi scheduler hoặc message consumer nằm ngoài Controller trong hệ thống thực tế; khi đó cần sửa mô hình layer cho đúng thay vì suppress tùy tiện.

### 8.1. `consideringAllDependencies()` không có nghĩa “cả hệ thống đã an toàn”

Đây là tham số về **cách ArchUnit xét dependency trong rule phân tầng**, không phải một lời hứa đã kiểm tra mọi đường runtime, mọi module, mọi bytecode có thể tải động hoặc mọi thuộc tính an toàn.

Điều gì được xét vẫn phụ thuộc:

- Package patterns định nghĩa layer.
- Các class thực sự được import.
- Dependency có thể đọc từ bytecode.
- Các rule đã khai báo và exception nếu có.
- Cấu hình và giới hạn của lần chạy.

### 8.2. Tránh áp mô hình layered và onion cùng lúc mà không suy nghĩ

Trong kiến trúc onion/clean, adapter có thể phụ thuộc abstraction ở domain/application; còn một mô hình layered truyền thống có thể biểu diễn service phụ thuộc persistence. **Hai hướng dependency không nhất thiết tương thích**.

Chọn bộ rule dựa trên **kiến trúc thật đã phê duyệt**, không chỉ vì cả hai API đều có sẵn. Nếu bộ rule mâu thuẫn, test thất bại không chứng minh developer đã làm sai — có thể chính **đặc tả kiến trúc** chưa nhất quán.

## 9. Onion architecture: giữ lõi độc lập với adapter

ArchUnit có DSL `onionArchitecture()` cho kiểu thiết kế mà lõi domain/application không phụ thuộc vào các adapter cụ thể.

Ví dụ cấu trúc:

```text
com.example.shop.domain.model..
com.example.shop.domain.service..
com.example.shop.application..
com.example.shop.adapter.rest..
com.example.shop.adapter.persistence..
```

Rule minh họa:

```java
import com.tngtech.archunit.lang.ArchRule;

import static com.tngtech.archunit.library.Architectures.onionArchitecture;

ArchRule onion = onionArchitecture()
        .domainModels("com.example.shop.domain.model..")
        .domainServices("com.example.shop.domain.service..")
        .applicationServices("com.example.shop.application..")
        .adapter("rest", "com.example.shop.adapter.rest..")
        .adapter("persistence", "com.example.shop.adapter.persistence..");
```

Có thể đặt rule này trong test và gọi `onion.check(importedClasses)`, hoặc khai báo field `@ArchTest` như ví dụ trước.

Trong cách tổ chức này:

- Domain model không bị kéo vào các chi tiết framework/hạ tầng.
- Domain service có thể dùng domain model theo thiết kế.
- Application service dùng lõi domain nhưng không phụ thuộc trực tiếp adapter.
- Adapter kết nối với môi trường ngoài và dùng abstraction bên trong.
- Những adapter không nên tạo liên kết phụ thuộc nhau trái chính sách.

**Không nên đọc “onion” như một bảo đảm về runtime isolation.** Một adapter vẫn có thể làm sai logic, rò rỉ dữ liệu hoặc cấu hình DB sai dù toàn bộ dependency direction được ArchUnit chấp nhận.

## 10. Phát hiện chu trình giữa các module nghiệp vụ bằng `slices()`

Giả sử các package được tổ chức theo năng lực nghiệp vụ:

```text
com.example.shop.order..
com.example.shop.payment..
com.example.shop.inventory..
com.example.shop.customer..
```

Nếu `order` phụ thuộc `payment`, `payment` phụ thuộc `inventory` và `inventory` lại phụ thuộc `order`, ta có một chu trình khiến việc đổi hoặc tách module khó khăn.

Sử dụng:

```java
import com.tngtech.archunit.lang.ArchRule;

import static com.tngtech.archunit.library.dependencies.SlicesRuleDefinition.slices;

ArchRule business_modules_must_be_acyclic =
        slices().matching("com.example.shop.(*)..")
                .should().beFreeOfCycles();
```

`(*)` capture đoạn package đầu tiên ngay sau `com.example.shop` để tạo slice. ArchUnit xét quan hệ giữa các slice tương ứng và báo chu trình trong đồ thị được import.

### 10.1. Chu trình cụ thể

```mermaid
flowchart LR
    O["order"] --> P["payment"]
    P --> I["inventory"]
    I --> O
```

Không cần hai class trực tiếp gọi qua lại để tạo chu trình. Chu trình có thể kéo dài qua nhiều package hoặc nhiều lớp.

### 10.2. Điều gì không được chứng minh bởi `beFreeOfCycles()`?

Nếu rule pass, ta biết **không có chu trình bị rule phát hiện trong những slice/dependency đã được xét**. Không được tự suy:

- Các module hoàn toàn không phụ thuộc nhau.
- Không có sự phụ thuộc tại runtime qua event broker, DB schema hoặc protocol.
- Không có chu trình qua class/plugin không được import.
- Các module có thể deploy độc lập mà không có thay đổi nào khác.

Nếu yêu cầu nghiêm ngặt hơn là **không slice nào phụ thuộc vào slice khác**, ArchUnit còn có phép kiểm tra `notDependOnEachOther()`; nhưng đó là **chính sách mạnh hơn**, không thay thế máy móc cho `beFreeOfCycles()`.

### 10.3. Chọn pattern theo ranh giới thật

Nếu package `com.example.shop.shared` chứa utility dùng chung, capture `(*)` sẽ tạo thêm một slice `shared`. Điều đó có thể hợp lý hoặc khiến kiểm tra rối hơn dự kiến.

Cần rà soát:

- Slice nào có mặt trong dữ liệu import?
- Package nào được capture và package nào bị bỏ?
- Những class generated hoặc adapter nằm ở đâu?
- Cần nhóm package theo tên hay theo mapping tùy biến?

Một pattern sai có thể khiến test báo vi phạm không liên quan hoặc không thấy chu trình cần bắt.

## 11. Kiểm tra quy ước tên và vị trí class

Không phải mọi kiến trúc đều chỉ nói về dependency. Đôi khi nhóm muốn một nhóm class xuất hiện ở đúng package hoặc tuân thủ convention.

Ví dụ: class có tên kết thúc bằng `Controller` phải nằm trong package web:

```java
import com.tngtech.archunit.lang.ArchRule;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.classes;

ArchRule controllers_are_in_web_package =
        classes()
                .that().haveSimpleNameEndingWith("Controller")
                .should().resideInAPackage("..web..");
```

Rule này kiểm tra **quan hệ tên class và package**, không biết class thực sự có xử lý HTTP hay không. Nếu controller của Spring dùng tên `OrderEndpoint`, nó sẽ không thuộc nhóm được chọn — **không phải vì công cụ đã chứng minh đó không phải controller**, mà vì predicate dựa trên tên không khớp.

### 11.1. Annotation và framework convention

Một phương án khác dùng annotation mà bytecode lưu và ArchUnit nhận diện:

```java
// Ý tưởng: chọn những class annotated @RestController
// rồi yêu cầu chúng nằm trong package ..web..
classes()
    .that().areAnnotatedWith(RestController.class)
    .should().resideInAPackage("..web..");
```

Ví dụ giả định project có Spring và import `org.springframework.web.bind.annotation.RestController`. Nếu annotation không có trong class file hoặc framework tạo route bằng cơ chế khác, rule này có thể không bao phủ toàn bộ endpoint.

### 11.2. Rule nên diễn tả bất biến kiến trúc

Trước khi bắt mọi class tên `*Service` phải nằm trong `..service..`, xác định các ngoại lệ thực tế: domain service, infrastructure service, các lớp dùng từ “service” theo ý nghĩa thư viện. Một convention quá rộng có thể gây false positive và khiến nhóm đặt tên code lệch nghiệp vụ chỉ để pass test.

## 12. Biết phạm vi import quan trọng hơn số lượng rule

Một rule chính xác chạy trên **tập class không đúng** có thể cho kết quả gây hiểu nhầm.

### 12.1. Khi import thiếu class

```java
@AnalyzeClasses(packages = "com.example.shop.web")
public class ArchitectureTest {
    // Nhưng rule lại muốn kiểm tra domain và infrastructure.
}
```

Nếu tập class chính chỉ chứa `web`, một rule chọn `..domain..` có thể nhận **tập class nguồn rỗng**. Với cấu hình ArchUnit mặc định hiện đại, trường hợp `should` kiểm tra tập rỗng thường **bị coi là thất bại** để tránh pass giả. Không nên vô hiệu hóa bảo vệ đó chỉ nhằm làm test xanh.

### 12.2. `allowEmptyShould(true)` cần lý do cụ thể

Có thể cho phép rule pass khi không có class nào được chọn:

```java
ArchRule optionalRule = classes()
        .that().resideInAPackage("..optional.plugin..")
        .should().haveSimpleNameEndingWith("Plugin")
        .allowEmptyShould(true);
```

Điều này hợp lý khi module thực sự tùy chọn và không tồn tại trong một số build variant. Với package domain bắt buộc phải tồn tại, cho phép empty selection có thể **che lỗi pattern hoặc source scope**.

### 12.3. Bytecode từ dependency ngoài

Một số quan hệ đến JDK hoặc thư viện bên ngoài vẫn có thể được mô hình bằng thông tin import/classpath. Tuy nhiên, chi tiết bên trong JAR thư viện có được import đầy đủ hay chỉ một phần phụ thuộc cách import và resolve missing dependencies.

Không nên gọi một test “đã kiểm tra mọi dependency ở mọi JAR” trừ khi có bằng chứng về **classpath, phạm vi import và cấu hình resolution**. Hãy ưu tiên kiểm tra hướng phụ thuộc giữa các thành phần do chính nhóm quản lý, sau đó mở rộng khi có mục tiêu cụ thể.

### 12.4. Generated code và test code

- Dùng `DoNotIncludeTests` để không vô tình đưa bytecode test vào rule production.
- Nếu code được generate trong `target/generated-sources` hoặc thư mục build, hãy xác định nó có được compile/import không.
- Code generation có thể tạo dependency ở bytecode mà người viết source không tạo trực tiếp.
- Nếu generated code vi phạm rule, cần cân nhắc sửa **template/generator** hoặc mô hình ngoại lệ có kiểm soát, không chỉ xóa file sinh rồi chạy lại.

## 13. Ví dụ một architecture test thất bại và cách đọc

Giả sử rule cấm domain → infrastructure, nhưng có class:

```text
com.example.shop.domain.PricePolicy
    có field kiểu
com.example.shop.infrastructure.JpaPriceRepository
```

Một log giả định có thể được tóm tắt:

```text
Architecture Violation:
  Rule: domain must not depend on infrastructure

  Source: com.example.shop.domain.PricePolicy
  Dependency: field type -> com.example.shop.infrastructure.JpaPriceRepository

Test status: FAILED
```

**Đây là log minh họa**, không phải đầu ra nguyên văn được tạo từ một lần chạy ArchUnit ở máy hiện tại. Khi điều tra thật, dùng thông tin vi phạm của phiên bản công cụ đang chạy.

### 13.1. Năm câu hỏi để xác minh

1. **Rule có đúng chính sách không?** Domain thật sự phải độc lập với adapter?
2. **Class source/target thuộc package nào?** Có match pattern như dự kiến không?
3. **Dependency là gì?** Field type, constructor call, method call, inheritance hay annotation?
4. **Vì sao dependency có trong bytecode?** Code viết tay, Lombok/generator hay biến đổi của build?
5. **Sửa ở đâu để giữ hợp đồng?** Đưa abstraction vào domain/application, đổi module boundary, hoặc chỉnh rule nếu mô hình kiến trúc ban đầu thiếu chính xác?

Không nên dùng `@ArchIgnore` ngay khi thấy fail. Bài architecture test chính là tín hiệu rằng sự thay đổi code có thể phá một quyết định thiết kế dài hạn.

### 13.2. Kết luận phù hợp

**Kết luận đúng mức:**

> “Ở source revision đang xét, rule `domain_does_not_depend_on_infrastructure` thất bại vì bytecode của `PricePolicy` chứa dependency kiểu tới `JpaPriceRepository` trong phạm vi import. Cần đảo chiều dependency hoặc phê duyệt ngoại lệ.”

**Không nên kết luận:**

> “Ứng dụng chắc chắn mất dữ liệu hoặc tồn tại SQL injection.”

Một dependency kiến trúc sai có thể tạo rủi ro bảo trì, kiểm thử hoặc an toàn lâu dài, nhưng không tự chứng minh một hành vi khai thác cụ thể.

## 14. Từ lỗi kiến trúc tới bản sửa có thể kiểm chứng

Quy trình thực hành:

1. Chụp lại **rule, source revision, class dependency và classpath**.
2. Xác nhận ràng buộc kiến trúc với tài liệu/nhóm thiết kế.
3. Xác định ranh giới đúng: interface, DTO, domain port, event contract hoặc adapter.
4. Thực hiện refactor giảm dependency trực tiếp thay vì ẩn bằng annotation.
5. Chạy unit test/integration test cho hành vi nghiệp vụ chịu ảnh hưởng.
6. Chạy lại ArchUnit trên cùng phạm vi và phiên bản rule.
7. Kiểm tra dependency vi phạm **thực sự biến mất** trong source/bytecode chứ không chỉ bị exclude.
8. Ghi commit sửa và quyết định trong PR.

### 14.1. ArchUnit pass không xác nhận dependency injection đã đúng

Giả sử sau refactor, `PlaceOrder` nhận `OrderStore`. ArchUnit có thể pass vì không còn domain → infrastructure. Nhưng nếu composition root quên đăng ký `SqlOrderStore`, ứng dụng có thể lỗi khi khởi động. Cần test cấu hình framework hoặc integration test riêng.

Nói cách khác: **architecture test kiểm tra ranh giới cấu trúc; integration test kiểm tra ghép nối runtime**. Hai loại bổ trợ nhau.

## 15. Kiểm soát nợ cũ bằng `FreezingArchRule`

Khi thêm ArchUnit vào ứng dụng lớn, có thể tồn tại hàng trăm quan hệ sai đã hình thành từ trước. Tắt rule cho toàn repo làm mất cơ hội ngăn code mới tạo nợ tiếp. ArchUnit có `FreezingArchRule` để **ghi nhận tập vi phạm hiện có** và **phát hiện vi phạm mới**.

Ví dụ:

```java
import com.tngtech.archunit.lang.ArchRule;
import com.tngtech.archunit.library.freeze.FreezingArchRule;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

ArchRule original = noClasses()
        .that().resideInAPackage("..domain..")
        .should().dependOnClassesThat()
        .resideInAPackage("..infrastructure..");

ArchRule frozen = FreezingArchRule.freeze(original);
```

Tạo baseline là **quyết định quản trị nợ kiến trúc**, không phải chứng minh vi phạm cũ an toàn.

### 15.1. Cách hoạt động ở mức khái niệm

```text
Lần đầu (được phê duyệt):
  12 vi phạm hiện có -> ghi baseline

Sau một thay đổi:
  12 vi phạm cũ + 1 vi phạm mới -> báo 1 mới

Sau khi sửa một vi phạm cũ:
  11 vi phạm cũ -> cập nhật baseline theo chính sách store
```

Cần đọc đúng cơ chế matching và lưu trữ của phiên bản ArchUnit, đặc biệt khi class/line thay đổi. Số lượng trong ví dụ chỉ nhằm minh họa.

### 15.2. Cấu hình store và CI

Ví dụ `archunit.properties`:

```properties
# Chỉ cho phép tạo store trong bước khởi tạo baseline có kiểm soát.
freeze.store.default.allowStoreCreation=false

# Đường lưu store nếu sử dụng implementation mặc định.
freeze.store.default.path=architecture/violations
```

Theo tài liệu, có thể tạm cho phép tạo store khi chủ động khởi tạo:

```text
-Darchunit.freeze.store.default.allowStoreCreation=true
```

Không nên bật tự động tạo baseline trên mọi CI run: nếu thiếu store mà hệ thống tự tạo mới theo mọi vi phạm hiện tại, gate có thể mất tác dụng. Đưa store vào version control, kiểm tra diff và chỉ cập nhật khi có phê duyệt.

### 15.3. Không “refreeze” vô thức

Một chế độ refreeze rộng có thể coi mọi vi phạm hiện tại là baseline mới. Điều này thuận tiện khi chủ động thay chính sách, nhưng cũng dễ che những dependency sai vừa được thêm. Cần yêu cầu reviewer kiểm tra chính xác **vi phạm nào được đưa vào baseline** và lý do.

### 15.4. `FreezingArchRule` khác với suppression

| Cơ chế | Ý nghĩa | Rủi ro |
| --- | --- | --- |
| Sửa dependency | Loại vi phạm thật | Có thể ảnh hưởng hành vi, cần regression test |
| Suppress hẹp | Không báo một trường hợp cụ thể | Có thể che vi phạm mới cùng vị trí |
| Freeze baseline | Chấp nhận tập vi phạm hiện hữu, chặn phát sinh thêm | Baseline có thể tăng nếu cập nhật không kiểm soát |
| Tắt rule | Ngừng kiểm tra loại dependency đó | Mất phát hiện trên toàn phạm vi |
| Exclude package | Bỏ phạm vi khỏi import/rule | Có thể làm pass giả hoặc mù một phần kiến trúc |

Một kiến trúc được quản trị tốt đặt **lịch giải quyết nợ cũ**, không chỉ giữ nguyên baseline vô thời hạn.

## 16. `@ArchIgnore` và ngoại lệ trong rule

ArchUnit JUnit support có `@ArchIgnore` để bỏ qua một rule hoặc test đã đánh dấu. Với JUnit 5, cần lưu ý `@Disabled` của JUnit không thay thế cơ chế `@ArchIgnore` cho các phần tử `@ArchTest` theo cách ArchUnit thiết kế.

```java
import com.tngtech.archunit.junit.ArchIgnore;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;

@ArchIgnore
@ArchTest
static final ArchRule temporarily_disabled_rule = /* rule hiện có */;
```

Đây là **minh họa vị trí annotation**; dấu `/* rule hiện có */` phải được thay bằng một `ArchRule` thật nếu sao chép vào code.

Một rule bị ignore **không phải đã được chứng minh đúng**. Nên để lại lý do, ticket, owner và ngày xem lại; tránh bỏ qua vô thời hạn mà không có quản trị.

### 16.1. Ngoại lệ theo dependency cụ thể

Với các DSL hỗ trợ, có thể cấu hình loại trừ một quan hệ cụ thể đã được review thay vì tắt toàn bộ rule phân tầng. Ví dụ API `ignoreDependency(...)` trên layered architecture có thể giới hạn ngoại lệ giữa các class xác định.

Mẫu diễn đạt quyết định:

```text
Rule:
  Không cho domain truy cập infrastructure.

Ngoại lệ:
  LegacyBridge -> OldAdapter.

Lý do:
  Chưa thể đảo chiều dependency trong bản migration hiện tại.

Owner:
  Nhóm chịu trách nhiệm module.

Review trigger:
  Khi hoàn tất migration hoặc tới mốc đã thống nhất.
```

Tính hợp lệ của ngoại lệ phải được đánh giá trên code và quy tắc thật. Một ngoại lệ đủ rộng để che tất cả class trong `..domain..` là rất khác với việc bỏ qua **một dependency cụ thể**.

### 16.2. File ignore pattern có thể che nhiều hơn dự định

ArchUnit còn hỗ trợ `archunit_ignore_patterns.txt` trên classpath để bỏ qua violation theo regex. Cơ chế này tiện cho code cũ nhưng dễ lọc nhầm nhiều finding nếu regex quá rộng.

Nếu dùng:

- Đọc kỹ pattern, thử trên tập vi phạm đã biết.
- Kiểm soát file trong version control.
- Ghi lý do và người duyệt.
- Kiểm tra khi format thông báo hoặc package thay đổi.
- Không dùng cách này thay cho việc sửa một lỗi mới nghiêm trọng.

## 17. Khi rule thất bại: lỗi code hay lỗi rule?

Một kiến trúc test có thể thất bại do **code vi phạm chính sách thật**, nhưng cũng có thể do cách mô tả chính sách chưa đúng.

| Tình huống | Nguyên nhân có thể | Hướng xác minh |
| --- | --- | --- |
| Domain dùng implementation repository | Dependency cấm có thật | Đảo chiều qua abstraction |
| Controller gọi class persistence | Vi phạm phân tầng theo chính sách | Kiểm tra cần service hay ngoại lệ có căn cứ |
| Class generated bị báo | Generator tạo dependency ngoài dự kiến | Xem bytecode, template và scope |
| Package mới bị gắn nhầm layer | Pattern quá rộng/hẹp | Liệt kê package match thực tế |
| Test báo không có class nào phù hợp | Package sai hoặc module chưa compile | Kiểm tra import, test discovery và empty-should |
| Thư viện ngoài gây nhiều violation | Phạm vi dependency quá rộng | Xem model và giới hạn theo ý định |
| Spring configuration bị coi sai tầng | Composition root thường nối nhiều thành phần | Thiết kế rule/ngoại lệ theo vai trò cấu hình |
| Cycle giữa modules bị báo | Dependency thật hoặc slice grouping sai | Xem từng edge và package capture |
| Rule bỗng pass sau refactor | Vi phạm đã sửa hoặc scope bị mất | So sánh classpath/config và bytecode |

### 17.1. False positive theo nghĩa kiến trúc

Một finding có thể **đúng về bytecode nhưng không đúng với chính sách mà nhóm thực sự muốn**. Ví dụ rule “mọi class dưới `..service..` chỉ được gọi từ controller” vô tình cấm batch job dùng service. Đây không hẳn là lỗi phân tích của ArchUnit; có thể là **rule quá hẹp** hoặc mô hình kiến trúc không bao gồm batch consumers.

Khi kết luận false positive, ghi rõ:

- Rule đã diễn đạt sai điều gì?
- Kiến trúc được chấp nhận thực tế là gì?
- Những package/class nào nên được phép?
- Quy tắc sửa sẽ còn bắt những vi phạm cần ngăn không?

### 17.2. False negative do thiếu mô hình

Một rule pass nhưng vẫn có kết nối runtime không mong muốn nếu module liên kết qua reflection, tên class trong cấu hình, message broker, database schema hoặc service discovery. Đó là **giới hạn quan sát bytecode/đặc tả**, không tự động là lỗi của DSL.

Kiểm tra cấu hình runtime và integration tests khi mục tiêu của kiến trúc còn bao gồm **quan hệ động**.

## 18. Tích hợp vào Maven, Gradle và CI

ArchUnit được thiết kế để dùng như **architecture tests**. Điều này khiến nó phù hợp với pipeline kiểm thử đã có của Java.

### 18.1. Maven

Trong dự án đã cấu hình JUnit Platform và ArchUnit test hợp lệ:

```bash
mvn -B test
```

Để kiểm thử toàn bộ lifecycle đã cấu hình:

```bash
mvn -B clean verify
```

Lệnh `mvn verify` **không tự tạo ArchUnit rules**. Nó chỉ thực thi các plugin/goal theo cấu hình dự án. Cần xác nhận architecture test được Surefire/JUnit Platform tìm thấy và chạy thực tế.

### 18.2. Gradle

Với Gradle đã cấu hình task test sử dụng JUnit Platform:

```bash
./gradlew test
```

Trên Windows có thể dùng `gradlew.bat test`. Lệnh minh họa **không được thực thi trong bài này**; khi áp dụng, xem log và test report của đúng môi trường.

### 18.3. Đặt test ở CI stage nào?

Một thứ tự thông dụng:

```text
Checkout đúng revision
  -> Compile source và generated source cần thiết
  -> Chạy unit tests + ArchUnit tests
  -> Chạy các analyzer bổ sung (nullness, bytecode bug pattern, taint...)
  -> Tổng hợp kết quả và quality gate
  -> Review / merge
```

ArchUnit cần bytecode phù hợp để import. Nếu pipeline bỏ qua test hoặc chọn nhầm module, job vẫn có thể xanh nhưng **không có bằng chứng rule đã được kiểm tra**.

### 18.4. Điều kiện tối thiểu của báo cáo CI

```text
Source revision: <commit SHA>
JDK: <observed JDK>
ArchUnit: <actual artifact version>
Test class: ArchitectureTest
Rule: domain_does_not_depend_on_infrastructure
Imported packages/classes: <observed scope>
Result: PASSED / FAILED / INCOMPLETE
Build command: <actual command>
Evidence: <test report / violation details>
```

Không tự viết “0 architecture violations” nếu bài test chưa được discover, class import rỗng hoặc build bỏ qua tests.

### 18.5. Quality gate và nợ legacy

Với dự án mới, có thể yêu cầu **tất cả ArchUnit rules bắt buộc phải pass**. Với dự án cũ, có thể dùng `FreezingArchRule` để chặn **vi phạm mới**, đồng thời xử lý các trường hợp cũ theo kế hoạch. Nhưng baseline không biến nợ cũ thành code đúng.

Một rule có độ nghiêm trọng kiến trúc khác với một finding bảo mật đã xác nhận; quyết định chặn merge cần dựa trên chính sách nhóm và tác động thực tế, không chỉ một con số đếm.

## 19. ArchUnit bổ trợ những công cụ phân tích Java nào?

| Nhóm công cụ | Câu hỏi chính | Ví dụ | ArchUnit thay thế được không? |
| --- | --- | --- | --- |
| **Compiler** | Mã có hợp lệ theo ngôn ngữ/kiểu Java? | `javac` | Không |
| **Unit test** | Hành vi trên các ca kiểm thử có đúng? | JUnit 5 | Không; ArchUnit chạy bên trong framework test |
| **Bug-pattern analyzer** | Có mẫu code dễ gây NPE, resource leak, lỗi API? | SpotBugs, PMD, Error Prone | Không hoàn toàn; trọng tâm khác |
| **Nullness/type checker** | Giá trị nullable có bị dereference không? | Checker Framework, NullAway | Không |
| **Security/taint analyzer** | Dữ liệu không tin cậy có tới sink nguy hiểm không? | Công cụ SAST/taint | Không |
| **Architecture checker** | Class/package có tuân thủ ranh giới thiết kế không? | ArchUnit | Đây là phạm vi chính |
| **Integration test** | Framework, DB, message bus có kết nối đúng không? | JUnit + Testcontainers/framework test | Không |

Một PR có thể **ArchUnit pass nhưng NPE analyzer fail** hoặc ngược lại. Điều đó không mâu thuẫn: hai công cụ hỏi những **thuộc tính khác nhau**.

### 19.1. Mức bảo đảm của kết quả “pass”

Nếu architecture test pass, kết luận hợp lý là:

> “Trong tập class được import và các dependency quan sát được ở bytecode của revision này, không tìm thấy quan hệ vi phạm các `ArchRule` đã chạy.”

Không nên nói:

> “Toàn bộ kiến trúc hệ thống, tính đúng nghiệp vụ và bảo mật đã được chứng minh.”

Tuyên bố mạnh hay yếu tùy **đặc tả rule**, **phạm vi import**, **độ chính xác của đồ thị phụ thuộc** và **trạng thái hoàn tất**.

## 20. Quy trình thiết kế rule có thể bảo trì

Một quy tắc kiến trúc tồn tại lâu dài cần rõ ràng như một API contract. Quy trình thực hành:

1. **Chọn quyết định kiến trúc quan trọng:** domain độc lập adapter, cấm cycle, chỉ web dùng controller.
2. **Viết câu phát biểu bằng ngôn ngữ tự nhiên:** ai được phụ thuộc ai, ngoại lệ gì.
3. **Vẽ package diagram:** xác định hướng mũi tên thực tế.
4. **Chọn lớp DSL:** `noClasses` cho cấm phụ thuộc, `layeredArchitecture` cho tầng, `slices` cho chu trình.
5. **Xác định phạm vi import:** root package, module, generated/test sources và JAR liên quan.
6. **Tạo một ca vi phạm có chủ đích trong fixture:** rule phải fail.
7. **Tạo ca hợp lệ:** rule phải pass.
8. **Kiểm tra kết quả khi package đổi tên:** không vô tình trượt sang tập rỗng.
9. **Chạy trên source revision cố định:** lưu output và thông tin tool.
10. **Đánh giá nợ cũ:** sửa, freeze hoặc ngoại lệ hẹp có owner.
11. **Đưa vào CI:** đảm bảo test được discover, compile đầy đủ và fail gate khi cần.
12. **Review định kỳ:** sửa rule khi kiến trúc thay đổi có chủ đích, không sửa chỉ để làm cảnh báo biến mất.

### 20.1. Vì sao cần fixture vi phạm?

Nếu một rule phức tạp luôn pass, có thể do:

- Không có class nào thuộc nhóm bị kiểm tra.
- Dependency target không được resolve theo cách mong muốn.
- Pattern không match package.
- Ngoại lệ/suppression quá rộng.
- Test engine không chạy.
- Chính sách kiến trúc được viết quá yếu.

Một test fixture **cố ý vi phạm** cho thấy ít nhất rule có thể phát hiện đúng mẫu vi phạm mục tiêu. Đây là kiểm chứng cấu hình, không phải chứng minh rule bao phủ toàn bộ hệ thống.

## 21. Bài tập thực hành

### Bài 1 — Xác định dependency bị cấm

Dự án có `domain.Order` tham chiếu field kiểu `infrastructure.JpaOrderRepository`. Quy tắc là domain không phụ thuộc infrastructure.

**Yêu cầu:** vi phạm là gì và test ArchUnit nên kiểm tra quan hệ nào?

**Gợi ý đáp án:** bytecode của class trong `..domain..` có dependency tới kiểu trong `..infrastructure..`. Dùng `noClasses().that().resideInAPackage("..domain..").should().dependOnClassesThat().resideInAPackage("..infrastructure..")`. Việc code compile được không làm quy tắc kiến trúc trở nên đúng.

### Bài 2 — Đảo chiều dependency

`OrderService` dùng trực tiếp `SqlOrderStore` trong domain.

**Yêu cầu:** thiết kế lại quan hệ package để domain không phụ thuộc adapter.

**Gợi ý đáp án:** đưa interface `OrderStore` vào domain/application, để service chỉ dùng interface, adapter infrastructure triển khai nó, composition root kết nối. Dependency tĩnh của adapter hướng vào abstraction; cần test runtime/DI riêng.

### Bài 3 — Tại sao một import không đủ làm bằng chứng?

Một source file có `import com.example.shop.infrastructure.SqlClient;` nhưng không sử dụng kiểu đó ở code.

**Yêu cầu:** ArchUnit chắc chắn báo domain → infrastructure không?

**Gợi ý đáp án:** không. `import` chỉ là cú pháp nguồn, có thể không tạo dependency tương ứng trong bytecode nếu không sử dụng. ArchUnit chủ yếu đọc class file đã biên dịch, không đơn giản grep `import`.

### Bài 4 — Test không tìm thấy class

`@AnalyzeClasses(packages = "com.example.shop.web")`, nhưng rule chọn `..domain..`. Dự án có domain thật ở package khác.

**Yêu cầu:** kết luận thế nào nếu test thất bại do empty should?

**Gợi ý đáp án:** scope import sai hoặc không đủ. Mặc định rule có thể fail khi không có class để kiểm tra; phải sửa import thay vì `allowEmptyShould(true)` nhằm làm test xanh.

### Bài 5 — Sự khác nhau giữa layered và onion

Một rule layered cho phép Service phụ thuộc Persistence; một rule onion yêu cầu Application không phụ thuộc adapter persistence.

**Yêu cầu:** có nên bật cả hai với cùng package mapping không?

**Gợi ý đáp án:** không nên nếu đặc tả phụ thuộc mâu thuẫn. Trước tiên chọn mô hình kiến trúc được chấp nhận và thiết kế rule cùng chiều dependency đúng, thay vì coi thất bại là lỗi code trong mọi trường hợp.

### Bài 6 — Kiểm tra cycle

Có quan hệ `order → payment`, `payment → inventory`, `inventory → order`.

**Yêu cầu:** dùng loại rule nào và điều gì được chứng minh nếu rule pass?

**Gợi ý đáp án:** `slices().matching("com.example.shop.(*)..").should().beFreeOfCycles()` nếu package layout phù hợp. Pass chỉ loại trừ cycle được mô hình hóa giữa các slice trong phạm vi import; không nói về dependency runtime qua message bus.

### Bài 7 — Test pass sau khi đổi package

Sau refactor đổi `domain` thành `core`, rule vẫn chọn `..domain..` và không báo lỗi.

**Yêu cầu:** kết luận có đáng tin không?

**Gợi ý đáp án:** cần xem rule có còn chọn class nào không. Với chính sách fail-on-empty mặc định, rule có thể fail; nếu cho empty pass hoặc cấu hình khác, có thể xuất hiện xanh giả. Cập nhật package pattern và xác minh ca vi phạm.

### Bài 8 — `FreezingArchRule`

Một project có 20 vi phạm kiến trúc cũ. Team dùng freeze baseline.

**Yêu cầu:** nếu xuất hiện vi phạm thứ 21 thì test nên làm gì? 20 vi phạm cũ có trở nên hợp lệ không?

**Gợi ý đáp án:** với baseline ổn định, rule đóng băng nên báo vi phạm mới. Vi phạm cũ chỉ được ghi nhận làm nợ đã biết, không tự được chứng minh đúng hoặc an toàn. Phải quản trị store và tránh refreeze không kiểm soát.

### Bài 9 — Mã runtime dùng reflection

Module `domain` đọc tên implementation adapter từ config rồi gọi `Class.forName(name)`.

**Yêu cầu:** ArchUnit pass có chứng minh domain không thể truy cập adapter runtime không?

**Gợi ý đáp án:** không. Lời gọi reflection với tên lớp động có thể không tạo cạnh dependency tĩnh tới adapter cụ thể. Cần thêm policy/config validation, code review và test runtime phù hợp.

### Bài 10 — Quy tắc naming quá rộng

Nhóm bắt mọi class kết thúc bằng `Service` thuộc `..application..`, nhưng có `DomainPricingService` hợp lệ trong `..domain..`.

**Yêu cầu:** nên sửa code hay rule?

**Gợi ý đáp án:** trước tiên xác định ngôn ngữ kiến trúc. Nếu domain service là vai trò hợp lệ, quy tắc naming hiện tại quá rộng; sửa điều kiện hoặc định nghĩa convention rõ hơn. Đừng đổi tên class vô nghĩa chỉ để test pass.

### Bài 11 — CI xanh nhưng không có test architecture

Maven build `verify` thành công, nhưng log cho thấy không có class `ArchitectureTest` được discover.

**Yêu cầu:** có thể kết luận ranh giới tầng đã được xác minh không?

**Gợi ý đáp án:** không. Build xanh không chứng minh `@ArchTest` đã chạy. Cần kiểm tra test engine, Surefire/JUnit Platform, tên test, source set, compile và report.

### Bài 12 — Phân biệt ArchUnit và taint analysis

ArchUnit pass mọi rule domain/service/persistence, nhưng một controller vẫn nối dữ liệu request trực tiếp vào SQL.

**Yêu cầu:** có mâu thuẫn không?

**Gợi ý đáp án:** không. ArchUnit kiểm tra dependency/kiến trúc đã khai báo; không mặc nhiên phân tích khả năng SQL injection. Cần dùng `PreparedStatement`, kiểm tra source-to-sink với tool SAST hoặc test/review bảo mật riêng.

## 22. Checklist trước khi merge architecture rule hoặc refactor

- [ ] Có **quy tắc kiến trúc bằng lời** được nhóm thống nhất.
- [ ] Hướng dependency trong sơ đồ phản ánh **quan hệ kiểu tĩnh**, không nhầm với hướng request.
- [ ] Package patterns đúng với package thực tế.
- [ ] `@AnalyzeClasses` hoặc importer bao phủ module/source set cần kiểm tra.
- [ ] Test không vô tình pass nhờ tập class rỗng.
- [ ] Biết rule kiểm tra **cấm dependency**, **quy ước vị trí**, **layer direction** hay **cycle**.
- [ ] Có ví dụ vi phạm khiến test fail và ví dụ hợp lệ khiến test pass.
- [ ] Class từ bytecode/generator được xem xét nếu chúng ảnh hưởng kiến trúc.
- [ ] Có đánh giá các phụ thuộc động qua reflection, DI, plugin và config nếu liên quan.
- [ ] Không áp dụng đồng thời các mô hình layered/onion mâu thuẫn.
- [ ] Ngoại lệ hoặc freeze baseline có lý do, owner, giới hạn và lịch xem lại.
- [ ] CI thực sự discover và chạy ArchUnit test.
- [ ] Lưu source revision, JDK, ArchUnit version, rule ID/tên rule và violation details.
- [ ] Code refactor vẫn qua unit/integration test nghiệp vụ.
- [ ] Kết luận chỉ nói về **cấu trúc được import và rule đã chạy**, không suy diễn thành bảo đảm bảo mật/toàn hệ thống.

## 23. Tổng kết

1. **ArchUnit biến quyết định kiến trúc Java thành những bài kiểm tra tự động**, bằng cách nhập bytecode và đánh giá quan hệ class/package theo `ArchRule`.
2. `ClassFileImporter` và `JavaClasses` xây mô hình; `ArchRuleDefinition` mô tả điều kiện; JUnit 5 với `@AnalyzeClasses`/`@ArchTest` giúp chạy và tái dùng tập class.
3. Rule `noClasses()...dependOnClassesThat()` hữu ích để ngăn domain phụ thuộc infrastructure. `layeredArchitecture()` kiểm tra hướng phụ thuộc tầng; `onionArchitecture()` diễn đạt lõi độc lập adapter; `slices()` tìm chu trình.
4. **Package patterns và phạm vi import là một phần của kết luận.** Rule đúng nhưng chọn sai class có thể bỏ sót vi phạm; đừng bật empty-should bừa bãi.
5. **Bytecode là mô hình của cấu trúc tĩnh, không phải toàn bộ đồ thị kết nối runtime.** Reflection, dependency injection, plugin và message broker có thể cần bằng chứng bổ sung.
6. **Architecture test pass không chứng minh đúng nghiệp vụ, không NPE hoặc không SQL injection.** ArchUnit bổ trợ chứ không thay thế unit/integration tests và các SAST khác.
7. Với code legacy, `FreezingArchRule` giúp ngăn nợ mới, nhưng baseline không xóa vi phạm cũ. Ngoại lệ phải có lý do và phạm vi hẹp.
8. Trong IDE, Maven/Gradle và CI, cần xác nhận **test được phát hiện và đã chạy trên bytecode đúng phiên bản**, không chỉ thấy build xanh.
9. Một kết quả tốt có thể được kiểm tra lại: **rule nào, class nào, dependency nào, revision nào, với scope và giả định gì?**

Tài liệu tham khảo chính thức để tra cú pháp theo phiên bản đang sử dụng: [ArchUnit User Guide](https://www.archunit.org/userguide/html/000_Index.html) và [ArchUnit trên GitHub](https://github.com/TNG/ArchUnit).

**Kết luận thực hành:** đừng chỉ hỏi “ArchUnit đã pass chưa?”. Hãy hỏi **“Quy tắc kiến trúc nào đã được kiểm tra trên những class file nào, và có phụ thuộc động hoặc module nào nằm ngoài bằng chứng đó?”**. Đó là cách biến các quy ước kiến trúc từ lời nhắc trong code review thành hợp đồng kỹ thuật có thể bảo trì, xác minh và thực thi nhất quán trong CI.
