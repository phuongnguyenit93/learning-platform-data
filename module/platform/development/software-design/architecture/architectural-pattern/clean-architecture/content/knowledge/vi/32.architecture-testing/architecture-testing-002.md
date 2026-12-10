# Dùng ArchUnit để cấm import từ domain và application sang adapter hoặc framework

Clean Architecture yêu cầu mã nguồn phụ thuộc hướng vào trong: domain giữ quy tắc nghiệp vụ; application điều phối use case và định nghĩa các port; adapter hiện thực port bằng database, web framework hoặc dịch vụ bên ngoài; composition root ghép các implementation. Quy tắc này dễ bị phá vỡ khi developer thêm annotation Spring vào use case, dùng JPA entity trong domain hoặc import một adapter để gọi trực tiếp.

**ArchUnit biến quy tắc phụ thuộc thành kiểm tra tự động trong bộ test.** Build sẽ thất bại khi domain hoặc application tham chiếu adapter/framework bị cấm. Bài này hướng dẫn xác định package, viết rule ArchUnit, đọc violation, chuyển dependency sai chiều về đúng layer và đưa architecture test vào CI.

## 1. Vì sao cần kiểm thử hướng phụ thuộc?

Một package có thể nằm đúng thư mục nhưng vẫn phụ thuộc sai chiều. Ví dụ:

```java
package com.acme.shop.application.checkout;

import org.springframework.stereotype.Service;
import com.acme.shop.adapters.persistence.JpaOrderRepository;

@Service
public class Checkout {
    private final JpaOrderRepository orders;

    public Checkout(JpaOrderRepository orders) {
        this.orders = orders;
    }
}
```

Use case này phụ thuộc trực tiếp Spring và JPA adapter. Nếu đổi framework hoặc database, application bị kéo theo. Unit test cũng khó thay persistence implementation bằng fake qua một port ổn định.

Một ví dụ khác là domain entity mang annotation persistence:

```java
package com.acme.shop.domain.order;

import jakarta.persistence.Entity;
import jakarta.persistence.Id;

@Entity
public class Order {
    @Id
    private String id;
}
```

Domain giờ phụ thuộc Jakarta Persistence. Chi tiết lưu trữ đã đi vào mô hình nghiệp vụ; thay ORM hoặc cách lưu có thể buộc sửa domain.

Architecture test phát hiện các dependency kiểu này trong CI, trước khi chúng lan rộng. Nó không thay thế code review hoặc test nghiệp vụ; nó tự động thực thi một nhóm quy tắc cấu trúc rõ ràng.

## 2. Xác định package và chiều phụ thuộc

ArchUnit kiểm tra class đã biên dịch. Dự án cần quy ước package đủ rõ để xác định layer nào sở hữu class.

Ví dụ package root là `com.acme.shop`:

```text
com.acme.shop
  domain
    order
    customer
    money
  application
    checkout
    customer
    port
      in
      out
  adapters
    web
    persistence
    payment
  bootstrap
    configuration
```

| Layer | Trách nhiệm | Có thể phụ thuộc |
| --- | --- | --- |
| `domain` | Entity, value object, domain service, invariant | Domain và thư viện Java thuần cần thiết |
| `application` | Use case, command/result, input/output port | Application và domain |
| `adapters` | Controller, repository implementation, mapper, provider client | Application, domain và framework |
| `bootstrap` | Wiring, dependency injection, cấu hình runtime | Các layer cần để lắp ứng dụng |

Chiều phụ thuộc mã nguồn mong muốn:

```mermaid
flowchart BT
    D["Domain"]
    A["Application"]
    O["Adapters: web / persistence / external"]
    B["Bootstrap / composition root"]
    A --> D
    O --> A
    O --> D
    B --> O
    B --> A
```

Mũi tên biểu diễn dependency: application biết domain; adapter biết port/model bên trong; bootstrap biết implementation để wiring. Domain không biết application, adapter hay framework. Application không biết adapter, bootstrap hay framework.

Port thường nằm trong application vì use case sở hữu nhu cầu. Adapter hiện thực port đó. Không đặt port vào package adapter rồi yêu cầu application import ngược vào.

## 3. ArchUnit kiểm tra điều gì?

ArchUnit là thư viện kiểm thử kiến trúc Java. Nó đọc bytecode của các class trong package đã chỉ định và xây dựng mô hình dependency để kiểm tra rule.

Điều này rộng hơn việc tìm dòng import trong source:

- Dùng class adapter trong field, constructor, method parameter hoặc return type tạo dependency.
- Kế thừa class framework hoặc implement interface framework tạo dependency.
- Gắn annotation như `@Service`, `@Entity` hoặc `@Transactional` cũng tạo dependency tới kiểu annotation.
- Gọi method của framework/adapter tạo dependency.
- Các tham chiếu kiểu trong generic, exception và annotation cũng được phân tích từ bytecode.

Vì vậy, dù thường nói “cấm import”, rule nên kiểm tra **dependency**, không chỉ văn bản import. Một class có thể phụ thuộc framework mà không có dòng import trực tiếp, ví dụ dùng tên fully qualified.

ArchUnit không chứng minh mọi hành vi runtime hoặc dependency được nạp động qua reflection/string. Nó kiểm tra dependency có thể quan sát trong bytecode được import. Cơ chế động cần test/configuration riêng.

## 4. Cài ArchUnit trong test scope

Chỉ thêm dependency ở test scope; không đưa ArchUnit vào runtime artifact.

Gradle:

```kotlin
dependencies {
    testImplementation("com.tngtech.archunit:archunit-junit5:1.4.1")
}
```

Maven:

```xml
<dependency>
    <groupId>com.tngtech.archunit</groupId>
    <artifactId>archunit-junit5</artifactId>
    <version>1.4.1</version>
    <scope>test</scope>
</dependency>
```

Dùng phiên bản được dự án phê duyệt và tương thích với Java/JUnit hiện tại. Artifact JUnit 5 cung cấp integration để chạy rule qua JUnit Jupiter.

## 5. Viết rule cấm domain phụ thuộc application, adapter và framework

Tạo test class trong source test, ví dụ `src/test/java/com/acme/shop/architecture/CleanArchitectureTest.java`.

```java
package com.acme.shop.architecture;

import com.tngtech.archunit.core.importer.ImportOption;
import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

@AnalyzeClasses(
        packages = "com.acme.shop",
        importOptions = ImportOption.DoNotIncludeTests.class
)
class CleanArchitectureTest {

    private static final String[] OUTER_AND_FRAMEWORK_PACKAGES = {
            "..adapters..",
            "..infrastructure..",
            "..bootstrap..",
            "org.springframework..",
            "org.hibernate..",
            "jakarta.persistence..",
            "javax.persistence..",
            "jakarta.servlet..",
            "javax.servlet..",
            "jakarta.validation..",
            "javax.validation..",
            "com.fasterxml.jackson.."
    };

    @ArchTest
    static final ArchRule domain_must_not_depend_on_application =
            noClasses()
                    .that().resideInAPackage("..domain..")
                    .should().dependOnClassesThat()
                    .resideInAPackage("..application..");

    @ArchTest
    static final ArchRule core_must_not_depend_on_adapters_or_frameworks =
            noClasses()
                    .that().resideInAnyPackage("..domain..", "..application..")
                    .should().dependOnClassesThat().resideInAnyPackage(
                            OUTER_AND_FRAMEWORK_PACKAGES
                    );
}
```

Đọc rule theo từng phần:

1. `@AnalyzeClasses` yêu cầu ArchUnit import các class dưới package root.
2. `DoNotIncludeTests` tránh để test class của dự án làm nhiễu kết quả.
3. `noClasses()` định nghĩa một điều kiện cấm.
4. `that().resideInAPackage("..domain..")` chọn class thuộc domain.
5. `dependOnClassesThat().resideInAnyPackage(...)` chọn các dependency bị cấm.

Pattern `..domain..` khớp package có segment `domain` ở giữa, ví dụ `com.acme.shop.domain.order`. Hãy điều chỉnh pattern theo package thật của dự án; đừng sao chép nguyên mẫu nếu module dùng tên khác.

Rule đầu cấm domain phụ thuộc application vì domain phải độc lập với use case. Rule thứ hai cấm cả domain lẫn application phụ thuộc adapter, infrastructure, bootstrap và namespace framework. Application vẫn được phép phụ thuộc domain và các kiểu application của chính nó.

Danh sách framework phải phản ánh công nghệ dự án. Nếu dùng Quarkus, Micronaut, MyBatis hoặc thư viện web khác, thêm package tương ứng.

## 6. Hiểu dependency hợp lệ trong application

Application được phép dùng domain và các port thuộc chính nó. Ví dụ:

```java
package com.acme.shop.application.checkout;

import com.acme.shop.domain.order.Order;
import com.acme.shop.application.port.out.OrderRepository;

public final class Checkout {
    private final OrderRepository orders;

    public Checkout(OrderRepository orders) {
        this.orders = orders;
    }

    public void execute(Order order) {
        orders.save(order);
    }
}
```

`OrderRepository` là interface do application sở hữu. Adapter persistence hiện thực interface đó. Application không biết đó là JPA, JDBC hay in-memory implementation.

Ví dụ port thuộc application:

```java
package com.acme.shop.application.port.out;

import com.acme.shop.domain.order.Order;

public interface OrderRepository {
    void save(Order order);
}
```

Một adapter có thể triển khai port:

```java
package com.acme.shop.adapters.persistence;

import com.acme.shop.application.port.out.OrderRepository;
import com.acme.shop.domain.order.Order;

public final class JpaOrderRepository implements OrderRepository {
    @Override
    public void save(Order order) {
        // Persistence implementation dùng JPA/ORM.
    }
}
```

Adapter phụ thuộc application/domain là đúng chiều. Điều bị cấm là application import ngược `JpaOrderRepository`.

Nếu application cần transaction boundary, đừng tự động gắn `@Transactional` của Spring vào use case khi mục tiêu là giữ application độc lập framework. Có thể dùng transaction decorator/interceptor ở vòng ngoài hoặc một abstraction thuộc application nếu semantics transaction là một phần contract cần thiết. Quyết định phụ thuộc thiết kế transaction của dự án; architecture rule buộc nhóm làm rõ vị trí của dependency.

## 7. Bảo trì danh sách framework bị cấm

Khi nhiều rule dùng cùng danh sách namespace, khai báo constant để tránh copy-paste. Ví dụ ở phần 5 truyền mảng String vào tham số varargs của `resideInAnyPackage`. Giữ danh sách ở một nơi để rule domain và application không lệch nhau.

Không cấm namespace quá rộng nếu dự án có kiểu trung lập được phép dùng. Ví dụ, cấm toàn bộ `jakarta..` có thể chặn cả API không phải framework mà application chủ động dùng. Ưu tiên package cụ thể và ghi rõ lý do.

| Nhóm | Ví dụ namespace cần xem xét |
| --- | --- |
| Dependency injection/web | `org.springframework..`, `io.micronaut..`, `io.quarkus..` |
| ORM/persistence | `org.hibernate..`, `jakarta.persistence..`, `javax.persistence..` |
| Serialization | `com.fasterxml.jackson..`, `com.google.gson..` |
| Servlet/API | `jakarta.servlet..`, `javax.servlet..` |
| Validation | `jakarta.validation..`, `javax.validation..` |

Chỉ thêm namespace mà ứng dụng thực sự dùng và muốn cấm trong layer lõi.

## 8. Đọc lỗi khi architecture test thất bại

Giả sử developer thêm annotation Spring vào use case:

```java
package com.acme.shop.application.checkout;

import org.springframework.stereotype.Service;

@Service
public class Checkout {
}
```

Architecture test sẽ báo dependency từ `Checkout` trong package application tới `org.springframework.stereotype.Service`. Thông báo vi phạm thường nêu class nguồn, class đích và rule không đạt.

Cách xử lý:

1. Xác định class nguồn thuộc layer nào.
2. Xác định class/annotation/framework đích mà rule bắt được.
3. Hỏi dependency đó có thật sự thuộc policy không.
4. Nếu chỉ là wiring, chuyển annotation/configuration sang adapter hoặc bootstrap.
5. Nếu là contract cần thiết, định nghĩa abstraction trung lập ở layer phù hợp và để adapter hiện thực.
6. Chạy lại architecture test và unit tests liên quan.

Thay vì đặt `@Service` trên use case, composition root có thể tạo bean:

```java
package com.acme.shop.bootstrap;

import com.acme.shop.application.checkout.Checkout;
import com.acme.shop.application.port.out.OrderRepository;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class CheckoutConfiguration {
    @Bean
    Checkout checkout(OrderRepository orders) {
        return new Checkout(orders);
    }
}
```

Configuration này nằm trong bootstrap. Nó biết Spring và application; application không cần biết Spring.

Không sửa rule chỉ để làm test xanh khi dependency sai chiều vẫn còn. Chỉ nới rule nếu có quyết định kiến trúc có chủ đích, được ghi rõ và có phạm vi hẹp.

## 9. Xác nhận rule thực sự bắt dependency bị cấm

Một architecture test tốt cần được kiểm tra chính nó. Có thể tạo một class vi phạm tạm thời trong production source ở branch thử nghiệm, thêm annotation/import bị cấm rồi chạy architecture test để quan sát failure. Sau đó bỏ thay đổi thử nghiệm và xác nhận suite xanh. Không commit class vi phạm.

Đồng thời, xác minh test scan đúng package. Nếu package root sai hoặc import option loại nhầm class production, rule có thể xanh dù không kiểm tra được code cần bảo vệ.

Với dự án nhiều module, kiểm tra classpath của architecture test có chứa output của domain, application và adapters. ArchUnit không thể báo dependency tới class mà nó chưa import được.

## 10. Chạy architecture test trong build

Với Gradle/JUnit 5, architecture test nằm trong source set test thông thường nên chạy cùng:

```bash
./gradlew test
```

Có thể chạy riêng class test khi cần:

```bash
./gradlew test --tests "com.acme.shop.architecture.CleanArchitectureTest"
```

Với Maven Surefire:

```bash
mvn -Dtest=CleanArchitectureTest test
```

Đưa architecture tests vào CI như các test khác. Khi rule thất bại, build không được merge cho tới khi dependency được sửa hoặc ngoại lệ kiến trúc được xem xét có chủ đích.

Với multi-module build, đặt rule ở module architecture-test hoặc module gốc có thể import bytecode của các module cần kiểm tra. Đảm bảo classpath chứa đủ output của domain, application và adapters; nếu không, ArchUnit không thể kiểm tra dependency tới class chưa được import.

## 11. Mở rộng rule để bảo vệ cấu trúc

Sau khi cấm dependency đi ra ngoài, có thể thêm rule nhỏ để ngăn lỗi cấu trúc liên quan.

### 11.1. Tránh dependency cycle trong layer

Một package có thể không phụ thuộc framework nhưng vẫn có vòng phụ thuộc khó bảo trì. ArchUnit hỗ trợ kiểm tra cycle giữa package:

```java
import static com.tngtech.archunit.library.dependencies.SlicesRuleDefinition.slices;

@ArchTest
static final ArchRule domain_packages_should_be_free_of_cycles =
        slices()
                .matching("com.acme.shop.domain.(*)..")
                .should().beFreeOfCycles();
```

Đặt rule này trong class architecture test và thêm import tương ứng. Pattern cần khớp package domain thực tế. Nếu domain được chia thành bounded context, có thể kiểm tra cycle trong từng context hoặc giữa các slice theo quy ước. Đừng áp dụng rule cycle quá rộng nếu cấu trúc package chưa có ranh giới ổn định.

### 11.2. Đặt tên rule theo ý nghĩa

Tên rule nên nói rõ policy, ví dụ:

- `domain_must_not_depend_on_frameworks`
- `application_must_not_depend_on_adapters`
- `domain_packages_should_be_free_of_cycles`

Một rule có tên tốt giúp thông báo CI dễ hiểu và làm rõ lý do kiến trúc của nó.

## 12. Những giới hạn cần hiểu

ArchUnit là công cụ kiểm tra bytecode, không phải bằng chứng tuyệt đối rằng kiến trúc không thể bị phá vỡ.

- **Reflection/dynamic loading:** tên class được ghép bằng string có thể không tạo dependency tĩnh để rule phát hiện.
- **Generated code:** cần quyết định có import và kiểm tra code sinh tự động hay loại trừ theo import option.
- **Package pattern:** pattern quá rộng/hẹp có thể bắt nhầm hoặc bỏ sót class.
- **External libraries:** chỉ cấm framework namespace mà nhóm đã liệt kê; dependency mới có thể cần bổ sung.
- **Module boundary:** nếu package không thể hiện layer hoặc classpath thiếu module, rule có thể không phản ánh đúng kiến trúc.
- **Runtime wiring:** ArchUnit không xác minh Spring bean nào được inject ở runtime; cần context/integration test cho wiring.

Không dùng architecture test để thay thế test nghiệp vụ, kiểm thử transaction hoặc kiểm tra cấu hình runtime. Nó tập trung vào cấu trúc phụ thuộc có thể suy ra từ bytecode.

## 13. Quy trình thêm một architecture rule

1. Ghi rõ layer nguồn và dependency đích bị cấm.
2. Xác nhận package convention phản ánh đúng layer.
3. Chọn `noClasses()` và `dependOnClassesThat()` để kiểm tra dependency.
4. Liệt kê namespace adapter/framework cụ thể.
5. Import production classes từ đúng package root và loại test classes nếu cần.
6. Chạy rule trên code hiện tại, đọc toàn bộ violation.
7. Sửa dependency sai chiều tại source; đưa wiring về bootstrap hoặc tạo port phù hợp.
8. Kiểm tra rule bắt được một dependency vi phạm trong thử nghiệm có kiểm soát.
9. Đưa architecture test vào CI.
10. Review danh sách package bị cấm khi thêm framework hoặc module mới.

## 14. Bài tập thực hành

**Bài tập A — Viết rule domain:** Tạo rule cấm package `domain` phụ thuộc `application`, `adapters`, Spring, Hibernate và Jakarta Persistence. Giải thích vì sao domain không được phụ thuộc application.

**Bài tập B — Viết rule application:** Tạo rule cấm application phụ thuộc `adapters`, `bootstrap` và namespace framework. Cho phép application phụ thuộc domain và các port do chính application sở hữu.

**Bài tập C — Bắt annotation:** Thêm `@Entity` hoặc `@Service` vào class domain/application trong một thay đổi thử nghiệm. Chạy ArchUnit và xác định dependency nào bị báo.

**Bài tập D — Chuyển wiring:** Refactor use case đang có `@Service` và inject `JpaOrderRepository` để use case phụ thuộc `OrderRepository` port. Chuyển cấu hình Spring sang bootstrap.

**Bài tập E — Package scan:** Cố tình đổi `@AnalyzeClasses(packages = ...)` sang package sai. Quan sát vì sao rule không còn bảo vệ đúng code; khôi phục root chính xác.

**Bài tập F — Cycle:** Thêm dependency vòng giữa hai package domain trong branch thử nghiệm và viết rule `slices().should().beFreeOfCycles()` để phát hiện.

### Câu hỏi tự kiểm tra

1. Vì sao kiểm tra dependency bằng ArchUnit mạnh hơn tìm dòng import?
2. Domain được phép phụ thuộc application không? Vì sao?
3. Application được phép phụ thuộc domain nhưng không được phụ thuộc adapter vì sao?
4. Annotation Spring trên use case có thể vi phạm Dependency Rule thế nào?
5. `@AnalyzeClasses` và `DoNotIncludeTests` có vai trò gì?
6. `dependOnClassesThat()` kiểm tra những dạng tham chiếu nào?
7. Vì sao danh sách framework package phải được cập nhật khi thêm công nghệ?
8. Port nên thuộc layer nào và adapter hiện thực port ra sao?
9. Khi nào nên chuyển cấu hình dependency injection sang bootstrap?
10. ArchUnit không thể phát hiện tốt loại dependency động nào?
11. Vì sao package scan sai có thể làm architecture test xanh giả?
12. Khi rule thất bại, nên sửa source hay nới rule trong trường hợp nào?
13. Làm sao đưa architecture test vào CI để ngăn dependency sai chiều?
14. Khi nào cần thêm rule kiểm tra cycle giữa package?
15. Vì sao architecture test không thay thế integration test?

## 15. Kết luận

**Dùng ArchUnit để cấm import từ domain và application sang adapter hoặc framework** biến Dependency Rule thành một kiểm tra tự động. Rule chọn class domain/application, kiểm tra dependency bytecode tới package adapter/infrastructure/bootstrap và namespace framework, rồi làm build thất bại khi có tham chiếu sai chiều.

Giữ port trong application, để adapter hiện thực port và để composition root ghép implementation. Khi package convention rõ, rule scan đúng class và violation được xử lý ở source, architecture test giúp ngăn framework hoặc persistence detail rò vào policy. ArchUnit bảo vệ cấu trúc tĩnh; unit, integration và context tests vẫn cần thiết để kiểm tra hành vi và wiring lúc chạy.
