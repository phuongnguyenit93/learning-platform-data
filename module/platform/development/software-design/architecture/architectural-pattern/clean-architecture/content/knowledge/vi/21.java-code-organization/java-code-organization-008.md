# Tổ chức mã kiểm thử tương ứng với use case, adapter và ranh giới module

## Mục tiêu học tập

Sau bài này, người học có thể:

- Đặt kiểm thử **cạnh mã mà chúng bảo vệ** trong cấu trúc Java package/multi-module, nhưng không làm đảo chiều phụ thuộc production.
- Phân biệt **domain test**, **use-case test**, **adapter contract/integration test**, **HTTP test**, **composition-root test** và **architecture test**.
- Chọn fake/mock, database thật và Spring test context đúng mục đích; tránh sử dụng framework nặng cho quy tắc nghiệp vụ thuần.
- Chứng minh **Dependency Rule** bằng cả đồ thị phụ thuộc build và bài kiểm thử kiến trúc.
- Thiết kế fixture, quy ước đặt tên và pipeline CI sao cho test độc lập, dễ tìm và có tín hiệu lỗi rõ ràng.

## 1. Nguyên tắc: kiểm thử theo ranh giới trách nhiệm

Trong Clean Architecture, entity và use case quyết định **chính sách**, repository/gateway port định nghĩa **năng lực phía ngoài**, adapter thực thi công nghệ, còn composition root nối các thành phần. Cấu trúc kiểm thử nên phản chiếu sự phân chia ấy.

| Loại kiểm thử | Câu hỏi cần trả lời | Dependency thường cần |
| --- | --- | --- |
| **Domain unit** | Bất biến/trạng thái có đúng? | JUnit, domain |
| **Use-case unit** | Có điều phối đúng port, quyền và kết quả? | JUnit, fake/mock của port |
| **Persistence adapter integration** | SQL/ORM mapping và điều kiện ghi có đúng trên DB thật? | Adapter, driver, database test |
| **HTTP adapter test** | Route, principal, input/output và status đúng? | MVC test, stub input boundary |
| **Composition-root integration** | Các implementation/proxy/config có được nối đúng? | Spring context và cấu hình thực |
| **Architecture test** | Có import trái Dependency Rule? | ArchUnit/build graph |

Một use-case unit test **không chứng minh SQL đúng**. Một repository integration test **không chứng minh người gọi được phân quyền đúng**. Một @SpringBootTest chạy xanh **không chứng minh lõi độc lập framework**. Mỗi nhóm test phải có một mục tiêu có thể quan sát.

### Hai hướng cần tách biệt

~~~mermaid
flowchart LR
    A["booking-application"] -->|imports| D["booking-domain"]
    P["booking-adapters"] -->|imports| A
    P --> D
    B["booking-bootstrap"] -->|imports| P
    B --> A
    DT["domain tests"] -.-> D
    AT["application tests"] -.-> A
    PT["adapter tests"] -.-> P
    BT["bootstrap tests"] -.-> B
    ARCH["architecture tests"] -.-> D
    ARCH -.-> A
    ARCH -.-> P
~~~

Mũi tên **imports** biểu diễn chiều phụ thuộc mã nguồn: application → domain, adapters → application/domain, bootstrap → adapters/application. Các test tương ứng phụ thuộc vào mã đang được kiểm tra; **mã production không bao giờ import class trong src/test**.

## 2. Cấu trúc thư mục khuyến nghị

Ví dụ dự án Java 17 có bốn production module và một test module chuyên kiểm tra kiến trúc:

~~~text
booking-domain/
  src/main/java/com/example/booking/domain/
    Booking.java
    BookingStatus.java
    BookingNotCancellableException.java
  src/test/java/com/example/booking/domain/
    BookingTest.java

booking-application/
  src/main/java/com/example/booking/application/
    CancelBooking.java
    CancelBookingInputBoundary.java
    CancelBookingResult.java
    BookingRepository.java
    LoadedBooking.java
  src/test/java/com/example/booking/application/
    CancelBookingTest.java

booking-adapters/
  src/main/java/com/example/booking/adapter/
    persistence/JdbcBookingRepository.java
    http/CancelBookingController.java
  src/test/java/com/example/booking/adapter/
    persistence/JdbcBookingRepositoryIT.java
    http/CancelBookingControllerTest.java

booking-bootstrap/
  src/main/java/com/example/booking/bootstrap/
    BookingConfiguration.java
  src/test/java/com/example/booking/bootstrap/
    BookingWiringIT.java

booking-architecture-tests/
  src/test/java/com/example/booking/architecture/
    DependencyRuleTest.java
~~~

Đây là **một phương án**; monolith nhỏ có thể dùng một Gradle module với các package domain, application, adapter, bootstrap và cây test tương ứng. Nguyên tắc quan trọng hơn số module:

1. Đặt test gần **ngữ nghĩa được kiểm tra**, không gom tất cả vào một thư mục test/service khổng lồ.
2. Đặt test của adapter trong module adapter để việc bổ sung JDBC/HTTP dependency **không làm domain test phụ thuộc chúng**.
3. Chỉ tạo module architecture-tests riêng khi cần kiểm tra ranh giới giữa nhiều module. Có thể đặt ArchUnit trong bootstrap/test nếu classpath chứa đủ các module.
4. **Tên test nói rõ lớp trách nhiệm**: BookingTest, CancelBookingTest, JdbcBookingRepositoryIT, CancelBookingControllerTest, DependencyRuleTest.

## 3. Ví dụ chung: hủy một booking

Giả định nghiệp vụ: chỉ chủ booking được hủy; booking phải ở trạng thái CONFIRMED; không được báo hủy thành công nếu một cập nhật đồng thời đã thay đổi booking. ID chủ sở hữu của lệnh đến từ principal **đã xác thực**.

### Domain độc lập framework

~~~java
// domain/BookingStatus.java
package com.example.booking.domain;
public enum BookingStatus { CONFIRMED, CANCELLED, ATTENDED }

// domain/BookingNotCancellableException.java
package com.example.booking.domain;
public final class BookingNotCancellableException
        extends RuntimeException {}

// domain/Booking.java
package com.example.booking.domain;
import java.util.Objects;

public record Booking(
        String id, String ownerId, BookingStatus status
) {
    public Booking {
        if (id == null || id.isBlank()
                || ownerId == null || ownerId.isBlank()) {
            throw new IllegalArgumentException("INVALID_BOOKING_ID");
        }
        Objects.requireNonNull(status);
    }

    public Booking cancel() {
        if (status != BookingStatus.CONFIRMED) {
            throw new BookingNotCancellableException();
        }
        return new Booking(id, ownerId, BookingStatus.CANCELLED);
    }
}
~~~

Các đoạn trên là **ba file Java riêng**, được đặt chung trong một khối để dễ theo dõi. Không có @Entity, HTTP status hoặc JPA setter trong domain.

### Application định nghĩa output port và use case

~~~java
// application/BookingRepository.java
package com.example.booking.application;
import java.util.Optional;
public interface BookingRepository {
    Optional<LoadedBooking> findById(String id);
    boolean cancelIfVersionMatches(String id, long expectedVersion);
}

// application/LoadedBooking.java
package com.example.booking.application;
import com.example.booking.domain.Booking;
import java.util.Objects;
public record LoadedBooking(Booking booking, long version) {
    public LoadedBooking {
        Objects.requireNonNull(booking);
        if (version < 0) throw new IllegalArgumentException();
    }
}

// application/CancelBookingResult.java
package com.example.booking.application;
public enum CancelBookingResult {
    CANCELLED, NOT_FOUND, NOT_CANCELLABLE, CONFLICT
}

// application/CancelBookingInputBoundary.java
package com.example.booking.application;
public interface CancelBookingInputBoundary {
    CancelBookingResult execute(String bookingId, String actorId);
}

// application/CancelBooking.java
package com.example.booking.application;
import com.example.booking.domain.BookingNotCancellableException;

public final class CancelBooking
        implements CancelBookingInputBoundary {
    private final BookingRepository repository;

    public CancelBooking(BookingRepository repository) {
        this.repository = java.util.Objects.requireNonNull(repository);
    }

    @Override
    public CancelBookingResult execute(String id, String actorId) {
        var loaded = repository.findById(id);
        if (loaded.isEmpty()) return CancelBookingResult.NOT_FOUND;
        var snapshot = loaded.orElseThrow();

        // Không tiết lộ booking của người khác có tồn tại.
        if (!snapshot.booking().ownerId().equals(actorId)) {
            return CancelBookingResult.NOT_FOUND;
        }
        try {
            snapshot.booking().cancel();
        } catch (BookingNotCancellableException ex) {
            return CancelBookingResult.NOT_CANCELLABLE;
        }
        return repository.cancelIfVersionMatches(
                id, snapshot.version())
            ? CancelBookingResult.CANCELLED
            : CancelBookingResult.CONFLICT;
    }
}
~~~

Ví dụ giữ port đơn giản vì thao tác ghi chỉ là **chuyển CONFIRMED → CANCELLED theo version**. Với aggregate có nhiều thay đổi, repository port nên nhận **giá trị đã được domain quyết định** thay vì lặp lại nhiều quy tắc trong SQL. Adapter phải có điều kiện kiểm tra version và trạng thái tại thời điểm ghi; kiểm tra từ snapshot trong use case **không loại bỏ race condition**.

## 4. Domain test ở module domain

Kiểm thử domain chỉ chứng minh **bất biến nghiệp vụ**, không khởi tạo Spring context hoặc mock database.

~~~java
// booking-domain/src/test/.../domain/BookingTest.java
package com.example.booking.domain;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class BookingTest {
    @Test
    void confirmedBookingCanBeCancelled() {
        var confirmed = new Booking(
            "b-1", "u-1", BookingStatus.CONFIRMED);

        var cancelled = confirmed.cancel();

        assertEquals(BookingStatus.CANCELLED, cancelled.status());
        assertEquals("b-1", cancelled.id());
        assertEquals(BookingStatus.CONFIRMED, confirmed.status());
    }

    @Test
    void attendedBookingCannotBeCancelled() {
        var attended = new Booking(
            "b-2", "u-1", BookingStatus.ATTENDED);
        assertThrows(
            BookingNotCancellableException.class,
            attended::cancel);
    }
}
~~~

Test có thể chạy bằng JUnit 5 mà **domain module không cần phụ thuộc Spring/JPA trong production**. Mã kiểm thử được phép phụ thuộc thư viện test trong test scope; không chuyển JUnit hay assertion library thành dependency production của domain.

## 5. Use-case test ở module application

Test ở vòng này xác minh **ủy quyền, điều phối port, truyền version và mapping kết quả**, không lặp test mọi trạng thái của Booking đã kiểm tra ở domain.

~~~java
// booking-application/src/test/.../application/CancelBookingTest.java
package com.example.booking.application;

import com.example.booking.domain.Booking;
import com.example.booking.domain.BookingStatus;
import org.junit.jupiter.api.Test;
import java.util.Optional;
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

class CancelBookingTest {
    @Test
    void ownerCancellationUsesObservedVersion() {
        var repository = mock(BookingRepository.class);
        when(repository.findById("b-1")).thenReturn(Optional.of(
            new LoadedBooking(
                new Booking("b-1", "u-1", BookingStatus.CONFIRMED),
                7L)));
        when(repository.cancelIfVersionMatches("b-1", 7L))
            .thenReturn(true);

        var result = new CancelBooking(repository)
            .execute("b-1", "u-1");

        assertEquals(CancelBookingResult.CANCELLED, result);
        verify(repository).cancelIfVersionMatches("b-1", 7L);
    }

    @Test
    void otherOwnerCannotWrite() {
        var repository = mock(BookingRepository.class);
        when(repository.findById("b-1")).thenReturn(Optional.of(
            new LoadedBooking(
                new Booking("b-1", "u-1", BookingStatus.CONFIRMED),
                7L)));

        assertEquals(
            CancelBookingResult.NOT_FOUND,
            new CancelBooking(repository).execute("b-1", "u-2"));
        verify(repository, never())
            .cancelIfVersionMatches(anyString(), anyLong());
    }

    @Test
    void versionConflictIsNotReportedAsSuccess() {
        var repository = mock(BookingRepository.class);
        when(repository.findById("b-1")).thenReturn(Optional.of(
            new LoadedBooking(
                new Booking("b-1", "u-1", BookingStatus.CONFIRMED),
                7L)));

        assertEquals(
            CancelBookingResult.CONFLICT,
            new CancelBooking(repository).execute("b-1", "u-1"));
    }
}
~~~

Mockito chỉ mock **BookingRepository interface** do application sở hữu, không mock EntityManager/JdbcTemplate trong test use case. Có thể thay Mockito bằng fake/spy thủ công nếu state dễ quan sát; chọn công cụ đơn giản nhất.

**Điểm còn thiếu một cách có chủ ý:** test này không chứng minh câu SQL có điều kiện version thật sự bảo vệ cập nhật đồng thời. Bằng chứng đó phải ở integration test của adapter.

## 6. Persistence adapter: kiểm thử SQL trên database

Adapter nằm ở module booking-adapters nên có thể dùng JdbcTemplate, JDBC driver và Testcontainers. Không đưa chúng vào module application.

~~~java
// adapter/persistence/JdbcBookingRepository.java
package com.example.booking.adapter.persistence;

import com.example.booking.application.*;
import com.example.booking.domain.*;
import org.springframework.jdbc.core.JdbcTemplate;
import java.util.Optional;

public final class JdbcBookingRepository
        implements BookingRepository {
    private final JdbcTemplate jdbc;

    public JdbcBookingRepository(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Override
    public Optional<LoadedBooking> findById(String id) {
        return jdbc.query(
            "SELECT id, owner_id, status, version " +
            "FROM bookings WHERE id = ?",
            (rs, row) -> new LoadedBooking(
                new Booking(
                    rs.getString("id"),
                    rs.getString("owner_id"),
                    BookingStatus.valueOf(rs.getString("status"))),
                rs.getLong("version")),
            id
        ).stream().findFirst();
    }

    @Override
    public boolean cancelIfVersionMatches(
            String id, long expectedVersion
    ) {
        int changed = jdbc.update(
            "UPDATE bookings " +
            "SET status = 'CANCELLED', version = version + 1 " +
            "WHERE id = ? AND status = 'CONFIRMED' " +
            "AND version = ?",
            id, expectedVersion
        );
        return changed == 1;
    }
}
~~~

Đây là SQL adapter tối giản cho một chuyển trạng thái. Một project thực tế cần quy định transaction/commit, timeout, dữ liệu lưu trữ không hợp lệ và exception translation. Nếu có thêm audit/outbox phải ghi nguyên tử cùng booking, **một UPDATE đơn lẻ chưa đủ**; cần transaction boundary ở composition root/decorator phù hợp.

Test dùng database có cùng ngữ nghĩa quan trọng với production. Ví dụ PostgreSQL với Testcontainers:

~~~java
// booking-adapters/src/test/.../persistence/JdbcBookingRepositoryIT.java
package com.example.booking.adapter.persistence;

import com.example.booking.domain.BookingStatus;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.datasource.DriverManagerDataSource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import static org.junit.jupiter.api.Assertions.*;

@Testcontainers
class JdbcBookingRepositoryIT {
    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    private JdbcTemplate jdbc;
    private JdbcBookingRepository repository;

    @BeforeEach
    void arrange() {
        var source = new DriverManagerDataSource(
            postgres.getJdbcUrl(),
            postgres.getUsername(),
            postgres.getPassword()
        );
        jdbc = new JdbcTemplate(source);
        jdbc.execute(
            "CREATE TABLE IF NOT EXISTS bookings (" +
            "id VARCHAR(64) PRIMARY KEY, " +
            "owner_id VARCHAR(64) NOT NULL, " +
            "status VARCHAR(20) NOT NULL, " +
            "version BIGINT NOT NULL)"
        );
        jdbc.update("DELETE FROM bookings");
        jdbc.update(
            "INSERT INTO bookings " +
            "(id, owner_id, status, version) VALUES (?, ?, ?, ?)",
            "b-1", "u-1", "CONFIRMED", 7L
        );
        repository = new JdbcBookingRepository(jdbc);
    }

    @Test
    void conditionalUpdatePreventsStaleWrite() {
        assertTrue(repository.cancelIfVersionMatches("b-1", 7L));
        assertFalse(repository.cancelIfVersionMatches("b-1", 7L));

        var loaded = repository.findById("b-1").orElseThrow();
        assertEquals(BookingStatus.CANCELLED,
                     loaded.booking().status());
        assertEquals(8L, loaded.version());
    }

    @Test
    void wrongVersionDoesNotModifyRecord() {
        assertFalse(repository.cancelIfVersionMatches("b-1", 6L));
        assertEquals(7L,
                     repository.findById("b-1").orElseThrow().version());
    }
}
~~~

Các test trên xác minh **điều kiện ghi/version**. Cần bổ sung ca với hai transaction đồng thời, dữ liệu status lạ, lỗi DB, ràng buộc schema và commit/rollback nếu sản phẩm đòi bảo đảm đó. Testcontainers cần Docker/container runtime ở môi trường chạy CI; không chuyển dependency này vào domain/application.

**Tên IT** giúp phân biệt integration test chậm với unit test. Cần cấu hình Gradle/Maven để *thực sự chạy* các lớp IT trong một tác vụ phù hợp, thay vì tưởng rằng test có hậu tố IT đương nhiên được JUnit/Gradle phát hiện.

## 7. HTTP adapter: test chuyển đổi giao tiếp, không test lại nghiệp vụ

Controller chỉ nhận principal và path, gọi input boundary, rồi chọn HTTP status. Không cần database để test mapping HTTP này.

~~~java
// adapter/http/CancelBookingController.java
package com.example.booking.adapter.http;

import com.example.booking.application.*;
import java.security.Principal;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
public final class CancelBookingController {
    private final CancelBookingInputBoundary input;

    public CancelBookingController(CancelBookingInputBoundary input) {
        this.input = input;
    }

    @PostMapping("/bookings/{id}/cancel")
    public ResponseEntity<Void> cancel(
            @PathVariable String id, Principal principal
    ) {
        if (principal == null) {
            return ResponseEntity.status(401).build();
        }
        var result = input.execute(id, principal.getName());
        return switch (result) {
            case CANCELLED -> ResponseEntity.noContent().build();
            case NOT_FOUND -> ResponseEntity.notFound().build();
            case NOT_CANCELLABLE, CONFLICT ->
                ResponseEntity.status(409).build();
        };
    }
}
~~~

~~~java
// booking-adapters/src/test/.../http/CancelBookingControllerTest.java
package com.example.booking.adapter.http;

import com.example.booking.application.*;
import org.junit.jupiter.api.Test;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import static org.mockito.Mockito.*;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

class CancelBookingControllerTest {
    @Test
    void delegatesAuthenticatedActorAndReturns204() throws Exception {
        var input = mock(CancelBookingInputBoundary.class);
        when(input.execute("b-1", "u-1"))
            .thenReturn(CancelBookingResult.CANCELLED);
        var mvc = MockMvcBuilders
            .standaloneSetup(new CancelBookingController(input))
            .build();

        mvc.perform(
            post("/bookings/b-1/cancel").principal(() -> "u-1")
        ).andExpect(status().isNoContent());

        verify(input).execute("b-1", "u-1");
    }

    @Test
    void missingPrincipalDoesNotCallUseCase() throws Exception {
        var input = mock(CancelBookingInputBoundary.class);
        var mvc = MockMvcBuilders
            .standaloneSetup(new CancelBookingController(input))
            .build();

        mvc.perform(post("/bookings/b-1/cancel"))
            .andExpect(status().isUnauthorized());
        verifyNoInteractions(input);
    }
}
~~~

**Phạm vi test:** MockMvc standalone kiểm tra route/mapping controller nhưng **không chạy Spring Security filter chain thực**. Một HTTP integration test riêng phải xác minh token/session được xác thực, principal.getName() được ánh xạ đúng thành actorId và policy an toàn khi gọi từ nhiều kênh.

## 8. Composition root và test kiến trúc

Composition root lắp **CancelBooking(BookingRepository)** với JdbcBookingRepository và controller. Cấu hình Spring có thể đặt trong booking-bootstrap; các vòng trong không import @Configuration/@Bean.

~~~java
// bootstrap/BookingConfiguration.java
package com.example.booking.bootstrap;

import com.example.booking.application.*;
import com.example.booking.adapter.persistence.JdbcBookingRepository;
import org.springframework.context.annotation.*;
import org.springframework.jdbc.core.JdbcTemplate;

@Configuration(proxyBeanMethods = false)
public class BookingConfiguration {
    @Bean
    BookingRepository bookingRepository(JdbcTemplate jdbc) {
        return new JdbcBookingRepository(jdbc);
    }

    @Bean
    CancelBookingInputBoundary cancelBooking(
            BookingRepository repository
    ) {
        return new CancelBooking(repository);
    }
}
~~~

**Wiring integration test** trong booking-bootstrap nên khởi tạo Spring context với cấu hình thực và DataSource test, rồi xác minh có đúng một CancelBookingInputBoundary, đúng adapter và không thiếu bean. Nếu có transaction decorator, phải kiểm tra lời gọi **qua proxy** và commit/rollback thật. Một test tạo thủ công CancelBooking không chứng minh Spring wiring đúng.

**Architecture test** đặt ở module có thể nhìn thấy mọi production module, nhưng mã production **không phụ thuộc ngược** module test:

~~~java
// booking-architecture-tests/src/test/.../DependencyRuleTest.java
package com.example.booking.architecture;

import com.tngtech.archunit.core.importer.ClassFileImporter;
import com.tngtech.archunit.core.importer.ImportOption;
import org.junit.jupiter.api.Test;
import static com.tngtech.archunit.lang.syntax
    .ArchRuleDefinition.noClasses;

class DependencyRuleTest {
    @Test
    void coreDoesNotImportAdaptersOrFrameworks() {
        var classes = new ClassFileImporter()
            .withImportOption(new ImportOption.DoNotIncludeTests())
            .importPackages("com.example.booking");

        noClasses()
            .that().resideInAnyPackage(
                "..booking.domain..",
                "..booking.application.."
            )
            .should().dependOnClassesThat()
            .resideInAnyPackage(
                "..booking.adapter..",
                "..booking.bootstrap..",
                "org.springframework..",
                "jakarta.persistence.."
            )
            .check(classes);
    }
}
~~~

Ngoài rule trên, nên bảo đảm **domain không import application**. Sự độc lập tốt hơn nữa khi booking-domain và booking-application được biên dịch **không có Spring/JPA trên compile classpath**; compiler sẽ chặn phụ thuộc sai ngay cả trước khi chạy ArchUnit.

## 9. Test dependencies, fixture và CI

**Test code có thể phụ thuộc framework mà mã production lõi không được phụ thuộc.** Vì vậy, tách dependency trong build rõ ràng:

| Module | Production dependencies | Test dependencies |
| --- | --- | --- |
| booking-domain | JDK | JUnit 5 |
| booking-application | booking-domain | JUnit 5, Mockito hoặc fake thuần |
| booking-adapters | application, domain, Spring JDBC/MVC | JUnit 5, Spring Test, Testcontainers, PostgreSQL driver |
| booking-bootstrap | application, adapters, Spring Boot | Spring context/Boot Test, DB test |
| booking-architecture-tests | Không có production code cần publish | ArchUnit và production modules để kiểm tra |

Một cách phân biệt unit test và integration test trong **Gradle Groovy DSL** (đặt tại module cần chạy hai loại test):

~~~groovy
// Ví dụ cấu hình task, sau khi đã khai báo java/JUnit dependencies.
tasks.named('test', Test) {
    useJUnitPlatform()
    exclude '**/*IT.class'
}

tasks.register('integrationTest', Test) {
    testClassesDirs = sourceSets.test.output.classesDirs
    classpath = sourceSets.test.runtimeClasspath
    useJUnitPlatform()
    include '**/*IT.class'
    shouldRunAfter tasks.named('test')
}
~~~

Đây là một phương án cấu hình, không phải mặc định Gradle. Trong project dùng Maven, có thể phân chia bằng Surefire/Failsafe hoặc source set/plugin phù hợp. Phải xác nhận CI **thực sự gọi integrationTest**, vì việc tạo một task không đồng nghĩa task sẽ chạy trong mọi lệnh build. Testcontainers cần một container runtime khả dụng trên runner.

### Fixture nên thuộc test và có phạm vi nhỏ

- **Domain fixture:** factory như confirmedBooking("u-1") trả object domain hợp lệ, không cần Spring.
- **Use-case fixture:** fake/spy của BookingRepository và phiên bản dữ liệu mong muốn; không dùng implementation JDBC.
- **Persistence fixture:** SQL insert/cleanup hoặc builder tạo row có khóa, status, version rõ ràng.
- **HTTP fixture:** request với principal/headers/body hợp lệ và không hợp lệ.

Chỉ đưa fixture dùng chung vào Java test fixtures/test artifact khi có **nhiều module thật sự cần**, với dependency test scope; tránh tạo module CommonTestUtils gom mọi thứ, buộc test domain import Spring hoặc kiểu của adapter.

Test phải **độc lập và có thể chạy lại**: mỗi case tạo dữ liệu riêng, không dựa vào thứ tự chạy, clock thực hay ID ngẫu nhiên khi không cần. Với database, làm sạch dữ liệu và dùng migration/schema tương thích production; đừng mặc định test có @Transactional rollback sẽ quan sát được lỗi commit thực tế.

### Gợi ý pipeline

1. **Pull request — nhanh:** compile mọi module, domain/use-case unit tests, architecture test.
2. **Pull request hoặc CI môi trường có Docker:** adapter IT và HTTP/controller tests; kiểm tra schema/mapping.
3. **Trước triển khai:** bootstrap wiring, transaction/concurrency tests với cấu hình gần production, migration và smoke test.

Không lạm dụng một @SpringBootTest nặng để thay tất cả cấp test: vừa chậm, vừa che ranh giới lỗi. Ngược lại, không chỉ chạy mock test rồi kết luận adapter và wiring đã đúng.

## 10. Những sai lầm thường gặp

| Dấu hiệu | Vì sao gây vấn đề | Điều chỉnh |
| --- | --- | --- |
| Tất cả test đặt trong bootstrap | Khó biết tầng nào chịu trách nhiệm, mọi test kéo Spring | Chia test theo module và mục tiêu |
| Use-case test mock JdbcTemplate | Test dính SQL/framework thay vì contract | Mock/fake BookingRepository |
| Domain test bắt buộc chạy @SpringBootTest | Tăng thời gian chạy, che phụ thuộc ngược | Tạo domain object trực tiếp |
| Chỉ có fake repository test | Không kiểm chứng SQL, mapping, version | Thêm adapter integration test |
| Dùng H2 thay PostgreSQL rồi suy kết quả tương đương | Dialect, locking, type và collation có thể khác | Test DB có ngữ nghĩa production |
| Tất cả IT chung một DB không cleanup | Test phụ thuộc thứ tự, dễ flaky | Seed/cleanup theo test hoặc isolation rõ |
| Test code production import test fixture | Đảo ranh giới build | Fixture chỉ ở test scope |
| Test controller dùng principal giả rồi kết luận auth an toàn | Bỏ qua security filter chain | Web/security integration test |
| Test transaction chưa thực sự commit | Không phát hiện lỗi ở commit | Tạo transaction boundary và kiểm tra dữ liệu sau commit |
| Đặt ArchUnit ở module không nhìn thấy adapter | Rule có thể bỏ lọt dependency | Test module có đầy đủ classpath để scan |

**Quy tắc chọn nơi đặt test:** kiểm tra **quyết định nghiệp vụ** ở domain/application; kiểm tra **cách hiện thực công nghệ** ở adapter; kiểm tra **cách nối dependency** ở bootstrap; kiểm tra **hướng phụ thuộc** ở architecture test. Tránh lặp cùng một kịch bản chi tiết qua mọi tầng nếu nó không cung cấp bằng chứng mới.

## 11. Bài tập áp dụng

Một tính năng **ApproveRefund** có domain Refund (chỉ APPROVED khi đang REQUESTED), use case kiểm tra nhân viên được phép duyệt, RefundRepository port, JPA adapter và HTTP controller. Hãy:

1. Vẽ cấu trúc **src/main/java** và **src/test/java** cho bốn module domain, application, adapters, bootstrap.
2. Viết tên và mục tiêu của **sáu test**: trạng thái không hợp lệ; thiếu quyền; optimistic lock; JPA mapping; HTTP status; Spring wiring.
3. Chỉ ra test nào dùng fake/mock, test nào cần database thật, test nào cần Spring context.
4. Viết một rule ngăn domain/application import JPA, Spring MVC và package adapter.
5. Thiết kế cách CI chạy unit test ở mọi commit, adapter IT và transaction tests ở môi trường hỗ trợ database.

**Hướng giải:** RefundTest nằm trong domain; ApproveRefundTest mock RefundRepository; JpaRefundRepositoryIT cần DB thật để kiểm tra @Version và mapping; ApproveRefundControllerTest dùng MockMvc và stub input boundary; RefundWiringIT đặt ở bootstrap; DependencyRuleTest đặt tại module nhìn thấy production class của các vòng. Test nghiệp vụ không cần Spring; test kết nối/transaction cần cấu hình thật.

## Kết luận

**Cấu trúc kiểm thử nên phản chiếu ranh giới chịu trách nhiệm của mã Java.** Domain và use case được kiểm thử nhanh bằng đối tượng thuần và port fake/mock; persistence/HTTP adapter được kiểm thử với công nghệ phù hợp; composition root được kiểm tra bằng wiring test; Dependency Rule được chặn bằng classpath/module và architecture test.

Nhờ tách **mục tiêu kiểm thử, vị trí mã test và dependency test scope**, ta vừa có phản hồi nhanh khi sửa chính sách nghiệp vụ, vừa có bằng chứng đáng tin khi thay framework, database hoặc cách lắp ghép hệ thống.
