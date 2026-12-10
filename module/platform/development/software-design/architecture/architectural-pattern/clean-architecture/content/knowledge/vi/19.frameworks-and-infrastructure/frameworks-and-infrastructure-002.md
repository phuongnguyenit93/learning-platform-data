# Giữ annotation và base class của framework ngoài lõi khi mục tiêu là cô lập chặt

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **phụ thuộc mã nguồn** với **lời gọi khi chạy** và giải thích vì sao annotation hoặc base class của framework trong domain/application có thể vi phạm mục tiêu cô lập chặt của Clean Architecture.
2. Nhận diện annotation của HTTP, DI, persistence, transaction, security, serialization và message broker; quyết định **vòng nào sở hữu** từng cơ chế.
3. Thiết kế domain entity, input boundary, output port và use case **không import Spring, JPA, Hibernate hay Jackson**, đồng thời dùng framework đầy đủ ở interface adapters và infrastructure.
4. Chuyển annotation @Service, @Transactional, @Entity, @PreAuthorize, @JsonProperty, @KafkaListener và các dạng kế thừa framework ra ngoài lõi bằng composition root, adapter, decorator và mapper.
5. Đánh giá các giới hạn thực tế: proxy và self-invocation, transaction/commit, validation, lazy loading, security, exception translation và tính khả thi của nhiều cơ chế triển khai.
6. Thiết kế kiểm thử domain/use case thuần, integration test cho hạ tầng và architecture test để **phát hiện phụ thuộc ngược tự động**.

## 1. Cô lập chặt có nghĩa gì?

Trong module Clean Architecture, mục tiêu là **tách chính sách nghiệp vụ khỏi giao diện, database và framework** theo **Dependency Rule**. Lõi chứa entity, value object, business policy, use case cùng những hợp đồng mà use case thực sự cần. Vòng ngoài hiện thực các hợp đồng bằng công nghệ cụ thể.

**Cô lập chặt** nghĩa là một thay đổi do lựa chọn hạ tầng gây ra — đổi Spring MVC sang một HTTP stack khác, thay ORM, đổi thư viện serialization hoặc chuyển message broker — không bắt domain entity và application use case phải đổi mã nguồn chỉ để tiếp tục được biên dịch.

Ví dụ một method xác định **thẻ thành viên có được tạm khóa không** không cần biết:

- Request đến từ REST, CLI hay Kafka.
- Dependency Injection container là Spring, Guice hay mã khởi tạo thủ công.
- Thẻ nằm trong PostgreSQL, MongoDB hay một data service.
- Phương thức được gọi có Spring AOP proxy hay không.
- Kết quả sẽ được chuyển thành ResponseEntity hay message trên queue.

Framework **không xấu**. Nó là công cụ mạnh để xử lý giao tiếp, persistence, dependency injection và cross-cutting concerns. Vấn đề là **đưa chi tiết công cụ vào nơi sở hữu chính sách** khi dự án đã chọn mức độc lập nghiêm ngặt.

### Một câu hỏi rất thực tế

> Nếu bỏ toàn bộ Spring, JPA, Jackson và SDK ra khỏi classpath của module domain/application, module đó có còn biên dịch và chạy unit test chính sách nghiệp vụ không?

Với mục tiêu cô lập chặt, câu trả lời nên là **có**. Đây là phép kiểm tra cụ thể hơn các tuyên bố chung như “code có interface” hay “class nằm trong package domain”.

### Không phải mọi annotation đều thuộc framework

Java có annotation của chính ngôn ngữ/JDK như @Override, @Deprecated và @FunctionalInterface. Chúng **không** làm domain phụ thuộc Spring hay persistence. Điều cần kiểm tra là **annotation thuộc thư viện nào** và yêu cầu runtime/build/lifecycle nào đi kèm, không phải chỉ nhìn ký tự @.

Ngược lại, một annotation theo chuẩn **jakarta.persistence** hoặc **jakarta.validation** có thể không phụ thuộc trực tiếp vào Spring, nhưng vẫn làm mã nguồn phụ thuộc một API bên ngoài JDK. Nếu mục tiêu là domain module không có bất kỳ dependency framework/persistence/validation nào, chúng vẫn cần được đặt bên ngoài hoặc thay bằng logic/domain type thuần.

## 2. Những annotation và base class thường lọt vào lõi

| Công nghệ/cơ chế | Ví dụ | Khi đặt trong domain/use case | Vị trí phù hợp khi cô lập chặt |
| --- | --- | --- | --- |
| **Dependency Injection** | @Component, @Service, @Autowired | Core buộc biết container/scanning | Composition root, bootstrap, bean factory |
| **HTTP framework** | @RestController, @PostMapping, @RequestBody | Use case biết route và transport | Controller/inbound adapter |
| **Persistence** | @Entity, @Id, @OneToMany, @Version | Entity miền bị chi phối schema/lifecycle ORM | JPA row, persistence adapter |
| **Transaction** | @Transactional | Core biết transaction framework và proxy | Transactional adapter/decorator |
| **Security** | @PreAuthorize, AuthenticationPrincipal, SecurityContextHolder | Business policy dựa runtime security framework | HTTP/security adapter; quyền tài nguyên vẫn ở use case |
| **Serialization** | @JsonProperty, @JsonIgnore, JsonNode | Domain chịu API JSON và versioning | DTO, mapper, HTTP/message adapter |
| **Validation tích hợp framework** | @Validated, @NotBlank, @Valid | Core bị buộc dùng bộ máy validation ngoài JDK | Transport DTO/adapter; domain tự bảo vệ invariant |
| **Message/batch/scheduler** | @KafkaListener, @Scheduled, @EventListener | Use case trở thành consumer/scheduler cụ thể | Message listener, scheduled job adapter |
| **Retry/cache/metrics** | @Retryable, @Cacheable, @Timed | Chiến lược hạ tầng lẫn với policy | Decorator, adapter, infrastructure |
| **Framework base class** | AbstractAggregateRoot, ResponseEntityExceptionHandler | Domain hoặc use case phải kế thừa kiểu hạ tầng | Adapter chuyên trách; core dùng composition |

Một số tên annotation có thể đến từ nhiều thư viện. Phải kiểm tra **import thật**. Ví dụ @Transactional có biến thể của Spring và Jakarta; cả hai đều là lựa chọn kỹ thuật trong bối cảnh yêu cầu core không biết transaction API.

### Base class thường có mức ràng buộc còn mạnh hơn annotation

Ví dụ:

~~~java
// Phương án không phù hợp với domain core cô lập chặt.
import org.springframework.data.domain.AbstractAggregateRoot;

public class MemberCard
        extends AbstractAggregateRoot<MemberCard> {
    // Business state và hành vi...
}
~~~

Lớp miền giờ phụ thuộc trực tiếp một base class Spring Data để đăng ký event. Không thể thay bằng một superclass khác do Java chỉ hỗ trợ **một class cha trực tiếp**. Framework base class có thể mang sẵn state, method có ý nghĩa lifecycle và yêu cầu runtime; nó không còn là metadata thuần.

Một interface framework cũng có thể tạo coupling tương tự, ví dụ domain class **implements UserDetails** của Spring Security. Chỉ đổi từ extends thành implements **không tự khắc phục** hướng phụ thuộc: domain vẫn import interface của framework.

## 3. Sơ đồ vị trí phụ thuộc

~~~mermaid
flowchart LR
    WEB["Spring MVC / Auth controller"] --> IN["SuspendMemberCardInputBoundary"]
    IN -.->|implemented by| UC["SuspendMemberCard"]
    UC --> DOM["MemberCard / CardStatus"]
    UC --> PORT["MemberCardRepository port"]
    SQL["JDBC/JPA adapter"] -.->|implements| PORT
    SQL --> DB[("Database")]
    PRES["HTTP presenter / response mapper"] --> IN
    BOOT["Spring @Configuration"] --> WEB
    BOOT --> UC
    BOOT --> SQL
~~~

Sơ đồ trên được giản lược để mô tả **quan hệ mã nguồn và wiring**: use case triển khai input boundary thuộc application; repository adapter triển khai output port thuộc application; bootstrap biết các implementation để nối phụ thuộc.

**Luồng chạy** lại có thể đi như sau:

~~~text
HTTP request
   -> @RestController
   -> SuspendMemberCardInputBoundary
   -> SuspendMemberCard (application use case)
   -> MemberCardRepository interface
   -> JdbcMemberCardRepositoryAdapter (@Repository)
   -> JDBC -> Database
   <- kết quả port
   <- kết quả use case
   -> HTTP presenter -> JSON response
~~~

Interactor gọi một adapter chạy ở vòng ngoài **không có nghĩa** mã nguồn của interactor import class adapter. Điều này chính là **Dependency Inversion**: core định nghĩa contract, composition root cung cấp implementation.

### Ví dụ cấu trúc gói hoặc module

~~~text
member-domain/
  MemberCard.java
  CardStatus.java
  CardNotSuspendable.java

member-application/
  SuspendMemberCardInputBoundary.java
  SuspendMemberCard.java
  SuspendCardResult.java
  MemberCardRepository.java
  LoadedMemberCard.java

member-adapters/
  web/SuspendCardController.java
  web/SuspendCardHttpPresenter.java
  persistence/JdbcMemberCardRepositoryAdapter.java
  persistence/MemberCardJpaRow.java

member-bootstrap/
  MemberModuleConfiguration.java
  ApplicationMain.java
~~~

Tên package/module chỉ minh họa. Điều quan trọng là **import graph và quyền thay đổi**, không phải có chính xác bốn thư mục. Một ứng dụng nhỏ có thể bắt đầu bằng các package trong cùng project, rồi tạo module build tách biệt khi cần bảo đảm mạnh hơn.

## 4. Bài toán xuyên suốt: tạm khóa thẻ thành viên

Một hệ thống hội viên có thao tác **SuspendMemberCard**. Giả định nghiệp vụ để minh họa:

1. Người gọi phải được xác thực và chỉ có thể tự tạm khóa thẻ mình sở hữu.
2. Chỉ thẻ trạng thái **ACTIVE** được chuyển sang **SUSPENDED** bằng use case này.
3. Thẻ **CLOSED** không thể kích hoạt lại qua thao tác tạm khóa; **SUSPENDED** không được hiểu là yêu cầu mới thành công nếu sản phẩm chưa quy định tính idempotent.
4. Không cho khách sửa trực tiếp ownerId, trạng thái hoặc version qua HTTP body.
5. Nếu thẻ đã thay đổi trạng thái/phiên bản từ khi đọc đến lúc ghi, tránh ghi đè trạng thái mới.
6. Chỉ trả kết quả thành công khi cập nhật đã được xác nhận theo transaction boundary.

Đây là chính sách **giả định**, không phải luật bắt buộc của mọi hệ thống thẻ. Nó làm rõ trách nhiệm:

| Vấn đề | Nơi sở hữu |
| --- | --- |
| Token hợp lệ, route và nội dung JSON | Authentication middleware/controller |
| Ai sở hữu thẻ này? | Use case/domain policy |
| Thẻ ACTIVE có được tạm khóa? | Domain entity |
| Tải thẻ và kiểm tra version tại ghi | Repository port + persistence adapter |
| SQL/driver/transaction | Infrastructure/persistence adapter |
| HTTP 200, 404, 409 và thông điệp | Presenter/controller |
| Kết nối implementation cụ thể | Composition root |

Không phải mọi ứng dụng đều cần một framework để chạy các quy tắc trên. Ta sẽ xây phần **domain/application bằng Java 17 thuần**, sau đó thêm Spring ở vòng ngoài.

## 5. Lõi miền không chứa annotation của framework

### 5.1. Trạng thái của thẻ

~~~java
// member-domain/CardStatus.java
package member.domain;

public enum CardStatus {
    ACTIVE,
    SUSPENDED,
    CLOSED
}
~~~

~~~java
// member-domain/CardNotSuspendable.java
package member.domain;

public final class CardNotSuspendable
        extends RuntimeException {
    public CardNotSuspendable() {
        super("CARD_NOT_SUSPENDABLE");
    }
}
~~~

CardNotSuspendable kế thừa **java.lang.RuntimeException** của JDK, không phải base class của Spring. Việc dùng một exception chuyên biệt hoặc một Result type thuần đều hợp lệ; quan trọng là phản ánh lý do nghiệp vụ và không phụ thuộc HTTP 409.

### 5.2. Entity giữ bất biến của mình

~~~java
// member-domain/MemberCard.java
package member.domain;

import java.util.Objects;

public final class MemberCard {
    private final String id;
    private final String ownerId;
    private final CardStatus status;

    public MemberCard(
            String id,
            String ownerId,
            CardStatus status
    ) {
        if (id == null || id.isBlank()
                || ownerId == null || ownerId.isBlank()) {
            throw new IllegalArgumentException(
                    "INVALID_CARD_IDENTITY"
            );
        }
        this.id = id;
        this.ownerId = ownerId;
        this.status = Objects.requireNonNull(status);
    }

    public MemberCard suspend() {
        if (status != CardStatus.ACTIVE) {
            throw new CardNotSuspendable();
        }
        return new MemberCard(
                id, ownerId, CardStatus.SUSPENDED
        );
    }

    public String id() { return id; }
    public String ownerId() { return ownerId; }
    public CardStatus status() { return status; }
}
~~~

Lớp này:

- Không có @Entity, @Service, @Component, @JsonProperty, @PreAuthorize hoặc @Transactional.
- Không kéo Spring, JPA, Jackson hay JDBC vào classpath của domain module.
- Không mở session, không đọc security context, không gửi HTTP response.
- Không có setter công khai để controller tự đổi CLOSED thành ACTIVE.
- Có thể tạo và test độc lập bằng Java/JUnit.

Trong ví dụ, suspend trả **một MemberCard mới bất biến**. Dự án có thể dùng entity mutable với method có guard; bất biến nghiệp vụ và hướng phụ thuộc mới là trọng tâm. Không phải cứ dùng record hoặc immutable object mới được xem là Clean Architecture.

### Tránh “framework-base entity” dù method nghiệp vụ đúng

~~~java
// Không phù hợp nếu yêu cầu member-domain biên dịch
// độc lập với JPA và Spring.
@jakarta.persistence.Entity
public class MemberCard
        extends org.springframework.data.domain
                .AbstractAggregateRoot<MemberCard> {

    @jakarta.persistence.Id
    private String id;

    // ...
}
~~~

Dù entity vẫn có method suspend hợp lệ, module domain đã bị gắn với framework và cơ chế domain-event của Spring Data. Có thể chọn điều đó trong một dự án thực dụng; nhưng **không** nên đồng thời tuyên bố domain hoàn toàn độc lập ORM/framework.

## 6. Application định nghĩa input boundary và repository port

Lõi application cần dữ liệu thẻ kèm **phiên bản lưu trữ** và một thao tác ghi có điều kiện. Không cần biết annotation @Version hoặc loại transaction của hạ tầng.

~~~java
// member-application/LoadedMemberCard.java
package member.application;

import member.domain.MemberCard;
import java.util.Objects;

public record LoadedMemberCard(
        MemberCard card,
        long version
) {
    public LoadedMemberCard {
        Objects.requireNonNull(card);
        if (version < 0) {
            throw new IllegalArgumentException(
                    "INVALID_CARD_VERSION"
            );
        }
    }
}
~~~

~~~java
// member-application/MemberCardRepository.java
package member.application;

import java.util.Optional;

public interface MemberCardRepository {
    Optional<LoadedMemberCard> findById(String cardId);

    // True chỉ khi điều kiện ID/version/trạng thái đều đúng
    // và thao tác có hậu điều kiện commit theo hợp đồng.
    boolean suspendIfVersionMatches(
            String cardId,
            long expectedVersion
    );
}
~~~

~~~java
// member-application/SuspendCardResult.java
package member.application;

public enum SuspendCardResult {
    SUSPENDED,
    CARD_NOT_FOUND,
    NOT_OWNER,
    NOT_SUSPENDABLE,
    CONCURRENT_CHANGE
}
~~~

~~~java
// member-application/SuspendMemberCardInputBoundary.java
package member.application;

public interface SuspendMemberCardInputBoundary {
    SuspendCardResult execute(
            String cardId,
            String authenticatedOwnerId
    );
}
~~~

**Đây là các interface/record/enum do ứng dụng sở hữu.** Không có JpaRepository, ResponseEntity, Spring Pageable, Principal của web framework hoặc EntityManager trong chữ ký.

### Use case xử lý quyền và quyết định nghiệp vụ

~~~java
// member-application/SuspendMemberCard.java
package member.application;

import member.domain.CardNotSuspendable;
import member.domain.MemberCard;

public final class SuspendMemberCard
        implements SuspendMemberCardInputBoundary {

    private final MemberCardRepository cards;

    public SuspendMemberCard(MemberCardRepository cards) {
        this.cards = cards;
    }

    @Override
    public SuspendCardResult execute(
            String cardId,
            String authenticatedOwnerId
    ) {
        var loaded = cards.findById(cardId);
        if (loaded.isEmpty()) {
            return SuspendCardResult.CARD_NOT_FOUND;
        }

        LoadedMemberCard snapshot = loaded.orElseThrow();
        MemberCard original = snapshot.card();

        if (!original.ownerId().equals(authenticatedOwnerId)) {
            return SuspendCardResult.NOT_OWNER;
        }

        MemberCard suspended;
        try {
            suspended = original.suspend();
        } catch (CardNotSuspendable ex) {
            return SuspendCardResult.NOT_SUSPENDABLE;
        }

        boolean saved = cards.suspendIfVersionMatches(
                suspended.id(),
                snapshot.version()
        );
        return saved
                ? SuspendCardResult.SUSPENDED
                : SuspendCardResult.CONCURRENT_CHANGE;
    }
}
~~~

Phương thức suspend ở đây xác nhận **domain policy** và trả về trạng thái mới trước khi ghi; repository lưu thay đổi bằng một thao tác có điều kiện. Vì entity ví dụ bất biến và phép biến đổi chỉ thay ACTIVE thành SUSPENDED, code dùng identity từ đối tượng mới và không cần chuyển toàn bộ object vào repository. Nếu trong nghiệp vụ có nhiều field liên quan, port cần được mở rộng để nhận **dữ liệu đã được domain quyết định** và lưu một cách nguyên tử.

**Điểm giới hạn:** repository method được đặt tên rõ **suspendIfVersionMatches**, nên SQL adapter biết trạng thái đích SUSPENDED. Đây là lựa chọn đơn giản vì thao tác chỉ có một chuyển trạng thái cố định. Với flow lớn hơn, port nên nhận trạng thái/aggregate đã được domain quyết định thay vì viết lại nhiều quy tắc chuyển trạng thái bên trong SQL.

Use case không đọc thread-local SecurityContextHolder để tìm user, không mở transaction bằng TransactionTemplate và không được bọc bằng @Service ở module application. Composition root sẽ tạo instance qua constructor.

### Quyền sở hữu và trạng thái không phải hai lớp kiểm tra trùng nhau

Kiểm tra ownerId là một **quy tắc ủy quyền cho use case**. Middleware có thể xác thực danh tính và chặn role tổng quát, nhưng không tự động biết người gọi có sở hữu *thẻ cụ thể* hay không. Kiểm tra ACTIVE → SUSPENDED là **invariant domain**. Chúng phải còn hiệu lực cả khi use case được gọi từ CLI hoặc message consumer đáng tin cậy.

## 7. Persistence adapter có thể dùng Spring, JDBC và JPA thoải mái

Khi mục tiêu là cô lập chặt, **cấm phụ thuộc framework trong lõi không đồng nghĩa cấm dùng framework trong toàn bộ hệ thống**. Chính adapter là nơi ta có thể dùng đầy đủ tính năng driver, ORM, annotation, transaction và query optimization.

### 7.1. Schema lưu trữ minh họa

~~~sql
CREATE TABLE member_cards (
    id VARCHAR(64) PRIMARY KEY,
    owner_id VARCHAR(64) NOT NULL,
    status VARCHAR(24) NOT NULL,
    version BIGINT NOT NULL DEFAULT 0,
    CONSTRAINT ck_member_card_status
        CHECK (status IN ('ACTIVE', 'SUSPENDED', 'CLOSED')),
    CONSTRAINT ck_member_card_version
        CHECK (version >= 0)
);

CREATE INDEX idx_member_cards_owner_id
ON member_cards (owner_id);
~~~

Đây là một schema minh họa: môi trường thực tế cần kế hoạch migration, foreign key, index và điều kiện dữ liệu tương ứng. **Database constraint bảo vệ dữ liệu ở tầng lưu trữ; domain method bảo vệ ý nghĩa hành vi.** Hai cơ chế có thể hỗ trợ nhau, không thay thế hoàn toàn nhau.

### 7.2. Adapter triển khai repository port bằng Spring JDBC

~~~java
// member-adapters/persistence/JdbcMemberCardRepositoryAdapter.java
package member.adapters.persistence;

import member.application.LoadedMemberCard;
import member.application.MemberCardRepository;
import member.domain.CardStatus;
import member.domain.MemberCard;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;
import org.springframework.transaction.annotation.Transactional;

import java.util.List;
import java.util.Optional;

@Repository
public class JdbcMemberCardRepositoryAdapter
        implements MemberCardRepository {
    private final JdbcTemplate jdbc;

    public JdbcMemberCardRepositoryAdapter(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Override
    @Transactional(readOnly = true)
    public Optional<LoadedMemberCard> findById(String cardId) {
        List<LoadedMemberCard> rows = jdbc.query(
            "SELECT id, owner_id, status, version " +
            "FROM member_cards WHERE id = ?",
            (rs, rowNum) -> {
                var card = new MemberCard(
                    rs.getString("id"),
                    rs.getString("owner_id"),
                    CardStatus.valueOf(rs.getString("status"))
                );
                long version = rs.getLong("version");
                if (rs.wasNull()) {
                    throw new IllegalStateException(
                        "INVALID_STORED_CARD_VERSION"
                    );
                }
                return new LoadedMemberCard(card, version);
            },
            cardId
        );
        return rows.stream().findFirst();
    }

    @Override
    @Transactional
    public boolean suspendIfVersionMatches(
            String cardId,
            long expectedVersion
    ) {
        int affected = jdbc.update(
            "UPDATE member_cards " +
            "SET status = ?, version = version + 1 " +
            "WHERE id = ? AND version = ? AND status = ?",
            "SUSPENDED",
            cardId,
            expectedVersion,
            "ACTIVE"
        );
        if (affected > 1) {
            throw new IllegalStateException(
                "UNEXPECTED_AFFECTED_ROW_COUNT"
            );
        }
        return affected == 1;
    }
}
~~~

Ở adapter:

- @Repository giúp Spring quản lý bean/persistence exceptions theo cấu hình.
- @Transactional điều khiển giao dịch của thao tác dữ liệu ở vòng ngoài.
- JdbcTemplate xử lý SQL, parameter binding và mapping ResultSet.
- CardStatus.valueOf được dùng để khôi phục mã đã biết; dữ liệu lạ gây lỗi kỹ thuật, không tự biến thành ACTIVE.
- **UPDATE có điều kiện trạng thái và version** bảo vệ khi nhiều request cùng đọc một bản ghi.

Trong codebase lớn, mapper có thể là class riêng để test các trường null, enum legacy và kiểu dữ liệu. Đoạn code này là ví dụ gọn, không bao gồm logging, migration hoặc retry.

### 7.3. Chú ý ranh giới commit

Một phương thức @Transactional ở adapter thường chạy dưới Spring proxy. Với transaction do proxy đó sở hữu, commit diễn ra khi lời gọi ra ngoài phương thức hoàn tất qua proxy. Nhưng nếu adapter **tham gia một transaction lớn hơn**, giá trị true có thể được trả về trước commit cuối cùng của transaction ngoài.

Do đó, contract “true nghĩa là đã commit vĩnh viễn” chỉ đúng nếu **ranh giới transaction thực tế** bảo đảm nó. Khi use case có nhiều lệnh ghi cần cùng transaction, hãy đặt transaction boundary ở decorator orchestration ngoài core hoặc một unit-of-work abstraction; không coi từng repository call trả true là bằng chứng toàn bộ quy trình đã commit.

**Trường hợp xung đột:** hai transaction đọc version 7 cùng lúc. Chỉ update thỏa version = 7 và status = ACTIVE mới đổi được trạng thái sang SUSPENDED và tăng version; transaction còn lại thấy 0 hàng hoặc lỗi lock/timeout theo hành vi DBMS. Phải phân loại đúng: 0 hàng là conflict theo contract; lỗi database/timeout là **sự cố hạ tầng** cần được xử lý riêng, không ngụy trang thành NOT_SUSPENDABLE.

### 7.4. Nếu dùng JPA, @Entity vẫn nằm ở adapter

~~~java
// member-adapters/persistence/MemberCardJpaRow.java
package member.adapters.persistence;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

@Entity
@Table(name = "member_cards")
public class MemberCardJpaRow {
    @Id
    @Column(name = "id")
    private String id;

    @Column(name = "owner_id")
    private String ownerId;

    @Column(name = "status")
    private String status;

    @Version
    @Column(name = "version")
    private long version;

    protected MemberCardJpaRow() {}

    public String id() { return id; }
    public String ownerId() { return ownerId; }
    public String status() { return status; }
    public long version() { return version; }
}
~~~

Đây là **phương án persistence thay thế** cho adapter JDBC ở trên, không bắt buộc sử dụng đồng thời. JPA row có constructor rỗng và annotation phục vụ ORM; domain MemberCard vẫn là final class thuần, không cần tuân theo yêu cầu proxy/hydration của JPA.

Một JpaMemberCardRepositoryAdapter sẽ ánh xạ **MemberCardJpaRow → MemberCard**, kiểm tra enum, identity và version trước khi trả cho application. Khi ghi, adapter quản lý entity managed, @Version hoặc conditional update đúng transaction.

**Đừng chỉ di chuyển annotation rồi để object ORM đi qua port.** Nếu MemberCardRepository trả MemberCardJpaRow hoặc javax.persistence.Query, application vẫn bị ràng buộc framework. Ranh giới đúng gồm **cả kiểu dữ liệu lẫn hành vi runtime**, không chỉ vị trí đặt @Entity.

### 7.5. Lazy loading không được rò ra domain

Với aggregate phức tạp, ORM có thể tạo proxy hoặc lazy collection. Nếu use case nhận một object có collection lazy và gọi method khi session đóng, nó có thể gây lỗi lazy initialization; nếu session còn mở đến presenter thì việc trình bày có thể tự kích hoạt thêm query.

Với phương án cô lập chặt:

1. Persistence adapter chủ động tải các dữ liệu cần cho **bất biến nghiệp vụ**.
2. Mapper xây domain aggregate đầy đủ theo contract (hoặc read projection cho danh sách).
3. Use case không giữ Session/EntityManager và không đòi “Open Session in View”.
4. Presenter không gọi repository/ORM khi format response.

Nếu mapper tạo aggregate thiếu một quan hệ quan trọng, tách model không tự cứu được. Contract của repository phải nêu **đủ dữ liệu nào** để domain decision đúng.

## 8. @RestController và response mapping đặt ngoài application

Spring MVC đóng vai trò **inbound adapter**. Nó chuyển HTTP request thành input cho use case và chuyển result ứng dụng thành HTTP response.

### 8.1. Presenter/response mapper chỉ nói về HTTP

~~~java
// member-adapters/web/SuspendCardHttpPresenter.java
package member.adapters.web;

import member.application.SuspendCardResult;
import org.springframework.http.ResponseEntity;
import java.util.Map;

public final class SuspendCardHttpPresenter {
    public ResponseEntity<Map<String, String>> toHttp(
            String cardId,
            SuspendCardResult result
    ) {
        return switch (result) {
            case SUSPENDED -> ResponseEntity.ok(
                Map.of("cardId", cardId, "status", "SUSPENDED")
            );
            case CARD_NOT_FOUND, NOT_OWNER ->
                ResponseEntity.status(404).body(
                    Map.of("code", "CARD_NOT_FOUND")
                );
            case NOT_SUSPENDABLE ->
                ResponseEntity.status(409).body(
                    Map.of("code", "CARD_NOT_SUSPENDABLE")
                );
            case CONCURRENT_CHANGE ->
                ResponseEntity.status(409).body(
                    Map.of("code", "CONCURRENT_CHANGE")
                );
        };
    }
}
~~~

Chọn 404 cho NOT_OWNER ở ví dụ là một **quyết định bảo vệ thông tin tồn tại** của thẻ. Có API chọn 403 khi đã xác thực nhưng không đủ quyền; cần thống nhất theo yêu cầu sản phẩm. Application không biết ResponseEntity hay mã 404.

### 8.2. Spring MVC controller chỉ gọi input boundary

~~~java
// member-adapters/web/SuspendCardController.java
package member.adapters.web;

import member.application.SuspendMemberCardInputBoundary;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;
import java.security.Principal;
import java.util.Map;

@RestController
public class SuspendCardController {
    private final SuspendMemberCardInputBoundary useCase;
    private final SuspendCardHttpPresenter presenter =
        new SuspendCardHttpPresenter();

    public SuspendCardController(
            SuspendMemberCardInputBoundary useCase
    ) {
        this.useCase = useCase;
    }

    @PostMapping("/v1/member-cards/{cardId}/suspend")
    public ResponseEntity<Map<String, String>> suspend(
            @PathVariable String cardId,
            Principal principal
    ) {
        if (principal == null) {
            return ResponseEntity.status(401).body(
                Map.of("code", "UNAUTHENTICATED")
            );
        }
        if (cardId == null || cardId.isBlank()
                || cardId.length() > 64) {
            return ResponseEntity.badRequest().body(
                Map.of("code", "INVALID_CARD_ID")
            );
        }

        // principal.getName() phải được cấu hình là actorId
        // ổn định đã được xác minh, không phải tên hiển thị.
        var result = useCase.execute(
            cardId, principal.getName()
        );
        return presenter.toHttp(cardId, result);
    }
}
~~~

Controller chứa annotation @RestController, @PostMapping và @PathVariable **đúng ở vòng ngoài**. Nó kiểm tra cú pháp route, sử dụng principal đã được authentication middleware cung cấp và không gọi JDBC/EntityManager trực tiếp.

Những điều cần làm trong hệ thống thật:

- Spring Security phải cấu hình route, xác thực token/session và mapping principal đáng tin cậy; **Principal.getName() không mặc định là business ownerId** trong mọi security setup.
- Có thể dùng @AuthenticationPrincipal hoặc adapter chuyên trách để lấy subject/actorId; chỉ đặt kiểu SecurityContext/JWT ở web adapter.
- Controller có thể nhận DTO và Bean Validation ở tầng HTTP, nhưng không bind trực tiếp JSON vào JPA entity.
- Authentication và authorization trên **tài nguyên cụ thể** là hai chuyện khác nhau: route yêu cầu đăng nhập chưa chứng minh user sở hữu cardId.
- Global exception handler nên ánh xạ lỗi hạ tầng/validation thành mã lỗi công khai, không đưa stack trace hoặc SQL ra client.

### 8.3. HTTP DTO/serialization annotation không đi vào domain

Nếu một endpoint yêu cầu một lý do tạm khóa, có thể định nghĩa DTO riêng:

~~~java
// member-adapters/web/SuspendCardRequest.java
package member.adapters.web;

import com.fasterxml.jackson.annotation.JsonProperty;
import jakarta.validation.constraints.NotBlank;

public record SuspendCardRequest(
        @JsonProperty("reason")
        @NotBlank String reason
) {}
~~~

Đoạn code là **ví dụ DTO mở rộng**, chưa sử dụng trong use case SuspendMemberCard hiện tại. Nếu reason trở thành điều kiện nghiệp vụ, adapter phải chuyển chuỗi thành **kiểu ứng dụng/domain có validation**, mở rộng input boundary và policy phù hợp; chỉ thêm @NotBlank ở controller không đủ.

Tại web DTO, @JsonProperty hoặc @NotBlank phục vụ hợp đồng HTTP. Nếu đặt thẳng lên MemberCard để “tận dụng lại kiểu dữ liệu”, domain bắt đầu phụ thuộc thư viện serialization/validation và có nguy cơ làm lộ field không được phép.

## 9. Composition root thay thế @Service trong use case

Một cám dỗ thường gặp:

~~~java
// Không đúng mục tiêu cô lập chặt.
@org.springframework.stereotype.Service
public class SuspendMemberCard {
    // ...
}
~~~

Chỉ một annotation @Service có thể khiến một core use case **biên dịch phụ thuộc Spring Context**. Khi đó không còn đúng tiêu chí “xóa thư viện Spring khỏi domain/application mà core vẫn build”.

Không cần đổi use case thành một Spring bean bằng annotation. **Composition root** có thể đăng ký một class thuần với container.

~~~java
// member-bootstrap/MemberModuleConfiguration.java
package member.bootstrap;

import member.application.MemberCardRepository;
import member.application.SuspendMemberCard;
import member.application.SuspendMemberCardInputBoundary;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MemberModuleConfiguration {
    @Bean
    public SuspendMemberCardInputBoundary suspendMemberCard(
            MemberCardRepository repository
    ) {
        return new SuspendMemberCard(repository);
    }
}
~~~

Spring có thể tạo MemberCardRepository bằng cách component-scan lớp @Repository ở adapter. Bean factory tạo SuspendMemberCard thuần và trả về input boundary. Controller inject interface đó.

Lúc này:

~~~text
member-domain       -> JDK
member-application  -> member-domain + JDK
member-adapters     -> member-application/domain + Spring/JDBC/JPA
member-bootstrap    -> cả interface + implementations + Spring
~~~

**Điều phải chú ý:** thành công của kỹ thuật này không phụ thuộc annotation @Bean “thần kỳ”. Cốt lõi là **điểm nào nắm concrete dependencies** và **core chỉ nhận dependency qua constructor/interface**. Nếu không dùng Spring, bootstrap vẫn có thể viết:

~~~java
var repository = new SomeJdbcRepositoryAdapter(dataSource);
var useCase = new SuspendMemberCard(repository);
var controller = new SomeHttpController(useCase);
~~~

Đây là **pseudocode wiring**, các class Some... đại diện cho implementation ngoài lõi. Không cần sửa chính sách trong SuspendMemberCard khi thay cơ chế khởi tạo.

### Không dùng service locator trong domain

Một cách “né” annotation nhưng vẫn coupling hạ tầng:

~~~java
// Anti-pattern: domain/use case tự đi tìm bean từ container.
public final class SuspendMemberCard {
    public void execute(String id) {
        var repository = SpringContextHolder
            .getBean(MemberCardRepository.class);
        // ...
    }
}
~~~

Code này không thể hiện dependency trong constructor, phụ thuộc một service locator mang tính Spring và khó kiểm thử. **Ẩn import sau một static helper không biến thiết kế thành Dependency Inversion**.

## 10. @Transactional: di chuyển annotation chưa đủ, phải đúng transaction boundary

**Transaction** là một điểm dễ hiểu sai vì use case cần bảo đảm tính nguyên tử, nhưng core không nhất thiết cần biết *công nghệ* quản lý transaction.

### 10.1. Khi một repository operation tự đủ nguyên tử

Trong ví dụ SuspendMemberCard, adapter dùng một câu UPDATE có điều kiện để thay trạng thái và version. Một câu UPDATE trên một hàng thường là thao tác nguyên tử theo database; @Transactional ở adapter có thể quản lý transaction cần thiết. Với ca sử dụng chỉ có một ghi như vậy, đây có thể là lựa chọn đủ.

Tuy nhiên, khi use case phải **ghi hai aggregate, bản ghi audit và outbox cùng commit**, việc mỗi repository tự mở transaction độc lập là **không đủ**. Nếu ghi audit thành công rồi cập nhật thẻ thất bại, hệ thống có thể để lại dấu vết không nhất quán.

### 10.2. Decorator transaction ở vòng ngoài

Một lựa chọn là tạo decorator **triển khai chính input boundary** và bọc toàn bộ lời gọi use case trong một transaction. Core vẫn không import @Transactional:

~~~java
// member-adapters/transactions/TransactionalSuspendCard.java
package member.adapters.transactions;

import member.application.SuspendCardResult;
import member.application.SuspendMemberCardInputBoundary;
import org.springframework.transaction.annotation.Transactional;

public class TransactionalSuspendCard
        implements SuspendMemberCardInputBoundary {
    private final SuspendMemberCardInputBoundary delegate;

    public TransactionalSuspendCard(
            SuspendMemberCardInputBoundary delegate
    ) {
        this.delegate = delegate;
    }

    @Override
    @Transactional
    public SuspendCardResult execute(
            String cardId, String authenticatedOwnerId
    ) {
        return delegate.execute(cardId, authenticatedOwnerId);
    }
}
~~~

Khi dùng decorator này, composition root đăng ký decorator làm input boundary cuối cùng thay vì đăng ký use case trần:

~~~java
// member-bootstrap/MemberModuleConfiguration.java
package member.bootstrap;

import member.application.MemberCardRepository;
import member.application.SuspendMemberCard;
import member.application.SuspendMemberCardInputBoundary;
import member.adapters.transactions.TransactionalSuspendCard;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MemberModuleConfiguration {
    @Bean
    public SuspendMemberCardInputBoundary suspendMemberCard(
            MemberCardRepository repository
    ) {
        return new TransactionalSuspendCard(
            new SuspendMemberCard(repository)
        );
    }
}
~~~

Hai cấu hình @Configuration ở phần 9 và phần này là **hai phương án thay thế nhau**, không khai báo cả hai bean cùng tên trong một ứng dụng. Class decorator trở thành Spring bean nên Spring transaction proxy có thể áp dụng annotation của nó khi được gọi qua proxy từ controller.

**Cẩn trọng:** các transaction manager và proxy cụ thể phải được cấu hình đúng. Những lời gọi nội bộ trong cùng class (self-invocation) có thể **bỏ qua transaction proxy** trong proxy-based mode. Bắt lỗi hạ tầng rồi chuyển thành kết quả bình thường bên trong transaction cũng có thể khiến framework không rollback nếu không cấu hình/đánh dấu rollback. Cần integration test điều kiện rollback/commit thực tế, không chỉ kiểm tra có @Transactional trong file.

### 10.3. Lỗi concurrency và thời điểm báo thành công

- Transaction có thể flush SQL thành công nhưng commit sau đó thất bại.
- Exception optimistic lock có thể chỉ xuất hiện khi flush/commit, không phải lúc gọi domain method.
- Nếu adapter tham gia transaction của decorator, kết quả SAVED ở port có thể chỉ mang nghĩa “đã thực hiện lệnh ghi”; **response thành công** chỉ được phát sau khi transaction wrapper thoát thành công qua proxy.
- Khi gửi message/email sau commit, dùng outbox/event relay hoặc cơ chế bảo đảm phù hợp; không gửi “đã tạm khóa thành công” từ callback @PreUpdate.

Không thể chỉ chuyển annotation @Transactional từ use case sang class bất kỳ rồi khẳng định đã cô lập đúng. **Vị trí transaction là một quyết định nhất quán dữ liệu**, còn annotation là cơ chế triển khai quyết định đó.

## 11. @PreAuthorize và các chi tiết security: giữ đúng ranh giới

Spring Security hỗ trợ chặn các request bằng filter chain và method security. Với cô lập chặt, kiểu **Authentication**, **SecurityContext**, **GrantedAuthority**, JWT claims, session và @PreAuthorize nên được xử lý ở adapter hoặc lớp bảo mật ngoài lõi.

Ví dụ web adapter có thể dùng:

~~~java
// member-adapters/web/SuspendCardController.java
// Đoạn minh họa tăng cường cho controller phần 8.
@org.springframework.security.access.prepost
    .PreAuthorize("isAuthenticated()")
@org.springframework.web.bind.annotation.PostMapping(
    "/v1/member-cards/{cardId}/suspend"
)
public org.springframework.http.ResponseEntity<?> suspend(
        @org.springframework.web.bind.annotation.PathVariable
        String cardId,
        java.security.Principal principal
) {
    // Parse dữ liệu rồi gọi SuspendMemberCardInputBoundary.
    throw new UnsupportedOperationException(
        "Illustrative adapter fragment only"
    );
}
~~~

Đây là **một fragment minh họa annotation**, không phải method thứ hai cần ghép vào controller mẫu. Trong sản phẩm thật, Spring Security phải được bật và cấu hình method security; annotation đơn lẻ không thay thế cấu hình xác thực.

Điều quan trọng hơn là phân biệt:

- **Đã xác thực**: ai đang gọi? Cơ chế xác minh token và mapping principal thuộc security/inbound adapter.
- **Có quyền thực hiện thao tác lên thẻ này**: ownerId của thẻ có đúng người gọi không? Quy tắc của **application use case** hoặc policy miền.
- **Có quyền xem trường thông tin nào**: use case chọn dữ liệu được phép công bố; presenter format theo hợp đồng API.

Nếu đặt @PreAuthorize với một biểu thức SpEL truy vấn database trực tiếp vào entity miền, core đã phụ thuộc Spring Security và hành vi ủy quyền có nguy cơ bị khóa vào cách người dùng gọi qua proxy. **Một lời gọi thuần Java trong test, CLI hoặc batch không tự kích hoạt method-security proxy**. Chính sách quyền quan trọng không được chỉ tồn tại trong annotation ở HTTP route nếu nhiều kênh cùng gọi use case.

### Cách dùng framework security mà vẫn giữ application thuần

Nếu quyền phức tạp hơn so sánh ownerId, application có thể định nghĩa port:

~~~java
// member-application/CardAccessPolicy.java
package member.application;

public interface CardAccessPolicy {
    boolean canSuspend(String actorId, String cardId);
}
~~~

Một implementation ở vòng ngoài có thể gọi identity service hoặc policy engine. Nhưng **đừng tạo port cho mọi kiểm tra đơn giản**; nếu ownerId đã có trong entity và rule chỉ là người sở hữu được phép thao tác, một phép so sánh tại use case có thể đủ rõ.

Nếu chính sách cần đọc quyền từ nguồn ngoài, hợp đồng nên trả **quyết định có nghĩa đối với use case**, không trả Authentication, PermissionEvaluator hay một exception đặc thù Spring.

## 12. Listener, scheduler và event: annotation ở inbound/outbound adapter

Một listener nhận message từ Kafka hoặc RabbitMQ, một job có @Scheduled hoặc một HTTP endpoint đều là **cửa vào** của hệ thống nếu chúng khởi động use case. Chúng không phải nơi lưu trữ chính sách nghiệp vụ.

### 12.1. @KafkaListener nằm ở message adapter

~~~java
// member-adapters/messaging/SuspendCardListener.java
package member.adapters.messaging;

import member.application.SuspendMemberCardInputBoundary;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Component;

@Component
public class SuspendCardListener {
    private final SuspendMemberCardInputBoundary useCase;
    private final TrustedCommandDecoder decoder;

    public SuspendCardListener(
            SuspendMemberCardInputBoundary useCase,
            TrustedCommandDecoder decoder
    ) {
        this.useCase = useCase;
        this.decoder = decoder;
    }

    @KafkaListener(topics = "member-card-suspend-commands")
    public void onMessage(String payload) {
        var command = decoder.verifyAndDecode(payload);
        useCase.execute(command.cardId(), command.actorId());
    }
}
~~~

**TrustedCommandDecoder** là thành phần ở adapter, được giả định xác minh nguồn phát, chữ ký hoặc các bảo đảm ủy quyền cần thiết trước khi cung cấp actorId. Không thể tin một chuỗi actorId trong message tùy ý chỉ vì message đến từ broker. Trong hệ thống thật, phải bổ sung idempotency, xác nhận offset/ack, chính sách retry/dead-letter và xử lý các kết quả nghiệp vụ theo hợp đồng consumer.

Nếu lệnh do **hệ thống tự động** phát mà không có owner cá nhân, không được lén truyền chuỗi “SYSTEM” vào một use case chỉ cho chủ thẻ tự khóa. Hãy xác định một **use case/quyền riêng** cho tác vụ hệ thống hoặc mô hình policy minh bạch.

### 12.2. @Scheduled ở adapter và use case có ý nghĩa riêng

~~~java
// member-adapters/scheduler/ExpiryJob.java
package member.adapters.scheduler;

import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
public class ExpiryJob {
    private final ExpireMemberCardsInputBoundary useCase;

    public ExpiryJob(ExpireMemberCardsInputBoundary useCase) {
        this.useCase = useCase;
    }

    @Scheduled(cron = "0 0 2 * * *")
    public void run() {
        useCase.expireDueCards();
    }
}
~~~

Đây là fragment cho một **use case khác**, ExpireMemberCardsInputBoundary, nhằm minh họa vị trí annotation. Cron phụ thuộc timezone và chính sách vận hành của scheduler; thời điểm kinh doanh “hết hạn lúc nào” phải được định nghĩa riêng trong domain/application, không suy ra từ cron của server. Với hệ thống nhiều instance, cần cơ chế tránh chạy trùng nếu job gây side effect không idempotent.

### 12.3. Event miền không phải Spring ApplicationEvent

Domain có thể tạo một event thuần:

~~~java
// member-domain/MemberCardSuspended.java
package member.domain;

import java.time.Instant;

public record MemberCardSuspended(
        String cardId,
        Instant occurredAt
) {}
~~~

Event nên diễn đạt một **sự kiện nghiệp vụ đã được xác định**, không import ApplicationEventPublisher hoặc annotation @EventListener. Một outbound adapter có thể chuyển event thành message sau khi transaction commit, hoặc ghi vào outbox cùng transaction rồi phát bất đồng bộ.

Không nên phát email/message ngay trong domain entity chỉ để “tiện có event”. Domain quyết định **điều gì đã xảy ra**, application/transaction boundary quyết định cách đảm bảo hiệu ứng, adapter quyết định **gửi bằng công nghệ nào**.

### 12.4. @EventListener và AFTER_COMMIT

Spring hỗ trợ callback sự kiện và transaction listener ở vòng ngoài. Chúng hữu ích, nhưng cần hiểu độ bền:

- Một callback chạy **sau commit** có thể thất bại vì tiến trình bị dừng hoặc broker lỗi; không mặc định có bảo đảm giao message cuối cùng.
- Gửi trước commit có thể tạo thông báo về thao tác rồi bị rollback.
- Với nghiệp vụ cần bảo đảm phát, dùng outbox lưu cùng transaction và một cơ chế relay/retry, xử lý trùng ở consumer.
- Event handler phải được test với transaction thực, không dựa vào giả định rằng annotation tự tạo exactly-once delivery.

## 13. Base class: khi nào kế thừa được, khi nào nên composition?

Annotation thường thêm metadata cho class, còn **base class** mang code, state, hook và ràng buộc mở rộng. Kế thừa class của framework trong domain có thể làm thay đổi **danh tính lập trình của entity**.

### 13.1. Những kiểu kế thừa không nên đi vào lõi cô lập chặt

~~~java
// Phụ thuộc framework trực tiếp trong domain:
class MemberCard extends
    org.springframework.data.domain.AbstractAggregateRoot<MemberCard> {
    // ...
}

// Cũng ràng buộc domain với security framework:
class MemberUser
    implements org.springframework.security.core.userdetails.UserDetails {
    // ...
}
~~~

Hai trường hợp trên khiến module domain không thể biên dịch khi loại bỏ các dependency Spring tương ứng. Nếu mục tiêu chỉ là một CRUD monolith nhỏ và nhóm **chấp nhận** coupling, có thể dùng chúng; nhưng đó không còn là **cô lập chặt** như mục tiêu bài học.

### 13.2. Thay kế thừa bằng interface phía trong và adapter

Thay vì để MemberCard kế thừa AbstractAggregateRoot chỉ để chứa event:

~~~java
// member-domain/DomainEvent.java
package member.domain;

public interface DomainEvent {}
~~~

~~~java
// member-domain/MemberCardSuspendedEvent.java
package member.domain;

import java.time.Instant;

public record MemberCardSuspendedEvent(
        String cardId, Instant occurredAt
) implements DomainEvent {}
~~~

Use case có thể nhận event hoặc một kết quả kèm events, rồi lưu chúng vào outbox qua **port do application định nghĩa**. Persistence adapter sử dụng Spring Data, @Entity và JPA transaction để ghi. Spring event publisher hoặc message broker ở adapter thực hiện dispatch. Domain không còn phụ thuộc AbstractAggregateRoot.

Record MemberCardSuspendedEvent ở mục này là **một biến thể** của event MemberCardSuspended đã minh họa ở mục 12, bổ sung marker interface DomainEvent. Trong dự án thật hãy chọn **một** kiểu sự kiện thống nhất, không phát hai event cùng nghĩa chỉ vì hai ví dụ dùng tên hơi khác nhau.

Điều này **không yêu cầu** mọi domain entity phải tự sở hữu một danh sách event. Có thể chọn mô hình trả event từ method nghiệp vụ hoặc tạo event ở use case sau khi điều kiện được xác nhận. Chọn mô hình theo lifecycle và consistency mong muốn.

### 13.3. Framework base class được phép ở adapter

~~~java
// member-adapters/web/ApiExceptionHandler.java
package member.adapters.web;

import org.springframework.web.servlet.mvc.method.annotation
    .ResponseEntityExceptionHandler;
import org.springframework.web.bind.annotation.ControllerAdvice;

@ControllerAdvice
public class ApiExceptionHandler
        extends ResponseEntityExceptionHandler {
    // Ánh xạ lỗi transport/validation thành HTTP response.
}
~~~

Ở đây kế thừa base class của Spring MVC là **đúng vai trò** vì class thuộc adapter HTTP. Tương tự, repository adapter có thể kế thừa/triển khai các interface Spring Data trong package persistence, miễn application chỉ thấy repository port riêng.

### 13.4. Kế thừa kiểu của JDK không phải là “rò framework”

Domain entity có thể dùng java.lang.Object, record, enum, java.time.Instant, java.util.Optional hoặc exception của JDK khi semantics phù hợp. Dependency Rule không yêu cầu viết lại JDK thành abstraction tự chế.

Điều cần đánh giá là **phụ thuộc hướng nào và đổi công nghệ gì khiến code phải sửa**. Tạo một wrapper cho List, String hay Instant chỉ vì lo “phụ thuộc thư viện” thường không có ích, trừ khi miền thực sự cần một value object giàu ý nghĩa.

## 14. Validation, caching, retry và observability: ranh giới không chỉ là HTTP/DB

Các annotation hạ tầng đôi khi rất tiện vì là một dòng code, nhưng tác động có thể lớn hơn vẻ bề ngoài.

| Cơ chế | Ví dụ annotation | Điều thuộc application/domain | Điều thuộc adapter/infrastructure |
| --- | --- | --- | --- |
| **Validation** | @Valid, @NotBlank | Bất biến entity/VO và quy tắc use case | Parse/schema DTO, thông điệp lỗi HTTP |
| **Caching** | @Cacheable | Mức độ nhất quán dữ liệu cần có | Cache key, TTL, eviction, provider |
| **Retry** | @Retryable | Có được lặp thao tác không, idempotency | Backoff, jitter, timeout, circuit breaker |
| **Metrics** | @Timed | Một kết quả nghiệp vụ có nghĩa gì | Instrumentation, trace, metric labels |
| **Security** | @PreAuthorize | Ai được thao tác lên tài nguyên cụ thể | Token, principal, framework guard |
| **Transaction** | @Transactional | Hậu điều kiện atomically cần đạt | Transaction manager và proxy |
| **Serialization** | @JsonProperty | Mô hình dữ liệu ứng dụng | JSON field naming và API version |

### 14.1. Cache không nên thay đổi nghĩa của kết quả

Một use case đọc dữ liệu có thể cho phép kết quả chậm vài giây; use case khác cần **read-your-writes** ngay sau khi commit. Nếu đặt @Cacheable ngay trên application method theo thói quen, cache có thể trả kết quả cũ và vi phạm hợp đồng mà core không nhìn thấy.

Hãy nêu mức nhất quán ứng dụng cần, sau đó đưa cơ chế cache vào repository decorator hoặc query adapter có thể kiểm thử. Cache key phải gồm **actor/tenant scope** khi dữ liệu riêng tư; cache dùng chung với key chỉ là cardId có thể làm lộ thông tin nếu authorization không được kiểm tra trước đó.

### 14.2. Retry cần tính đến idempotency

Một adapter HTTP có thể retry một lệnh **đọc** do timeout; nhưng retry lệnh **thanh toán/gửi tiền** có side effect không chắc chắn có thể tạo tác vụ trùng nếu không có idempotency key và quy trình đối soát.

Do đó, chỉ chuyển @Retryable ra ngoài lõi chưa đủ. Contract của port phải nói rõ **trường hợp nào được phép retry**, hậu điều kiện là gì và lỗi nào có thể xử lý theo chính sách.

### 14.3. Logging/tracing không được rò dữ liệu cá nhân

Annotation metrics/tracing ở adapter nên ghi latency, mã trạng thái và correlation ID; tránh đưa token, địa chỉ, chi tiết thanh toán hoặc các field riêng tư vào metric label có cardinality cao. Trong domain, ưu tiên dữ liệu/result có nghĩa rõ ràng thay vì dùng một global logger framework để đưa ra quyết định nghiệp vụ.

## 15. Kiểm thử lõi và kiểm chứng hướng phụ thuộc

Mục tiêu cô lập chặt không chỉ là nguyên tắc viết code. Ta có thể **tự động kiểm tra**.

### 15.1. Domain unit test không khởi động Spring

~~~java
// test/member/domain/MemberCardTest.java — JUnit 5
package member.domain;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class MemberCardTest {
    @Test
    void activeCardCanBeSuspended() {
        var active = new MemberCard(
            "CARD-1", "USER-1", CardStatus.ACTIVE
        );

        var suspended = active.suspend();

        assertEquals(CardStatus.ACTIVE, active.status());
        assertEquals(CardStatus.SUSPENDED, suspended.status());
        assertEquals(active.id(), suspended.id());
        assertEquals(active.ownerId(), suspended.ownerId());
    }

    @Test
    void closedCardCannotBeSuspended() {
        var closed = new MemberCard(
            "CARD-2", "USER-2", CardStatus.CLOSED
        );

        assertThrows(CardNotSuspendable.class, closed::suspend);
    }

    @Test
    void identityCannotBeEmpty() {
        assertThrows(
            IllegalArgumentException.class,
            () -> new MemberCard(
                "", "USER-3", CardStatus.ACTIVE
            )
        );
    }
}
~~~

Những test này dùng JUnit để chạy test nhưng **member-domain không import Spring**. Test framework là dependency của test scope; nó không biến thành dependency production của domain class. Đây là khác biệt quan trọng khi phân tích import.

### 15.2. Application test với fake repository

~~~java
// test/member/application/SuspendMemberCardTest.java
package member.application;

import member.domain.CardStatus;
import member.domain.MemberCard;
import org.junit.jupiter.api.Test;
import java.util.Optional;
import java.util.concurrent.atomic.AtomicInteger;
import static org.junit.jupiter.api.Assertions.*;

class SuspendMemberCardTest {
    @Test
    void wrongOwnerDoesNotWrite() {
        var writes = new AtomicInteger();
        MemberCardRepository fake = new MemberCardRepository() {
            public Optional<LoadedMemberCard> findById(String id) {
                return Optional.of(new LoadedMemberCard(
                    new MemberCard(
                        "CARD-1", "OWNER-1", CardStatus.ACTIVE
                    ), 7
                ));
            }

            public boolean suspendIfVersionMatches(
                    String id, long version
            ) {
                writes.incrementAndGet();
                return true;
            }
        };

        var result = new SuspendMemberCard(fake).execute(
            "CARD-1", "ATTACKER"
        );
        assertEquals(SuspendCardResult.NOT_OWNER, result);
        assertEquals(0, writes.get());
    }

    @Test
    void conflictDoesNotReportSuccess() {
        MemberCardRepository fake = new MemberCardRepository() {
            public Optional<LoadedMemberCard> findById(String id) {
                return Optional.of(new LoadedMemberCard(
                    new MemberCard(
                        "CARD-1", "OWNER-1", CardStatus.ACTIVE
                    ), 7
                ));
            }

            public boolean suspendIfVersionMatches(
                    String id, long version
            ) {
                assertEquals("CARD-1", id);
                assertEquals(7, version);
                return false;
            }
        };

        var result = new SuspendMemberCard(fake).execute(
            "CARD-1", "OWNER-1"
        );
        assertEquals(SuspendCardResult.CONCURRENT_CHANGE, result);
    }
}
~~~

Test dùng fake không thể chứng minh UPDATE thật bảo đảm concurrency. Nó xác nhận application **quyết định đúng** khi port trả kết quả được định nghĩa. Để chứng minh hạ tầng, cần test khác.

### 15.3. Architecture test bằng ArchUnit

Một quy tắc cho dự án Java chia package member.domain, member.application và member.adapters:

~~~java
// test/member/architecture/CoreDependencyTest.java
package member.architecture;

import com.tngtech.archunit.core.importer.ClassFileImporter;
import org.junit.jupiter.api.Test;

import static com.tngtech.archunit.lang.syntax
        .ArchRuleDefinition.noClasses;

class CoreDependencyTest {
    @Test
    void coreMustNotDependOnFrameworksOrAdapters() {
        var rule = noClasses()
            .that().resideInAnyPackage(
                "member.domain..",
                "member.application.."
            )
            .should().dependOnClassesThat()
            .resideInAnyPackage(
                "org.springframework..",
                "org.hibernate..",
                "jakarta.persistence..",
                "jakarta.validation..",
                "com.fasterxml.jackson..",
                "member.adapters..",
                "member.bootstrap.."
            );

        var classes = new ClassFileImporter()
            .importPackages("member");
        rule.check(classes);
    }
}
~~~

Đây là ví dụ rule cho **module core cô lập chặt**. Khi dùng Java 17/ArchUnit, cần cấu hình package import và test dependency phù hợp với cấu trúc dự án. Nếu codebase chủ động cho phép một số annotation ở core, phải điều chỉnh rule **có chủ đích** và ghi ADR; không nên chỉ tắt test khi phát hiện vi phạm.

Một tập rule bổ sung có thể:

- Cấm **domain phụ thuộc application**; application được phép phụ thuộc domain.
- Cấm application import controller/persistence DTO hoặc SDK.
- Cấm domain implements interface của framework bảo mật.
- Cấm input/output port trả kiểu ResultSet, ResponseEntity, JpaEntity hoặc ORM-specific Page.
- Kiểm tra phụ thuộc giữa **module build** chứ không chỉ giữa các package.

### 15.4. Cô lập ngay từ build/module boundary

Trong một dự án multi-module, một cấu trúc phụ thuộc mong muốn:

~~~text
member-domain
    (JDK + dependency thuần thật sự cần thiết)

member-application
    -> member-domain

member-adapters
    -> member-application, member-domain
    -> Spring MVC, Spring JDBC/JPA, Jackson, broker SDK

member-bootstrap
    -> tất cả modules cần để chạy
    -> Spring Boot runtime
~~~

Nếu member-domain vẫn có thể import Spring do toàn bộ dependency được khai báo chung ở root, **ArchUnit/import rules** vẫn hữu ích. Tốt hơn nữa, khai báo classpath core **không chứa Spring/JPA** để compiler tự trở thành người bảo vệ ranh giới.

Không nhất thiết phải thêm module chỉ để có vẻ đúng kiến trúc; trong monolith nhỏ, package rules và build test cũng có thể tạo sự bảo đảm hợp lý.

### 15.5. Integration test vẫn bắt buộc cho Spring và database

Với adapter/infrastructure, cần xác minh:

| Nhóm kiểm thử | Trường hợp cần xác minh |
| --- | --- |
| **Spring wiring** | Controller nhận đúng input boundary và repository implementation |
| **HTTP/security** | Thiếu token → 401, body/route lỗi → 400, principal ánh xạ đúng actorId |
| **Business authorization** | User A không thể tạm khóa thẻ của B dù đã đăng nhập |
| **Repository mapping** | Row ACTIVE/version 7 thành MemberCard đúng; mã trạng thái lạ bị phát hiện |
| **Concurrency** | Hai transaction dùng cùng version chỉ một được cập nhật |
| **Rollback** | Lỗi ở giữa transaction không để lại một phần cập nhật |
| **Transaction decorator** | Gọi qua Spring proxy thực sự mở/commit/rollback transaction |
| **ORM nếu sử dụng** | Hydration, lazy loading, @Version, field access đúng provider |
| **Messaging** | Lệnh trùng hoặc redelivery không gây side effect ngoài ý muốn |
| **Observability** | Không log token/PII trong error trace hoặc response |

Một test có @SpringBootTest chạy thành công **không thay thế** test domain thuần: nó có thể che việc core đang phụ thuộc Spring nếu tất cả dependency có sẵn. Ngược lại, unit test domain pass cũng không chứng minh Spring proxy hay database transaction được cấu hình đúng.

## 16. Đánh đổi: cô lập chặt không phải mục tiêu duy nhất

Một dự án có thể cố ý chọn mức cô lập **ít nghiêm ngặt hơn** nếu chi phí abstraction vượt lợi ích trong bối cảnh cụ thể. Ví dụ một ứng dụng CRUD nhỏ, một ORM cố định và ít quy tắc nghiệp vụ có thể chấp nhận @Entity ngay trên model ứng dụng.

**Nhưng khi đề bài đã là “cô lập chặt”**, annotation và base class framework không nên nằm trong domain/application. Đó là **ràng buộc kiến trúc cần bảo vệ**, không phải sở thích cá nhân có thể thay đổi âm thầm.

### Ma trận đánh đổi

| Tiêu chí | Cô lập chặt (core thuần) | Cho phép framework vào core |
| --- | --- | --- |
| Thay framework/ORM | Chủ yếu sửa adapter/bootstrap | Có thể phải sửa entity/use case |
| Build và unit test thuần | Core test chạy không cần framework | Có thể cần dependency/config đặc thù |
| Mã wiring/mapper | Thường nhiều hơn | Thường ngắn gọn hơn ban đầu |
| Transaction/lifecycle | Explicit qua adapter/decorator | Dễ tận dụng annotation/proxy, nhưng coupling hơn |
| Domain invariant | Có đường tạo và kiểm tra chủ động | Cần bảo vệ trước ORM hydration/setter/callback |
| Dùng cùng use case từ CLI/message | Thuận lợi nếu input contract thuần | Có thể lệ thuộc context/proxy nếu thiếu kỷ luật |
| Độ học ban đầu | Cần hiểu port, DI, composition root | Có thể dễ với team quen một framework |
| Mức kiểm soát import | Kiểm soát rõ bằng build/ArchUnit | Cần chấp nhận và quản lý ngoại lệ |
| Tốc độ làm CRUD nhỏ | Có thể có thêm boilerplate | Thường nhanh hơn khi chỉ một stack |
| Rủi ro bảo trì lâu dài | Mapper/wiring có thể tăng | Chi tiết framework có thể lan rộng |

Không có kết luận “Clean Architecture luôn phải có một interface cho mọi class”. Chỉ tạo **boundary cho khả năng đổi độc lập hoặc chính sách cần được bảo vệ**. Một Value Object thuần hoặc một hàm nghiệp vụ không cần interface chỉ để “cho đúng mẫu”.

### Các dấu hiệu cô lập chặt có giá trị

- Hệ thống dự kiến có nhiều kênh: web, mobile API, CLI, event consumer.
- Domain model có invariant phức tạp, nhiều use case và vòng đời dài.
- Có khả năng đổi ORM, database, broker hoặc framework.
- Nhiều nhóm bảo trì domain và hạ tầng với chu kỳ thay đổi khác nhau.
- Yêu cầu kiểm thử policy nhanh, không cần container/database.
- Có quy tắc kiến trúc/tuân thủ cần bằng chứng tự động.

### Những câu hỏi đáng ghi vào ADR

1. Module domain/application có được import bất kỳ Spring/Jakarta Persistence API không?
2. Có cần tách build artifact để core chạy ngoài server không?
3. Transaction atomicity được bảo đảm ở **phạm vi nào**?
4. Input identity được lấy từ đâu và kiểm tra quyền tài nguyên ở đâu?
5. Có cho domain event phụ thuộc event bus của framework không?
6. Khi thêm một CLI hoặc Kafka adapter, có phải sửa use case không?
7. Phần mapping/wiring tăng thêm có được giảm bằng công cụ hoặc quy ước rõ ràng không?
8. Những bài kiểm thử nào chứng minh cả **hướng phụ thuộc lẫn hành vi runtime**?

Không ghi quyết định chỉ bằng câu “framework phải là detail” rồi để mỗi lập trình viên tự hiểu khác nhau. Một ADR ngắn với các quy tắc import được CI kiểm tra thường hiệu quả hơn.

## 17. Quy trình tách một use case đang dính framework

Giả sử codebase đang có:

~~~java
// Anti-pattern: use case đồng thời là Spring service,
// JPA repository consumer và HTTP-aware handler.
@org.springframework.stereotype.Service
public class SuspendMemberCardService {
    private final SomeSpringDataRepository jpa;

    @org.springframework.transaction.annotation.Transactional
    public org.springframework.http.ResponseEntity<?> suspend(
            org.springframework.security.core.Authentication auth,
            String cardId
    ) {
        var entity = jpa.findById(cardId).orElseThrow();
        entity.setStatus("SUSPENDED");
        return org.springframework.http.ResponseEntity.ok().build();
    }
}
~~~

Ở đoạn minh họa, SomeSpringDataRepository là dependency hạ tầng. Thiết kế vừa phụ thuộc Spring Data, transaction, security, HTTP, vừa không thực thi rõ quyền sở hữu và điều kiện trạng thái. **Không chỉ sửa annotation**: phải chuyển đúng trách nhiệm.

### Lộ trình chuyển đổi tăng dần

1. **Ghi lại hành vi hiện tại:** endpoint nào gọi, điều kiện hủy/tạm khóa nào, người gọi nào có quyền, mã lỗi nào và transaction nào đang hoạt động.
2. **Tạo use case contract thuần** với input là cardId, authenticatedActorId và output là SuspendCardResult; không dùng Authentication/ResponseEntity.
3. **Tách domain policy** vào MemberCard.suspend; bảo đảm không có public setter phá bất biến.
4. **Tạo MemberCardRepository port** với dữ liệu và hậu điều kiện thực sự cần, thay vì bắt application nhận JpaRepository.
5. **Bọc repository hiện có bằng adapter** để ánh xạ ORM entity ↔ domain; bảo vệ version/status tại commit.
6. **Đưa authentication mapping vào controller/security adapter**, presenter chịu trách nhiệm HTTP status và JSON.
7. **Đăng ký use case ở @Configuration/@Bean** thay vì @Service trong core.
8. **Di chuyển @Transactional** vào adapter hoặc transaction decorator đúng phạm vi nguyên tử; test rollback, optimistic locking và self-invocation.
9. **Di chuyển @JsonProperty/@Entity/@KafkaListener/@Scheduled và base class** sang DTO, row model hoặc adapter tương ứng.
10. **Bật architecture test**, rồi xóa dần import hạ tầng còn lại trong core.
11. **Chạy integration test trước/sau** và so sánh response, trạng thái database, số query, exception translation và hiệu năng.

Không cần chuyển đổi mọi entity cùng lúc. Tách từng **use case có rủi ro hoặc tần suất thay đổi cao** giúp giảm phạm vi ảnh hưởng. Tránh đổi đồng thời framework, schema, API version và chính sách nghiệp vụ nếu không bắt buộc.

### Trường hợp entity hiện tại đã dùng @Entity

Một đường refactor thường an toàn hơn việc xóa annotation ngay lập tức:

- Giữ class annotated hiện tại làm **MemberCardJpaRow** trong package adapter.
- Tạo MemberCard domain thuần với factory/constructor bảo vệ invariant.
- Thêm mapper row → domain và mapping lệnh ghi có điều kiện.
- Chuyển use case sang repository port riêng, không đưa row JPA ra ngoài adapter.
- Kiểm tra dữ liệu cũ/null/enum và test optimistic locking trên database.
- Chỉ bỏ code cũ sau khi các đường gọi đã chuyển và test đủ.

Nếu sử dụng một ORM với nhiều relationship, phải lên kế hoạch lazy loading, cascade, orphan removal, transaction và mapping collection. Việc chỉ đổi tên @Entity thành Row rồi sao chép toàn bộ graph có thể phát sinh N+1 hoặc thay đổi semantics lưu trữ.

## 18. Anti-pattern và cách nhận diện khi code review

| Dấu hiệu | Vì sao rủi ro nếu cô lập chặt? | Thay bằng gì? |
| --- | --- | --- |
| Domain entity có @Entity/@Table/@Version | Core import persistence API, ORM lifecycle chi phối model | Persistence row riêng và mapper |
| Use case có @Service/@Component | Core cần Spring DI | @Bean trong composition root |
| Use case có @Transactional | Transaction framework/proxy đi vào chính sách | Transaction decorator ở ngoài |
| Entity extends AbstractAggregateRoot | Single inheritance bị khóa vào Spring Data | Domain event thuần + outbox/adapter |
| Domain implements UserDetails | Domain biết security framework | Principal/UserDetails adapter riêng |
| Core trả ResponseEntity/HttpStatus | Gắn với HTTP transport | Application result + presenter |
| Core dùng @JsonProperty/JsonNode | Bị khóa vào định dạng JSON/serializer | API DTO + mapper |
| Core dùng @KafkaListener/@Scheduled | Ca sử dụng phụ thuộc broker/scheduler | Listener/job gọi input boundary |
| Bean lấy trực tiếp từ ApplicationContext | Service locator giấu dependency | Constructor injection qua port |
| Controller gọi JpaRepository thay use case | Business rule phân tán vào HTTP | Controller chỉ mapping và gọi input port |
| Use case gọi EntityManager/JdbcTemplate | Lõi biết cơ chế truy vấn/transaction | Repository/gateway output port |
| Domain publish email trực tiếp | Side effect không rõ commit/retry | Output port, outbox và adapter |
| Lỗi ORM được đổi thành lỗi nghiệp vụ bất kỳ | Che sự cố hạ tầng | Phân loại lỗi tại adapter/boundary |
| “Domain thuần” nhưng lazy proxy lọt qua port | Phụ thuộc runtime vẫn còn | Map sang model thuần đã nạp đủ |
| Unit test yêu cầu @SpringBootTest chỉ để tạo entity | Core còn gắn context/framework | Tạo entity/VO thuần trực tiếp |
| Dùng một BaseUseCase của Spring cho tất cả | Inheritance lan framework sang mọi ca sử dụng | Interface nhỏ + decorator/composition |
| Bỏ hết annotation nhưng class vẫn import SDK | Vẫn vi phạm hướng phụ thuộc | Kiểm tra import graph + kiểu contract |

### Một vài nhận định cần tránh

- **“Chỉ một @Service thì không có phụ thuộc đáng kể.”** Về runtime có thể ít tác động, nhưng domain/application vẫn phải compile với API chứa annotation. Nếu tiêu chí là *zero framework dependency*, đây là vi phạm cụ thể.
- **“Không dùng Spring trong domain nghĩa là không dùng Spring Boot.”** Sai: Spring Boot có thể chạy toàn bộ adapter/bootstrap, còn core hoàn toàn thuần.
- **“Bỏ @Transactional khỏi use case là xong.”** Sai: transaction boundary/rollback vẫn phải đúng; bỏ mà không thay cơ chế có thể làm mất atomicity.
- **“Có interface là đảm bảo Clean Architecture.”** Sai nếu interface trong core trả các kiểu framework như Pageable, EntityManager, ResponseEntity hoặc dùng annotation framework.
- **“Mọi annotation đều nguy hiểm.”** Sai: annotation JDK như @Override không tạo phụ thuộc Spring. Annotation của thư viện ở **adapter** là công cụ hợp lệ.
- **“Domain không bao giờ được dùng thư viện thứ ba.”** Không phải mọi thư viện đều là framework/hạ tầng. Việc dùng một thư viện thuần cho tính toán chuyên môn có thể là quyết định được chấp nhận; cần đánh giá hướng phụ thuộc, ổn định, license, lifecycle và mức cô lập dự án yêu cầu.

## 19. Bài tập vận dụng: duyệt đặt chỗ phòng học

Một hệ thống đào tạo có tính năng **ApproveRoomBooking**. Code cũ đặt mọi logic trong một lớp Spring:

~~~java
@org.springframework.stereotype.Service
@org.springframework.transaction.annotation.Transactional
public class ApproveRoomBookingService
        extends SomeFrameworkBaseService {

    private final SomeJpaBookingRepository repository;
    private final SomeMessagePublisher publisher;

    public ApproveRoomBookingService(
            SomeJpaBookingRepository repository,
            SomeMessagePublisher publisher
    ) {
        this.repository = repository;
        this.publisher = publisher;
    }

    public String approve(String bookingId) {
        var booking = repository.findById(bookingId).orElseThrow();
        booking.setStatus("APPROVED");
        publisher.publish("ROOM_BOOKING_APPROVED");
        return "Đã duyệt";
    }
}
~~~

Giả định nghiệp vụ:

1. Chỉ người có vai trò quản lý cơ sở được duyệt.
2. Booking phải ở trạng thái **PENDING** và phòng vẫn còn khả dụng.
3. Duyệt thành công cập nhật trạng thái với kiểm soát concurrent bookings.
4. Cần phát thông báo sau khi cập nhật được commit; broker có thể không sẵn sàng.
5. Cùng một lệnh có thể được gửi lại do timeout hoặc message redelivery.

### Yêu cầu thực hành

1. Liệt kê ít nhất **sáu phụ thuộc/framework concerns** trong class cũ và chỉ ra phần nào vi phạm mục tiêu cô lập chặt.
2. Thiết kế **RoomBooking domain** có hành vi approve() bảo vệ trạng thái PENDING, cùng policy kiểm tra quyền/phòng trống phù hợp.
3. Tạo **ApproveRoomBookingInputBoundary** và **RoomBookingRepository port** không chứa @Entity, JpaRepository, ResponseEntity hay Authentication.
4. Đề xuất **Spring MVC controller**, **JPA/JDBC adapter**, **message publisher adapter**, **presenter** và **composition root**.
5. Chọn nơi đặt transaction boundary; giải thích tại sao không được gửi message “đã duyệt” trước khi DB commit rồi mặc định giao dịch broker có thể rollback chung.
6. Thiết kế outbox hoặc cơ chế bảo đảm thông báo sau commit; nêu cách xử lý retry và idempotency key.
7. Viết unit tests không cần Spring cho domain/use case; integration tests cho concurrency, transaction, mapping, Spring proxy và message redelivery.
8. Viết một architecture rule ngăn domain/application import Spring, JPA, Hibernate, Jackson và adapter.
9. Nêu đánh đổi nếu dự án chọn cho domain RoomBooking kế thừa AbstractAggregateRoot thay vì giữ event thuần.

### Hướng giải tham khảo

**Domain** giữ identity, trạng thái, bất biến duyệt và điều kiện phòng trống theo policy được xác định. **Use case** nhận actor đã xác thực từ input boundary, kiểm tra quyền và điều phối repository/availability port, kết luận trạng thái nghiệp vụ. **Persistence adapter** dùng JPA/JDBC để bảo đảm một booking được duyệt đúng điều kiện trạng thái và version; nếu nhiều booking cùng tranh phòng, cần thiết kế constraint/locking hoặc phép giữ chỗ nguyên tử phù hợp, không chỉ đọc “phòng còn trống” rồi ghi ở hai transaction độc lập.

**Controller** chuyển transport và principal thành input; **presenter** đổi kết quả thành JSON/status; **composition root** inject implementation. Framework annotation chỉ nằm ở những lớp ngoài này. **Transaction decorator** bọc một đơn vị công việc cần commit chung, còn **outbox** lưu một thông báo cần phát trong transaction của DB và worker ngoài lõi sẽ gửi đến broker; consumer phải chịu được bản tin trùng.

Nếu chọn AbstractAggregateRoot trong domain, dự án phải chấp nhận rằng domain module phụ thuộc Spring Data và có thể không build độc lập khi không có framework. Nếu yêu cầu là cô lập chặt, chọn domain event thuần thay vì dùng base class framework.

## 20. Checklist cuối bài

Trước khi gọi một thiết kế là **cô lập chặt**, hãy kiểm tra:

1. Domain entity và VO **không import** Spring, JPA, Hibernate, Jackson, broker SDK hoặc base class của framework.
2. Application use case chỉ biết **domain + interface/DTO do phía trong sở hữu**.
3. Không có @Service/@Transactional/@PreAuthorize/@Cacheable trong core production.
4. @RestController/@RequestMapping/@KafkaListener/@Scheduled thuộc inbound adapters.
5. @Entity/@Table/@Version/ORM mapping và JDBC driver thuộc persistence adapters.
6. DTO transport giữ @JsonProperty/@Valid và framework-specific shape ở vòng ngoài.
7. Composition root tạo use case qua constructor/bean registration; không service locator trong core.
8. Transaction/rollback và optimistic concurrency được kiểm thử với DB và proxy thật.
9. Authorization tài nguyên vẫn được use case/policy bảo vệ dù HTTP route có guard.
10. Read model/aggregate trả qua port không chứa lazy proxy hoặc ORM session cần thiết cho domain behavior.
11. Domain event, idempotency và outbox có bảo đảm tương ứng yêu cầu khi phát thông báo.
12. Unit test domain/application chạy nhanh **không khởi động framework**; integration test xác minh adapter.
13. Architecture test hoặc build graph thực thi **Dependency Rule** tự động trong CI.
14. Nếu có ngoại lệ pragmatism, ADR nêu phạm vi, rủi ro và điều kiện xem xét lại.

## Ghi nhớ

**Khi mục tiêu là cô lập chặt, annotation và base class của framework phải nằm ngoài domain/application core.** Core sở hữu chính sách, hành vi, input boundary, output port và các kiểu dữ liệu có ý nghĩa nghiệp vụ; adapter sử dụng Spring MVC, JPA/JDBC, security, serialization, transaction, messaging và các tiện ích hạ tầng để thực thi hợp đồng đó. Composition root nối implementation mà không làm core phụ thuộc container.

Tách annotation chỉ là bước đầu. Cần giữ **kiểu contract thuần, vòng đời ORM không rò rỉ, transaction/commit đúng phạm vi, security có nguồn tin cậy và test chặn phụ thuộc ngược**. Khi các điều kiện này được bảo vệ theo **Dependency Rule**, hệ thống có thể thay framework, giao diện hoặc hạ tầng mà vẫn giữ chính sách nghiệp vụ ổn định.
