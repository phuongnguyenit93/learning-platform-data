# Tránh false positive do chưa flush, chưa commit hoặc chưa tải lại dữ liệu

Một bài integration test tạo đơn hàng bằng Spring Data JPA, gọi `repository.save(order)` rồi kiểm `order.getStatus()` bằng `PAID` có thể xanh dù database **chưa nhận câu SQL UPDATE**, transaction **chưa commit**, hoặc trạng thái được kiểm chỉ là một entity đang nằm trong bộ nhớ của Hibernate. Kết quả xanh lúc này là **false positive**: assertion đúng đối với một lớp trạng thái trung gian nhưng không chứng minh được hành vi lưu trữ mà bài test tuyên bố bảo vệ.

Trong ứng dụng có API, service, database và messaging, ba câu hỏi phải được tách bạch:

1. **Đã flush chưa?** Những thay đổi đang chờ trong persistence context đã được đồng bộ thành các lệnh SQL gửi xuống database chưa?
2. **Đã commit chưa?** Database transaction chứa thay đổi đó đã kết thúc thành công để kết quả được công bố theo isolation level hay chưa?
3. **Đã tải lại dữ liệu đúng cách chưa?** Assertion có thật sự đọc trạng thái từ database, hay chỉ lấy lại đối tượng đã nằm trong JPA first-level cache?

Bài thuộc chương **Giao dịch** của học phần `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`, hướng tới thiết kế integration test xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc ngoài. Các ví dụ sử dụng JUnit Jupiter, Spring TestContext, Spring Data JPA, Testcontainers, fixture và kiểm soát transaction để xây dựng bộ kiểm thử đáng tin trong CI.

**Mục tiêu học tập:** phân biệt `persist/save`, `flush`, `commit` và `clear/refresh/reload`; viết assertion quan sát được đúng ranh giới; nhận diện lỗi bị che bởi `@Transactional` của test; và kiểm side effect sau commit như outbox event hoặc consumer bất đồng bộ.

## 1. Nhận diện false positive ở ba tầng

Giả sử hệ thống có một luồng tạo order:

```mermaid
flowchart LR
    A["HTTP / OrderService"] --> B["JPA EntityManager"]
    B --> C["Persistence context (first-level cache)"]
    C --> D["JDBC / SQL khi flush"]
    D --> E[("PostgreSQL transaction")]
    E --> F["COMMIT / ROLLBACK"]
    F --> G["Transaction khác đọc dữ liệu"]
    F --> H["Outbox / AFTER_COMMIT event"]
    H --> I[("Message broker / consumer")]
```

Mỗi tầng có một loại assertion khác nhau:

| Assertion quan sát | Điều nó chứng minh | Điều nó **chưa** chứng minh |
|---|---|---|
| `assertThat(order.getStatus()).isEqualTo("PAID")` ngay sau setter | Object Java có field `PAID` | JPA đã gửi SQL, database chấp nhận, transaction commit |
| `repository.findById(id)` trong cùng persistence context | Entity có thể được tìm bằng identity của context | Bắt buộc đã đọc lại row mới từ database |
| `entityManager.flush()` không ném lỗi | JPA đã cố đồng bộ những thay đổi cần flush | Transaction đã commit và bền vững đối với các transaction khác |
| Query JDBC trong **cùng** transaction | Database có thể thấy thay đổi chưa commit của transaction đó | Transaction khác cũng đã thấy |
| Query sau khi **service transaction commit** bằng transaction mới | Record đã được công bố cho phép đọc theo isolation phù hợp | Message async đã đến consumer, downstream đã xử lý |
| Đọc trạng thái downstream cuối cùng theo correlation ID | Kết quả tích hợp sau xử lý | Không tự chứng minh mọi trạng thái trung gian nếu test không quan sát |

**False positive** xuất hiện khi test kết luận mạnh hơn điều đã quan sát: “đã lưu bền vững” chỉ từ `save()`; “đã phát event sau commit” chỉ từ `verify(publisher).publish(...)`; hoặc “DB lưu đúng” từ một entity chưa được tải lại.

## 2. JPA persistence context là một bộ nhớ trạng thái có quy tắc riêng

`EntityManager` quản lý các **managed entities** trong một *persistence context*. Trong Hibernate, đây là nơi triển khai cơ chế identity map, dirty checking và write-behind.

Khi cùng một entity theo ID đã được quản lý trong một persistence context:

- Tìm lại cùng entity thường trả về **chính object đang managed**, không nhất thiết SELECT lại.
- Đổi field trên managed entity có thể chỉ đánh dấu entity bị thay đổi (*dirty*).
- Khi flush, Hibernate tính toán và gửi những SQL cần thiết theo mapping/flush mode.
- Khi commit, transaction manager yêu cầu hoàn tất transaction; với JPA/Hibernate thông thường, việc đồng bộ thay đổi còn chờ sẽ được thực hiện trước commit theo ngữ cảnh phù hợp.
- `clear()` tách các managed entities khỏi persistence context; query sau đó có thể buộc tải lại từ database.
- `refresh(entity)` yêu cầu nạp lại trạng thái persistent của **managed entity** từ database.

### 2.1. Vòng đời entity và hành vi cần phân biệt

| Thao tác | Tác động chính | Bẫy thường gặp |
|---|---|---|
| `new OrderEntity(...)` | Tạo object Java chưa được quản lý | Getter phản ánh bộ nhớ, không liên quan DB |
| `persist(entity)` | Đưa entity mới vào persistence context | Không bảo đảm mọi SQL INSERT đã chạy ngay |
| `repository.save(entity)` | Gọi persist hoặc merge tùy trạng thái entity và Spring Data JPA | Trả object không có nghĩa đã commit |
| Thay đổi field managed entity | Được dirty checking theo cơ chế JPA provider | Setter thành công không có nghĩa DB đã UPDATE |
| `entityManager.flush()` | Đồng bộ các thay đổi cần thiết xuống database trong transaction hiện tại | **Không commit** |
| `entityManager.clear()` | Detach toàn bộ managed entities | Có thể làm mất thay đổi đang chờ nếu chưa flush |
| `entityManager.refresh(entity)` | Nạp lại entity đang managed từ DB | Không được dùng với detached entity tùy API/provider |
| `findById(id)` | Lấy entity theo cơ chế JPA | Có thể phục vụ từ first-level cache |
| Transaction `commit` | Hoàn tất transaction theo DB/transaction manager | Không tự chứng minh mọi consumer async đã xử lý |

Không nên viết một quy tắc cứng “`save()` không bao giờ gửi SQL”. Ví dụ một số chiến lược sinh ID như `IDENTITY` có thể khiến INSERT thực thi sớm để lấy ID; query hoặc flush mode cũng có thể kích hoạt flush tự động. Điểm cần nhớ là **`save()` không phải API cam kết transaction đã commit**, và thời điểm phát SQL phụ thuộc mapping/provider/bối cảnh.

### 2.2. Dòng thời gian một UPDATE

```mermaid
sequenceDiagram
    participant T as JUnit Test
    participant S as Spring Service
    participant PC as JPA Persistence Context
    participant PG as PostgreSQL
    T->>S: changeStatus(orderId, PAID)
    S->>PC: load order / setStatus(PAID)
    Note over PC: Field trong Java = PAID
    S->>PC: flush()
    PC->>PG: UPDATE orders SET status='PAID'
    Note over PG: Row thay đổi trong transaction, chưa commit
    S->>PG: COMMIT
    PG-->>S: Commit thành công
    S-->>T: Return
    T->>PG: SELECT từ transaction/connection mới
    PG-->>T: PAID
```

Nếu test chỉ kiểm ngay sau `setStatus`, nó bỏ qua mọi lỗi có thể xảy ra ở UPDATE hoặc COMMIT. Nếu test chỉ flush nhưng bị rollback khi kết thúc, nó không chứng minh được trạng thái tồn tại **sau khi service trả về** trong một transaction thật.

## 3. Sai lầm thứ nhất: assertion trước khi flush

Xét một entity `OrderEntity` có `id`, `externalRef` và `status`. Giả sử domain service sửa trạng thái:

```java
OrderEntity order = orders.findById(id).orElseThrow();
order.setStatus("PAID");

// Anti-pattern: chỉ đang kiểm trạng thái object managed.
assertThat(order.getStatus()).isEqualTo("PAID");
```

Test trên có thể xanh ngay cả khi:

- Mapping `status` sai hoặc bị đánh dấu không cập nhật.
- SQL UPDATE vi phạm check constraint.
- Optimistic locking phát hiện conflict lúc flush.
- Database column hoặc schema migration không khớp.
- Bean service đang nằm trong một transaction sau đó sẽ rollback.

**Điều cần làm:** tạo một mốc buộc persistence layer giao tiếp database, thường bằng `flush`, rồi kiểm tiếp ở một ranh giới đọc phù hợp.

### 3.1. `flush` phát hiện những loại lỗi nào?

Ví dụ các vấn đề thường bị trì hoãn đến lúc SQL chạy:

| Lỗi | Có thể chỉ lộ khi flush/SQL? | Điều kiện |
|---|---|---|
| `NOT NULL` constraint | Có | INSERT/UPDATE thực thi |
| Unique constraint thông thường | Có | Khi PostgreSQL kiểm constraint; một số constraint có thể deferred |
| Foreign key | Có | Với constraint kiểm ngay; deferred constraint có thể chờ commit |
| Column length/type | Có | Khi database xử lý giá trị |
| Optimistic lock version mismatch | Có | Khi UPDATE/DELETE với version điều kiện được thực thi |
| Mapping sai tên cột/bảng | Có | Khi SQL thực sự chạy |
| Listener gắn với commit | **Không đủ** | Cần transaction commit thật |
| Deferred database constraint | **Không phải lúc nào** | Có thể chỉ được kiểm khi COMMIT |
| Consumer của broker nhận event | **Không đủ** | Cần publish/delivery và xử lý async |

**Flush là cột mốc hữu ích, không phải điểm cuối của bài integration test cần commit.**

### 3.2. Ví dụ: test unique constraint bằng PostgreSQL thực

Giả định migration tạo ràng buộc unique trên `users.email`, entity `UserEntity` có constructor nhận email và Spring Data `UserRepository`. Một test JPA slice có thể viết:

```java
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.boot.test.autoconfigure.jdbc.AutoConfigureTestDatabase;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@DataJpaTest
@AutoConfigureTestDatabase(
    replace = AutoConfigureTestDatabase.Replace.NONE
)
@Testcontainers
class UserUniqueConstraintIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine")
                    .withDatabaseName("users_it");

    @DynamicPropertySource
    static void db(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired
    UserRepository users;

    @Test
    void duplicateEmailIsRejectedWhenSqlIsExecuted() {
        String email =
            "it-" + UUID.randomUUID() + "@example.test";

        // Gửi INSERT thứ nhất xuống database.
        users.saveAndFlush(new UserEntity(email));

        // Không chỉ gọi save() rồi khẳng định hai object tồn tại.
        // Buộc database kiểm unique constraint.
        assertThatThrownBy(() ->
                users.saveAndFlush(new UserEntity(email))
        ).hasRootCauseInstanceOf(java.sql.SQLException.class);
    }
}
```

Đây là ví dụ định hướng, cần entity/repository, schema, migration và dependency thích hợp của ứng dụng. `hasRootCauseInstanceOf(SQLException.class)` minh họa kiểm nhóm nguyên nhân JDBC; trong project thực tế, cần kiểm wrapper/SQLState hoặc loại exception đúng theo Spring/Hibernate version. Với PostgreSQL unique constraint **không deferred**, lỗi sẽ xuất hiện khi statement gây vi phạm được thực thi. Nếu constraint là `DEFERRABLE INITIALLY DEFERRED`, lỗi có thể chỉ xuất hiện tại commit — bài test phải được thiết kế khác.

Sau một exception do flush, transaction có thể bị đánh dấu rollback-only hoặc ở trạng thái không thể tiếp tục thao tác bình thường. **Không cố thực hiện các assertion DB khác trong cùng transaction đã lỗi.** Chờ test transaction rollback và tạo transaction/test mới cho các bước độc lập.

### 3.3. `saveAndFlush` có phải luôn đúng?

`saveAndFlush` là API thuận tiện của Spring Data JPA nhưng:

- Nó flush persistence context, không chỉ một field của entity vừa save.
- Nó có thể làm các pending changes khác trong context được đẩy xuống database.
- Nó không thực hiện commit thay transaction manager.
- Lạm dụng `flush` sau mọi thao tác có thể làm test chậm và thay đổi timing so với code production.

Khi test nhắm vào constraint ở SQL boundary, flush có chủ đích là phù hợp. Khi test nhắm vào hành vi **service transaction**, thường tốt hơn gọi method `@Transactional` của application, để method commit bình thường rồi quan sát kết quả từ bên ngoài.

## 4. Sai lầm thứ hai: gọi `findById` nhưng chưa tải lại từ database

Một test phổ biến:

```java
OrderEntity order = orders.save(new OrderEntity(ref, "CREATED"));
order.setStatus("PAID");

OrderEntity found = orders.findById(order.getId()).orElseThrow();

// Có thể cùng object managed, chưa SELECT database.
assertThat(found.getStatus()).isEqualTo("PAID");
```

`findById` không bảo đảm có thêm một SQL SELECT nếu entity theo ID đã nằm trong first-level cache của `EntityManager`. Test lúc này kiểm nhất quán của object trong memory, chưa phải round-trip tới database.

### 4.1. Round-trip đáng tin trong cùng transaction: flush → clear → query

```java
OrderEntity order = orders.save(
    new OrderEntity("it-" + UUID.randomUUID(), "CREATED")
);

order.setStatus("PAID");

// (1) Buộc JPA gửi SQL đang chờ trong transaction.
entityManager.flush();

UUID id = order.getId();

// (2) Detach toàn bộ managed entities để tránh identity map.
entityManager.clear();

// (3) Buộc đọc row từ database (trong cùng transaction).
OrderEntity reloaded = orders.findById(id).orElseThrow();

assertThat(reloaded.getStatus()).isEqualTo("PAID");
assertThat(reloaded).isNotSameAs(order);
```

**Đây là kiểm tra database round-trip bên trong cùng transaction.** Nó chứng minh dữ liệu có thể được ghi và nạp lại theo mapping trong transaction đó; **chưa chứng minh COMMIT**. Nếu test có `@Transactional` rollback mặc định, row sẽ không tồn tại sau khi test kết thúc.

### 4.2. Không `clear` trước khi `flush` nếu còn thay đổi cần lưu

`EntityManager.clear()` detach tất cả managed entities. Nếu một managed entity đã đổi field nhưng chưa flush, việc clear có thể làm mất pending changes; sau đó query lại DB có giá trị cũ. Điều này có thể khiến test thất bại giả (*false negative*) hoặc vô tình bỏ qua tác vụ cần kiểm.

Thứ tự an toàn khi muốn xác minh mapping là:

```text
Thực hiện thay đổi bằng JPA
    -> flush
    -> clear (hoặc detach entity phù hợp)
    -> find/query lại từ DB
    -> assert
```

Nếu mục tiêu là kiểm giá trị **database trigger/default** trong entity managed, cân nhắc `refresh(entity)` sau khi thao tác SQL liên quan đã được thực thi; `refresh` vẫn đọc trong transaction hiện tại và **không tự commit**.

### 4.3. `refresh` khác gì `clear`?

| Lựa chọn | Cách hoạt động | Khi phù hợp | Giới hạn |
|---|---|---|---|
| `entityManager.refresh(entity)` | Nạp lại state persistent vào entity đang managed | Xác minh DB trigger/default làm đổi một entity | Entity phải managed; không chứng minh commit |
| `entityManager.clear()` rồi query | Detach toàn bộ, query tạo entity managed mới | Kiểm read mapping từ DB không bị first-level cache | Có thể detach nhiều entity; cần flush trước |
| `entityManager.detach(entity)` rồi query | Detach entity cụ thể | Muốn tránh ảnh hưởng toàn context | Reference khác/cascade cần lưu ý |
| Đọc bằng `JdbcTemplate` | Query SQL trực tiếp, không đi qua JPA first-level cache | Kiểm row/column trong database ở transaction phù hợp | Nếu cùng test transaction, vẫn có thể thấy uncommitted changes |
| Transaction mới sau service commit | Query bằng transaction khác sau commit | Kiểm dữ liệu đã commit | Cần quản lý transaction và cleanup chính xác |

Một repository query dạng projection hoặc native query có thể thực hiện SQL dù entity đã managed; tuy nhiên kết quả entity vẫn có thể tương tác với persistence context. Vì thế hãy lựa chọn cơ chế quan sát **cụ thể**, không suy ra “đã refresh” chỉ từ tên method repository.

## 5. Ví dụ: JPA cache khiến test đọc sai trạng thái thực

Giả sử database có một trigger hoặc một tác nhân khác làm thay đổi `orders.status`. Trong một transaction test, `JdbcTemplate` có thể cập nhật trực tiếp row, bỏ qua persistence context JPA đang giữ entity đó:

```java
@Test
void readsDatabaseStateRatherThanStaleManagedEntity() {
    String ref = "it-" + UUID.randomUUID();

    OrderEntity order =
        orders.save(new OrderEntity(ref, "CREATED"));

    entityManager.flush();
    UUID id = order.getId();

    // SQL trực tiếp đi qua JDBC; JPA context không được tự refresh.
    jdbcTemplate.update(
        "UPDATE orders SET status = ? WHERE id = ?",
        "CANCELLED", id
    );

    // Nếu kiểm order.getStatus() lúc này, có thể vẫn là CREATED.
    // Query JPA cùng context có thể trả chính entity đang managed.
    entityManager.clear();

    OrderEntity reloaded = orders.findById(id).orElseThrow();
    assertThat(reloaded.getStatus()).isEqualTo("CANCELLED");
}
```

Ví dụ giả định test chạy bên trong transaction được Spring quản lý và các thành phần JPA/JDBC dùng cùng datasource/transaction manager phù hợp. Nó cho thấy JPA first-level cache **không tự biết mọi SQL update từ bên ngoài JPA**. Database đã lưu trạng thái `CANCELLED` trong transaction, nhưng object managed cũ vẫn có thể phản ánh `CREATED`.

Nếu hệ thống dùng query/update hàng loạt (`@Modifying` JPQL, bulk update), cần đặc biệt chú ý vì bulk operation thường bỏ qua việc đồng bộ từng managed entity. Một số phiên bản Spring Data JPA hỗ trợ `@Modifying(flushAutomatically = true, clearAutomatically = true)`; dùng option theo mục tiêu và hiểu tác động đến các thay đổi đang chờ.

### 5.1. Dữ liệu mặc định và trigger

Ví dụ PostgreSQL có column `created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP` hoặc trigger đặt `normalized_email`. Sau INSERT:

- Nếu JPA chủ động gửi giá trị `NULL`, database default có thể **không được áp dụng** như trường hợp bỏ cột khỏi INSERT.
- Nếu default/trigger có tác dụng, object managed có thể chưa chứa giá trị database sinh ra tùy mapping/generation strategy.
- Flush rồi `refresh` hoặc clear/reload giúp kiểm **giá trị thực trong DB**, không chỉ giá trị mà Java constructor đã gán.

Không đồng nhất “database có default” với “Hibernate chắc chắn sử dụng default”. Kiểm SQL INSERT do mapping sinh và cấu hình column generation.

## 6. Sai lầm thứ ba: flush nhưng transaction chưa commit

`flush` gửi SQL xuống database trong phạm vi transaction hiện tại. Các thay đổi đó thường **có thể được đọc lại bởi chính transaction**, nhưng chưa chắc hiển thị cho transaction khác.

Một lịch thực thi điển hình:

```mermaid
sequenceDiagram
    participant A as Test transaction A
    participant PG as PostgreSQL
    participant B as Independent transaction B
    A->>PG: INSERT order, FLUSH
    PG-->>A: SQL OK (chưa COMMIT)
    A->>PG: SELECT order by id
    PG-->>A: Tìm thấy order
    B->>PG: SELECT order by id
    PG-->>B: Không thấy theo READ COMMITTED
    A->>PG: COMMIT
    PG-->>A: Commit OK
    B->>PG: SELECT lại trong transaction mới
    PG-->>B: Tìm thấy order
```

Với PostgreSQL và isolation `READ COMMITTED`, transaction khác không nhìn thấy dữ liệu chưa commit của A. Cần lưu ý mỗi câu query có snapshot theo semantics của isolation level; nếu B đang dùng `REPEATABLE READ` với snapshot cũ, nó có thể tiếp tục không thấy row sau khi A commit cho tới khi B bắt đầu transaction mới.

Do đó:

- Query cùng transaction sau flush là **kiểm SQL round-trip**, chưa phải kiểm committed state.
- Query ở transaction khác **trước** commit có thể đúng khi không thấy row.
- Query ở transaction mới **sau** commit là bằng chứng mạnh hơn rằng state được công bố cho các transaction khác.
- Commit thành công vẫn chưa đảm bảo event downstream đã được xử lý, vì messaging thường bất đồng bộ.

### 6.1. `@Transactional` trên test và rollback mặc định

Spring TestContext có hỗ trợ test-managed transaction. Trong nhiều bài `@DataJpaTest` hoặc bài test gắn `@Transactional`, framework sẽ tự rollback transaction sau method theo mặc định.

```java
@DataJpaTest
class OrderRepositoryIT {

    @Test
    void findsOrderAfterSaving() {
        // Với transactional test rollback mặc định,
        // save/flush/query vẫn chạy trong transaction của test.
    }
}
```

Điều này **không phải lỗi** nếu bài test chỉ nhắm vào mapping, query, constraint kiểm trong transaction. Vấn đề xảy ra khi tên test hoặc kết luận khẳng định **service đã commit** hay **sự kiện AFTER_COMMIT đã phát**, trong khi transaction test chưa hề commit.

**Không nên sửa bằng cách thêm `@Commit` lên mọi test.** Việc đó làm dữ liệu tồn đọng giữa các lần chạy và có thể gây collision khi CI song song. Hãy tách những bài thực sự cần kiểm commit, xác định ownership của fixture và cleanup.

### 6.2. Test không có `@Transactional` và gọi service có transaction thật

Giả sử `OrderService.createOrder(...)` là **public method được gọi thông qua Spring proxy**, có `@Transactional` và trả về order ID sau khi hoàn tất nghiệp vụ. Khi test method **không mang `@Transactional`**, transaction do service mở có thể commit trước khi lời gọi quay về test.

Ví dụ:

```java
@Service
public class OrderService {

    private final OrderRepository orders;

    public OrderService(OrderRepository orders) {
        this.orders = orders;
    }

    @Transactional
    public UUID createOrder(String externalRef) {
        OrderEntity order =
            orders.save(new OrderEntity(externalRef, "CREATED"));
        return order.getId();
    }
}
```

Test:

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.NONE
)
class OrderCommittedStateIT {

    @Autowired
    OrderService service;

    @Autowired
    JdbcTemplate jdbc;

    // Không gắn @Transactional lên test method.

    @Test
    void createdOrderIsCommittedAndVisibleFromNewRead() {
        String ref = "it-" + UUID.randomUUID();

        UUID id = service.createOrder(ref);

        try {
            Long count = jdbc.queryForObject(
                "SELECT COUNT(*) FROM orders WHERE id = ? AND external_ref = ?",
                Long.class, id, ref
            );

            assertThat(count).isEqualTo(1L);
        } finally {
            // Ví dụ schema chỉ có bảng orders không bị foreign key khác tham chiếu.
            // Với schema thật cần cleanup con -> cha hoặc DB riêng.
            jdbc.update(
                "DELETE FROM orders WHERE id = ? AND external_ref = ?",
                id, ref
            );
        }
    }
}
```

Đây là khung minh họa, cần các class domain, migration, datasource và imports phù hợp. Kết hợp với PostgreSQL Testcontainers để sử dụng engine thật. Điều cần kiểm là **transaction của service đã kết thúc khi method trả về** theo cấu hình Spring chuẩn; tiếp đó `JdbcTemplate` được gọi ngoài transaction test để đọc committed state.

Cẩn trọng với **self-invocation**: một method `@Transactional` được gọi từ một method khác trên cùng instance mà không qua Spring proxy có thể không kích hoạt transaction interceptor theo mặc định. Vì thế hãy gọi service qua Spring-managed bean hoặc dùng transaction API tường minh khi đang kiểm transaction boundary.

Nếu service dùng transaction propagation đặc biệt, reactive transactions hoặc có async behavior, cần điều chỉnh mô hình quan sát. Không suy ra một method trả về đồng nghĩa mọi side effect bên ngoài đã hoàn tất.

## 7. Hai cách chủ động kiểm ranh giới commit trong Spring TestContext

### 7.1. Cách A: để service commit như production

Đây thường là cách dễ diễn giải nhất khi kiểm **service transaction**:

1. Test method không mở sẵn một transaction bao ngoài.
2. Gọi Spring service có transaction boundary thực.
3. Đợi lời gọi đồng bộ hoàn tất.
4. Thực hiện truy vấn từ context/transaction đọc độc lập hoặc JDBC không nằm trong transaction đang mở.
5. Assert committed row và side effect đúng theo contract.
6. Cleanup dữ liệu thuộc scope test.

Ưu điểm: ít can thiệp vào transaction semantics của production hơn, và dễ áp dụng với API test `RANDOM_PORT`. Nhược điểm: cần quản lý cleanup của các transaction đã commit.

### 7.2. Cách B: dùng `TestTransaction` khi cần điều khiển test transaction

Spring TestContext cung cấp `TestTransaction` để tương tác với test-managed transaction khi nó đang hoạt động. Với những lớp test dùng `@Transactional`, có thể chủ động đánh dấu commit và kết thúc transaction:

```java
import org.springframework.test.context.transaction.TestTransaction;

// Trong một test có test-managed transaction đang active:
entityManager.flush();                // SQL, chưa commit
TestTransaction.flagForCommit();      // Chọn commit thay vì rollback mặc định
TestTransaction.end();                // Kết thúc test transaction

// Kể từ đây test transaction trước đó đã kết thúc.
// Truy vấn mới để xác minh dữ liệu đã commit.
```

`TestTransaction` chỉ hợp lệ trong bối cảnh có test-managed transaction thích hợp; đừng gọi nó như một API transaction phổ dụng ở mọi Spring test. Nếu `end()` gặp lỗi commit, bài test phải nhận lỗi đó và không tuyên bố thành công. Khi đã commit, dữ liệu không tự biến mất sau test; cần cleanup.

Có thể dùng `TestTransaction.start()` để bắt đầu test transaction mới theo lifecycle hợp lệ sau khi đã kết thúc một transaction. Nhưng tạo lại transaction để cleanup phải được thiết kế tường minh, tránh vô tình tiếp tục kiểm bằng snapshot cũ.

### 7.3. `@Commit` và `@Rollback(false)`

`@Commit` và `@Rollback(false)` chỉ định hành vi commit thay rollback mặc định của test-managed transaction trong điều kiện phù hợp. Chúng hữu ích cho vài test đặc thù, nhưng:

- Không nên dùng làm mặc định toàn suite.
- Không bao phủ các side effect ngoài DB.
- Khi commit thành công, dữ liệu thật sự tồn tại và cần ownership/cleanup.
- Commit có thể phát sinh lỗi khác với flush, đặc biệt với constraint hoặc listener gắn commit.

Khi cần kiểm một commit rồi đọc dữ liệu và cleanup trong cùng test, một test **không bọc transaction** thường dễ hiểu hơn việc chồng nhiều annotation transaction và restart bằng tay.

## 8. Constraint tại flush và constraint tại commit

Không phải lỗi SQL nào cũng xuất hiện ở cùng thời điểm.

### 8.1. Constraint kiểm ngay

Phần lớn ràng buộc `NOT NULL`, một số `UNIQUE`, `FOREIGN KEY` hoặc `CHECK` có thể được kiểm khi statement thực thi. Flush lúc đó đủ làm lỗi lộ ra, nếu đúng statement đã được gửi.

Ví dụ minh họa:

```sql
CREATE TABLE customer_accounts (
    id UUID PRIMARY KEY,
    email TEXT NOT NULL UNIQUE
);
```

Nếu INSERT hai row trùng email vào schema trên, PostgreSQL thường phát lỗi khi statement vi phạm được thực thi, trừ khi có cấu hình constraint khác.

### 8.2. Constraint hoãn đến commit

PostgreSQL hỗ trợ một số ràng buộc `DEFERRABLE`, ví dụ foreign key hoặc unique constraint, được cấu hình để kiểm tại cuối transaction.

```sql
CREATE TABLE settlement_refs (
    id UUID PRIMARY KEY,
    external_ref TEXT NOT NULL,
    CONSTRAINT uq_settlement_external
        UNIQUE (external_ref)
        DEFERRABLE INITIALLY DEFERRED
);
```

Với constraint này, hai INSERT trùng `external_ref` có thể qua bước flush mà chỉ thất bại **ở COMMIT**. Một bài `@DataJpaTest` luôn rollback sẽ không chắc kiểm được lỗi commit như production.

Cần thiết kế test:

- Sử dụng transaction có commit thật.
- Ghi hai row có khóa trùng trong cùng transaction.
- Assert thao tác commit thất bại bằng exception phù hợp.
- Xác minh không còn dữ liệu chưa hợp lệ sau rollback.
- Không tiếp tục dùng transaction đã thất bại.

**Không khẳng định mọi unique constraint đều deferred.** Đây là tình huống đặc thù khi schema khai báo hoãn kiểm tra.

### 8.3. Lỗi có thể xuất hiện sau flush, nhưng trước service trả về

Ngoài deferred constraint, việc hoàn tất transaction còn có thể liên quan đến transaction synchronization, callbacks hoặc hạ tầng persistence khác. Vì vậy, test cần đặt assertion ở ranh giới đúng: chỉ kiểm flush nếu mục tiêu là statement validation; kiểm committed state nếu mục tiêu là durable service behavior.

## 9. Testcontainers giúp bài test kiểm đúng engine, nhưng không sửa lỗi transaction semantics

PostgreSQL thực trong container là lựa chọn hữu ích để phát hiện:

- SQL dialect và schema migration không tương thích.
- Constraint, index và dữ liệu mặc định của PostgreSQL.
- Isolation, locking, optimistic/pessimistic concurrency.
- Deferred constraint hoặc behavior commit.
- Mapping JDBC/JSON/UUID và timestamp thực tế.

Một test JPA slice có thể dùng PostgreSQL Testcontainers:

```java
@DataJpaTest
@AutoConfigureTestDatabase(
    replace = AutoConfigureTestDatabase.Replace.NONE
)
@Testcontainers
class OrderJpaRoundTripIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("orders_it");

    @DynamicPropertySource
    static void postgresProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired
    OrderRepository orders;

    @PersistenceContext
    EntityManager entityManager;

    @Test
    void writesAndReloadsOrderStateInsideTestTransaction() {
        String ref = "it-" + UUID.randomUUID();

        OrderEntity order =
            orders.save(new OrderEntity(ref, "CREATED"));
        order.setStatus("PAID");

        entityManager.flush();
        UUID id = order.getId();
        entityManager.clear();

        OrderEntity reloaded = orders.findById(id).orElseThrow();

        assertThat(reloaded.getStatus()).isEqualTo("PAID");
        assertThat(reloaded).isNotSameAs(order);
    }
}
```

Đây là ví dụ minh họa cho Spring Boot, Spring Data JPA và Testcontainers được quản lý bởi các phiên bản tương thích, có migration và entity/repository thực. Phải có PostgreSQL JDBC driver ở runtime và container runtime trên máy/CI. Với Testcontainers Java 2.x, tên artifact/package có thể khác, nên kiểm đúng dependency của dự án.

**Ý nghĩa chính xác:** `flush → clear → find` xác minh dữ liệu đã qua PostgreSQL và nạp lại theo mapping **trong test transaction**. Bởi `@DataJpaTest` thường rollback mặc định, bài này không tuyên bố committed state. Khi cần kiểm commit, tạo một bài riêng như ví dụ gọi service không `@Transactional` ở mục 6.

### 9.1. Vì sao không thay bằng H2 nếu lỗi liên quan commit/constraint?

H2 có thể cho feedback nhanh ở một số bài test nhưng SQL dialect, deferred constraint, kiểu dữ liệu, isolation và lock behavior có thể khác PostgreSQL. Nếu lỗi cần phát hiện nằm ở behavior của PostgreSQL, test bằng engine thật đáng tin hơn.

Dùng Testcontainers không tự bảo đảm mọi cấu hình production giống hệt nhau: version, extension, collation, timezone, isolation và topology vẫn cần được quản lý đúng khi có liên quan.

## 10. Sau commit: event listener và transactional outbox

Rủi ro false positive không dừng ở database. Một service có thể ghi order và phát event, trong đó thời điểm commit quyết định event có được phép xuất hiện hay không.

### 10.1. `@TransactionalEventListener(AFTER_COMMIT)`

Trong Spring, listener đăng ký ở pha `AFTER_COMMIT` được thực thi sau khi transaction gắn với event đã commit thành công, theo cơ chế synchronization phù hợp.

Ví dụ ý tưởng:

```java
@Component
class OrderEventListener {

    private final OrderEventPublisher publisher;

    OrderEventListener(OrderEventPublisher publisher) {
        this.publisher = publisher;
    }

    @TransactionalEventListener(
        phase = TransactionPhase.AFTER_COMMIT
    )
    void onOrderCreated(OrderCreatedDomainEvent event) {
        publisher.publish(event);
    }
}
```

Nếu test method mang `@Transactional` rồi rollback mặc định, **AFTER_COMMIT listener không được kích hoạt**, dù test đã gọi `eventPublisher.publishEvent(...)` ở trong service.

Một test chỉ `verify(applicationEventPublisher).publishEvent(...)` không chứng minh rằng downstream listener đã xử lý event sau commit. Cần làm rõ đang kiểm event được ghi nhận trong JVM hay đang kiểm publish qua broker **sau** transaction.

### 10.2. Commit và event xử lý xong không phải cùng một mốc

```mermaid
sequenceDiagram
    participant API as Order Service
    participant PG as PostgreSQL
    participant PUB as Outbox Publisher
    participant MQ as Broker
    participant C as Consumer
    API->>PG: INSERT order + outbox trong transaction
    API->>PG: COMMIT
    PG-->>API: Commit OK
    API-->>API: Trả response
    Note over PUB: Có thể chạy sau một khoảng thời gian
    PUB->>PG: Đọc outbox đã commit
    PUB->>MQ: Publish event
    MQ->>C: Deliver event
    C->>C: Xử lý nghiệp vụ
```

Với transactional outbox, **commit order + outbox record** là một mốc; **message đã được broker nhận** là mốc thứ hai; **consumer xử lý xong** là mốc thứ ba. Test cần chỉ rõ mốc nào được assert.

Ví dụ:

| Assertion | Điều chứng minh |
|---|---|
| Order và outbox record trong DB sau commit | Transaction ghi hai loại dữ liệu đồng bộ |
| Broker quan sát được event có `eventId` của test | Publisher đã chuyển event qua broker |
| Inventory DB có đúng một reservation | Consumer đã xử lý event và tạo side effect |
| Rollback không tạo outbox record | Không để event tồn tại từ transaction bị hủy |
| Duplicate delivery không tạo hai reservation | Idempotency thực của consumer |

Bài test có broker thật cần producer/consumer/serializer phù hợp và isolation của topic/group/event ID. Không nên dùng `Thread.sleep` cố định khi chờ consumer: sử dụng polling có timeout và correlation ID riêng.

### 10.3. Awaitility cho kết quả cuối của consumer

```java
UUID orderId = service.createOrder("it-" + UUID.randomUUID());

// Service transaction đã commit sau khi method kết thúc,
// nhưng publisher/consumer có thể vẫn chạy bất đồng bộ.
await()
    .atMost(Duration.ofSeconds(20))
    .untilAsserted(() ->
        assertThat(
            reservationRepository.existsByOrderId(orderId)
        ).isTrue()
    );
```

Đây là đoạn minh họa cần dependency Awaitility và repository thực, không phải mã độc lập. 20 giây là ví dụ để nhấn mạnh timeout hữu hạn, **không phải ngưỡng CI mặc định**. Khi test timeout, ghi `orderId`, `eventId`, broker topic/group và trạng thái outbox để phân biệt lỗi publish với lỗi consume.

Nếu mục tiêu là chứng minh **không có event sau rollback**, một lần query broker ngay sau rollback thường chưa đủ để chứng minh phủ định trong hệ thống async. Hãy kiểm outbox không tồn tại, định nghĩa khoảng quan sát hữu hạn và chính sách phát event, sử dụng correlation ID để không lẫn event worker khác.

## 11. Transaction của test so với transaction của HTTP request

Spring Boot integration test thường sử dụng hai cách gửi API request:

| Cách test | Đường thực thi | Ảnh hưởng transaction |
|---|---|---|
| `MockMvc` với `webEnvironment = MOCK` | DispatcherServlet/MVC logic chạy trong JVM mà không mở HTTP port | Có thể tham gia test-managed transaction khi chạy đồng bộ cùng thread |
| `@SpringBootTest(webEnvironment = RANDOM_PORT)` + HTTP client | Request đi vào embedded server qua socket HTTP, thường xử lý ở thread riêng | Test transaction không tự rollback transaction do server mở |
| Gọi service bean trực tiếp | Test gọi Spring proxy/service | Phụ thuộc test có transaction bao ngoài và propagation của service |
| Kafka consumer/`@Async` | Thực thi bất đồng bộ | Transaction tách biệt; rollback của test thường không áp dụng |

Ví dụ một `MockMvc` test có `@Transactional` có thể tạo kết quả mà test thật qua TCP không tạo ra: service join transaction bao ngoài của test, nên các callback sau commit không chạy cho tới lúc test rollback.

**Cách diễn giải chuẩn:** xác định transaction **được bắt đầu ở đâu, bởi ai, khi nào commit, và assertion đọc bằng transaction nào**. Đừng chỉ nhìn thấy `@Transactional` ở service rồi kết luận service đã commit.

### 11.1. Một bảng quyết định nhanh

| Điều cần chứng minh | Có nên để test method `@Transactional` rollback? | Cách quan sát |
|---|---|---|
| Query/mapping/constraint được kiểm ngay khi flush | Có thể | `flush + clear + SELECT` trong transaction |
| Transaction service đã commit | Thường không | Gọi service qua proxy, đọc sau khi method trả về |
| Listener `AFTER_COMMIT` chạy | Không nên nếu test luôn rollback | Commit thật, quan sát event/side effect |
| HTTP server transaction độc lập | Test annotation không kiểm soát được server transaction | HTTP client + query sau response + cleanup |
| Kafka consumer cập nhật DB | Test transaction không bao phủ consumer | Poll DB đích theo correlation ID |
| Thực thi SQL với deferred constraint | Cần commit thật | Assert exception từ commit |
| Rollback bảo vệ database khi service lỗi | Phải kích hoạt transaction của service và đọc từ transaction mới | Xác minh không có row/outbox đã commit |

## 12. Đọc trạng thái đúng khi có nhiều transaction hoặc cache

Một test có thể đọc từ nhiều tầng cache:

1. Java object còn trong local variable.
2. JPA first-level cache của `EntityManager`.
3. Hibernate second-level cache nếu ứng dụng bật.
4. Spring Cache/Redis.
5. Replica hoặc query service có độ trễ đồng bộ.
6. Database chính trong transaction mới.

`flush + clear` thường giải quyết vấn đề first-level cache, **nhưng không nhất thiết loại bỏ second-level cache, application cache hoặc replica lag**. Khi mục tiêu là kiểm row thực trong PostgreSQL, dùng truy vấn JDBC trực tiếp tới datasource chính hoặc cơ chế đọc bypass cache phù hợp, với transaction scope được xác định rõ.

### 12.1. Khi nào nên dùng JDBC để xác minh?

JDBC phù hợp nếu muốn kiểm:

- Giá trị thực của một column sau insert/update.
- Ràng buộc của engine database.
- Column do trigger/default tạo.
- Bản ghi outbox trong database.
- Trạng thái đã commit mà không đi qua JPA entity identity map.

Ví dụ:

```java
String storedStatus = jdbc.queryForObject(
    "SELECT status FROM orders WHERE id = ?",
    String.class,
    id
);

assertThat(storedStatus).isEqualTo("PAID");
```

**Lưu ý:** `JdbcTemplate` vẫn tham gia Spring transaction hiện tại nếu được gọi trong test-managed transaction với datasource tương ứng. Bỏ qua first-level cache **không đồng nghĩa** đã chuyển sang transaction khác. Muốn kiểm committed state, hãy gọi sau khi service commit và không để test transaction bao ngoài, hoặc chủ động tạo transaction/connection độc lập theo thiết kế.

### 12.2. Transaction propagation và self-invocation

Trong cấu hình proxy-based `@Transactional` thông thường:

- `REQUIRED` tham gia transaction hiện có, nếu có.
- `REQUIRES_NEW` suspend transaction hiện có và tạo transaction mới, với resource/transaction manager phù hợp.
- `readOnly = true` là hint/quy ước tối ưu và không bảo đảm ngăn mọi câu SQL ghi ở mọi cấu hình.
- Gọi phương thức `@Transactional` trong cùng instance (*self-invocation*) có thể bỏ qua Spring proxy, nên transaction annotation không được áp dụng như mong đợi.

Với test có transaction bao ngoài, gọi service `REQUIRED` không bảo đảm service commit khi trả về: service chỉ tham gia transaction đang mở của test. Đây là một nguồn false positive đáng chú ý khi kiểm API/service transaction.

### 12.3. Isolation level làm thay đổi cách quan sát

| Isolation | Khía cạnh đáng chú ý với test đọc lại |
|---|---|
| `READ COMMITTED` | Query mới có thể thấy các commit đã hoàn tất trước thời điểm bắt đầu statement, tùy DB |
| `REPEATABLE READ` | Một transaction đọc lâu có thể tiếp tục dùng snapshot cũ dù transaction khác đã commit |
| `SERIALIZABLE` | Một transaction có thể bị abort/retry do xung đột serialization |
| Read uncommitted | Semantics thực tế phụ thuộc engine; PostgreSQL xử lý mức này theo hành vi gần READ COMMITTED |

Không kết luận “commit thất bại” chỉ vì một transaction đang giữ snapshot cũ chưa thấy row mới. Khi muốn kiểm committed state, bắt đầu một transaction đọc mới hoặc dùng kết nối không nằm trong snapshot cũ.

## 13. Fixture và cleanup khi test phải commit thật

Những bài test commit thường **để lại dữ liệu**, vì vậy cần dữ liệu thuộc quyền sở hữu rõ:

```text
testRunId       = mã một lượt CI
workerId        = mã shard/worker nếu có
testInvocationId= UUID mới cho mỗi invocation
externalRef     = it-<testInvocationId>
correlationId   = testInvocationId
```

Các quy tắc:

- Một request logic có `idempotencyKey` riêng; **giữ nguyên key** khi kiểm retry cùng request.
- Mỗi logical event có `eventId` riêng; **giữ nguyên eventId** khi cố ý kiểm delivery trùng.
- Query theo `externalRef`/`orderId`/`correlationId`, không chỉ `SELECT COUNT(*)` trên bảng shared.
- Cleanup chỉ xóa row/queue/key do test sở hữu; tránh `TRUNCATE` hoặc `FLUSHDB` trên tài nguyên chung.
- Chờ consumer hoặc publisher hoàn tất điều kiện cần kiểm trước khi dọn order/outbox; tránh tạo lỗi timing do fixture bị xóa sớm.
- Nếu test fail trước cleanup, cơ chế cuối job/TTL có thể giúp dọn tài nguyên mồ côi.
- Nếu cần test migration/DDL hoặc reset toàn schema, hãy dùng database/container riêng thay vì chia sẻ một DB với nhiều worker.

### 13.1. Một mẫu cleanup có giới hạn

```sql
-- Chỉ ví dụ cho schema có bảng con order_items và outbox.
DELETE FROM order_items
WHERE order_id IN (
    SELECT id FROM orders WHERE external_ref = :external_ref
);

DELETE FROM outbox_events
WHERE correlation_id = :correlation_id;

DELETE FROM orders
WHERE external_ref = :external_ref;
```

Thứ tự và câu SQL thực tế phụ thuộc foreign keys, cấu trúc outbox và yêu cầu nghiệp vụ; không áp dụng mẫu này nguyên xi cho mọi schema. Trong một job dùng database riêng, hủy database/container sau khi thu log và assertion thường đơn giản hơn cleanup từng row.

### 13.2. Nếu assertion thất bại trước cleanup?

Sử dụng `try/finally` hoặc lifecycle cleanup phù hợp, nhưng đừng che exception gốc bằng exception cleanup. Nếu có sự cố xóa dữ liệu, ghi thông tin ownership và lỗi để xử lý. Với CI bị kill cứng, `@AfterEach`/`finally` có thể không chạy; cần chính sách cleanup hạ tầng ở cấp job nếu tạo tài nguyên có vòng đời dài.

## 14. Ma trận tình huống tránh false positive

| Mã | Bài toán | Assertion dễ gây false positive | Ranh giới kiểm phù hợp |
|---|---|---|---|
| T01 | Lưu order mới | Kiểm object sau `save` | Flush, clear, query lại row |
| T02 | UPDATE status | Kiểm getter sau setter | Flush + reload hoặc query JDBC |
| T03 | Unique constraint | Chỉ thấy `save` không lỗi | Flush/SQL; commit nếu constraint deferred |
| T04 | Foreign key deferred | Flush thành công | Commit thật và bắt lỗi tại commit |
| T05 | Optimistic locking | Setter trên stale entity | Flush/commit trong hai transaction độc lập |
| T06 | Database default/trigger | Kiểm giá trị constructor | Flush + refresh/clear, kiểm DB-generated value |
| T07 | JPA bulk update | `findById` cùng context trả state cũ | Clear/refresh, query lại |
| T08 | Service transaction | Test `@Transactional` đọc cùng transaction | Service commit không bị test bao ngoài, rồi đọc transaction mới |
| T09 | Event `AFTER_COMMIT` | Verify `publishEvent` | Commit thật và kiểm listener/side effect |
| T10 | Outbox | Row thấy trong test transaction | Đọc outbox sau commit và sau rollback đối chứng |
| T11 | Kafka consumer | Verify producer method | Broker thật, chờ state cuối theo event ID |
| T12 | HTTP server `RANDOM_PORT` | Tin rằng test rollback dọn DB | Query committed state và cleanup riêng |
| T13 | Cache/replica stale | Query trả dữ liệu trong cache | Chọn datasource chính/bypass cache hoặc chờ consistency theo contract |
| T14 | Test chạy song song | Đếm toàn bảng | Query theo test scope hoặc database riêng |
| T15 | Transaction `REQUIRES_NEW` | Tin rollback ngoài bao phủ mọi thứ | Kiểm transaction đã commit riêng |
| T16 | Service tự gọi method có `@Transactional` | Tin annotation được áp dụng | Xác minh proxy/transaction thực, kiểm commit từ bên ngoài |

Ma trận này cũng là gợi ý phân tầng test: không cần dựng Kafka cho T01–T07, nhưng T11 cần broker thực sự nếu mục tiêu là kiểm messaging integration.

## 15. Những lỗi thiết kế test thường gặp

| Anti-pattern | Vì sao sai hoặc yếu | Cách cải thiện |
|---|---|---|
| `save(); assertThat(entity.getStatus())` | Kiểm local object | Flush, clear, query lại |
| `findById(id)` trong cùng context và cho rằng đã SELECT DB | First-level cache có thể trả object cũ | Clear/refresh hoặc JDBC tùy mục tiêu |
| Gọi `flush` rồi khẳng định “committed” | Flush không commit | Kết thúc transaction thật, đọc transaction mới |
| `@DataJpaTest` rollback rồi kiểm `AFTER_COMMIT` | Không có commit thật | Test commit ở service boundary |
| `@Transactional` lên mọi integration test | Che transaction thật và side effect độc lập | Dùng chỉ khi hợp mục tiêu test |
| Test unique constraint mà không flush/commit | SQL/constraint có thể chưa chạy | Chủ động flush hoặc commit theo constraint |
| Sau flush exception vẫn query tiếp | Transaction có thể đã bị abort/rollback-only | Dừng transaction, mở test/transaction mới |
| Dùng `@DirtiesContext` để dọn DB | Chỉ xử lý Spring context | Cleanup DB hoặc dùng DB/container riêng |
| Query JDBC trong cùng transaction rồi cho rằng transaction khác nhìn thấy | Query vẫn ở transaction của test | Đọc sau commit bằng transaction độc lập |
| Test gọi service method nội bộ và tin `@Transactional` được intercept | Self-invocation có thể bypass proxy | Gọi qua Spring proxy hoặc dùng transaction API |
| Dùng `Thread.sleep` để chờ consumer | Timing không ổn định | Await trạng thái cuối có timeout |
| Dùng H2 để kiểm lỗi PostgreSQL commit/locking | Semantics có thể khác | PostgreSQL Testcontainers |
| Cleanup toàn bảng trên DB dùng chung | Xóa dữ liệu test khác | Scope ownership hoặc resource riêng |
| Viết test chỉ verify mock repository | Không kiểm persistence | Dùng repository + DB thật cho integration |
| Kết luận không có event sau rollback từ một lần đọc broker | Async delay không bị loại trừ | Kiểm outbox, correlation và khoảng quan sát có định nghĩa |

## 16. Bài thực hành: nâng cấp một test xanh giả

**Bối cảnh:** dịch vụ Checkout có PostgreSQL, Spring Data JPA và publisher phát `OrderCreated` sau khi transaction lưu đơn commit. Test ban đầu:

```java
@Test
@Transactional
void createOrder() {
    OrderEntity order =
        orders.save(new OrderEntity("test-1", "CREATED"));

    assertThat(order.getStatus()).isEqualTo("CREATED");
    assertThat(orders.findById(order.getId())).isPresent();
}
```

Bài test này có một số vấn đề:

1. `externalRef` cố định, có thể trùng khi CI chạy song song.
2. `save` không cam kết flush hoặc commit.
3. `findById` có thể đọc từ persistence context.
4. Test transaction có thể rollback sau method.
5. Không kiểm event `AFTER_COMMIT` hay outbox nếu đó là mục tiêu.
6. Không có bước cleanup đối với side effect đã commit nếu thay đổi transaction strategy.

### 16.1. Yêu cầu cải tiến

Hãy viết **hai test độc lập** với mục tiêu khác nhau.

**Test A — SQL/mapping round-trip:**

- Dùng `@DataJpaTest` kết nối PostgreSQL Testcontainers.
- Tạo `externalRef` duy nhất.
- `save` rồi `flush`, `clear`.
- Query lại bằng repository hoặc SQL và assert trạng thái.
- Cho phép test transaction rollback vì test chỉ nhắm vào persistence mapping.

**Test B — Service commit và event:**

- Dùng Spring Boot context có `OrderService`, repository, outbox/publisher phù hợp.
- Không để một test-managed transaction bao ngoài service transaction nếu mục tiêu là service commit.
- Gọi service qua bean/proxy thật, để transaction commit.
- Đọc row và outbox ở transaction mới; nếu cần kiểm consumer, chờ trạng thái cuối với correlation ID.
- Cleanup có giới hạn, không ảnh hưởng worker khác.

| Test | Mốc chứng minh | Có thể rollback test transaction? | Điều không cần kiểm |
|---|---|---|---|
| A | SQL đã thực thi và entity nạp lại được trong transaction | Có | Listener AFTER_COMMIT, broker |
| B | Service đã commit; downstream nhận state nếu thuộc contract | Không dùng rollback test để giả lập commit | Mọi biến thể JSON không liên quan |

### 16.2. Câu hỏi tự đánh giá

1. Vì sao `entityManager.flush()` không chứng minh order đã commit?
2. Tại sao `repository.findById(id)` có thể không chạy một SELECT mới?
3. `entityManager.clear()` trước `flush()` có thể làm gì với dirty entity?
4. Khi nào `refresh(entity)` phù hợp hơn `clear()`?
5. Vì sao deferred unique constraint có thể chỉ ném lỗi ở commit?
6. Test `@Transactional` rollback có kích hoạt `@TransactionalEventListener(AFTER_COMMIT)` không?
7. Nếu test dùng `RANDOM_PORT`, rollback test method có dọn được order do HTTP server đã commit không?
8. `JdbcTemplate` có bảo đảm đọc ở transaction độc lập không? Vì sao?
9. Vì sao event đã nằm trong outbox không đồng nghĩa consumer đã xử lý xong?
10. Nếu suite xanh khi chạy riêng nhưng đỏ khi chạy song song, cần kiểm fixture, cleanup, context cache và transaction boundary ở những đâu?

### 16.3. Bằng chứng cần có trong báo cáo test

```text
Test name: createOrder_isCommittedAndPublished
Test scope: OrderService -> PostgreSQL -> Outbox -> Broker
Test run / correlation ID: <ID duy nhất>
Transaction boundary: service @Transactional, test không bao transaction
Database assertion: order row đọc được sau commit
Outbox assertion: event row có eventId/correlationId đúng
Broker assertion: event xuất hiện và consumer xử lý theo contract
Cleanup: theo orderId/eventId, không xóa dữ liệu worker khác
Limitations: không kiểm TLS/ingress hoặc provider sandbox ngoài phạm vi
```

Một báo cáo như vậy giúp người bảo trì thấy **assertion đang quan sát ở ranh giới nào** và ngăn việc kết luận quá mức từ test xanh.

## 17. Checklist trước khi tin kết quả integration test có transaction

- [ ] Xác định rõ assertion cần chứng minh in-memory state, SQL đã flush hay data đã commit.
- [ ] Không coi `save()`/getter là bằng chứng transaction đã commit.
- [ ] Nếu kiểm constraint/SQL, đã buộc SQL thực thi ở thời điểm phù hợp.
- [ ] Nếu constraint deferred, đã kiểm commit thật thay vì chỉ flush.
- [ ] Nếu kiểm DB round-trip, đã loại first-level cache bằng clear/refresh hoặc query phù hợp.
- [ ] Không `clear` làm mất các thay đổi còn pending khi chưa flush.
- [ ] Nếu kiểm committed state, đọc dữ liệu từ transaction/connection không còn thuộc transaction chưa commit.
- [ ] Phân biệt đọc JDBC trong cùng test transaction với đọc từ transaction mới.
- [ ] Hiểu `@Transactional`, propagation và self-invocation trong service/test.
- [ ] Không dùng rollback mặc định để chứng minh event `AFTER_COMMIT`.
- [ ] Test API `RANDOM_PORT` có cleanup riêng cho transaction server.
- [ ] Khi kiểm outbox/messaging, có assertion sau commit và chờ xử lý async đúng mốc.
- [ ] Dùng đúng engine DB nếu cần kiểm dialect, trigger, locking hoặc deferred constraint.
- [ ] Fixture có ID/correlation riêng, không gây va chạm khi nhiều CI worker cùng chạy.
- [ ] Cleanup giới hạn theo ownership, không dùng `TRUNCATE` trên môi trường chung.
- [ ] Khi flush/commit lỗi, không dùng lại transaction hỏng cho những assertion tiếp theo.
- [ ] Context cache và container lifecycle không làm test nhìn vào datasource đã dừng.
- [ ] Có log, trạng thái cuối và thông tin transaction để chẩn đoán false positive/false negative.
- [ ] Tên test mô tả đúng mốc đã xác minh: *flushed*, *reloaded*, *committed* hoặc *consumed*.

## Kết luận

**Flush, commit và tải lại dữ liệu là ba ranh giới khác nhau.** Flush buộc JPA đồng bộ thay đổi xuống database trong transaction hiện tại; commit kết thúc transaction và công bố kết quả theo semantics của database; clear/refresh/reload quyết định assertion có đọc trạng thái thực hay chỉ đọc managed entity trong bộ nhớ. Một bài test sử dụng Spring/JPA/Testcontainers có thể xanh ở một ranh giới nhưng chưa chứng minh được ranh giới kế tiếp.

Để tránh false positive, hãy chọn đúng mức quan sát cho mục tiêu: `flush → clear → query` khi kiểm mapping/constraint bên trong transaction; **service commit thật → query từ transaction mới** khi kiểm dữ liệu bền vững; và **commit → outbox/broker → consumer state** khi kiểm side effect bất đồng bộ. Khi kết hợp fixture có ownership rõ, transaction đúng phạm vi và cleanup an toàn trong CI, bộ kiểm thử tích hợp sẽ phản ánh hành vi hệ thống thực thay vì chỉ xác nhận những object trung gian trông có vẻ đúng.
