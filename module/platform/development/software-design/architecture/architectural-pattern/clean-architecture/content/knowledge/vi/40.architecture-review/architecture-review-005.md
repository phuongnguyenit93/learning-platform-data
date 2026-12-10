# Kiểm tra composition root, giao dịch, phân quyền và lỗi có trách nhiệm rõ ràng

## 1. Review kiến trúc phải kiểm tra cả đường đi khi chạy

Một hệ thống có thể có package `domain`, `application` và `adapter` đúng sơ đồ nhưng vẫn sai ở runtime: composition root lắp nhầm implementation, transaction không bao trùm các thao tác cần atomic, controller tin dữ liệu người dùng gửi lên để quyết định quyền, hoặc domain ném HTTP exception.

Review Clean Architecture cần kiểm tra bốn câu hỏi:

1. **Composition root:** ai tạo object graph và chọn implementation?
2. **Transaction:** use case nào sở hữu ranh giới atomic và dữ liệu nào cùng commit?
3. **Authorization:** ai xác thực danh tính, ai quyết định actor có quyền làm hành động trên resource?
4. **Error handling:** layer nào phân loại lỗi, layer nào chuyển lỗi thành giao thức bên ngoài?

Các trách nhiệm này liên quan nhau nhưng không nên dồn vào một lớp. Ví dụ use case xác nhận đăng ký phải điều phối việc đọc Enrollment, kiểm tra quyền, áp dụng invariant, lưu trạng thái và ghi event. Spring, HTTP, JPA và database chỉ cung cấp cơ chế thực thi ở adapters.

Sau bài, người học có thể review một luồng use case từ entry point đến persistence, phát hiện wiring/transaction/security/error leakage và đề xuất test chứng minh ranh giới hoạt động đúng.

## 2. Composition root: nơi lắp ghép dependency graph

Composition root là điểm ngoài cùng của ứng dụng, nơi các abstraction được nối với implementation cụ thể. Nó thường nằm ở bootstrap/configuration của executable application.

Ví dụ cấu trúc:

~~~text
enrollment
├── domain
├── application
│   ├── port/in
│   ├── port/out
│   └── usecase
├── adapter
│   ├── in/rest
│   └── out
│       ├── persistence
│       └── messaging
└── bootstrap
~~~

Dependency direction vẫn hướng vào trong:
- Domain không biết Spring, HTTP, JPA hay message broker.
- Application định nghĩa input/output ports và điều phối use case.
- Adapter phụ thuộc application ports và chuyển đổi chi tiết hạ tầng.
- Bootstrap được phép biết cả abstraction lẫn implementation để lắp ghép.

Composition root nên làm những việc sau:
- Chọn adapter theo cấu hình môi trường.
- Khởi tạo connection pool, HTTP client, serializer và clock.
- Cấu hình transaction manager và dependency injection.
- Nối input port với use case và output port với adapter.
- Fail fast khi thiếu cấu hình bắt buộc hoặc có nhiều implementation không rõ ràng.

Nó không nên chứa business rule, quyết định trạng thái Enrollment, truy vấn repository tùy tiện hoặc biến thành service locator để mọi nơi tự tìm dependency.

## 3. Ví dụ wiring tại bootstrap

Application sở hữu các port:

~~~java
public interface EnrollmentRepository {
    Optional<Enrollment> findById(UUID id);
    void save(Enrollment enrollment);
}

public interface EnrollmentEventOutbox {
    void append(EnrollmentConfirmed event);
}

public interface TransactionRunner {
    <T> T required(Supplier<T> work);
}
~~~

Các contract còn lại thuộc application/domain; đặt mỗi public type trong file riêng và import kiểu Java tương ứng:

~~~java
public interface ConfirmEnrollmentUseCase {
    ConfirmEnrollmentResult execute(ConfirmEnrollmentCommand command);
}

public record ConfirmEnrollmentCommand(UUID enrollmentId, UUID actorId) {}

public record ConfirmEnrollmentResult(
    UUID enrollmentId,
    Enrollment.Status status
) {
    public static ConfirmEnrollmentResult from(Enrollment enrollment) {
        return new ConfirmEnrollmentResult(enrollment.id(), enrollment.status());
    }
}

public record EnrollmentConfirmed(UUID enrollmentId) {}

public final class EnrollmentNotFoundException extends RuntimeException {}
public final class EnrollmentAccessDeniedException extends RuntimeException {}
public final class EnrollmentConflictException extends RuntimeException {}
public final class DependencyUnavailableException extends RuntimeException {}
~~~

Use case chỉ nhận port và policy cần thiết:

~~~java
public final class ConfirmEnrollmentService
    implements ConfirmEnrollmentUseCase {

    private final EnrollmentRepository enrollments;
    private final EnrollmentEventOutbox outbox;
    private final TransactionRunner transactions;
    private final EnrollmentAccessPolicy access;
    private final Clock clock;

    public ConfirmEnrollmentService(
        EnrollmentRepository enrollments,
        EnrollmentEventOutbox outbox,
        TransactionRunner transactions,
        EnrollmentAccessPolicy access,
        Clock clock
    ) {
        this.enrollments = enrollments;
        this.outbox = outbox;
        this.transactions = transactions;
        this.access = access;
        this.clock = clock;
    }

    @Override
    public ConfirmEnrollmentResult execute(ConfirmEnrollmentCommand command) {
        return transactions.required(() -> {
            Enrollment enrollment = enrollments.findById(command.enrollmentId())
                .orElseThrow(EnrollmentNotFoundException::new);

            access.ensureCanConfirm(command.actorId(), enrollment);
            enrollment.confirm(clock.instant());
            enrollments.save(enrollment);
            outbox.append(new EnrollmentConfirmed(enrollment.id()));

            return ConfirmEnrollmentResult.from(enrollment);
        });
    }
}
~~~

Bootstrap lắp implementation:

~~~java
@Configuration
class EnrollmentCompositionRoot {
    @Bean
    ConfirmEnrollmentUseCase confirmEnrollmentUseCase(
        EnrollmentRepository enrollments,
        EnrollmentEventOutbox outbox,
        TransactionRunner transactions,
        EnrollmentAccessPolicy access,
        Clock clock
    ) {
        return new ConfirmEnrollmentService(
            enrollments, outbox, transactions, access, clock
        );
    }

    @Bean
    Clock applicationClock() {
        return Clock.systemUTC();
    }
}
~~~

Các adapter persistence, outbox và transaction runner được đăng ký thành bean riêng, ví dụ bằng `@Repository`/`@Component` hoặc các `@Bean` rõ ràng. Cấu hình phải bảo đảm chỉ có một implementation phù hợp cho mỗi port, hoặc chọn implementation tường minh bằng qualifier/profile.

Review composition root:
- Có thể nhìn thấy implementation cụ thể chỉ ở bootstrap/configuration?
- Có adapter nào được tạo thủ công ở controller hoặc use case?
- Có vòng dependency hoặc nhiều bean cùng implement một port mà không có lựa chọn rõ?
- Test và production có lắp cùng contract nhưng dùng adapter khác nhau đúng chủ đích?
- Cấu hình thiếu endpoint/credential có làm ứng dụng fail fast thay vì lỗi muộn?

## 4. Transaction boundary thuộc về use case

Transaction cần bao trùm một đơn vị nghiệp vụ phải atomic. Ví dụ xác nhận đăng ký và ghi event vào outbox phải cùng commit hoặc cùng rollback. Nếu chỉ lưu Enrollment thành công nhưng ghi outbox thất bại, hệ thống có thể không bao giờ phát event; nếu phát event trước rồi transaction database rollback, consumer có thể thấy một sự kiện không có trạng thái tương ứng.

Trong ví dụ, use case mở transaction qua `TransactionRunner`. Persistence adapter và outbox adapter dùng cùng transaction manager/database transaction. Cả hai ghi dữ liệu trong cùng transaction local.

Spring adapter có thể triển khai port bằng `TransactionTemplate`:

~~~java
@Component
public final class SpringTransactionRunner implements TransactionRunner {
    private final TransactionTemplate template;

    public SpringTransactionRunner(TransactionTemplate template) {
        this.template = template;
    }

    @Override
    public <T> T required(Supplier<T> work) {
        return template.execute(status -> work.get());
    }
}
~~~

Với unchecked exception, Spring mặc định rollback transaction. Nếu có checked exception hoặc rollback rule riêng, cấu hình và test rõ semantics. Không nuốt exception bên trong transaction rồi trả kết quả thành công.

Ví dụ dùng Supplier cần import java.util.function.Supplier; các snippet Java trong bài được chia theo file/package tương ứng.

Một số hệ thống chọn dùng `@Transactional` trên application service để giảm abstraction. Đó là trade-off làm application phụ thuộc Spring; nếu mục tiêu là use case thuần framework, đặt transaction orchestration qua port và adapter như trên. Dù chọn cách nào, transaction boundary phải được xác định ở cấp use case, không rải annotation tùy tiện ở controller và từng repository method.

## 5. Điều gì nên và không nên nằm trong transaction?

| Thao tác | Thường nằm trong transaction DB? | Lý do |
| --- | --- | --- |
| Đọc Enrollment để xác nhận | Có | Cần nhất quán với thay đổi |
| Cập nhật trạng thái Enrollment | Có | Thay đổi nghiệp vụ chính |
| Ghi outbox row cùng database | Có | Bảo đảm state và event record atomic |
| Gọi HTTP sang Billing | Không nên giữ transaction mở | Network có timeout, latency và partial failure |
| Publish trực tiếp lên broker | Không atomic với DB transaction thông thường | Cần outbox/relay |
| Gửi email | Không | Side effect bên ngoài, nên xử lý sau commit |

Nếu cần phối hợp nhiều service, mỗi service commit transaction local của mình; workflow dùng outbox/inbox, idempotency và Saga/process manager khi phù hợp. Không giả định một transaction DB có thể bao trùm HTTP hoặc message broker.

Cần xem xét concurrency: hai request cùng xác nhận một Enrollment có thể đọc trạng thái PENDING đồng thời. Dùng optimistic locking/version, row lock hoặc conditional update để bảo đảm chỉ một chuyển trạng thái thành công. Domain invariant trong memory không tự giải quyết race condition giữa hai transaction.

## 6. Kiểm thử transaction và atomicity

Unit test có thể xác nhận use case gọi transaction runner, nhưng không chứng minh database rollback thật. Cần integration test với transaction manager và database adapter thực tế.

Ví dụ test khái niệm:

~~~java
@Test
void enrollmentAndOutboxRollbackTogether() {
    seedPendingEnrollment(enrollmentId);

    assertThrows(TestFailure.class, () ->
        transactionRunner.required(() -> {
            enrollmentRepository.save(confirmedEnrollment(enrollmentId));
            outbox.append(new EnrollmentConfirmed(enrollmentId));
            throw new TestFailure();
        })
    );

    assertEquals(
        Enrollment.Status.PENDING,
        enrollmentRepository.findById(enrollmentId).orElseThrow().status()
    );
    assertEquals(0, outbox.countByEnrollmentId(enrollmentId));
}
~~~

Test này phải chạy với hai adapter dùng cùng database/transaction manager. Nếu outbox nằm ở database hoặc transaction manager khác, rollback cùng nhau không được bảo đảm; cần thiết kế consistency riêng.

Thêm test cạnh tranh để xác minh hai lệnh confirm đồng thời không tạo hai event nghiệp vụ hoặc ghi đè trạng thái. Với outbox relay, kiểm tra event có thể được phát lại mà consumer xử lý idempotently.

## 7. Phân biệt authentication và authorization

**Authentication (xác thực)** trả lời “ai đang gọi?”. Nó thường được thực hiện ở inbound adapter/security middleware bằng cách xác minh session, token, certificate hoặc API key và tạo principal đáng tin cậy.

**Authorization (phân quyền)** trả lời “actor này có được phép làm hành động này trên resource cụ thể không?”. Quyết định đó cần nằm ở application/domain policy phù hợp để mọi entry point đều tuân thủ, kể cả REST, message consumer, scheduler hoặc batch job.

Luồng đúng:
1. Security adapter xác minh credential.
2. Adapter tạo actor identity từ principal đã xác thực.
3. Controller chuyển actor identity vào application command.
4. Use case tải resource và gọi authorization policy.
5. Domain thực thi invariant của hành động sau khi được phép.

Không lấy `actorId`, `role` hoặc `isAdmin` từ request body rồi tin đó là danh tính đã xác thực. Client chỉ được cung cấp dữ liệu nghiệp vụ mà họ có quyền gửi; identity đến từ security context đáng tin cậy.

## 8. Ví dụ authorization ở application boundary

Command mang actor identity do inbound adapter xác định:

~~~java
public record ConfirmEnrollmentCommand(
    UUID enrollmentId,
    UUID actorId
) {}
~~~

Controller lấy actor từ principal:

~~~java
@PostMapping("/{id}/confirm")
ResponseEntity<EnrollmentResponse> confirm(
    @PathVariable UUID id,
    @AuthenticationPrincipal AppPrincipal principal
) {
    var result = useCase.execute(
        new ConfirmEnrollmentCommand(id, principal.userId())
    );
    return ResponseEntity.ok(EnrollmentResponse.from(result));
}
~~~

Application policy quyết định quyền trên resource:

~~~java
public final class EnrollmentAccessPolicy {
    public void ensureCanConfirm(UUID actorId, Enrollment enrollment) {
        boolean owner = enrollment.studentId().equals(actorId);
        boolean coordinator = enrollment.coordinatorId().equals(actorId);

        if (!owner && !coordinator) {
            throw new EnrollmentAccessDeniedException();
        }
    }
}
~~~

Ví dụ này minh họa quyền chủ sở hữu hoặc điều phối viên; policy thực tế có thể cần tenant, trạng thái, scope và permission. Nếu quyền phụ thuộc IAM bên ngoài, application có thể định nghĩa authorization port để adapter truy vấn hệ thống identity; policy và cách xử lý kết quả vẫn cần rõ ràng.

Có thể dùng `@PreAuthorize` để chặn coarse-grained access ở controller, nhưng không nên chỉ dựa vào annotation đó cho resource-level/business authorization. Các entry point khác có thể không đi qua controller.

## 9. Kiểm thử phân quyền ở nhiều lớp

Unit test xác nhận actor không có quyền không thể làm thay đổi state:

~~~java
@Test
void nonOwnerCannotConfirmEnrollment() {
    Enrollment enrollment = pendingEnrollmentOwnedBy(ownerId);
    var repository = new FakeEnrollmentRepository(enrollment);
    var useCase = newConfirmUseCase(repository, accessPolicy);

    assertThrows(
        EnrollmentAccessDeniedException.class,
        () -> useCase.execute(
            new ConfirmEnrollmentCommand(enrollment.id(), anotherUserId)
        )
    );

    assertEquals(Enrollment.Status.PENDING,
        repository.findById(enrollment.id()).orElseThrow().status());
}
~~~

Test thêm các trường hợp:
- Owner được phép khi trạng thái nghiệp vụ cho phép.
- Coordinator có quyền theo policy được cấp.
- User ở tenant khác không truy cập resource.
- Actor đã xác thực nhưng không đủ permission nhận forbidden.
- Request không có credential hợp lệ bị authentication layer từ chối trước use case.
- Message consumer/service account có actor identity và scope riêng, không mượn quyền user cuối.

Test authorization phải kiểm tra cả kết quả lẫn side effect: không save, không append outbox và không gọi integration port khi bị từ chối.

## 10. Lỗi phải có owner và được ánh xạ tại boundary

Mỗi layer nên biểu đạt lỗi bằng khái niệm thuộc trách nhiệm của nó:

| Loại lỗi | Owner thường gặp | Ví dụ |
| --- | --- | --- |
| Input syntax/format | Inbound adapter | UUID sai định dạng, JSON thiếu field |
| Business invariant | Domain | Không thể confirm Enrollment đã CANCELLED |
| Use case outcome | Application | Enrollment không tồn tại, actor không có quyền |
| Infrastructure | Outbound adapter | Database unavailable, remote timeout |
| Protocol/transport | Inbound/outbound adapter | HTTP status, malformed remote response |
| Programming defect | Runtime/observability | Null ngoài dự kiến, invariant nội bộ bị phá |

Domain/application không nên ném `ResponseStatusException`, `HttpStatus`, `SQLException` hoặc exception riêng của ORM. Adapter có thể chuyển lỗi driver đã biết thành application-facing error/port result có ý nghĩa, nhưng không nên biến mọi lỗi hạ tầng thành “not found” hay “invalid request”.

Dùng typed exceptions hoặc sealed result types để caller phân biệt:
- Not found.
- Conflict/invalid state transition.
- Forbidden.
- Validation failure.
- Dependency unavailable/transient.
- Unexpected internal failure.

Không dùng `IllegalArgumentException` chung cho mọi lỗi nghiệp vụ rồi ánh xạ toàn bộ thành HTTP 400; điều đó có thể che giấu lỗi lập trình.

## 11. HTTP adapter ánh xạ lỗi, không định nghĩa nghiệp vụ

Ví dụ `@RestControllerAdvice`:

~~~java
@RestControllerAdvice
class ApiExceptionHandler {
    @ExceptionHandler(EnrollmentNotFoundException.class)
    ResponseEntity<ApiError> notFound(EnrollmentNotFoundException ex) {
        return ResponseEntity.status(404)
            .body(new ApiError("ENROLLMENT_NOT_FOUND"));
    }

    @ExceptionHandler(EnrollmentAccessDeniedException.class)
    ResponseEntity<ApiError> forbidden(EnrollmentAccessDeniedException ex) {
        return ResponseEntity.status(403)
            .body(new ApiError("ENROLLMENT_ACCESS_DENIED"));
    }

    @ExceptionHandler(EnrollmentConflictException.class)
    ResponseEntity<ApiError> conflict(EnrollmentConflictException ex) {
        return ResponseEntity.status(409)
            .body(new ApiError("ENROLLMENT_CONFLICT"));
    }

    @ExceptionHandler(DependencyUnavailableException.class)
    ResponseEntity<ApiError> unavailable(DependencyUnavailableException ex) {
        return ResponseEntity.status(503)
            .body(new ApiError("DEPENDENCY_UNAVAILABLE"));
    }
}

record ApiError(String code) {}
~~~

Validation lỗi request có thể ánh xạ thành 400; lỗi authentication thành 401; lỗi không dự kiến thành 500 với response không làm lộ chi tiết nội bộ. Không trả stack trace, SQL, token, secret hoặc nội dung nhạy cảm cho client.

DependencyUnavailableException là lỗi tích hợp/application-facing do outbound adapter chuyển đổi từ timeout hoặc lỗi dependency đã nhận diện; không để SocketTimeoutException hay exception của HTTP client lan vào domain.

Một số lỗi transient có thể retry ở adapter hoặc caller, nhưng chỉ khi thao tác idempotent và có retry budget/backoff. Không retry business conflict hoặc authorization failure. HTTP status chỉ là biểu diễn bên ngoài của lỗi; message consumer có thể ánh xạ cùng application error thành retry, dead-letter hoặc reject theo semantics khác.

## 12. Kiểm thử error mapping và side effects

MockMvc test xác nhận lỗi application được ánh xạ đúng HTTP contract:

~~~java
@Test
void mapsAccessDeniedToForbidden() throws Exception {
    given(useCase.execute(any()))
        .willThrow(new EnrollmentAccessDeniedException());

    // authenticatedPrincipal() tạo AppPrincipal đúng kiểu controller yêu cầu.
    mvc.perform(post("/enrollments/{id}/confirm", enrollmentId)
            .principal(authenticatedPrincipal()))
        .andExpect(status().isForbidden())
        .andExpect(jsonPath("$.code").value("ENROLLMENT_ACCESS_DENIED"));
}
~~~

Kiểm thử thêm:
- Not found → 404.
- Invalid transition → 409.
- Request validation → 400.
- Missing/invalid credential → 401.
- Dependency outage → 503 nếu API contract công bố retryable failure.
- Unexpected defect → 500, không lộ chi tiết nội bộ.

Với lỗi forbidden, verify repository save/outbox append không được gọi. Với lỗi persistence transient, xác nhận transaction rollback và lỗi được ghi log có correlation ID. Không viết test chỉ kiểm tra exception message nội bộ nếu contract bên ngoài chỉ cam kết error code.

## 13. Kiểm thử composition root và Dependency Rule

Một context test xác nhận object graph thực sự được lắp ghép:

~~~java
@SpringBootTest
class EnrollmentCompositionTest {
    @Autowired ConfirmEnrollmentUseCase useCase;
    @Autowired EnrollmentRepository repository;
    @Autowired TransactionRunner transactions;

    @Test
    void wiresUseCaseAndRequiredPorts() {
        assertNotNull(useCase);
        assertNotNull(repository);
        assertNotNull(transactions);
    }
}
~~~

Test này phát hiện bean thiếu, wiring sai hoặc ambiguity khi khởi động. Nó không chứng minh transaction rollback hay business behavior; các kiểm thử tích hợp/use case ở trên vẫn cần thiết.

ArchUnit có thể ngăn inner layer phụ thuộc framework và controller truy cập persistence adapter:

~~~java
// Imports: ArchUnit JUnit integration, ArchRule và static noClasses().
@AnalyzeClasses(packages = "com.acme.enrollment")
class EnrollmentArchitectureTest {
    @ArchTest
    static final ArchRule domain_must_not_depend_on_frameworks =
        noClasses()
            .that().resideInAPackage("..domain..")
            .should().dependOnClassesThat()
            .resideInAnyPackage(
                "org.springframework..",
                "jakarta.persistence.."
            );

    @ArchTest
    static final ArchRule rest_must_not_use_persistence =
        noClasses()
            .that().resideInAPackage("..adapter.in.rest..")
            .should().dependOnClassesThat()
            .resideInAPackage("..adapter.out.persistence..");
}
~~~

Các package pattern cần khớp với cấu trúc dự án thực tế. Chạy rule trong build/CI để regression bị phát hiện ngay khi thêm dependency sai chiều.

## 14. Checklist review bốn trách nhiệm

| Điểm review | Bằng chứng cần có |
| --- | --- |
| Composition root | Wiring rõ ràng, implementation được chọn tường minh, không chứa business policy |
| Transaction | Use case boundary rõ, dữ liệu atomic cùng transaction, rollback/locking được test |
| Authorization | Principal đến từ authentication adapter; resource-level policy được thực thi trong application/domain |
| Errors | Typed business/application errors; adapter ánh xạ sang HTTP/message semantics |
| Dependency Rule | Inner layers không import framework, transport hoặc persistence implementation |
| Observability | Correlation ID, structured logs, metrics cho retry/outbox và lỗi |
| Resilience | Timeout/retry budget cho dependency bên ngoài; không retry lỗi nghiệp vụ |
| Tests | Composition, use case, transaction integration, authorization, error mapping và architecture tests |

Các dấu hiệu cần điều tra:
- Controller mở transaction hoặc truy cập repository trực tiếp.
- Use case trả `ResponseEntity` hoặc ném HTTP exception.
- Domain đọc SecurityContext hoặc gọi Spring bean.
- Request body quyết định actor identity.
- Event publish trực tiếp giữa lúc transaction database chưa commit.
- Nhiều module/service cùng ghi một aggregate hoặc schema mà không có ownership.
- Exception bị catch rồi bỏ qua, hoặc mọi lỗi đều thành HTTP 500/400.

## 15. Tổng kết

Composition root chịu trách nhiệm lắp ghép; use case sở hữu transaction boundary; authentication adapter xác minh danh tính; application/domain policy quyết định quyền; domain bảo vệ invariant; adapters phân loại lỗi hạ tầng và chuyển lỗi sang giao thức phù hợp.

Review tốt cần có bằng chứng từ test: object graph khởi tạo đúng, state và outbox rollback cùng nhau, actor không có quyền không gây side effect, và lỗi application được ánh xạ đúng mà không làm lộ chi tiết nội bộ.

**Một boundary rõ ràng cho biết ai quyết định, ai thực thi và ai chuyển đổi kết quả.** Nếu một lớp đồng thời wiring dependency, mở transaction, tự cấp quyền và biến exception thành HTTP response, cần tách trách nhiệm trước khi hệ thống khó thay đổi hơn.
