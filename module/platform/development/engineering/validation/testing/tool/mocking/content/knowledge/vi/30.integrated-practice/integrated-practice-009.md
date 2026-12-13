# So sánh mock, fake và integration test trên cùng một ranh giới

## 1. Ba cách kiểm thử cùng một hợp đồng, nhưng trả lời ba câu hỏi khác nhau

Khi kiểm thử Java, câu hỏi không chỉ là “có dùng Mockito hay không?”. Điều quan trọng hơn là **đặt ranh giới kiểm thử ở đâu** và **cần bằng chứng gì** về hành vi ứng dụng.

Giả sử một service đăng ký nhận bản tin phụ thuộc vào `SubscriberRepository`. Service phải kiểm tra email đã tồn tại hay chưa, tạo bản ghi cho email mới và không tạo bản ghi thứ hai khi email đã đăng ký. Chúng ta có thể kiểm thử cùng ranh giới đó theo ba cách:

1. **Mock:** Mockito thay repository bằng object được cấu hình phản hồi cho từng kịch bản. Test xác minh **logic điều phối và lời gọi** của service.
2. **Fake:** Một repository bằng `Map` chạy trong bộ nhớ, lưu trạng thái thật giữa các lần gọi. Test xác minh **hành vi qua nhiều thao tác** mà không cần database.
3. **Integration test:** Repository JDBC thật làm việc với một database thử nghiệm. Test xác minh **SQL, ánh xạ dữ liệu và ràng buộc schema** ngoài hành vi của service.

Ba cách đều hữu ích, nhưng **không thể thay thế hoàn toàn cho nhau**. Một `verify(repository).save(...)` trên mock không có nghĩa dữ liệu đã được lưu; một fake lưu dữ liệu đúng không có nghĩa câu `INSERT` trong production đúng; và một integration test xanh cũng không có nghĩa các nhánh lỗi của service đã được kiểm thử đủ.

**Mục tiêu của bài:** So sánh **mock, fake và integration test trên cùng một ranh giới** `SubscriberRepository`, với code Java 17, JUnit Jupiter và Mockito; từ đó chọn test double đúng mục đích, tránh test quá giòn khi refactor.

Trong module `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`, ta đã dùng stubbing, argument matcher, `verify`, `ArgumentCaptor` và phân biệt mock/stub/fake/spy. Bài thực hành tổng hợp này kết nối các kỹ thuật ấy thành một chiến lược kiểm thử nhiều tầng.

### Sau bài học, bạn có thể

- Nói rõ **đơn vị đang kiểm thử** và trách nhiệm của `SubscriberRepository`.
- Viết một unit test Mockito mà không gọi database.
- Tạo fake lưu trạng thái có vòng đời độc lập cho mỗi test.
- Viết một JDBC integration test với schema thật trong H2 thử nghiệm.
- Phân biệt các bảo đảm về SQL/schema, trạng thái, tương tác và quy tắc nghiệp vụ.
- Nhận diện khoảng cách giữa fake H2 và cơ sở dữ liệu production.
- Chọn cách phối hợp các test vừa đủ mà vẫn giữ refactor linh hoạt.

## 2. Kiến trúc mẫu: cổng repository nằm giữa nghiệp vụ và hạ tầng

```mermaid
flowchart LR
    T["JUnit test"] --> S["RegistrationService thật"]
    S --> P["SubscriberRepository (port)"]
    M["Mockito mock"] -.->|test service| P
    F["InMemorySubscriberRepository (fake)"] -.->|test trạng thái| P
    J["JdbcSubscriberRepository (adapter thật)"] -.->|implements| P
    J --> D[("H2/PostgreSQL database")]
```

Trong code production, service chỉ biết interface `SubscriberRepository`. Nó **không** biết JDBC, bảng SQL, H2 hay `HashMap`. Mỗi test lựa chọn một implementation của **cùng một interface**:

| Tầng | Object chạy thật | Object được thay hoặc kiểm soát | Hợp đồng chính |
| --- | --- | --- | --- |
| Unit test với mock | `RegistrationService`, domain records | `SubscriberRepository` được Mockito tạo | Quyết định nghiệp vụ và invocation |
| Test service với fake | `RegistrationService`, fake repository, domain records | Không có DB ngoài; dữ liệu lưu bằng `Map` | Chuỗi thao tác đọc/ghi và trạng thái |
| Integration test JDBC | `RegistrationService`, `JdbcSubscriberRepository`, SQL engine thử nghiệm | Hệ DB thử nghiệm có schema kiểm soát | SQL, mapping, constraint và phối hợp service–repository |

Đừng gọi test dùng fake là *integration test với database thật* chỉ vì có hai class phối hợp. Fake vẫn là một **test double**. Ngược lại, integration test có thể dùng H2 trong bộ nhớ: điều làm nó khác fake là SQL đi qua một **database engine**, dù chưa phải PostgreSQL production.

## 3. Quy định chung cho ba bộ test

Để so sánh công bằng, ta giữ nguyên nghiệp vụ và đầu vào trong cả ba trường hợp.

**Hợp đồng giả định:**

- `subscriberId` khác `null` và không rỗng.
- Email được `trim` và chuyển chữ thường bằng `Locale.ROOT` trước khi truy vấn/lưu.
- Email trong ví dụ tối thiểu phải có phần trước và sau ký tự `@`.
- Nếu email chưa tồn tại, service lưu một `Subscriber` và trả `CREATED`.
- Nếu email đã tồn tại, trả `ALREADY_REGISTERED` cùng ID hiện có, **không lưu thêm**.
- Repository bảo đảm mỗi email chỉ được lưu một lần; JDBC adapter dựa vào ràng buộc unique của database.

Việc chuẩn hóa email bằng cách chuyển toàn bộ sang chữ thường là **quy tắc giả định của bài học**, không phải lựa chọn đúng cho mọi hệ thống email. Production cần xác định chính sách canonicalization theo yêu cầu, Unicode và quy định định danh thực tế. Validation với ký tự `@` cũng chỉ là ví dụ tối thiểu, **không** phải trình kiểm tra RFC đầy đủ.

### Bộ ba kịch bản dùng để đối chiếu

| Kịch bản | Input | Kỳ vọng |
| --- | --- | --- |
| Tạo mới | ID `S-1`, email `" LAN@Example.Test "` | Chuẩn hóa thành `lan@example.test`; lưu đúng một bản ghi; trả `CREATED(S-1)` |
| Đã tồn tại | Đăng ký cùng email bằng ID `S-2` | Trả `ALREADY_REGISTERED(S-1)`; không tạo bản ghi thứ hai |
| Trùng ở tầng lưu trữ | Bỏ qua service, gọi `save(...)` hai lần cùng email | Repository phải từ chối duplicate; database cần thực thi unique constraint |

Kịch bản thứ ba **không được chứng minh** chỉ bằng Mockito `verify(...)`. Nó phải được kiểm tra ở implementation lưu trữ.

## 4. Code production dùng chung cho cả ba cách

Mọi file production dưới đây nằm trong package `com.example.subscription`, tại `src/main/java/com/example/subscription/`. Mỗi khai báo `public` cần một file Java cùng tên.

### 4.1. Domain record `Subscriber`

File `Subscriber.java`:

```java
package com.example.subscription;

public record Subscriber(String id, String email) {
    public Subscriber {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("id is required");
        }
        if (email == null || email.isBlank()
                || !email.contains("@")) {
            throw new IllegalArgumentException("email is required");
        }
    }
}
```

Đây là object miền **thật**. Mock repository không có nghĩa phải mock `Subscriber`. Record cung cấp equality theo giá trị, hữu ích khi so sánh expected trong test.

### 4.2. Kết quả miền

`RegistrationOutcome.java`:

```java
package com.example.subscription;

public enum RegistrationOutcome {
    CREATED,
    ALREADY_REGISTERED
}
```

`RegistrationResult.java`:

```java
package com.example.subscription;

public record RegistrationResult(
        RegistrationOutcome outcome,
        String subscriberId) {}
```

### 4.3. Một interface repository, không ba interface riêng

`SubscriberRepository.java`:

```java
package com.example.subscription;

import java.util.Optional;

public interface SubscriberRepository {
    Optional<Subscriber> findByEmail(String normalizedEmail);
    void save(Subscriber subscriber);
}
```

Hai hành vi đủ cho bài học:

- `findByEmail(...)` tra cứu bằng email đã chuẩn hóa.
- `save(...)` lưu object; nếu một constraint bị vi phạm, implementation có thể báo lỗi theo hợp đồng của nó.

Đừng đưa `Connection`, `ResultSet` hoặc `HashMap` vào interface. Những thứ đó thuộc **implementation**, không thuộc ngôn ngữ nghiệp vụ.

### 4.4. SUT thật: `RegistrationService`

File `RegistrationService.java`:

```java
package com.example.subscription;

import java.util.Locale;
import java.util.Objects;
import java.util.Optional;

public final class RegistrationService {
    private final SubscriberRepository repository;

    public RegistrationService(SubscriberRepository repository) {
        this.repository = Objects.requireNonNull(repository, "repository");
    }

    public RegistrationResult register(
            String subscriberId, String rawEmail) {
        if (subscriberId == null || subscriberId.isBlank()
                || rawEmail == null) {
            throw new IllegalArgumentException("Invalid registration");
        }

        String email = rawEmail.trim().toLowerCase(Locale.ROOT);
        int at = email.indexOf('@');
        if (at <= 0 || at == email.length() - 1) {
            throw new IllegalArgumentException("Invalid email");
        }

        Optional<Subscriber> existing = repository.findByEmail(email);
        if (existing.isPresent()) {
            return new RegistrationResult(
                    RegistrationOutcome.ALREADY_REGISTERED,
                    existing.get().id());
        }

        repository.save(new Subscriber(subscriberId, email));
        return new RegistrationResult(
                RegistrationOutcome.CREATED, subscriberId);
    }
}
```

Service biết **khi nào** phải đọc/lưu, nhưng không biết dữ liệu được cất trong mock, `Map` hay SQL table. Trong cả ba bộ test, **service không hề bị mock**.

### 4.5. Về tính nguyên tử và tranh chấp đồng thời

Luồng `findByEmail → save` có một khoảng hở *check-then-act*: hai request chạy đồng thời có thể cùng đọc “chưa tồn tại” rồi cùng cố insert. Mock unit test hoặc fake không đồng bộ sẽ không phát hiện đầy đủ race này.

Với database thật, unique constraint vẫn chặn duplicate nhưng một request có thể nhận lỗi insert. **Service ví dụ không tự chuyển lỗi tranh chấp thành `ALREADY_REGISTERED`.** Trong production cần thiết kế idempotency, transaction/unique-violation handling hoặc một thao tác lưu atomic theo semantics DB và yêu cầu nghiệp vụ.

Đừng kết luận “đã xử lý an toàn cạnh tranh” chỉ vì test đăng ký cùng email **tuần tự** hai lần đều pass.

## 5. Cách 1 — Unit test dùng Mockito mock repository

### 5.1. Mục tiêu

Ở cách này, ta muốn biết:

- Email có được chuẩn hóa trước khi truy vấn không?
- Nếu chưa có subscriber, service có yêu cầu lưu **đúng object** không?
- Nếu đã có, service có trả ID cũ và **không gọi `save`** không?
- Đầu vào sai có bị từ chối trước khi chạm repository không?

Không mở database, không chạy SQL và không kiểm tra schema.

### 5.2. Bộ test JUnit Jupiter + Mockito

File `src/test/java/com/example/subscription/RegistrationServiceMockTest.java`:

```java
package com.example.subscription;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import java.util.Optional;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class RegistrationServiceMockTest {
    @Mock SubscriberRepository repository;

    // Mỗi test có mock mới qua MockitoExtension.
    @Test
    void savesNormalizedEmailWhenSubscriberIsNew() {
        RegistrationService service = new RegistrationService(repository);
        when(repository.findByEmail("lan@example.test"))
                .thenReturn(Optional.empty());

        RegistrationResult result =
                service.register("S-1", " LAN@Example.Test ");

        assertEquals(
                new RegistrationResult(RegistrationOutcome.CREATED, "S-1"),
                result);
        verify(repository).findByEmail("lan@example.test");

        ArgumentCaptor<Subscriber> captor =
                ArgumentCaptor.forClass(Subscriber.class);
        verify(repository).save(captor.capture());
        assertEquals(new Subscriber("S-1", "lan@example.test"),
                captor.getValue());
    }

    @Test
    void doesNotSaveAgainWhenEmailAlreadyExists() {
        RegistrationService service = new RegistrationService(repository);
        when(repository.findByEmail("lan@example.test"))
                .thenReturn(Optional.of(
                        new Subscriber("S-1", "lan@example.test")));

        RegistrationResult result =
                service.register("S-2", "LAN@example.test");

        assertEquals(
                new RegistrationResult(
                        RegistrationOutcome.ALREADY_REGISTERED, "S-1"),
                result);
        verify(repository, never()).save(any(Subscriber.class));
    }

    @Test
    void invalidEmailDoesNotTouchRepository() {
        RegistrationService service = new RegistrationService(repository);

        assertThrows(IllegalArgumentException.class,
                () -> service.register("S-3", "not-an-email"));

        verifyNoInteractions(repository);
    }
}
```

### 5.3. Đọc kết quả của mock test

`when(repository.findByEmail(...)).thenReturn(...)` chỉ tạo phản hồi giả; nó không lưu dữ liệu. `verify(repository).save(...)` chứng minh service đã yêu cầu lưu, **không chứng minh một dòng tồn tại trong DB**.

Ở test tạo mới, `ArgumentCaptor` giúp kiểm tra chính xác email đã chuẩn hóa; vì `Subscriber` là record, test cũng có thể ngắn hơn bằng:

```java
verify(repository).save(
        new Subscriber("S-1", "lan@example.test"));
```

Chọn một trong hai kiểu theo nhu cầu. Captor hữu ích khi command có nhiều field; direct equality ngắn và rõ khi payload đơn giản. Không cần dùng cả hai verification cho **cùng một invocation**.

Ở nhánh đã tồn tại, `never().save(...)` là kiểm chứng có ý nghĩa: hợp đồng **cấm tạo thêm bản ghi**. Nhưng không nên áp dụng `verifyNoMoreInteractions(...)` cho mọi mock để khóa test vào từng bước triển khai. Nếu service được refactor vẫn giữ kết quả và side effect, test không nên vỡ vô cớ.

### 5.4. Điều Mockito không thể bảo đảm ở đây

Nếu adapter JDBC thật có SQL sai như:

```sql
INSERT INTO subscribers (subscriber_id, email_address) VALUES (?, ?);
```

trong khi schema có cột `email`, cả ba mock test vẫn có thể xanh. Chúng **không gọi adapter**, nên không thể tìm thấy lỗi tên cột, transaction, unique constraint hoặc kiểu dữ liệu database.

## 6. Cách 2 — Fake repository có trạng thái trong bộ nhớ

Mock phù hợp để lập trình phản hồi và xác minh tương tác cụ thể. Nhưng nếu một kịch bản đòi nhiều thao tác *ghi rồi đọc*, việc stub từng lần gọi có thể trở nên cồng kềnh:

```java
when(repository.findByEmail("lan@example.test"))
        .thenReturn(Optional.empty())
        .thenReturn(Optional.of(
                new Subscriber("S-1", "lan@example.test")));
```

Stubbing nối tiếp như vậy diễn tả **lịch trình phản hồi do test đặt**, không tự thực hiện logic lưu trữ. Một fake có trạng thái sẽ tự phản ánh lần `save(...)` qua lần `findByEmail(...)` sau đó.

### 6.1. Fake là implementation thật của interface, nhưng không phải DB thật

Đặt `InMemorySubscriberRepository.java` trong `src/test/java/com/example/subscription/`:

```java
package com.example.subscription;

import java.util.HashMap;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;

final class InMemorySubscriberRepository implements SubscriberRepository {
    private final Map<String, Subscriber> byEmail = new HashMap<>();

    @Override
    public Optional<Subscriber> findByEmail(String normalizedEmail) {
        return Optional.ofNullable(byEmail.get(normalizedEmail));
    }

    @Override
    public void save(Subscriber subscriber) {
        Objects.requireNonNull(subscriber, "subscriber");
        if (byEmail.containsKey(subscriber.email())) {
            throw new IllegalStateException("Duplicate email");
        }
        byEmail.put(subscriber.email(), subscriber);
    }

    int size() {
        return byEmail.size();
    }
}
```

Fake này thực thi hai method và có state. Nó không dùng Mockito, SQL, transaction hay JPA. Nó cố tình chỉ mô phỏng uniqueness theo **email**; chưa mô phỏng đầy đủ primary key theo ID, isolation, collation hoặc tính nguyên tử dưới concurrency.

Đây là **giới hạn được ghi rõ**, không phải lý do kết luận fake luôn đáng tin như production. Nếu dùng fake rộng rãi, cần test chính hợp đồng mà fake tuyên bố hỗ trợ.

### 6.2. Test với cùng service nhưng không stub repository

File `src/test/java/com/example/subscription/RegistrationServiceFakeTest.java`:

```java
package com.example.subscription;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import java.util.Optional;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class RegistrationServiceFakeTest {
    private InMemorySubscriberRepository repository;
    private RegistrationService service;

    @BeforeEach
    void setUp() {
        // Fresh state cho từng test, không dùng static shared fake.
        repository = new InMemorySubscriberRepository();
        service = new RegistrationService(repository);
    }

    @Test
    void writeThenReadUsesSameStoredSubscriber() {
        RegistrationResult created =
                service.register("S-1", " LAN@Example.Test ");

        assertEquals(
                new RegistrationResult(RegistrationOutcome.CREATED, "S-1"),
                created);
        assertEquals(
                Optional.of(new Subscriber("S-1", "lan@example.test")),
                repository.findByEmail("lan@example.test"));
        assertEquals(1, repository.size());
    }

    @Test
    void repeatedRegistrationDoesNotCreateSecondRecord() {
        assertEquals(
                RegistrationOutcome.CREATED,
                service.register("S-1", "LAN@example.test").outcome());

        RegistrationResult second =
                service.register("S-2", "lan@example.test");

        assertEquals(
                new RegistrationResult(
                        RegistrationOutcome.ALREADY_REGISTERED, "S-1"),
                second);
        assertEquals(1, repository.size());
    }

    @Test
    void fakeRejectsDuplicateEmailAtStorageBoundary() {
        repository.save(new Subscriber("S-1", "lan@example.test"));

        assertThrows(IllegalStateException.class,
                () -> repository.save(
                        new Subscriber("S-2", "lan@example.test")));
        assertEquals(1, repository.size());
    }
}
```

### 6.3. Giá trị và giới hạn của fake

So với Mockito mock, fake cho phép kiểm tra **tính nhất quán qua một chuỗi thao tác** mà không định nghĩa từng `thenReturn(...)`. Nếu service gọi `save(...)` với sai email, lần đọc sau có thể phát hiện khác biệt.

Tuy nhiên fake ở trên vẫn có những khác biệt rõ so với database:

- `HashMap` không thực thi câu SQL, mapping tên cột hay JDBC parameter binding.
- Nó không có primary-key constraint độc lập trên `subscriber_id`.
- Không có transaction rollback, isolation, deadlock, retry hoặc lỗi kết nối.
- So sánh khóa `String` không nhất thiết giống collation/case sensitivity của database.
- Không thread-safe; kiểm tra hai request concurrent trên fake này có thể cho kết quả sai lệch.
- Nó có thể chứa **cùng bug với production** nếu cả hai implementation được viết từ cùng giả định sai.

Vì vậy, test với fake thường bổ sung cho unit test, không được gọi là bằng chứng SQL production đúng.

## 7. Cách 3 — Integration test với JDBC repository và database

Bây giờ giữ nguyên `SubscriberRepository` và `RegistrationService`, nhưng thay implementation bằng một adapter **thực sự chạy SQL**. Trong ví dụ, ta dùng H2 in-memory để test gọn và chạy độc lập, không phụ thuộc một server DB ngoài.

**Phân biệt quan trọng:**

- H2 ở đây là **database engine thực**; `JdbcSubscriberRepository` là adapter JDBC thật. Vì vậy bài test là **integration test với H2**.
- H2 **không phải PostgreSQL/MySQL production**. Test pass trên H2 chỉ chứng minh contract với H2 và schema đã tạo trong test, không xác minh hoàn toàn dialect, index, collation hay migration của production.
- Nếu mục tiêu là tương thích database production, dùng cùng loại engine và schema/migration thực, ví dụ PostgreSQL qua Testcontainers.

### 7.1. Schema SQL có ràng buộc độc lập với Java

Tạo bảng thử nghiệm:

```sql
CREATE TABLE subscribers (
    subscriber_id VARCHAR(64) PRIMARY KEY,
    email VARCHAR(320) NOT NULL UNIQUE
);
```

Khác với mock, database engine ở đây sẽ thực thi thực tế:

- `INSERT` vào các cột đã khai báo.
- `SELECT` theo email.
- Ràng buộc `PRIMARY KEY` cho ID.
- Ràng buộc `NOT NULL` và `UNIQUE` cho email.

Giá trị `VARCHAR(320)` là giới hạn minh họa. Production có thể cần kiểu/collation/index khác tùy DB và quy định miền.

### 7.2. Ngoại lệ hạ tầng cho adapter

File `RepositoryAccessException.java`, trong production package:

```java
package com.example.subscription;

import java.sql.SQLException;

public final class RepositoryAccessException extends RuntimeException {
    public RepositoryAccessException(String operation, SQLException cause) {
        super("Repository operation failed: " + operation, cause);
    }
}
```

Adapter dùng exception này để không rò `SQLException` checked vào interface miền. Trong production, có thể cần phân loại lỗi unique violation với lỗi kết nối/timeout thay vì gom chung; bài này cố ý giữ mức tối thiểu và **không nuốt lỗi**.

### 7.3. Implementation JDBC thực

File `JdbcSubscriberRepository.java`:

```java
package com.example.subscription;

import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Objects;
import java.util.Optional;

import javax.sql.DataSource;

public final class JdbcSubscriberRepository implements SubscriberRepository {
    private final DataSource dataSource;

    public JdbcSubscriberRepository(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource, "dataSource");
    }

    @Override
    public Optional<Subscriber> findByEmail(String normalizedEmail) {
        String sql = """
                SELECT subscriber_id, email
                FROM subscribers
                WHERE email = ?
                """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement =
                     connection.prepareStatement(sql)) {

            statement.setString(1, normalizedEmail);

            try (ResultSet rows = statement.executeQuery()) {
                if (!rows.next()) {
                    return Optional.empty();
                }
                return Optional.of(new Subscriber(
                        rows.getString("subscriber_id"),
                        rows.getString("email")));
            }
        } catch (SQLException error) {
            throw new RepositoryAccessException("findByEmail", error);
        }
    }

    @Override
    public void save(Subscriber subscriber) {
        Objects.requireNonNull(subscriber, "subscriber");
        String sql = """
                INSERT INTO subscribers (subscriber_id, email)
                VALUES (?, ?)
                """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement =
                     connection.prepareStatement(sql)) {

            statement.setString(1, subscriber.id());
            statement.setString(2, subscriber.email());
            statement.executeUpdate();
        } catch (SQLException error) {
            throw new RepositoryAccessException("save", error);
        }
    }
}
```

Đoạn này dùng `PreparedStatement`, không nối email trực tiếp vào SQL string. Nó tự đóng connection/statement/result set nhờ `try-with-resources`. Đây là một implementation JDBC tối thiểu: mỗi method lấy connection riêng và tự commit theo mặc định của `DataSource`; nó **không triển khai một transaction bao trùm** `findByEmail → save`.

Với hệ thống có transaction nghiệp vụ, tầng transaction/persistence phải được thiết kế riêng. Bài không ngụ ý code này giải quyết race condition hoặc transaction consistency trong production.

### 7.4. Dependency cần cho test

Trong dự án Java có dependency management tương thích, các thành phần cần thiết:

```text
Production:
  Java 17+
  java.sql và javax.sql (JDK)
  JDBC driver tương ứng với database production (nếu cần)

Test:
  org.junit.jupiter:junit-jupiter
  org.mockito:mockito-junit-jupiter  (chỉ cần cho mock tests)
  com.h2database:h2               (H2 JDBC driver cho integration tests)
```

Ví dụ không khóa version cụ thể: dùng BOM/version catalog của dự án để chọn phiên bản JUnit Jupiter, Mockito và H2 tương thích. Mockito không bắt buộc trong test JDBC; đó là một lợi ích của việc tách các loại test.

### 7.5. Integration test hoàn chỉnh với H2

Đặt file `src/test/java/com/example/subscription/RegistrationServiceJdbcIntegrationTest.java`:

```java
package com.example.subscription;

import org.h2.jdbcx.JdbcDataSource;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.Optional;
import java.util.UUID;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

class RegistrationServiceJdbcIntegrationTest {
    private JdbcDataSource dataSource;
    private JdbcSubscriberRepository repository;
    private RegistrationService service;

    @BeforeEach
    void setUp() throws SQLException {
        String databaseName = "subscribers_"
                + UUID.randomUUID().toString().replace("-", "");

        dataSource = new JdbcDataSource();
        dataSource.setURL(
                "jdbc:h2:mem:" + databaseName + ";DB_CLOSE_DELAY=-1");

        try (Connection connection = dataSource.getConnection();
             Statement statement = connection.createStatement()) {
            statement.executeUpdate("""
                    CREATE TABLE subscribers (
                        subscriber_id VARCHAR(64) PRIMARY KEY,
                        email VARCHAR(320) NOT NULL UNIQUE
                    )
                    """);
        }

        repository = new JdbcSubscriberRepository(dataSource);
        service = new RegistrationService(repository);
    }

    @Test
    void registersAndPersistsRowInActualDatabase() throws SQLException {
        RegistrationResult result =
                service.register("S-1", " LAN@Example.Test ");

        assertEquals(
                new RegistrationResult(RegistrationOutcome.CREATED, "S-1"),
                result);
        assertEquals(
                Optional.of(new Subscriber("S-1", "lan@example.test")),
                repository.findByEmail("lan@example.test"));

        // Kiểm tra độc lập qua JDBC, không chỉ đọc bằng chính adapter.
        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(
                     "SELECT subscriber_id, email " +
                     "FROM subscribers WHERE email = ?")) {

            statement.setString(1, "lan@example.test");
            try (ResultSet rows = statement.executeQuery()) {
                assertTrue(rows.next());
                assertEquals("S-1", rows.getString("subscriber_id"));
                assertEquals("lan@example.test", rows.getString("email"));
                assertFalse(rows.next());
            }
        }
    }

    @Test
    void registeringSameEmailTwicePersistsOnlyOneRow()
            throws SQLException {
        RegistrationResult first =
                service.register("S-1", "lan@example.test");
        RegistrationResult second =
                service.register("S-2", "LAN@EXAMPLE.TEST");

        assertEquals(RegistrationOutcome.CREATED, first.outcome());
        assertEquals(
                new RegistrationResult(
                        RegistrationOutcome.ALREADY_REGISTERED, "S-1"),
                second);

        try (Connection connection = dataSource.getConnection();
             Statement statement = connection.createStatement();
             ResultSet rows = statement.executeQuery(
                     "SELECT COUNT(*) FROM subscribers")) {
            assertTrue(rows.next());
            assertEquals(1, rows.getInt(1));
        }
    }

    @Test
    void databaseEnforcesUniqueEmailEvenWithoutServiceCheck() {
        repository.save(new Subscriber("S-1", "lan@example.test"));

        RepositoryAccessException error =
                assertThrows(RepositoryAccessException.class,
                        () -> repository.save(
                                new Subscriber("S-2", "lan@example.test")));

        // H2 dùng SQLState 23505 cho vi phạm unique constraint.
        SQLException sqlError = (SQLException) error.getCause();
        assertEquals("23505", sqlError.getSQLState());
    }
}
```

**Tại sao database có tên riêng mỗi test?** Với H2 `mem:` và `DB_CLOSE_DELAY=-1`, dữ liệu tồn tại qua các connection cho tới khi JVM đóng database. Đặt database name duy nhất tránh test A vô tình đọc record của test B khi chạy song song. Trong suite lớn cần xem xét chi phí lưu các database này và chiến lược cleanup, nhưng ý tưởng quan trọng là **test isolation**.

### 7.6. Test JDBC này bảo đảm điều gì?

Test đầu kiểm tra đồng thời:

- Service chuẩn hóa email và trả kết quả đúng.
- Adapter thực hiện `INSERT` đúng schema.
- `findByEmail` thực hiện `SELECT` và chuyển dữ liệu JDBC thành `Subscriber`.
- Query **độc lập với method repository** đọc được hàng đã lưu. Điều này hạn chế nguy cơ cả `save` và `findByEmail` cùng sai một cách khiến test round-trip vẫn xanh.

Test duplicate gọi **adapter trực tiếp**, bỏ qua bước `findByEmail` của service. Nhờ đó ta có bằng chứng riêng rằng **database engine thực thi ràng buộc unique**; fake chỉ tự kiểm tra duplicate bằng `HashMap`.

Nếu `INSERT` dùng sai tên cột, bảng không tồn tại, bind parameter sai hoặc schema không có unique constraint, integration test sẽ có khả năng phát hiện — tùy kịch bản và assertion.

### 7.7. Những gì H2 vẫn chưa chứng minh

Mặc dù đã chạy JDBC thật, H2 **không bảo đảm**:

- PostgreSQL/MySQL sản xuất chấp nhận SQL syntax, casts, functions và data types tương tự.
- Collation, case sensitivity, normalization hoặc unique index hoạt động giống production.
- Migration Flyway/Liquibase thực tế đã tạo đúng schema production.
- Transaction isolation, lock, deadlock và concurrent insert có cùng semantics.
- Tầng network, pool, TLS, credentials hoặc quyền truy cập production được cấu hình đúng.

Với dự án dùng PostgreSQL, nên bổ sung integration test chạy **PostgreSQL thật qua Testcontainers** và áp dụng migration dự án, nhất là khi câu truy vấn hoặc tính nhất quán phụ thuộc vào đặc tính DB. Testcontainers yêu cầu Docker/container runtime phù hợp; vì vậy hãy phân loại và cấu hình pipeline để chạy ổn định.

## 8. Đối chiếu ba cách trên **cùng một kịch bản**

Giả sử người dùng đăng ký email `" LAN@Example.Test "` lần đầu rồi đăng ký lại dưới ID `S-2`.

| Câu hỏi | Mockito mock | In-memory fake | JDBC integration với H2 |
| --- | --- | --- | --- |
| Service chuẩn hóa email trước khi gọi port? | **Có**, verify exact argument | **Có**, đọc lại state theo email chuẩn | **Có**, kiểm tra bản ghi/query DB |
| Khi mới đăng ký, service yêu cầu `save`? | **Có**, `verify/ArgumentCaptor` | **Gián tiếp**, thấy state đã ghi | **Có**, thấy row thật trong bảng |
| Đọc lại có cùng bản ghi sau khi lưu? | Chỉ khi test tự lập trình successive stubs | **Có**, fake giữ state | **Có**, SELECT thực |
| Đăng ký lại không tạo bản ghi thứ hai? | **Có**, xác minh `never().save` trong nhánh existing | **Có**, `size() == 1` | **Có**, `COUNT(*) == 1` |
| SQL `INSERT`/`SELECT` đúng cột/bảng? | **Không** | **Không** | **Có**, với schema H2 |
| Database áp `UNIQUE` thật? | **Không** | **Không**, chỉ logic duplicate của fake | **Có**, với H2 |
| PostgreSQL production có cùng semantics? | **Không** | **Không** | **Chưa đủ**, nếu test chỉ chạy H2 |
| Chạy mà không cần DB engine? | **Có** | **Có** | **Không** |
| Test chậm/chứa nhiều hạ tầng? | Thường thấp nhất | Thấp | Cao hơn, phụ thuộc setup |
| Nguy cơ test giòn vì verify implementation? | Cao hơn nếu oververify | Thấp hơn nếu assert state | Thấp nếu assert outcome/schema, nhưng phụ thuộc SQL/schema thật |

**Không có một cột luôn thắng.** Mỗi loại test cung cấp một dạng bằng chứng khác nhau. Chọn theo rủi ro: logic điều phối, consistency trạng thái hay tương thích persistence.

### 8.1. Đừng dùng `verify(...)` thay cho kiểm tra dữ liệu đã lưu

```java
verify(repository).save(expectedSubscriber);
```

chỉ hợp lý với **mock** và khi yêu cầu thật sự quan tâm đến lời gọi. Với fake hoặc JDBC adapter thật, nên assert **trạng thái hoặc kết quả quan sát được**:

```java
assertEquals(
        Optional.of(new Subscriber("S-1", "lan@example.test")),
        repository.findByEmail("lan@example.test"));
```

Trong integration test, có thể kiểm tra thêm SQL row độc lập như mục 7.5. Cố spy JDBC repository chỉ để verify `save(...)` thường làm test tốn kém và phụ thuộc implementation mà không cải thiện bằng chứng SQL.

### 8.2. Đừng suy luận fake đã bắt được lỗi concurrency

Fake `HashMap` của bài này được tạo mới theo test và chạy tuần tự. Nó đủ để kiểm tra behavior *write then read*, nhưng không mô phỏng database transaction.

Nếu yêu cầu là “hai request đồng thời cùng đăng ký một email chỉ được tạo một row”, phải có test ranh giới và thiết kế production tương ứng: **database unique constraint**, xử lý duplicate exception/atomic operation và các kịch bản concurrent có đồng bộ hóa thực tế. Việc fake chạy đúng không thay cho những bằng chứng đó.

## 9. Một test contract có thể dùng lại cho fake và JDBC

Khi nhiều implementation tuân theo cùng interface, có thể tạo một **repository contract test** cho những tính chất chung. Ví dụ:

```java
package com.example.subscription;

import org.junit.jupiter.api.Test;

import java.util.Optional;

import static org.junit.jupiter.api.Assertions.assertEquals;

abstract class SubscriberRepositoryContractTest {
    protected abstract SubscriberRepository createEmptyRepository();

    @Test
    void savedSubscriberCanBeFoundByEmail() {
        SubscriberRepository repository = createEmptyRepository();
        Subscriber subscriber =
                new Subscriber("S-1", "lan@example.test");

        repository.save(subscriber);

        assertEquals(
                Optional.of(subscriber),
                repository.findByEmail("lan@example.test"));
    }
}
```

Mỗi implementation có thể cung cấp một subclass để tạo repository rỗng tương ứng:

- Fake subclass trả `new InMemorySubscriberRepository()`.
- JDBC subclass tạo database/schema thử nghiệm, rồi trả `new JdbcSubscriberRepository(dataSource)`.

Đây là **mẫu khung mở rộng**, không phải hai subclass hoàn chỉnh; có thể dùng setup H2 ở mục 7.5 khi hiện thực subclass JDBC. JUnit Jupiter hỗ trợ kế thừa `@Test` từ abstract test superclass.

Ưu điểm là cùng một quy tắc chung được thử ở cả fake và database. Tuy nhiên, contract test không loại bỏ sự cần thiết của **test riêng** cho SQL constraint, transaction, query hoặc giới hạn của từng implementation. Không cố trừu tượng hóa mọi assertion DB thành “contract chung” khiến test mất thông tin hữu ích.

## 10. Ranh giới nào nên mock, fake hay tích hợp?

Một số tiêu chí lựa chọn thực tế:

| Tiêu chí | Mock | Fake | Integration test |
| --- | --- | --- | --- |
| Mục tiêu test service theo nhánh | **Rất phù hợp** | Phù hợp nếu trạng thái giúp test dễ hơn | Có thể quá nặng cho mọi nhánh |
| Nhiều thao tác ghi/đọc liên tiếp | Stub từng kịch bản có thể cồng kềnh | **Rất phù hợp** | Phù hợp khi semantics DB quan trọng |
| Mô phỏng lỗi hạ tầng theo yêu cầu | `thenThrow(...)` trực tiếp | Phải viết fake hỗ trợ lỗi | Cần môi trường/kích hoạt lỗi |
| Chứng minh SQL/mapping/constraint | Không | Không | **Phù hợp** |
| Phụ thuộc môi trường, tốc độ | Thấp | Thấp | Cao hơn |
| Thay implementation adapter giữ nguyên port | Test thường không đổi | Test thường không đổi | Test adapter có thể cần đổi |
| Phát hiện lỗi trong fake | Không áp dụng | Cần contract tests riêng | DB test làm đối chứng |
| Bao phủ tương thích engine production | Không | Không | Chỉ khi dùng đúng engine/schema/migration |

### 10.1. Khi nên ưu tiên mock

Chọn Mockito mock khi mục đích là **quyết định nghiệp vụ của SUT** với nhiều kịch bản nhỏ:

- Có subscriber, không có subscriber.
- `save(...)` báo lỗi.
- Input sai không được chạm repository.
- Có hoặc không có side effect ở ranh giới.

Stub nên gắn với từng test, tránh một `@BeforeEach` khai báo mọi phản hồi. `verify(...)` cần đúng những tương tác thuộc hợp đồng; còn expected output phải độc lập với stub.

### 10.2. Khi fake đơn giản hơn mock

Chọn fake khi test cần mô hình trạng thái ổn định để thực thi nhiều bước:

- Lưu rồi đọc.
- Tạo rồi truy vấn từ một view khác.
- Đăng ký lặp lại.
- Test behavior của một thành phần cao hơn mà viết hàng chục `when(...)` sẽ che ý định.

Fake phải nhỏ, có quy tắc rõ, vòng đời test độc lập và được kiểm tra bằng contract tests. Nếu fake bắt đầu tự mô phỏng SQL dialect, transaction isolation, retry và migration, có thể bạn đang viết lại database trong bộ nhớ — nên dùng integration test.

### 10.3. Khi integration test là bắt buộc

Chọn integration test khi bug có thể chỉ nằm trong **sự phối hợp giữa adapter và hạ tầng**:

- SQL sai tên bảng/cột.
- JPA mapping khác schema.
- Unique/foreign-key/check constraint.
- Serialization HTTP, path/query/header hoặc status mapping.
- Transaction rollback/isolation.
- Các khác biệt DB engine hoặc API thật không có trong fake.

Integration test chỉ đáng tin trong phạm vi **hạ tầng mà nó thật sự chạy**. H2 test không phải bảo đảm PostgreSQL; mock HTTP response không chứng minh provider thật chấp nhận request.

## 11. Test lỗi: ba cách có ranh giới phát hiện khác nhau

Một cách đánh giá chất lượng là chủ động đưa lỗi vào từng tầng và xem test nào phải đỏ.

| Lỗi cố ý | Mock test | Fake test | JDBC integration test |
| --- | --- | --- | --- |
| Service quên chuẩn hóa email | **Bắt được** qua `verify(findByEmail)` exact | Có thể bắt qua state/đăng ký lặp lại | Có thể bắt qua stored row/query |
| Service gọi `save` hai lần | **Bắt được** nếu kiểm tra số lần | Fake chặn duplicate hoặc state bất thường | DB constraint chặn duplicate |
| Fake lưu nhầm key | Không kiểm thử fake | **Bắt được** khi write-read | Không liên quan fake |
| JDBC đổi `email` thành `email_address` | Không | Không | **Bắt được** khi query/insert |
| DB bỏ unique constraint | Không | Không | **Bắt được** với test insert trùng qua JDBC |
| Service đọc “đã tồn tại” rồi vẫn lưu | **Bắt được** bằng `never().save(...)` | Bắt được bằng duplicate/state | Có thể bị constraint chặn |
| PostgreSQL collation khác H2 | Không | Không | **Chưa chắc**, nếu chỉ test H2 |
| Hai request đồng thời cùng đăng ký email | Mock unit thông thường không đủ | Fake đồng bộ không đủ | Cần test concurrency/transaction đúng engine |

Chữ **“bắt được”** trong bảng mô tả **khả năng theo test đã thiết kế và assertion phù hợp**, không phải kết quả một lần chạy thực tế. Một integration test không assert duplicate sẽ không tự phát hiện việc mất constraint, dù nó sử dụng DB thật.

## 12. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Chỉ dùng mock rồi kết luận dữ liệu đã lưu thành công | Không có SQL hoặc database được thực thi | Bổ sung adapter/integration test |
| Dùng fake rồi gọi đó là “database thực” | Bỏ sót schema, transaction, collation, index | Ghi rõ giới hạn fake |
| Integration test chạy H2 nhưng kết luận PostgreSQL production đúng | Khác dialect/semantics | Dùng đúng engine và migration khi cần |
| Một fake static dùng chung toàn suite | Dữ liệu rò giữa test, flaky song song | Fake mới cho mỗi test |
| Mock luôn `RegistrationService` | Test không chạy logic nghiệp vụ | Tạo SUT thật |
| `verifyNoMoreInteractions(...)` khắp nơi | Khóa test vào implementation detail | Verify điều cấm/yêu cầu quan trọng |
| `anyString()` cho email khi normalization là hợp đồng | Che việc truyền sai email | Stub/verify đối số cụ thể |
| Fake luôn trả cùng subscriber | Không phản ánh state ghi/đọc | Viết fake có trạng thái hoặc dùng mock nếu chỉ cần stub |
| Integration test đọc lại qua cùng mapping mà không đối chứng | Cả write/read có thể cùng sai | Thêm SQL assertion độc lập khi phù hợp |
| Tin rằng check-then-save an toàn concurrent | Race dẫn đến duplicate exception | DB unique + atomic/idempotent design |
| Không có test database unique constraint | Lỗi migration/schema có thể lọt | Test insert trùng trực tiếp tại adapter |
| Kỳ vọng fake và DB phải giống mọi chi tiết lỗi | Giả lập quá phức tạp, dễ sai | Chia contract chung và semantics DB riêng |

## 13. Quy trình triển khai trong dự án thực

1. **Viết rõ hợp đồng port:** `findByEmail` và `save` phải có semantics, đầu vào, lỗi quan trọng được mô tả.
2. **Xác định đơn vị test:** Test `RegistrationService` khác với test `JdbcSubscriberRepository`.
3. **Viết vài mock unit tests có giá trị cao:** Branch đã tồn tại, tạo mới, validate input và lỗi từ repository.
4. **Thêm fake khi thật sự cần stateful scenarios:** Giữ fake nhỏ và per-test; không tạo chỉ vì muốn “mock nhiều kiểu”.
5. **Dùng contract test chung nếu có nhiều implementation:** Kiểm tra save/find, duplicate policy theo phần semantics được chia sẻ.
6. **Dùng integration test cho adapter:** Khởi tạo schema/fixture, chạy JDBC thật, xác minh dữ liệu qua một đường đọc độc lập.
7. **Với production DB quan trọng:** Chạy engine tương ứng và migration thật (có thể dùng Testcontainers), nhất là khi SQL/transaction/constraint khác biệt.
8. **Xác nhận test isolation:** Database name/schema/transaction rollback/cleanup phù hợp; không dựa vào thứ tự test.
9. **Giữ assertion dựa trên hợp đồng:** Không oververify call graph; không tính expected bằng chính implementation.
10. **Đánh giá lại khi refactor:** Thay JDBC bằng JPA không nên buộc sửa test service trên port, nhưng integration tests phải bảo vệ persistence mới.

## 14. Bài tập thực hành

1. **Cùng input, ba cách test.** Dùng ID `S-1` và email `" LAN@Example.Test "`. Viết test mock, fake và JDBC; với mỗi test nêu bằng chứng độc lập đã thu được.
2. **Xóa lời gọi `save`.** Tạm bỏ `repository.save(...)` trong service. Mock test nào đỏ? Fake/JDBC test nào phát hiện thiếu bản ghi? Vì sao một assertion chỉ kiểm tra `CREATED` là chưa đủ?
3. **Sai normalization.** Bỏ `toLowerCase(Locale.ROOT)` trong service. Dùng dữ liệu có chữ hoa, xác định assertion nào phân biệt code đúng/sai ở từng tầng.
4. **Thử duplicate.** Bỏ unique constraint trên `email` trong schema test. Chạy lại test `databaseEnforcesUniqueEmail...` và giải thích vì sao fake có thể vẫn chặn duplicate.
5. **Fake không giống DB.** Lưu hai subscriber khác email nhưng trùng `id`. Fake hiện tại và JDBC có cùng kết quả không? Xác định invariant nào fake chưa mô phỏng.
6. **Đổi SQL column.** Thay `WHERE email = ?` thành `WHERE email_address = ?`. Vì sao Mockito test và fake test không thấy lỗi? Test JDBC nào phải fail?
7. **Đọc độc lập.** Xóa assertion SQL trực tiếp, chỉ dùng `repository.findByEmail(...)` sau `save(...)`. Phân tích loại bug mà round-trip cùng adapter có thể bỏ sót.
8. **Cạnh tranh đồng thời.** Thiết kế (không cần chạy) hai request cùng `register` một email trên database. Dự đoán race có thể xảy ra, đề xuất unique constraint và cách xử lý exception/idempotency.
9. **Refactor adapter.** Thay JDBC bằng JPA nhưng giữ `SubscriberRepository`. Liệt kê test service nào giữ nguyên và integration test nào cần bổ sung/điều chỉnh.
10. **Tối ưu thời gian CI.** Có 100 kịch bản nhánh service và 8 kịch bản SQL. Đề xuất phân bổ mock/fake/integration test phù hợp, giải thích vì sao không cần 100 test đều chạy database.
11. **Review test giòn.** Xóa `verifyNoMoreInteractions(...)` không thuộc hợp đồng trong một unit test Mockito; giữ `verify(...).save(...)` hoặc `never().save(...)` nơi có ý nghĩa.
12. **Chọn công cụ cho HTTP port.** Áp dụng bảng so sánh với HTTP gateway: mock port cho service, fake khi cần mô phỏng trạng thái, HTTP mock server/WireMock cho adapter và contract test với provider khi cần. Nêu giới hạn từng tầng.

### Checklist tự đánh giá

- [ ] Tôi chỉ ra được **cùng một port** được mock, fake hoặc triển khai JDBC thật.
- [ ] Tôi phân biệt unit test Mockito với fake stateful test và integration test.
- [ ] Tôi biết `verify(save)` không đồng nghĩa bản ghi đã tồn tại.
- [ ] Tôi hiểu fake bằng `Map` không chạy SQL/transaction/constraint thật.
- [ ] Tôi có test JDBC xác minh SQL và schema trên database thử nghiệm.
- [ ] Tôi không đánh đồng H2 với engine/schema production.
- [ ] Tôi tạo fake/database độc lập cho từng test, tránh shared mutable state.
- [ ] Tôi kiểm tra cả kết quả nghiệp vụ lẫn side effect khi hợp đồng yêu cầu.
- [ ] Tôi biết dùng `ArgumentCaptor` hoặc direct equality cho payload, không oververify.
- [ ] Tôi nhận diện race giữa `findByEmail` và `save`.
- [ ] Tôi biết khi nào cần contract test dùng chung cho nhiều implementation.
- [ ] Tôi có thể giải thích một chiến lược kết hợp mock, fake và integration test với chi phí hợp lý.

**Ghi nhớ:** Cùng ranh giới `SubscriberRepository`, **Mockito mock** kiểm tra service điều phối đúng mà không đụng hạ tầng; **fake in-memory** kiểm tra các thao tác có trạng thái mà không chạy SQL; còn **JDBC integration test** kiểm tra adapter và database engine thực sự thực thi truy vấn, ánh xạ và ràng buộc. Không có lựa chọn nào chứng minh tất cả. Chọn đúng bằng chứng ở đúng tầng, giữ đối tượng miền/SUT thật, xác định giới hạn của test double và tránh verify chi tiết triển khai sẽ giúp bộ test vừa nhanh, vừa đáng tin khi refactor.
