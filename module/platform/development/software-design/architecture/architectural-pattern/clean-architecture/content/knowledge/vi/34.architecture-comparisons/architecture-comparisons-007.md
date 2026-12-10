# Áp dụng trong modular monolith và trong từng dịch vụ của microservices

## 1. Cùng một nguyên tắc, hai kiểu ranh giới triển khai

Clean Architecture tách chính sách nghiệp vụ khỏi giao diện, database và framework bằng Dependency Rule: source code hướng vào trong. Domain giữ entity/value object và invariant; application điều phối use case, định nghĩa input/output ports; adapter chuyển đổi HTTP, message, SQL hoặc SDK; composition root lắp ghép implementation.

Nguyên tắc này dùng được trong cả **modular monolith** và **microservices**. Khác biệt chính nằm ở ranh giới triển khai và cách các phần giao tiếp:

- Modular monolith chạy trong một process/deployment, chia hệ thống thành module có API nội bộ và ownership rõ.
- Microservices chạy thành các service có thể triển khai, mở rộng và phục hồi độc lập; giao tiếp qua network hoặc message broker.
- Clean Architecture được áp dụng **bên trong từng module hoặc từng service**, không biến toàn bộ hệ thống thành một sơ đồ layer dùng chung.

Ví dụ xuyên suốt là nền tảng học tập gồm Enrollment, Catalog và Billing. Dù triển khai theo cách nào, Enrollment vẫn sở hữu quy tắc đăng ký; Catalog sở hữu thông tin khóa học; Billing sở hữu thanh toán.

Sau bài, người học có thể:
- Tổ chức module/service theo domain, application, adapters và composition root.
- Thiết kế API nội bộ cho modular monolith và contract từ xa cho microservices.
- Chọn ranh giới transaction và data ownership phù hợp.
- Tránh phụ thuộc chéo và shared database coupling.
- Kiểm thử kiến trúc, use case, adapter và giao tiếp giữa module/service.

## 2. So sánh ở cấp hệ thống

| Khía cạnh | Modular monolith | Microservices |
| --- | --- | --- |
| Runtime | Một process hoặc một deployment unit | Nhiều process/deployment units |
| Ranh giới chính | Module/package/build module | Service và network boundary |
| Gọi module khác | In-process API, domain/application event | HTTP/gRPC hoặc message broker |
| Database | Có thể cùng một DB vật lý, nhưng ownership theo module | Mỗi service sở hữu dữ liệu của mình |
| Transaction | Có thể dùng local DB transaction chung nếu được thiết kế rõ | Transaction local trong một service; liên service cần workflow |
| Failure | Lỗi gọi hàm thường nằm trong cùng process | Timeout, retry, partial failure, partition mạng |
| Triển khai | Thường phát hành cùng nhau | Có thể phát hành độc lập |
| Chi phí vận hành | Thấp hơn, ít hạ tầng phân tán | Cao hơn: discovery, telemetry, security, messaging |
| Kiểm thử trọng tâm | Module boundaries và integration nội bộ | Service contract, resilience và distributed workflow |

Không có lựa chọn nào tự động “sạch” hơn. Một monolith có module boundary rõ có thể giữ Dependency Rule tốt hơn một hệ thống microservices nhưng dùng chung schema, gọi chéo tùy tiện và chia sẻ domain library quá rộng.

## 3. Modular monolith: mỗi module sở hữu một vùng nghiệp vụ

Có thể tổ chức repository như sau:

~~~text
src/main/java/com/acme/platform
├── enrollment
│   ├── api                 # Public module contract
│   └── internal
│       ├── domain
│       ├── application
│       │   ├── port/in
│       │   └── port/out
│       └── adapter
│           ├── persistence
│           └── event
├── catalog
│   ├── api
│   └── internal
│       ├── domain
│       ├── application
│       └── adapter
├── billing
│   ├── api
│   └── internal
│       ├── domain
│       ├── application
│       └── adapter
└── bootstrap
~~~

Mỗi module nên có:
- Public API nhỏ để module khác sử dụng.
- Domain model và use case nội bộ.
- Repository/output ports do application sở hữu.
- Adapter persistence, messaging hoặc external integration.
- Composition/wiring ở cấp ứng dụng hoặc module bootstrap được chỉ định.

Consumer chỉ nhìn thấy API công khai. Package `internal` không được module khác import. Có thể thực thi bằng Java modules, Gradle subprojects hoặc ArchUnit.

Ví dụ Gradle multi-project:

~~~text
:enrollment:api
:enrollment:domain
:enrollment:application -> :enrollment:domain
:enrollment:adapter-persistence -> :enrollment:application, :enrollment:domain
:catalog:api
:catalog:domain
:catalog:application -> :catalog:domain
:bootstrap -> các API và adapter cần để lắp ghép
~~~

Nếu không muốn nhiều Gradle subprojects, có thể bắt đầu bằng package boundary và architecture tests. Điều quan trọng là module consumer không thể tùy tiện import implementation nội bộ.

## 4. Giao tiếp giữa module trong modular monolith

Module khác nên gọi public API của module sở hữu nghiệp vụ, không truy cập repository hoặc bảng dữ liệu nội bộ.

Ví dụ Enrollment cần xác minh khóa học đang mở đăng ký. Nó gọi một port/API mà Catalog công bố:

~~~java
// catalog/api/CourseAvailability.java
package com.acme.platform.catalog.api;

import java.util.UUID;

public interface CourseAvailability {
    Availability findAvailability(UUID courseId);
}

public record Availability(
    UUID courseId,
    boolean openForEnrollment,
    long catalogVersion
) {}
~~~

Use case Enrollment chỉ phụ thuộc contract:

~~~java
public final class EnrollStudent {
    private final CourseAvailability courses;
    private final EnrollmentRepository enrollments;

    public EnrollStudent(
        CourseAvailability courses,
        EnrollmentRepository enrollments
    ) {
        this.courses = courses;
        this.enrollments = enrollments;
    }

    public EnrollmentId execute(UUID studentId, UUID courseId) {
        Availability availability = courses.findAvailability(courseId);
        if (!availability.openForEnrollment()) {
            throw new CourseNotOpenForEnrollment();
        }

        Enrollment enrollment = Enrollment.start(studentId, courseId);
        enrollments.save(enrollment);
        return enrollment.id();
    }
}
~~~

Trong monolith, implementation của CourseAvailability có thể là adapter gọi trực tiếp application query của Catalog. Đây là lời gọi trong process, không cần HTTP client hoặc serialize DTO qua mạng.

Nếu module cần phản ứng với fact đã xảy ra, có thể dùng domain/integration event nội bộ. Contract event phải thuộc API công khai, có version và semantics rõ; không phát tán entity hoặc ORM object nội bộ.

## 5. Data ownership trong modular monolith

Một database vật lý dùng chung không có nghĩa mọi module được quyền đọc/ghi mọi bảng.

Ví dụ:
- Enrollment sở hữu bảng `enrollments` và trạng thái đăng ký.
- Catalog sở hữu `courses`, `course_offerings` và chính sách mở lớp.
- Billing sở hữu `invoices`, `payments` và payment status.

Module khác lấy thông tin qua API/query contract hoặc projection được công bố. Không join trực tiếp bảng của module khác trong application code vì điều đó tạo coupling vào schema và migration của họ.

Có thể dùng cùng database và transaction manager trong monolith. Tuy nhiên cần quyết định rõ transaction boundary:
- Use case của một module thường sở hữu transaction cho dữ liệu module đó.
- Một nghiệp vụ cần atomic trên nhiều module có thể có application-level orchestrator được chỉ định rõ và cùng transaction manager; đây là coupling có chủ đích cần kiểm soát.
- Không để mọi module tùy tiện mở rộng transaction của nhau hoặc ghi bảng của nhau.
- Nếu chấp nhận eventual consistency, dùng event/outbox và xử lý duplicate.

Một schema riêng cho mỗi module có thể tăng isolation ngay cả khi cùng database server. Quyền database có thể giới hạn module chỉ ghi schema của mình.

## 6. Microservices: áp dụng Clean Architecture bên trong từng service

Khi tách thành microservices, mỗi service có một ranh giới runtime và deployment độc lập:

~~~text
Enrollment Service
├── domain
├── application
├── adapter-in
│   ├── rest
│   └── message
├── adapter-out
│   ├── persistence
│   └── catalog-client
└── bootstrap

Catalog Service
├── domain
├── application
├── adapter-in
├── adapter-out
└── bootstrap

Billing Service
├── domain
├── application
├── adapter-in
├── adapter-out
└── bootstrap
~~~

Trong Enrollment Service:
- Domain không biết HTTP, Kafka, database hoặc client của Catalog.
- Application định nghĩa port như CourseAvailability và EnrollmentRepository.
- REST/message adapters nhận request/event và gọi input port.
- HTTP client adapter triển khai output port gọi Catalog.
- Persistence adapter lưu dữ liệu Enrollment.
- Bootstrap cấu hình endpoint, credentials, connection pool và dependency injection.

Mỗi service có composition root riêng. Không tạo một composition root toàn hệ thống để khởi tạo implementation nội bộ của tất cả service trong cùng process.

## 7. Giao tiếp giữa microservices qua contract từ xa

Trong microservices, lời gọi qua boundary là network call nên có thể timeout, retry, trả lỗi một phần hoặc mất response. Application không nên phụ thuộc trực tiếp vào HTTP client cụ thể.

Port trong Enrollment:

~~~java
public interface CourseAvailability {
    Availability findAvailability(UUID courseId);
}
~~~

Adapter triển khai port:

~~~java
public final class CatalogHttpAdapter implements CourseAvailability {
    private final CatalogHttpClient client;

    public CatalogHttpAdapter(CatalogHttpClient client) {
        this.client = client;
    }

    @Override
    public Availability findAvailability(UUID courseId) {
        CatalogResponse response = client.getAvailability(courseId);
        return new Availability(
            response.courseId(),
            response.openForEnrollment(),
            response.version()
        );
    }
}
~~~

Application nhận Availability, không nhận HttpResponse, status code hoặc DTO của thư viện HTTP. Adapter ánh xạ:
- HTTP 404 thành kết quả not found theo contract.
- HTTP 429/503/timeout thành lỗi tích hợp có thể thử lại nếu semantics cho phép.
- Business rejection thành kết quả nghiệp vụ, không retry vô hạn.
- Payload không hợp lệ thành lỗi contract/protocol có thể quan sát và cảnh báo.

Contract nên có versioning, timeout budget, authentication, correlation ID và quy tắc backward compatibility. Consumer-driven contract tests giúp kiểm tra provider vẫn đáp ứng cách consumer sử dụng API.

## 8. Data ownership và transaction trong microservices

Mỗi service sở hữu database/schema của mình. Service khác không đọc trực tiếp bảng hoặc kết nối database đó, kể cả khi chúng cùng chạy trên một database server.

Một use case trong Enrollment có thể commit enrollment record trong transaction local. Sau đó Billing cần tạo invoice. Không thể dùng một transaction ACID thông thường bao trùm database của cả hai service.

Có hai hướng:
- Đồng bộ qua API nếu cần kết quả tức thời và coupling latency/availability được chấp nhận.
- Bất đồng bộ qua event/message nếu workflow có thể eventual và cần chịu partial failure.

Ví dụ workflow:
1. Enrollment tạo trạng thái `PENDING_BILLING`.
2. Cùng transaction, ghi `EnrollmentRequested` vào outbox.
3. Relay phát event.
4. Billing xử lý idempotently, tạo invoice và phát `InvoiceCreated` hoặc `InvoiceRejected`.
5. Enrollment nhận kết quả và chuyển trạng thái phù hợp.

Mỗi service chỉ commit dữ liệu thuộc mình. Workflow dài được điều phối bằng Saga/process manager hoặc event choreography; cần timeout, retry, idempotency, compensation và trạng thái chờ rõ ràng.

Không giả định publish event và commit database là một thao tác nguyên tử. Outbox/inbox giúp xử lý dual-write và duplicate delivery.

## 9. Chia sẻ code: chia sẻ contract, không chia sẻ quyền sở hữu domain

Một thư viện dùng chung có thể hữu ích cho:
- Event envelope/serialization primitives.
- Observability helpers, logging conventions.
- Stable API schema hoặc generated client.
- Primitive value type thật sự không mang policy riêng của bounded context.

Cẩn trọng với:
- Shared entity dùng chung giữa nhiều service.
- Shared repository interface gắn với một database schema.
- Thư viện `common-domain` chứa business rule của nhiều bounded context.
- DTO nội bộ được chia sẻ khiến provider không thể thay đổi độc lập.
- Shared library kéo framework/ORM vào domain/application của mọi service.

Nếu Enrollment và Billing cùng có khái niệm Money, chúng có thể có representation tương tự nhưng policy/ownership khác nhau. Chỉ trích xuất abstraction khi semantics thực sự ổn định và việc chia sẻ giảm coupling tổng thể.

## 10. Composition root và cấu hình theo cách triển khai

Trong modular monolith, bootstrap có thể lắp ghép các module trong cùng process:

~~~java
@Bean
CourseAvailability courseAvailability(CatalogQuery catalogQuery) {
    return new InProcessCourseAvailabilityAdapter(catalogQuery);
}
~~~

Trong microservices, composition root của Enrollment lắp ghép HTTP adapter:

~~~java
@Bean
CourseAvailability courseAvailability(CatalogHttpClient client) {
    return new CatalogHttpAdapter(client);
}
~~~

Use case EnrollStudent không cần thay đổi chỉ vì cách triển khai port đổi từ in-process sang HTTP. Tuy nhiên semantics của port phải thể hiện rõ timeout, freshness và lỗi tích hợp; không được giả định remote call có độ tin cậy như gọi hàm trong process.

Cấu hình môi trường (endpoint, credentials, retry budget, pool size) nằm ở bootstrap/infrastructure. Không hard-code địa chỉ service hoặc secret trong use case.

## 11. Kiểm thử theo ranh giới

Một bộ kiểm thử phù hợp gồm nhiều lớp:

| Loại test | Modular monolith | Microservices |
| --- | --- | --- |
| Domain/unit | Entity, policy và invariant của từng module | Entity, policy và invariant của từng service |
| Use case | Fake các port nội bộ; kiểm tra orchestration | Fake HTTP/message output ports; kiểm tra orchestration |
| Architecture | Không import package internal module khác; không cycle | Dependency Rule bên trong từng service |
| Adapter integration | SQL mapping, transaction và event adapter | Database, HTTP client, broker adapter |
| Contract | Public module API/event schema | Consumer/provider API và event contracts |
| End-to-end | Luồng qua các module trong process | Luồng qua nhiều service và network |

### Architecture test cho modular monolith

Với ArchUnit, có thể cấm module Enrollment phụ thuộc implementation nội bộ của Catalog:

~~~java
@ArchTest
static final ArchRule enrollment_must_not_depend_on_catalog_internal =
    noClasses()
        .that().resideInAPackage("..enrollment..")
        .should().dependOnClassesThat()
        .resideInAPackage("..catalog.internal..");
~~~

Test này bảo vệ public module boundary. Có thể thêm rule cấm module truy cập persistence package của module khác và cấm dependency cycle giữa module.

### Test cho microservice adapter

Use case test dùng fake port để kiểm business decision; adapter test dùng mock HTTP server để kiểm:
- Request path, method, headers và authentication.
- Timeout, 404, 429, 503 và payload lỗi được ánh xạ đúng.
- Response version/contract được parse đúng.
- Retry chỉ xảy ra với lỗi transient và không lặp side effect không idempotent.

Consumer/provider contract tests kiểm tra schema và semantics API/event. End-to-end tests chỉ nên bao phủ một số workflow quan trọng vì chi phí và độ dễ lỗi cao hơn.

## 12. Khi nào nên chọn modular monolith, khi nào cần microservices?

Modular monolith phù hợp khi:
- Team còn nhỏ hoặc chưa có nhu cầu deploy độc lập.
- Nghiệp vụ cần transaction mạnh giữa nhiều module.
- Latency nội bộ thấp và vận hành đơn giản là ưu tiên.
- Ranh giới domain đã rõ nhưng năng lực vận hành phân tán chưa sẵn sàng.

Microservices phù hợp khi:
- Một bounded context cần scale/deploy độc lập.
- Team có ownership và vòng đời phát hành riêng.
- Có yêu cầu cách ly failure, security hoặc data residency.
- Tổ chức có năng lực vận hành observability, automation, messaging và incident response.

Không tách service chỉ vì package lớn hoặc muốn dùng công nghệ khác. Phân tách process làm xuất hiện network failure, eventual consistency, versioned contract và chi phí vận hành. Hãy có lý do đo được.

Một lộ trình an toàn thường là:
1. Làm rõ bounded context và ownership trong modular monolith.
2. Tạo public module API và cấm truy cập internal package.
3. Tách schema/data ownership và loại bỏ cross-module table access.
4. Đo tải, release coupling và nhu cầu isolation.
5. Khi có lý do, trích xuất một module thành service qua API/event contract.
6. Thay in-process adapter bằng remote adapter, giữ use case/domain ổn định.
7. Bổ sung outbox/inbox, resilience, contract và operational tests.

## 13. Anti-pattern và checklist

| Anti-pattern | Hệ quả | Cách điều chỉnh |
| --- | --- | --- |
| Modular monolith nhưng mọi module truy cập mọi bảng | Coupling schema, migration dễ vỡ | Data ownership và public API |
| Module gọi trực tiếp implementation nội bộ | Boundary chỉ tồn tại trên sơ đồ | ArchUnit/module compile rules |
| Microservice dùng chung database như một schema chung | Deploy độc lập giả tạo | Mỗi service sở hữu dữ liệu |
| Tách service nhưng giữ shared domain model | Version coupling và release coupling | Contract rõ, model riêng theo bounded context |
| Remote call được xử lý như hàm local | Timeout/partial failure không được quản lý | Timeout, error mapping, retry budget |
| Dùng distributed transaction cho mọi workflow | Khó vận hành, coupling cao | Local transaction + outbox/Saga |
| Một composition root khởi tạo tất cả service | Deployment boundary bị phá | Bootstrap riêng từng service |
| End-to-end test thay mọi loại test | Chậm và khó chẩn đoán | Unit, architecture, integration, contract |
| Chia microservices quá sớm | Tăng chi phí vận hành trước khi cần | Bắt đầu bằng module boundary |

Checklist review:
- Mỗi module/service có domain và use case ownership rõ?
- Dependency source code có hướng vào trong?
- Module khác chỉ dùng public API, không import internal?
- Mỗi service có database/data ownership riêng?
- Cross-boundary call có contract, timeout và error mapping?
- Transaction boundary có được xác định theo ownership?
- Workflow liên service có outbox/inbox, idempotency và recovery?
- Composition root có đúng phạm vi deployment?
- Architecture, adapter, contract và workflow tests có đủ?
- Có lý do kinh doanh/vận hành đo được cho mỗi service tách riêng?

## 14. Tổng kết

Clean Architecture không chỉ dành cho microservices. Trong modular monolith, nó giúp từng module giữ domain/application độc lập và giao tiếp qua public API trong process. Trong microservices, mỗi service áp dụng cùng Dependency Rule bên trong, còn giao tiếp qua contract từ xa hoặc message với timeout, versioning và partial failure.

Khác biệt lớn nhất không nằm ở tên các layer mà ở **ranh giới runtime, data ownership và consistency model**. Modular monolith có thể dùng chung process và database nhưng vẫn cần module boundary nghiêm túc. Microservices cần ownership dữ liệu độc lập và workflow phân tán có khả năng phục hồi.

**Hãy làm rõ module boundary trước; chỉ chuyển nó thành network boundary khi nhu cầu triển khai, scale hoặc isolation đủ mạnh.**
