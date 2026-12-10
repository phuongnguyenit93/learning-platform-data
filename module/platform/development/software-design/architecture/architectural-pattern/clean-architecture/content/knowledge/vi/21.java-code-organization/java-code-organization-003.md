# Khai báo quan hệ phụ thuộc một chiều trong cấu hình build nhiều module

Trong Clean Architecture, **mã nguồn phía ngoài được phép phụ thuộc vào chính sách phía trong; chính sách phía trong không được phụ thuộc ngược vào chi tiết phía ngoài**. Khi tổ chức dự án Java thành nhiều module Gradle hoặc Maven, nguyên tắc này phải được thể hiện ngay trong **đồ thị phụ thuộc của build**, không chỉ trong sơ đồ kiến trúc hay cách đặt tên package.

Ví dụ một hệ thống đăng ký lớp học có các phần: domain chứa `Enrollment` và quy tắc xác nhận; application chứa use case `ConfirmEnrollment` cùng các output port; adapter chứa REST controller, JPA repository và message consumer; bootstrap chứa Spring Boot configuration để ghép implementation. Quan hệ build phù hợp là:

- `application` phụ thuộc `domain`;
- `adapters` phụ thuộc `application` và `domain`;
- `bootstrap` phụ thuộc `application` và các adapter cụ thể.

Không có dependency từ `domain` sang `application`, từ `application` sang `adapters`, hoặc từ adapter sang `bootstrap`. Nhờ đó, domain không cần biết Spring Boot, JPA, HTTP hay database; application không cần biết adapter nào đang hiện thực output port. **Composition root ở vòng ngoài** được phép biết các implementation cụ thể để ghép chúng vào use case.

Bài thuộc chương **Tổ chức mã Java** của module Clean Architecture. Mục tiêu là khai báo quan hệ phụ thuộc **một chiều, không tạo chu trình** trong cấu hình build nhiều module; đọc và kiểm soát module graph; phân biệt phụ thuộc compile-time với lời gọi runtime; cấu hình Gradle Kotlin DSL và Maven reactor; chọn `api`, `implementation`, `compile`, `runtime` đúng phạm vi; và dùng kiểm thử kiến trúc/build để phát hiện dependency ngược. Các ví dụ phục vụ module Clean Architecture có entity, use case, boundary, adapter, composition root và kiểm thử hướng phụ thuộc.

## 1. Phụ thuộc build là một quyết định kiến trúc

Một dự án Java có thể chia package như sau:

```text
com.example.enrollment.domain
com.example.enrollment.application
com.example.enrollment.adapters.http
com.example.enrollment.adapters.persistence
com.example.enrollment.bootstrap
```

Nhưng nếu tất cả nằm trong một module Gradle và module đó khai báo Spring Boot, Hibernate, database driver cùng mọi thư viện khác, compiler không ngăn class domain import `JpaRepository`. Package giúp tổ chức tên và quyền truy cập, nhưng **không tự tạo ranh giới dependency ở cấp build**.

Khi tách module, ta có thể biểu diễn quy tắc rõ hơn:

- `:domain` là module trong cùng, chỉ phụ thuộc thư viện nền tảng Java được chấp nhận.
- `:application` phụ thuộc `:domain`, vì use case dùng entity, value object và domain policy.
- `:adapters:persistence-jpa` phụ thuộc `:application` để implement output port, và phụ thuộc `:domain` để ánh xạ dữ liệu sang entity.
- `:adapters:web-spring` phụ thuộc `:application` để gọi input port, và có thể phụ thuộc `:domain` khi cần tạo value object ở biên.
- `:bootstrap` phụ thuộc application và các adapter để cấu hình dependency injection.

Build graph là **đồ thị phụ thuộc mã nguồn**, không phải sơ đồ thứ tự thực thi. Nó nói module nào cần module nào để biên dịch hoặc chạy; nó không nói mọi method phải được gọi theo hướng đó ở runtime.

### 1.1. Dependency Rule được thể hiện bằng hướng import

```mermaid
flowchart BT
    D["domain"]
    A["application"]
    P["adapters:persistence-jpa"]
    W["adapters:web-spring"]
    B["bootstrap"]
    A --> D
    P --> A
    P --> D
    W --> A
    W --> D
    B --> A
    B --> P
    B --> W
```

Trong sơ đồ, mũi tên có nghĩa **module ở đầu mũi tên phụ thuộc module ở cuối mũi tên**. Vì vậy `application → domain` là đúng: application import domain. `persistence-jpa → application` là đúng: adapter import port do application sở hữu để implement. `bootstrap → persistence-jpa` là đúng: composition root biết adapter cụ thể.

Có thể vẽ cùng một graph từ dưới lên:

```text
                 bootstrap
                 /       \
                v         v
       adapters:web    adapters:persistence
                \         /
                 v       v
                  application
                       |
                       v
                     domain
```

Cách vẽ này biểu thị **hướng phụ thuộc build**. Một số sơ đồ kiến trúc vẽ mũi tên runtime theo hướng gọi method, nên cần ghi rõ ý nghĩa của mũi tên để tránh hiểu nhầm.

### 1.2. Build graph cần là DAG

Một graph hợp lệ cho các module production thường phải là **đồ thị có hướng không chu trình** (*Directed Acyclic Graph — DAG*). Một module có thể phụ thuộc nhiều module phía trong; nhiều adapter có thể cùng phụ thuộc application; bootstrap có thể phụ thuộc nhiều adapter. Nhưng không được tạo vòng:

```mermaid
flowchart LR
    A["application"] --> D["domain"]
    P["persistence adapter"] --> A
    B["bootstrap"] --> P
    X["domain"] -. "dependency ngược" .-> B
    style X stroke-dasharray: 4 4
```

Nếu `domain` cần `bootstrap` để biên dịch, thì domain đã biết chi tiết triển khai phía ngoài. Nếu `application` cần adapter để gọi use case, thì việc đổi persistence hoặc HTTP sẽ buộc sửa application. Chu trình làm mất khả năng xác định một thứ tự biên dịch độc lập và thường là dấu hiệu **ranh giới module đang đặt sai**.

**Một lưu ý:** đồ thị phụ thuộc có hướng một chiều không có nghĩa chỉ được phép có một đường dẫn. `adapters:web-spring` và `adapters:persistence-jpa` đều có thể phụ thuộc application; điều cần tránh là đường phụ thuộc quay ngược tạo thành chu trình.

## 2. Phân biệt compile-time, runtime và dependency injection

### 2.1. Compile-time dependency

Module cần một module khác để biên dịch source. Ví dụ `ChangeDeliveryAddressHandler` import `Order` và `OrderStore`; module `application` phải có `domain` trên compile classpath.

### 2.2. Runtime dependency

Khi chương trình chạy, object implementation được gọi. Ví dụ use case giữ một tham chiếu `OrderStore`; tại runtime Spring inject `JpaOrderStore`. Đây là quan hệ object và lời gọi, không nhất thiết phản ánh import implementation ở application.

### 2.3. Dependency injection/wiring

Composition root tạo hoặc nhận implementation rồi gắn vào abstraction:

```java
// bootstrap: module ngoài cùng biết cả port lẫn adapter cụ thể
@Bean
OrderStore orderStore(SpringOrderJpaRepository jpa) {
    return new JpaOrderStore(jpa);
}

@Bean
ChangeDeliveryAddress changeDeliveryAddress(OrderStore store) {
    return new ChangeDeliveryAddressHandler(store);
}
```

`bootstrap` có thể import `JpaOrderStore` và `ChangeDeliveryAddressHandler`. Application chỉ nhận `OrderStore`; nó không cần import class adapter. **Wiring hướng ra ngoài không làm đảo Dependency Rule** vì code phía trong vẫn chỉ biết abstraction của mình.

| Khái niệm | Ví dụ | Nơi thường được khai báo |
| --- | --- | --- |
| Compile dependency | application cần domain types | `dependencies` trong build file |
| Runtime object | `JpaOrderStore` được gọi qua `OrderStore` | Composition root/DI container |
| Runtime library | JDBC driver, Spring runtime | `runtimeOnly` hoặc Maven `runtime` |
| Test dependency | ArchUnit/JUnit/Mockito | `testImplementation` hoặc Maven `test` |
| Dependency management | Khóa phiên bản Spring Boot BOM | `dependencyManagement`/version catalog |
| Module aggregation | Root build bao gồm các project con | `settings.gradle` hoặc `<modules>` trong POM |

**Khai báo một module trong danh sách project không tự động tạo dependency compile.** Ngược lại, khai báo dependency compile không tự động tạo bean hoặc cấu hình DI. Hai việc phải được thiết kế riêng.

## 3. Xác định ranh giới module trước khi viết build file

Ví dụ module đăng ký lớp học có thể được tổ chức như sau:

```text
enrollment-platform/
  settings.gradle.kts
  build.gradle.kts

  domain/
    build.gradle.kts
    src/main/java/com/example/enrollment/domain/
      Enrollment.java
      EnrollmentStatus.java
      Offering.java
      EnrollmentPolicy.java

  application/
    build.gradle.kts
    src/main/java/com/example/enrollment/application/
      ConfirmEnrollment.java
      ConfirmEnrollmentCommand.java
      ConfirmEnrollmentResult.java
      EnrollmentRepository.java
      OfferingCapacityPort.java
      EnrollmentOutboxPort.java

  adapters/
    persistence-jpa/
      build.gradle.kts
      src/main/java/com/example/enrollment/adapters/persistence/
        EnrollmentRecord.java
        JpaEnrollmentRepository.java
        JpaEnrollmentAdapter.java
        EnrollmentRecordMapper.java

    web-spring/
      build.gradle.kts
      src/main/java/com/example/enrollment/adapters/web/
        EnrollmentController.java
        EnrollmentRequest.java
        EnrollmentResponse.java

  bootstrap/
    build.gradle.kts
    src/main/java/com/example/enrollment/bootstrap/
      EnrollmentApplication.java
      EnrollmentConfiguration.java
```

Cấu trúc folder chỉ là cách lưu trữ. **Module boundaries thực sự** nằm trong khai báo project dependencies và visibility của API. Các lớp trong `domain` không được import `application`, `adapters` hay `bootstrap` dù tất cả source có thể được mở trong cùng IDE.

### 3.1. Vì sao không tạo một module cho mỗi class?

Module có chi phí: build configuration, versioning, test setup, public API, dependency resolution và bảo trì. Chỉ tách khi có **ranh giới thay đổi/ownership** có ý nghĩa:

- Domain và application cần được bảo vệ khỏi framework.
- Các adapter có thư viện kỹ thuật khác nhau.
- Nhiều nhóm sở hữu những phần độc lập.
- Cần build/test một phần mà không kéo toàn bộ runtime.
- Có thể thay implementation mà không đổi chính sách.
- Build cần từ chối dependency ngược ngay ở compile graph.

Với hệ thống nhỏ, có thể giữ `domain` và `application` trong cùng một module nhưng dùng package và ArchUnit để kiểm soát. Khi nhu cầu rõ hơn, tách thành module độc lập. **Tách module là công cụ thực thi ranh giới, không phải mục tiêu hình thức.**

## 4. Quy tắc thiết kế graph cho Clean Architecture

Một quy tắc thực dụng cho module Java:

1. **Domain không phụ thuộc application.** Entity/value object không cần biết use case nào gọi chúng.
2. **Application phụ thuộc domain.** Use case điều phối các policy và định nghĩa output port cần thiết.
3. **Adapter phụ thuộc application và domain.** Adapter implement port và ánh xạ dữ liệu/giao thức sang kiểu phía trong.
4. **Bootstrap phụ thuộc adapter và application.** Composition root biết implementation cụ thể để cấu hình.
5. **Không có dependency ngược để “tiện gọi”.** Nếu adapter cần một abstraction dùng chung, xem abstraction đó có thuộc application/domain hay cần một contract module trung lập thực sự.
6. **Không dùng module `common` làm chỗ đẩy mọi thứ qua lại.** Chỉ đưa kiểu dùng chung có ngữ nghĩa ổn định vào module chung.
7. **Không để module test trở thành dependency production.** Test module có thể phụ thuộc rộng hơn, production module không phụ thuộc test module.
8. **Mỗi module chỉ export API có chủ đích.** Tránh public toàn bộ package implementation và kéo transitive dependencies ra ngoài.

### Ví dụ sai: domain import application để lấy interface

```java
// domain/Enrollment.java — KHÔNG NÊN
import com.example.enrollment.application.EnrollmentRepository;

public class Enrollment {
    private final EnrollmentRepository repository;
    // Entity không nên giữ repository để tự lưu chính nó.
}
```

Entity domain không cần tự lưu. Use case hoặc domain service phía trong có thể yêu cầu repository thông qua port; adapter ngoài thực hiện. Nếu entity cần gọi repository để thực thi một quy tắc, hãy xem lại aggregate boundary hoặc nơi điều phối hành vi.

### Ví dụ sai: application import adapter để tạo implementation

```java
// application/ConfirmEnrollmentHandler.java — KHÔNG NÊN
import com.example.enrollment.adapters.persistence.JpaEnrollmentAdapter;

public class ConfirmEnrollmentHandler {
    private final JpaEnrollmentAdapter repository =
        new JpaEnrollmentAdapter();
}
```

Cách này buộc application biết JPA adapter và tự tạo implementation. Thay bằng constructor nhận `EnrollmentRepository`; bootstrap sẽ cung cấp `JpaEnrollmentAdapter`.

## 5. Gradle multi-project: khai báo module và graph một chiều

Gradle multi-project build có một root project và các subprojects. `settings.gradle.kts` xác định **project nào thuộc build**; `build.gradle.kts` ở từng module khai báo **module phụ thuộc module nào**.

### 5.1. Khai báo project trong `settings.gradle.kts`

```kotlin
// settings.gradle.kts
rootProject.name = "enrollment-platform"

include(
    ":domain",
    ":application",
    ":adapters:persistence-jpa",
    ":adapters:web-spring",
    ":bootstrap"
)
```

Với cấu trúc thư mục chuẩn, Gradle ánh xạ `:adapters:persistence-jpa` thành folder `adapters/persistence-jpa`. Nếu folder đặt ở vị trí khác, có thể cấu hình `projectDir` rõ ràng:

```kotlin
project(":adapters:persistence-jpa").projectDir =
    file("modules/persistence-jpa")
```

`include(...)` chỉ nói các project là thành viên build. Nó **không** có nghĩa `domain` phụ thuộc `application`, cũng không tự tạo dependency giữa các module.

### 5.2. Cấu hình chung ở root

```kotlin
// build.gradle.kts (root)
plugins {
    id("org.springframework.boot") version "3.4.0" apply false
    id("io.spring.dependency-management") version "1.1.7" apply false
}

allprojects {
    repositories {
        mavenCentral()
    }
}

subprojects {
    tasks.withType<Test>().configureEach {
        useJUnitPlatform()
    }
}
```

Các version ở đây là **ví dụ minh họa**; hãy đồng bộ với JDK, Spring Boot và Gradle wrapper mà dự án thực tế hỗ trợ. `apply false` khai báo plugin để subproject có thể sử dụng mà không tự áp dụng plugin lên root.

Trong dự án lớn, có thể dùng Gradle version catalog (`gradle/libs.versions.toml`) hoặc convention plugins để tập trung phiên bản và cấu hình. Không cần copy toàn bộ version string ở từng module.

### 5.3. Domain module không kéo Spring/JPA vào

```kotlin
// domain/build.gradle.kts
plugins {
    id("java-library")
}

dependencies {
    // Chỉ thêm thư viện domain thực sự cần.
    // Không có spring-boot-starter, spring-data-jpa,
    // hibernate-core hoặc database driver.
}
```

`java-library` cung cấp các configuration như `api` và `implementation`. Domain có thể chỉ cần JDK và test framework. Nếu domain sử dụng một thư viện chuyên biệt (ví dụ thư viện tiền tệ), đó vẫn là một quyết định dependency cần đánh giá; **không phải cứ là thư viện ngoài thì tự động vi phạm Clean Architecture**.

### 5.4. Application phụ thuộc domain

```kotlin
// application/build.gradle.kts
plugins {
    id("java-library")
}

dependencies {
    // Public API của application có các kiểu domain,
    // ví dụ EnrollmentRepository trả Enrollment.
    api(project(":domain"))

    testImplementation("org.junit.jupiter:junit-jupiter:5.11.4")
    testImplementation("org.mockito:mockito-core:5.14.2")
}
```

Dùng `api(project(":domain"))` khi kiểu domain xuất hiện trong **public API** của application mà consumer cần compile. Nếu dependency domain chỉ được dùng trong implementation và không xuất hiện trong public signatures, có thể dùng `implementation(project(":domain"))`. Lựa chọn này ảnh hưởng **transitive compile classpath**, không thay đổi hướng kiến trúc: application vẫn phụ thuộc domain.

### 5.5. Persistence adapter phụ thuộc application/domain và JPA

```kotlin
// adapters/persistence-jpa/build.gradle.kts
plugins {
    id("java-library")
    id("io.spring.dependency-management")
}

dependencyManagement {
    imports {
        mavenBom("org.springframework.boot:spring-boot-dependencies:3.4.0")
    }
}

dependencies {
    implementation(project(":application"))
    implementation(project(":domain"))

    implementation("org.springframework.boot:spring-boot-starter-data-jpa")
    runtimeOnly("org.postgresql:postgresql")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}
```

Adapter có quyền import JPA, Spring Data và driver vì nó là chi tiết phía ngoài. `runtimeOnly` phù hợp với JDBC driver nếu code source không import class driver trực tiếp; nếu adapter dùng API vendor-specific ở compile time, phải khai báo dependency phù hợp ở compile configuration.

### 5.6. Web adapter phụ thuộc application và Spring MVC

```kotlin
// adapters/web-spring/build.gradle.kts
plugins {
    id("java-library")
    id("io.spring.dependency-management")
}

dependencyManagement {
    imports {
        mavenBom("org.springframework.boot:spring-boot-dependencies:3.4.0")
    }
}

dependencies {
    implementation(project(":application"))
    implementation(project(":domain"))

    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-security")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
}
```

Web adapter chuyển HTTP request/principal thành command và chuyển application result thành HTTP response. Nó không cần import JPA adapter; HTTP và persistence là **hai adapter ngang hàng** cùng phụ thuộc phía trong.

Nếu controller không trực tiếp import domain type (vì application API cung cấp DTO riêng), dependency trực tiếp đến domain có thể không cần. Khai báo dependency đúng theo source imports và public contract, không thêm hàng loạt project dependencies “cho chắc”.

### 5.7. Bootstrap là module ngoài cùng, ghép các implementation

```kotlin
// bootstrap/build.gradle.kts
plugins {
    id("java")
    id("org.springframework.boot")
    id("io.spring.dependency-management")
}

dependencyManagement {
    imports {
        mavenBom("org.springframework.boot:spring-boot-dependencies:3.4.0")
    }
}

dependencies {
    implementation(project(":application"))
    implementation(project(":adapters:persistence-jpa"))
    implementation(project(":adapters:web-spring"))

    implementation("org.springframework.boot:spring-boot-starter")
    runtimeOnly("org.postgresql:postgresql")
}
```

Bootstrap có quyền biết cả use case và adapter cụ thể. Nó là nơi cấu hình Spring Boot application, component scanning, security, datasource, transaction manager và bean wiring. Nếu application/domain cần được dùng trong test hoặc công cụ khác, các module đó có thể được tiêu thụ mà không kéo toàn bộ web runtime vào.

### 5.8. Sơ đồ dependency Gradle hoàn chỉnh

```mermaid
flowchart BT
    D["project :domain"]
    A["project :application"]
    P["project :adapters:persistence-jpa"]
    W["project :adapters:web-spring"]
    B["project :bootstrap"]
    A --> D
    P --> A
    P --> D
    W --> A
    W --> D
    B --> A
    B --> P
    B --> W
```

Nếu thêm một dependency `domain -> adapters:persistence-jpa`, Gradle sẽ nhìn thấy vòng với `adapters:persistence-jpa -> domain` và không thể lập thứ tự build hợp lệ. **Đây là một lợi ích thực tế của việc chia module**: một số vi phạm hướng phụ thuộc trở thành lỗi cấu hình/build, không chỉ là cảnh báo review.

## 6. Gradle `api`, `implementation`, `compileOnly` và `runtimeOnly`

Chọn sai configuration có thể làm dependency lan rộng không cần thiết hoặc khiến consumer không compile.

| Configuration | Có trên compile classpath module hiện tại? | Được expose cho consumer? | Trường hợp thường dùng |
| --- | --- | --- | --- |
| `api` | Có | Có, như public API dependency | Public method/field/supertype dùng type của dependency |
| `implementation` | Có | Không như API compile dependency | Chi tiết triển khai nội bộ |
| `compileOnly` | Có | Không, và không đưa vào runtime mặc định | Annotation/API chỉ cần compile, runtime được môi trường cung cấp |
| `runtimeOnly` | Không | Có ở runtime graph theo dependency propagation | JDBC driver/provider cần lúc chạy |
| `testImplementation` | Test compile/test runtime | Không vào production artifact | JUnit, Mockito, ArchUnit |
| `testRuntimeOnly` | Test runtime | Không vào production artifact | Test engine/launcher |

### 6.1. `api` không có nghĩa là “phụ thuộc kiến trúc mạnh hơn”

Ví dụ application public API:

```java
public interface EnrollmentRepository {
    Optional<Enrollment> findById(EnrollmentId id);
}
```

Nếu `Enrollment` và `EnrollmentId` thuộc `:domain`, consumer của `:application` cần thấy domain types khi compile. Gradle `api(project(":domain"))` thể hiện dependency được expose qua public API. Nó **không** có nghĩa domain phụ thuộc application; chiều vẫn là application → domain.

Nếu public API của application chỉ dùng kiểu primitive/DTO thuộc application:

```java
public interface EnrollmentLookup {
    EnrollmentSummary findById(String enrollmentId);
}
```

và `EnrollmentSummary` thuộc application, domain có thể là `implementation(project(":domain"))` nếu không xuất hiện trong public signatures. Không nên chọn `api` chỉ để “cho các module khác thấy mọi thứ”.

### 6.2. Tránh dùng `api` ở mọi module

Nếu adapter khai báo Spring/JPA bằng `api`, các module consumer có thể nhìn thấy thư viện framework qua compile classpath dù không cần. Điều đó mở rộng surface area, làm consumer dễ import nhầm framework và tăng rủi ro coupling.

Ưu tiên `implementation` cho chi tiết nội bộ; chỉ dùng `api` khi type của dependency thực sự xuất hiện trong public contract. **`api`/`implementation` là cách quản lý visibility của compile dependency, không thay thế Dependency Rule.**

### 6.3. `compileOnly` không phải công cụ che giấu dependency sai

Đặt Spring/JPA thành `compileOnly` trong domain không làm domain trở thành độc lập nếu source vẫn import annotation/API đó. Nó chỉ thay đổi classpath lúc runtime. Nếu muốn domain thuần, hãy **xóa dependency và import framework khỏi domain**, không chỉ đổi configuration.

## 7. Maven multi-module: aggregator, parent và dependency declarations

Maven có thể tổ chức cùng graph bằng một root POM dạng aggregator. Cần phân biệt:

- **Aggregator** liệt kê các module con để Maven reactor biết phải build.
- **Parent POM** cung cấp cấu hình/phiên bản được kế thừa.
- **Project dependency** xác định một module cần artifact khác để compile/runtime.
- **`dependencyManagement`** quản lý version/scope mặc định, nhưng không tự thêm dependency vào classpath.

Một POM root có thể vừa làm aggregator vừa làm parent, nhưng hai khái niệm này **không đồng nghĩa**.

### 7.1. Root `pom.xml` làm aggregator và parent

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
         https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>enrollment-platform</artifactId>
    <version>1.0.0-SNAPSHOT</version>
    <packaging>pom</packaging>

    <modules>
        <module>domain</module>
        <module>application</module>
        <module>adapters/persistence-jpa</module>
        <module>adapters/web-spring</module>
        <module>bootstrap</module>
    </modules>

    <properties>
        <java.version>17</java.version>
        <maven.compiler.release>\${java.version}</maven.compiler.release>
        <spring-boot.version>3.4.0</spring-boot.version>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>org.springframework.boot</groupId>
                <artifactId>spring-boot-dependencies</artifactId>
                <version>\${spring-boot.version}</version>
                <type>pom</type>
                <scope>import</scope>
            </dependency>
        </dependencies>
    </dependencyManagement>
</project>
```

Các version chỉ là ví dụ; dự án thực tế phải chọn phiên bản tương thích JDK và plugin. `packaging=pom` cho phép root gom module và cấu hình chung. `dependencyManagement` import BOM Spring Boot để module con có thể khai báo dependency mà không lặp version.

**Không có dòng `<dependency>` từ root tới tất cả module con.** Danh sách `<modules>` chỉ khai báo aggregator; dependency compile phải được khai báo ở POM của module tiêu thụ.

### 7.2. Domain POM tối giản

```xml
<!-- domain/pom.xml -->
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
         https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>com.example</groupId>
        <artifactId>enrollment-platform</artifactId>
        <version>1.0.0-SNAPSHOT</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>domain</artifactId>
    <dependencies>
        <!-- Domain không phụ thuộc Spring/JPA. -->
    </dependencies>
</project>
```

Domain kế thừa compiler configuration và version properties từ parent; **nó không vì thế phụ thuộc runtime vào toàn bộ module sibling**. Parent inheritance không giống dependency.

### 7.3. Application POM phụ thuộc domain

```xml
<!-- application/pom.xml -->
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
         https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>com.example</groupId>
        <artifactId>enrollment-platform</artifactId>
        <version>1.0.0-SNAPSHOT</version>
    </parent>

    <artifactId>application</artifactId>

    <dependencies>
        <dependency>
            <groupId>com.example</groupId>
            <artifactId>domain</artifactId>
            <version>\${project.version}</version>
        </dependency>
    </dependencies>
</project>
```

Maven scope mặc định là `compile`. Application dùng domain types trong source và public API, vì vậy dependency compile là hợp lý. Nếu dependency chỉ cần ở runtime/test, scope phải phản ánh đúng nhu cầu; đừng hạ scope để che một import cần thiết lúc compile.

### 7.4. Persistence adapter POM phụ thuộc application/domain và Spring Data

```xml
<!-- adapters/persistence-jpa/pom.xml -->
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
         https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>com.example</groupId>
        <artifactId>enrollment-platform</artifactId>
        <version>1.0.0-SNAPSHOT</version>
        <relativePath>../../pom.xml</relativePath>
    </parent>

    <artifactId>persistence-jpa</artifactId>

    <dependencies>
        <dependency>
            <groupId>com.example</groupId>
            <artifactId>application</artifactId>
            <version>\${project.version}</version>
        </dependency>
        <dependency>
            <groupId>com.example</groupId>
            <artifactId>domain</artifactId>
            <version>\${project.version}</version>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-data-jpa</artifactId>
        </dependency>
        <dependency>
            <groupId>org.postgresql</groupId>
            <artifactId>postgresql</artifactId>
            <scope>runtime</scope>
        </dependency>
    </dependencies>
</project>
```

Adapter import application port và domain model để implement mapping. JPA/Spring chỉ xuất hiện ở vòng ngoài. PostgreSQL driver ở `runtime` nếu source không cần compile-time API của driver.

### 7.5. Bootstrap POM phụ thuộc các adapter cụ thể

```xml
<!-- bootstrap/pom.xml -->
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
         https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>com.example</groupId>
        <artifactId>enrollment-platform</artifactId>
        <version>1.0.0-SNAPSHOT</version>
    </parent>

    <artifactId>bootstrap</artifactId>

    <dependencies>
        <dependency>
            <groupId>com.example</groupId>
            <artifactId>application</artifactId>
            <version>\${project.version}</version>
        </dependency>
        <dependency>
            <groupId>com.example</groupId>
            <artifactId>persistence-jpa</artifactId>
            <version>\${project.version}</version>
        </dependency>
        <dependency>
            <groupId>com.example</groupId>
            <artifactId>web-spring</artifactId>
            <version>\${project.version}</version>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter</artifactId>
        </dependency>
    </dependencies>
</project>
```

Bootstrap là nơi có quyền phụ thuộc vào adapter cụ thể. Không khai báo ngược `persistence-jpa` phụ thuộc `bootstrap` để lấy Spring configuration hoặc datasource bean.

### 7.6. Maven reactor sắp xếp build theo dependency

Khi chạy ở root:

```bash
mvn verify
```

Maven reactor có thể sắp xếp module theo quan hệ project dependency để build module cần trước module tiêu thụ nó. Nhưng nếu root chỉ liệt kê module mà child POM không khai báo dependency, thứ tự trong `<modules>` **không thay thế** quan hệ compile dependency.

Một số lệnh hữu ích khi làm việc trong reactor:

```bash
# Xem các project/module tham gia build
mvn -pl domain,application,bootstrap validate

# Build bootstrap và các module mà nó cần trong reactor
mvn -pl bootstrap -am verify

# Build một module cùng các module phụ thuộc ngược vào nó
mvn -pl domain -amd verify
```

Cú pháp `-pl`, `-am`, `-amd` giúp chọn project trong reactor. Kết quả còn phụ thuộc cách khai báo artifactId/path và cấu hình Maven; hãy xác nhận bằng build thực tế. **Không dùng `-am` như một cách che dependency thiếu**: module vẫn phải khai báo dependency đúng trong POM.

## 8. Gradle và Maven: so sánh cách diễn đạt cùng một graph

| Khái niệm | Gradle | Maven |
| --- | --- | --- |
| Khai báo module thuộc build | `include(...)` trong settings | `<modules>` trong aggregator POM |
| Dependency module compile | `implementation(project(":domain"))`/`api(...)` | `<dependency>` scope `compile` mặc định |
| Dependency runtime | `runtimeOnly(...)` | `<scope>runtime</scope>` |
| Dependency chỉ test | `testImplementation(...)` | `<scope>test</scope>` |
| Quản lý phiên bản | Version catalog, plugin/BOM, constraints | Parent properties, `dependencyManagement`, BOM |
| Thứ tự build | Task graph dựa project dependencies | Maven reactor sorting |
| Ngăn chu trình | Gradle project task/dependency graph | Maven reactor/project dependency validation |
| Kiểm tra package rule | ArchUnit, custom checks | ArchUnit, Maven test/plugin |
| Module hệ thống Java | JPMS `module-info.java` | Cùng JPMS; build tool đóng vai trò build/module path |

Cả hai công cụ đều có thể biểu diễn graph đúng. **Chọn Gradle hay Maven không quyết định Clean Architecture**; cách module khai báo và sử dụng dependency mới quyết định hướng phụ thuộc.

### 8.1. Không nhầm parent POM với project dependency

Nếu `application` khai báo root POM làm `<parent>`, nó nhận cấu hình chung. Điều đó không có nghĩa `application` có thể import class trong `bootstrap`. Muốn compile một class, phải có dependency phù hợp. Parent cung cấp **cấu hình được kế thừa**, còn dependency tạo **classpath relation**.

Tương tự, Gradle root project không tự trở thành thư viện mà subproject phụ thuộc. Root thường là nơi điều phối build; module con khai báo project dependencies trực tiếp theo graph.

### 8.2. Không dùng `dependencyManagement` thay cho dependency

Trong Maven, mục `dependencyManagement` quản lý version/scope khi một module khai báo dependency. Nó không tự đưa thư viện vào compile classpath. Một POM có BOM Spring Boot nhưng không có `spring-boot-starter-data-jpa` trong `<dependencies>` thì module đó không tự nhiên có JPA API.

Gradle version catalog cũng chỉ cung cấp alias/version; source không được compile chỉ vì alias đã được định nghĩa. Cần thêm dependency vào đúng configuration.

## 9. Tránh chu trình: khi module “cần gọi ngược” thì xử lý thế nào?

Một vòng thường xuất hiện khi thiết kế chưa phân biệt **port** với **implementation**:

```text
application -> domain
adapters    -> application
domain      -> adapters
```

Ví dụ domain cần gọi `EmailSender` để gửi email. Nhóm đặt interface `EmailSender` trong adapter email vì nghĩ “email là hạ tầng”, rồi entity domain import interface đó. Khi đó domain phụ thuộc adapter. Có ba cách suy xét:

1. Nếu gửi email là một **tác dụng phụ do use case điều phối**, đặt output port `NotificationPort` ở application; use case gọi port sau quyết định nghiệp vụ, adapter email implement.
2. Nếu có một abstraction thực sự thuộc **ngôn ngữ domain** (ví dụ policy cần kiểm tra khả năng giao hàng), đặt contract phía trong nơi policy sở hữu nó; adapter ngoài implement.
3. Nếu hai module có contract ổn định dùng chung nhưng không thuộc domain/application cụ thể, có thể tách một **contracts module hẹp**, song phải chứng minh nó không trở thành nơi chứa mọi DTO/tiện ích.

Không giải quyết chu trình bằng cách tạo module `common` rồi chuyển cả entity, repository, DTO, Spring configuration vào đó. **Một module trung gian vẫn cần vị trí kiến trúc rõ ràng và hướng phụ thuộc có chủ đích.**

### 9.1. Trích port về phía trong

Trước:

```java
// domain -> adapters.email (dependency ngược)
import com.example.adapters.email.SmtpEmailSender;

class Enrollment {
    void confirm(SmtpEmailSender email) {
        // Domain gọi dịch vụ SMTP.
    }
}
```

Sau:

```java
// application: contract do phía trong sở hữu
public interface EnrollmentNotificationPort {
    void requestConfirmation(EnrollmentId enrollmentId);
}

// application: use case điều phối
public final class ConfirmEnrollmentHandler {
    private final EnrollmentRepository enrollments;
    private final EnrollmentNotificationPort notifications;
    // ...
}

// adapters: implementation phía ngoài
public final class SmtpEnrollmentNotificationAdapter
        implements EnrollmentNotificationPort {
    // Dùng SMTP provider ở đây.
}
```

Domain chỉ quyết định việc chuyển trạng thái; application điều phối thông báo; adapter biết SMTP. Nếu thông báo phải được gửi đáng tin sau commit, hãy cân nhắc outbox thay vì gọi SMTP trực tiếp trong transaction.

### 9.2. Hai adapter không nên phụ thuộc lẫn nhau chỉ để chia sẻ DTO

Ví dụ web adapter import class `JpaEnrollmentAdapter` để dùng `EnrollmentRecordMapper`. Đó là coupling ngang không cần thiết. Nếu logic chuyển đổi thực sự dùng chung và có ý nghĩa ở phía trong, tạo contract/model trung lập. Nếu chỉ là mapping persistence, giữ nó trong adapter JPA. Nếu chỉ là HTTP response mapping, giữ nó trong web adapter.

**Chia sẻ code không tự động có nghĩa chia sẻ module.** Cần xét ownership, semantics và hướng thay đổi của code được chia sẻ.

### 9.3. Module `common` có thể là dấu hiệu thiết kế chưa rõ

Một module `common` thường dần chứa:
- Entity domain;
- DTO HTTP;
- JPA entity;
- Exception framework;
- Tiện ích ngày/tiền;
- Repository interface;
- Spring configuration.

Khi mọi module phụ thuộc `common`, module đó có thể trở thành **hub coupling** và làm mọi thay đổi lan rộng. Thay vì gom theo tính “dùng chung”, hãy gom theo **trách nhiệm và ổn định**: domain, application contracts, adapter-specific models, hoặc một thư viện kỹ thuật thật sự trung lập.

## 10. Phân chia adapter theo công nghệ và không để bootstrap chảy ngược

Trong dự án lớn, có thể tách adapter:

```text
:adapters:web-spring
:adapters:persistence-jpa
:adapters:messaging-kafka
:adapters:payment-http
:bootstrap
```

Mỗi adapter phụ thuộc vào application/domain và thư viện riêng. Bootstrap phụ thuộc các adapter mà deployment cụ thể cần. Ví dụ một command-line batch deployment có thể có bootstrap khác, chỉ chọn persistence + batch adapter; nó không cần web controller.

```mermaid
flowchart BT
    Domain["domain"]
    App["application"]
    Web["adapters:web-spring"]
    Jpa["adapters:persistence-jpa"]
    Kafka["adapters:messaging-kafka"]
    BootWeb["bootstrap:web-app"]
    BootBatch["bootstrap:batch-app"]
    App --> Domain
    Web --> App
    Web --> Domain
    Jpa --> App
    Jpa --> Domain
    Kafka --> App
    Kafka --> Domain
    BootWeb --> Web
    BootWeb --> Jpa
    BootWeb --> Kafka
    BootWeb --> App
    BootBatch --> Jpa
    BootBatch --> Kafka
    BootBatch --> App
```

Điểm quan trọng là **nhiều composition root có thể chọn adapter khác nhau** mà không sửa application/domain. Ví dụ web deployment dùng Spring MVC, batch deployment dùng scheduler; cả hai có thể gọi cùng `ConfirmEnrollment` qua input port.

### 10.1. Không để adapter import bootstrap để lấy bean

Nếu `JpaEnrollmentAdapter` cần datasource, nhận `DataSource` hoặc `EntityManager` qua constructor/configuration ở vòng ngoài. Không import `EnrollmentApplication` hoặc `BootstrapConfiguration` để lấy bean. Bootstrap là nơi lắp ghép, không phải thư viện dùng chung.

### 10.2. Không đặt logic nghiệp vụ trong plugin build

Gradle plugin, Maven plugin hoặc build script có thể kiểm tra graph, tạo source, đóng gói artifact. Chúng **không nên chứa business policy runtime** của hệ thống. Build configuration có trách nhiệm mô tả module/dependency/tooling, không thay use case.

## 11. Cấu hình dependency không đồng nghĩa với quyền truy cập package

Java module build và Java package visibility là hai lớp kiểm soát khác nhau:

- **Build module** quy định project/artifact nào có mặt trên classpath/module path.
- **Java package access** quy định `public`, `protected`, package-private và `private`.
- **JPMS** (`module-info.java`) cung cấp module system ở runtime/compiler với `requires`, `exports`, `opens`.
- **Architecture tests** có thể kiểm tra quan hệ bytecode giữa package/class.

Nếu một module export toàn bộ implementation packages và tất cả class đều public, consumer có thể phụ thuộc sâu vào chi tiết không nên dùng. Hãy giữ adapter classes package-private khi có thể, chỉ expose factory/configuration hoặc interface cần cho composition root.

### 11.1. JPMS có thể bổ sung ranh giới

Ví dụ domain module:

```java
// domain/src/main/java/module-info.java
module com.example.enrollment.domain {
    exports com.example.enrollment.domain;
    exports com.example.enrollment.domain.value;
}
```

Application module:

```java
// application/src/main/java/module-info.java
module com.example.enrollment.application {
    requires com.example.enrollment.domain;

    exports com.example.enrollment.application;
    exports com.example.enrollment.application.port;
}
```

Tên module và exports phải khớp module path thực tế. JPMS có thể ngăn module khác truy cập package không export, nhưng **không thay thế** việc thiết kế dependency graph đúng. Module application vẫn có thể khai báo `requires` một module sai về kiến trúc; cần review/architecture rule để ngăn.

### 11.2. JPA và reflection cần cân nhắc `opens`

Một số framework/ORM dùng reflection để truy cập entity constructor/field. Nếu dùng JPMS, có thể cần `opens` package persistence entity cho module ORM tương ứng. Cú pháp và tên module phụ thuộc phiên bản/provider; phải xác minh theo stack thực tế. **Không mở domain package rộng cho mọi framework** chỉ để né lỗi reflection nếu domain không cần được ORM truy cập.

JPMS tăng mức kiểm soát nhưng thêm chi phí cấu hình, debugging và tương thích framework. Không phải dự án nào cũng cần bật ngay từ đầu.

## 12. Kiểm thử hướng phụ thuộc: graph đúng hôm nay phải tiếp tục đúng ngày mai

Chỉ nhìn build file không đủ. Một developer có thể thêm dependency vào `application/build.gradle.kts` và import Spring trong class use case mà build vẫn thành công nếu Gradle cho phép. Cần **architecture test** hoặc module boundaries mạnh hơn.

### 12.1. ArchUnit chặn domain/application phụ thuộc framework và adapter

```java
// architecture-tests/src/test/java/.../DependencyRuleTest.java
import com.tngtech.archunit.core.importer.ClassFileImporter;
import org.junit.jupiter.api.Test;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

class DependencyRuleTest {
    @Test
    void coreMustNotDependOnSpringOrInfrastructure() {
        var classes = new ClassFileImporter()
                .importPackages("com.example.enrollment");

        noClasses()
            .that().resideInAnyPackage(
                "..domain..",
                "..application.."
            )
            .should().dependOnClassesThat().resideInAnyPackage(
                "org.springframework..",
                "jakarta.persistence..",
                "org.hibernate..",
                "..adapters..",
                "..bootstrap.."
            )
            .check(classes);
    }
}
```

Có thể đặt test trong `bootstrap` test source hoặc một module `architecture-tests` chỉ phụ thuộc vào các module production cần kiểm tra. **Không để domain/application phụ thuộc ngược vào architecture test module.**

Rule này minh họa package-level enforcement; phải điều chỉnh package pattern và danh sách thư viện theo dự án. Nếu application được phép dùng một thư viện nhỏ cụ thể, tạo ngoại lệ có lý do và phạm vi rõ, không whitelist toàn bộ framework.

### 12.2. Kiểm tra layer access theo package

```java
@Test
void domainMustNotDependOnApplicationOrOuterLayers() {
    var classes = new ClassFileImporter()
            .importPackages("com.example.enrollment");

    noClasses()
        .that().resideInAnyPackage("..domain..")
        .should().dependOnClassesThat().resideInAnyPackage(
            "..application..",
            "..adapters..",
            "..bootstrap.."
        )
        .check(classes);
}
```

Ngoài rule này, có thể kiểm tra adapter implement đúng port, controller chỉ gọi input boundary, và package persistence không bị import từ web adapter. **Architecture test là executable documentation**: người sửa code thấy rõ quan hệ nào được cho phép.

### 12.3. Kiểm tra module dependencies trong CI

Một pipeline có thể chạy:

```bash
# Gradle
./gradlew clean build

# Maven
mvn -B clean verify
```

Build phải bao gồm unit test, architecture test, adapter integration test theo profile phù hợp và packaging. Không cần mọi test đều chạy trong mọi bước nếu thời gian dài; nhưng **architecture test phải là quality gate bắt buộc**, không chỉ là file nằm trong repo mà không được thực thi.

### 12.4. Test dependency direction khác test behavior

| Loại test | Câu hỏi trả lời |
| --- | --- |
| Domain unit test | Entity có giữ invariant không? |
| Use case unit test | Application gọi port đúng không? |
| Adapter integration test | JPA/HTTP/message adapter hiện thực contract đúng không? |
| Architecture test | Module/class có phụ thuộc sai hướng không? |
| Build graph validation | Có dependency cycle hoặc project reference không hợp lệ không? |
| End-to-end test | Các thành phần ghép lại có đạt mục tiêu người dùng không? |

Một build graph không chu trình **không tự chứng minh** mọi dependency đều đúng về ngữ nghĩa. Ví dụ `application -> adapters` có thể vẫn là DAG nếu adapter không phụ thuộc lại application, nhưng nó vẫn vi phạm Dependency Rule. Cần kiểm tra **cả tính acyclic và layer direction**.

## 13. Dependency test scope: test được rộng hơn production

Một module test có thể cần biết nhiều module hơn production code. Ví dụ `architecture-tests` cần đọc bytecode domain, application, adapters và bootstrap; điều đó không có nghĩa domain phải phụ thuộc các module đó.

Trong Gradle:

```kotlin
// architecture-tests/build.gradle.kts
plugins {
    id("java")
}

dependencies {
    testImplementation(project(":domain"))
    testImplementation(project(":application"))
    testImplementation(project(":adapters:persistence-jpa"))
    testImplementation(project(":adapters:web-spring"))
    testImplementation(project(":bootstrap"))

    testImplementation("com.tngtech.archunit:archunit-junit5:1.3.0")
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.4")
}
```

Nếu đây là module test riêng, không thêm dependency từ module production đến `:architecture-tests`. Có thể thay bằng ArchUnit tests trong module bootstrap để giảm số project. Lựa chọn phụ thuộc quy mô build và quyền sở hữu test.

Trong Maven, dependency có scope `test` có thể giúp architecture test module đọc các artifact cần kiểm tra; nó không được đưa vào production runtime dependency của domain/application. **Test graph có thể rộng hơn production graph nhưng không được làm thay đổi production dependency direction.**

## 14. Quản lý version và thư viện chung mà không phá graph

Nhiều module dùng JUnit, Spring, Hibernate hoặc driver có thể cần version thống nhất.

### 14.1. Gradle version catalog

Ví dụ:

```toml
# gradle/libs.versions.toml
[versions]
spring-boot = "3.4.0"
junit = "5.11.4"
archunit = "1.3.0"

[libraries]
spring-boot-data-jpa = {
  module = "org.springframework.boot:spring-boot-starter-data-jpa",
  version.ref = "spring-boot"
}
junit-jupiter = {
  module = "org.junit.jupiter:junit-jupiter",
  version.ref = "junit"
}
archunit-junit5 = {
  module = "com.tngtech.archunit:archunit-junit5",
  version.ref = "archunit"
}
```

Trong module:

```kotlin
dependencies {
    testImplementation(libs.junit.jupiter)
}
```

Catalog quản lý alias/version; mỗi module vẫn phải khai báo dependency đúng configuration. **Một alias không phải là project dependency tự động**.

### 14.2. Maven BOM và dependencyManagement

BOM giúp nhiều module dùng một bộ version tương thích. Module con vẫn phải khai báo dependency trong `<dependencies>`. Tránh tự override version riêng ở một adapter mà không có lý do, vì có thể tạo classpath xung đột và hành vi khác nhau giữa runtime/test.

### 14.3. Không tạo `platform`/`common` module tùy tiện

Một module quản lý version hoặc Java platform có thể hữu ích khi build lớn. Nhưng nó khác với một module `common` chứa code nghiệp vụ. Đừng dùng BOM hoặc platform module làm nơi đặt entity/port chỉ vì mọi module đều nhìn thấy nó.

## 15. Khi cần contract module riêng, đặt nó ở đâu?

Có tình huống hai module độc lập cần một message schema hoặc API contract ổn định. Ví dụ application phát event `EnrollmentConfirmed` và một adapter Kafka serialize event đó. Có thể đặt kiểu contract ở phía trong application nếu nó là kết quả/port của use case. Nếu nhiều bounded context cần chia sẻ schema công khai, có thể có module `enrollment-events-contract` chuyên trách.

Điều cần tránh là để domain phụ thuộc Kafka adapter chỉ để lấy DTO serialization. Một contract module tốt cần:

- Phạm vi hẹp và mục tiêu rõ.
- Không chứa Spring/JPA implementation.
- Có ownership/versioning rõ ràng.
- Không phụ thuộc ngược vào consumer hoặc producer cụ thể.
- Không trở thành `common` tổng hợp mọi loại object.

### Ví dụ graph với event contract

```mermaid
flowchart BT
    Contract["enrollment-events-contract"]
    App["application"]
    Domain["domain"]
    Kafka["adapters:messaging-kafka"]
    Boot["bootstrap"]
    App --> Domain
    App --> Contract
    Kafka --> App
    Kafka --> Contract
    Boot --> Kafka
    Boot --> App
```

Đây chỉ là một lựa chọn khi contract thực sự là **public integration contract**. Nếu event chỉ là output nội bộ của use case, có thể giữ event type trong application và để Kafka adapter serialize nó; không cần thêm module chỉ vì có một record Java.

## 16. Java Platform Module System (JPMS) so với Gradle/Maven modules

Hai khái niệm có liên quan nhưng khác phạm vi:

| Gradle/Maven module | JPMS module |
| --- | --- |
| Đơn vị project/artifact/build | Đơn vị module của Java runtime/compiler |
| Khai báo project dependency trong build file | Khai báo `requires` trong `module-info.java` |
| Có thể tạo nhiều JAR/module | Một JAR có thể là automatic/explicit module tùy cấu hình |
| Quản lý dependency resolution và task graph | Kiểm soát readability, exports và opens |
| Có thể kiểm tra project cycles | Kiểm soát module graph ở compile/runtime |

Một dự án có thể dùng Gradle multi-project mà chưa bật JPMS. Đó vẫn là multi-module build và có thể thực thi Dependency Rule ở mức project. JPMS là một lớp kiểm soát bổ sung khi hệ thống và framework tương thích.

### 16.1. `requires` cũng phải theo một chiều

Nếu dùng JPMS, quan hệ tương ứng có thể là:

```java
// application/module-info.java
module com.example.enrollment.application {
    requires com.example.enrollment.domain;
    exports com.example.enrollment.application;
    exports com.example.enrollment.application.port;
}
```

Không thêm `requires com.example.enrollment.adapters.persistence` vào domain/application. `exports` chỉ công khai package cho module đọc được; nó không tự sửa dependency graph sai hướng.

### 16.2. `requires transitive` dùng thận trọng

Nếu public API của module application dùng domain types, `requires transitive` có thể cần thiết để consumer đọc được module domain qua application. Nhưng hãy đánh giá module descriptor, build module path và API thực tế. Đừng dùng `requires transitive` cho mọi dependency để giải quyết lỗi compile mà không hiểu consumer cần gì.

### 16.3. Framework reflection và `opens`

JPA provider có thể cần reflection vào persistence entity. Với JPMS, có thể cần `opens` package entity cho module ORM. Tên module chính xác tùy phiên bản/provider. Giữ `opens` ở persistence adapter; không mở domain package cho mọi framework nếu không có nhu cầu. Đây là chi tiết triển khai phía ngoài.

## 17. Lỗi cấu hình thường gặp và cách sửa

| Lỗi | Hậu quả | Cách sửa |
| --- | --- | --- |
| `domain` khai báo dependency tới `application` | Đảo Dependency Rule | Chuyển port về phía trong hoặc đổi ownership |
| `application` import `JpaEnrollmentAdapter` | Use case biết persistence implementation | Inject output port; bootstrap ghép adapter |
| `adapters:web` phụ thuộc `adapters:persistence` để dùng mapper | Hai adapter coupling ngang | Tách contract đúng owner hoặc giữ mapper trong adapter sở hữu |
| `bootstrap` phụ thuộc application nhưng không phụ thuộc adapter cần cấu hình | Không compile được wiring implementation | Khai báo project dependency đến adapter cụ thể |
| Chỉ `include()` project nhưng không khai báo dependency | Module không có trên compile classpath consumer | Thêm `project(...)` hoặc Maven `<dependency>` đúng |
| Nhầm parent POM với dependency | Nghĩ rằng kế thừa là có classpath sibling | Khai báo dependency riêng |
| Dùng `api` cho tất cả thư viện | Framework bị expose lan rộng | Dùng `implementation` mặc định, `api` khi public API cần |
| Dùng `compileOnly` để che Spring import trong domain | Runtime có thể thiếu class, coupling vẫn tồn tại | Xóa import/dependency framework khỏi domain |
| Tạo module `common` chứa cả domain và JPA | Hub coupling, khó thay đổi | Chia theo ownership/contract |
| Test module được production module phụ thuộc | Test dependency rò vào production graph | Chỉ test module phụ thuộc production |
| `application` và adapter phụ thuộc lẫn nhau | Build cycle | Đưa port vào application, implementation ở adapter |
| Module graph là DAG nhưng application phụ thuộc adapter | Không có cycle nhưng sai kiến trúc | Thêm layer direction test |
| Dùng `@ComponentScan` rộng làm bean wiring khó thấy | Composition root khó kiểm soát | Cấu hình scan/bean rõ, tách bootstrap |
| Cấu hình version mỗi module khác nhau | Runtime/classpath conflict | BOM/version catalog/dependency management |
| JPMS `exports` toàn bộ package | Public API quá rộng | Chỉ export package cần thiết |
| Chỉ chạy compile, bỏ architecture test | Dependency sai có thể lọt vào | Đưa architecture test thành CI gate |

### 17.1. Khi build báo circular dependency

Đừng vội đổi tên module hoặc chuyển dependency vào `runtimeOnly` để build xanh. Hãy:

1. Đọc thông báo Gradle/Maven để xác định cạnh tạo chu trình.
2. Xác định class/import nào buộc module phía trong cần module phía ngoài.
3. Xác định abstraction đó thuộc policy/application hay integration contract.
4. Chuyển interface/contract về owner phía trong nếu use case cần nó.
5. Đưa implementation vào adapter ngoài.
6. Để bootstrap phụ thuộc cả hai và wiring.
7. Chạy lại compile/test và architecture rules.

**Không loại bỏ dependency khỏi build nếu source vẫn cần class đó**; đó chỉ là giấu lỗi chứ không sửa thiết kế.

## 18. Ví dụ hoàn chỉnh về wiring một chiều

Xét application port:

```java
// application/EnrollmentRepository.java
package com.example.enrollment.application;

import com.example.enrollment.domain.Enrollment;
import java.util.Optional;
import java.util.UUID;

public interface EnrollmentRepository {
    Optional<Enrollment> findById(UUID enrollmentId);
    void save(Enrollment enrollment);
}
```

Use case:

```java
// application/ConfirmEnrollmentHandler.java
package com.example.enrollment.application;

import com.example.enrollment.domain.Enrollment;

public final class ConfirmEnrollmentHandler {
    private final EnrollmentRepository enrollments;

    public ConfirmEnrollmentHandler(EnrollmentRepository enrollments) {
        this.enrollments = enrollments;
    }

    public void handle(String enrollmentId) {
        var id = java.util.UUID.fromString(enrollmentId);
        Enrollment enrollment = enrollments.findById(id)
                .orElseThrow(() -> new IllegalArgumentException("NOT_FOUND"));

        enrollment.confirm();
        enrollments.save(enrollment);
    }
}
```

Adapter:

```java
// adapters/persistence-jpa/JpaEnrollmentAdapter.java
package com.example.enrollment.adapters.persistence;

import com.example.enrollment.application.EnrollmentRepository;
import com.example.enrollment.domain.Enrollment;
import org.springframework.stereotype.Repository;

import java.util.Optional;
import java.util.UUID;

@Repository
public final class JpaEnrollmentAdapter implements EnrollmentRepository {
    private final SpringDataEnrollmentRepository jpa;
    private final EnrollmentMapper mapper;

    public JpaEnrollmentAdapter(
            SpringDataEnrollmentRepository jpa,
            EnrollmentMapper mapper
    ) {
        this.jpa = jpa;
        this.mapper = mapper;
    }

    @Override
    public Optional<Enrollment> findById(UUID id) {
        return jpa.findById(id).map(mapper::toDomain);
    }

    @Override
    public void save(Enrollment enrollment) {
        jpa.save(mapper.toRecord(enrollment));
    }
}
```

Composition root:

```java
// bootstrap/EnrollmentConfiguration.java
package com.example.enrollment.bootstrap;

import com.example.enrollment.application.*;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class EnrollmentConfiguration {
    @Bean
    ConfirmEnrollmentHandler confirmEnrollmentHandler(
            EnrollmentRepository repository
    ) {
        return new ConfirmEnrollmentHandler(repository);
    }
}
```

**Hướng phụ thuộc mã nguồn:**

- `ConfirmEnrollmentHandler` import `EnrollmentRepository` và `Enrollment`.
- `JpaEnrollmentAdapter` import `EnrollmentRepository` và `Enrollment`, đồng thời import Spring Data.
- `Enrollment` không import application hoặc Spring.
- `EnrollmentConfiguration` import application và Spring; implementation được Spring cung cấp qua bean `JpaEnrollmentAdapter`.

`bootstrap` không cần truyền `JpaEnrollmentAdapter` vào use case bằng type cụ thể; nó nhận `EnrollmentRepository` abstraction, Spring tìm bean phù hợp. Nếu có nhiều implementation, cấu hình `@Qualifier` hoặc `@Primary` tại vòng ngoài.

**Lưu ý nghiệp vụ:** ví dụ handler ở trên đã lược transaction và lỗi/concurrency để tập trung dependency graph. Trong ứng dụng thật, `save()` cần contract về commit/version, và nếu nhiều adapter phải cùng thay đổi thì cần UoW hoặc transaction boundary thích hợp. Build graph đúng không tự bảo đảm transaction đúng.

## 19. Quy trình triển khai từng bước

1. **Liệt kê các policy và adapter:** xác định domain, application, web, persistence, messaging, bootstrap.
2. **Xác định owner của port:** interface cần cho use case nằm phía trong; adapter cụ thể nằm phía ngoài.
3. **Vẽ graph theo hướng import:** ghi rõ `A -> B` nghĩa là A phụ thuộc B.
4. **Kiểm tra graph không có chu trình:** mỗi module có thể được build sau dependency của nó.
5. **Tạo project/module build:** `include(...)` hoặc `<modules>` chỉ tạo aggregator membership.
6. **Khai báo dependency production chính xác:** Gradle `api`/`implementation`, Maven `<dependency>` và scope.
7. **Đặt framework ở adapter/bootstrap:** Spring/JPA không được kéo vào domain chỉ vì tiện wiring.
8. **Ghép implementation tại composition root:** bootstrap phụ thuộc adapter cụ thể và application.
9. **Tách test dependencies:** JUnit/Mockito/ArchUnit nằm trong test configuration/scope.
10. **Thêm architecture tests:** cấm domain/application import adapter, bootstrap và framework không được phép.
11. **Chạy build module riêng và build root:** xác minh module có thể compile độc lập theo graph.
12. **Review public API:** tránh expose ORM/web types qua `api` hoặc module exports.
13. **Kiểm tra runtime wiring:** xác minh đúng implementation được inject và không có nhiều bean mơ hồ.
14. **Đưa rule vào CI:** dependency graph và architecture test phải chạy mỗi lần thay đổi.
15. **Refactor theo use case:** không bắt buộc tách toàn bộ dự án cùng lúc; ưu tiên vùng có policy và thay đổi quan trọng.

### Checklist review một pull request

- Có thêm project dependency nào từ `domain`/`application` tới `adapters`/`bootstrap` không?
- Có class phía trong import Spring, JPA, web, database driver hoặc thư viện ngoài không được phép không?
- `api` có thực sự cần thiết vì dependency type xuất hiện trong public signature không?
- `runtimeOnly` có đúng là không cần compile-time API không?
- Maven parent/aggregator/dependencyManagement có bị nhầm lẫn không?
- Adapter có bị phụ thuộc ngang vào adapter khác không?
- Bootstrap có phải nơi duy nhất chọn implementation cụ thể không?
- Architecture tests có chạy trong CI không?
- Build có phát hiện cycle không?
- Test module có vô tình bị thêm vào production dependency graph không?
- JPMS exports/opens có mở quá rộng không?
- Có tài liệu ngắn giải thích lý do cho dependency exception không?

## 20. Bài tập thực hành

**Bài tập A — Vẽ graph:** Một dự án có `domain`, `application`, `persistence-jpa`, `web-spring`, `bootstrap`. Hãy vẽ module graph với quy ước mũi tên từ module phụ thuộc tới module được phụ thuộc. Giải thích vì sao `bootstrap -> persistence-jpa` hợp lệ nhưng `application -> persistence-jpa` không phù hợp Clean Architecture.

**Bài tập B — Sửa chu trình:** Hiện tại `domain -> application`, `application -> persistence`, `persistence -> domain`. Hãy xác định interface nào cần chuyển về phía trong, module nào hiện thực interface và dependency graph mới. Nêu vì sao chỉ chuyển package không đủ nếu build dependency vẫn ngược.

**Bài tập C — Gradle:** Viết `settings.gradle.kts` cho năm project và dependency blocks cho từng module. Dùng `api(project(":domain"))` trong application khi public API trả domain type; giải thích khi nào có thể đổi thành `implementation`.

**Bài tập D — Maven:** Root POM có `<modules>` và `dependencyManagement`. Một module con không compile được vì không tìm thấy `Order`. Hãy kiểm tra sự khác nhau giữa parent inheritance, module aggregation và project dependency, sau đó viết `<dependency>` cần thiết.

**Bài tập E — `api` vs `implementation`:** Adapter JPA dùng Spring Data trong nội bộ nhưng bootstrap chỉ cần `JpaEnrollmentAdapter` để wiring. Thư viện Spring Data nên là `api` hay `implementation`? Nếu public API của adapter trả `Pageable`, điều gì thay đổi và tại sao nên tránh?

**Bài tập F — Nhiều composition root:** Ứng dụng có web bootstrap và batch bootstrap cùng dùng application/domain, nhưng mỗi nơi cần adapter input khác nhau. Hãy vẽ graph và giải thích vì sao không đưa batch scheduler vào application.

**Bài tập G — Architecture test:** Viết ArchUnit rule cấm `domain` và `application` phụ thuộc `org.springframework..`, `jakarta.persistence..` và `..infrastructure..`. Đưa test vào module riêng mà không tạo dependency ngược.

**Bài tập H — `common` module:** Team muốn chuyển `Enrollment`, `EnrollmentJpaEntity`, `EnrollmentControllerRequest` và `EnrollmentRepository` vào `common` để giải quyết cycle. Phân tích vì sao đây chỉ che vấn đề; đề xuất owner phù hợp cho từng loại.

**Bài tập I — JPMS:** Viết `module-info.java` cho domain và application. Nêu khi nào dùng `exports`, `requires transitive` và vì sao JPA có thể cần `opens` ở persistence adapter.

**Bài tập J — CI:** Thiết kế pipeline Gradle/Maven chạy build graph, unit tests, ArchUnit và integration tests. Phân biệt điều gì được kiểm tra ở compile-time, test-time và runtime.

### Câu hỏi tự kiểm tra

1. Vì sao build graph phải phản ánh Dependency Rule thay vì chỉ có folder/package?
2. Mũi tên `application -> domain` có nghĩa gì trong bài?
3. Tại sao `include(":domain")` không khiến application tự động phụ thuộc domain?
4. Vì sao bootstrap có thể phụ thuộc adapter cụ thể mà application không thể?
5. Khi nào Gradle `api` phù hợp hơn `implementation`?
6. `compileOnly` có thể làm domain độc lập Spring nếu source vẫn import Spring không?
7. Maven aggregator, parent POM và dependency khác nhau thế nào?
8. `dependencyManagement` có tự đưa thư viện vào classpath không?
9. Vì sao một DAG vẫn có thể vi phạm Dependency Rule?
10. Khi nào nên tách `common` hoặc contract module, khi nào không?
11. Architecture test và build cycle check kiểm tra hai vấn đề gì khác nhau?
12. JPMS bổ sung gì so với Gradle/Maven multi-project?
13. Vì sao test module được phép phụ thuộc nhiều module nhưng production module không được phụ thuộc ngược test?
14. Một module có thể có nhiều implementation adapter không? Ai chọn chúng?
15. Điều gì cần được giữ nguyên khi chuyển Gradle sang Maven hoặc ngược lại?

## 21. Kết luận

**Khai báo quan hệ phụ thuộc một chiều trong cấu hình build nhiều module** là cách đưa Dependency Rule từ sơ đồ kiến trúc vào cơ chế biên dịch và kiểm tra của dự án Java. Domain là nền tảng; application phụ thuộc domain; adapter phụ thuộc application/domain; bootstrap phụ thuộc application và adapter cụ thể để lắp ghép. Đồ thị production cần **không chu trình**, và hướng import phải đi từ ngoài vào trong.

Gradle thể hiện điều đó bằng `include` cùng `api`/`implementation`/`runtimeOnly`; Maven dùng aggregator, parent, dependency và scope; JPMS có thể bổ sung `requires`/`exports`/`opens`. Những công cụ này có cú pháp khác nhau nhưng cùng phục vụ một quyết định: **phía trong không biết framework và adapter phía ngoài**. `include`, `<modules>`, BOM hay dependency management không tự tạo đúng kiến trúc; phải khai báo project dependency đúng và kiểm tra nó bằng build cùng architecture tests.

Composition root vẫn có quyền biết implementation cụ thể để inject; các adapter vẫn có thể sử dụng Spring Boot, JPA, database driver và broker. Điều quan trọng là những chi tiết đó **không chảy ngược vào entity và use case**. Khi graph một chiều được thực thi, nhóm có thể build/test domain và application độc lập, thay adapter hoặc framework theo nhu cầu, và tái cấu trúc hệ thống mà không buộc chính sách nghiệp vụ thay đổi theo công nghệ lưu trữ hay giao diện.
