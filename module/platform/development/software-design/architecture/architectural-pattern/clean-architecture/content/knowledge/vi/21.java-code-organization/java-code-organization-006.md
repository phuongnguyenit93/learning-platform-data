# Tách thư viện dùng chung và tránh biến shared module thành nơi chứa mọi thứ

## 1. Bài toán: `shared` càng lớn, các tính năng càng khó thay đổi

Một nền tảng học tập được chia thành hai miền nghiệp vụ: **Catalog** quản lý khóa học và giá niêm yết; **Enrollment** quản lý đăng ký của người học. Ban đầu nhóm tạo module Java `shared` để tránh lặp code. Sau vài tháng, nó chứa:

~~~text
shared/
  dto/CourseDto.java
  entity/StudentEntity.java
  repository/BaseRepository.java
  service/EnrollmentServiceHelper.java
  config/SpringSecurityConfig.java
  money/Money.java
  util/DateUtils.java
  util/JsonUtils.java
  client/PaymentSdkClient.java
~~~

Giờ sửa schema khóa học khiến cả Catalog lẫn Enrollment phải build lại; module domain phụ thuộc Spring/JPA; `shared` import ngược các feature để dùng helper. Một module có tên “dùng chung” đã trở thành **điểm gom phụ thuộc**, chứ không còn là một ranh giới rõ.

**Bài này giải quyết một quyết định tổ chức mã Java:** *khi nào nên tách thư viện dùng chung, nên chia theo nghiệp vụ ra sao và làm thế nào giữ cho shared module nhỏ, ổn định, không bị biến thành nơi đặt mọi class khó phân loại?*

Đây là một phần của **Clean Architecture**: các quy tắc kinh doanh được bảo vệ khỏi UI, database và framework theo **Dependency Rule**. Việc tạo JAR, package hay Gradle module chỉ có ích nếu chiều phụ thuộc mã nguồn tiếp tục hướng về chính sách ổn định.

Sau bài, bạn sẽ có thể:

- Phân biệt `shared kernel`, hợp đồng tích hợp, thư viện kỹ thuật và code riêng của feature.
- Thiết kế dependency graph Java/Gradle không tạo vòng.
- Dùng `java-library` với `api` và `implementation` có chủ đích.
- Viết value object dùng chung nhưng giữ business policy trong bounded context.
- Tránh “shared DTO”, “shared entity”, “generic repository” và service locator.
- Kiểm chứng mô-đun bằng JUnit, ArchUnit và integration/contract tests.
- Refactor một shared module phình to theo từng bước an toàn.

## 2. Package, Gradle module, JAR và bounded context không đồng nghĩa

| Khái niệm | Đơn vị | Nó bảo đảm điều gì? |
| --- | --- | --- |
| **Java package** | Namespace của class | Tổ chức tên/visibility; không tự ngăn import ngược |
| **Gradle/Maven module** | Đơn vị build/dependency | Có thể quản lý dependencies, test, artifact riêng |
| **JAR library** | Artifact nhị phân | Cho module khác sử dụng API đã công bố |
| **JPMS module** | `module-info.java` | Khả năng `requires`/`exports` ở cấp Java module khi sử dụng JPMS |
| **Bounded context** | Ranh giới ý nghĩa nghiệp vụ | Quyết định một khái niệm có cùng ý nghĩa hay không |
| **Clean Architecture layer** | Ranh giới chính sách/cơ chế | Quy định dependency phải hướng vào trong |

Một Gradle module tên `shared` **không tự** trở thành shared kernel đúng nghĩa. Tương tự, đặt `application` và `adapter` trong cùng một JAR không nhất thiết sai nếu package dependencies được kiểm soát.

Cách tổ chức tốt có hai trục: **chiều dọc theo nghiệp vụ** (Catalog, Enrollment) và **chiều hướng phụ thuộc** (domain → không phụ thuộc framework; adapter → application port). Không dùng phân chia vật lý để che quyết định kiến trúc chưa rõ.

## 3. Ba loại mã “dùng chung” phải phân biệt

**Loại A — Shared kernel nghiệp vụ rất nhỏ.** Các bounded context **thật sự đồng thuận** về cùng một khái niệm, cùng invariant và cách tiến hóa. Ví dụ một value object `Money` được Catalog và Billing thống nhất về số tiền/đơn vị tiền tệ, không chứa chính sách giá, hoàn tiền hay khuyến mãi.

**Loại B — Contract giữa các feature/hệ thống.** Ví dụ Catalog công bố `CoursePublishedV1` hay một query interface để Enrollment sử dụng. Đây là **hợp đồng có chủ sở hữu và version**, không phải nơi đưa tất cả domain entities của Catalog cho Enrollment.

**Loại C — Thư viện hạ tầng/kỹ thuật.** Ví dụ `HttpClientFactory`, JSON serializer, logging adapter hay SDK wrapper. Nó có thể được nhiều adapter dùng nhưng **không thuộc domain** chỉ vì nhiều nơi import.

| Ví dụ | Nên đặt đâu? | Lý do |
| --- | --- | --- |
| `Money` có semantics đồng nhất đã thỏa thuận | `shared-primitives` hoặc shared kernel nhỏ | Pure value object, ít phụ thuộc |
| `Catalog.Course` | `catalog-domain` | Aggregate và lifecycle riêng của Catalog |
| `Enrollment` | `enrollment-domain` | Invariant riêng của đăng ký |
| `CoursePublishedV1` | `catalog-contracts` do Catalog sở hữu | API integration, tiến hóa có version |
| `JpaCourseEntity` | Catalog persistence adapter | Cấu trúc lưu trữ; không phải contract miền |
| `EnrollmentRepository` | `enrollment-application` | Port do use case đăng ký sở hữu |
| `SpringSecurityConfig` | Bootstrap/HTTP infrastructure | Framework configuration |
| `PaymentSdkClient` | Payment adapter/infrastructure | Phụ thuộc nhà cung cấp |
| `DateUtils` 2 method chỉ Catalog dùng | Giữ trong Catalog trước | Chưa có bằng chứng cần chia sẻ |

**Tiêu chí quyết định:** dùng chung **khái niệm**, hay chỉ dùng chung **đoạn code nhìn giống nhau**? Hai business rules giống hôm nay vẫn có thể tiến hóa khác nhau ngày mai.

## 4. Dependency Rule áp dụng cả với shared module

Một dependency graph tốt:

~~~mermaid
flowchart TB
    BOOT["bootstrap-web<br/>Composition root"] --> EAPP["enrollment-application"]
    BOOT --> EAD["enrollment-adapter-jdbc"]
    BOOT --> CAT["catalog-adapter-query"]
    EAD -.->|"implements"| EAPP
    CAT -.->|"implements CatalogReader port"| EAPP
    EAPP --> EDOM["enrollment-domain"]
    EDOM --> SHARED["shared-primitives"]
    CAT --> CAP["catalog-contracts"]
    EAD --> INF["Database driver / Spring"]
~~~

Nét đứt ở adapter cho thấy **quan hệ hiện thực port**, không phải lời gọi runtime chạy theo hướng mũi tên. `bootstrap-web` biết application và adapters để lắp, còn `enrollment-domain` không import bootstrap, Spring hay JDBC driver.

Những dependency không nên có:

~~~text
shared-primitives -> enrollment-domain
shared-primitives -> catalog-application
enrollment-domain -> enrollment-adapter-jdbc
enrollment-application -> bootstrap-web
catalog-contracts -> enrollment-controller
~~~

Nếu `shared` import cả Catalog và Enrollment, nó không còn là thư viện nền ổn định. **Một “shared” có dependency ngược vào feature không thể dùng để phá vòng import một cách an toàn.**

## 5. Một cấu trúc Java multi-module có chủ ý

~~~text
learning-platform/
  settings.gradle
  build.gradle
  shared-primitives/
    build.gradle
    src/main/java/com/acme/shared/money/Money.java
  catalog-contracts/
    build.gradle
    src/main/java/com/acme/catalog/api/CourseSummary.java
  catalog-domain/
    build.gradle
    src/main/java/com/acme/catalog/domain/TuitionPrice.java
  catalog-adapter-query/
    build.gradle
    src/main/java/com/acme/catalog/adapter/CatalogCourseReader.java
  enrollment-domain/
    build.gradle
    src/main/java/com/acme/enrollment/domain/Enrollment.java
  enrollment-application/
    build.gradle
    src/main/java/com/acme/enrollment/app/
      ApproveEnrollment.java
      port/EnrollmentRepository.java
      port/CatalogReader.java
  enrollment-adapter-jdbc/
    build.gradle
    src/main/java/com/acme/enrollment/adapter/jdbc/
      JdbcEnrollmentRepository.java
  bootstrap-web/
    build.gradle
    src/main/java/com/acme/bootstrap/
      WebApplication.java
      ApprovalWiring.java
~~~

Đây là một cách chia minh họa, **không phải bắt buộc mọi tính năng phải có đúng bốn JAR**. Với dự án nhỏ, có thể giữ các package domain/application/adapter trong một feature module rồi dùng architecture tests. Chỉ tách artifact khi có lợi ích về ownership, build boundaries, release hoặc khả năng bảo vệ dependency.

Điểm quan trọng hơn số module:

1. **Tính năng sở hữu nghiệp vụ của mình.**
2. **Shared chỉ chứa những khái niệm thật sự ổn định.**
3. **Application sở hữu port nó cần.**
4. **Adapter phụ thuộc port để triển khai; không có chiều ngược.**
5. **Bootstrap được phép biết tất cả implementations để nối.**

## 6. Khai báo module trong Gradle và chiều phụ thuộc

Một `settings.gradle` tối giản:

~~~groovy
rootProject.name = 'learning-platform'

include(
    'shared-primitives',
    'catalog-contracts',
    'catalog-domain',
    'catalog-adapter-query',
    'enrollment-domain',
    'enrollment-application',
    'enrollment-adapter-jdbc',
    'bootstrap-web'
)
~~~

Ở root `build.gradle` có thể áp dụng plugin Java cho các subprojects:

~~~groovy
subprojects {
    apply plugin: 'java-library'

    repositories {
        mavenCentral()
    }

    java {
        toolchain {
            languageVersion = JavaLanguageVersion.of(17)
        }
    }

    tasks.withType(Test).configureEach {
        useJUnitPlatform()
    }
}
~~~

Ví dụ dependencies:

~~~groovy
// enrollment-domain/build.gradle
dependencies {
    // Chỉ dùng api nếu public API của domain expose Money.
    api project(':shared-primitives')
}

// catalog-domain/build.gradle
dependencies {
    api project(':shared-primitives')
}

// enrollment-application/build.gradle
dependencies {
    api project(':enrollment-domain')
}

// enrollment-adapter-jdbc/build.gradle
dependencies {
    implementation project(':enrollment-application')
    implementation project(':enrollment-domain')
    // JDBC driver dependency được quản lý theo version catalog/BOM.
}

// catalog-adapter-query/build.gradle
dependencies {
    implementation project(':enrollment-application')
    implementation project(':catalog-contracts')
}

// bootstrap-web/build.gradle
dependencies {
    implementation project(':enrollment-application')
    implementation project(':enrollment-adapter-jdbc')
    implementation project(':catalog-adapter-query')
}
~~~

**Lưu ý:** các file `build.gradle` ở đây trình bày cấu trúc phụ thuộc; một build thực tế còn cần dependencies cho JDBC, framework, JUnit và cấu hình entrypoint. `catalog-adapter-query` là *integration adapter*, không phải domain của Catalog; nó hiểu cả `CatalogReader` port thuộc Enrollment và API công bố từ Catalog.

### Khi nào dùng `api` và `implementation`?

Trong plugin `java-library`:

- `api`: dependency xuất hiện trong **public API** mà consumer cần thấy/biên dịch; ví dụ method public trả `Money`.
- `implementation`: dependency là **chi tiết hiện thực**, không cần expose ra compile classpath của consumer.

Không dùng `api` cho mọi dependency vì tiện. Nó làm dependency graph công khai và tăng phạm vi ảnh hưởng khi nâng library. **Cũng không lạm dụng `implementation` nếu public API thực sự expose một type của dependency**: cần thiết kế lại API hoặc khai báo dependency phù hợp.

## 7. Shared value object: chung invariant, không chung chính sách

Giả sử Catalog và Billing cùng thống nhất một khái niệm `Money`: số tiền bất biến kèm đơn vị tiền tệ; cộng/trừ chỉ với cùng currency. Không đặt quy tắc “giá học phí phải dương” vào `Money` vì một khoản điều chỉnh/hoàn tiền có thể âm.

~~~java
// shared-primitives/.../money/Money.java
package com.acme.shared.money;

import java.math.BigDecimal;
import java.util.Currency;
import java.util.Objects;

public record Money(BigDecimal amount, Currency currency) {
    public Money {
        Objects.requireNonNull(amount, "amount");
        Objects.requireNonNull(currency, "currency");
        // Chuẩn hóa để 2.0 và 2.00 có cùng equality của record.
        amount = amount.stripTrailingZeros();
    }

    public Money plus(Money other) {
        requireSameCurrency(other);
        return new Money(amount.add(other.amount), currency);
    }

    public Money minus(Money other) {
        requireSameCurrency(other);
        return new Money(amount.subtract(other.amount), currency);
    }

    private void requireSameCurrency(Money other) {
        Objects.requireNonNull(other, "other");
        if (!currency.equals(other.currency)) {
            throw new IllegalArgumentException("CURRENCY_MISMATCH");
        }
    }
}
~~~

**Giới hạn có chủ đích:** `Money` không tự chuyển đổi ngoại tệ, không chọn quy tắc làm tròn, không áp thuế, không mặc định hai chữ số thập phân cho mọi currency. Các quyết định đó thuộc những use case/chính sách cụ thể.

### Tính năng vẫn sở hữu policy của mình

~~~java
// catalog-domain/.../TuitionPrice.java
package com.acme.catalog.domain;

import com.acme.shared.money.Money;
import java.math.BigDecimal;
import java.util.Objects;

public record TuitionPrice(Money value) {
    public TuitionPrice {
        Objects.requireNonNull(value);
        if (value.amount().compareTo(BigDecimal.ZERO) < 0) {
            throw new IllegalArgumentException("NEGATIVE_TUITION");
        }
    }
}
~~~

Catalog quyết định giá niêm yết không âm. Billing có thể có rule khác cho khoản hoàn. **Chỉ chia sẻ phép toán cơ bản khi semantics đã được hai miền chấp thuận.** Nếu mỗi miền có cách diễn giải `Money` khác nhau về scale/rounding/tax, tốt hơn giữ hai value objects riêng và dùng mapping ở boundary.

## 8. Contract chia sẻ phải có chủ sở hữu và quy ước tiến hóa

Thay vì chuyển toàn bộ entity Catalog sang Enrollment:

~~~java
// Sai: Enrollment import model lưu trữ riêng của Catalog.
import com.acme.catalog.adapter.jpa.CourseJpaEntity;
~~~

Catalog có thể công bố một read contract nhỏ:

~~~java
// catalog-contracts/.../CourseSummary.java
package com.acme.catalog.api;

import java.util.Objects;

public record CourseSummary(
    String courseId,
    boolean published
) {
    public CourseSummary {
        Objects.requireNonNull(courseId);
        if (courseId.isBlank()) {
            throw new IllegalArgumentException("INVALID_COURSE_ID");
        }
    }
}
~~~

Enrollment quyết định thông tin nó **thật sự cần** qua port do Enrollment sở hữu:

~~~java
// enrollment-application/.../port/CatalogReader.java
package com.acme.enrollment.app.port;

import java.util.Optional;

public interface CatalogReader {
    Optional<CourseAvailability> find(String courseId);

    record CourseAvailability(
        String courseId,
        boolean published
    ) {}
}
~~~

Bridge adapter có thể gọi Catalog API rồi chuyển `CourseSummary` thành `CatalogReader.CourseAvailability`:

~~~java
// catalog-adapter-query/.../CatalogCourseReader.java
package com.acme.catalog.adapter;

import com.acme.catalog.api.CourseSummary;
import com.acme.enrollment.app.port.CatalogReader;
import java.util.Optional;

public final class CatalogCourseReader implements CatalogReader {
    private final CatalogClient client;

    public CatalogCourseReader(CatalogClient client) {
        this.client = client;
    }

    @Override
    public Optional<CourseAvailability> find(String courseId) {
        Optional<CourseSummary> result = client.findCourse(courseId);
        return result.map(c -> new CourseAvailability(
            c.courseId(),
            c.published()
        ));
    }

}

interface CatalogClient {
    Optional<CourseSummary> findCourse(String courseId);
}
~~~

`CatalogClient` là interface nội bộ của integration adapter, được triển khai bằng HTTP/SQL SDK ở vòng ngoài khi kết nối thật. Catalog API có **chủ sở hữu Catalog**, không vì “dùng chung” mà được đặt trong `shared/dto/Everything.java`. Nếu Enrollment domain không dùng `Money`, hãy bỏ dependency shared khỏi module đó; chỉ khai báo dependency thật sự cần.

### Khi thay đổi contract

- Thêm field mới có thể tương thích nếu consumers không bị buộc deserialize nó.
- Đổi ý nghĩa `published` hoặc enum có thể là **breaking semantic change** dù Java vẫn biên dịch.
- Với event/API xuyên dịch vụ, cần versioning và consumer contract tests; không dùng classpath chia sẻ để giả định các process luôn deploy đồng thời.

## 9. Không “share” aggregate và JPA entity qua ranh giới

Hai tính năng nhìn cùng `Student` nhưng có thể chỉ cần hai góc nhìn khác nhau:

- Enrollment: ID người học và điều kiện được đăng ký.
- Billing: ID người thanh toán, địa chỉ xuất hóa đơn, lịch sử thanh toán.
- Identity: credential và trạng thái xác thực.

Một `shared/StudentEntity` chứa tất cả fields khiến đổi Identity schema ảnh hưởng Enrollment/Billing và có nguy cơ lộ PII.

**Quy tắc thực hành:** mỗi bounded context có aggregate/representation riêng. Trao đổi thông qua **ID, sự kiện hoặc API contract có owner**. Không import thẳng `JpaEntity`, Hibernate proxy hay repository của context khác.

Tương tự, một class `BaseRepository<T>` đặt trong shared với các method `findAll/save/delete` hiếm khi biểu diễn đúng contract nghiệp vụ. Use case có thể cần `findPending`, `approveIfVersionMatches` hoặc `reserveOneSeat` với ràng buộc riêng; generic CRUD không bảo vệ những hậu điều kiện này.

## 10. Phân biệt “sao chép có chủ đích” và “lặp không tốt”

Quy tắc DRY (“Don't Repeat Yourself”) muốn tránh **trùng tri thức phải cùng thay đổi**, không nhất thiết tránh mọi đoạn code trông giống nhau.

| Hai đoạn code giống nhau | Nên chia sẻ? | Lý do |
| --- | --- | --- |
| Cùng `Money.plus` và cùng invariant currency | Có thể | Một quy tắc ổn định, thống nhất |
| Catalog.validateTitle và Enrollment.validateNote đều giới hạn 120 ký tự | Chưa chắc | Hai business policies có thể đổi độc lập |
| Hai adapter tạo HTTP client có cùng timeout/TLS handling | Có thể đặt utility ở infrastructure | Thuần kỹ thuật, không đưa vào domain |
| Hai aggregate có field `status` | Không | State machine khác nhau |
| Hai controllers parse UUID | Có thể dùng parser utility adapter-level | Không nhất thiết tạo domain shared kernel |
| Hai modules gọi `save()` | Không mặc định generic repository | Semantics transaction/consistency có thể khác |

**Trùng code vài dòng ở hai context đôi khi rẻ hơn một dependency coupling sống nhiều năm.** Chỉ trích xuất vào shared sau khi xác nhận lý do thay đổi thật sự giống nhau.

## 11. Khi nào shared trở thành một “God module”?

Có những tín hiệu dễ kiểm tra:

1. `shared` phụ thuộc Spring Boot, JPA, HTTP, payment SDK **và** domain classes.
2. Mỗi feature đều import `shared.*,` nhưng chỉ dùng một vài classes.
3. Sửa một DTO trong shared kéo theo build/release nhiều feature không liên quan.
4. `shared` có package `service`, `repository`, `controller` nhưng không có chủ sở hữu nghiệp vụ.
5. Để xử lý import cycle, nhóm chuyển class A từ feature sang shared thay vì sửa dependency direction.
6. Shared có helper như `CommonService`, `GlobalContext`, `AppUtils` với hàng chục phương thức không liên quan.
7. Các tính năng muốn thay invariant khác nhau nhưng bị buộc dùng chung một validation.
8. Shared export ORM entities/SDK response khiến public API của core phụ thuộc vendor.

### Đo mức độ coupling thay vì dựa vào tên

Xem **fan-in/fan-out**: bao nhiêu module phụ thuộc shared và shared phụ thuộc bao nhiêu module/công nghệ. Fan-in lớn có thể hợp lý cho một value object cực nhỏ; nhưng fan-out lớn sang các feature/hạ tầng là dấu hiệu rõ về responsibility leak.

Đừng coi “shared lớn” chỉ là vấn đề số dòng. Một shared 200 dòng định nghĩa `AdminContext` lấy từ Spring Security có thể phá Clean Architecture nhiều hơn một module utility pure lớn nhưng độc lập.

## 12. Quyền sở hữu module và nguyên tắc thay đổi cùng nhau

Một shared library được nhiều nhóm dùng cần **người chịu trách nhiệm và hợp đồng nâng cấp**, không chỉ quyền push chung.

Với mỗi phần định chia sẻ, hãy trả lời:

- **Ai sở hữu nghĩa của type?** Catalog, Enrollment hay một hội đồng thống nhất shared kernel?
- **Ai duyệt breaking changes?** Consumer nào phải được báo và kiểm thử?
- **Bao lâu đổi một lần?** Nếu business rule biến động liên tục, đặt trong shared dễ làm các context khóa bước phát triển của nhau.
- **Ai chịu trách nhiệm khi invariant bị sai?** Shared không thể là vùng “không ai sở hữu”.
- **Có cần deploy/release độc lập?** Một hợp đồng tích hợp có thể cần version riêng; một utility trong monorepo có thể không.

Ví dụ `CatalogCourseReader` là bridge adapter do nhóm tích hợp Enrollment sở hữu; `CourseSummary` là contract do Catalog công bố. Việc đưa cả hai vào `shared` chỉ vì “cả hai cùng được dùng” sẽ xóa mất ownership thực tế.

### Một quy tắc review

Một pull request thêm class vào shared cần ghi ngắn: **consumer cụ thể**, **semantics thống nhất**, **lý do không đặt ở một feature**, **dependencies mới**, **tests chứng minh contract**. Nếu không thể trả lời, ưu tiên đặt class trong feature trước.

## 13. Không biến shared thành dependency injection container toàn cục

Một `shared/GlobalServices` thường làm core chủ động tìm implementation:

~~~java
// Anti-pattern trong domain:
public void approve() {
    var repo = GlobalServices.get(EnrollmentRepository.class);
    repo.save(this);
}
~~~

Nó phá cả hai ranh giới:

1. Domain đang thực hiện I/O và phụ thuộc một service locator.
2. Việc tạo dependency, lựa chọn adapter và transaction boundary bị giấu bên trong shared.

Đúng hơn, use case khai báo port qua constructor:

~~~java
// enrollment-application/.../ApproveEnrollment.java
package com.acme.enrollment.app;

import com.acme.enrollment.app.port.EnrollmentRepository;

public final class ApproveEnrollment {
    private final EnrollmentRepository repository;

    public ApproveEnrollment(EnrollmentRepository repository) {
        this.repository = repository;
    }

    // execute(command) điều phối policy và repository;
    // domain aggregate không biết persistence.
}
~~~

`EnrollmentRepository` là **port của Enrollment application**, không phải một generic interface ở shared. Ở **composition root**, Spring configuration hoặc một Java factory mới chọn `JdbcEnrollmentRepository` làm implementation. Shared không cần chứa `ApplicationContext`, `BeanFactory` hay `ServiceRegistry`.

## 14. Thư viện kỹ thuật dùng chung vẫn phải ở đúng vòng ngoài

Có những utility hạ tầng đáng tách:

- HTTP client retry/backoff và TLS settings chuẩn hóa.
- Observability/logging adapter dùng chung cho các entrypoints.
- JDBC query tracing hoặc driver configuration.
- SDK authentication wrapper của một nhà cung cấp.

Tuy nhiên, dependency của chúng có thể là Spring, JPA, SDK hoặc network library. Đặt chung vào `shared-primitives` sẽ kéo các dependency đó vào domain compile classpath nếu domain import shared.

Một tổ chức tốt hơn:

~~~text
shared-primitives/
  com.acme.shared.money.Money

platform-adapters/
  http/HttpClientFactory.java
  telemetry/TraceDecorator.java
  jdbc/JdbcTracing.java

bootstrap-web/
  ApprovalWiring.java
  WebApplication.java
~~~

Nếu `platform-adapters` phình quá lớn, chia thành `platform-http`, `platform-jdbc`, `platform-telemetry`. Chúng vẫn ở **vòng ngoài**, còn domain không phụ thuộc chúng.

### Một khác biệt về ngôn ngữ

`Money` là **khái niệm có ý nghĩa miền** khi các context thật sự thống nhất. `HttpClientFactory` là **mechanism vận hành**. Cả hai có thể được nhiều module dùng, nhưng **không được gộp chỉ vì cùng tính chất “dùng chung”**.

## 15. Kiểm thử value object dùng chung bằng JUnit 5

Shared kernel cần **unit tests bảo vệ invariant của chính nó**, không cần khởi động Spring, database hoặc HTTP server.

~~~java
// shared-primitives/src/test/java/com/acme/shared/money/MoneyTest.java
package com.acme.shared.money;

import java.math.BigDecimal;
import java.util.Currency;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class MoneyTest {
    private final Currency usd = Currency.getInstance("USD");

    @Test
    void additionRequiresSameCurrency() {
        Money a = new Money(new BigDecimal("10.00"), usd);
        Money b = new Money(new BigDecimal("2.0"), usd);

        assertEquals(
            new Money(new BigDecimal("12"), usd),
            a.plus(b)
        );
    }

    @Test
    void normalizationMakesEqualAmountsEqual() {
        assertEquals(
            new Money(new BigDecimal("2.0"), usd),
            new Money(new BigDecimal("2.00"), usd)
        );
    }

    @Test
    void cannotAddDifferentCurrencies() {
        Money usdAmount =
            new Money(BigDecimal.ONE, usd);
        Money eurAmount = new Money(
            BigDecimal.ONE, Currency.getInstance("EUR")
        );

        assertThrows(
            IllegalArgumentException.class,
            () -> usdAmount.plus(eurAmount)
        );
    }

    @Test
    void negativeAmountsAreRepresentable() {
        Money refund = new Money(
            new BigDecimal("-5.00"), usd
        );
        assertEquals(
            new BigDecimal("-5"),
            refund.amount()
        );
    }
}
~~~

Test cuối cố ý chấp nhận âm vì **quy tắc “giá học phí không âm” nằm ở Catalog**. Không đưa một rule chỉ đúng trong Catalog vào shared kernel, nếu không Billing sẽ phải viết workaround cho hoạt động hoàn tiền.

### Test chính sách ở chính feature

~~~java
// catalog-domain/src/test/java/.../TuitionPriceTest.java
package com.acme.catalog.domain;

import com.acme.shared.money.Money;
import java.math.BigDecimal;
import java.util.Currency;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class TuitionPriceTest {
    @Test
    void rejectsNegativeTuition() {
        Money amount = new Money(
            new BigDecimal("-1.00"),
            Currency.getInstance("USD")
        );

        assertThrows(
            IllegalArgumentException.class,
            () -> new TuitionPrice(amount)
        );
    }
}
~~~

Như vậy **shared test xác minh quy tắc chung**, feature test xác minh **invariant riêng**. Không trộn hai bộ tests để tưởng rằng mọi business policy đều thuộc shared.

## 16. Architecture tests kiểm tra chiều phụ thuộc Java

Ngoài unit test, cần ngăn import sai bằng **kiểm thử cấu trúc**. Ví dụ với ArchUnit trong một test module có các class liên quan trên classpath:

~~~java
// bootstrap-web/src/test/java/com/acme/architecture/BoundaryTest.java
package com.acme.architecture;

import com.tngtech.archunit.core.importer.ClassFileImporter;
import org.junit.jupiter.api.Test;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.*;

class BoundaryTest {
    @Test
    void domainCannotDependOnInfrastructure() {
        var classes = new ClassFileImporter()
            .importPackages("com.acme");

        noClasses()
            .that().resideInAPackage("..enrollment.domain..")
            .should().dependOnClassesThat()
            .resideInAnyPackage(
                "org.springframework..",
                "jakarta.persistence..",
                "..adapter..",
                "..bootstrap.."
            )
            .check(classes);
    }

    @Test
    void sharedCannotDependOnFeatures() {
        var classes = new ClassFileImporter()
            .importPackages("com.acme");

        noClasses()
            .that().resideInAPackage("..shared..")
            .should().dependOnClassesThat()
            .resideInAnyPackage(
                "..enrollment..",
                "..catalog..",
                "org.springframework..",
                "jakarta.persistence.."
            )
            .check(classes);
    }
}
~~~

**Điều kiện áp dụng:** test phải có `enrollment-domain`, `shared-primitives` và các classes cần kiểm trên test runtime classpath; thêm dependencies ArchUnit/JUnit bằng dependency management của dự án. Các package patterns cần chỉnh theo cách đặt package thật, không chỉ copy nguyên.

Test ở trên chặn hai loại import, nhưng **không** chứng minh module graph không có cycle. Hãy kết hợp kiểm Gradle project dependencies và code review: `:shared-primitives` không được phụ thuộc `:catalog-*` hoặc `:enrollment-*`; `:enrollment-domain` không được phụ thuộc `:enrollment-adapter-jdbc`.

### Kiểm bằng Gradle

~~~bash
./gradlew projects
./gradlew :shared-primitives:test
./gradlew :enrollment-domain:test
./gradlew :bootstrap-web:test

./gradlew :enrollment-domain:dependencies \
  --configuration compileClasspath
~~~

Đây là lệnh để người học chạy trong dự án Gradle đã cấu hình, **không phải bài này đã thực thi build**. Một build Java 17 với JUnit/ArchUnit cần khai báo dependency version tương thích trong Gradle hoặc version catalog; `useJUnitPlatform()` không tự tải JUnit library.

## 17. Kiểm thử adapter contract khi tách khỏi shared

Giả sử một module `shared/repository/BaseRepository` cũ bị thay bằng `EnrollmentRepository` port của Enrollment. Hai implementation (fake và JDBC) có thể cùng compile nhưng **không nhất thiết giữ đúng concurrency/transaction semantics**.

Một hợp đồng hợp lý cho `approveIfVersionMatches`:

| Kịch bản | Kết quả kỳ vọng |
| --- | --- |
| Row tồn tại, trạng thái `PENDING`, version khớp | Chỉ một transition sang `APPROVED`; version tăng |
| Version cũ | `conflict`, không ghi đè |
| Ghi và outbox trong cùng transaction, outbox thất bại | Cả state lẫn outbox rollback |
| Row không hợp lệ | Lỗi dữ liệu, không âm thầm restore thành trạng thái khác |
| Hai requests đồng thời | Không có hai commits từ cùng version |
| Database timeout | Technical error, không giả làm `not-found` |

Một fake repository có thể giúp test use case; **chỉ integration test với database thật** mới phát hiện lỗi isolation, constraint và rollback. Shared module không nên “giải quyết” những vấn đề này bằng một generic transaction helper mà application phải import driver type.

### Contract của integration adapter Catalog

Với `CatalogCourseReader`, test cần kiểm:

- `CourseSummary` chưa tồn tại → `Optional.empty()`.
- `published` đúng/không đúng → mapped chính xác.
- Catalog API timeout → lỗi hạ tầng được phân loại, không thành “khóa học không tồn tại”.
- Catalog đổi API schema → contract test phát hiện sớm; Enrollment không phụ thuộc JPA entity của Catalog.

**Tách module là cải thiện kiến trúc khi mỗi boundary có hợp đồng được kiểm chứng**, không phải chỉ khi Gradle build xanh.

## 18. Refactor shared module đang quá tải theo từng bước

Không cần chuyển toàn bộ classes trong một commit. Một quy trình an toàn:

1. **Lập inventory:** liệt kê các public classes, consumers và external dependencies của `shared`.
2. **Gắn owner:** mỗi class là business concept của context nào, contract của ai hay utility kỹ thuật?
3. **Phân loại:** shared kernel nhỏ, feature-private code, owner-published contract, outer infrastructure utilities, code không còn dùng.
4. **Lập dependency graph:** tìm imports ngược và cycles; xác định điểm cần port/adapter bridge.
5. **Giữ API tương thích tạm thời** nếu cần, dùng deprecation/migration guide cho consumers.
6. **Di chuyển từng nhóm độc lập:** `CatalogDto` → Catalog contract, `EnrollmentServiceHelper` → Enrollment, `JpaEntity` → persistence adapter.
7. **Thay imports bằng ports/mappers:** không sửa business logic chỉ để đổi package name.
8. **Thêm tests trước và sau:** shared value object, feature policy, contract, integration và dependency direction.
9. **Giảm Gradle dependencies:** gỡ Spring/JPA/SDK khỏi `shared-primitives`.
10. **Xóa API cũ khi đã hết consumers:** không giữ forwarding wrappers vô thời hạn.

### Bảng di chuyển mẫu

| Class cũ | Đích mới | Kiểm chứng |
| --- | --- | --- |
| `shared/Money` | `shared-primitives` nếu semantics thống nhất | JUnit value-object tests |
| `shared/CourseDto` | `catalog-contracts` nếu là contract công bố | Consumer contract tests |
| `shared/StudentJpaEntity` | Identity/Student persistence adapter | DB mapping integration test |
| `shared/EnrollmentServiceHelper` | Enrollment domain/application | Use-case/domain tests |
| `shared/PaymentSdkClient` | Payment outbound adapter | Sandbox/SDK adapter test |
| `shared/SpringSecurityConfig` | Bootstrap/security adapter | HTTP authentication integration test |
| `shared/BaseRepository` | Loại bỏ hoặc localize theo nhu cầu | Repository contract tests |

**Lưu ý migrate schema/serialization:** di chuyển class giữa module không chỉ là đổi import nếu class đang được dùng làm JSON type, Java serialization type hoặc JPA entity name. Cần kiểm tra tương thích API/DB, không làm mất dữ liệu hay phá consumer.

## 19. Bài tập và đáp án gợi ý

**Bài 1.** Catalog và Enrollment đều kiểm chuỗi không rỗng; có nên tạo `shared/StringRules`?

*Gợi ý:* Chưa có đủ lý do. Validation có vẻ giống nhưng có thể thuộc hai rule khác nhau. Giữ local cho đến khi chứng minh cả hai phụ thuộc cùng một policy ổn định.

**Bài 2.** `shared` import `org.springframework.security.core.Authentication` và `enrollment.domain.Enrollment`. Vì sao có rủi ro?

*Gợi ý:* Shared vừa phụ thuộc framework vừa import feature, gây sai chiều phụ thuộc và lôi Spring vào các consumer core. Tách auth adapter và Enrollment policy.

**Bài 3.** Catalog công bố `CoursePublishedV1`, Enrollment muốn biết trạng thái khóa học. Có cần chia sẻ `CourseJpaEntity`?

*Gợi ý:* Không. Catalog sở hữu event/API contract; Enrollment dùng port/query DTO của mình và adapter chuyển đổi.

**Bài 4.** `Money` cùng semantics và là kiểu trả về trong public API của `enrollment-domain`. Gradle nên dùng `api` hay `implementation` cho dependency shared?

*Gợi ý:* Khi type của shared xuất hiện trong public API consumer-facing, `api` có thể thích hợp. Nếu chỉ dùng trong implementation, ưu tiên `implementation`.

**Bài 5.** Hai modules `enrollment-domain` và `shared-primitives` import lẫn nhau. Đưa cả hai vào một JAR có xử lý được vấn đề?

*Gợi ý:* Chỉ che đi cycle ở cấp build. Phải sửa dependency direction, đặt khái niệm chung đúng nơi hoặc tách contract rõ.

**Bài 6.** Một `BaseRepository<T>` được dùng trong mọi feature, nhưng không hỗ trợ optimistic version. Nhóm định thêm SQL driver vào application để xử lý conflict.

*Gợi ý:* Sai boundary. Định nghĩa repository port theo semantics của từng use case, JDBC adapter hiện thực version check và tests.

**Bài 7.** Shared kernel thay `Money` thành luôn làm tròn hai chữ số, nhưng một context dùng currency không có số thập phân.

*Gợi ý:* Shared invariant đã sai. Xem lại currency semantics, API/rule ownership và tests của mọi consumer, không sửa bừa shared để tối ưu một context.

**Bài 8.** Dự án chỉ có một feature nhỏ; nên tách 12 Gradle modules để “chuẩn Clean Architecture” không?

*Gợi ý:* Không bắt buộc. Package boundaries + architecture tests có thể đủ; tách module khi có lợi ích thực về owner, dependency isolation hoặc artifact lifecycle.

## 20. Checklist ra quyết định cho một thư viện dùng chung

- Class này đại diện **một khái niệm thống nhất**, hay chỉ trùng code?
- Ai sở hữu ý nghĩa, ai phê duyệt breaking change?
- Những consumer nào hiện dùng? Có cần dùng chung ngay bây giờ?
- Shared có import feature-specific domain/application không?
- Shared có chứa JPA entities, controller, SDK clients hoặc Spring configuration không?
- Có thể đặt class local trong feature rồi chia sẻ sau khi semantics ổn định không?
- Public API có lộ dependency cần khai báo `api` không?
- Có dùng `implementation` cho dependency là chi tiết triển khai không?
- Có tạo cycle Gradle/package hoặc ép root biết business policy không?
- Module mới có ranh giới import và tests riêng không?
- Các API/event contract có owner, version và consumer tests không?
- Mỗi feature còn giữ invariant riêng thay vì bị shared áp đặt không?
- Có test với adapter thật cho transaction, concurrency và mapping không?
- Migration có giữ backward compatibility, serialization và schema semantics không?
- Số modules có tương xứng với quy mô/chi phí build không?

## 21. Tổng kết

**Một shared module tốt không phải nơi chứa mọi class được hơn một nơi gọi.** Nó là một thư viện nhỏ, có **chủ sở hữu, nghĩa thống nhất, dependency tối thiểu và hợp đồng được kiểm thử**.

Để tổ chức Java theo Clean Architecture:

1. **Chia theo nghiệp vụ trước:** Catalog, Enrollment và các bounded contexts giữ domain/application của riêng mình.
2. **Chỉ chia sẻ shared kernel thật sự ổn định:** value objects thuần, không áp chính sách đặc thù lên mọi context.
3. **Đặt contracts nơi có owner:** API/event của Catalog thuộc Catalog; port mà Enrollment cần thuộc Enrollment application.
4. **Giữ hạ tầng bên ngoài:** ORM/JPA entities, Spring config, JDBC/SDK utilities ở adapters/bootstrap, không trong domain-facing shared.
5. **Bảo vệ chiều phụ thuộc:** sử dụng Gradle `api/implementation` hợp lý và architecture tests chống import ngược/cycles.
6. **Đánh giá hành vi chứ không chỉ cấu trúc:** shared unit tests, feature policy tests và adapter contract/integration tests xác minh kết quả thật.

Một vài dòng code lặp có chủ đích giữa hai feature thường **rẻ hơn** việc gắn chúng vào một thư viện chung khiến mọi thay đổi nghiệp vụ phải diễn ra đồng thời. Tách shared để **giảm coupling**, không phải chỉ để “không còn code lặp”.
