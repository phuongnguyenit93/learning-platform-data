# Phát hiện kiểu dữ liệu hạ tầng xuất hiện trong chữ ký của lõi nghiệp vụ

Chữ ký của một phương thức là một phần của hợp đồng mà caller phải biết để sử dụng nó. Nếu Use Case trả về ResponseEntity, nhận HttpServletRequest, ném DataAccessException hoặc dùng JpaRepository trong constructor, lõi nghiệp vụ đã phụ thuộc vào framework và công nghệ bên ngoài. Đổi web framework, ORM hoặc message broker khi đó có thể buộc Domain/Application thay đổi theo.

Trong Clean Architecture, Domain và Application chỉ nên công bố model cùng abstraction thuộc về chính sách nghiệp vụ. Adapter chuyển đổi các kiểu dữ liệu hạ tầng ở boundary. Bài thuộc chương **Kiểm thử kiến trúc** của module SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE, hướng tới tách chính sách nghiệp vụ khỏi giao diện, database và framework theo Dependency Rule.

Trọng tâm là **“Phát hiện kiểu dữ liệu hạ tầng xuất hiện trong chữ ký của lõi nghiệp vụ”**. Ví dụ dùng Java và ArchUnit để biến quy tắc này thành kiểm tra tự động trong CI.

## 1. Vì sao chữ ký làm rò rỉ phụ thuộc?

Một class có thể không gọi trực tiếp framework trong thân phương thức nhưng vẫn phụ thuộc framework qua public API:

~~~java
// PHẢN VÍ DỤ: Application công bố HTTP và JPA types.
public interface CreateCourseUseCase {
    ResponseEntity<CourseJpaEntity> execute(
            HttpServletRequest request,
            Pageable pageable) throws DataAccessException;
}
~~~

Caller muốn gọi Use Case phải biết Spring MVC, Spring Data và exception của persistence. Chữ ký này khiến framework trở thành một phần của ngôn ngữ nghiệp vụ.

Các vị trí cần kiểm tra gồm:

- Kiểu tham số và kiểu trả về của method.
- Tham số constructor và public factory.
- Kiểu field/property được công bố.
- Generic type như Page<Entity>, Optional<ResponseEntity<?>> hoặc CompletionStage<VendorResponse>.
- Kiểu exception được khai báo hoặc ném ra.
- Annotation, superclass, interface và type được tham chiếu trong bytecode.

Generic wrapper không che được phụ thuộc. List<JpaCourseEntity> vẫn làm caller phụ thuộc vào JpaCourseEntity, dù kiểu ngoài cùng là List.

## 2. Nhận diện kiểu hạ tầng cần giữ ở vòng ngoài

| Nhóm | Ví dụ thường gặp | Lý do không nên xuất hiện trong Domain/Application |
| --- | --- | --- |
| HTTP/Web | HttpServletRequest, ResponseEntity, MultipartFile | Gắn contract lõi với giao thức và framework web |
| Persistence/ORM | EntityManager, JpaRepository, Pageable, @Entity | Gắn model nghiệp vụ với cách lưu trữ |
| Database | ResultSet, Connection, SQLException | Gắn chính sách với driver và transaction API |
| Serialization | ObjectMapper, JsonNode, Jackson annotations | Gắn model lõi với định dạng truyền tải |
| Messaging | KafkaTemplate, ConsumerRecord, broker exception | Gắn Use Case với broker |
| Provider SDK | StripeClient, cloud SDK response, vendor exception | Gắn nghiệp vụ với nhà cung cấp |
| Dependency injection | ApplicationContext, framework-specific bean type | Để lõi tự điều khiển composition |

Không phải mọi kiểu từ thư viện ngoài đều là hạ tầng. UUID, Instant, BigDecimal, Currency hoặc collection của JDK thường là kiểu dữ liệu nền tảng phù hợp. Quyết định dựa trên vai trò của type và chính sách kiến trúc của dự án, không chỉ dựa vào việc type nằm trong dependency ngoài.

## 3. Thiết kế chữ ký phía trong bằng model và port của Application

Thay vì trả entity JPA hoặc HTTP response, Use Case công bố result trung lập:

~~~java
// application/model/CreateCourseCommand.java
package com.acme.learning.application.model;

public record CreateCourseCommand(String title, int capacity) {}
~~~

~~~java
// application/model/CreateCourseResult.java
package com.acme.learning.application.model;

public sealed interface CreateCourseResult
        permits CreateCourseResult.Created,
                CreateCourseResult.NameAlreadyUsed {
    record Created(String courseId) implements CreateCourseResult {}
    record NameAlreadyUsed() implements CreateCourseResult {}
}
~~~

~~~java
// application/port/in/CreateCourseUseCase.java
package com.acme.learning.application.port.in;

import com.acme.learning.application.model.*;

public interface CreateCourseUseCase {
    CreateCourseResult execute(CreateCourseCommand command);
}
~~~

Output port cũng do Application sở hữu:

~~~java
// application/port/out/CourseWriter.java
package com.acme.learning.application.port.out;

import com.acme.learning.domain.course.Course;

public interface CourseWriter {
    void save(Course course);
}
~~~

Adapter persistence có thể dùng JPA, JDBC hoặc document database để hiện thực CourseWriter. Adapter HTTP chuyển JSON thành CreateCourseCommand, gọi Use Case và ánh xạ CreateCourseResult thành status/body. Lõi không cần biết những type đó.

## 4. Kiểm tra Dependency Rule bằng ArchUnit

ArchUnit đọc bytecode và kiểm tra quan hệ phụ thuộc giữa package/class. Một quy tắc cấm Domain và Application phụ thuộc vào package hạ tầng sẽ bắt được nhiều trường hợp rò rỉ qua chữ ký, field, annotation, inheritance hoặc lời gọi method.

Thêm dependency test tương thích với phiên bản Java và build của dự án:

~~~gradle
dependencies {
    testImplementation("com.tngtech.archunit:archunit-junit5:<compatible-version>")
}
~~~

Tạo architecture test:

~~~java
// src/test/java/com/acme/learning/architecture/CoreDependencyTest.java
package com.acme.learning.architecture;

import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

@AnalyzeClasses(packages = "com.acme.learning")
class CoreDependencyTest {

    @ArchTest
    static final ArchRule domainAndApplicationMustNotDependOnInfrastructure =
            noClasses()
                .that().resideInAnyPackage(
                        "..domain..",
                        "..application..")
                .should().dependOnClassesThat()
                .resideInAnyPackage(
                        "org.springframework..",
                        "jakarta.persistence..",
                        "jakarta.servlet..",
                        "jakarta.validation..",
                        "org.hibernate..",
                        "java.sql..",
                        "com.fasterxml.jackson..",
                        "org.apache.kafka..",
                        "com.vendor..",
                        "..adapter..",
                        "..infrastructure..");
}
~~~

Rule này rộng hơn việc kiểm tra riêng method signature: nó bảo vệ hướng phụ thuộc tổng thể của lõi. Khi một Use Case thêm ResponseEntity vào kiểu trả về, ArchUnit sẽ báo class Application phụ thuộc vào package Spring. Khi một Domain entity thêm @Entity, rule cũng phát hiện dependency JPA.

Điều chỉnh package pattern theo cấu trúc thật của dự án. Không thêm cả package chứa code lõi vào danh sách bị cấm; cũng không bỏ một package hạ tầng chỉ để làm test xanh.

## 5. Kiểm tra hướng phụ thuộc giữa các layer

Có thể khai báo layer rule để ngăn Application phụ thuộc adapter và ngăn Domain phụ thuộc Application:

~~~java
// src/test/java/com/acme/learning/architecture/LayerDependencyTest.java
package com.acme.learning.architecture;

import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;

import static com.tngtech.archunit.library.Architectures.layeredArchitecture;

@AnalyzeClasses(packages = "com.acme.learning")
class LayerDependencyTest {

    @ArchTest
    static final ArchRule dependenciesPointInward =
            layeredArchitecture()
                .consideringAllDependencies()
                .layer("Domain").definedBy("..domain..")
                .layer("Application").definedBy("..application..")
                .layer("Adapters").definedBy("..adapter..", "..infrastructure..")
                .whereLayer("Domain").mayNotAccessAnyLayer()
                .whereLayer("Application").mayOnlyAccessLayers("Domain")
                .whereLayer("Adapters").mayOnlyAccessLayers(
                        "Application", "Domain");
}
~~~

Trong mô hình này, Adapter được phép gọi Application và Domain; Application chỉ được gọi Domain; Domain không phụ thuộc layer nào bên trong ứng dụng. Adapter hiện thực output port nhưng không được import ngược vào Application.

Layer rule bổ sung cho rule cấm package framework. Một rule kiểm tra hướng phụ thuộc không nhất thiết biết mọi package vendor nào cần cấm; một rule cấm package hạ tầng không tự mô tả đầy đủ quan hệ giữa các layer.

## 6. Đọc lỗi architecture test và sửa ở đúng boundary

Ví dụ một Use Case vô tình trả ResponseEntity:

~~~java
// PHẢN VÍ DỤ: đặt trong application/port/in.
public interface PublishCourseUseCase {
    ResponseEntity<CourseJpaEntity> publish(String courseId);
}
~~~

ArchUnit sẽ báo dependency từ class lõi đến type của Spring/JPA. Sửa bằng cách để Use Case trả result trung lập:

~~~java
// application/model/PublishCourseResult.java
public sealed interface PublishCourseResult
        permits PublishCourseResult.Published,
                PublishCourseResult.NotFound {
    record Published(String courseId) implements PublishCourseResult {}
    record NotFound() implements PublishCourseResult {}
}
~~~

HTTP adapter ánh xạ kết quả:

~~~java
public ResponseEntity<?> publish(String courseId) {
    var result = useCase.execute(new PublishCourseCommand(courseId));

    if (result instanceof PublishCourseResult.Published published) {
        return ResponseEntity.ok(
                new PublishCourseHttpResponse(published.courseId()));
    }
    return ResponseEntity.notFound().build();
}
~~~

Không chỉ đổi ResponseEntity thành Object hoặc Map<String, Object> để vượt qua rule. Chữ ký phải mô tả contract rõ ràng, có kiểu, có ý nghĩa và không giấu dependency trong kiểu tổng quát.

## 7. Chú ý generic, annotation và exception

Những kiểu rò rỉ thường bị bỏ sót:

~~~java
// Các ví dụ không nên nằm trong chữ ký lõi.
Page<CourseJpaEntity> search(Pageable pageable);
Optional<ResponseEntity<CourseResponse>> find(String id);
void importFile(MultipartFile file) throws IOException;
void publish(KafkaTemplate<String, Object> broker);
void save(EntityManager entityManager) throws SQLException;
~~~

| Kiểu hạ tầng | Contract phía trong có thể dùng |
| --- | --- |
| Pageable | CourseSearchCriteria và PageRequest do Application định nghĩa |
| Page<Entity> | PageResult<CourseSummary> do Application định nghĩa |
| MultipartFile | DocumentContent hoặc InputStream qua input port có contract rõ |
| HttpServletRequest | AuthenticatedActor, request metadata cần thiết |
| KafkaTemplate | DomainEventPublisher hoặc output port do Application sở hữu |
| EntityManager | CourseWriter/CourseReader |
| SQLException | Exception trung lập như CourseStoreUnavailableException |

Annotation cũng là dependency. Ví dụ @Entity, @Table, @JsonProperty hoặc @KafkaListener trên class Domain có thể làm lõi phụ thuộc persistence, serialization hoặc broker dù chữ ký method trông sạch. Đặt mapping và listener trên adapter.

## 8. Không cấm nhầm kiểu dữ liệu nền tảng

Một rule quá rộng như “Domain/Application không được import bất kỳ package ngoài nào” có thể cấm cả kiểu chuẩn của Java hoặc thư viện giá trị ổn định mà kiến trúc cho phép.

Nên phân loại:

- **Cho phép theo policy:** java.time.Instant, java.util.UUID, java.math.BigDecimal, collection và kiểu ngôn ngữ.
- **Cần cân nhắc:** thư viện tiền tệ, date/time bổ sung, validation API hoặc serialization annotation.
- **Cấm trong lõi:** framework web, ORM, driver, broker client, cloud/provider SDK và DI container.

Nếu dự án chọn dùng jakarta.validation trong Domain, đó là một quyết định kiến trúc có chủ đích cần ghi nhận; đừng âm thầm loại package này khỏi rule mà không review trade-off. Với mục tiêu giữ lõi thuần, validation nghiệp vụ nên nằm trong method/constructor của Domain, còn validation request ở adapter.

## 9. Kiểm tra cả public API và phụ thuộc gián tiếp

Kiểu hạ tầng có thể xuất hiện gián tiếp:

- Interface lõi kế thừa một interface framework.
- Result record chứa field là entity ORM.
- Generic collection bọc response của vendor.
- Exception của provider xuất hiện trong throws.
- Annotation trên method hoặc constructor kéo framework vào bytecode.
- Một base class dùng chung khiến nhiều Use Case phụ thuộc vào container.

Vì vậy, chỉ grep import hoặc chỉ review chữ ký method là chưa đủ. Architecture rule nên chạy trên toàn bộ package lõi. Khi cần audit hẹp hơn, xem public/protected method, constructor, field, generic signature và annotation của các class được công bố.

Một quy tắc phụ thuộc bytecode thường phát hiện nhiều loại liên kết hơn một script grep; nhưng vẫn cần cấu hình đúng package và kiểm tra kết quả của rule trên codebase. Đừng coi test xanh là bằng chứng nếu package pattern không quét tới module cần bảo vệ.

## 10. Kiểm tra rule thực sự bắt được vi phạm

Architecture test phải chạy trong build thông thường, không chỉ chạy thủ công ở máy phát triển.

Với Gradle:

~~~bash
./gradlew test --tests "*CoreDependencyTest" --tests "*LayerDependencyTest"
~~~

Có thể kiểm tra rule bằng một fixture vi phạm riêng không nằm trong package production được quét, hoặc dùng ArchUnit test rule trên tập class được import trong test. Khi thêm một method trả ResponseEntity vào Application, architecture test phải thất bại và nêu class phụ thuộc type bị cấm.

Checklist xác minh rule:

1. Một class Application tham chiếu ResponseEntity phải bị bắt.
2. Một Domain entity có annotation @Entity phải bị bắt nếu JPA bị cấm.
3. Một Adapter phụ thuộc Application phải được phép.
4. Application phụ thuộc Adapter phải bị bắt.
5. Các type nền tảng được policy cho phép không tạo false positive.
6. Package pattern phải bao phủ mọi module Domain/Application, kể cả package con.

## 11. Đưa architecture test vào CI và xử lý vi phạm cũ

Nếu codebase hiện có nhiều vi phạm, không nên tắt rule toàn bộ. Có thể làm theo trình tự:

1. Bắt đầu với package lõi mới hoặc một bounded context đã sạch.
2. Thêm rule cấm dependency mới trong phần được kiểm soát.
3. Liệt kê các vi phạm hiện có và nhóm theo framework/type.
4. Tách request/response DTO, persistence entity và provider model ra adapter.
5. Thay type framework bằng command, result, value object hoặc port do phía trong sở hữu.
6. Chạy test sau mỗi nhóm refactor và mở rộng package được bảo vệ.
7. Đưa rule thành required check trong CI để ngăn vi phạm quay lại.

Không tạo allowlist rộng cho cả package chỉ vì một class cũ. Nếu cần ngoại lệ tạm thời, giới hạn theo class cụ thể, ghi lý do và đặt điều kiện xóa ngoại lệ.

## 12. Anti-pattern thường gặp

| Anti-pattern | Vấn đề | Cách xử lý |
| --- | --- | --- |
| Use Case trả ResponseEntity | HTTP trở thành contract của lõi | Application result + HTTP mapper |
| Domain dùng JpaRepository | Domain phụ thuộc persistence | Repository port ở Application |
| DTO lõi chứa MultipartFile | Contract gắn Spring MVC | Input model trung lập |
| Dùng Object để né rule | Mất type safety, che phụ thuộc | Model có kiểu theo nghiệp vụ |
| Chỉ grep import | Bỏ sót generic, annotation, inheritance | ArchUnit bytecode rules |
| Rule quét sai package | Test xanh giả | Kiểm tra package pattern và fixture vi phạm |
| Cho phép toàn bộ framework package | Rule mất tác dụng | Allowlist hẹp, review có lý do |
| Chỉ chạy architecture test cục bộ | Vi phạm quay lại trong PR | Đưa vào CI required checks |

## 13. Checklist review

- [ ] Domain/Application không công bố type HTTP, ORM, JDBC, broker hoặc vendor SDK.
- [ ] Method parameter, return type, constructor và exception không kéo type hạ tầng vào lõi.
- [ ] Generic wrapper không che entity/response/provider type.
- [ ] Annotation và superclass cũng tuân thủ Dependency Rule.
- [ ] Request/response DTO và persistence entity nằm trong adapter.
- [ ] Port và result model được định nghĩa bằng ngôn ngữ nghiệp vụ.
- [ ] ArchUnit quét đủ package Domain và Application.
- [ ] Layer rule xác nhận phụ thuộc hướng vào trong.
- [ ] Có fixture hoặc kiểm tra chứng minh rule thất bại khi thêm dependency bị cấm.
- [ ] Type JDK/thư viện giá trị được allow theo policy rõ ràng.
- [ ] Architecture tests chạy trong CI.

## 14. Tổng kết

Chữ ký của lõi nghiệp vụ là một boundary quan trọng. Khi nó công bố type của HTTP, ORM, database, broker hoặc provider, công nghệ bên ngoài đã trở thành một phần contract mà caller phải phụ thuộc.

- Dùng command, result, value object và port do Domain/Application sở hữu.
- Giữ request/response DTO, entity ORM, SDK và exception framework ở adapter.
- Dùng ArchUnit để kiểm tra dependency bytecode và hướng phụ thuộc giữa layer.
- Kiểm tra cả generic, annotation, constructor và exception, không chỉ import.
- Chạy architecture test trong CI và xác minh rule có thể bắt một vi phạm thật.

Câu hỏi review cuối cùng: **“Nếu thay Spring MVC, Hibernate hoặc Kafka vào ngày mai, caller của Use Case có phải đổi chữ ký hay import mới không?”** Nếu câu trả lời là có, hãy chuyển kiểu hạ tầng ra adapter và để lõi công bố contract trung lập.
