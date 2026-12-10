# Tiến hóa input port, output port và adapter với thay đổi có kiểm soát

## 1. Vì sao phải tiến hóa contract có kiểm soát?

Trong Clean Architecture, input port mô tả cách bên ngoài yêu cầu application thực hiện use case; output port mô tả điều use case cần từ hạ tầng; adapter chuyển đổi giao thức hoặc mô hình dữ liệu bên ngoài sang contract bên trong.

Khi nghiệp vụ phát triển, các contract này cũng thay đổi. Ví dụ, use case đăng ký khóa học ban đầu chỉ cần mã người học và mã lớp. Sau đó sản phẩm bổ sung tùy chọn đưa người học vào danh sách chờ nếu lớp đã đầy. Một yêu cầu khác cần tìm kiếm đăng ký theo trạng thái và phân trang.

Nếu sửa trực tiếp mọi interface, caller, fake, adapter và test cùng lúc, thay đổi nhỏ có thể tạo migration lớn. Nếu thêm field tùy tiện vào domain hoặc để HTTP/JPA type đi vào application, Dependency Rule bị phá.

Mục tiêu của tiến hóa có kiểm soát:
- Giữ consumer cũ hoạt động trong thời gian chuyển đổi.
- Mở rộng contract theo nhu cầu use case, không theo API của framework.
- Cô lập khác biệt của hệ thống cũ trong adapter.
- Triển khai consumer/adapter mới theo từng bước có thể rollback.
- Xóa contract cũ chỉ sau khi có bằng chứng không còn consumer.

## 2. Xác định contract nào đang thay đổi

Trước khi sửa code, xác định owner và consumer của từng contract:

| Contract | Owner | Consumer/implementation thường gặp |
| --- | --- | --- |
| Input port | Application | REST controller, message consumer, batch job |
| Output port | Application | Persistence, payment, catalog, messaging adapter |
| HTTP DTO/schema | Inbound web adapter/API owner | Web/mobile clients, partner integrations |
| Persistence model/schema | Persistence adapter/data owner | ORM, database, migration |
| Event schema | Producer và consumer theo thỏa thuận | Message broker, các service subscribers |

Một thay đổi có thể tương thích ở boundary này nhưng phá boundary khác. Ví dụ thêm field JSON optional có thể tương thích với client HTTP cũ nếu client bỏ qua field lạ; nhưng thêm component vào Java record có thể làm mã nguồn gọi constructor cũ không compile.

Không đánh giá compatibility chỉ dựa trên việc code hiện tại build thành công. Hãy xét source compatibility, binary compatibility, wire compatibility, semantic compatibility và data compatibility.

## 3. Các mức tương thích cần xem xét

| Loại | Câu hỏi | Ví dụ thay đổi có rủi ro |
| --- | --- | --- |
| Source | Consumer có compile lại được không? | Thêm abstract method vào interface |
| Binary | Consumer đã compile có chạy với thư viện mới không? | Xóa/đổi method signature hoặc constructor |
| Wire | Client cũ có parse payload mới không? | Đổi tên field, đổi kiểu hoặc enum value |
| Semantic | Cùng request có còn cùng ý nghĩa không? | Đổi mặc định từ từ chối sang tự động ghi danh |
| Data | Dữ liệu cũ có đọc được sau migration không? | Đổi enum/code hoặc xóa column trước khi backfill |

Thay đổi được xem là an toàn khi đã xác định rõ consumer và bảo đảm các mức tương thích cần thiết. Một thay đổi additive không tự động an toàn: thêm enum value có thể làm consumer dùng exhaustive switch bị lỗi; thêm response field có thể làm client strict schema từ chối payload.

## 4. Tiến hóa input port: thêm lựa chọn mà giữ hành vi cũ

Giả sử input port hiện tại là:

~~~java
public interface EnrollStudentUseCase {
    EnrollmentResult execute(EnrollStudentCommand command);
}
~~~

Không cần đổi method signature nếu có thể mở rộng command mà giữ constructor cũ. Dùng immutable class thay vì record khi cần duy trì constructor descriptor cho caller Java hiện hữu:

~~~java
// EnrollStudentCommand.java
import java.util.Objects;
import java.util.UUID;

public final class EnrollStudentCommand {
    private final UUID studentId;
    private final UUID courseId;
    private final boolean allowWaitlist;

    // Giữ constructor cũ để consumer hiện tại tiếp tục compile/chạy.
    public EnrollStudentCommand(UUID studentId, UUID courseId) {
        this(studentId, courseId, false);
    }

    public EnrollStudentCommand(
        UUID studentId,
        UUID courseId,
        boolean allowWaitlist
    ) {
        this.studentId = Objects.requireNonNull(studentId);
        this.courseId = Objects.requireNonNull(courseId);
        this.allowWaitlist = allowWaitlist;
    }

    public UUID studentId() { return studentId; }
    public UUID courseId() { return courseId; }
    public boolean allowWaitlist() { return allowWaitlist; }
}
~~~

Constructor hai tham số giữ mặc định nghiệp vụ cũ: không tự động đưa vào waitlist. Constructor mới cho caller đã nâng cấp truyền lựa chọn rõ ràng.

Chiến lược này giả định command hiện tại đã là class có constructor hai tham số. Nếu contract hiện tại là Java record, đổi record thành class không phải thay đổi binary-compatible; hãy giữ record cũ và tạo command/port phiên bản mới, hoặc lên kế hoạch breaking release.

Use case có thể xử lý lựa chọn mới mà không đưa HTTP hoặc framework vào application:

~~~java
public EnrollmentResult execute(EnrollStudentCommand command) {
    return transactions.required(() -> {
        CourseCapacity capacity = courses.findCapacity(command.courseId());

        if (!capacity.hasSeat()) {
            if (command.allowWaitlist()) {
                UUID entryId = waitlist.add(
                    command.studentId(), command.courseId()
                );
                return EnrollmentResult.waitlisted(entryId);
            }
            throw new CourseFullException();
        }

        Enrollment enrollment =
            Enrollment.start(command.studentId(), command.courseId());
        enrollments.save(enrollment);
        return EnrollmentResult.enrolled(enrollment.id());
    });
}
~~~

Các kiểu được use case sử dụng là contract application, ví dụ:

~~~java
public record CourseCapacity(boolean hasSeat) {}

public interface CourseCapacityPort {
    CourseCapacity findCapacity(UUID courseId);
}

public interface WaitlistPort {
    UUID add(UUID studentId, UUID courseId);
}

public record EnrollmentResult(Status status, UUID referenceId) {
    public enum Status { ENROLLED, WAITLISTED }

    public static EnrollmentResult enrolled(UUID id) {
        return new EnrollmentResult(Status.ENROLLED, id);
    }

    public static EnrollmentResult waitlisted(UUID id) {
        return new EnrollmentResult(Status.WAITLISTED, id);
    }
}
~~~

Đặt mỗi public top-level type trong file riêng dưới application; các ví dụ trên rút gọn để tập trung vào contract.

Nếu yêu cầu mới làm thay đổi ý nghĩa nghiệp vụ đáng kể hoặc tạo workflow khác, tạo input port/use case mới thường rõ hơn việc thêm nhiều boolean vào command hiện tại. Ví dụ `JoinCourseWaitlistUseCase` có thể có authorization, policy và kết quả riêng.

Lưu ý: giữ constructor cũ giúp tương thích source/binary cho caller Java dùng constructor đó, nhưng không đảm bảo mọi dạng serialization hoặc framework binding tương thích. Kiểm tra riêng các boundary thực tế.

## 5. Tiến hóa output port: tránh phá mọi adapter hiện có

Output port cũ có thể chỉ hỗ trợ thao tác aggregate:

~~~java
public interface EnrollmentRepository {
    Optional<Enrollment> findById(UUID id);
    void save(Enrollment enrollment);
}
~~~

Một yêu cầu mới cần màn hình quản trị tìm kiếm đăng ký theo trạng thái và phân trang. Thêm abstract method vào `EnrollmentRepository` sẽ buộc mọi adapter, fake và test implement method mới, dù một số implementation không phục vụ truy vấn đó.

Nếu truy vấn là một capability khác, tạo port riêng do application sở hữu:

~~~java
public interface EnrollmentSearchPort {
    PageSlice<EnrollmentSummary> search(
        EnrollmentFilter filter,
        EnrollmentPageRequest page
    );
}

public record EnrollmentFilter(
    UUID studentId,
    Enrollment.Status status
) {}

public record EnrollmentPageRequest(int page, int size) {
    public EnrollmentPageRequest {
        if (page < 0 || size < 1 || size > 200) {
            throw new IllegalArgumentException("INVALID_PAGE_REQUEST");
        }
    }
}

public record EnrollmentSummary(
    UUID id,
    UUID studentId,
    UUID courseId,
    Enrollment.Status status
) {}

public record PageSlice<T>(
    List<T> items,
    int page,
    int size,
    long totalItems
) {}
~~~

Các type trên thuộc application và cần import java.util.List, java.util.UUID cùng domain Enrollment. Trong codebase thực tế, có thể gom chúng vào package query model nhưng không dùng kiểu Page/Pageable của Spring làm public port.

Adapter mới triển khai port tìm kiếm. Repository cũ vẫn giữ contract ghi/đọc aggregate. Cách này tuân theo Interface Segregation: consumer chỉ phụ thuộc capability nó cần.

Không đưa `Pageable`, `Page`, `Specification` của Spring Data vào output port. Application định nghĩa pagination semantics trung lập; adapter ánh xạ sang API của persistence technology.

Nếu mọi implementation thực sự phải hỗ trợ cùng một capability, thêm method có thể hợp lý. Hãy quyết định dựa trên contract và ownership, không dùng quy tắc máy móc “không bao giờ sửa interface”.

## 6. Adapter là lớp chuyển đổi, không phải nơi quyết định policy

Giả sử hệ thống Catalog cũ trả trạng thái chuỗi `OPEN`, `FULL` hoặc `PAUSED`, trong khi application cần một kiểu kết quả ổn định:

~~~java
public enum CourseAvailability {
    OPEN, FULL, CLOSED
}

public interface CourseAvailabilityPort {
    CourseAvailability find(UUID courseId);
}
~~~

CourseAvailability và CourseAvailabilityPort là các type application, đặt trong file riêng và không import kiểu của Catalog client.

Legacy client contract và response là type của adapter:

~~~java
interface LegacyCatalogClient {
    LegacyCourseResponse fetch(UUID courseId);
}

record LegacyCourseResponse(String status) {}

final class CatalogContractException extends RuntimeException {
    CatalogContractException(String message) {
        super(message);
    }
}
~~~

Adapter cô lập client cũ và ánh xạ dữ liệu:

~~~java
public final class LegacyCatalogAdapter implements CourseAvailabilityPort {
    private final LegacyCatalogClient client;

    public LegacyCatalogAdapter(LegacyCatalogClient client) {
        this.client = client;
    }

    @Override
    public CourseAvailability find(UUID courseId) {
        LegacyCourseResponse response = client.fetch(courseId);

        return switch (response.status()) {
            case "OPEN" -> CourseAvailability.OPEN;
            case "FULL" -> CourseAvailability.FULL;
            case "PAUSED", "CLOSED" -> CourseAvailability.CLOSED;
            default -> throw new CatalogContractException(
                "UNKNOWN_CATALOG_STATUS: " + response.status()
            );
        };
    }
}
~~~

Application không biết tên class cũ, JSON property hay HTTP client. Adapter chịu trách nhiệm mapping và báo lỗi contract khi gặp trạng thái không thể hiểu.

Không tùy tiện ánh xạ giá trị lạ thành OPEN hoặc CLOSED nếu có thể gây sai nghiệp vụ. Với event/response có thể được mở rộng độc lập, hãy định nghĩa rõ chính sách unknown value: reject, ignore, quarantine hoặc map sang trạng thái an toàn theo yêu cầu nghiệp vụ.

## 7. Thay adapter mà không thay use case

Một output port có thể có nhiều adapter triển khai cùng contract:
- Adapter gọi API cũ.
- Adapter gọi API mới.
- Adapter đọc projection/cache.
- Fake dùng trong unit test.

Composition root chọn implementation. Ví dụ cấu hình chuyển từ Catalog API v1 sang v2:

~~~java
@Configuration
class CatalogAdapterConfiguration {
    @Bean
    CourseAvailabilityPort courseAvailabilityPort(
        CatalogV2Client client,
        @Value("${catalog.adapter:v1}") String adapterVersion,
        LegacyCatalogClient legacyClient
    ) {
        if ("v2".equals(adapterVersion)) {
            return new CatalogV2Adapter(client);
        }
        return new LegacyCatalogAdapter(legacyClient);
    }
}
~~~

Use case chỉ phụ thuộc CourseAvailabilityPort. Việc chọn adapter là cấu hình triển khai, không phải nhánh if trong domain.

Adapter v2 cũng chuyển response ngoài thành kiểu của application:

~~~java
record CatalogV2Response(boolean enrollmentEnabled, boolean full) {}

interface CatalogV2Client {
    CatalogV2Response fetchAvailability(UUID courseId);
}

final class CatalogV2Adapter implements CourseAvailabilityPort {
    private final CatalogV2Client client;

    CatalogV2Adapter(CatalogV2Client client) {
        this.client = client;
    }

    @Override
    public CourseAvailability find(UUID courseId) {
        CatalogV2Response response = client.fetchAvailability(courseId);
        if (!response.enrollmentEnabled()) return CourseAvailability.CLOSED;
        return response.full()
            ? CourseAvailability.FULL
            : CourseAvailability.OPEN;
    }
}
~~~

Với thay đổi đọc dữ liệu, có thể chạy shadow comparison để so kết quả adapter cũ/mới trước khi chuyển traffic. Với thao tác ghi, không dual-write sang hai hệ thống tùy tiện: có thể tạo duplicate hoặc trạng thái lệch. Nếu cần chuyển dữ liệu ghi, thiết kế idempotency, outbox, reconciliation và quyền sở hữu nguồn dữ liệu trước.

## 8. Quy trình Expand – Migrate – Contract

Một migration an toàn thường có ba pha:

### Expand

- Thêm port hoặc capability mới mà consumer cũ chưa cần dùng.
- Thêm adapter mới và mapping tương thích.
- Mở rộng schema/API theo cách consumer cũ vẫn đọc được.
- Giữ default có cùng semantics cũ.
- Thêm metrics/log để biết consumer nào đang dùng contract cũ.

### Migrate

- Chuyển từng caller sang input port/DTO mới.
- Chuyển adapter hoặc route traffic qua composition root.
- Chạy contract tests với provider và consumer.
- So sánh kết quả cũ/mới khi có thể.
- Theo dõi lỗi, latency, retry và dữ liệu sai lệch.

### Contract

- Xác nhận không còn consumer dùng method/field/adapter cũ.
- Đợi hết thời gian tương thích đã công bố.
- Xóa contract cũ, code mapping cũ và configuration flag.
- Xóa column/event field cũ sau khi dữ liệu đã backfill và consumer đã chuyển.
- Giữ lại migration/rollback notes cần thiết.

Không xóa code cũ ngay khi code mới vừa merge. Thời điểm contract cần dựa trên telemetry, version support policy và khả năng rollback.

## 9. Kiểm thử compatibility của input port

Test bảo đảm constructor cũ giữ mặc định cũ:

~~~java
@Test
void legacyCommandKeepsWaitlistDisabled() {
    var command = new EnrollStudentCommand(studentId, courseId);

    assertFalse(command.allowWaitlist());
}

@Test
void newCommandCanExplicitlyEnableWaitlist() {
    var command = new EnrollStudentCommand(studentId, courseId, true);

    assertTrue(command.allowWaitlist());
}
~~~

Test use case cho cả hai đường:

~~~java
@Test
void fullCourseStillRejectsLegacyCommand() {
    var useCase = newEnrollStudentUseCase(fullCourse(), fakeWaitlist());

    assertThrows(
        CourseFullException.class,
        () -> useCase.execute(new EnrollStudentCommand(studentId, courseId))
    );
}

@Test
void fullCourseAddsStudentWhenWaitlistIsRequested() {
    var waitlist = new FakeWaitlist();
    var useCase = newEnrollStudentUseCase(fullCourse(), waitlist);

    var result = useCase.execute(
        new EnrollStudentCommand(studentId, courseId, true)
    );

    assertEquals(EnrollmentResult.Status.WAITLISTED, result.status());
    assertTrue(waitlist.contains(studentId, courseId));
}
~~~

Các helper newEnrollStudentUseCase, fullCourse và fake là fixture test. Quan trọng là test chứng minh caller cũ giữ hành vi cũ, caller mới nhận capability mới, và default không âm thầm thay đổi policy.

## 10. Contract test cho output port và adapter

Một contract suite có thể chạy với nhiều implementation của cùng port:

~~~java
// Các test subclass kế thừa contract này và cung cấp adapter/fixture riêng.
abstract class CourseAvailabilityContract {
    protected final UUID courseId =
        UUID.fromString("10000000-0000-0000-0000-000000000001");

    protected abstract CourseAvailabilityPort adapter();
    protected abstract void givenCourseStatus(String status);

    @Test
    void mapsOpenCourse() {
        givenCourseStatus("OPEN");
        assertEquals(CourseAvailability.OPEN, adapter().find(courseId));
    }

    @Test
    void mapsFullCourse() {
        givenCourseStatus("FULL");
        assertEquals(CourseAvailability.FULL, adapter().find(courseId));
    }

    @Test
    void rejectsUnknownStatus() {
        givenCourseStatus("MYSTERY");
        assertThrows(
            CatalogContractException.class,
            () -> adapter().find(courseId)
        );
    }
}
~~~

Tạo test subclass cho LegacyCatalogAdapter và CatalogV2Adapter, cung cấp fixture riêng nhưng chạy cùng contract. Nếu semantics của hai provider khác nhau, tách contract phần chung và ghi rõ khác biệt có chủ đích.

Test source cần import UUID, JUnit 5 @Test/assertions và các type của application port. Dùng courseId cố định trong base contract để mọi adapter chạy cùng input.

Ví dụ subclass cung cấp adapter đã cấu hình và một fake client có thể điều khiển response:

~~~java
class LegacyCatalogAdapterTest extends CourseAvailabilityContract {
    private final FakeLegacyCatalogClient client =
        new FakeLegacyCatalogClient();
    private final CourseAvailabilityPort adapter =
        new LegacyCatalogAdapter(client);

    @Override
    protected CourseAvailabilityPort adapter() {
        return adapter;
    }

    @Override
    protected void givenCourseStatus(String status) {
        client.setResponse(new LegacyCourseResponse(status));
    }
}
~~~

Fake transport client:

~~~java
final class FakeLegacyCatalogClient implements LegacyCatalogClient {
    private LegacyCourseResponse response;

    void setResponse(LegacyCourseResponse response) {
        this.response = response;
    }

    @Override
    public LegacyCourseResponse fetch(UUID courseId) {
        return response;
    }
}
~~~

Trong contract test, courseId là UUID fixture cố định; FakeLegacyCatalogClient chỉ mô phỏng transport response, không chứa policy nghiệp vụ.

Adapter integration tests cần xác minh:
- Request path/header/authentication đúng.
- Timeout, retry và error mapping đúng policy.
- Field optional hoặc enum mới được xử lý theo contract.
- Database adapter giữ mapping, transaction và constraint.
- Không để framework response/ORM entity thoát qua port.

## 11. Kiểm thử kiến trúc và rollout

Architecture tests ngăn port bị phụ thuộc ngược vào adapter/framework:

~~~java
@ArchTest
static final ArchRule application_must_not_depend_on_adapters =
    noClasses()
        .that().resideInAPackage("..application..")
        .should().dependOnClassesThat()
        .resideInAnyPackage(
            "..adapter..",
            "org.springframework..",
            "jakarta.persistence.."
        );
~~~

Có thể thêm rule bảo đảm:
- Adapter phụ thuộc application port, không đảo chiều.
- Domain không import HTTP, messaging, ORM hoặc SDK.
- Không có dependency cycle giữa package boundary.
- DTO transport không được dùng trong domain/application.

Trong rollout production, quan sát số request dùng API version cũ, số message schema cũ, tỷ lệ lỗi mapping, retry và dead-letter queue. Feature flag giúp chuyển adapter có kiểm soát nhưng phải có owner, thời hạn và kế hoạch xóa; đừng để flag trở thành nhánh vĩnh viễn.

## 12. Anti-pattern và checklist

| Anti-pattern | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Thêm abstract method vào port lớn | Mọi adapter/fake phải sửa cùng lúc | Tách capability thành port riêng khi có ownership khác |
| Đổi constructor/signature mà không giữ compatibility | Consumer Java cũ không compile/chạy | Giữ overload hoặc version contract rõ |
| Thêm field nhưng đổi default | Hành vi cũ âm thầm thay đổi | Giữ default cũ, test semantic compatibility |
| Đưa DTO/framework type vào port | Application phụ thuộc adapter | Dùng application-owned model |
| Adapter chứa business policy | Nhiều adapter cho kết quả nghiệp vụ khác nhau | Policy ở domain/application |
| Map unknown enum thành giá trị thành công | Dữ liệu sai được chấp nhận | Reject/quarantine theo contract |
| Chạy dual-write không có idempotency | Duplicate và data divergence | Outbox, idempotency, reconciliation |
| Xóa API cũ ngay sau deploy | Consumer chưa nâng cấp bị lỗi | Expand–Migrate–Contract |
| Giữ version flag mãi mãi | Tăng nhánh code và chi phí bảo trì | Telemetry và deadline removal |

Checklist trước khi merge:
- Ai sở hữu port và ai đang tiêu thụ nó?
- Thay đổi ảnh hưởng source, binary, wire, semantic hay data compatibility?
- Default mới có giữ hành vi cũ?
- Capability mới có nên là port riêng?
- Adapter có cô lập API/schema cũ và mapping unknown values?
- Composition root có thể chọn adapter cũ/mới?
- Có contract tests chạy trên mọi implementation?
- Có test cho consumer cũ và consumer mới?
- Có telemetry xác nhận consumer cũ đã rời đi?
- Có kế hoạch rollback và thời điểm xóa compatibility code?

## 13. Tổng kết

Input port, output port và adapter là contract có owner và consumer cụ thể. Tiến hóa chúng cần giữ rõ semantics, compatibility và trách nhiệm mapping. Input command có thể được mở rộng additive với default giữ hành vi cũ; capability mới có thể được tách thành output port riêng; adapter có thể chuyển đổi API cũ/mới mà không làm use case biết chi tiết hạ tầng.

Thực hiện migration theo Expand–Migrate–Contract: mở rộng contract, chuyển từng consumer, quan sát bằng chứng sử dụng rồi mới xóa đường cũ. Dùng unit, contract, adapter integration và architecture tests để kiểm soát cả hành vi lẫn dependency direction.

**Thay đổi có kiểm soát nghĩa là mỗi bước đều biết consumer nào bị ảnh hưởng, hành vi cũ được giữ ra sao và bằng chứng nào cho phép loại bỏ compatibility path.**
