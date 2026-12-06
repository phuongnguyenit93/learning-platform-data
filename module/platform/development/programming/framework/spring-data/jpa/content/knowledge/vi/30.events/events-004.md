# Sử dụng AbstractAggregateRoot khi phù hợp với mô hình nghiệp vụ

`AbstractAggregateRoot` là lớp tiện ích của Spring Data giúp aggregate ghi nhận domain event và để hạ tầng repository phát các event đó. Nó phù hợp khi event là kết quả của một hành vi có ý nghĩa nghiệp vụ, chẳng hạn một đăng ký học chuyển từ chờ xác nhận sang đã xác nhận.

Lớp này không tự biến mọi entity thành một aggregate được thiết kế tốt. Nó cũng không lưu event thành bảng, không tự phát ra message broker và không bảo đảm consumer đã xử lý thành công.

Bài học sử dụng Java 17, Spring Boot 3, Spring Data JPA 3.5 và transaction kiểu imperative thông thường. Trọng tâm là chọn đúng nơi dùng tiện ích này, hiểu thời điểm phát event và tránh nhầm lẫn với commit hoặc cơ chế delivery bền vững.

## 1. Bắt đầu từ hành vi nghiệp vụ

Một aggregate root là điểm đi vào để thực hiện các thay đổi cần giữ invariant trong phạm vi aggregate. Root quyết định hành vi có được phép thực hiện hay không và phối hợp trạng thái liên quan trong phạm vi đó.

Ví dụ một đăng ký học có các trạng thái:

```text
PENDING -> CONFIRMED
PENDING -> CANCELLED
```

Hành vi `confirm` khác với việc đặt một field thành một giá trị tùy ý:

- Nó biết trạng thái nào được phép xác nhận.
- Nó biết lời gọi lặp cần được xử lý thế nào.
- Nó có thể ghi nhận sự kiện `EnrollmentConfirmed` khi transition xảy ra.

Một event theo mô hình này diễn đạt một việc nghiệp vụ đã xảy ra trong đơn vị công việc đang xử lý. Việc transaction có commit và tác động bên ngoài có được thực hiện hay không là những bước cần thiết kế tiếp.

Nếu entity chỉ có CRUD đơn giản và không có hành vi cần phát domain event, không có lý do tự động cho nó kế thừa `AbstractAggregateRoot`.

## 2. Lớp tiện ích này thực sự làm gì?

API thường dùng:

| Method | Vai trò |
| --- | --- |
| `registerEvent(event)` | Thêm event vào danh sách chờ và trả lại event đó |
| `andEvent(event)` | Thêm event và trả lại aggregate để hỗ trợ chaining |
| `domainEvents()` | Cung cấp các event đang giữ |
| `clearDomainEvents()` | Xóa danh sách event đã giữ |
| `andEventsFrom(aggregate)` | Thêm các event từ một aggregate cùng kiểu theo API |

`AbstractAggregateRoot` sử dụng cơ chế `@DomainEvents` và `@AfterDomainEventPublication`. Nó giữ một danh sách event trong bộ nhớ; repository đọc danh sách này và thực hiện callback dọn dẹp trong luồng publication thông thường. [API AbstractAggregateRoot](https://docs.spring.io/spring-data/data-commons/docs/current/api/org/springframework/data/domain/AbstractAggregateRoot.html).

Không cần tự khai báo lại hai annotation trên nếu đã dùng lớp cơ sở theo cách thông thường.

Quan trọng hơn, lớp này không cung cấp:

- ID hoặc cách sinh ID.
- Cơ chế phát hiện entity mới thay cho JPA.
- Transaction cho hành vi domain.
- Bảng event store.
- Retry bền vững hoặc xác nhận từ consumer.
- Exactly-once delivery.

## 3. Ba thời điểm phải phân biệt

```mermaid
sequenceDiagram
    participant S as Service
    participant A as Enrollment
    participant R as Repository proxy
    participant L as Spring listener
    participant T as Transaction

    S->>A: confirm(time)
    A->>A: đổi trạng thái và registerEvent
    S->>R: save(aggregate)
    R->>L: phát application event
    R->>A: dọn danh sách sau publication
    S->>T: hoàn tất đơn vị công việc
    T->>T: commit hoặc rollback
```

Sơ đồ giả định service đã có transaction bao ngoài.

### Ghi nhận

`registerEvent` chỉ đưa event vào danh sách của object. Nó không gọi listener ngay tại dòng đó.

### Publication

Khi gọi repository method được hỗ trợ, Spring Data lấy event từ aggregate và đưa vào cơ chế application event của Spring.

### Hoàn tất transaction

Event đã được đưa vào hệ thống application event không có nghĩa transaction đã commit. Listener có thể xử lý ngay hoặc chờ một phase, tùy annotation và cấu hình.

Nếu cần chỉ phản ứng sau khi dữ liệu commit, phải chọn listener có semantics tương ứng.

## 4. Event nên là một snapshot gọn

Event minh họa:

```java
package com.example.learning;

import java.time.Instant;
import java.util.UUID;

public record EnrollmentConfirmed(
    UUID eventId,
    UUID enrollmentId,
    Long learnerId,
    Long courseId,
    Instant occurredAt
) {
}
```

Các field mang dữ liệu đủ để người nhận hiểu việc đã xảy ra mà không cần giữ nguyên entity.

Không đưa vào event:

- Entity có collection lazy mà listener phải truy cập sau transaction.
- EntityManager hoặc repository.
- HTTP request/session.
- Object mutable sẽ tiếp tục đổi sau lúc ghi nhận.
- Toàn bộ aggregate graph chỉ để listener tự tìm vài field.

Một record là immutable ở mức các thành phần tham chiếu của nó; các kiểu được dùng ở đây cũng phù hợp với snapshot. Nếu record chứa một List mutable, vẫn cần sao chép/phòng vệ thích hợp.

`eventId` hỗ trợ nhận diện event. Chỉ có field này chưa tự làm consumer idempotent; người nhận vẫn cần cơ chế ghi nhận và loại trùng nếu có retry.

## 5. Aggregate root cho đăng ký học

Trạng thái:

```java
package com.example.learning;

public enum EnrollmentStatus {
    PENDING,
    CONFIRMED,
    CANCELLED
}
```

Aggregate:

```java
package com.example.learning;

import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

import org.springframework.data.domain.AbstractAggregateRoot;

@Entity
@Table(name = "enrollments")
public class Enrollment
        extends AbstractAggregateRoot<Enrollment> {

    @Id
    private UUID id;

    @Version
    private Long version;

    @Column(nullable = false)
    private Long learnerId;

    @Column(nullable = false)
    private Long courseId;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private EnrollmentStatus status;

    protected Enrollment() {
    }

    private Enrollment(
            UUID id,
            Long learnerId,
            Long courseId) {

        this.id = Objects.requireNonNull(id);
        this.learnerId =
            Objects.requireNonNull(learnerId);
        this.courseId =
            Objects.requireNonNull(courseId);
        this.status = EnrollmentStatus.PENDING;
    }

    public static Enrollment request(
            Long learnerId,
            Long courseId) {

        return new Enrollment(
            UUID.randomUUID(),
            learnerId,
            courseId
        );
    }

    public void confirm(Instant occurredAt) {
        Objects.requireNonNull(occurredAt);

        if (status == EnrollmentStatus.CONFIRMED) {
            return;
        }

        if (status != EnrollmentStatus.PENDING) {
            throw new IllegalStateException(
                "Chỉ đăng ký đang chờ mới được xác nhận"
            );
        }

        status = EnrollmentStatus.CONFIRMED;

        registerEvent(
            new EnrollmentConfirmed(
                UUID.randomUUID(),
                id,
                learnerId,
                courseId,
                occurredAt
            )
        );
    }

    public UUID getId() {
        return id;
    }

    public Long getLearnerId() {
        return learnerId;
    }

    public Long getCourseId() {
        return courseId;
    }

    public EnrollmentStatus getStatus() {
        return status;
    }
}
```

Đặt mỗi public type trong tệp riêng và bảo đảm entity nằm trong phạm vi scan của ứng dụng.

### Hành vi chỉ ghi event khi có transition

Khi đã CONFIRMED, `confirm` trả về mà không thêm event mới. Đó là hợp đồng xử lý lời gọi lặp trong mô hình minh họa.

Nó chưa chứng minh một hệ thống phân tán sẽ không xử lý trùng: hai transaction cạnh tranh, retry sau timeout và lỗi delivery còn cần cơ chế riêng.

### Không inject publisher vào entity

Aggregate chỉ dùng `registerEvent`. Nó không cần biết listener nào tồn tại, gửi email ra sao hoặc broker nào được dùng.

Việc kế thừa vẫn tạo dependency vào Spring Data Commons. Đây là một đánh đổi kiến trúc cần chấp nhận có chủ đích, không phải mô hình hoàn toàn độc lập framework.

## 6. Vì sao dùng UUID đã cấp trước?

Event được tạo bên trong `confirm` nên cần có `enrollmentId` tại thời điểm đó. UUID được cấp khi tạo aggregate giúp snapshot có ID ổn định trước lần save đầu tiên.

Nếu dùng Long IDENTITY, ID có thể chưa có trước persist/INSERT. Khi đó không nên tạo event với ID null rồi kỳ vọng payload tự cập nhật sau khi save.

Các lựa chọn khác có thể gồm một business ID được cấp trước hoặc một thời điểm tạo event thích hợp hơn. Quyết định phải rõ ràng theo mô hình.

### UUID không null và phát hiện entity mới

Ví dụ có `@Version Long version`. Với chiến lược mặc định của Spring Data JPA, version kiểu object đang null giúp entity mới được nhận diện là mới ngay cả khi ID đã được gán.

Nếu bỏ version và chỉ giữ ID không null, cần xem lại new-state detection; không mặc định mọi entity gán ID trước đều được xử lý bằng persist. Có thể dùng `Persistable` hoặc cơ chế phù hợp nếu mô hình yêu cầu. [Persisting Entities: State-detection Strategies](https://docs.spring.io/spring-data/jpa/reference/3.5/jpa/entity-persistence.html).

`AbstractAggregateRoot` không tự triển khai thay phần quyết định này.

## 7. Repository và service dùng aggregate

Repository:

```java
package com.example.learning;

import java.util.UUID;

import org.springframework.data.jpa.repository.JpaRepository;

public interface EnrollmentRepository
        extends JpaRepository<Enrollment, UUID> {
}
```

Clock cho thời gian có thể kiểm soát:

```java
package com.example.learning;

import java.time.Clock;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class TimeConfig {

    @Bean
    public Clock clock() {
        return Clock.systemUTC();
    }
}
```

Service:

```java
package com.example.learning;

import java.time.Clock;
import java.time.Instant;
import java.util.UUID;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class EnrollmentService {

    private final EnrollmentRepository repository;
    private final Clock clock;

    public EnrollmentService(
            EnrollmentRepository repository,
            Clock clock) {
        this.repository = repository;
        this.clock = clock;
    }

    @Transactional
    public UUID request(
            Long learnerId,
            Long courseId) {

        Enrollment enrollment =
            Enrollment.request(learnerId, courseId);

        return repository.save(enrollment).getId();
    }

    @Transactional
    public void confirm(UUID enrollmentId) {
        Enrollment enrollment =
            repository.findById(enrollmentId)
                .orElseThrow();

        enrollment.confirm(Instant.now(clock));

        repository.save(enrollment);
    }
}
```

Service điều phối transaction và repository. Aggregate quyết định transition và tạo domain event.

Mô hình minh họa chưa triển khai toàn bộ quy tắc đăng ký như quyền học viên, số chỗ hoặc chống trùng learner/course. Những invariant đó cần constraint và cơ chế đồng thời phù hợp trước khi trở thành một use case sản phẩm đầy đủ.

## 8. Vì sao vẫn gọi save khi entity đang managed?

Trong JPA, thay trạng thái một entity managed trong transaction có thể được dirty checking lưu mà không gọi save.

Nhưng cơ chế phát domain event của Spring Data được kích hoạt qua các repository method được hỗ trợ, không phải bằng cách theo dõi mọi field thay đổi.

So sánh:

```java
@Transactional
public void confirmWithoutSave(UUID id) {
    Enrollment enrollment =
        repository.findById(id).orElseThrow();

    enrollment.confirm(Instant.now(clock));

    // Dirty checking có thể lưu status.
    // Không có lời gọi repository save để phát event.
}
```

với:

```java
@Transactional
public void confirmWithSave(UUID id) {
    Enrollment enrollment =
        repository.findById(id).orElseThrow();

    enrollment.confirm(Instant.now(clock));

    repository.save(enrollment);
}
```

Trường hợp đầu có thể commit trạng thái CONFIRMED nhưng không phát `EnrollmentConfirmed` qua cơ chế này. Danh sách pending events chỉ còn trong object và không tự được replay khi entity được tải lại.

Vì thế, lời gọi save ở đây có vai trò thực sự trong lifecycle của domain event, ngay cả khi JPA không cần nó chỉ để dirty checking.

Đừng thay bằng một lời gọi `entityManager.flush()` rồi cho rằng đã kích hoạt cùng interceptor của repository.

## 9. Repository method nào kích hoạt publication?

Tài liệu Spring Data nêu các method như `save`, `saveAll` và các thao tác delete nhận aggregate instance làm tham số.

Điểm mấu chốt là hạ tầng cần truy cập object chứa event. `deleteById` không được xem như cùng một đường phát event, vì implementation có thể chỉ thực hiện truy vấn theo ID mà không có aggregate instance.

Bulk JPQL/SQL cũng không tự tạo domain event cho từng hàng bị thay đổi. Nó không gọi hành vi `confirm` trên từng aggregate.

| Cách ghi | Có thể dựa vào event đã đăng ký trên object? |
| --- | --- |
| Gọi save với aggregate | Có, theo cơ chế repository |
| Gọi saveAll với các aggregate | Có, theo cơ chế được hỗ trợ |
| Chỉ dirty checking rồi commit | Không tự kích hoạt publication qua save |
| Gọi EntityManager trực tiếp | Không tự đi qua interceptor repository |
| Bulk UPDATE | Không có hành vi domain trên từng object |
| deleteById | Không dùng như cách phát event từ aggregate instance |

Nếu hành vi xóa cần một event, hãy thiết kế việc tải aggregate, thực hiện hành vi và gọi phương thức phù hợp thay vì giả định mọi API delete tương đương. [Publishing Events from Aggregate Roots](https://docs.spring.io/spring-data/jpa/reference/3.5/repositories/core-domain-events.html).

## 10. Listener thường và listener gắn với transaction

Một listener ghi log sau commit:

```java
package com.example.learning;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event
    .TransactionPhase;
import org.springframework.transaction.event
    .TransactionalEventListener;

@Component
public class EnrollmentConfirmationLog {

    private static final Logger log =
        LoggerFactory.getLogger(
            EnrollmentConfirmationLog.class
        );

    @TransactionalEventListener(
        phase = TransactionPhase.AFTER_COMMIT
    )
    public void on(EnrollmentConfirmed event) {
        log.info(
            "Enrollment confirmed: eventId={}, enrollmentId={}",
            event.eventId(),
            event.enrollmentId()
        );
    }
}
```

Ví dụ chỉ log dữ liệu snapshot; không cần truy cập entity lazy.

### Phân biệt thời điểm

| Listener | Thời điểm theo cấu hình thông thường |
| --- | --- |
| `@EventListener` | Khi application event được phát |
| `@TransactionalEventListener(BEFORE_COMMIT)` | Trước khi transaction commit |
| `@TransactionalEventListener(AFTER_COMMIT)` | Sau khi transaction commit thành công |
| `@TransactionalEventListener(AFTER_ROLLBACK)` | Sau rollback |

Với application event multicaster mặc định, xử lý listener thông thường là đồng bộ. Một cấu hình multicaster/async khác có thể làm thay đổi thread và cách lỗi được truyền.

AFTER_COMMIT là phase mặc định của TransactionalEventListener. Nếu lúc phát event không có transaction phù hợp, listener này mặc định không xử lý; `fallbackExecution` là một lựa chọn làm thay đổi hợp đồng đó, không phải nút bật tùy tiện để che lỗi thiếu transaction. [Transaction-bound Events](https://docs.spring.io/spring/reference/data-access/transaction/event.html).

## 11. Publication không phải commit và không phải delivery bền vững

Giả sử service:

```text
confirm
save -> phát application event
thực hiện bước tiếp theo
bước tiếp theo lỗi
rollback
```

Một listener thường có thể đã chạy dù dữ liệu cuối cùng bị rollback. Nếu nó gửi email ngay, transaction JPA không tự thu hồi email.

Một listener AFTER_COMMIT tránh xử lý khi transaction rollback. Tuy nhiên:

```text
Database commit
    |
Process dừng trước khi listener/tác động ngoài hoàn tất
```

vẫn là khoảng trống có thể làm mất tác động nếu chỉ dựa vào event trong bộ nhớ.

`AbstractAggregateRoot` không cung cấp hàng đợi bền vững. Để yêu cầu “đã commit thì cuối cùng phải gửi được” có bằng chứng tốt hơn, cần cơ chế lưu ý định xử lý, chẳng hạn outbox/event publication store và một dispatcher có retry.

Consumer vẫn cần xử lý trùng vì retry có thể xảy ra. Một event ID là đầu vào hữu ích cho cơ chế đó, không phải toàn bộ cơ chế.

## 12. Danh sách event được dọn không có nghĩa consumer đã hoàn tất

Trong AbstractAggregateRoot, `domainEvents` là dữ liệu tạm trong bộ nhớ; method dọn event được đánh dấu `@AfterDomainEventPublication`.

Ở luồng publication thành công thông thường, repository phát các event rồi gọi callback dọn danh sách. Việc này giúp save lại cùng object không tự phát lại các event cũ.

Nhưng callback này không đợi một broker xác nhận hay một consumer bên ngoài hoàn tất. Với transactional listener, nó cũng không có nghĩa event chỉ được xóa sau commit.

Nếu transaction rollback về sau, event list không tự được khôi phục như một bản ghi durable. Object Java cũng không tự quay về trạng thái trước hành vi domain.

Mã nguồn lớp tiện ích thể hiện rõ danh sách event tạm và hai callback này. [Mã nguồn AbstractAggregateRoot 3.5](https://github.com/spring-projects/spring-data-commons/blob/3.5.x/src/main/java/org/springframework/data/domain/AbstractAggregateRoot.java).

Sau một lỗi transaction, retry nên bắt đầu từ một đơn vị công việc mới và tải lại aggregate, thay vì giữ nguyên object cũ rồi tin rằng trạng thái/event list vẫn phản ánh database.

## 13. Ghi database trong AFTER_COMMIT cần thiết kế riêng

Sau commit, tài nguyên transaction cũ có thể vẫn còn truy cập được trong quá trình callback. Điều đó không có nghĩa thay đổi mới sẽ được commit vào cùng transaction đã hoàn tất.

Nếu listener sau commit cần ghi dữ liệu, có thể gọi một bean khác mở transaction mới bằng propagation thích hợp. Khi đó đó là một transaction độc lập: lỗi ghi mới không rollback được enrollment đã commit.

Đây là giới hạn được nêu trong API TransactionalEventListener. [TransactionalEventListener: phase và tài nguyên sau hoàn tất](https://docs.spring.io/spring-framework/docs/6.2.6/javadoc-api/org/springframework/transaction/event/TransactionalEventListener.html).

Nếu bắt buộc một dòng audit/outbox phải tồn tại cùng thay đổi trạng thái, ghi nó trong cùng transaction ban đầu. Có thể dùng một listener đồng bộ hoặc BEFORE_COMMIT phù hợp, nhưng phải bảo đảm việc ghi thực sự tham gia transaction và có kiểm thử rollback.

Không chuyển một yêu cầu nguyên tử thành AFTER_COMMIT chỉ để làm service trông ngắn hơn.

## 14. Khi phù hợp và khi nên chọn cách khác

| Tình huống | Đánh giá |
| --- | --- |
| Aggregate có hành vi và invariant rõ | Phù hợp để ghi nhận event từ hành vi |
| Repository save là ranh giới publication được nhóm tuân thủ | Phù hợp về cơ chế |
| Cần phản ứng nội bộ trong cùng ứng dụng | Có thể hữu ích với listener và transaction semantics rõ |
| Entity chỉ là cấu trúc CRUD | Không cần kế thừa chỉ để “đúng DDD” |
| Nhiều đường ghi native/bulk không tạo aggregate | Cần một chính sách event khác hoặc tích hợp tường minh |
| Domain model cần tránh kế thừa framework | Cân nhắc annotation trực tiếp hoặc cơ chế ứng dụng riêng |
| Cần delivery bền vững sang hệ thống khác | AbstractAggregateRoot chỉ là phần ghi nhận, cần thêm cơ chế durable |
| Đã có superclass không thể thay đổi | Java không cho đa kế thừa class; cần một lựa chọn khác |

Aggregate root là quyết định mô hình. Lớp cơ sở chỉ giảm code quản lý event cho mô hình đã phù hợp.

Không đưa service nghiệp vụ vào entity chỉ để tiện phát event. Cũng không đưa mọi thay đổi field thành một event nếu người nhận không có ý nghĩa nghiệp vụ rõ.

## 15. Có thể dùng annotation trực tiếp thay vì kế thừa

Nếu không muốn dùng AbstractAggregateRoot, có thể triển khai phần tương đương trong aggregate:

```java
@jakarta.persistence.Transient
private final java.util.List<Object> pendingEvents =
    new java.util.ArrayList<>();

@org.springframework.data.domain.DomainEvents
java.util.Collection<Object> eventsToPublish() {
    return java.util.List.copyOf(pendingEvents);
}

@org.springframework.data.domain.AfterDomainEventPublication
void clearPublishedEvents() {
    pendingEvents.clear();
}
```

Hành vi domain tự thêm snapshot vào `pendingEvents`. Đây là một lựa chọn thay thế, không cần triển khai đồng thời với lớp cơ sở rồi để hai danh sách không nhất quán.

Annotation trực tiếp vẫn gắn với Spring Data. Nếu cần domain hoàn toàn độc lập, có thể thiết kế hợp đồng ghi nhận event của riêng domain và để tầng ứng dụng chuyển giao; khi đó phải tự quản lý đầy đủ lifecycle và publication.

Chỉ chọn AbstractAggregateRoot khi phần code được đơn giản hóa phù hợp với đánh đổi của dự án.

## 16. Những sai lầm cần nhận diện

### Dùng setter công khai thay cho hành vi

Nếu controller gọi `setStatus(CONFIRMED)` mà bỏ qua `confirm`, invariant và event có thể bị bỏ qua. API aggregate nên dẫn người dùng qua hành vi cần bảo vệ.

### Tạo event trong constructor JPA không tham số

Constructor phục vụ ORM có thể được dùng khi tải entity. Không phát event “đăng ký được tạo” chỉ vì ORM dựng một object từ hàng có sẵn.

### Chỉ giữ entity làm payload

Listener sau transaction có thể gặp lazy-loading hoặc nhìn thấy object đã bị sửa thêm. Dùng ID và snapshot theo nhu cầu của event.

### Save liên tục và tin rằng tự có exactly-once

Danh sách được dọn giúp tránh một kiểu lặp trong cùng instance ở luồng bình thường. Nó không giải quyết request trùng, nhiều transaction hoặc retry delivery.

### Gọi save từ listener để thêm event vào chính object đang được phát

Việc sửa danh sách event trong quá trình publication có thể gây lỗi hoặc luồng đệ quy khó hiểu. Không biến listener thành một vòng gọi lại save trên cùng aggregate đang phát.

Nếu một phản ứng cần một hành vi domain tiếp theo, thiết kế command và ranh giới xử lý rõ ràng, lấy instance thích hợp và tránh tái nhập publication không kiểm soát.

## 17. Kiểm thử ba lớp hành vi riêng

### Hành vi domain

Kiểm tra:

- PENDING chuyển thành CONFIRMED.
- CANCELLED không được xác nhận.
- Lời gọi xác nhận lặp tuân thủ hợp đồng.
- Thời điểm event lấy từ input/Clock được kiểm soát.
- Payload không phụ thuộc entity mutable.

Không cần database để kiểm tra invariant thuần của aggregate. Nhưng việc kiểm tra domain không chứng minh repository đã phát event.

### Publication qua repository

Dùng một application event listener probe trong integration test và gọi repository/service bean thật.

Một probe đơn giản dành cho test:

```java
package com.example.learning;

import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;

import org.springframework.context.event.EventListener;
import org.springframework.transaction.event
    .TransactionalEventListener;

public class EnrollmentEventProbe {

    private final List<EnrollmentConfirmed> published =
        new CopyOnWriteArrayList<>();

    private final List<EnrollmentConfirmed> committed =
        new CopyOnWriteArrayList<>();

    @EventListener
    public void onPublished(EnrollmentConfirmed event) {
        published.add(event);
    }

    @TransactionalEventListener
    public void onCommitted(EnrollmentConfirmed event) {
        committed.add(event);
    }

    public List<EnrollmentConfirmed> published() {
        return List.copyOf(published);
    }

    public List<EnrollmentConfirmed> committed() {
        return List.copyOf(committed);
    }

    public void clear() {
        published.clear();
        committed.clear();
    }
}
```

Đăng ký probe bằng cấu hình test hoặc `@Import`. Probe là dữ liệu quan sát trong bộ nhớ, không phải một outbox.

### Kết quả transaction

Cần kiểm tra cả commit và rollback thực sự. Nếu dùng DataJpaTest, transaction mặc định của test thường rollback ở cuối nên listener AFTER_COMMIT chưa chạy theo cách một test thông thường mong đợi.

Có thể dùng TransactionTemplate để điều khiển từng transaction hoặc tắt transaction bao ngoài của test rồi gọi service có transaction. Đọc lại entity trong context mới để xác minh database.

Không dùng mock repository để chứng minh repository interceptor, dọn event hoặc phase AFTER_COMMIT đã hoạt động.

## 18. Ma trận kiểm chứng có thể quan sát

Giả định event multicaster mặc định, probe đồng bộ và không có publication nào khác:

| Tình huống | Trạng thái database | Probe published | Probe committed |
| --- | --- | --- | --- |
| confirm, save, commit | CONFIRMED | Có event | Có event |
| confirm, save, rồi rollback | PENDING ban đầu | Có thể đã nhận event | Không nhận event commit |
| confirm, chỉ dirty checking, commit | CONFIRMED | Không tự nhận qua cơ chế save | Không nhận qua cơ chế save |
| confirm lần nữa sau khi đã CONFIRMED | CONFIRMED | Không có event mới | Không có event mới |
| Chỉ save aggregate không có pending event | Không có transition mới | Không có event mới | Không có event mới |

Trong hàng rollback, listener thường đã có thể nhận event trước lúc lỗi xảy ra. Probe committed chỉ phản ứng với commit thành công.

Bổ sung các trường hợp quan trọng:

- Save lại cùng instance sau publication bình thường không phát lại event đã dọn.
- Bulk UPDATE không tự tạo EnrollmentConfirmed.
- Retry sau lỗi tải lại aggregate từ database.
- Hai transaction cạnh tranh được xử lý bởi version và chính sách use case.
- Event ID được giữ ổn định khi cơ chế delivery retry cùng một event đã lưu.

Nếu có async listener, các assertion cần chờ theo điều kiện và có timeout; không dùng sleep tùy ý để xem như đã chứng minh delivery.

## 19. Một ranh giới với outbox

Có thể kết hợp:

```text
Hành vi aggregate
    -> ghi nhận domain event
Repository save
    -> publication trong ứng dụng
Ghi outbox trong cùng transaction
    -> commit trạng thái + outbox
Dispatcher
    -> gửi ra ngoài, retry theo chính sách
Consumer
    -> xử lý idempotent
```

Trong mô hình này, AbstractAggregateRoot không thay outbox. Nó giúp event xuất phát từ nơi hành vi domain xảy ra; outbox cung cấp phần lưu bền vững và phối hợp với commit.

Cần xác định rõ nơi chuyển domain event thành integration event. Hai loại có thể có payload, phiên bản và yêu cầu ổn định khác nhau.

Không serialize nguyên entity JPA làm hợp đồng message bên ngoài chỉ vì tiện lấy dữ liệu.

## 20. Quy trình quyết định áp dụng

1. Xác định aggregate root và invariant thực sự.
2. Chọn các hành vi cần tạo domain event.
3. Thiết kế event snapshot và ID có sẵn đúng thời điểm.
4. Chọn AbstractAggregateRoot hoặc một cơ chế ghi nhận khác.
5. Quy định đường save/publication, kể cả trường hợp dirty checking và bulk.
6. Đặt transaction ở ranh giới use case.
7. Chọn listener thường hay phase theo tác động cần thực hiện.
8. Xác định yêu cầu durability, retry và idempotency.
9. Kiểm thử invariant, publication và commit/rollback riêng.
10. Đánh giá dependency framework và khả năng vận hành trước khi mở rộng.

## 21. Bài thực hành

1. Tạo Enrollment, event, repository và service trong ví dụ.
2. Đăng ký EnrollmentEventProbe và xác nhận một enrollment PENDING.
3. So sánh pending event, application publication và callback sau commit.
4. Bỏ save trong một biến thể riêng, xác minh trạng thái vẫn có thể đổi nhưng probe không nhận event.
5. Gây lỗi sau save và kiểm tra khác biệt giữa listener thường và AFTER_COMMIT.
6. Save lại cùng instance trong luồng publication bình thường, kiểm tra không có event cũ bị phát lại.
7. Dùng một bulk UPDATE đổi status và giải thích vì sao không có event từ hành vi confirm.
8. Thiết kế phần outbox nếu việc xác nhận bắt buộc phải dẫn tới một thông báo bền vững.

Kết quả cần đạt là biết khi nào AbstractAggregateRoot đơn giản hóa mô hình, khi nào nó chỉ thêm dependency, và những bảo đảm nào vẫn phải được thiết kế ngoài lớp tiện ích này.
