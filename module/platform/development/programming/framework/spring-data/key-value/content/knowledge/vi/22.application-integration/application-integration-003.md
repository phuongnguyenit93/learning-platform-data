# Xây dựng luồng nghiệp vụ qua `KeyValueTemplate` hoặc Repository

Trong ứng dụng Spring Boot, service nghiệp vụ có thể truy cập Spring Data KeyValue qua repository hoặc `KeyValueTemplate`. Repository phù hợp với các thao tác CRUD và truy vấn có cấu trúc ổn định; `KeyValueTemplate` phù hợp khi cần điều khiển thao tác KeyValue trực tiếp, xây dựng query động hoặc dùng API ở mức thấp hơn. Cả hai cùng đi qua `KeyValueOperations`, mapping context và `KeyValueAdapter` để làm việc với keyspace/key.

Một luồng ứng dụng nên giữ logic nghiệp vụ trong service, để controller chỉ nhận request và trả response, còn repository/template đảm nhận việc truy cập dữ liệu. Cách tổ chức này giúp thay đổi cách truy cập dữ liệu mà không phải viết lại quy tắc nghiệp vụ.

## 1. Nhìn toàn bộ luồng xử lý

Ví dụ xuyên suốt bài học là quản lý phiên đăng nhập. Một phiên có ID, người dùng sở hữu, trạng thái và thời điểm hết hạn. Luồng nghiệp vụ gồm tạo phiên, tìm phiên của người dùng, gia hạn, đóng phiên và xóa vật lý khi cần dọn dữ liệu.

```mermaid
flowchart TB
    CLIENT[HTTP Client] --> CONTROLLER[SessionController]
    CONTROLLER --> SERVICE[SessionService]
    SERVICE --> REPO[SessionRepository]
    SERVICE -. hoặc .-> TEMPLATE[KeyValueTemplate]
    REPO --> OPS[KeyValueOperations]
    TEMPLATE --> OPS
    OPS --> MAPPING[Mapping Context]
    OPS --> ADAPTER[KeyValueAdapter]
    ADAPTER --> STORE[Map / Redis / Adapter khác]
```

Hai đường repository và template là hai cách truy cập cùng hạ tầng KeyValue. Trong một use case cụ thể, hãy chọn API phù hợp với độ phức tạp của thao tác và giữ một ranh giới rõ ràng trong service.

## 2. Mô hình entity và keyspace

Entity dùng `@KeySpace` để khai báo vùng dữ liệu và `@Id` của Spring Data Commons để đánh dấu định danh:

```java
import java.time.Instant;

import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("sessions")
public class Session {

    @Id
    private String id;

    private String userId;
    private String status;
    private Instant expiresAt;

    protected Session() {
    }

    public Session(String userId, Instant expiresAt) {
        this.userId = userId;
        this.expiresAt = expiresAt;
        this.status = "ACTIVE";
    }

    public String getId() {
        return id;
    }

    public void setId(String id) {
        this.id = id;
    }

    public String getUserId() {
        return userId;
    }

    public void setUserId(String userId) {
        this.userId = userId;
    }

    public String getStatus() {
        return status;
    }

    public void setStatus(String status) {
        this.status = status;
    }

    public Instant getExpiresAt() {
        return expiresAt;
    }

    public void setExpiresAt(Instant expiresAt) {
        this.expiresAt = expiresAt;
    }

    public void renewUntil(Instant newExpiry) {
        this.expiresAt = newExpiry;
    }

    public void close() {
        this.status = "CLOSED";
    }
}
```

Trong ví dụ, `sessions` là keyspace; giá trị `id` là key; object `Session` là value. Constructor không nhận ID để luồng tạo mới có thể để ID ở trạng thái chưa có và giao cho cơ chế `IdentifierGenerator` của template tạo khi insert. Nếu ứng dụng có ID do hệ thống khác cấp, có thể gán ID trước khi lưu và cần kiểm soát newness theo contract repository đang dùng.

## 3. Bật Map repositories trong ứng dụng

Với Map adapter, bật repository scanning bằng `@EnableMapRepositories`:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(basePackageClasses = SessionRepository.class)
public class KeyValueRepositoryConfiguration {
}
```

`basePackageClasses` dùng package chứa `SessionRepository` làm gốc quét, bao gồm các package con. Đặt class cấu hình trong component scan của ứng dụng và đặt repository trong package được chỉ định.

`@EnableMapRepositories` mặc định đăng ký `KeyValueOperations` bean có tên `mapKeyValueTemplate`. Nếu ứng dụng tự tạo template riêng, đặt `keyValueTemplateRef` trên annotation để repository dùng đúng bean đó; service inject `KeyValueOperations` cũng cần trỏ tới cùng template nếu muốn hai đường truy cập nhìn cùng store.

Repository interface:

```java
import java.time.Instant;
import java.util.List;

import org.springframework.data.repository.CrudRepository;

public interface SessionRepository extends CrudRepository<Session, String> {

    List<Session> findByUserIdAndStatusAndExpiresAtAfterOrderByExpiresAtAsc(
            String userId,
            String status,
            Instant now);
}
```

`CrudRepository` cung cấp `save`, `findById`, `existsById`, `deleteById`, `findAll` và `count`. Phương thức `findByUserIdAndStatusAndExpiresAtAfterOrderByExpiresAtAsc` là derived query: Spring Data phân tích tên phương thức để lọc theo người dùng, trạng thái, thời điểm hết hạn và sắp xếp theo thời gian hết hạn.

Với một backend khác, hãy cấu hình module Spring Data và adapter tương ứng. Không thể dùng `@EnableMapRepositories` để kết nối một Redis deployment; Redis cần integration của Spring Data Redis và cấu hình Redis riêng.

## 4. Luồng nghiệp vụ khi dùng Repository

Repository là lựa chọn gọn cho service khi các thao tác chủ yếu là CRUD và derived query. Service giữ quy tắc kiểm tra trạng thái và thời gian hết hạn:

```java
import java.time.Clock;
import java.time.Instant;
import java.util.List;

import org.springframework.stereotype.Service;

@Service
public class SessionService {

    private final SessionRepository sessions;
    private final Clock clock;

    public SessionService(SessionRepository sessions, Clock clock) {
        this.sessions = sessions;
        this.clock = clock;
    }

    public Session create(String userId, Instant expiresAt) {
        if (userId == null || userId.isBlank()) {
            throw new IllegalArgumentException("userId is required");
        }
        if (expiresAt == null || !expiresAt.isAfter(clock.instant())) {
            throw new IllegalArgumentException("expiresAt must be in the future");
        }

        return sessions.save(new Session(userId, expiresAt));
    }

    public Session getRequired(String id) {
        return sessions.findById(id)
                .orElseThrow(() -> new SessionNotFoundException(id));
    }

    public List<Session> findActiveByUser(String userId) {
        return sessions.findByUserIdAndStatusAndExpiresAtAfterOrderByExpiresAtAsc(
                userId,
                "ACTIVE",
                clock.instant());
    }

    public Session renew(String id, Instant newExpiry) {
        Session session = getRequired(id);

        if (!"ACTIVE".equals(session.getStatus())) {
            throw new IllegalStateException("Only active sessions can be renewed");
        }
        if (session.getExpiresAt() == null
                || !session.getExpiresAt().isAfter(clock.instant())) {
            throw new IllegalStateException("Expired sessions cannot be renewed");
        }
        if (newExpiry == null || !newExpiry.isAfter(clock.instant())) {
            throw new IllegalArgumentException("newExpiry must be in the future");
        }

        session.renewUntil(newExpiry);
        return sessions.save(session);
    }

    public Session close(String id) {
        Session session = getRequired(id);
        session.close();
        return sessions.save(session);
    }

    public void deletePermanently(String id) {
        sessions.deleteById(id);
    }
}
```

`SessionNotFoundException` là exception nghiệp vụ do ứng dụng định nghĩa. Có thể khai báo như sau:

```java
public class SessionNotFoundException extends RuntimeException {

    public SessionNotFoundException(String id) {
        super("Session not found: " + id);
    }
}
```

Đặt exception trong package nghiệp vụ phù hợp và có thể ánh xạ nó thành HTTP 404 bằng `@RestControllerAdvice`. Để kiểm thử thời gian một cách xác định, cung cấp `Clock` qua dependency injection:

```java
import java.time.Clock;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class TimeConfiguration {

    @Bean
    Clock clock() {
        return Clock.systemUTC();
    }
}
```

Trong luồng này, `save()` tạo mới entity khi repository xác định entity là mới, và cập nhật entity đã tồn tại theo cơ chế của repository. Với entity mới có ID null, `KeyValueTemplate` có thể dùng `IdentifierGenerator` để cấp ID khi insert. Nếu ứng dụng gán ID trước, hãy kiểm tra chiến lược xác định entity mới (`@Version` hoặc `Persistable` nếu cần) để repository chọn đúng nhánh insert/update.

`close()` trong ví dụ chỉ đổi trạng thái sang `CLOSED`, giữ lại entity để phục vụ audit hoặc tra cứu. `deletePermanently()` xóa vật lý entry khỏi keyspace. Hai nghiệp vụ này khác nhau và không nên dùng thay thế tùy tiện.

## 5. Controller chỉ điều phối HTTP

Controller nhận DTO, gọi service và chuyển kết quả thành response. Không đưa query hoặc thao tác adapter trực tiếp vào controller:

```java
import java.time.Instant;

public record CreateSessionRequest(String userId, Instant expiresAt) {
}

public record SessionResponse(
        String id,
        String userId,
        String status,
        Instant expiresAt) {

    static SessionResponse from(Session session) {
        return new SessionResponse(
                session.getId(),
                session.getUserId(),
                session.getStatus(),
                session.getExpiresAt());
    }
}
```

```java
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/sessions")
public class SessionController {

    private final SessionService sessions;

    public SessionController(SessionService sessions) {
        this.sessions = sessions;
    }

    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    public SessionResponse create(@RequestBody CreateSessionRequest request) {
        return SessionResponse.from(
                sessions.create(request.userId(), request.expiresAt()));
    }

    @GetMapping("/{id}")
    public SessionResponse get(@PathVariable String id) {
        return SessionResponse.from(sessions.getRequired(id));
    }

    @PostMapping("/{id}/close")
    public SessionResponse close(@PathVariable String id) {
        return SessionResponse.from(sessions.close(id));
    }

    @DeleteMapping("/{id}")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void delete(@PathVariable String id) {
        sessions.deletePermanently(id);
    }
}
```

Trong ứng dụng thực tế, bổ sung Bean Validation cho request DTO, authentication/authorization và exception handler để chuyển lỗi nghiệp vụ thành HTTP status phù hợp. Không trả trực tiếp entity persistence nếu API cần hợp đồng ổn định độc lập với mapping nội bộ.

## 6. Khi nào dùng `KeyValueTemplate`?

`KeyValueTemplate` phù hợp khi cần API thao tác trực tiếp với keyspace/key, truy vấn động hoặc hành vi không được biểu đạt gọn qua repository. `KeyValueTemplate` triển khai `KeyValueOperations`, vì vậy có thể inject theo interface:

```java
import java.time.Instant;

import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.stereotype.Service;

@Service
public class SessionTemplateService {

    private final KeyValueOperations keyValues;

    public SessionTemplateService(KeyValueOperations keyValues) {
        this.keyValues = keyValues;
    }

    public Session create(String userId, Instant expiresAt) {
        return keyValues.insert(new Session(userId, expiresAt));
    }

    public Session getRequired(String id) {
        return keyValues.findById(id, Session.class)
                .orElseThrow(() -> new SessionNotFoundException(id));
    }

    public Session renew(String id, Instant newExpiry) {
        Session session = getRequired(id);
        session.renewUntil(newExpiry);
        return keyValues.update(session);
    }

    public void delete(String id) {
        keyValues.delete(id, Session.class);
    }
}
```

Ở đây:

- `insert(entity)` chèn entity và sinh ID nếu ID property chưa có giá trị, theo generator được cấu hình trong template.
- `findById(id, type)` tìm entity theo ID và trả `Optional`.
- `update(entity)` cập nhật entity đã có ID.
- `delete(id, type)` xóa entity theo ID và kiểu entity.

Template giúp thể hiện rõ thao tác insert/update. Caller chịu trách nhiệm chọn đúng thao tác và bảo đảm entity có trạng thái phù hợp. Khi dùng repository, Spring Data thực hiện lựa chọn insert/update dựa trên chiến lược xác định entity mới.

## 7. Truy vấn động bằng `KeyValueQuery`

Repository method phù hợp với truy vấn ổn định, được gọi thường xuyên và có tên phản ánh nghiệp vụ. Nếu tiêu chí thay đổi theo request hoặc được lắp ghép từ nhiều điều kiện, template có thể dễ biểu đạt hơn:

```java
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;
import org.springframework.stereotype.Service;

@Service
public class SessionSearchService {

    private final KeyValueOperations keyValues;

    public SessionSearchService(KeyValueOperations keyValues) {
        this.keyValues = keyValues;
    }

    public Iterable<Session> findByStatus(SessionStatus status, long offset, int rows) {
        if (status == null) {
            throw new IllegalArgumentException("status is required");
        }

        KeyValueQuery<String> query = new KeyValueQuery<>(
                "status == '" + status.name() + "'")
                .skip(offset)
                .limit(rows);

        return keyValues.find(query, Session.class);
    }
}
```

```java
public enum SessionStatus {
    ACTIVE,
    CLOSED
}
```

Ví dụ minh họa API query của KeyValue và giả định query engine được cấu hình hỗ trợ biểu thức SpEL. Giá trị được lấy từ enum nội bộ nên không nhận trực tiếp biểu thức tùy ý từ request. Nếu tiêu chí đến từ đầu vào bên ngoài, hãy xác thực/whitelist giá trị trước khi tạo query. Với SpEL query engine mặc định, property được truy vấn cần có getter/setter.

Nếu truy vấn chỉ cần lấy một đoạn không có criteria, có thể dùng `findInRange(offset, rows, sort, type)`. Nếu cần lọc, sort và phân trang, đặt criteria, `orderBy`, `skip` và `limit` trên `KeyValueQuery`.

## 8. Chọn Repository hay Template

| Tiêu chí | Repository | `KeyValueTemplate` |
| --- | --- | --- |
| CRUD phổ biến | Rất phù hợp | Có thể thực hiện nhưng chi tiết hơn |
| Query theo thuộc tính cố định | Derived query như `findByUserIdAndStatusAndExpiresAtAfter` | Có thể tạo `KeyValueQuery` |
| Query động | Có thể cần custom repository | Phù hợp khi điều kiện thay đổi theo request |
| Điều khiển insert/update | `save()` tự chọn theo newness strategy | Caller chọn `insert()` hoặc `update()` |
| Xóa theo ID | `deleteById()` | `delete(id, type)` |
| Làm việc ở mức keyspace/adapter | Không phải mục đích chính | Có thể truy cập các thao tác template/adapter phù hợp |
| Hợp đồng cho service | Interface repository theo domain | API thao tác tổng quát qua `KeyValueOperations` |

Ưu tiên repository khi service cần các thao tác domain ổn định, dễ mock và không cần biết chi tiết KeyValue. Dùng template khi cần truy vấn động, thao tác rõ ràng theo ID/keyspace hoặc tích hợp một quy trình đặc thù. Có thể kết hợp cả hai trong một ứng dụng, nhưng nên để service hoặc module infrastructure chịu trách nhiệm chọn template tương ứng.

## 9. Giữ ranh giới transaction và concurrency rõ ràng

Không nên mặc định `@Transactional` sẽ làm cho mọi thao tác KeyValue có transaction. Khả năng transaction phụ thuộc adapter/backend và transaction manager đã cấu hình. Map adapter mặc định dựa trên Map trong bộ nhớ không tự cung cấp rollback hoặc snapshot isolation chỉ vì service có annotation.

Trong ví dụ gia hạn session, hai request có thể cùng đọc một entity rồi lưu các thay đổi cạnh tranh. Nếu cần phát hiện lost update, backend/adapter phải cung cấp version check hoặc atomic compare-and-set phù hợp; việc dùng `ConcurrentHashMap` chỉ bảo đảm những thao tác collection theo contract của nó, không làm cả quy trình đọc-sửa-ghi thành atomic.

Với nghiệp vụ cần cập nhật nguyên tử, nhiều entity cùng commit hoặc bảo đảm uniqueness, hãy chọn backend và adapter có hỗ trợ tương ứng, rồi kiểm thử semantics thực tế. Không đưa logic tài chính hoặc trạng thái quan trọng vào một Map store tạm nếu ứng dụng cần phục hồi sau restart.

## 10. Chọn backend theo vòng đời dữ liệu

Luồng service có thể giữ nguyên khi thay đổi backend, nhưng khả năng vận hành của dữ liệu phụ thuộc adapter:

| Backend | Phù hợp khi | Lưu ý |
| --- | --- | --- |
| Map adapter | Demo, prototype, test hoặc dữ liệu tạm trong một JVM | Dữ liệu mất khi tiến trình dừng; mỗi instance có Map riêng. |
| Redis qua Spring Data Redis | Dữ liệu key-value dùng chung qua mạng, TTL và cấu trúc Redis | Cần cấu hình persistence, replication, backup và transaction theo yêu cầu. |
| Adapter tùy chỉnh | Backend hiện có cần được nối vào abstraction KeyValue | Phải triển khai và kiểm thử semantics CRUD, query, concurrency, lifecycle và exception. |

Việc thay Map bằng Redis không chỉ là đổi một class adapter. Ứng dụng cần dependency, connection configuration, key serialization, mapping, TTL và chính sách lỗi phù hợp với backend mới. Cần đánh giá cả độ bền và khả năng phục hồi, không chỉ khả năng đọc/ghi.

## 11. Xử lý lỗi ở ranh giới service

Service nên chuyển lỗi kỹ thuật thành kết quả nghiệp vụ chỉ khi có quy tắc rõ ràng. Ví dụ, không tìm thấy session có thể thành `SessionNotFoundException`; lỗi truy cập backend nên giữ là `DataAccessException` hoặc được xử lý ở tầng exception handler chung.

```java
import org.springframework.dao.DataAccessException;
import org.springframework.stereotype.Service;

@Service
public class SessionLookupService {

    private final SessionRepository sessions;

    public SessionLookupService(SessionRepository sessions) {
        this.sessions = sessions;
    }

    public Session getRequired(String id) {
        try {
            return sessions.findById(id)
                    .orElseThrow(() -> new SessionNotFoundException(id));
        } catch (DataAccessException ex) {
            // Có thể ghi log mã tương quan và truyền lỗi cho handler chung.
            throw ex;
        }
    }
}
```

Đoạn catch chỉ minh họa ranh giới xử lý; nếu không cần bổ sung logging/metrics thì có thể để exception tự truyền lên. Không bắt `DataAccessException` rồi trả `null` hoặc collection rỗng, vì như vậy sẽ che giấu lỗi backend như thể không có dữ liệu.

## 12. Kiểm thử luồng nghiệp vụ

Nên kiểm thử service ở hai mức:

- Unit test để xác nhận quy tắc nghiệp vụ như không gia hạn session đã đóng, thời điểm hết hạn phải ở tương lai và xử lý session không tồn tại.
- Integration test với Spring context và adapter thực tế để xác nhận mapping, ID generation, query method, lưu/đọc/xóa và lifecycle.

Ví dụ integration test tối giản:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Clock;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class SessionServiceIntegrationTest {

    @Autowired
    SessionService sessions;

    @Autowired
    SessionRepository repository;

    @Autowired
    Clock clock;

    @Test
    void createsAndClosesSession() {
        Session created = sessions.create(
                "user-42",
                clock.instant().plusSeconds(3600));

        assertThat(created.getId()).isNotBlank();
        assertThat(repository.findById(created.getId())).isPresent();

        Session closed = sessions.close(created.getId());

        assertThat(closed.getStatus()).isEqualTo("CLOSED");
    }
}
```

Test dùng cùng bean `Clock` với service để không gọi trực tiếp `Instant.now()` trong quy tắc nghiệp vụ. Với unit/integration test cần thời gian tái lập tuyệt đối, thay bean này bằng `Clock.fixed(...)`. Cũng cần dọn dữ liệu hoặc tạo store riêng để test không ảnh hưởng lẫn nhau. Nếu adapter là Map, test không chứng minh dữ liệu bền vững sau khi JVM restart.

## 13. Những lỗi tích hợp thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Không inject được repository | Package repository nằm ngoài phạm vi `@EnableMapRepositories` | Kiểm tra `basePackages`/`basePackageClasses`. |
| ID của entity mới vẫn null | Template/generator chưa được nối hoặc repository không nhận entity là mới | Kiểm tra ID property, newness strategy và `IdentifierGenerator`. |
| `save()` không tạo mới entity có ID thủ công | Repository xem entity là đã tồn tại | Xác định rõ `@Version`/`Persistable` hoặc dùng template `insert()` khi phù hợp. |
| Derived query không tìm thấy kết quả | Tên property, kiểu dữ liệu hoặc query engine không khớp | Kiểm tra entity metadata và query method. |
| Template và repository đọc hai tập dữ liệu khác nhau | Chúng dùng adapter/store hoặc template bean khác nhau | Kiểm tra cấu hình bean và `keyValueTemplateRef`. |
| Dữ liệu mất sau restart | Dùng Map adapter trong bộ nhớ | Chọn backend có persistence và cấu hình backup/restore. |
| Nhiều instance thấy dữ liệu khác nhau | Mỗi JVM có Map store riêng | Dùng backend dùng chung. |
| `@Transactional` không rollback thao tác Map | Adapter không tham gia transaction manager | Chọn backend/adapter hỗ trợ transaction hoặc thiết kế bù trừ. |

## 14. Checklist xây dựng luồng nghiệp vụ

- Mô hình hóa entity với `@Id` và `@KeySpace` rõ ràng.
- Bật repository scanning trong đúng package nếu chọn repository.
- Đặt quy tắc nghiệp vụ trong service, giữ controller ở vai trò HTTP.
- Dùng repository cho CRUD/derived query ổn định.
- Dùng `KeyValueTemplate` cho thao tác trực tiếp hoặc query động.
- Xác định rõ insert/update và chiến lược cấp ID.
- Phân biệt đóng trạng thái nghiệp vụ với xóa vật lý.
- Kiểm tra semantics transaction, concurrency và độ bền theo adapter/backend.
- Chuyển lỗi ở đúng ranh giới, không che giấu `DataAccessException`.
- Viết unit test cho quy tắc nghiệp vụ và integration test cho mapping/repository/template.

Một luồng ứng dụng tốt giữ controller, service và tầng truy cập dữ liệu có trách nhiệm rõ ràng. Repository giúp service diễn đạt thao tác nghiệp vụ thường gặp; `KeyValueTemplate` cung cấp quyền điều khiển chi tiết khi cần. Cả hai đều dựa vào adapter, vì vậy lựa chọn backend phải phù hợp với vòng đời, concurrency, transaction và độ bền mà nghiệp vụ yêu cầu.

## Tài liệu tham khảo

- [Spring Data KeyValue — Template API](https://docs.spring.io/spring-data/keyvalue/reference/keyvalue/template.html)
- [Spring Data KeyValue — `KeyValueOperations` API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/KeyValueOperations.html)
- [Spring Data KeyValue — `KeyValueTemplate` API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/KeyValueTemplate.html)
- [Spring Data KeyValue — Repository Core Concepts](https://docs.spring.io/spring-data/keyvalue/reference/repositories/core-concepts.html)
- [Spring Data KeyValue — Defining Query Methods](https://docs.spring.io/spring-data/keyvalue/reference/repositories/query-methods-details.html)
- [Spring Data KeyValue — `EnableMapRepositories` API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/map/repository/config/EnableMapRepositories.html)
- [Spring Data Commons — Entity State Detection Strategies](https://docs.spring.io/spring-data/commons/reference/is-new-state-detection.html)
