# Quản lý dependency Java, annotation processor và mã sinh để tránh rò rỉ vào lõi

## 1. Vấn đề: một thư viện build cũng có thể làm sai Dependency Rule

Trong Clean Architecture, domain và use case giữ chính sách nghiệp vụ, còn Spring, JPA, HTTP và công cụ sinh mã là chi tiết ở phía ngoài. Tuy nhiên, chỉ tách package thành `domain`, `application` và `infrastructure` chưa đủ:

```java
// Chống ví dụ: port application bị ràng buộc vào công nghệ lưu trữ.
package example.application;

import org.springframework.data.domain.Page;
import example.adapter.jpa.InvoiceJpaEntity;

public interface InvoiceReader {
    Page<InvoiceJpaEntity> findAll();
}
```

Interface có tên `InvoiceReader` nhưng kiểu trả về buộc application biết Spring Data và JPA entity. Cũng có thể rò rỉ theo cách kín đáo hơn: domain sử dụng annotation của một thư viện sinh code, import một class `*MapperImpl` được sinh ra, hoặc build module lõi tự động đưa ORM vào public API.

**Bài toán của bài học** là quản lý ba thứ đồng thời:

1. **Phụ thuộc mã nguồn:** package/module nào được phép import package/module nào?
2. **Phụ thuộc build:** dependency nằm trên compile classpath, runtime classpath hay annotation processor path?
3. **Mã được sinh:** file được tạo ở module nào, bởi công cụ nào, và có xuất hiện trong chữ ký của domain/use case không?

Bài thuộc chương **Tổ chức mã Java**, module `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE`. Mục tiêu module là áp dụng Clean Architecture để tách chính sách nghiệp vụ khỏi giao diện, cơ sở dữ liệu và framework theo Dependency Rule; người học xây entity, use case, boundary, adapter, composition root và kiểm thử phụ thuộc để dễ thay đổi hệ thống.

**Sau bài này, bạn có thể** tổ chức các Java modules theo chiều phụ thuộc, chọn dependency scope phù hợp, đặt annotation processor vào đúng module, nhận diện sự rò rỉ của generated types và kiểm tra quy tắc bằng unit test, compile test cùng công cụ phân tích dependency.

## 2. Bốn loại phụ thuộc không nên đánh đồng

| Loại | Xảy ra khi nào? | Ví dụ | Rủi ro cần kiểm soát |
| --- | --- | --- | --- |
| **Source dependency** | Java source import hoặc tham chiếu một type | `GetInvoice` import `InvoiceJpaEntity` | Dependency Rule bị đảo chiều |
| **Compile classpath** | `javac` cần library để biên dịch | `implementation(libs.mapstruct)` ở adapter | Thư viện ngoài có thể lọt vào core và public signatures |
| **Annotation processor path** | `javac` chạy processor tại compile-time | `annotationProcessor(libs.mapstruct.processor)` | Processor có thể tạo code sai module, tăng coupling build |
| **Runtime dependency** | Ứng dụng tải class/driver/framework khi chạy | JDBC driver, Spring Boot, MapStruct runtime | Thiếu dependency hoặc đưa runtime không cần thiết vào artifact |

**Annotation processor không phải một dependency nghiệp vụ.** Nó là công cụ chạy trong giai đoạn biên dịch để đọc annotation/type information và có thể sinh Java source, metadata hoặc tài nguyên. Ví dụ:

- **MapStruct** đọc `@Mapper` để tạo implementation ánh xạ kiểu dữ liệu.
- **Lombok** tham gia quy trình biên dịch để giảm boilerplate; cách nó tích hợp với compiler khác với processor chuẩn chỉ sinh file.
- **JPA Metamodel/QueryDSL/Dagger** có thể sinh type hỗ trợ query hoặc dependency injection, tùy công cụ và cấu hình.

Không phải mọi annotation đều cần processor, và không phải annotation nào cũng sinh Java source. `@Entity` của JPA chủ yếu là metadata cho persistence framework; `@Mapper` của MapStruct cần processor để tạo implementation. Khi build thay đổi, phải phân biệt **thư viện chứa annotation** và **công cụ xử lý annotation**.

### 2.1. Mã sinh không mặc định là mã “phía trong”

Một file `InvoiceRowMapperImpl.java` được sinh tự động vẫn là **mã của adapter** nếu nó ánh xạ `InvoiceJpaEntity` thành `Invoice`. Nó không trở thành domain code chỉ vì không ai tự viết nó.

Ngược lại, nếu use case import `InvoiceRowMapperImpl`, `QInvoiceJpaEntity`, protobuf generated message hoặc một builder của framework, phần chính sách đã phụ thuộc vào chi tiết. **Hãy đánh giá mã sinh theo trách nhiệm và type mà nó tham chiếu, không theo việc ai viết file.**

## 3. Thiết kế ranh giới bằng Java modules

Ví dụ ứng dụng đọc hóa đơn:

```text
invoice-domain/
  example.domain.Invoice

invoice-application/
  example.application.InvoiceReader
  example.application.GetInvoiceInputPort
  example.application.GetInvoiceInteractor

invoice-adapter-jpa/
  example.adapter.jpa.InvoiceJpaEntity
  example.adapter.jpa.InvoiceJpaRepository
  example.adapter.jpa.InvoiceRowMapper
  example.adapter.jpa.JpaInvoiceReader
  build/generated/.../InvoiceRowMapperImpl.java

invoice-bootstrap/
  example.bootstrap.InvoiceConfiguration
  Spring Boot entry point
```

Các cạnh phụ thuộc build hợp lệ:

```mermaid
flowchart LR
    DOMAIN["invoice-domain"]
    APP["invoice-application"]
    ADAPTER["invoice-adapter-jpa"]
    BOOT["invoice-bootstrap"]
    APP -->|"được dùng domain"| DOMAIN
    ADAPTER -->|"implements ports"| APP
    ADAPTER -->|"maps domain"| DOMAIN
    BOOT -->|"wiring"| APP
    BOOT -->|"wiring"| ADAPTER
```

Ở đây mũi tên `A → B` nghĩa là **A phụ thuộc B**. Application **không phụ thuộc adapter**. Domain không phụ thuộc bất kỳ module nào trong ba module còn lại.

### 3.1. Trách nhiệm và thư viện từng module

| Module | Chứa | Có thể dùng | Tránh |
| --- | --- | --- | --- |
| `invoice-domain` | Entity, value object, domain policy | JDK, thư viện thuần được chọn kỹ | Spring/JPA annotations, MapStruct mapper, generated persistence type |
| `invoice-application` | Use case, input/output ports, command/result | Domain và JDK | Controller, repository implementation, Spring Data `Page` |
| `invoice-adapter-jpa` | JPA entity, Spring Data repository, mapper | Application/domain, Spring Data, JPA, MapStruct | Đưa ORM entity ra chữ ký port application |
| `invoice-bootstrap` | DI configuration, environment, launcher | Các module cần nối, framework | Quy tắc tính tiền hoặc bất biến nghiệp vụ |

Tách thành nhiều Gradle/Maven modules giúp **compiler bắt sai chiều phụ thuộc sớm hơn**. Một dự án package-only vẫn có thể đúng nếu có kiến trúc test/enforcement, nhưng chỉ dùng tên thư mục không tự ngăn import ngược.

## 4. Ví dụ Java 17: MapStruct thuộc adapter, domain giữ độc lập

Giả định nghiệp vụ: hóa đơn có mã, tổng tiền nguyên theo VNĐ và trạng thái `DRAFT` hoặc `PAID`. Use case đọc hóa đơn, trả kết quả; adapter JPA lấy dữ liệu từ bảng `invoices` và MapStruct sinh mapper.

Mỗi khối code là một **tệp logic riêng**. Ví dụ này tập trung vào ranh giới kiểu Java, chưa triển khai bảo mật, phân trang, transaction ghi hoặc toàn bộ cấu hình chạy production.

### 4.1. Domain: không cần annotation framework

```java
// invoice-domain: example/domain/Invoice.java
package example.domain;

public record Invoice(String id, long totalVnd, Status status) {
    public enum Status { DRAFT, PAID }

    public Invoice {
        if (id == null || id.isBlank() || totalVnd < 0
                || status == null) {
            throw new IllegalArgumentException("Hóa đơn không hợp lệ");
        }
    }
}
```

Không có `@Entity`, `@Getter` hay `@Mapper`. Domain có thể được biên dịch và test chỉ với JDK 17. Dùng `record` giúp giảm boilerplate khi phù hợp với semantics bất biến; không phải mọi entity đều cần là record.

### 4.2. Application: input/output ports, không lộ schema

```java
// invoice-application: example/application/InvoiceReader.java
package example.application;

import example.domain.Invoice;
import java.util.Optional;

@FunctionalInterface
public interface InvoiceReader {
    Optional<Invoice> findById(String id);
}
```

```java
// invoice-application: example/application/GetInvoiceInputPort.java
package example.application;

public interface GetInvoiceInputPort {
    InvoiceDetails execute(String id);
}
```

```java
// invoice-application: example/application/InvoiceDetails.java
package example.application;

public record InvoiceDetails(
        String id, long totalVnd, String statusCode) {}
```

```java
// invoice-application: example/application/GetInvoiceInteractor.java
package example.application;

import example.domain.Invoice;
import java.util.Objects;

public final class GetInvoiceInteractor implements GetInvoiceInputPort {
    private final InvoiceReader invoices;

    public GetInvoiceInteractor(InvoiceReader invoices) {
        this.invoices = Objects.requireNonNull(invoices, "invoices");
    }

    @Override
    public InvoiceDetails execute(String id) {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("Thiếu mã hóa đơn");
        }
        Invoice invoice = invoices.findById(id)
                .orElseThrow(() -> new InvoiceNotFound(id));
        return new InvoiceDetails(
                invoice.id(),
                invoice.totalVnd(),
                invoice.status().name());
    }

    public static final class InvoiceNotFound
            extends RuntimeException {
        public InvoiceNotFound(String id) {
            super("Không tìm thấy hóa đơn: " + id);
        }
    }
}
```

Application chỉ biết `InvoiceReader` do **chính application sở hữu** và domain `Invoice`. Không import `JpaRepository`, `Pageable`, `InvoiceJpaEntity` hay generated mapper. `InvoiceDetails` thuộc use case; web presenter có thể đổi nó sang HTTP JSON riêng.

### 4.3. JPA entity: chi tiết của storage adapter

```java
// invoice-adapter-jpa: example/adapter/jpa/InvoiceJpaEntity.java
package example.adapter.jpa;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "invoices")
public class InvoiceJpaEntity {
    @Id
    private String id;

    @Column(name = "total_vnd", nullable = false)
    private long totalVnd;

    @Column(name = "status_code", nullable = false)
    private String statusCode;

    protected InvoiceJpaEntity() {} // Constructor cho JPA.

    public String getId() {
        return id;
    }

    public long getTotalVnd() {
        return totalVnd;
    }

    public String getStatusCode() {
        return statusCode;
    }
}
```

Entity JPA biết tên bảng/cột và annotation `jakarta.persistence`. Domain không cần thay đổi nếu schema đổi tên `total_vnd`; adapter chịu trách nhiệm mapping. Lựa chọn dùng JPA type riêng có thêm chi phí chuyển đổi, nhưng giúp bảo vệ ranh giới khi domain và storage có lý do thay đổi khác nhau.

### 4.4. Spring Data repository không phải application port

```java
// invoice-adapter-jpa: example/adapter/jpa/InvoiceJpaRepository.java
package example.adapter.jpa;

import org.springframework.data.jpa.repository.JpaRepository;

public interface InvoiceJpaRepository
        extends JpaRepository<InvoiceJpaEntity, String> {}
```

`JpaRepository` có rất nhiều khả năng kỹ thuật mà use case không cần. Chỉ `JpaInvoiceReader` sử dụng nó; không để `GetInvoiceInteractor` phụ thuộc trực tiếp repository này.

### 4.5. MapStruct annotation ở adapter và mã sinh cũng ở adapter

```java
// invoice-adapter-jpa: example/adapter/jpa/InvoiceRowMapper.java
package example.adapter.jpa;

import example.domain.Invoice;
import org.mapstruct.Mapper;
import org.mapstruct.Mapping;
import org.mapstruct.ReportingPolicy;

@Mapper(unmappedTargetPolicy = ReportingPolicy.ERROR)
public interface InvoiceRowMapper {
    @Mapping(source = "statusCode", target = "status")
    Invoice toDomain(InvoiceJpaEntity row);

    default Invoice.Status decode(String statusCode) {
        if (statusCode == null) {
            throw new IllegalStateException("Thiếu trạng thái");
        }
        try {
            return Invoice.Status.valueOf(statusCode);
        } catch (IllegalArgumentException ex) {
            throw new IllegalStateException(
                    "Trạng thái lưu trữ chưa được hỗ trợ", ex);
        }
    }
}
```

Khi processor MapStruct chạy, nó tạo một implementation có thể mang tên `InvoiceRowMapperImpl` **ở output generated sources của module `invoice-adapter-jpa`**. Implementation đó gọi logic mapping tương ứng; ứng dụng sử dụng **interface `InvoiceRowMapper`**, không tự import file được sinh.

`unmappedTargetPolicy = ERROR` làm build báo lỗi nếu một target property chưa được ánh xạ, giúp phát hiện một số thay đổi schema/domain. Nó **không kiểm chứng được toàn bộ ý nghĩa nghiệp vụ**: trường tiền bị sai đơn vị hoặc trạng thái source có nghĩa khác vẫn cần test và review.

Để module bootstrap không cần import MapStruct, adapter có thể cung cấp một factory nhỏ, còn mã sinh vẫn nằm trong adapter:

```java
// invoice-adapter-jpa: example/adapter/jpa/InvoiceRowMappers.java
package example.adapter.jpa;

import org.mapstruct.factory.Mappers;

public final class InvoiceRowMappers {
    private InvoiceRowMappers() {}

    public static InvoiceRowMapper create() {
        return Mappers.getMapper(InvoiceRowMapper.class);
    }
}
```

### 4.6. Adapter hiện thực port của application

```java
// invoice-adapter-jpa: example/adapter/jpa/JpaInvoiceReader.java
package example.adapter.jpa;

import example.application.InvoiceReader;
import example.domain.Invoice;
import java.util.Objects;
import java.util.Optional;

public final class JpaInvoiceReader implements InvoiceReader {
    private final InvoiceJpaRepository repository;
    private final InvoiceRowMapper mapper;

    public JpaInvoiceReader(
            InvoiceJpaRepository repository, InvoiceRowMapper mapper) {
        this.repository = Objects.requireNonNull(repository);
        this.mapper = Objects.requireNonNull(mapper);
    }

    @Override
    public Optional<Invoice> findById(String id) {
        return repository.findById(id).map(mapper::toDomain);
    }
}
```

Chữ ký `InvoiceReader.findById` trả domain model và `Optional` của Java. Dù JPA/MapStruct là dependency của adapter, application vẫn biên dịch mà không cần chúng. **Lỗi database không được đổi thành `Optional.empty()`**; trạng thái “không tìm thấy” và “storage lỗi” là hai tình huống khác nhau.

### 4.7. Composition root được phép ghép cả hai phía

```java
// invoice-bootstrap: example/bootstrap/InvoiceConfiguration.java
package example.bootstrap;

import example.adapter.jpa.InvoiceJpaRepository;
import example.adapter.jpa.InvoiceRowMapper;
import example.adapter.jpa.InvoiceRowMappers;
import example.adapter.jpa.JpaInvoiceReader;
import example.application.GetInvoiceInputPort;
import example.application.GetInvoiceInteractor;
import example.application.InvoiceReader;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.jpa.repository.config.EnableJpaRepositories;
import org.springframework.boot.autoconfigure.domain.EntityScan;
import example.adapter.jpa.InvoiceJpaEntity;

@Configuration
@EnableJpaRepositories(basePackageClasses = InvoiceJpaRepository.class)
@EntityScan(basePackageClasses = InvoiceJpaEntity.class)
public class InvoiceConfiguration {
    @Bean
    public InvoiceRowMapper invoiceRowMapper() {
        return InvoiceRowMappers.create();
    }

    @Bean
    public InvoiceReader invoiceReader(
            InvoiceJpaRepository repository, InvoiceRowMapper mapper) {
        return new JpaInvoiceReader(repository, mapper);
    }

    @Bean
    public GetInvoiceInputPort getInvoice(InvoiceReader reader) {
        return new GetInvoiceInteractor(reader);
    }
}
```

Root biết Spring, repository cụ thể và interface mapper. Factory ở adapter dùng `Mappers.getMapper(...)` để tìm implementation do MapStruct sinh; cấu hình này cần một build đã chạy annotation processing thành công. Vì `mapstruct` là dependency `implementation` của adapter, bootstrap không cần import trực tiếp type MapStruct và không dựa vào transitive compile dependency bị che bởi Gradle Java Library. Trong ứng dụng thật cần thêm `DataSource` và cấu hình Spring Boot thích hợp. **Không tạo `InvoiceRowMapperImpl` bằng `new` trong use case**, cũng không yêu cầu application import class generated.

## 5. Cấu hình Gradle: dependency nằm đúng nơi và đúng scope

Gradle có nhiều cấu hình dependency; chọn sai có thể làm processor xuất hiện như một library runtime hoặc khiến module phía trong nhìn thấy framework không cần thiết.

```text
settings.gradle.kts:
  include(":invoice-domain",
          ":invoice-application",
          ":invoice-adapter-jpa",
          ":invoice-bootstrap")
```

Ví dụ các khai báo sau dùng **Gradle Kotlin DSL**. Alias `libs.*` đại diện cho version catalog của dự án; cần định nghĩa và pin phiên bản thực tế trong catalog/BOM để chạy, nên đây là **mẫu phân tầng**, không phải toàn bộ build script có thể copy chạy độc lập.

```kotlin
// :invoice-domain/build.gradle.kts
plugins { `java-library` }

java {
    toolchain { languageVersion = JavaLanguageVersion.of(17) }
}

// Không cần Spring, JPA, MapStruct hoặc annotation processor.
```

```kotlin
// :invoice-application/build.gradle.kts
plugins { `java-library` }

dependencies {
    // Public port InvoiceReader dùng Invoice trong method signature.
    api(project(":invoice-domain"))
}
```

```kotlin
// :invoice-adapter-jpa/build.gradle.kts
plugins { `java-library` }

dependencies {
    implementation(project(":invoice-application"))
    implementation(project(":invoice-domain"))

    implementation(libs.spring.data.jpa)
    implementation(libs.jakarta.persistence.api)

    // @Mapper và các annotation dùng lúc compile.
    implementation(libs.mapstruct)
    // Processor chạy trên annotation processor path, không phải
    // API mà domain/application phải dùng.
    annotationProcessor(libs.mapstruct.processor)

    testImplementation(libs.junit.jupiter)
    testRuntimeOnly(libs.junit.platform.launcher)
}

tasks.test { useJUnitPlatform() }
```

```kotlin
// :invoice-bootstrap/build.gradle.kts
plugins { `java-library` }

dependencies {
    implementation(project(":invoice-application"))
    implementation(project(":invoice-adapter-jpa"))
    implementation(libs.spring.boot.starter)
    implementation(libs.spring.boot.starter.data.jpa)
}
```

### 5.1. `api`, `implementation`, `compileOnly` và `annotationProcessor`

| Gradle scope | Ý nghĩa thực hành | Ví dụ hợp lý |
| --- | --- | --- |
| `api` | Dependency cần hiện diện cho consumer biên dịch **public API** của module thư viện | Application public port trả `Invoice` của domain |
| `implementation` | Dependency module dùng trong nội bộ; không tự quảng bá như API dependency của Java Library | Adapter dùng Spring Data, MapStruct annotation API |
| `compileOnly` | Có khi biên dịch nhưng không được đưa vào runtime classpath bởi cấu hình này | Annotation chỉ cần compile, nếu công cụ và runtime semantics cho phép |
| `annotationProcessor` | Cung cấp processor cho `javac` khi compile module tương ứng | MapStruct processor ở `invoice-adapter-jpa` |
| `runtimeOnly` | Cần khi chạy nhưng không cần khi biên dịch source | JDBC driver trong runtime composition |
| `testImplementation` | Dependency chỉ phục vụ compile/runtime test | JUnit, AssertJ, fake/test helpers |
| `testAnnotationProcessor` | Processor cần cho test sources nếu test khai báo annotation cần xử lý | Mapper được khai báo riêng dưới `src/test/java` |

**Quy tắc:** dependency cần cho source API đặt nơi API được sở hữu; processor đặt ở module có annotation cần xử lý; runtime driver ở tầng khởi chạy/adapter phù hợp. Không thêm `mapstruct-processor`, `hibernate-jpamodelgen` hay `lombok` vào module lõi chỉ vì build “cho tiện”.

Nếu một annotation library chỉ cần trong compile, `compileOnly` có thể phù hợp; riêng MapStruct ví dụ giữ `mapstruct` ở `implementation` của adapter để tránh giả định quá sớm về runtime use của mapper factory. Processor luôn được khai báo riêng qua `annotationProcessor`. Không dùng `api` cho annotation processor hoặc framework chỉ vì các class của adapter cần chúng.

### 5.2. Maven có cùng nguyên tắc

Trong Maven, `maven-compiler-plugin` có thể khai báo `annotationProcessorPaths` hoặc cơ chế processor path tương ứng phiên bản compiler plugin/JDK. Điều quan trọng không phải cú pháp Gradle hay Maven mà là:

- Compile của `invoice-domain` không tải processor JPA/MapStruct.
- Compile của `invoice-adapter-jpa` có annotation API và processor tương ứng.
- Output được sinh trong vùng source của adapter.
- Artifact của application không công bố kiểu generated/framework qua public contract.

Với build dùng JDK mới, processor discovery và tùy chọn cấu hình có thể thay đổi theo phiên bản công cụ. Hãy **pin toolchain, compiler plugin và processor version**; kiểm tra build sạch trên CI thay vì dựa vào kết quả incremental compile của một máy.

## 6. Quản lý generated sources

Với Gradle Java plugin, source sinh từ annotation processing thường nằm dưới một đường dẫn như:

```text
invoice-adapter-jpa/build/generated/sources/annotationProcessor/java/main/
  example/adapter/jpa/InvoiceRowMapperImpl.java
```

Đường dẫn cụ thể tùy build tool, phiên bản và cấu hình. File này là **output**, không phải nơi chỉnh sửa logic mapping bằng tay.

**Nguyên tắc vận hành:**

1. Commit **source of truth**: interface `InvoiceRowMapper`, JPA entity, quy tắc chuyển đổi và cấu hình processor.
2. Mặc định không commit `build/` hoặc `target/generated-sources/` nếu dự án có thể tái tạo code trong build; nếu quy trình yêu cầu commit generated output, phải có kiểm tra tái sinh và quy tắc review riêng.
3. Không sửa trực tiếp `InvoiceRowMapperImpl.java`: lần compile tiếp theo có thể ghi đè.
4. Không để source phía trong import implementation generated; luôn phụ thuộc abstraction thích hợp.
5. Xem generated code khi debug mapping hoặc performance, nhưng sửa khai báo mapper/adapter gốc.
6. Khi đổi tên property, kiểm tra build sạch để phát hiện mapper không còn biên dịch hoặc mapping sai.

### 6.1. Tại sao không chuyển generated sources vào domain?

Nếu để MapStruct processor chạy trong `invoice-domain` chỉ để tiện mapping từ JPA entity, domain phải biết type JPA hoặc mở build dependency ra phía ngoài. Đây là **đảo chiều phụ thuộc**.

Đặt mapper và processor trong `invoice-adapter-jpa` giải quyết được cả vấn đề source dependency lẫn build dependency: adapter biết domain, application và storage model; domain không cần biết adapter.

### 6.2. Trường hợp Lombok

Lombok có thể giảm code getter/builder, nhưng cũng tạo dependency công cụ tại build và có thể ảnh hưởng IDE, incremental compilation hoặc nâng phiên bản JDK. Một cách cấu hình thường gặp trong **module thật sự cần Lombok**:

```kotlin
dependencies {
    compileOnly(libs.lombok)
    annotationProcessor(libs.lombok)
    testCompileOnly(libs.lombok)
    testAnnotationProcessor(libs.lombok)
}
```

Không có lệnh cấm tuyệt đối Lombok trong domain; tuy nhiên, nếu mục tiêu là lõi Java độc lập và dễ biên dịch, `record`, constructor tường minh hoặc class Java thuần thường giảm độ phụ thuộc công cụ. Nếu chọn Lombok, phải cân nhắc thực sự cần annotation nào, compiler/toolchain nào hỗ trợ và ảnh hưởng public API được sinh.

### 6.3. Generator ở bootstrap hoặc adapter khác

- **MapStruct cho JDBC/JPA DTO mapping:** đặt ở persistence adapter.
- **OpenAPI/protobuf client model:** đặt ở network/API adapter; chuyển thành command/domain value ở boundary.
- **Dagger DI code:** đặt ở composition/bootstrap module khi nó lắp object graph.
- **QueryDSL/JPA metamodel:** đặt trong persistence adapter; không cho use case import `QInvoiceJpaEntity` hoặc `InvoiceJpaEntity_`.

Nguyên tắc là **để generated type ở tầng sở hữu chi tiết của nó**, không kéo type đó vào hợp đồng phía trong chỉ để tái sử dụng.

## 7. Kiểm thử và cưỡng chế chiều phụ thuộc

### 7.1. Unit test use case không cần ORM/processor

```java
// invoice-application: example/application/GetInvoiceInteractorTest.java
package example.application;

import example.domain.Invoice;
import java.util.Optional;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class GetInvoiceInteractorTest {
    @Test
    void readsInvoiceViaApplicationPort() {
        InvoiceReader fake = id -> Optional.of(
                new Invoice("INV-42", 150_000L, Invoice.Status.PAID));
        GetInvoiceInputPort useCase = new GetInvoiceInteractor(fake);

        InvoiceDetails result = useCase.execute("INV-42");

        assertEquals("INV-42", result.id());
        assertEquals(150_000L, result.totalVnd());
        assertEquals("PAID", result.statusCode());
    }
}
```

Test chỉ import domain/application và JUnit. Không cần generated mapper, Spring context hay database để xác nhận logic use case.

### 7.2. Test mapper có processor thật

```java
// invoice-adapter-jpa: example/adapter/jpa/InvoiceRowMapperTest.java
package example.adapter.jpa;

import example.domain.Invoice;
import org.junit.jupiter.api.Test;
import org.mapstruct.factory.Mappers;
import static org.junit.jupiter.api.Assertions.*;

class InvoiceRowMapperTest {
    private final InvoiceRowMapper mapper =
            Mappers.getMapper(InvoiceRowMapper.class);

    @Test
    void mapsStoredStatusAndAmountToDomain() {
        // Test fixture dùng constructor/helper thuộc package test;
        // trong ví dụ, entity có thể thêm factory phục vụ mapping.
        InvoiceJpaEntity row = testRow(
                "INV-42", 150_000L, "PAID");

        Invoice invoice = mapper.toDomain(row);

        assertEquals("INV-42", invoice.id());
        assertEquals(150_000L, invoice.totalVnd());
        assertEquals(Invoice.Status.PAID, invoice.status());
    }

    @Test
    void rejectsUnknownStoredStatus() {
        assertThrows(IllegalStateException.class,
                () -> mapper.toDomain(
                        testRow("INV-43", 1L, "UNSUPPORTED")));
    }

    private InvoiceJpaEntity testRow(
            String id, long totalVnd, String statusCode) {
        return new InvoiceJpaEntity(id, totalVnd, statusCode);
    }
}
```

Để fixture trên biên dịch trực tiếp, bổ sung constructor package-private **trong JPA entity ở module adapter**:

```java
// Thêm vào example.adapter.jpa.InvoiceJpaEntity:
InvoiceJpaEntity(String id, long totalVnd, String statusCode) {
    this.id = id;
    this.totalVnd = totalVnd;
    this.statusCode = statusCode;
}
```

Constructor này chỉ phục vụ việc tạo entity đúng ý nghĩa adapter; không đưa constructor hay `InvoiceJpaEntity` vào domain. Test mapper có thể chạy mà không cần database nếu chỉ kiểm tra chuyển đổi object. Integration test JPA riêng cần test entity mapping/câu query trên database phù hợp production.

### 7.3. ArchUnit kiểm tra phụ thuộc mã nguồn đã biên dịch

Có thể đặt kiến trúc test trong một module test nhìn thấy toàn bộ classes:

```java
// example/architecture/DependencyRulesTest.java — ArchUnit + JUnit 5
package example.architecture;

import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;
import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

@AnalyzeClasses(packages = "example")
class DependencyRulesTest {
    @ArchTest
    static final ArchRule domainIsIndependent =
        noClasses().that().resideInAPackage("..domain..")
            .should().dependOnClassesThat()
            .resideInAnyPackage(
                "..application..", "..adapter..", "..bootstrap..",
                "org.springframework..", "jakarta.persistence..",
                "org.mapstruct..");

    @ArchTest
    static final ArchRule applicationHasNoInfrastructureImports =
        noClasses().that().resideInAPackage("..application..")
            .should().dependOnClassesThat()
            .resideInAnyPackage(
                "..adapter..", "..bootstrap..",
                "org.springframework..", "jakarta.persistence..",
                "org.mapstruct..");
}
```

Test này giúp phát hiện class ở phía trong trực tiếp phụ thuộc framework/adapter. Cần cấu hình classpath test chứa những module cần quét; đồng thời kiểm tra **module build dependencies** chứ không chỉ import. Một dependency runtime bị kéo gián tiếp có thể chưa xuất hiện trong source, còn annotation nằm trên method signature vẫn có thể tạo coupling mà cần review public API.

### 7.4. Kiểm tra dependency và build sạch

Các lệnh ví dụ dưới đây để **người học chạy trong dự án có cấu hình Gradle tương ứng**, không phải lệnh đã chạy trong bài:

```bash
./gradlew :invoice-domain:dependencies --configuration compileClasspath
./gradlew :invoice-application:dependencies --configuration compileClasspath
./gradlew :invoice-adapter-jpa:dependencies --configuration annotationProcessor
./gradlew clean test
```

Kết quả mong đợi: domain không cần Spring/MapStruct/JPA; application chỉ phụ thuộc domain và thư viện được cho phép; processor nằm ở adapter; clean build tạo được `InvoiceRowMapperImpl`; unit tests và architecture tests đạt. Có thể dùng Gradle dependency insight, Maven dependency tree hoặc `jdeps` để điều tra thêm phụ thuộc bytecode.

## 8. Lỗi thường gặp và cách xử lý

| Dấu hiệu | Nguyên nhân có thể | Cách giải quyết |
| --- | --- | --- |
| `ClassNotFoundException: InvoiceRowMapperImpl` | Processor không chạy hoặc generated output không nằm trên classpath | Kiểm tra `annotationProcessor` của adapter, clean compile và output directory |
| `No implementation was created for ... Mapper` | Mapper có type/property không giải quyết được, processor xung đột | Xem compiler diagnostics, cấu hình processor version và mapping source |
| Use case import `QInvoiceJpaEntity` | Generated query type bị lộ qua boundary | Chuyển query vào adapter và trả kiểu do application/domain sở hữu |
| Domain compile chỉ khi có Spring Boot | Core đang dùng annotation/type hoặc transitive dependency của framework | Gỡ framework khỏi public API, tách adapter, sửa build graph |
| Build local được, CI fail | IDE cache/generated files cũ hoặc phiên bản JDK/processor khác | Pin toolchain, clean build CI và khóa dependency versions |
| Hai mapper implementation được đăng ký | Trộn `componentModel="spring"` với factory/bean thủ công | Chọn một phương án wiring rõ ràng, tránh bean trùng |
| Mapping đổi tên field nhưng compile vẫn đạt | Auto-mapping không biểu đạt đủ semantics | Dùng mapping explicit, `unmappedTargetPolicy` và contract tests |

### 8.1. Không sửa source được sinh để chữa lỗi

Nếu `InvoiceRowMapperImpl` sinh sai mapping, hãy sửa `InvoiceRowMapper`, JPA model hoặc quy tắc chuyển đổi. Sửa trực tiếp generated file có thể làm test chạy tạm thời rồi mất sau clean build, khiến môi trường phát triển và CI cho kết quả khác nhau.

### 8.2. Phân biệt generated API thật với generated detail

Đôi khi **hợp đồng liên hệ với hệ thống ngoài** chính là code được sinh từ OpenAPI/protobuf schema. Khi ấy:

- Schema và generated DTO có thể là **public contract tại adapter/network boundary**.
- Application nên nhận command/result hoặc domain snapshot phù hợp.
- Adapter chuyển đổi generated message ↔ application model.
- Nếu use case thật sự cần cập nhật nội dung hợp đồng giao thức, đó là quyết định kiến trúc có chủ đích chứ không phải lý do import mọi generated type vào domain.

Mã sinh có thể hữu ích và chuẩn hóa giao thức; vấn đề là **nó được sở hữu ở đâu và phụ thuộc từ đâu**.

## 9. Quy trình áp dụng vào dự án Java hiện có

1. **Vẽ graph module thực tế.** Liệt kê module/package và những import từ domain/application đến framework/adapter.
2. **Kiểm tra public signatures** của ports: loại `Page`, `JpaEntity`, SDK DTO, generated message nếu chúng chỉ là chi tiết hạ tầng.
3. **Đặt JPA models và mapper trong persistence adapter.** Domain giữ entity/value object không phụ thuộc tool sinh mã.
4. **Chỉnh Gradle/Maven dependencies theo owner.** Processor ở module có annotation; không thêm dependency “cho cả repo” chỉ để build nhanh.
5. **Chuyển phần mã gọi implementation sang composition root.** Root biết adapter và có thể gọi `Mappers.getMapper`; use case chỉ nhận `InvoiceReader`.
6. **Pin toolchain và version.** Xác nhận clean build tạo mã giống nhau trên CI.
7. **Viết test theo ranh giới.** Unit test use case bằng fake port, mapper test với generated implementation, integration test JPA và architecture test.
8. **Thay một chi tiết để kiểm chứng.** Đổi JPA mapping/adapter hoặc công cụ build; domain và use case không phải sửa nếu hợp đồng nghiệp vụ giữ nguyên.

Một số dự án nhỏ chấp nhận dùng chung JPA/domain entity để giảm mapping. Đó là đánh đổi có thể có lý do, nhưng **không đạt mục tiêu lõi độc lập JPA** của ví dụ này. Cần mô tả rõ đánh đổi thay vì gọi mọi code có annotation là Clean Architecture.

## 10. Bài tập thực hành

**Bài tập A — Chọn scope dependency.** Một module adapter có `@Mapper` MapStruct, một Spring Data repository và JUnit test. Hãy phân loại dependencies thành `implementation`, `annotationProcessor` và `testImplementation`. Vì sao domain không cần `mapstruct-processor`?

**Bài tập B — Sửa port bị rò rỉ.** Application có `Page<InvoiceJpaEntity> search(Pageable pageable)`. Hãy định nghĩa `SearchInvoicesQuery` và `InvoiceSlice` hoặc kết quả có cấu trúc của application, rồi chỉ ra adapter chịu trách nhiệm chuyển đổi với Spring Data.

**Bài tập C — Debug generated mapper.** Sau khi đổi `statusCode` thành `stateCode` ở JPA entity, build clean báo mapper không tìm thấy property. Hãy nêu nơi sửa, kiểm tra diagnostics, chạy test và lý do không sửa `InvoiceRowMapperImpl.java`.

**Bài tập D — Chặn phụ thuộc sai chiều.** Viết một quy tắc ArchUnit cấm `example.application` import `example.adapter` và `org.springframework`. Thử thêm import sai vào một use case và giải thích vì sao test phải fail.

**Bài tập E — Thay công nghệ lưu trữ.** Viết `JdbcInvoiceReader implements InvoiceReader` không dùng MapStruct. Hãy xác định module nào thay đổi, nơi wiring lại implementation và test nào chứng minh `GetInvoiceInteractor` vẫn giữ nguyên.

## 11. Ghi nhớ

**Quản lý dependency Java là một phần của bảo vệ Dependency Rule.** Domain và application chỉ biết hợp đồng/kiểu phía trong; JPA, Spring Data, MapStruct, Lombok và generated persistence code thuộc module thực sự sở hữu chi tiết đó. `api`, `implementation`, `compileOnly` và `annotationProcessor` khác nhau về classpath và mục đích, không nên khai báo tùy tiện.

**Generated code không phá kiến trúc nếu được giữ ở đúng biên.** Đặt processor và implementation sinh ra trong adapter/bootstrap thích hợp, không import generated class vào use case, kiểm tra build sạch cùng architecture tests và contract tests. Khi đổi ORM, processor hoặc cấu trúc lưu trữ, mục tiêu là **đổi adapter và composition root mà không kéo thay đổi kỹ thuật vào chính sách nghiệp vụ**.
