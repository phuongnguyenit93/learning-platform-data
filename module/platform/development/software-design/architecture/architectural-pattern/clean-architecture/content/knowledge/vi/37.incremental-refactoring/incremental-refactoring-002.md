# Dùng characterization test để ghi nhận hành vi trước khi tách ranh giới

## 1. Vì sao cần ghi nhận hành vi trước khi refactor?

Trong hệ thống đã chạy lâu, hành vi thực tế thường nằm rải rác trong controller, service, ORM callback, query, transaction và tích hợp ngoài. Tài liệu có thể mô tả một quy tắc, nhưng người dùng và hệ thống khác đang phụ thuộc vào những gì chương trình thực sự làm.

**Characterization test** (kiểm thử ghi nhận hành vi) được viết để quan sát và cố định hành vi hiện tại trước khi thay đổi cấu trúc. Test trả lời: với đầu vào và trạng thái ban đầu cụ thể, hệ thống hiện trả kết quả gì, thay đổi dữ liệu nào và phát sinh tương tác nào?

Mục tiêu của bước này là tạo một lưới an toàn cho refactor:

- Phát hiện thay đổi ngoài ý muốn khi di chuyển logic giữa controller, service, domain và adapter.
- Làm lộ những quy tắc ngầm chưa có trong tài liệu.
- Ghi nhận các trường hợp biên và hành vi tương thích mà caller đang dựa vào.
- Cho phép tách từng boundary mà vẫn so sánh được hành vi trước và sau.

Characterization test không tự chứng minh hành vi hiện tại là đúng. Nó chứng minh rằng test đã mô tả đúng hành vi đang quan sát. Việc quyết định giữ, sửa hay loại bỏ một hành vi là bước đánh giá riêng.

## 2. Phân biệt characterization test với test kiểm tra đặc tả

| Loại test | Câu hỏi | Kỳ vọng đến từ đâu? |
| --- | --- | --- |
| Specification test | Hệ thống nên làm gì? | Yêu cầu nghiệp vụ hoặc acceptance criteria |
| Characterization test | Hệ thống đang làm gì? | Kết quả quan sát được từ phiên bản hiện tại |
| Regression test | Hành vi đã được xác nhận có bị hỏng không? | Contract đã được nhóm chấp nhận |
| Golden-master/approval test | Đầu ra lớn có thay đổi không? | Snapshot được review và phê duyệt |

Characterization test thường trở thành regression test sau khi nhóm xem xét và chấp nhận các hành vi cần giữ. Không nên biến mọi kết quả hiện tại thành đặc tả vĩnh viễn.

Ví dụ, nếu hệ thống hiện cho phép đăng ký một học phần đã đóng do lỗi kiểm tra ngày, test characterization có thể phát hiện điều đó. Nhóm cần phân loại:

- Hành vi đúng theo chính sách nhưng tài liệu thiếu: giữ lại và ghi rõ.
- Hành vi cũ caller đang phụ thuộc, dù không lý tưởng: đánh giá tương thích và lập kế hoạch thay đổi.
- Lỗi nghiệp vụ hoặc bảo mật: không đóng băng lỗi đó như contract; tạo test đặc tả cho hành vi đúng và sửa có chủ đích.

## 3. Chọn đúng ranh giới quan sát

Một test hữu ích quan sát những gì caller có thể thấy, không khóa vào chi tiết nội bộ sẽ bị thay đổi khi refactor.

Với một use case đăng ký học phần, các quan sát có thể gồm:

- Giá trị trả về hoặc mã lỗi.
- Enrollment được tạo hay không, với learner/course/status/ngày nào.
- Email xác nhận có được yêu cầu gửi hay không và gửi cho ai.
- Transaction commit/rollback hoặc trạng thái dữ liệu sau khi gọi.
- HTTP status và response body nếu contract API nằm trong phạm vi refactor.

Không nên assert rằng service gọi method private theo một thứ tự cụ thể, có đúng ba helper hay tạo một implementation class nhất định. Nếu refactor giữ nguyên kết quả quan sát được nhưng thay cấu trúc nội bộ, test vẫn phải pass.

Trước khi viết test, xác định phạm vi: test service/use case qua public API, test HTTP endpoint, hay test toàn luồng qua database và message system. Một test không cần bao phủ mọi tầng cùng lúc.

## 4. Ví dụ legacy: luồng đăng ký học phần

Giả sử ứng dụng có một service cũ trả về chuỗi trạng thái, truy cập repository, lấy ngày hệ thống và gửi email. Logic chưa được tách thành domain/use case/ports rõ ràng.

Hành vi quan sát hiện tại:

1. Không tìm thấy học phần → trả `COURSE_NOT_FOUND`.
2. Học phần đã đóng → trả `COURSE_CLOSED`.
3. Học viên đã đăng ký → trả `ALREADY_REGISTERED`.
4. Chưa hoàn thành tiên quyết → trả `PREREQUISITE_REQUIRED`.
5. Hợp lệ → lưu enrollment với ngày hiện tại, gửi email và trả `REGISTERED`.

Đây là ví dụ giả định để minh họa phương pháp. Khi làm trên hệ thống thật, phải lấy kết quả từ code đang chạy, dữ liệu fixture và contract hiện hành, không sao chép các giá trị trong ví dụ này một cách máy móc.

### 4.1. Dependency seams tối thiểu

Trong legacy code, có thể đã có interface repository hoặc mailer. Nếu chưa có, dùng test database, fake server hoặc một wrapper hẹp để quan sát hành vi. Thêm seam phục vụ test không đồng nghĩa đã hoàn tất refactor kiến trúc.

Các kiểu minh họa:

```java
// legacy/registration/LegacyCourse.java
package example.legacy.registration;

public record LegacyCourse(
        String id,
        boolean open,
        boolean prerequisitesMet) {}
```

```java
// legacy/registration/LegacyEnrollment.java
package example.legacy.registration;

import java.time.LocalDate;

public record LegacyEnrollment(
        String learnerId,
        String courseId,
        LocalDate registeredOn) {}
```

```java
// legacy/registration/LegacyCourseRepository.java
package example.legacy.registration;

import java.util.Optional;

public interface LegacyCourseRepository {
    Optional<LegacyCourse> find(String courseId);
}
```

```java
// legacy/registration/LegacyEnrollmentRepository.java
package example.legacy.registration;

public interface LegacyEnrollmentRepository {
    boolean exists(String learnerId, String courseId);
    void save(LegacyEnrollment enrollment);
}
```

```java
// legacy/registration/LegacyMailer.java
package example.legacy.registration;

public interface LegacyMailer {
    void sendRegistrationConfirmation(String learnerId, String courseId);
}
```

### 4.2. Service cũ cần được characterization

```java
// legacy/registration/LegacyRegistrationService.java
package example.legacy.registration;

import java.time.Clock;
import java.time.LocalDate;
import java.util.Objects;

public final class LegacyRegistrationService {
    private final LegacyCourseRepository courses;
    private final LegacyEnrollmentRepository enrollments;
    private final LegacyMailer mailer;
    private final Clock clock;

    public LegacyRegistrationService(
            LegacyCourseRepository courses,
            LegacyEnrollmentRepository enrollments,
            LegacyMailer mailer,
            Clock clock) {
        this.courses = Objects.requireNonNull(courses);
        this.enrollments = Objects.requireNonNull(enrollments);
        this.mailer = Objects.requireNonNull(mailer);
        this.clock = Objects.requireNonNull(clock);
    }

    public String register(String learnerId, String courseId) {
        var course = courses.find(courseId);
        if (course.isEmpty()) {
            return "COURSE_NOT_FOUND";
        }
        if (!course.get().open()) {
            return "COURSE_CLOSED";
        }
        if (enrollments.exists(learnerId, courseId)) {
            return "ALREADY_REGISTERED";
        }
        if (!course.get().prerequisitesMet()) {
            return "PREREQUISITE_REQUIRED";
        }

        enrollments.save(new LegacyEnrollment(
                learnerId, courseId, LocalDate.now(clock)));
        mailer.sendRegistrationConfirmation(learnerId, courseId);
        return "REGISTERED";
    }
}
```

Ví dụ đã truyền `Clock` qua constructor để test kiểm soát ngày. Nếu service thực tế gọi `LocalDate.now()` trực tiếp hoặc tự tạo repository/client, cần một seam tối thiểu (clock wrapper, constructor injection, test database hoặc HTTP stub) để quan sát mà không viết lại logic trước khi ghi nhận hành vi.

## 5. Tạo fixture xác định và fake để quan sát side effect

Fake giúp test điều khiển trạng thái ban đầu và quan sát thay đổi sau khi gọi service. Dữ liệu, ngày và ID phải cố định để test không phụ thuộc môi trường.

```java
// test/registration/InMemoryCourseRepository.java
package example.legacy.registration;

import java.util.HashMap;
import java.util.Map;
import java.util.Optional;

final class InMemoryCourseRepository implements LegacyCourseRepository {
    private final Map<String, LegacyCourse> courses = new HashMap<>();

    void add(LegacyCourse course) {
        courses.put(course.id(), course);
    }

    @Override
    public Optional<LegacyCourse> find(String courseId) {
        return Optional.ofNullable(courses.get(courseId));
    }
}
```

```java
// test/registration/InMemoryEnrollmentRepository.java
package example.legacy.registration;

import java.util.HashMap;
import java.util.Map;
import java.util.Optional;

final class InMemoryEnrollmentRepository implements LegacyEnrollmentRepository {
    private record Key(String learnerId, String courseId) {}
    private final Map<Key, LegacyEnrollment> rows = new HashMap<>();

    @Override
    public boolean exists(String learnerId, String courseId) {
        return rows.containsKey(new Key(learnerId, courseId));
    }

    @Override
    public void save(LegacyEnrollment enrollment) {
        rows.put(
                new Key(enrollment.learnerId(), enrollment.courseId()),
                enrollment);
    }

    Optional<LegacyEnrollment> find(String learnerId, String courseId) {
        return Optional.ofNullable(
                rows.get(new Key(learnerId, courseId)));
    }

    int size() {
        return rows.size();
    }
}
```

```java
// test/registration/RecordingMailer.java
package example.legacy.registration;

import java.util.ArrayList;
import java.util.List;

final class RecordingMailer implements LegacyMailer {
    record SentTo(String learnerId, String courseId) {}
    private final List<SentTo> sent = new ArrayList<>();

    @Override
    public void sendRegistrationConfirmation(
            String learnerId, String courseId) {
        sent.add(new SentTo(learnerId, courseId));
    }

    List<SentTo> sentMessages() {
        return List.copyOf(sent);
    }
}
```

Fake này chỉ mô phỏng hành vi cần cho service test. Nó không chứng minh SQL, transaction, unique constraint hoặc mail provider thật hoạt động đúng; các phần đó cần integration/contract test riêng.

## 6. Viết characterization tests cho hành vi đang có

Test dưới đây gọi public method của service cũ và assert kết quả cùng side effect. Không kiểm tra private method hoặc cấu trúc lớp.

```java
// test/registration/LegacyRegistrationCharacterizationTest.java
package example.legacy.registration;

import static org.junit.jupiter.api.Assertions.*;

import java.time.Clock;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class LegacyRegistrationCharacterizationTest {
    private static final Instant NOW =
            Instant.parse("2026-12-10T09:00:00Z");

    private InMemoryCourseRepository courses;
    private InMemoryEnrollmentRepository enrollments;
    private RecordingMailer mailer;
    private LegacyRegistrationService service;

    @BeforeEach
    void setUp() {
        courses = new InMemoryCourseRepository();
        enrollments = new InMemoryEnrollmentRepository();
        mailer = new RecordingMailer();
        service = new LegacyRegistrationService(
                courses,
                enrollments,
                mailer,
                Clock.fixed(NOW, ZoneOffset.UTC));
    }

    @Test
    void successfulRegistrationPersistsAndSendsConfirmation() {
        courses.add(new LegacyCourse("course-42", true, true));

        String result = service.register("learner-7", "course-42");

        assertEquals("REGISTERED", result);
        var saved = enrollments.find("learner-7", "course-42").orElseThrow();
        assertEquals(LocalDate.of(2026, 12, 10), saved.registeredOn());
        assertEquals(1, enrollments.size());
        assertEquals(
                java.util.List.of(
                        new RecordingMailer.SentTo("learner-7", "course-42")),
                mailer.sentMessages());
    }

    @Test
    void missingCourseReturnsCurrentErrorWithoutSideEffects() {
        String result = service.register("learner-7", "missing");

        assertEquals("COURSE_NOT_FOUND", result);
        assertEquals(0, enrollments.size());
        assertTrue(mailer.sentMessages().isEmpty());
    }

    @Test
    void closedCourseIsRejectedBeforeEnrollment() {
        courses.add(new LegacyCourse("course-42", false, true));

        String result = service.register("learner-7", "course-42");

        assertEquals("COURSE_CLOSED", result);
        assertEquals(0, enrollments.size());
        assertTrue(mailer.sentMessages().isEmpty());
    }

    @Test
    void duplicateRegistrationDoesNotCreateAnotherRowOrEmail() {
        courses.add(new LegacyCourse("course-42", true, true));
        enrollments.save(new LegacyEnrollment(
                "learner-7", "course-42", LocalDate.of(2026, 12, 1)));

        String result = service.register("learner-7", "course-42");

        assertEquals("ALREADY_REGISTERED", result);
        assertEquals(1, enrollments.size());
        assertTrue(mailer.sentMessages().isEmpty());
    }

    @Test
    void missingPrerequisiteReturnsCurrentErrorWithoutSideEffects() {
        courses.add(new LegacyCourse("course-42", true, false));

        String result = service.register("learner-7", "course-42");

        assertEquals("PREREQUISITE_REQUIRED", result);
        assertEquals(0, enrollments.size());
        assertTrue(mailer.sentMessages().isEmpty());
    }
}
```

Các test này ghi nhận thứ tự ưu tiên hiện tại: course tồn tại, course mở, kiểm tra trùng, rồi kiểm tra tiên quyết. Nếu service cũ có thứ tự khác và caller quan sát được mã lỗi khác khi nhiều điều kiện cùng sai, hãy viết test cho trường hợp đó. Đừng tự sắp lại thứ tự theo điều bạn nghĩ hợp lý trước khi ghi nhận hành vi.

## 7. Bao phủ hành vi quan sát được, không chạy theo coverage

Characterization suite nên ưu tiên những nhánh có ảnh hưởng tới caller và dữ liệu:

| Nhóm | Ví dụ đầu vào | Điều cần ghi nhận |
| --- | --- | --- |
| Thành công | Học phần mở, chưa đăng ký, đủ tiên quyết | Mã kết quả, enrollment, ngày, email |
| Không tìm thấy | Course ID không tồn tại | Mã lỗi, không ghi dữ liệu |
| Trạng thái | Học phần đóng | Mã lỗi và side effect |
| Trùng lặp | Enrollment đã tồn tại | Có tạo thêm row/email không |
| Điều kiện | Thiếu tiên quyết | Mã lỗi và dữ liệu sau gọi |
| Biên thời gian | Đăng ký đúng thời điểm đóng/mở | Mốc thời gian và timezone |
| Dữ liệu bất thường | ID rỗng, trạng thái null, dữ liệu cũ | Exception/response hiện tại |
| Tích hợp lỗi | Mail timeout, database lỗi | Transaction và lỗi trả về |

Coverage chỉ cho biết dòng/nhánh đã chạy, không cho biết test có assert điều caller quan tâm hay không. Một test gọi service rồi chỉ assert `result != null` có thể đạt coverage nhưng không bảo vệ contract.

Với API, bổ sung test qua HTTP boundary để ghi nhận status code, response schema, headers và error format nếu đó là phần đang refactor. Với repository phức tạp, dùng database test để quan sát query, constraint và transaction thật.

## 8. Golden master và snapshot: dùng có chọn lọc

Khi đầu ra lớn hoặc khó liệt kê từng field (báo cáo, JSON phức tạp, bảng tính), có thể lưu snapshot/golden master để so sánh:

```java
String actual = reportExporter.export(reportInput);

assertEquals(
        Files.readString(Path.of("src/test/resources/report-approved.json")),
        actual);
```

Snapshot chỉ hữu ích khi dữ liệu đầu vào xác định và khác biệt được review. Trước khi so sánh cần chuẩn hóa những phần không có ý nghĩa nghiệp vụ như thứ tự key JSON, whitespace, generated timestamp hoặc ID ngẫu nhiên. Không xóa khác biệt có ý nghĩa chỉ để test pass.

Khi snapshot thay đổi, review diff và trả lời:

1. Đây là thay đổi cấu trúc nội bộ không ảnh hưởng contract?
2. Đây là thay đổi hành vi được yêu cầu và đã được phê duyệt?
3. Hay là regression do refactor?

Không tự động cập nhật snapshot hàng loạt. Việc approve snapshot phải là quyết định có review, không phải thao tác dọn test đỏ.

## 9. Kiểm soát nondeterminism trong legacy system

Các nguồn không xác định thường làm characterization test chập chờn:

- Thời gian hiện tại và timezone máy chạy.
- UUID/random number.
- Thứ tự trả về từ query không có ORDER BY.
- Dữ liệu dùng chung giữa test hoặc database không được reset.
- Mạng, retry, queue và lịch chạy background job.

Ưu tiên truyền `Clock`, ID generator hoặc nguồn dữ liệu qua seam nếu có thể. Nếu chưa thể sửa production code, dùng fixture cố định, test database riêng, fake HTTP server và assertion không phụ thuộc thứ tự khi thứ tự không thuộc contract.

Không stub một dependency theo cách làm mất hành vi đang cần ghi nhận. Ví dụ, nếu mục tiêu là kiểm tra repository query, thay repository bằng fake sẽ che giấu lỗi SQL. Hãy chọn harness đúng với ranh giới cần quan sát.

## 10. Ghi nhận quirks và phân loại hành vi trước khi tách lớp

Sau khi test chạy trên phiên bản cũ, lập bảng kết quả:

| Hành vi quan sát | Phân loại | Quyết định |
| --- | --- | --- |
| Mã lỗi `COURSE_CLOSED` được API trả về | Contract được caller dùng | Giữ khi refactor |
| Email chỉ gửi sau khi enrollment lưu thành công | Side effect quan trọng | Giữ và test thứ tự/transaction |
| Timestamp lấy theo timezone máy chủ | Hành vi hiện tại nhưng không rõ chủ đích | Xác minh yêu cầu; có thể cần migration có kiểm soát |
| Cho phép đăng ký khi thiếu tiên quyết do lỗi | Defect | Không đóng băng như contract; viết test cho quy tắc đúng và sửa riêng |
| Danh sách trả về không ổn định vì thiếu sort | Hành vi không được bảo đảm | Không assert thứ tự nếu caller không dựa vào nó; quyết định contract mới nếu cần |

Nên tách ba nhóm: **behavior to preserve**, **behavior to change intentionally**, và **incidental behavior**. Test bảo vệ nhóm đầu; nhóm hai cần test đặc tả mới và thay đổi được review; nhóm ba không nên khóa vào nếu không có caller phụ thuộc.

## 11. Dùng characterization tests để tách ranh giới từng bước

Khi suite mô tả đủ hành vi cần giữ, refactor theo lát nhỏ:

1. Chạy test trên code cũ và lưu kết quả xanh làm baseline.
2. Tạo seam cho dependency đang cản trở test (Clock, repository, gateway) nếu cần.
3. Trích quy tắc thuần vào domain object/policy mà không đổi kết quả.
4. Đưa điều phối vào use case; giữ controller chỉ chuyển request và response.
5. Định nghĩa output port trong application cho dependency ngoài.
6. Di chuyển implementation sang adapter và nối qua composition root.
7. Chạy lại cùng characterization suite sau mỗi lát thay đổi.
8. Thêm specification test riêng khi muốn sửa một hành vi cũ đã xác định là defect.
9. Xóa test/harness tạm chỉ khi contract mới đã có test thay thế và không còn caller phụ thuộc.

Ví dụ sau khi tách, `LegacyRegistrationService.register` có thể trở thành `RegisterCourseUseCase.execute`. Các test ban đầu nên được chuyển dần sang test use case hoặc API contract tests, nhưng giữ nguyên assertion về kết quả và side effect. Không cần giữ nguyên tên method hay cấu trúc cũ.

### 11.1. So sánh hành vi trước và sau

Một cách kiểm tra mạnh là chạy cùng bộ input/fixture qua implementation cũ và mới trong môi trường test:

```java
var before = legacyService.register(learnerId, courseId);
var after = newUseCase.execute(command);

assertEquals(mapLegacyResult(before), mapNewResult(after));
assertEquals(legacyRepository.snapshot(), newRepository.snapshot());
assertEquals(legacyMailer.sentMessages(), newMailer.sentMessages());
```

Đây là ý tưởng differential testing; chỉ dùng khi có thể chạy hai implementation độc lập với fixture tương đương. Không chia sẻ mutable database state giữa hai lần chạy. Hàm map kết quả phải chuẩn hóa những khác biệt không thuộc contract, không được che giấu sai lệch nghiệp vụ.

## 12. Anti-pattern và checklist thực hành

| Anti-pattern | Vì sao nguy hiểm | Cách sửa |
| --- | --- | --- |
| Viết test theo hành vi mong muốn thay vì quan sát code cũ | Test không mô tả baseline | Chạy harness trên implementation hiện tại |
| Khóa mọi bug thành contract | Làm refactor giữ lại lỗi | Phân loại defect và viết specification test mới |
| Assert private method/call order nội bộ | Test vỡ khi đổi cấu trúc | Assert output, state và side effect công khai |
| Chỉ kiểm tra status/result chung chung | Bỏ sót thay đổi dữ liệu hoặc email | Assert đầy đủ quan sát quan trọng |
| Dùng fake khi cần kiểm tra SQL | Che giấu lỗi persistence | Integration test với database |
| Snapshot chứa timestamp/random data | Test chập chờn | Cố định nguồn hoặc normalize đúng phạm vi |
| Cập nhật snapshot để làm CI xanh | Hợp thức hóa regression | Review diff và phê duyệt có chủ đích |
| Refactor quá nhiều trước khi chạy lại test | Khó tìm thay đổi gây lỗi | Chia lát nhỏ và chạy suite sau từng bước |

Checklist trước khi tách boundary:

- [ ] Đã xác định caller và contract nằm trong phạm vi thay đổi.
- [ ] Có test cho success, lỗi, biên và side effect quan trọng.
- [ ] Fixture, clock, ID và dữ liệu có thể tái lập.
- [ ] Test quan sát qua public boundary, không khóa implementation.
- [ ] Hành vi cũ đã được phân loại: giữ, thay đổi có chủ đích, hoặc incidental.
- [ ] Có integration test cho database/protocol nếu fake không đại diện được.
- [ ] Có thể chạy lại cùng suite sau mỗi bước refactor.

## 13. Kết luận

Characterization test giúp ghi lại hành vi thật của legacy system trước khi thay đổi cấu trúc. Nó bảo vệ contract quan sát được như kết quả, dữ liệu, lỗi và side effect; đồng thời làm lộ các quy tắc ngầm để nhóm quyết định hành vi nào cần giữ và hành vi nào phải sửa.

Hãy tạo fixture xác định, chọn đúng test harness cho boundary cần quan sát, assert kết quả bên ngoài và refactor từng lát nhỏ. Không biến mọi bug hoặc chi tiết ngẫu nhiên thành contract. Khi cần sửa hành vi, thêm specification test cho kết quả mong muốn và thực hiện thay đổi có chủ đích. Nhờ vậy, việc tách domain, use case, ports và adapters có thể diễn ra dần dần mà vẫn kiểm soát được rủi ro.

**Câu hỏi tự đánh giá:** Trước khi chuyển một quy tắc từ service cũ sang domain hoặc use case mới, test nào chứng minh được hệ thống đang phản hồi ra sao, và hành vi nào nhóm thực sự cam kết giữ? Nếu trả lời được bằng fixture và assertion có thể chạy lại, bạn đã có baseline đáng tin cậy để refactor.
