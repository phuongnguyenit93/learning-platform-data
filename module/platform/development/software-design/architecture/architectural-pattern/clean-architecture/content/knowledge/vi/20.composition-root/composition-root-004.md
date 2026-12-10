# Cấu hình Dependency Injection Container mà không đưa container vào use case

## Mục tiêu học tập

Hoàn thành bài học, người học có thể:

1. Giải thích vai trò của **Composition Root** và phân biệt **Dependency Injection (DI)**, **Inversion of Control (IoC)**, **Dependency Inversion Principle (DIP)** với việc sử dụng một **DI container**.
2. Giữ **entity, use case, input boundary và output port** độc lập khỏi Spring, Guice, Jakarta CDI hay framework tương tự, trong khi vẫn dùng container để khởi tạo và nối dependency ở vòng ngoài.
3. Viết một use case Java thuần nhận repository port, ID generator và clock bằng constructor; đăng ký các thành phần đó qua Spring **@Configuration/@Bean** thay vì gắn @Service/@Autowired vào use case.
4. Chọn implementation theo môi trường mà không tạo câu lệnh if/else dựa vào Spring profile trong core; xử lý khi có nhiều bean, scope, vòng phụ thuộc và thiếu cấu hình.
5. Thiết kế transaction decorator ở vòng ngoài, phân biệt **tạo object**, **gọi qua proxy**, **flush** và **commit**, không dùng annotation transaction như một phép màu.
6. Kiểm thử riêng business policy, composition root và infrastructure, đồng thời bảo vệ **Dependency Rule** bằng ràng buộc build/module hoặc architecture test.

## 1. Bức tranh lớn: container không phải trung tâm ứng dụng

Trong Clean Architecture, lõi gồm **chính sách nghiệp vụ** (entities, value objects, use cases) và các **hợp đồng** mà ứng dụng cần để tương tác bên ngoài. Framework và hạ tầng hỗ trợ đưa những chính sách đó vào vận hành. Khi xây một ứng dụng dùng Spring Boot, container thường tạo controller, repository adapter, service tích hợp và các đối tượng use case; điều đó không có nghĩa use case phải biết Spring.

Một lỗi thiết kế phổ biến:

~~~java
// Thiết kế không phù hợp với mục tiêu cô lập chặt.
@org.springframework.stereotype.Service
public class OpenSupportRequest {
    @org.springframework.beans.factory.annotation.Autowired
    private org.springframework.jdbc.core.JdbcTemplate jdbc;

    public void execute(String customerId, String subject) {
        jdbc.update("INSERT INTO ...", customerId, subject);
    }
}
~~~

Code ít dòng nhưng đã trộn ba mối quan tâm:

- **Use case** đáng lẽ diễn đạt ý định mở yêu cầu hỗ trợ.
- **Spring container** quyết định cách cấp dependency.
- **JDBC/SQL** quyết định cách lưu dữ liệu.

Nếu muốn chạy cùng use case từ CLI, kiểm thử không cần context, thay database hoặc chuyển khỏi Spring, logic bên trong phải sửa. Chuyển JdbcTemplate thành JpaRepository không khắc phục hướng phụ thuộc; use case vẫn biết công nghệ lưu trữ.

### Thiết kế mục tiêu

~~~mermaid
flowchart LR
    HTTP["Spring MVC Controller"] --> IN["OpenSupportRequestInputBoundary"]
    IN -.->|implemented by| UC["OpenSupportRequest"]
    UC --> DOMAIN["SupportRequest Domain"]
    UC --> STORE["SupportRequestStore port"]
    UC --> ID["RequestIdSource port"]
    UC --> CLOCK["java.time.Clock"]
    JDBC["JdbcSupportRequestStore"] -.->|implements| STORE
    JDBC --> DB[("Database")]
    UUID["UuidRequestIdSource"] -.->|implements| ID
    BOOT["Composition Root - Spring @Configuration"] --> HTTP
    BOOT --> UC
    BOOT --> JDBC
    BOOT --> UUID
    BOOT --> CLOCK
~~~

Sơ đồ thể hiện **phụ thuộc mã nguồn/khả năng cấu hình**, không phải mọi mũi tên đều là lời gọi runtime. Use case **không import Spring**, nhưng một Spring @Bean ở bootstrap có thể tạo use case bằng constructor và cung cấp các implementation của port.

**Quy tắc trọng tâm:** use case được phép phụ thuộc vào **abstraction mà vòng trong sở hữu** và giá trị JDK phù hợp; **composition root** mới phụ thuộc concrete adapters và container.

## 2. DI, IoC, DIP và DI Container không phải một khái niệm

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Dependency Injection** | Đối tượng nhận dependency từ bên ngoài thay vì tự tạo hoặc đi tìm | new OpenSupportRequest(store, ids, clock) |
| **Inversion of Control** | Việc điều phối tạo/chạy các thành phần được giao cho cơ chế bên ngoài | Container gọi factory @Bean |
| **Dependency Inversion Principle** | Chính sách cấp cao không phụ thuộc chi tiết cấp thấp; cả hai hướng về abstraction thích hợp | OpenSupportRequest biết SupportRequestStore, không biết JdbcSupportRequestStore |
| **DI Container** | Phần mềm giúp đăng ký, xây, nối và quản lý vòng đời các bean | Spring ApplicationContext |
| **Composition Root** | Điểm của ứng dụng nơi **toàn bộ object graph được lắp ghép** | Bootstrap @Configuration và entry point |

**DI vẫn hoạt động mà không có container.** Ví dụ:

~~~java
// Pseudocode tạo object thủ công ở entry point.
var store = new JdbcSupportRequestStore(jdbcTemplate);
var idSource = new UuidRequestIdSource();
var useCase = new OpenSupportRequest(
        store, idSource, java.time.Clock.systemUTC()
);
~~~

Container chỉ tự động hóa công việc lắp ghép và quản lý lifecycle. Nó **không tự động tạo ra Dependency Inversion**: nếu use case import JdbcSupportRequestStore rồi gọi new JdbcSupportRequestStore(...), dù Spring inject thêm vài bean khác, core vẫn phụ thuộc hạ tầng.

Ngược lại, chỉ có interface cũng **chưa chắc** đúng: một interface nằm trong application nhưng trả kiểu Spring ResponseEntity, Spring Data Page hoặc JPA EntityManager vẫn rò chi tiết vòng ngoài.

### Composition Root có thể là nhiều file nhưng là một trách nhiệm

Trong ứng dụng lớn, phần lắp ghép được chia thành nhiều **@Configuration class, module registrar, service provider** hay hàm factory. Chúng cùng tạo thành composition root của **một tiến trình/entry point**. Không nhất thiết mọi @Bean phải nằm trong một file dài hàng nghìn dòng.

Một ứng dụng có thể có **nhiều composition root**: web server, background worker, CLI và migration tool. Mỗi entry point có thể sử dụng những adapter khác nhau nhưng tái sử dụng domain/use case mà không thay chính sách.

## 3. Nhìn hướng phụ thuộc, không chỉ nơi runtime tạo object

~~~text
domain/
  SupportRequest
  RequestStatus

application/
  OpenSupportRequest
  OpenSupportRequestInputBoundary
  SupportRequestStore
  RequestIdSource

adapters/
  http/OpenSupportRequestController
  http/OpenSupportRequestHttpPresenter
  persistence/JdbcSupportRequestStore
  persistence/InMemorySupportRequestStore
  identifiers/UuidRequestIdSource

bootstrap/
  SupportRequestCoreConfiguration
  SupportRequestAdapterConfiguration
  ApplicationMain
~~~

Quan hệ import được kỳ vọng:

~~~text
domain              -> JDK, kiểu miền khác
application         -> domain, JDK
adapters/http       -> application (+ framework HTTP)
adapters/persistence-> application/domain (+ JDBC/ORM)
adapters/identifiers-> application (+ UUID/JDK)
bootstrap           -> application + adapters (+ Spring)
~~~

**Domain và application không import bootstrap, ApplicationContext, BeanFactory, JdbcTemplate, Spring annotations hoặc adapter concrete.**

Hãy phân biệt:

1. **Runtime call:** OpenSupportRequest gọi SupportRequestStore.saveNew(...), cuối cùng có thể chạy JDBC.
2. **Source dependency:** OpenSupportRequest import SupportRequestStore interface thuộc application; JdbcSupportRequestStore import chính interface này và domain model.
3. **Object creation:** bootstrap tạo hai object và truyền implementation JDBC vào constructor.

Một lời gọi tới interface do vòng trong sở hữu không vi phạm Dependency Rule, dù implementation thực nằm ở vòng ngoài.

## 4. Ví dụ xuyên suốt: mở yêu cầu hỗ trợ

Ứng dụng có use case **OpenSupportRequest**: khách hàng đã đăng nhập mở một yêu cầu hỗ trợ với tiêu đề ngắn. Chính sách **giả định của bài học**:

1. Chỉ principal đã xác thực được mở yêu cầu; customerId không được lấy từ JSON body tự khai.
2. Tiêu đề không được rỗng, sau khi trim phải có từ **5 đến 120 ký tự** (ví dụ minh họa dùng độ dài String của Java).
3. Yêu cầu mới luôn mang trạng thái **OPEN**, không nhận status do client chỉ định.
4. ID yêu cầu được cấp bởi năng lực tạo ID; thời điểm tạo đến từ một clock do ứng dụng cấu hình.
5. Yêu cầu phải được lưu thành công; nếu database không commit, không trả kết quả như thể đã mở thành công.
6. Những trách nhiệm email/thông báo hay SLA có thể bổ sung sau qua port và một cơ chế nhất quán phù hợp, **không gọi SDK trực tiếp trong use case**.

Ví dụ có một repository port, một ID generator port và một Clock. Ba dependency đủ để thấy lợi ích của constructor injection, deterministic tests và wiring theo môi trường. Các giá trị được chọn phục vụ bài học, không phải quy định chung cho mọi nền tảng hỗ trợ khách hàng.

### Đường đi của một request

~~~mermaid
sequenceDiagram
    participant Client
    participant Controller as HTTP Controller
    participant UseCase as OpenSupportRequest
    participant Store as SupportRequestStore
    participant DB as Database
    Client->>Controller: POST /support-requests + JWT + subject
    Note over Controller: Auth middleware đã xác minh principal
    Controller->>UseCase: open(command từ principal/body)
    UseCase->>UseCase: Domain factory + ID + Clock
    UseCase->>Store: saveNew(request)
    Store->>DB: INSERT (transaction)
    DB-->>Store: Commit theo boundary
    Store-->>UseCase: Hoàn tất
    UseCase-->>Controller: OpenSupportRequestOutput
    Controller-->>Client: 201 Created + body/location
~~~

Sơ đồ giả định **một thao tác ghi mà port chỉ hoàn tất khi transaction thực tế đã hoàn tất**. Khi use case có nhiều thao tác và outer transaction bao trùm, cần bổ sung decorator/transaction boundary để không báo thành công trước commit cuối; ta sẽ xét ở phần sau.

## 5. Domain entity thuần Java

Thay vì dùng @Entity hoặc kế thừa một base class ORM, entity thể hiện ý nghĩa nghiệp vụ bằng constructor/factory và method thuần.

~~~java
// domain/RequestStatus.java
package example.domain;

public enum RequestStatus {
    OPEN,
    CLOSED
}
~~~

~~~java
// domain/SupportRequest.java
package example.domain;

import java.time.Instant;
import java.util.Objects;

public final class SupportRequest {
    private final String id;
    private final String customerId;
    private final String subject;
    private final Instant openedAt;
    private final RequestStatus status;

    private SupportRequest(
            String id, String customerId, String subject,
            Instant openedAt, RequestStatus status
    ) {
        if (id == null || id.isBlank()
                || customerId == null || customerId.isBlank()) {
            throw new IllegalArgumentException(
                    "INVALID_REQUEST_IDENTITY"
            );
        }
        Objects.requireNonNull(openedAt);
        Objects.requireNonNull(status);
        if (subject == null) {
            throw new IllegalArgumentException(
                    "INVALID_REQUEST_SUBJECT"
            );
        }
        String normalized = subject.trim();
        if (normalized.length() < 5
                || normalized.length() > 120) {
            throw new IllegalArgumentException(
                    "INVALID_REQUEST_SUBJECT"
            );
        }
        this.id = id;
        this.customerId = customerId;
        this.subject = normalized;
        this.openedAt = openedAt;
        this.status = status;
    }

    public static SupportRequest open(
            String id, String customerId,
            String subject, Instant openedAt
    ) {
        return new SupportRequest(
            id, customerId, subject, openedAt,
            RequestStatus.OPEN
        );
    }

    public String id() { return id; }
    public String customerId() { return customerId; }
    public String subject() { return subject; }
    public Instant openedAt() { return openedAt; }
    public RequestStatus status() { return status; }
}
~~~

**Tại sao không đặt @Entity ở đây?** Với mục tiêu cô lập chặt, SupportRequest là model nghiệp vụ, không cần constructor rỗng cho JPA, không biết cột của database và không muốn bị lazy proxy/dirty checking chi phối.

**Tại sao không đặt @JsonProperty ở đây?** Tên trường của JSON public API có thể thay đổi theo version; domain không nên phải sửa chỉ vì bên ngoài dùng snake_case hoặc một message contract khác.

Trong sản phẩm thật, yêu cầu Unicode có thể được tính theo code point/grapheme cluster thay vì String.length() (UTF-16 code units), tùy quy tắc sản phẩm. Việc kiểm tra tiêu đề phải có **một định nghĩa rõ**, không tùy tiện khác nhau giữa domain và database.

### Kết quả miền khác output HTTP

Ở đây SupportRequest giữ id, customerId, subject, openedAt và status. Một output API có thể chỉ cho client xem **requestId, status, createdAt**; không cần serialize toàn bộ entity. Dữ liệu nào được phép công bố do use case/response contract xác định; cách biểu diễn JSON thuộc presenter/HTTP adapter.

## 6. Port và use case thuần không biết container

### 6.1. Repository port do application sở hữu

~~~java
// application/SupportRequestStore.java
package example.application;

import example.domain.SupportRequest;

public interface SupportRequestStore {
    // Khi trả về bình thường, thao tác phải đáp ứng
    // hậu điều kiện lưu/commit theo contract của entry point.
    void saveNew(SupportRequest request);
}
~~~

Repository port không kế thừa JpaRepository, CrudRepository hoặc MongoRepository. Nó định nghĩa đúng khả năng mà use case cần: lưu một yêu cầu mới. Nếu ID trùng, lưu thất bại hoặc có transaction conflict, adapter phải xử lý rõ, không giả thành save thành công.

### 6.2. ID source là một port nhỏ

~~~java
// application/RequestIdSource.java
package example.application;

public interface RequestIdSource {
    String nextId();
}
~~~

Không phải mọi dependency đều cần interface. Clock trong java.time của JDK đã là một abstraction phù hợp cho việc lấy thời gian có kiểm soát; use case có thể nhận Clock mà không rò framework. RequestIdSource là interface riêng vì cách cấp ID có thể đổi: UUID, ULID hoặc sequence do một hệ thống khác cấp.

### 6.3. Input/Output contract của use case

~~~java
// application/OpenSupportRequestCommand.java
package example.application;

public record OpenSupportRequestCommand(
    String authenticatedCustomerId,
    String subject
) {}
~~~

~~~java
// application/OpenSupportRequestOutput.java
package example.application;

import java.time.Instant;

public record OpenSupportRequestOutput(
    String requestId,
    Instant openedAt
) {}
~~~

~~~java
// application/OpenSupportRequestInputBoundary.java
package example.application;

public interface OpenSupportRequestInputBoundary {
    OpenSupportRequestOutput open(
        OpenSupportRequestCommand command
    );
}
~~~

Đây là các kiểu thuần của application, không dùng HttpServletRequest, Principal của Spring Security, ResponseEntity hoặc JsonNode. “Đã xác thực” trong tên trường mang nghĩa **input adapter phải cung cấp từ principal tin cậy**, không phải một lời đảm bảo do kiểu String tự tạo ra. Nếu một kênh gọi khác, kênh đó phải có cách cung cấp actor đáng tin cậy.

### 6.4. Use case nhận dependency bằng constructor

~~~java
// application/OpenSupportRequest.java
package example.application;

import example.domain.SupportRequest;
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;

public final class OpenSupportRequest
        implements OpenSupportRequestInputBoundary {

    private final SupportRequestStore store;
    private final RequestIdSource ids;
    private final Clock clock;

    public OpenSupportRequest(
            SupportRequestStore store,
            RequestIdSource ids,
            Clock clock
    ) {
        this.store = Objects.requireNonNull(store);
        this.ids = Objects.requireNonNull(ids);
        this.clock = Objects.requireNonNull(clock);
    }

    @Override
    public OpenSupportRequestOutput open(
            OpenSupportRequestCommand command
    ) {
        Objects.requireNonNull(command);
        String requestId = ids.nextId();
        Instant now = clock.instant();

        SupportRequest request = SupportRequest.open(
            requestId,
            command.authenticatedCustomerId(),
            command.subject(),
            now
        );
        store.saveNew(request);
        return new OpenSupportRequestOutput(
            request.id(), request.openedAt()
        );
    }
}
~~~

**Không có @Service, @Component, @Autowired, @Transactional hay ApplicationContext.** Use case chỉ biết ba dependency đã xuất hiện tường minh trong constructor. Nó có thể được tạo từ Spring @Bean, một test bằng fake, CLI hoặc framework khác.

### Vì sao constructor injection là lựa chọn tốt ở đây?

| Cách cấp dependency | Vấn đề/lợi ích | Đánh giá cho use case |
| --- | --- | --- |
| **Constructor injection** | Mọi dependency bắt buộc hiện rõ; có thể kiểm tra null | Phù hợp |
| **Setter injection** | Object có thể ở trạng thái thiếu dependency hoặc bị thay runtime | Chỉ nên dùng nếu tùy chọn/cấu hình có lý do |
| **Field @Autowired** | Dependency ẩn trong framework; khó new thủ công | Không phù hợp với core cô lập chặt |
| **ApplicationContext.getBean(...)** | Service locator, giấu dependency và tạo runtime coupling | Tránh trong use case |
| **new JdbcSupportRequestStore(...)** bên trong use case | Chính sách phụ thuộc implementation và DB | Vi phạm Dependency Inversion |
| **Static singleton/global variable** | Dễ chia sẻ state và khó thay thế khi test | Tránh cho dependency có lifecycle |

Việc use case **final** và không chứa state theo request giúp nó có thể được dùng chung cho nhiều lời gọi; repository adapter, ID source và Clock cũng cần có tính an toàn tương ứng khi cấu hình singleton. Tránh lưu principal/subject hiện tại vào field của singleton use case.

### Ràng buộc không thể được container giải quyết thay domain

Domain factory kiểm tra tiêu đề và identity. Container chỉ tạo object phù hợp, **không tự cấp quyền**, không kiểm tra logic nghiệp vụ, không thay thế transaction consistency. Nếu một controller lấy authenticatedCustomerId từ body của client rồi truyền vào command, use case vẫn có nguy cơ nhận thông tin mạo danh. Điều đó phải được chặn ở inbound adapter và authorization policy tương ứng.

## 7. Các implementation ở vòng ngoài

Ta chuẩn bị hai repository adapter để có thể lựa chọn qua cấu hình: một bản in-memory cho thực hành/local và một bản JDBC cho môi trường dùng database. **Cả hai đều triển khai cùng SupportRequestStore** và không xuất hiện trong source code của use case.

### 7.1. ID generator sử dụng UUID

~~~java
// adapters/identifiers/UuidRequestIdSource.java
package example.adapters.identifiers;

import example.application.RequestIdSource;
import java.util.UUID;

public final class UuidRequestIdSource
        implements RequestIdSource {
    @Override
    public String nextId() {
        return UUID.randomUUID().toString();
    }
}
~~~

Một project khác có thể đổi thành ULID hoặc dịch vụ cấp số thứ tự mà không sửa use case. Nếu ID có định dạng nghiệp vụ quan trọng, nên tạo **RequestId value object**, validate ở domain và thể hiện quy tắc đó trong port. UUID ở đây là lựa chọn kỹ thuật của ví dụ, không phải yêu cầu của Clean Architecture.

### 7.2. Repository in-memory cho học tập và test

~~~java
// adapters/persistence/InMemorySupportRequestStore.java
package example.adapters.persistence;

import example.application.SupportRequestStore;
import example.domain.SupportRequest;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

public final class InMemorySupportRequestStore
        implements SupportRequestStore {
    private final Map<String, SupportRequest> data =
        new ConcurrentHashMap<>();

    @Override
    public void saveNew(SupportRequest request) {
        if (data.putIfAbsent(request.id(), request) != null) {
            throw new IllegalStateException(
                "DUPLICATE_SUPPORT_REQUEST_ID"
            );
        }
    }

    public int savedCount() {
        return data.size();
    }
}
~~~

Adapter này chủ động dùng **putIfAbsent** để tránh ghi đè một yêu cầu đã có cùng ID khi nhiều luồng gọi đồng thời. Nó không có độ bền qua restart, không hỗ trợ transaction, không thể thay database production chỉ vì cùng implements interface.

Hợp đồng **saveNew** cần được hiểu đúng: nếu một use case đòi độ bền, một in-memory fake không cung cấp bảo đảm tương đương về hạ tầng. Chúng có thể chia sẻ **ý nghĩa method** để phục vụ unit test, nhưng không hoàn toàn hoán đổi ở môi trường đòi độ bền.

### 7.3. Repository JDBC cho lưu trữ thật

~~~sql
-- Schema minh họa cho một database SQL hỗ trợ
-- kiểu timestamp with time zone.
CREATE TABLE support_requests (
    id VARCHAR(64) PRIMARY KEY,
    customer_id VARCHAR(64) NOT NULL,
    subject VARCHAR(120) NOT NULL,
    opened_at TIMESTAMP WITH TIME ZONE NOT NULL,
    status VARCHAR(24) NOT NULL,
    CONSTRAINT ck_support_request_status
        CHECK (status IN ('OPEN', 'CLOSED'))
);

CREATE INDEX idx_support_requests_customer
ON support_requests (customer_id, opened_at);
~~~

~~~java
// adapters/persistence/JdbcSupportRequestStore.java
package example.adapters.persistence;

import example.application.SupportRequestStore;
import example.domain.SupportRequest;
import org.springframework.jdbc.core.JdbcTemplate;

import java.sql.Timestamp;
import java.util.Objects;

public final class JdbcSupportRequestStore
        implements SupportRequestStore {

    private final JdbcTemplate jdbc;

    public JdbcSupportRequestStore(JdbcTemplate jdbc) {
        this.jdbc = Objects.requireNonNull(jdbc);
    }

    @Override
    public void saveNew(SupportRequest request) {
        int changed = jdbc.update(
            "INSERT INTO support_requests " +
            "(id, customer_id, subject, opened_at, status) " +
            "VALUES (?, ?, ?, ?, ?)",
            request.id(),
            request.customerId(),
            request.subject(),
            Timestamp.from(request.openedAt()),
            request.status().name()
        );
        if (changed != 1) {
            throw new IllegalStateException(
                "UNEXPECTED_INSERT_RESULT"
            );
        }
    }
}
~~~

Lớp JDBC được phép import JdbcTemplate và Timestamp vì nó nằm ở vòng ngoài. Use case không biết table, column, INSERT, connection pool hay transaction manager. Dùng placeholder thay vì nối chuỗi input vào SQL để chống SQL injection.

**Lưu ý kỹ thuật:**

- SQL dialect và kiểu timestamp phụ thuộc DBMS/driver; cần kiểm thử round-trip **Instant ↔ timestamp**, precision và timezone trên database thực.
- Database constraint giữ id duy nhất và hạn chế trạng thái lưu trữ; domain factory vẫn chịu trách nhiệm quy tắc tạo yêu cầu mới.
- Các exception do JDBC/DB phát sinh cần được phân loại ở adapter/outer boundary, không trả raw SQL hoặc stack trace cho client.
- Trong hệ thống thật, cần migration, quyền DB tối thiểu, connection pool, metrics và cấu hình timeout phù hợp.
- Việc INSERT là một statement chưa tự chứng minh **transaction bao trùm mọi bước của use case** đã commit; phần transaction decorator sẽ phân tích riêng.

### Khi dùng JPA thay JDBC

Một adapter JPA có thể có class **SupportRequestJpaRow @Entity** riêng và mapper từ domain SupportRequest sang row. Entity domain không cần @Id/@Column/@Version. Repository adapter implements SupportRequestStore bằng EntityManager hoặc Spring Data repository **ở package infrastructure**. Việc chọn JDBC hay JPA làm thay đổi implementation, không đổi chữ ký của OpenSupportRequest.

## 8. Spring @Configuration/@Bean là Composition Root, không phải use case

Ta dùng **factory method @Bean** để đăng ký object thuần. Annotation xuất hiện ở module bootstrap, không nằm trên OpenSupportRequest.

~~~java
// bootstrap/SupportRequestConfiguration.java
package example.bootstrap;

import example.application.OpenSupportRequest;
import example.application.OpenSupportRequestInputBoundary;
import example.application.RequestIdSource;
import example.application.SupportRequestStore;
import example.adapters.identifiers.UuidRequestIdSource;
import example.adapters.http.OpenSupportRequestController;

import java.time.Clock;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class SupportRequestConfiguration {
    @Bean
    public Clock applicationClock() {
        return Clock.systemUTC();
    }

    @Bean
    public RequestIdSource requestIdSource() {
        return new UuidRequestIdSource();
    }

    @Bean
    public OpenSupportRequestInputBoundary openSupportRequest(
            SupportRequestStore store,
            RequestIdSource ids,
            Clock clock
    ) {
        return new OpenSupportRequest(store, ids, clock);
    }

    @Bean
    public OpenSupportRequestController openSupportRequestController(
            OpenSupportRequestInputBoundary useCase
    ) {
        return new OpenSupportRequestController(useCase);
    }
}
~~~

**Cách Spring nối dependency trong ví dụ:**

1. Container tìm bean có kiểu SupportRequestStore.
2. Tìm bean RequestIdSource và Clock.
3. Gọi factory method openSupportRequest(...) bằng các dependency đó.
4. Một instance OpenSupportRequest thuần được tạo và đăng ký dưới kiểu OpenSupportRequestInputBoundary.
5. Controller nhận input boundary tương ứng; nó không cần biết constructor của JDBC adapter.

**Quan trọng về @Configuration(proxyBeanMethods = false):** ví dụ dùng tham số của @Bean method để nhận dependency, **không** tự gọi một @Bean method khác để lấy object. Với proxyBeanMethods=false, gọi trực tiếp một factory method như phương thức Java thông thường có thể tạo object mới ngoài quy trình tra cứu bean của container. Thực hành an toàn là **wiring qua tham số và kiểu bean**, không tự gọi @Bean methods để “tận dụng lại”.

### Vì sao @Bean tốt hơn @Service trên use case khi yêu cầu cô lập chặt?

Nếu gắn @Service vào OpenSupportRequest, application phải import Spring stereotype. Với @Bean ở bootstrap, Spring vẫn quản lý OpenSupportRequest **mà code của class đó chỉ dùng JDK và interface ứng dụng**.

Không cần tạo một AdapterOpenSupportRequest hoặc SpringOpenSupportRequest chỉ để lấy bean nếu constructor injection thuần đã đủ. Cùng một class use case được tạo trực tiếp ở unit test và được container tạo ở runtime.

## 9. Chọn repository implementation theo môi trường

Composition root có thể **đổi implementation**, chứ use case không tự chọn. Với Spring, @Profile là một cách khai báo lựa chọn này.

~~~java
// bootstrap/SupportRequestStoreConfiguration.java
package example.bootstrap;

import example.application.SupportRequestStore;
import example.adapters.persistence
    .InMemorySupportRequestStore;
import example.adapters.persistence
    .JdbcSupportRequestStore;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;
import org.springframework.jdbc.core.JdbcTemplate;

@Configuration(proxyBeanMethods = false)
public class SupportRequestStoreConfiguration {
    @Bean
    @Profile("local")
    public SupportRequestStore localSupportRequestStore() {
        return new InMemorySupportRequestStore();
    }

    @Bean
    @Profile("production")
    public SupportRequestStore jdbcSupportRequestStore(
            JdbcTemplate jdbcTemplate
    ) {
        return new JdbcSupportRequestStore(jdbcTemplate);
    }
}
~~~

Ví dụ giả định:

- Profile **local** cung cấp in-memory store.
- Profile **production** cung cấp JDBC store, và Spring Boot/JDBC infrastructure đã cấu hình DataSource và JdbcTemplate.
- **Chỉ một profile phù hợp được kích hoạt** cho ứng dụng này.

Nếu không có bean SupportRequestStore vì profile chưa được chọn, ứng dụng **nên fail fast khi startup** thay vì âm thầm tạo in-memory store trong production. Nếu đồng thời bật local và production, sẽ có hai bean cùng type, gây ambiguous injection trừ khi có quy tắc chọn rõ. Không coi @Profile là cơ chế ngăn truy cập trái phép; việc kích hoạt profile phải do quá trình triển khai được kiểm soát.

**Không nên viết trong core:**

~~~java
// Sai hướng: use case biết môi trường và concrete adapter.
if (System.getenv("SPRING_PROFILES_ACTIVE").equals("production")) {
    store = new JdbcSupportRequestStore(...);
} else {
    store = new InMemorySupportRequestStore();
}
~~~

Ngoài rủi ro null, đoạn code bắt application import adapter và tự chọn công nghệ. Đổi config môi trường thành constructor injection ở composition root sẽ giải quyết đúng vấn đề.

### 9.1. Khi có nhiều implementation cùng hợp lệ

Giả sử hệ thống thật có **hai implementation SupportRequestStore** (database chính và một nguồn dự phòng) hoặc hai clock phục vụ audit và application. Injection theo type không còn xác định duy nhất.

Các lựa chọn ở composition root:

- Dùng bean name với @Qualifier trên **tham số factory**, không thêm qualifier vào constructor use case.
- Dùng @Primary ở bean cấu hình khi muốn một implementation mặc định có chủ đích.
- Định nghĩa **hai port khác nhau** nếu semantics thật sự khác nhau, ví dụ SupportRequestWriter và SupportRequestSearch; đừng dùng cùng interface chỉ vì cùng thao tác dữ liệu.
- Dùng một **router/decorator adapter** khi cần fallback theo circuit breaker hoặc tenancy; core vẫn nhận một port.

Ví dụ qualifier:

~~~java
// Fragment thay thế tham số trong @Bean factory ở bootstrap.
@Bean
public OpenSupportRequestInputBoundary openSupportRequest(
        @org.springframework.beans.factory.annotation.Qualifier(
            "primarySupportRequestStore"
        ) SupportRequestStore store,
        RequestIdSource ids,
        Clock clock
) {
    return new OpenSupportRequest(store, ids, clock);
}
~~~

Đây là **fragment cấu hình thay thế**, giả định bean name primarySupportRequestStore đã được đăng ký. Nếu dùng fragment này thì không khai báo song song cùng @Bean openSupportRequest với đoạn cấu hình gốc. @Qualifier vẫn ở bootstrap, không nằm trong OpenSupportRequest.

### 9.2. Không tự tạo singleton tĩnh trong use case

~~~java
// Không nên: địa chỉ kỹ thuật bị cố định trong core.
private static final SupportRequestStore STORE =
    new JdbcSupportRequestStore(...);
~~~

Static global khiến test khó thay dependency, khó phân chia các môi trường và dễ chia sẻ state không mong muốn. Composition root chịu trách nhiệm lifetime; use case chỉ cần constructor và hành vi.

## 10. HTTP controller được container khởi tạo nhưng vẫn là adapter

Spring MVC controller sử dụng input boundary và presenter để trả HTTP. Annotation Spring được đặt ngay ở controller vì **đây là lớp giao tiếp**.

~~~java
// adapters/http/OpenSupportRequestBody.java
package example.adapters.http;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public record OpenSupportRequestBody(
        @NotBlank
        @Size(min = 5, max = 120)
        String subject
) {}
~~~

~~~java
// adapters/http/OpenSupportRequestHttpPresenter.java
package example.adapters.http;

import example.application.OpenSupportRequestOutput;
import org.springframework.http.ResponseEntity;
import java.net.URI;

public final class OpenSupportRequestHttpPresenter {
    public record CreatedView(
            String requestId,
            String status,
            String openedAt
    ) {}

    public ResponseEntity<CreatedView> created(
            OpenSupportRequestOutput result
    ) {
        // Ví dụ dùng UUID do UuidRequestIdSource tạo.
        URI location = URI.create(
            "/v1/support-requests/" + result.requestId()
        );
        return ResponseEntity.created(location).body(
            new CreatedView(
                result.requestId(),
                "OPEN",
                result.openedAt().toString()
            )
        );
    }
}
~~~

~~~java
// adapters/http/OpenSupportRequestController.java
package example.adapters.http;

import example.application.OpenSupportRequestCommand;
import example.application.OpenSupportRequestInputBoundary;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;
import jakarta.validation.Valid;
import java.security.Principal;
import java.util.Map;

@RestController
public final class OpenSupportRequestController {
    private final OpenSupportRequestInputBoundary useCase;
    private final OpenSupportRequestHttpPresenter presenter =
        new OpenSupportRequestHttpPresenter();

    public OpenSupportRequestController(
            OpenSupportRequestInputBoundary useCase
    ) {
        this.useCase = useCase;
    }

    @PostMapping("/v1/support-requests")
    public ResponseEntity<?> open(
            @Valid @RequestBody OpenSupportRequestBody body,
            Principal principal
    ) {
        if (principal == null) {
            return ResponseEntity.status(401).body(
                Map.of("code", "UNAUTHENTICATED")
            );
        }
        // Spring Security phải map getName() sang customerId ổn định.
        var result = useCase.open(
            new OpenSupportRequestCommand(
                principal.getName(),
                body.subject()
            )
        );
        return presenter.created(result);
    }
}
~~~

**Điểm cần nhận diện:**

- @RestController, @PostMapping, @RequestBody, @Valid và ResponseEntity được phép ở HTTP adapter.
- Input DTO không được bind thẳng lên JPA row/domain entity.
- Principal phải do authentication middleware cung cấp từ nguồn tin cậy; **Principal.getName() không tự động là customerId của mọi hệ thống**. Cần cấu hình mapping đúng với use case.
- Subject được kiểm tra schema ở adapter và kiểm tra bất biến ở domain; validate hai nơi phục vụ hai ranh giới khác nhau, không phải nhân bản mọi quy tắc nghiệp vụ.
- HTTP 201 Created, Location và thông điệp public do presenter/transport lựa chọn, không nằm trong OpenSupportRequest.

### Chú ý Spring MVC binding

@Valid chỉ hoạt động khi validation infrastructure phù hợp được cấu hình; nếu không, domain vẫn phải bảo vệ bất biến và adapter phải xử lý lỗi đầu vào. Một HTTP exception handler ở adapter cần ánh xạ malformed JSON, body thiếu, lỗi schema thành phản hồi 4xx nhất quán, không phơi stack trace.

Nếu use case ném lỗi lưu trữ, controller không nên bắt tất cả rồi trả “INVALID_SUBJECT”. Hệ thống phải phân biệt **input lỗi**, **business rejection** và **sự cố hạ tầng**; lỗi kỹ thuật không được trá hình thành lỗi người dùng.

### Không phụ thuộc component scanning một cách mơ hồ

Trong ví dụ, OpenSupportRequestController có @RestController **nhưng cũng được đăng ký bằng @Bean** trong SupportRequestConfiguration. Khi dùng **explicit @Bean registration**, phải tránh đồng thời component scan cùng class khiến có hai bean/controller trùng route.

Một tổ chức có thể chọn **component scanning cho các adapter** và **@Bean cho core use case**. Cách đó vẫn giữ Dependency Rule miễn use case không import Spring; hãy thống nhất quy ước registration thay vì trộn hai cơ chế ngẫu nhiên.

## 11. Entry point chọn composition root nào sẽ chạy

Trong Spring Boot, entry point chịu trách nhiệm khởi động container với những cấu hình phù hợp. Với ví dụ này, cấu hình ở package **example.bootstrap**; ta có thể giới hạn component scanning vào package bootstrap để chỉ dùng bean được đăng ký rõ.

~~~java
// bootstrap/SupportApplication.java
package example.bootstrap;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication(
    scanBasePackages = "example.bootstrap"
)
public class SupportApplication {
    public static void main(String[] args) {
        SpringApplication.run(SupportApplication.class, args);
    }
}
~~~

Khi Spring quét package example.bootstrap, nó thấy **SupportRequestConfiguration** và **SupportRequestStoreConfiguration**, tạo clock, ID source, đúng repository theo profile, use case và controller. Controller được đăng ký thông qua @Bean nên **không cần quét package example.adapters.http**.

Trong codebase thực tế, cấu hình auto-configuration, route discovery, security, ORM và transaction manager cần được xem xét cùng project dependencies. Đừng dựa vào việc “Spring sẽ tự tìm thấy class” khi package nằm ngoài vùng scan đã cấu hình.

### Kịch bản chạy local/production

| Môi trường | Repository được chọn | Điều cần có |
| --- | --- | --- |
| **local** | InMemorySupportRequestStore | Profile local, không đòi độ bền qua restart |
| **production** | JdbcSupportRequestStore | Profile production, DataSource, JdbcTemplate, transaction/DB migration |
| **không chọn profile** | Không có repository | Fail fast khi tạo use case vì thiếu bean |
| **bật cả local và production** | Hai repository bean | Ambiguous injection nếu không có qualifier/primary rõ |

**Chi tiết Spring Boot cần nhớ:** nếu runtime local vẫn mang Spring JDBC starter và Spring Boot cố auto-configure DataSource mà không có driver/URL phù hợp, ứng dụng có thể lỗi ngay cả khi repository local không dùng database. Có thể sử dụng runtime/module khác cho local, cung cấp embedded DB nếu cần, hoặc điều chỉnh auto-configuration có chủ đích. **@Profile trên repository bean không tự vô hiệu hóa toàn bộ JDBC auto-configuration.**

### Cấu hình hạ tầng không nên trở thành chính sách của use case

Các thông tin như JDBC URL, connection pool size, credential, HTTP port, SMTP endpoint, retry interval và broker topic thuộc bootstrap/infrastructure configuration. Chúng có thể được đọc bằng Spring @ConfigurationProperties ở vòng ngoài.

Use case chỉ cần những tham số **có ý nghĩa với nghiệp vụ** và được kiểm tra, ví dụ số yêu cầu hỗ trợ tối đa mỗi khách hàng nếu thực sự là business policy. Không truyền một Spring Environment object vào use case rồi để nó tự gọi getProperty(...) để lấy tất cả thông số.

**Một lỗi nhỏ nhưng nguy hiểm:** dùng profile production để bỏ qua domain validation, vì “database đã có NOT NULL”. Kiểu môi trường không làm mất đi business invariants; các rule quan trọng phải được thực thi nhất quán.

## 12. Transaction decorator: use case thuần nhưng công việc vẫn nguyên tử

Trong ví dụ một INSERT, repository có thể đảm nhiệm commit cho thao tác lưu. Nhưng khi quy trình mở yêu cầu hỗ trợ bổ sung **bản ghi audit** và **outbox event** phải cùng transaction, chỉ để từng adapter tự ghi theo transaction riêng không đủ.

Ta có thể triển khai **transaction decorator ở vòng ngoài**: nó có cùng input boundary, ủy quyền logic cho use case thuần, và dùng Spring để quản lý transaction.

~~~java
// adapters/transactions/TransactionalOpenSupportRequest.java
package example.adapters.transactions;

import example.application.OpenSupportRequestCommand;
import example.application.OpenSupportRequestInputBoundary;
import example.application.OpenSupportRequestOutput;
import org.springframework.transaction.annotation.Transactional;
import java.util.Objects;

public class TransactionalOpenSupportRequest
        implements OpenSupportRequestInputBoundary {
    private final OpenSupportRequestInputBoundary delegate;

    public TransactionalOpenSupportRequest(
            OpenSupportRequestInputBoundary delegate
    ) {
        this.delegate = Objects.requireNonNull(delegate);
    }

    @Override
    @Transactional
    public OpenSupportRequestOutput open(
            OpenSupportRequestCommand command
    ) {
        return delegate.open(command);
    }
}
~~~

Decorator được tạo ở composition root và **được container quản lý như một bean**. Trong phương án này, bean input boundary công khai phải là decorator, còn use case gốc chỉ là object Java nội bộ của factory:

~~~java
// Fragment @Bean THAY THẾ factory openSupportRequest
// trong SupportRequestConfiguration ở mục 8.
@Bean
public OpenSupportRequestInputBoundary openSupportRequest(
        SupportRequestStore store,
        RequestIdSource ids,
        Clock clock
) {
    var core = new OpenSupportRequest(store, ids, clock);
    return new TransactionalOpenSupportRequest(core);
}
~~~

Đoạn fragment cần import TransactionalOpenSupportRequest ở **bootstrap**. Không giữ đồng thời hai bean cùng tên/chức năng từ hai fragment nếu không có cấu hình chọn rõ. Spring transaction management/transaction manager phải được kích hoạt và cấu hình; Spring Boot thường hỗ trợ tự cấu hình theo stack đang dùng, nhưng đừng giả định annotation tự tạo transaction manager.

### Ba điều kiện để decorator thực sự hoạt động

1. **Lời gọi đi qua proxy của Spring**: controller inject bean input boundary do container quản lý, không tự new decorator rồi gọi bypass container.
2. **Transaction manager điều khiển các adapter tham gia**: ví dụ JdbcTemplate và outbox writer cùng dùng DataSource/transaction manager tương thích. Transaction trên một database không tự bao gồm remote email API.
3. **Rollback được kích hoạt khi cần**: các lỗi hạ tầng/điều kiện không thể commit phải được ném hoặc báo theo cách transaction boundary hiểu. Nếu catch exception rồi trả kết quả thành công/normal result, transaction có thể commit phần đã ghi.

**Spring AOP self-invocation:** nếu một phương thức @Transactional gọi method khác cùng class trực tiếp qua this.method(), lời gọi nội bộ trong proxy mode thông thường **không đi qua proxy**; annotation trên method thứ hai có thể không có hiệu lực. Đặt transaction ở decorator được gọi từ controller qua container giúp boundary rõ hơn, nhưng vẫn cần integration test.

### Flush khác commit

~~~text
Trong transaction:
  useCase.open()
     -> repository.insert()
     -> database ghi trong transaction
  decorator method trả về
  Spring transaction interceptor commit
  proxy mới trả kết quả cho controller
  controller tạo HTTP 201
~~~

Đó là chuỗi mong muốn khi decorator **sở hữu transaction**. Nếu transaction lớn hơn do caller mở, method trả về không đồng nghĩa commit cuối. Nếu dùng thư viện/worker chạy async, cần xem ranh giới context: transaction không tự truyền qua thread tùy ý.

**Không dùng @Transactional trên core chỉ vì dễ.** Sự cần thiết của transaction là yêu cầu về nhất quán do use case định nghĩa; còn cơ chế transaction của Spring là **implementation detail** ở adapter/bootstrap.

### Retry, lỗi commit và idempotency

Nếu client gửi request, database thực tế đã commit nhưng kết nối bị ngắt ngay lúc gửi response, client có thể retry. Nếu mỗi lần tạo một UUID mới, hai yêu cầu hỗ trợ có thể được tạo. Để bảo đảm “gửi lại cùng một lệnh không tạo thêm yêu cầu”, ứng dụng phải thiết kế **idempotency key**, identity scope, uniqueness và khả năng truy hồi kết quả, không chỉ thêm @Retryable lên method.

Trong phiên bản minh họa chưa có idempotency; không được hiểu nó mặc nhiên chống tạo trùng. Với thông báo sau commit, cân nhắc **outbox** lưu cùng transaction rồi relay bất đồng bộ, thay vì gửi message ở giữa nghiệp vụ rồi hy vọng database/broker rollback chung.

## 13. Scope và lifetime: container có thể gây lỗi nếu chọn sai

Spring mặc định tạo singleton bean cho phần lớn @Bean/@Component. Singleton dùng được cho **use case stateless** nếu dependency của nó an toàn khi nhiều request gọi đồng thời.

| Thành phần | Lifetime thường phù hợp | Lưu ý |
| --- | --- | --- |
| OpenSupportRequest | Singleton | Không giữ state từng khách hàng ở field |
| JdbcSupportRequestStore | Singleton | JdbcTemplate thường được dùng chung sau khi cấu hình; không giữ một Connection riêng trong field |
| UuidRequestIdSource | Singleton | nextId() độc lập giữa lần gọi |
| Clock.systemUTC() | Singleton | Clock được chia sẻ, test thay bằng Clock.fixed |
| InMemorySupportRequestStore | Singleton cho môi trường demo | ConcurrentHashMap chống ghi đè ID, nhưng không có DB transaction |
| HTTP request/principal | Theo lời gọi | Không đưa vào field singleton |
| Transaction/session/connection | Quản lý qua hạ tầng | Không giữ EntityManager/Connection thủ công xuyên request |

### Anti-pattern: bean singleton giữ dữ liệu người dùng hiện tại

~~~java
// Sai: dữ liệu người dùng A/B có thể lẫn khi gọi đồng thời.
public class OpenSupportRequest {
    private String currentCustomerId;

    public void setCurrentCustomerId(String id) {
        this.currentCustomerId = id;
    }
}
~~~

Use case nên nhận **actorId trong command của từng lần gọi**, không lưu trong field. Nếu cần một service theo request scope ở adapter, Spring có cơ chế scoped proxy/ObjectProvider, nhưng **đừng đưa ObjectProvider, HttpServletRequest hoặc request-scoped bean API vào core**. Hãy chuyển dữ liệu cần thiết thành input/application context thuần.

### Lazy dependency có thật sự cần?

Spring có @Lazy và ObjectProvider để hoãn tạo bean. Chúng hữu ích cho các adapter tốn tài nguyên hoặc cấu hình tùy chọn, nhưng có thể:

- Chuyển lỗi thiếu dependency từ **startup** sang **runtime**.
- Che vòng phụ thuộc A → B → A đáng lẽ phải được sửa.
- Khiến code ứng dụng phải biết lúc nào bean được tạo.

Nếu một dependency cần tạo theo từng lần gọi, application có thể định nghĩa một **factory port thuần** phù hợp. Bootstrap inject factory implementation; core không cần nhận Spring BeanFactory.

## 14. Vòng phụ thuộc và mô hình DI dễ sai

Giả sử:

~~~text
OpenSupportRequest -> SupportRequestStore
SupportRequestStore -> OpenSupportRequest
~~~

Nếu repository adapter lại inject use case để “kiểm tra quy tắc trước khi lưu”, đã có **circular dependency**. Spring có thể báo lỗi khởi tạo hoặc một cơ chế proxy/lazy nào đó khiến vòng phụ thuộc không rõ ràng. Đây thường là tín hiệu trách nhiệm đặt sai:

- Repository adapter **lưu dữ liệu theo contract**, không gọi ngược input boundary.
- Use case **quyết định nghiệp vụ**, rồi gọi port để thực hiện.
- Nếu hai use case cùng chia sẻ một policy, đưa policy vào domain service/abstraction phía trong, không để chúng inject lẫn nhau tùy tiện.
- Nếu cần orchestration giữa hai use case, cân nhắc một use case cấp cao rõ ràng thay vì gọi vòng tròn qua adapters.

### Cảnh giác với service locator

~~~java
// Không phù hợp với mục tiêu cô lập chặt.
public final class OpenSupportRequest {
    public void open(...) {
        var store = ApplicationContextHolder
            .getBean(SupportRequestStore.class);
    }
}
~~~

Code không có constructor dependency nhưng thật ra phụ thuộc một **global locator**. Nó khó kiểm thử, không minh bạch ranh giới và có thể bị ràng buộc hoàn toàn vào Spring runtime. **DI container thuộc composition root, không phải nơi use case tự tìm dependency.**

### Có nên inject mọi thứ?

Không. Một DTO, một Money value object hoặc một quy tắc thuần đơn giản có thể được tạo trực tiếp khi cần. Dùng container cho **service có lifecycle, external dependencies, configuration hoặc decorator**. Tạo bean cho từng String, enum hay value object thường làm object graph khó hiểu mà không tăng khả năng thay đổi.

## 15. Lỗi khởi tạo và fail-fast là một phần của thiết kế

Composition root không chỉ lắp ghép object; nó giúp phát hiện **cấu hình thiếu hoặc mâu thuẫn** trước khi chấp nhận request.

| Vấn đề | Biểu hiện thường thấy | Cách xử lý |
| --- | --- | --- |
| Không có SupportRequestStore | UnsatisfiedDependency/NoSuchBeanDefinition | Chọn đúng profile/cấu hình store |
| Có hai SupportRequestStore | NoUniqueBeanDefinition | Qualifier, Primary hoặc port rõ nghĩa |
| JDBC profile thiếu DataSource | Lỗi auto-config/startup | Cung cấp JDBC URL, driver, credentials được quản lý |
| Hai controller đăng ký cùng route | Ambiguous mapping | Không vừa component scan vừa @Bean trùng |
| Vòng bean A ↔ B | Circular dependency | Tách trách nhiệm, không lạm dụng @Lazy |
| Bean cần secret nhưng chưa có | Lỗi cấu hình | Validate config, fail startup, không hard-code secret |
| Dùng transaction decorator nhưng thiếu manager | Lỗi khi khởi tạo/gọi transaction | Cấu hình transaction manager và test thật |
| Dùng repo memory trong production | Dữ liệu mất sau restart | Chỉ cho chọn production adapter qua deployment config |

Đừng giải quyết lỗi thiếu bean bằng cách bắt exception rồi tự khởi tạo một in-memory repository trong controller. Làm vậy có thể biến một **deployment misconfiguration** thành lỗi mất dữ liệu khó phát hiện.

### Cấu hình bảo mật không nên nằm trong core

Database password, token signing key, broker credential và API key phải được quản lý bằng cơ chế secret phù hợp, không hard-code trong @Bean hoặc commit vào repository. Core không cần biết tên biến môi trường chứa secret. Adapter nhận client/service đã cấu hình từ bootstrap.

Khi các bean phụ thuộc network, **startup check** có thể hữu ích nhưng phải cân bằng với readiness/liveness: không nhất thiết ngăn toàn bộ app khởi động nếu một dịch vụ không bắt buộc tạm thời mất kết nối. Phân biệt dependency **bắt buộc để xử lý use case** và dependency **tùy chọn có fallback** trong thiết kế, không chỉ dựa vào behavior mặc định của container.

## 16. Kiểm thử use case mà không có Spring container

Lợi ích rõ nhất của việc không đưa container vào use case là có thể **tạo nó trực tiếp** trong test. Ta không cần @SpringBootTest, JDBC server hoặc fake HTTP request để kiểm tra policy của OpenSupportRequest.

### 16.1. Fake repository có thể quan sát lời gọi

~~~java
// test/application/OpenSupportRequestTest.java
package example.application;

import example.domain.RequestStatus;
import example.domain.SupportRequest;
import org.junit.jupiter.api.Test;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import static org.junit.jupiter.api.Assertions.*;

class OpenSupportRequestTest {
    static final class RecordingStore
            implements SupportRequestStore {
        SupportRequest saved;

        @Override
        public void saveNew(SupportRequest request) {
            this.saved = request;
        }
    }

    private Clock fixedClock() {
        return Clock.fixed(
            Instant.parse("2026-01-10T10:20:30Z"),
            ZoneOffset.UTC
        );
    }

    @Test
    void createsOpenRequestWithInjectedClockAndId() {
        var store = new RecordingStore();
        RequestIdSource ids = () -> "SR-100";
        var useCase = new OpenSupportRequest(
            store, ids, fixedClock()
        );

        var output = useCase.open(
            new OpenSupportRequestCommand(
                "CUSTOMER-7", "  Không nhận được hóa đơn  "
            )
        );

        assertEquals("SR-100", output.requestId());
        assertEquals(
            Instant.parse("2026-01-10T10:20:30Z"),
            output.openedAt()
        );
        assertNotNull(store.saved);
        assertEquals("CUSTOMER-7", store.saved.customerId());
        assertEquals(
            "Không nhận được hóa đơn",
            store.saved.subject()
        );
        assertEquals(RequestStatus.OPEN, store.saved.status());
    }

    @Test
    void invalidSubjectDoesNotCallStore() {
        var store = new RecordingStore();
        var useCase = new OpenSupportRequest(
            store, () -> "SR-101", fixedClock()
        );

        assertThrows(IllegalArgumentException.class, () ->
            useCase.open(
                new OpenSupportRequestCommand(
                    "CUSTOMER-7", "   "
                )
            )
        );
        assertNull(store.saved);
    }
}
~~~

Những test này **không chạy container**. Chúng chứng minh use case không cần biết Spring, nhận Clock/ID source theo constructor và chỉ ghi dữ liệu khi domain factory chấp nhận input.

**Giới hạn của fake:** một RecordingStore không chứng minh INSERT thật có transaction, không chứng minh schema/charset, không chứng minh connection pool hoặc retry. Cần kiểm thử adapter với database thật hoặc test environment tương đương.

### 16.2. Kiểm thử dependency bị lỗi

Nếu ID source phát sinh ID trùng hoặc JDBC lưu thất bại, port nên ném một exception kỹ thuật/typed failure theo hợp đồng và use case **không trả OpenSupportRequestOutput thành công**. Một test có thể cho fake store ném exception và xác minh exception được đưa tới outer boundary, không bị ngụy trang thành “tiêu đề không hợp lệ”.

Nếu application có kết quả dạng Result<Success, Failure> thay vì throw exception, vẫn cần phân biệt **business rejection** và **infrastructure failure**. Container không tự chuyển một lỗi timeout thành business result hợp lệ.

## 17. Kiểm thử composition root riêng với policy

Sau khi unit test use case, cần kiểm tra **cấu hình @Bean có nối đúng object graph không**. Có thể dùng Spring context rất nhỏ mà không cần khởi động HTTP server.

### 17.1. Context test với repository fake

~~~java
// test/bootstrap/SupportRequestWiringTest.java
package example.bootstrap;

import example.application.OpenSupportRequestCommand;
import example.application.OpenSupportRequestInputBoundary;
import example.application.SupportRequestStore;
import example.adapters.persistence.InMemorySupportRequestStore;
import org.junit.jupiter.api.Test;
import org.springframework.context.annotation.AnnotationConfigApplicationContext;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

import static org.junit.jupiter.api.Assertions.*;

class SupportRequestWiringTest {
    @Configuration(proxyBeanMethods = false)
    static class FakeStoreConfiguration {
        @Bean
        public SupportRequestStore testSupportRequestStore() {
            return new InMemorySupportRequestStore();
        }
    }

    @Test
    void coreAndControllerCanBeCreatedFromBeans() {
        try (var context =
                new AnnotationConfigApplicationContext()) {
            context.register(
                SupportRequestConfiguration.class,
                FakeStoreConfiguration.class
            );
            context.refresh();

            var useCase = context.getBean(
                OpenSupportRequestInputBoundary.class
            );
            var result = useCase.open(
                new OpenSupportRequestCommand(
                    "CUSTOMER-7", "Vấn đề đăng nhập tài khoản"
                )
            );

            assertNotNull(result.requestId());
            assertNotNull(result.openedAt());

            var store = (InMemorySupportRequestStore)
                context.getBean(SupportRequestStore.class);
            assertEquals(1, store.savedCount());
        }
    }
}
~~~

Test đăng ký **SupportRequestConfiguration** và **FakeStoreConfiguration**. Nó **không** nạp SupportRequestStoreConfiguration có profile/JDBC nên chỉ có một bean SupportRequestStore. ApplicationContext thuần có thể tạo bean controller như object Java, nhưng test này **không** chứng minh route HTTP chạy đúng: cần MVC integration test riêng.

Nếu muốn test với ID/time cố định ngay trong Spring context, có thể đưa thêm bean @Primary Clock.fixed(...) và RequestIdSource cố định trong test configuration. Điều đó vẫn chỉ ảnh hưởng bootstrap/test, không sửa OpenSupportRequest.

### 17.2. Test khi thiếu hoặc trùng dependency

Composition root cũng phải xử lý cấu hình sai:

- **Không có SupportRequestStore:** context refresh nên thất bại ở startup.
- **Có hai store không qualifier/primary:** container phải báo ambiguous injection thay vì chọn ngẫu nhiên.
- **Không có RequestIdSource:** fail fast, không tự tạo UUID trong use case.
- **Bean A phụ thuộc B và B phụ thuộc A:** test/linter cần phát hiện và nhóm cần sửa design.
- **Có hai controller cùng route:** web-context integration test phát hiện ambiguous mapping.
- **Production profile nhưng thiếu JDBC infrastructure:** deployment/config test phải báo lỗi rõ.

Không nên thêm @Primary một cách tùy tiện để làm test xanh; phải chứng minh vì sao một implementation là mặc định đúng và phạm vi lựa chọn phù hợp môi trường.

### 17.3. Kiểm thử qua HTTP khi đã lắp container

Một HTTP integration test nên xác minh:

1. Request không có principal/tokens hợp lệ không thể mở yêu cầu.
2. Subject rỗng, quá ngắn hoặc quá dài được trả 4xx đúng API contract.
3. Principal đã xác thực được map thành customerId đúng; không dùng trường customerId tự khai trong body.
4. Kết quả thành công là 201 với Location/JSON đúng hợp đồng.
5. Nếu repository lỗi, client không nhận 201 và không thấy stack trace/SQL trong response.
6. Nếu có transaction decorator, commit/rollback được xác nhận bằng đọc lại database sau request.
7. Không có hai controller cùng route hoặc hai bean cùng role khiến startup phụ thuộc thứ tự scanning.

Không dùng unit test application để kết luận authentication/route config đúng; ngược lại không dùng một end-to-end test duy nhất để kiểm tra toàn bộ business invariant vì khó định vị lỗi.

## 18. Architecture test để chặn container lọt vào core

Một test có thể cấm core phụ thuộc các package Spring, ORM, HTTP adapter và bootstrap. Ví dụ ArchUnit:

~~~java
// test/architecture/CoreIndependenceTest.java
package example.architecture;

import com.tngtech.archunit.core.importer.ClassFileImporter;
import org.junit.jupiter.api.Test;
import static com.tngtech.archunit.lang.syntax
    .ArchRuleDefinition.noClasses;

class CoreIndependenceTest {
    @Test
    void coreMustNotKnowContainerOrAdapters() {
        var rule = noClasses()
            .that().resideInAnyPackage(
                "example.domain..",
                "example.application.."
            )
            .should().dependOnClassesThat()
            .resideInAnyPackage(
                "org.springframework..",
                "jakarta.persistence..",
                "com.fasterxml.jackson..",
                "example.adapters..",
                "example.bootstrap.."
            );

        rule.check(
            new ClassFileImporter().importPackages("example")
        );
    }
}
~~~

Nếu bài toán dùng CDI/Guice thay Spring, cũng cần cấm những package DI container tương ứng khỏi core theo mức cô lập đã chọn. Không nhất thiết cấm mọi thư viện bên thứ ba theo kiểu máy móc; thư viện thuần phục vụ domain có thể chấp nhận nếu nhóm đưa ra quyết định rõ và bảo vệ tính ổn định.

### Ràng buộc dependency ở module build

Một cách mạnh hơn package convention là **không đưa Spring dependency lên classpath khi biên dịch application/domain**. Cấu trúc Gradle multi-module minh họa:

~~~text
support-domain
    -> JDK
support-application
    -> support-domain
support-adapters
    -> support-application + support-domain
    -> Spring MVC / Spring JDBC / database driver
support-bootstrap
    -> support-adapters + support-application
    -> Spring Boot runtime
~~~

Ví dụ dependency direction:

~~~groovy
// support-application/build.gradle (minh họa)
plugins {
    id 'java-library'
}

dependencies {
    api project(':support-domain')
}
~~~

~~~groovy
// support-adapters/build.gradle (minh họa)
plugins {
    id 'java-library'
}

dependencies {
    implementation project(':support-application')
    implementation project(':support-domain')
    implementation 'org.springframework:spring-jdbc'
    implementation 'org.springframework:spring-webmvc'
}
~~~

~~~groovy
// support-bootstrap/build.gradle (minh họa)
dependencies {
    implementation project(':support-application')
    implementation project(':support-adapters')
    implementation 'org.springframework.boot:spring-boot-starter'
}
~~~

Các đoạn Gradle chỉ **minh họa hướng dependency**, chưa đủ để chạy app vì không cấu hình phiên bản/BOM, database driver, validation, Spring Boot web starter và plugin build hoàn chỉnh. Khi áp dụng, cần khai báo dependency và plugin theo project thực.

**Quan trọng:** nếu application module import Spring vì root build vô tình export mọi dependency cho tất cả module, tên module không bảo vệ được gì. Tốt hơn là **compiler không thể tìm thấy org.springframework trong classpath của core**; architecture test làm lớp bảo vệ thứ hai.

### Dependency Rule không đồng nghĩa DI container phải ở xa mọi thứ

Composition root được phép phụ thuộc **nhiều phía** để nối mọi phần. Nó có thể biết cả concrete repository, controller và use case. Sự “bẩn” có kiểm soát tại entry point là chủ đích: thay vì rải lệnh new và cấu hình kỹ thuật trong nhiều use case, ta **tập trung việc lắp ghép tại một ranh giới của vòng ngoài**.

## 19. Một checklist triển khai cho người review code

| Câu hỏi | Dấu hiệu tốt | Dấu hiệu phải xem lại |
| --- | --- | --- |
| Use case được tạo thế nào? | Constructor nhận interface/value JDK rõ ràng | Tự gọi ApplicationContext.getBean |
| Use case import gì? | Domain + application contracts + JDK | Spring Service, JdbcTemplate, Hibernate Session |
| Repository interface nằm ở đâu? | Do application sở hữu và dùng domain types | Trả JpaEntity hoặc Spring Page |
| Ai chọn JDBC hay in-memory? | Bootstrap/profile/config | If production ở trong use case |
| Ai quyết định @Bean/@Qualifier/@Primary? | Composition root | Core dùng @Qualifier/@Autowired |
| HTTP controller nhận gì? | Input boundary | Tự new service, tự mở JDBC transaction |
| Principal được lấy ở đâu? | Security adapter đã xác minh | CustomerId lấy từ body tự khai |
| Clock/ID source có test được không? | Inject Clock.fixed và fake ID source | Instant.now()/UUID gọi toàn cục khó kiểm soát |
| Singleton có giữ state request? | Không, dependency immutable/thread-safe | Field currentUser/currentRequest |
| Transaction boundary được mô tả không? | Có decorator/manager và integration test | @Transactional rải rác, không rõ commit |
| Cấu hình lỗi có fail fast không? | Thiếu/trùng bean bị phát hiện | Tự fallback memory trong production |
| Có test cả wiring lẫn nghiệp vụ không? | Unit thuần + context/integration tests | Chỉ một @SpringBootTest khổng lồ |
| Có chặn import ngược không? | Build graph/ArchUnit chạy CI | Chỉ dựa quy ước tên thư mục |

### Một dấu hiệu “quá nhiều abstraction”

Nếu một use case chỉ có hai phép cộng thuần, không có năng lực bên ngoài, không có lifecycle hay nhu cầu thay thế, việc tạo interface cho từng helper rồi đăng ký mười bean có thể làm hệ thống khó hiểu hơn. **Composition Root không yêu cầu mọi object được container tạo.** Hãy ưu tiên abstraction ở **ranh giới chính sách với chi tiết có khả năng thay đổi độc lập**.

## 20. Quy trình refactor use case đã phụ thuộc container

Giả sử code cũ có @Service, @Autowired repository, dùng SecurityContextHolder lấy user và tự gọi một bean khác qua ApplicationContext. Để chuyển sang cô lập chặt:

1. **Vẽ đồ thị phụ thuộc hiện tại:** liệt kê use case import các class Spring, adapter, DTO và framework base class nào.
2. **Xác định trách nhiệm:** logic nghiệp vụ trong entity/use case; HTTP/auth/parsing trong controller; SQL/ORM trong repository adapter; wiring/selection trong bootstrap.
3. **Tách các port có nghĩa:** SupportRequestStore, RequestIdSource và những năng lực bên ngoài thật sự cần. Tránh interface generic có hàng chục method không liên quan.
4. **Chuyển input/output về kiểu thuần:** không nhận HttpServletRequest/Authentication, không trả ResponseEntity/JpaEntity.
5. **Đưa dependency vào constructor** và bỏ @Autowired, ApplicationContext, ServiceLocator khỏi core.
6. **Chuyển annotation/framework base class** sang adapter/DTO hoặc @Bean configuration; nếu domain gắn JPA @Entity, cân nhắc persistence model riêng và mapper.
7. **Tạo factory @Bean ở composition root**, đăng ký implementation theo profile/qualifier rõ ràng; không che thiếu config bằng fallback ngẫu nhiên.
8. **Thiết kế transaction decorator** hoặc boundary hạ tầng khi use case cần atomicity của nhiều ghi.
9. **Viết unit test thuần** với fake port, fixed Clock và deterministic ID.
10. **Viết context/integration test** kiểm chứng wiring, security principal, commit, rollback và lựa chọn bean theo profile.
11. **Bật architecture test/build constraint** ngăn Spring/JPA/adapter xuất hiện trong core.
12. **Refactor tăng dần theo use case**, đối chiếu hành vi và performance thay vì đổi framework, schema và logic nghiệp vụ cùng một lúc.

Không bắt buộc chuyển đổi một hệ thống monolith cũ trong một lần. Một entry point có thể tiếp tục dùng framework đầy đủ trong khi từng use case mới được viết thuần và dần thay các service cũ. Điều cần giữ là **không vô tình kéo công nghệ mới ngược vào chính sách bên trong**.

## 21. Bài tập vận dụng: đặt chỗ cho buổi hội thảo

Một nền tảng đào tạo đang xây tính năng **ReserveWorkshopSeat**. Đội phát triển có Spring Boot web server, PostgreSQL và một worker gửi email; tháng tới sẽ thêm CLI dành cho nhân viên nội bộ và chuyển email từ một provider sang provider khác.

Chính sách **giả định**:

1. Người tham gia đã xác thực gửi lệnh đặt chỗ cho một workshop đang mở.
2. Không được đặt nhiều hơn **một chỗ cho cùng một người trên cùng workshop**.
3. Không được vượt sức chứa khi hai người cùng đặt chỗ gần như đồng thời.
4. Khi đặt thành công, cần ghi **booking** và một **outbox message** để gửi thông báo.
5. Nếu worker nhận lại message nhiều lần, không được gửi hai email khi chính sách yêu cầu hiệu ứng một lần; phải thiết kế idempotency hoặc deduplication phù hợp.
6. Workshop bị đóng hoặc đã đủ chỗ trả kết quả từ chối có nghĩa nghiệp vụ.
7. Không báo đặt thành công nếu transaction database không commit.

Code hiện tại:

~~~java
// Ví dụ code cũ có chủ ý chứa nhiều mối quan tâm trộn lẫn.
@org.springframework.stereotype.Service
@org.springframework.transaction.annotation.Transactional
public class ReserveWorkshopSeatService {
    @org.springframework.beans.factory.annotation.Autowired
    private SomeJpaWorkshopRepository jpa;

    @org.springframework.beans.factory.annotation.Autowired
    private SomeEmailClient email;

    public String reserve(
            org.springframework.security.core.Authentication auth,
            String workshopId
    ) {
        var workshop = jpa.findById(workshopId)
            .orElseThrow();
        workshop.setRemainingSeats(
            workshop.getRemainingSeats() - 1
        );
        email.send(auth.getName(), "Da dat cho thanh cong");
        return "SUCCESS";
    }
}
~~~

### Yêu cầu thực hành

1. Chỉ ra ít nhất **tám vấn đề** về Dependency Rule, business invariant, concurrency, transaction và gửi email trong class trên.
2. Thiết kế input/output contract của **ReserveWorkshopSeatInputBoundary** không chứa Authentication, HttpServletRequest, ResponseEntity hoặc kiểu JPA.
3. Đề xuất hai output port: **WorkshopReservationRepository** và **OutboxWriter**; giải thích khi nào hai port phải tham gia **cùng transaction** và khi nào một port hợp nhất có thể thuận tiện hơn.
4. Thiết kế domain Workshop với policy trạng thái/capacity, cùng quy tắc tránh đặt chỗ trùng theo người dùng. Nêu điều gì phải được database bảo vệ tại thời điểm ghi.
5. Viết cấu trúc **@Configuration/@Bean** đăng ký use case thuần với JDBC/JPA adapter; dùng @Profile để chọn một adapter in-memory ở local và PostgreSQL ở production.
6. Thiết kế một **transaction decorator** được Spring quản lý mà không đặt @Transactional trong use case.
7. Mô tả cách một message worker adapter đọc outbox, gọi email provider qua gateway adapter, retry và đánh dấu tiến trình an toàn.
8. Khi thêm CLI, nêu những class cần tạo mới và những class không nên phải sửa.
9. Liệt kê unit tests, transaction/concurrency integration tests, bean wiring tests và architecture tests.
10. Đề xuất một ADR ngắn: tại sao chọn Spring làm container ở bootstrap nhưng không import nó vào application?

### Gợi ý kiến trúc

~~~mermaid
flowchart TD
    WEB["Web Controller"] --> IN["ReserveWorkshopSeatInputBoundary"]
    CLI["CLI Command Adapter"] --> IN
    IN --> USE["ReserveWorkshopSeat Use Case"]
    USE --> DOMAIN["Workshop Domain Policy"]
    USE --> REPO["WorkshopReservationRepository port"]
    USE --> OUTBOX["OutboxWriter port"]
    DBAD["Postgres Adapter"] -.->|implements| REPO
    DBAD2["Outbox DB Adapter"] -.->|implements| OUTBOX
    DBAD --> DB[("PostgreSQL")]
    DBAD2 --> DB
    WORKER["Outbox Worker"] --> EMAIL["EmailGateway adapter"]
    BOOT["Spring Composition Root"] --> WEB
    BOOT --> CLI
    BOOT --> USE
    BOOT --> DBAD
    BOOT --> DBAD2
    BOOT --> WORKER
~~~

Sơ đồ chia rõ **use case quyết định đặt được hay không** và **hạ tầng thực hiện ghi/send**. Trong thực tế, web server và worker/CLI có thể là **các tiến trình khác nhau với composition root khác nhau**. Không cần một tiến trình web phải luôn chứa cả CLI và worker.

### Một phương án input/output thuần

~~~java
// application/ReserveWorkshopSeatInputBoundary.java
package example.workshop.application;

public interface ReserveWorkshopSeatInputBoundary {
    ReserveSeatResult reserve(ReserveSeatCommand command);
}
~~~

~~~java
// application/ReserveSeatCommand.java
package example.workshop.application;

public record ReserveSeatCommand(
        String authenticatedParticipantId,
        String workshopId,
        String requestId
) {}
~~~

~~~java
// application/ReserveSeatResult.java
package example.workshop.application;

public sealed interface ReserveSeatResult
    permits ReservationAccepted, ReservationRejected {}
~~~

~~~java
// application/ReservationAccepted.java
package example.workshop.application;

public record ReservationAccepted(
        String reservationId
) implements ReserveSeatResult {}
~~~

~~~java
// application/ReservationRejected.java
package example.workshop.application;

public record ReservationRejected(
        Reason reason
) implements ReserveSeatResult {
    public enum Reason {
        WORKSHOP_NOT_FOUND,
        WORKSHOP_CLOSED,
        SOLD_OUT,
        ALREADY_RESERVED
    }
}
~~~

**RequestId** có thể trở thành idempotency key của lệnh khi hợp đồng xác định đúng nguồn, định dạng, tính duy nhất và scope; không được xem một chuỗi bất kỳ là bảo đảm chống trùng. Actor phải lấy từ principal đáng tin cậy, không lấy từ message/body tự khai.

### Gợi ý giải thích về transaction

Đối với hai port ghi:

- Nếu một lệnh phải **đặt chỗ và ghi outbox hoặc không làm gì**, hai thao tác cần cùng transaction database, hoặc một port cấp cao định nghĩa một lệnh nguyên tử theo contract.
- Decorator ở adapter/bootstrap có thể mở transaction bao quanh use case; các JDBC adapter tham gia vào cùng DataSource/transaction manager.
- Nếu email provider bị lỗi **sau commit**, không rollback được booking đã commit. Outbox worker retry với idempotency/deduplication và chính sách đối soát.
- Nếu hai request giữ chỗ đồng thời, domain kiểm tra policy theo snapshot, database phải bảo vệ **unique participant/workshop** và **capacity** bằng constraint/locking/conditional update phù hợp.
- Nếu transaction commit rồi client timeout, khi retry cần xác định bằng requestId/idempotency record xem kết quả trước có tồn tại hay không; không tự tạo chỗ mới.

### Gợi ý giải thích về nhiều composition root

| Entry point | Inbound adapter | Dependency cần lắp | Không cần lắp |
| --- | --- | --- | --- |
| Web server | Spring MVC controller | Use case, SQL store, outbox, auth, presenter | Email worker chạy trong tiến trình riêng |
| CLI nhân viên | Command-line parser | Use case, identity context đáng tin cậy, SQL store, outbox | Spring MVC/HTTP servlet |
| Outbox worker | Scheduler/message polling | Outbox reader, EmailGateway adapter, retry/de-dup | Web controller |
| Unit test | Không có framework adapter | Use case, fake ports, fixed Clock | Spring context, real DB |

Một use case có thể được tái sử dụng nếu input contract **không trói vào Authentication của Spring** và output contract **không trả ResponseEntity**. Composition root khác nhau tạo các object graph phù hợp mà không phải sửa domain policy.

### Gợi ý kiểm thử tối thiểu

| Mức kiểm thử | Bằng chứng cần có |
| --- | --- |
| **Domain unit** | Không vượt capacity, không đặt lại khi rule không cho phép, trạng thái CLOSED từ chối |
| **Use case unit** | Actor/scope đúng, gọi port đúng, không gọi outbox nếu không đặt được |
| **Transaction integration** | Booking + outbox cùng commit hoặc cùng rollback |
| **Concurrency integration** | Hai request tranh chỗ cuối chỉ một thành công; không đặt hai lần cho cùng participant |
| **Container wiring** | @Bean input boundary nhận adapter production khi bật đúng profile; thiếu bean fail fast |
| **Web/security integration** | Không xác thực → 401, principal không mạo danh qua body |
| **Worker integration** | Message trùng, email provider timeout, retry/dedup và xử lý trạng thái |
| **Architecture** | Domain/application không import Spring, JDBC, JPA, adapter, bootstrap |

**Điểm đánh giá cao nhất của bài tập:** không chỉ đổi @Service thành @Bean rồi giữ toàn bộ SQL và email trong use case. Phải **chuyển dependency vào port**, đặt concrete implementations ở adapter, giữ transaction/ủy quyền/idempotency đúng ngữ nghĩa và kiểm chứng wiring bằng test.

## 22. Ghi nhớ

**Dependency Injection Container là công cụ của Composition Root, không phải dependency của use case.** Use case nên nhận các hợp đồng và giá trị cần thiết qua constructor, chỉ phụ thuộc domain/application/JDK. Spring @Configuration/@Bean, @Profile, @Qualifier, HTTP controller, transaction manager và các concrete adapters thuộc vòng ngoài; chúng tạo object graph và cung cấp implementation ở runtime.

Cấu hình tốt cần **chọn đúng adapter, scope đúng, không giữ state request trong singleton, không che lỗi bean, bảo vệ transaction/commit và không để service locator hoặc framework type lọt vào core**. Unit test chứng minh chính sách không cần container; context/integration test chứng minh wiring và hạ tầng hoạt động; architecture test bảo vệ **Dependency Rule**.

Khi cần đổi framework, database, kênh giao tiếp hoặc DI container, composition root và adapters có thể thay đổi. **Chính sách nghiệp vụ trong entity và use case vẫn giữ nguyên** — đó là mục tiêu cốt lõi của Clean Architecture.
