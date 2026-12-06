# Giới hạn auditing với bulk DML và cập nhật ngoài JPA

Một tác vụ hết hạn vé xử lý hàng chục nghìn dòng bằng một câu `UPDATE`. Trạng thái vé đã đổi nhưng `last_modified_at` và `last_modified_by` vẫn giữ giá trị cũ. Thêm `@LastModifiedDate`, gọi phương thức từ một service có `@Transactional` hoặc chuyển câu SQL thành JPQL không tự giải quyết vấn đề này.

Nguyên nhân nằm ở đường ghi dữ liệu. Spring Data JPA auditing gắn với vòng đời entity thông qua `AuditingEntityListener`. Bulk DML cập nhật theo tập hợp ở database, không thực hiện một lần cập nhật entity có callback cho mỗi dòng. Các lệnh JDBC, script SQL hoặc ứng dụng khác cũng không đi qua listener của ứng dụng JPA này. [Spring Data JPA: AuditingEntityListener](https://docs.spring.io/spring-data/data-jpa/docs/3.5.0/api/org/springframework/data/jpa/domain/support/AuditingEntityListener.html)

Bài học tập trung vào ranh giới đó: auditing tự động bao phủ đường ghi nào, cách giữ metadata đúng khi cần bulk DML và cách thiết kế khi nhiều bên cùng ghi vào một database. Ví dụ dùng Spring Data JPA 3.5, Hibernate ORM 6.6, Java 17 trở lên và `jakarta.persistence`. Các đoạn native SQL và cơ chế trigger cần điều chỉnh theo hệ quản trị thực tế.

## 1. Auditing thông thường hoạt động ở đâu?

Spring Data cung cấp `@CreatedDate`, `@LastModifiedDate`, `@CreatedBy` và `@LastModifiedBy` để ghi metadata tạo và sửa entity. Cần bật hạ tầng auditing, đăng ký entity listener và cung cấp `AuditorAware<T>` khi theo dõi người thực hiện. [Spring Data JPA 3.5: Auditing](https://docs.spring.io/spring-data/jpa/reference/3.5/auditing.html)

Luồng cập nhật entity được quản lý có thể hình dung như sau:

```text
Service mở giao dịch
        |
        v
Tải entity vào persistence context
        |
        v
Thay đổi trạng thái entity
        |
        v
JPA provider xử lý cập nhật và callback vòng đời
        |
        v
AuditingEntityListener điền metadata
        |
        v
SQL ghi trạng thái và metadata xuống database
```

Thời điểm callback liên quan đến quá trình provider đồng bộ entity, không nhất thiết trùng chính xác với thời điểm gọi `save()`. Một lần gọi `save()` cũng không phải hợp đồng rằng luôn có SQL `UPDATE`, chẳng hạn khi không có thay đổi cần ghi theo cơ chế provider đang dùng.

Ngược lại, bulk JPQL đi theo đường khác:

```text
Service mở giao dịch
        |
        v
Thực thi UPDATE ... WHERE ... theo tập hợp
        |
        v
Database cập nhật các dòng phù hợp
```

Không có bước tải từng entity rồi chạy listener trên từng đối tượng. Có thể có một lần flush các entity đã thay đổi trước câu DML, nhưng đó là hoạt động khác với việc audit toàn bộ các dòng mà bulk DML sẽ tác động.

Câu hỏi cần đặt ra không phải chỉ là “có dùng repository không?”, mà là “phương thức này dùng đường ghi entity hay đường ghi trực tiếp?”. Một phương thức nằm trong `JpaRepository` vẫn có thể thực thi bulk DML.

## 2. Bảng phạm vi bao phủ

| Đường ghi | Listener auditing trên từng entity | Trách nhiệm cần xem xét |
| --- | --- | --- |
| Persist entity đã cấu hình auditing | Có ở đường vòng đời tương ứng | Hạ tầng, auditor và nguồn thời gian hợp lệ |
| Thay đổi entity managed rồi flush | Có ở đường cập nhật entity tương ứng | Thay đổi thực sự được đồng bộ và giao dịch thành công |
| JPQL bulk `UPDATE` hoặc `DELETE` | Không chạy cho từng dòng do câu bulk | Audit tường minh hoặc cơ chế khác |
| `CriteriaUpdate` hoặc `CriteriaDelete` | Cũng là thao tác bulk | Không suy từ việc dùng Criteria rằng có callback từng entity |
| Native SQL DML qua EntityManager | Không tự tạo callback cho từng dòng SQL | Các cột audit, context trong bộ nhớ và version |
| JDBC hoặc công cụ nhập dữ liệu | Không đi qua listener JPA | Hợp đồng ghi audit của đường ghi đó |
| Script vận hành, migration dữ liệu, ứng dụng khác | Không đi qua listener của ứng dụng này | Quy tắc chung ở database hoặc quy trình ghi thống nhất |

Với cập nhật trực tiếp, kết quả metadata không nhất thiết luôn giữ nguyên. Câu SQL có thể chủ động gán các cột audit; database có thể có trigger; các entity bẩn trước đó có thể đã được flush. Kết luận chính xác là auditing listener không tự bao phủ các dòng của bulk DML, không phải mọi bulk DML đều chắc chắn để cột thời gian bất động.

## 3. Thiết lập ví dụ tối thiểu

Ví dụ quản lý vé có trạng thái `OPEN` và `EXPIRED`. Mọi public type dưới đây thuộc package `com.example.ticket`, mỗi type đặt trong file Java tương ứng của ứng dụng thực hành.

### 3.1. Bật auditing với nguồn thời gian rõ ràng

```java
package com.example.ticket;

import java.time.Clock;
import java.time.Instant;
import java.util.Optional;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.auditing.DateTimeProvider;
import org.springframework.data.domain.AuditorAware;
import org.springframework.data.jpa.repository.config.EnableJpaAuditing;

@Configuration
@EnableJpaAuditing(
    auditorAwareRef = "ticketAuditor",
    dateTimeProviderRef = "ticketAuditTime"
)
public class TicketAuditConfiguration {

    @Bean
    Clock ticketClock() {
        return Clock.systemUTC();
    }

    @Bean
    DateTimeProvider ticketAuditTime(Clock ticketClock) {
        return () -> Optional.of(Instant.now(ticketClock));
    }

    @Bean
    AuditorAware<String> ticketAuditor() {
        // Danh tính cố định chỉ dành cho ví dụ thực hành.
        return () -> Optional.of("training:ticket-service");
    }
}
```

Ví dụ cố ý dùng danh tính cố định để tách vấn đề bulk DML khỏi cách tích hợp xác thực. Trong ứng dụng thật, danh tính người dùng hoặc tác vụ hệ thống phải đến từ nguồn đáng tin cậy. Không lấy trực tiếp trường `modifiedBy` do client gửi và coi đó là danh tính đã xác minh.

Cần bảo đảm các thành phần auditing và dependency được cấu hình theo tài liệu của phiên bản đang dùng; Spring Data JPA nêu yêu cầu liên quan đến `spring-aspects`. Ở đây listener được đăng ký trên entity bằng `@EntityListeners`, không cần đăng ký lặp lại cho cùng ví dụ bằng một cách khác. [Spring Data JPA: cấu hình auditing](https://docs.spring.io/spring-data/jpa/reference/3.5/auditing.html)

### 3.2. Entity có metadata và version

```java
package com.example.ticket;

public enum TicketStatus {
    OPEN,
    EXPIRED
}
```

```java
package com.example.ticket;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EntityListeners;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;
import java.time.Instant;
import org.springframework.data.annotation.CreatedBy;
import org.springframework.data.annotation.CreatedDate;
import org.springframework.data.annotation.LastModifiedBy;
import org.springframework.data.annotation.LastModifiedDate;
import org.springframework.data.jpa.domain.support.AuditingEntityListener;

@Entity
@Table(name = "support_ticket")
@EntityListeners(AuditingEntityListener.class)
public class Ticket {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private TicketStatus status;

    @Column(name = "expires_at", nullable = false)
    private Instant expiresAt;

    @CreatedDate
    @Column(name = "created_at", nullable = false, updatable = false)
    private Instant createdAt;

    @CreatedBy
    @Column(name = "created_by", nullable = false, updatable = false)
    private String createdBy;

    @LastModifiedDate
    @Column(name = "last_modified_at", nullable = false)
    private Instant lastModifiedAt;

    @LastModifiedBy
    @Column(name = "last_modified_by", nullable = false)
    private String lastModifiedBy;

    @Version
    private long version;

    protected Ticket() {
    }

    public Ticket(Instant expiresAt) {
        this.status = TicketStatus.OPEN;
        this.expiresAt = expiresAt;
    }

    public void expire() {
        if (status != TicketStatus.OPEN) {
            throw new IllegalStateException("Chỉ vé OPEN mới được hết hạn");
        }
        status = TicketStatus.EXPIRED;
    }

    public Long getId() { return id; }
    public TicketStatus getStatus() { return status; }
    public Instant getExpiresAt() { return expiresAt; }
    public Instant getCreatedAt() { return createdAt; }
    public String getCreatedBy() { return createdBy; }
    public Instant getLastModifiedAt() { return lastModifiedAt; }
    public String getLastModifiedBy() { return lastModifiedBy; }
    public long getVersion() { return version; }
}
```

Ví dụ giữ hành vi mặc định của auditing khi tạo mới: metadata sửa đổi cũng được điền khi tạo theo cấu hình mặc định. Nếu ứng dụng thay đổi chính sách đó, phải điều chỉnh ràng buộc null và kỳ vọng kiểm thử tương ứng. Điều cần so sánh ở các phần sau là metadata trước và sau một cập nhật thực sự, không giả định giá trị lúc tạo luôn rỗng.

`updatable = false` trên cột tạo giúp hạn chế việc JPA sinh cập nhật thông thường cho cột đó. Nó không phải quyền database: SQL bên ngoài vẫn cần tuân thủ chính sách giữ nguyên metadata tạo.

## 4. So sánh bulk không ghi audit và bulk ghi audit tường minh

### 4.1. Repository minh họa hai hợp đồng khác nhau

```java
package com.example.ticket;

import java.time.Instant;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface TicketRepository extends JpaRepository<Ticket, Long> {

    @Modifying(flushAutomatically = true, clearAutomatically = true)
    @Query("""
            update Ticket t
            set t.status = :newStatus
            where t.status = :oldStatus
              and t.expiresAt < :cutoff
            """)
    int changeStatusWithoutAudit(
        @Param("oldStatus") TicketStatus oldStatus,
        @Param("newStatus") TicketStatus newStatus,
        @Param("cutoff") Instant cutoff);

    @Modifying(flushAutomatically = true, clearAutomatically = true)
    @Query("""
            update Ticket t
            set t.status = :newStatus,
                t.lastModifiedAt = :changedAt,
                t.lastModifiedBy = :actor,
                t.version = t.version + 1
            where t.status = :oldStatus
              and t.expiresAt < :cutoff
            """)
    int changeStatusWithAudit(
        @Param("oldStatus") TicketStatus oldStatus,
        @Param("newStatus") TicketStatus newStatus,
        @Param("cutoff") Instant cutoff,
        @Param("changedAt") Instant changedAt,
        @Param("actor") String actor);
}
```

Phương thức đầu cố ý không gán audit để tái hiện giới hạn, không phải mẫu dùng cho một hệ thống yêu cầu mọi cập nhật phải có metadata đúng. Phương thức sau tự gán audit trong cùng câu lệnh thay đổi trạng thái. Nó không “bật lại listener”; nó thực hiện một hợp đồng ghi khác, được viết tường minh trong JPQL.

Hai cột tạo không xuất hiện trong phần `SET`, vì tác vụ hết hạn không tạo mới vé. Tất cả dòng được tác động trong một lần gọi nhận cùng `changedAt` và `actor`. Điều này diễn đạt “cùng một đợt xử lý”, không khẳng định mỗi dòng được database ghi ở đúng cùng một thời điểm vật lý.

`@Modifying` giúp Spring Data thực thi query như một thao tác sửa dữ liệu. Nó không tự cung cấp giao dịch và không tự thêm các cột audit vào câu query. Ví dụ đặt ranh giới ghi ở service bên dưới.

### 4.2. Service cung cấp thời gian và danh tính đáng tin cậy

```java
package com.example.ticket;

import java.time.Clock;
import java.time.Instant;
import org.springframework.data.domain.AuditorAware;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
@Transactional
public class TicketCommandService {

    private final TicketRepository repository;
    private final Clock clock;
    private final AuditorAware<String> auditorAware;

    public TicketCommandService(TicketRepository repository,
                                Clock clock,
                                AuditorAware<String> auditorAware) {
        this.repository = repository;
        this.clock = clock;
        this.auditorAware = auditorAware;
    }

    public void expireOne(long id) {
        Ticket ticket = repository.findById(id).orElseThrow();
        ticket.expire();
    }

    public int demonstrateMissingAudit(Instant cutoff) {
        return repository.changeStatusWithoutAudit(
            TicketStatus.OPEN, TicketStatus.EXPIRED, cutoff);
    }

    public int expireMany(Instant cutoff) {
        String actor = auditorAware.getCurrentAuditor()
            .filter(value -> !value.isBlank())
            .orElseThrow(() -> new IllegalStateException(
                "Thiếu danh tính của tác vụ hết hạn"));

        Instant changedAt = clock.instant();

        return repository.changeStatusWithAudit(
            TicketStatus.OPEN,
            TicketStatus.EXPIRED,
            cutoff,
            changedAt,
            actor);
    }
}
```

`expireOne()` sử dụng đường managed entity nên auditing listener có cơ hội chạy khi cập nhật được đồng bộ. `demonstrateMissingAudit()` là đường thực nghiệm để thấy metadata không được tự bổ sung. `expireMany()` là đường bulk có chính sách audit rõ ràng. Các phương thức được gọi qua Spring proxy từ bên ngoài và dùng transaction cho phép ghi.

`Clock` dùng chung với `DateTimeProvider` giúp các đường ghi dùng một nguồn thời gian ứng dụng thống nhất. Trong test có thể thay bằng clock điều khiển được. Danh tính được lấy từ cùng cơ chế đáng tin cậy với đường cập nhật entity, thay vì nhận một tên tùy ý từ request.

Trong hệ thống có nhiều bean `AuditorAware` hoặc `Clock`, cần chọn rõ bean bằng qualifier tương ứng. Tác vụ nền cũng phải có danh tính hệ thống cụ thể; việc không có người dùng HTTP không phải lý do ghi tên người dùng cuối gần nhất hoặc bỏ trống metadata bắt buộc.

Số dòng trả về giúp quan sát tác vụ, nhưng không tự xác nhận toàn bộ yêu cầu nghiệp vụ. `0` có thể là không có vé phù hợp hoặc các vé đã được xử lý trước đó. Một lần chạy lại với điều kiện `status = OPEN` sẽ không cập nhật lại các vé đã hết hạn, nhờ đó không làm mới thời gian audit của chúng chỉ vì job được chạy lại.

## 5. flushAutomatically và clearAutomatically giải quyết việc khác

Theo API Spring Data JPA, `flushAutomatically` yêu cầu flush persistence context trước query; `clearAutomatically` yêu cầu clear sau khi thực thi. Giá trị mặc định của cả hai là `false`. Chúng không bổ sung callback cho từng dòng của query. [Spring Data JPA: Modifying](https://docs.spring.io/spring-data/jpa/reference/3.5/api/java/org/springframework/data/jpa/repository/Modifying.html)

### 5.1. Flush có thể làm xuất hiện audit nhưng chưa phải audit của bulk

Giả sử trước khi gọi bulk, service đã thay đổi một entity managed. Flush có thể đồng bộ entity đó và chạy auditing cho nó. Sau đó, bulk cập nhật thêm mười nghìn dòng khác. Thấy một lần gọi `AuditorAware` hoặc một entity có thời gian mới không chứng minh mười nghìn dòng kia cũng được listener xử lý.

Cần tách hai sự kiện:

```text
Flush các thay đổi entity đang chờ
    -> Có callback trên đường cập nhật entity tương ứng

Thực thi bulk UPDATE
    -> Không có callback cho từng dòng bị bulk tác động
```

Trong một thử nghiệm tái hiện lỗi, nên bắt đầu bằng context không có thay đổi entity chờ flush. Khi đó, phép thử không trộn hiệu ứng của hai đường ghi.

### 5.2. Clear tránh đọc lại trạng thái cũ trong context

Jakarta Persistence quy định persistence context không được tự đồng bộ với kết quả bulk update hoặc delete. Vì vậy, database có thể đã đổi trạng thái trong khi một `Ticket` đã tải vẫn giữ `OPEN` trong bộ nhớ. [Jakarta Persistence 3.1: Bulk Update and Delete](https://jakarta.ee/specifications/persistence/3.1/jakarta-persistence-spec-3.1#bulk-update-and-delete-operations)

Sau clear, entity cũ trở thành detached. Field trong Java object đó không tự đổi thành dữ liệu mới. Cần tải lại hoặc dùng một context mới để quan sát database:

```java
Ticket oldReference = entityManager.find(Ticket.class, id);
// Repository chạy bulk với clearAutomatically = true.
repository.changeStatusWithAudit(
    TicketStatus.OPEN, TicketStatus.EXPIRED,
    cutoff, changedAt, actor);

boolean stillManaged = entityManager.contains(oldReference); // false
Ticket reloaded = entityManager.find(Ticket.class, id);
```

Đoạn mã giả định `id` thuộc tập vé thỏa điều kiện bulk. `oldReference` vẫn là một object cũ; `reloaded` dùng để quan sát trạng thái mới. `clearAutomatically` clear toàn bộ persistence context liên quan, không chỉ các vé được query tác động.

Nếu clear khi còn thay đổi chưa flush, các thay đổi đó có thể bị mất khỏi cơ chế đồng bộ. Hai cờ được bật trong ví dụ để thể hiện thứ tự flush trước, clear sau, nhưng vẫn cần xem xét tác động đến toàn bộ công việc trong transaction. Một ranh giới bulk riêng, không trộn nhiều entity đang sửa, thường dễ hiểu và kiểm thử hơn.

Clear cũng không đồng bộ mọi cache ứng dụng, DTO đã trả về, session của request khác hoặc dữ liệu mà hệ thống khác đang giữ. Nếu những bản sao đó quan trọng, phải có chính sách cập nhật hoặc vô hiệu hóa riêng.

## 6. Auditing và optimistic locking phải được thiết kế cùng nhau

Bulk DML không tự thực hiện kiểm tra optimistic locking như cập nhật entity managed. Jakarta Persistence yêu cầu ứng dụng chủ động xử lý version khi muốn duy trì hành vi tương ứng cho bulk. [Jakarta Persistence: thao tác bulk](https://jakarta.ee/specifications/persistence/3.2/jakarta-persistence-spec-3.2.html#bulk-update-and-delete-operations)

Ví dụ bulk có audit tăng `version` để một entity cũ đang được giữ ở nơi khác không thể ghi đè một cách bình thường mà vẫn khớp version cũ. Tuy nhiên, tăng version không đồng nghĩa query bulk đã kiểm tra một expected version cho từng dòng trước khi thay đổi.

Cần phân biệt:

| Thiết kế | Đảm bảo được biểu đạt |
| --- | --- |
| `set version = version + 1` | Tăng revision của các dòng đã cập nhật |
| `where id = :id and version = :expectedVersion` | Chỉ sửa dòng vẫn ở revision mà caller kỳ vọng |
| Cả kiểm tra điều kiện và tăng version | Một cách xây dựng cập nhật có điều kiện rõ ràng |

Với tác vụ hết hạn hàng loạt, điều kiện trạng thái và thời điểm có thể là hợp đồng phù hợp. Với lệnh sửa một vé dựa trên dữ liệu người dùng đã đọc, cần cân nhắc expected version và xử lý trường hợp số dòng cập nhật bằng `0`.

Nếu một script ngoài JPA thay đổi dữ liệu nhưng không tăng version theo quy ước chung, một entity cũ trong ứng dụng có thể không nhận ra revision đã đổi. Metadata audit đúng không tự giải quyết mất cập nhật; version đúng cũng không tự tạo danh tính audit. Đây là hai trách nhiệm bổ sung cho nhau.

## 7. Cập nhật ngoài JPA cần một hợp đồng ghi chung

### 7.1. Native SQL qua JPA vẫn là SQL trực tiếp

Một câu `UPDATE` viết bằng native query không tự trở thành cập nhật entity chỉ vì được thực thi từ EntityManager hoặc repository. Các cột cần thay đổi phải được thể hiện trong SQL hoặc được cơ chế database đảm nhận.

Một câu lệnh có ý định tương đương với bulk có audit có thể là:

```sql
UPDATE support_ticket
SET status = 'EXPIRED',
    last_modified_at = :changedAt,
    last_modified_by = :actor,
    version = version + 1
WHERE status = 'OPEN'
  AND expires_at < :cutoff;
```

Các tên `:changedAt`, `:actor`, `:cutoff` minh họa tham số do công cụ truy cập dữ liệu bind, không phải cú pháp nhập nguyên xi cho mọi SQL console. Cần kiểm tra cách bind `Instant`, kiểu cột thời gian và precision của database đang dùng.

Nếu SQL không gán metadata và database không có cơ chế bổ sung, listener JPA không chạy thay cho nó. Việc EntityManager có thể flush trước native query cũng không tạo callback cho từng dòng SQL tác động.

### 7.2. Cùng transaction không đồng nghĩa cùng callback

Một service có thể dùng `JdbcTemplate` cùng datasource và transaction được tích hợp phù hợp với JPA. Tính nguyên tử của giao dịch có thể được phối hợp, nhưng JDBC vẫn không biến từng dòng cập nhật thành một sự kiện vòng đời entity.

Cần kiểm tra riêng hai yêu cầu:

- Các thay đổi JPA và JDBC có cùng tham gia transaction mong muốn không?
- Mỗi đường ghi có thực hiện đúng chính sách audit không?

Chứng minh rollback chung hoạt động không chứng minh metadata được điền. Ngược lại, hai câu SQL đều gán audit đúng nhưng nằm ở hai transaction độc lập cũng chưa đáp ứng yêu cầu cùng thành công hoặc cùng thất bại.

### 7.3. Script và ứng dụng khác không biết ngữ cảnh Spring của bạn

Một script bảo trì, tiến trình nhập dữ liệu hoặc ứng dụng khác có thể truy cập cùng bảng. Chúng không có `AuditorAware` và `DateTimeProvider` của ứng dụng hiện tại. Nếu bảng cần audit nhất quán, hợp đồng ghi phải nêu rõ:

| Thành phần | Câu hỏi phải thống nhất |
| --- | --- |
| Danh tính | Dùng user ID, service ID hay job ID nào; nguồn nào được tin cậy? |
| Thời gian | Ứng dụng hay database quyết định; timezone và precision là gì? |
| Metadata tạo | Cột nào phải giữ nguyên khi sửa bản ghi cũ? |
| Metadata sửa | Một thay đổi nghiệp vụ phải cập nhật các cột nào? |
| Version | Đường ghi trực tiếp phải tăng hoặc kiểm tra revision thế nào? |
| Ranh giới | Audit và thay đổi nghiệp vụ có cùng transaction không? |
| Phạm vi dữ liệu | Điều kiện tenant, trạng thái và quyền được kiểm tra ở đâu? |

Với migration dữ liệu lịch sử, “thời điểm sự kiện gốc” và “thời điểm nhập lại dữ liệu” có thể là hai khái niệm khác nhau. Không gán bừa `now()` vào mọi metadata rồi coi đó là lịch sử gốc. Có thể cần trường riêng cho thời gian nhập hoặc thông tin nguồn dữ liệu.

## 8. Chọn cơ chế theo phạm vi cần bao phủ

### 8.1. Cập nhật qua entity khi cần hành vi trên từng đối tượng

Nếu số lượng phù hợp và mỗi entity cần kiểm tra quy tắc, callback hoặc cascade, tải rồi sửa entity có thể là lựa chọn rõ ràng. Auditing hiện có tiếp tục hoạt động trên đường vòng đời tương ứng.

Với dữ liệu lớn, phải xử lý theo lô hợp lý và quản lý kích thước persistence context. Không tải toàn bộ bảng vào một danh sách chỉ để giữ callback. Chuyển từ bulk sang vòng lặp entity là thay đổi về chi phí, số SQL và thời gian giữ transaction; cần đánh giá theo tải thực tế.

### 8.2. Gán audit tường minh trong mọi đường bulk do ứng dụng kiểm soát

Đây là lựa chọn phù hợp khi ứng dụng kiểm soát các đường ghi và cần tốc độ của cập nhật theo tập hợp. Thời gian và actor được bind cùng điều kiện nghiệp vụ; metadata và trạng thái cùng thay đổi trong một câu lệnh.

Điểm yếu là người viết query có thể quên một cột hoặc bỏ qua quy ước version. Giảm rủi ro bằng cách gom thao tác vào service/repository có mục đích rõ ràng và có kiểm thử hợp đồng cho từng đường bulk quan trọng. Không tạo một phương thức “chạy SQL bất kỳ” rồi giả định mọi caller nhớ đủ quy tắc audit.

### 8.3. Cơ chế database khi có nhiều nguồn ghi

Trigger hoặc routine được kiểm soát ở database có thể giúp áp dụng quy tắc tại nơi các đường ghi hội tụ. Tuy nhiên, trigger là một thiết kế riêng, không phải tính năng tự sinh từ annotation Spring Data.

Cần quyết định ai là chủ sở hữu các cột audit. Nếu listener ứng dụng và trigger đều gán `last_modified_at`, giá trị thắng cuối cùng phải được định nghĩa. Nếu database sinh giá trị, entity trong bộ nhớ có thể chưa biết giá trị đó; cần refresh hoặc cấu hình đọc lại giá trị sinh theo provider phù hợp.

Database thường biết tài khoản kết nối, nhưng nhiều người dùng ứng dụng có thể dùng chung một tài khoản pool. Muốn ghi user ID nghiệp vụ, cần một cách truyền context đáng tin cậy và có vòng đời rõ ràng. Nếu dùng trạng thái session, phải tránh để danh tính của request trước tồn tại trên connection được tái sử dụng. Thiết kế cụ thể phụ thuộc database, driver và pool.

Một giá trị mặc định của cột khi `INSERT` không tự trở thành quy tắc cập nhật mỗi lần `UPDATE`. Cần phân biệt default, trigger, cột sinh và các khả năng riêng của hệ quản trị.

### 8.4. Không chia quyền sở hữu metadata một cách mơ hồ

| Phương án | Phạm vi phù hợp | Điều phải kiểm chứng |
| --- | --- | --- |
| Auditing listener | Các đường persist/update entity của ứng dụng | Callback, auditor và nguồn thời gian |
| Bulk có audit tường minh | Các bulk query do ứng dụng kiểm soát | Phần SET, điều kiện, version và transaction |
| Trigger/routine database | Nhiều nguồn ghi cần quy tắc chung | Phạm vi kích hoạt, context actor và đọc lại giá trị |
| Lịch sử hoặc sự kiện riêng | Cần giữ nhiều lần thay đổi, lý do và trước/sau | Tính nguyên tử, danh tính, độ đầy đủ của các đường ghi |

Có thể kết hợp các cơ chế, nhưng cần tài liệu hóa trách nhiệm. Một cột do database quyết định không nên đồng thời được coi là thời gian tuyệt đối của một clock ứng dụng khác mà không có quy tắc hòa giải.

## 9. Xóa hàng loạt và giới hạn của metadata trên dòng hiện tại

Một query `DELETE FROM Ticket ...` là bulk delete. `deleteAllInBatch` cũng không mang cùng semantics callback và cascade như xóa từng entity. API Spring Data JPA cảnh báo về việc không phát sự kiện vòng đời JPA và khả năng context không đồng bộ. [Spring Data JPA: JpaRepository](https://docs.spring.io/spring-data/jpa/docs/3.5.x/api/org/springframework/data/jpa/repository/JpaRepository.html)

Derived delete có cách thực hiện khác. Ví dụ `deleteByStatus(...)` có thể truy vấn các entity rồi xóa từng đối tượng để provider gọi `@PreRemove`; nó không tương đương về hành vi với một query bulk được viết tay. Khi nhiều dòng, cách này có hệ quả về bộ nhớ và hiệu năng. [Spring Data JPA: Derived Delete Queries](https://docs.spring.io/spring-data/jpa/reference/3.5/jpa/query-methods.html#jpa.modifying-queries.derived-delete)

Dù có callback xóa, bốn trường auditing trên entity không tự tạo lịch sử xóa. Dòng bị xóa không còn nơi để giữ `last_modified_by`. `AuditingEntityListener` theo dõi tạo và cập nhật không phải một hệ thống lưu mọi sự kiện xóa.

Nếu cần biết ai xóa vé nào và vì sao, phải có cơ chế lưu riêng phù hợp: sự kiện nghiệp vụ, bảng lịch sử hoặc cơ chế database được thiết kế cho mục đích đó. Một log “đã xóa 5.000 dòng” có ích cho vận hành nhưng không tự cung cấp danh sách từng dòng và trạng thái trước khi xóa.

Soft delete bằng bulk update cũng vẫn cần gán các cột audit và xử lý version theo quy ước. Đổi tên thao tác từ `DELETE` thành `UPDATE deleted = true` không khiến listener tự bao phủ câu bulk.

## 10. Auditing cơ bản không phải toàn bộ lịch sử thay đổi

`last_modified_at` và `last_modified_by` chỉ giữ metadata của trạng thái hiện tại. Khi một vé được sửa ba lần, hai cột đó không giữ lại cả ba lần, không tự lưu giá trị trước/sau và không biết lý do nghiệp vụ của từng lần sửa.

Tương tự, một sự kiện callback xảy ra trong bộ nhớ chưa chứng minh giao dịch đã commit. Nếu transaction rollback, không được coi một thông báo bên ngoài đã gửi trước đó là bằng chứng chắc chắn rằng dữ liệu đã thay đổi. Khi cần phát sự kiện bền vững cùng thay đổi dữ liệu, phải thiết kế tính nguyên tử tương ứng, chẳng hạn một bản ghi sự kiện trong cùng transaction và quy trình chuyển tiếp phù hợp.

Với bulk, cần nói rõ lịch sử ở mức nào: một sự kiện cho cả job, hay một sự kiện cho từng vé. Hai yêu cầu có chi phí và mô hình dữ liệu khác nhau. Nếu chọn tập dòng để ghi lịch sử bằng một query rồi cập nhật bằng query khác, phải xét cạnh tranh để bảo đảm hai tập thực sự khớp nhau; cùng một điều kiện WHERE viết hai lần chưa tự bảo đảm điều đó.

## 11. Thực hành kiểm thử đúng giới hạn

Các ca sau dùng database thử nghiệm và được thiết kế để phân biệt đường ghi. Nếu mục tiêu là kiểm tra native SQL, trigger hoặc routine, dùng hệ quản trị đại diện cho triển khai thay vì chỉ dựa vào database nhúng.

### 11.1. Điều khiển thời gian và danh tính

Chuẩn bị fixture ở thời điểm `T0` với auditor `user:creator`. Sau khi fixture đã được ghi, chuyển clock kiểm thử sang `T1` và auditor sang `job:ticket-expirer`. Không dùng `Thread.sleep()` chỉ để kỳ vọng timestamp khác nhau; dùng bean thời gian điều khiển được hoặc giá trị bind rõ ràng.

Với query bulk có audit, so sánh thời gian sau khi tính đến precision của cột database. Không giả định mọi database giữ nguyên toàn bộ độ chính xác nano giây của `Instant`.

### 11.2. Ma trận tối thiểu

| Ca thử | Thay đổi kỳ vọng | Metadata kỳ vọng |
| --- | --- | --- |
| Persist vé mới | Có dòng OPEN | Metadata tạo đúng theo auditor và clock fixture |
| Gọi `expireOne()` | Trạng thái EXPIRED | Metadata sửa theo listener; metadata tạo giữ nguyên |
| Bulk không gán audit | Các dòng đúng điều kiện đổi trạng thái | Trong cấu hình không trigger, không pending mutation, metadata sửa không tự được điền lại |
| Bulk có audit | Chỉ các dòng đúng điều kiện đổi | Thời gian, actor và version theo query tường minh |
| Vé không thỏa cutoff | Trạng thái không đổi | Metadata và version không đổi |
| Chạy lại job sau khi vé đã EXPIRED | Không đổi lại vé đó | Không ghi nhận một lần sửa mới do điều kiện OPEN |
| JDBC không gán audit | Thay đổi theo SQL | Không được listener JPA bổ sung |
| Đường ghi có trigger | Thay đổi theo chính sách database | Giá trị sau commit đúng hợp đồng trigger |
| Giao dịch rollback | Không giữ thay đổi nghiệp vụ | Không giữ metadata transactional tương ứng |

Không gộp mọi ca vào một fixture rồi tiếp tục dùng entity cũ. Mỗi ca nên có dữ liệu và bối cảnh rõ ràng để biết cơ chế nào tạo ra kết quả.

### 11.3. Đọc lại bằng context mới

Sau thao tác, flush khi cần cho mục tiêu kiểm thử, kết thúc ranh giới giao dịch thích hợp và đọc lại bằng persistence context mới. Một `findById()` trong cùng context có thể trả lại object cũ. `clearAutomatically = true` giúp ở một số đường repository, nhưng không thay thế thiết kế đọc xác nhận cho toàn bộ bài test.

Nếu cần kiểm tra dữ liệu sau commit, đừng chỉ dựa vào transaction của test luôn rollback. Có thể gọi service từ test không mở sẵn giao dịch, sau đó đọc bằng giao dịch mới và chủ động dọn fixture. `@DataJpaTest` thường có transaction bao ngoài, nên cần hiểu rõ nó đang kiểm tra flush hay commit.

### 11.4. Kiểm tra giới hạn bao phủ, không chỉ số lần gọi listener

Một mock xác nhận `AuditorAware` đã được gọi không đủ để chứng minh metadata của mọi dòng bulk đúng. Một lần flush entity khác cũng có thể gây lời gọi đó.

Assertion chính nên đọc các cột nghiệp vụ, audit và version từ các dòng bị tác động và các dòng đối chứng không bị tác động. Có thể dùng log SQL hoặc kiểm tra listener để giải thích kết quả, nhưng dữ liệu lưu sau ranh giới cần kiểm tra mới là bằng chứng chức năng trực tiếp.

Với cơ chế bảo vệ nhiều nguồn ghi, bổ sung ca thực thi qua chính đường JDBC hoặc tài khoản/công cụ cần hỗ trợ. Chỉ kiểm thử repository không chứng minh script bảo trì đang tuân thủ hợp đồng.

## 12. Chẩn đoán nhanh và câu hỏi tự kiểm tra

| Triệu chứng | Hướng kiểm tra đầu tiên |
| --- | --- |
| Trạng thái đổi nhưng audit cũ | Có đang dùng bulk/native/JDBC mà không SET audit không? |
| Đã bật clear mà audit vẫn không đổi | Clear chỉ xử lý context; query có gán metadata hoặc database có cơ chế tương ứng không? |
| Có lúc listener chạy, có lúc không | Có thay đổi entity chờ flush trước bulk không; các đường ghi có khác nhau không? |
| Database đúng nhưng API trả audit cũ | Object có được giữ từ trước bulk hoặc giá trị do trigger sinh chưa được đọc lại không? |
| Script ghi đè thay đổi của người dùng | Quy ước version và điều kiện cập nhật ngoài JPA có được duy trì không? |
| Audit ghi user của request trước | Context actor có bị giữ trên thread hoặc connection tái sử dụng không? |
| Xóa xong không còn biết ai đã xóa | Đang chỉ có metadata trên dòng hiện tại hay đã có cơ chế lịch sử xóa riêng? |

Hãy tự trả lời các câu hỏi sau trước khi chọn cách xử lý:

1. Vì sao cùng dùng repository nhưng `expireOne()` và bulk JPQL có hành vi auditing khác nhau?
2. `flushAutomatically` có thể làm xuất hiện callback trong trường hợp nào mà vẫn không audit mọi dòng bulk?
3. Sau clear, vì sao một biến Java tham chiếu entity cũ vẫn chứa trạng thái cũ?
4. Tại sao gán `lastModifiedAt` đúng chưa đủ để chống ghi đè từ một entity có version cũ?
5. Tăng version trong bulk khác kiểm tra expected version ở điểm nào?
6. Một ứng dụng khác cùng ghi bảng phải biết những quy ước nào ngoài cấu trúc cột?
7. Nếu database chịu trách nhiệm thời gian audit, entity đang managed nhận giá trị đó bằng cách nào?
8. Vì sao tài khoản database dùng chung không tự cho biết người dùng nghiệp vụ?
9. Bốn trường auditing hiện tại có trả lời được ai đã sửa lần thứ hai hoặc ai đã xóa dòng không?
10. Một bài test phải đọc và so sánh gì để chứng minh hợp đồng bulk có audit đã được thực thi?

Giới hạn cần nhớ là phạm vi đường ghi. Listener auditing phục vụ vòng đời entity đã cấu hình; bulk DML và cập nhật ngoài JPA cần hợp đồng riêng. Chọn rõ chủ sở hữu thời gian, danh tính, version và lịch sử, rồi kiểm chứng từng đường ghi bằng dữ liệu thực sự được lưu.
