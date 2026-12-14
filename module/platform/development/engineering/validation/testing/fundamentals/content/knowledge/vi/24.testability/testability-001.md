# Khả năng kiểm thử (testability) và liên hệ với thiết kế phần mềm

Một chức năng đăng ký lớp có thể hoạt động đúng trong lần thử đầu tiên, nhưng rất khó kiểm tra khi xảy ra lỗi: trạng thái nằm rải rác trong nhiều service, thời gian lấy trực tiếp từ đồng hồ hệ điều hành, kết quả phụ thuộc vào một dịch vụ bên ngoài, và log chỉ ghi “request failed”. Người kiểm thử không thể chủ động tạo tình huống hết hạn, không quan sát được vì sao request bị từ chối, và không thể chạy lại cùng một dữ liệu để xác nhận bản sửa. Vấn đề không chỉ nằm ở test case; cách phần mềm được thiết kế đang làm cho hành vi khó kiểm chứng.

**Testability (khả năng kiểm thử)** là mức độ dễ dàng mà một hệ thống hoặc thành phần cho phép người kiểm thử thiết lập điều kiện, kích hoạt hành vi, quan sát kết quả và xác định nguyên nhân khi kết quả không như mong đợi. Testability chịu ảnh hưởng của kiến trúc, ranh giới module, giao diện, trạng thái, dependency, cấu hình, dữ liệu và khả năng quan sát.

Thiết kế có testability tốt không có nghĩa là thêm vô số test hook hoặc làm hệ thống phức tạp để phục vụ riêng test. Mục tiêu là tạo ra các ranh giới và cơ chế hợp lý để hành vi có thể được điều khiển và quan sát bằng những cách an toàn, có chủ đích. Những quyết định này thường cũng giúp vận hành, bảo trì và điều tra sự cố dễ hơn.

Bài học thuộc chương **Khả năng kiểm thử** của module **VALIDATION_TESTING_FUNDAMENTALS**. Module xây dựng nền tảng kiểm thử từ phân biệt error, defect, failure đến verification, validation, cấp độ và loại kiểm thử; người học thiết kế test case, chuẩn bị dữ liệu và môi trường, lựa chọn kiểm thử thủ công hoặc tự động, ghi nhận defect và đánh giá mức bao phủ theo rủi ro. Bài này kết nối hoạt động kiểm thử với thiết kế phần mềm: từ khả năng quan sát và điều khiển đến modularity, dependency injection, quản lý trạng thái, tính xác định và diagnosability.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích testability và phân biệt nó với testing, test coverage và test automation.
2. Nhận diện các thuộc tính chính: controllability, observability, isolation, determinism, diagnosability và accessibility.
3. Phân tích cách coupling, hidden state và side effect làm giảm khả năng kiểm thử.
4. Liên hệ testability với modularity, cohesion, abstraction, interface và dependency injection.
5. Thiết kế điểm điều khiển thời gian, random, cấu hình, dữ liệu và dependency.
6. Thiết kế output, log, metric, trace và error information để quan sát hành vi.
7. Tạo điều kiện kiểm thử độc lập, lặp lại và an toàn ở nhiều cấp độ.
8. Nhận diện rủi ro khi thêm test hook, debug endpoint hoặc quyền truy cập nội bộ.
9. Đề xuất cải thiện testability trong code review và trong quá trình xử lý defect.
10. Đánh giá testability bằng bằng chứng thực tế thay vì chỉ dựa vào cảm nhận.

## 1. Testability là gì?

Testability mô tả mức độ một sản phẩm có thể được kiểm tra một cách hiệu quả. Một thành phần có testability tốt cho phép:

- Thiết lập trạng thái đầu vào mà không cần thao tác vòng vèo.
- Tạo ra các tình huống quan trọng, kể cả lỗi hiếm hoặc điều kiện biên.
- Kích hoạt hành vi qua giao diện rõ ràng.
- Quan sát actual result và hậu trạng thái.
- Phân biệt lỗi sản phẩm với lỗi môi trường hoặc test setup.
- Chạy lại với điều kiện tương đương để xác nhận kết quả.
- Cô lập một thành phần khỏi dependency không thuộc mục tiêu.

Ví dụ, để kiểm tra token hết hạn, hệ thống có thể cung cấp clock abstraction cho phép test cố định thời điểm. Nếu code gọi trực tiếp đồng hồ thật ở nhiều nơi, test phải chờ đến khi token hết hạn hoặc sửa thời gian máy chạy test. Cả hai cách đều khó kiểm soát và có thể gây nhiễu.

### 1.1. Testability khác testing như thế nào?

- **Testing** là hoạt động thiết kế, thực thi và đánh giá các phép kiểm thử.
- **Testability** là đặc tính của sản phẩm và môi trường giúp hoạt động đó thực hiện được dễ hay khó.
- **Test automation** là dùng công cụ/chương trình để thực hiện một phần hoạt động kiểm thử.
- **Coverage** là phép đo phạm vi đã được kiểm tra theo một mô hình cụ thể.

Một sản phẩm có thể có nhiều test automation nhưng testability vẫn thấp nếu test phụ thuộc dữ liệu dùng chung, không quan sát được state hoặc rất khó tái hiện failure. Ngược lại, một module có interface rõ, state có thể thiết lập và kết quả có thể quan sát sẽ dễ kiểm tra dù test ban đầu vẫn được thực hiện thủ công.

### 1.2. Testability không phải một nút bật/tắt

Testability là tập hợp nhiều thuộc tính và phụ thuộc vào mục tiêu kiểm thử. Một API có thể dễ kiểm tra response nhưng khó kiểm tra side effect bất đồng bộ. Một worker có thể dễ unit test nhưng khó chạy lại trong môi trường tích hợp. Vì vậy, hãy đánh giá testability theo thành phần, hành vi, cấp độ và rủi ro.

## 2. Các thuộc tính cốt lõi của testability

Một cách phân tích thực tế là xem xét sáu thuộc tính sau.

| Thuộc tính | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Controllability | Có thể thiết lập điều kiện và kích hoạt hành vi không? | Cấu hình clock để kiểm tra deadline |
| Observability | Có thể quan sát kết quả và state liên quan không? | Truy vấn trạng thái submission qua API |
| Isolation | Có thể kiểm tra thành phần mà không bị dependency không liên quan chi phối không? | Tiêm fake repository |
| Determinism | Cùng điều kiện có cho kết quả nhất quán không? | Dùng seed cố định cho dữ liệu ngẫu nhiên |
| Diagnosability | Khi fail có đủ thông tin tìm nguyên nhân không? | Correlation ID nối log và trace |
| Accessibility | Có thể tiếp cận chức năng và trạng thái qua interface được phép không? | API test interface hoặc account fixture theo role |

Các thuộc tính có liên hệ với nhau. Nếu không điều khiển được trạng thái, khó tạo test có ý nghĩa. Nếu không quan sát được hậu trạng thái, khó viết oracle. Nếu không cô lập dependency, test có thể thất bại do nguyên nhân ngoài phạm vi. Nếu không có diagnostics, failure khó điều tra.

### 2.1. Controllability – khả năng điều khiển

Controllability là khả năng đưa hệ thống vào điều kiện đầu vào hoặc trạng thái cần kiểm tra. Nó bao gồm:

- Tạo dữ liệu với giá trị và quan hệ xác định.
- Thiết lập role, permission và tenant.
- Chọn cấu hình hoặc feature flag.
- Điều khiển thời gian, lịch và timeout.
- Mô phỏng phản hồi dependency.
- Kích hoạt trạng thái lỗi hoặc boundary.

Một hệ thống khó điều khiển thường buộc test phải thao tác thủ công qua nhiều màn hình, chờ sự kiện thật hoặc sửa dữ liệu trực tiếp mà không có quy trình.

### 2.2. Observability – khả năng quan sát

Observability là khả năng suy ra trạng thái và hành vi bên trong từ những tín hiệu có thể thu thập được. Trong test, tín hiệu có thể là:

- Response hoặc output.
- Trạng thái dữ liệu qua API hoặc repository test.
- Event và message.
- Log có cấu trúc.
- Metrics.
- Distributed traces.
- Audit record.

Một response HTTP 202 không chứng minh worker đã xử lý xong message. Nếu trạng thái cuối chỉ có thể biết qua một bảng nội bộ không có quyền truy cập, test có thể thiếu oracle. Thiết kế cần cung cấp cách quan sát phù hợp với ranh giới và quyền hạn.

### 2.3. Isolation – khả năng cô lập

Isolation là khả năng kiểm tra một phần hệ thống mà không bị các thành phần ngoài mục tiêu tác động không kiểm soát. Có thể đạt được qua:

- Module boundaries rõ.
- Interface cho dependency.
- Test doubles như stub, mock hoặc fake.
- Database/schema/namespace riêng.
- Container hoặc môi trường ephemeral.
- Fixture và cleanup theo từng run.

Isolation không có nghĩa mọi dependency đều phải giả lập. Integration test cần kết nối các thành phần thật trong phạm vi mục tiêu. Điều quan trọng là biết dependency nào được giữ thật, dependency nào được thay và lý do.

### 2.4. Determinism – tính xác định

Determinism là khả năng cho kết quả nhất quán khi điều kiện đầu vào và môi trường tương đương. Các yếu tố thường làm test không xác định:

- Random không lưu seed.
- Đồng hồ thực và timezone thay đổi.
- Test chạy song song trên dữ liệu chung.
- Thứ tự xử lý message không được bảo đảm.
- Dependency ngoài biến động.
- Race condition.
- Dữ liệu cũ hoặc cache không được reset.

Testability tăng khi có thể kiểm soát hoặc ghi lại các yếu tố này.

### 2.5. Diagnosability – khả năng chẩn đoán

Diagnosability là khả năng xác định phần nào, điều kiện nào và nguyên nhân nào có thể dẫn đến failure. Nó được hỗ trợ bởi:

- Error code ổn định và có ý nghĩa.
- Log có cấu trúc và context phù hợp.
- Request/correlation ID.
- Metrics theo component.
- Trace xuyên qua service.
- Failure message có expected, actual và entity ID.
- Audit trail cho thay đổi trạng thái.

Log không có cấu trúc hoặc chứa quá nhiều thông tin không liên quan có thể làm chẩn đoán khó hơn. Cần ghi đủ context mà không để lộ secret hoặc dữ liệu nhạy cảm.

### 2.6. Accessibility – khả năng tiếp cận

Accessibility trong ngữ cảnh testability là khả năng tiếp cận chức năng, trạng thái và dữ liệu cần kiểm tra qua các interface được phép. Ví dụ:

- Có API hoặc service boundary cho test.
- Có test account theo role.
- Có thể truy vấn trạng thái cuối bằng nguồn có thẩm quyền.
- Có thể bật cấu hình test ở môi trường thử.

Accessibility không có nghĩa mở mọi internal endpoint ra Internet hoặc cấp quyền admin cho test. Mọi interface phải được giới hạn theo môi trường, danh tính và mục đích.

## 3. Thiết kế module để dễ kiểm thử

### 3.1. Modularity và cohesion

Module có trách nhiệm rõ thường dễ kiểm tra hơn module làm quá nhiều việc. Ví dụ một service vừa tính phí, gọi payment provider, gửi email, cập nhật inventory và ghi audit sẽ có nhiều dependency và nhiều lý do thất bại.

Tách trách nhiệm hợp lý giúp:

- Kiểm tra logic tính phí độc lập.
- Kiểm tra adapter payment ở ranh giới riêng.
- Kiểm tra event/notification riêng.
- Kiểm tra workflow tích hợp ở cấp cao hơn.

Không nên tách module chỉ để tăng số unit test. Ranh giới cần phản ánh trách nhiệm và biến đổi của domain.

### 3.2. Giảm coupling không cần thiết

Coupling cao làm test phải khởi tạo nhiều thành phần hoặc thay đổi nhiều fixture khi một dependency thay đổi. Có thể giảm coupling qua:

- Interface/port.
- Dependency injection.
- Adapter cho dịch vụ ngoài.
- Truyền dữ liệu rõ ràng thay vì đọc global state.
- Tránh gọi singleton mutable ở nhiều nơi.

Mục tiêu không phải loại bỏ mọi dependency mà là làm dependency rõ ràng, có thể thay thế hoặc kiểm soát ở test boundary.

### 3.3. Pure function cho logic có thể tính độc lập

Pure function nhận input và trả output, không tạo side effect hoặc phụ thuộc trạng thái bên ngoài. Ví dụ tính discount từ các điều kiện đã cho:

~~~python
def calculate_discount(subtotal, customer_tier, coupon_rate):
    tier_rate = {
        "BASIC": 0,
        "SILVER": 0.05,
        "GOLD": 0.10,
    }[customer_tier]
    rate = max(tier_rate, coupon_rate)
    return round(subtotal * rate)
~~~

Hàm như vậy dễ kiểm tra với nhiều input và boundary. Tuy nhiên, nếu quy tắc làm tròn, tiền tệ hoặc coupon precedence có yêu cầu riêng, expected phải được xác định độc lập và kiểu dữ liệu phải phù hợp. Pure function không thay thế integration tests cho persistence hoặc payment.

### 3.4. Tách domain logic khỏi infrastructure

Domain logic nên phụ thuộc abstraction cần thiết thay vì trực tiếp phụ thuộc HTTP client, database driver hoặc clock hệ điều hành. Adapter xử lý giao tiếp với hạ tầng. Nhờ đó:

- Domain test không cần khởi tạo mạng/database.
- Adapter test tập trung vào serialization, query và protocol.
- Integration test xác minh wiring và contract.

Không đẩy mọi thứ vào abstraction chung chung. Abstraction chỉ hữu ích khi nó biểu đạt một ranh giới thực và làm dependency rõ hơn.

## 4. Dependency injection và test seams

### 4.1. Dependency injection

Dependency injection (DI) là cách cung cấp dependency từ bên ngoài thay vì để class tự tạo và quản lý mọi dependency bên trong. Điều này làm rõ thành phần cần thiết và cho phép test thay thế chúng.

Ví dụ:

~~~python
class EnrollmentService:
    def __init__(self, course_repository, clock, event_publisher):
        self.course_repository = course_repository
        self.clock = clock
        self.event_publisher = event_publisher

    def enroll(self, student_id, course_id):
        course = self.course_repository.get(course_id)
        if self.clock.now() > course.enrollment_deadline:
            return "CLOSED"
        # Các quy tắc còn lại được thực thi tại đây.
~~~

Test có thể cung cấp:

- Fake repository với course fixture.
- Clock cố định ở trước hoặc sau deadline.
- Stub publisher để quan sát event.

EnrollmentService vẫn chạy logic thật.

### 4.2. Constructor injection và interface

Constructor injection làm dependency hiển thị ngay khi tạo object. Interface/port mô tả hành vi cần thiết, không buộc domain phụ thuộc implementation cụ thể.

Ví dụ:

~~~text
EnrollmentService
  -> CourseRepository interface
  -> Clock interface
  -> EventPublisher interface

Production:
  CourseRepository -> Database adapter
  Clock -> System clock
  EventPublisher -> Message broker adapter

Test:
  CourseRepository -> In-memory fake
  Clock -> Fixed clock
  EventPublisher -> Recording fake
~~~

Sơ đồ minh họa cho thấy cùng một service có thể chạy với dependency khác nhau theo composition root.

### 4.3. Test seam

Test seam là điểm cho phép thay cách một dependency hoặc hành vi được cung cấp. Seam có thể là:

- Interface được inject.
- Factory được truyền vào.
- Adapter được cấu hình.
- Clock hoặc random generator abstraction.
- HTTP client được thay bằng local stub server.
- Repository được thay bằng fake trong unit/component test.

Một seam tốt có hợp đồng rõ, chỉ thay đúng dependency và không làm thay đổi semantics của hành vi cần kiểm tra.

### 4.4. Tránh test-only branch trong logic nghiệp vụ

Không nên thêm điều kiện kiểu TEST_MODE để bỏ qua authorization trong production logic chỉ để test dễ hơn. Cách này tạo đường chạy khác với production và có thể làm test PASS giả.

Nếu cần thay dependency, dùng composition/injection ở ranh giới. Nếu cần quan sát state, cung cấp read interface phù hợp trong môi trường thử hoặc dùng nguồn evidence được quản lý.

## 5. Điều khiển thời gian, random và nguồn không xác định

### 5.1. Clock abstraction

Code gọi trực tiếp system clock ở nhiều nơi làm test deadline, expiry và scheduler khó tái hiện. Dùng một abstraction clock cho phép:

- Production sử dụng system clock.
- Test dùng fixed clock.
- Test nâng thời gian theo kịch bản.
- Mọi thành phần cùng tham chiếu một nguồn thời gian.

Ví dụ:

~~~python
class FixedClock:
    def __init__(self, instant):
        self.instant = instant

    def now(self):
        return self.instant

    def advance(self, duration):
        self.instant += duration
~~~

Test có thể kiểm tra trước deadline, đúng deadline và sau deadline mà không phải chờ thời gian thực. Cần quy định timezone và clock semantics rõ, nhất là khi nhiều service có đồng hồ riêng.

### 5.2. Random seed

Random có ích để tạo dữ liệu đa dạng, nhưng test cần lưu seed và input khi failure. Với unit/property tests, có thể inject random generator hoặc seed cố định để tái hiện.

Không cố định mọi random trong mọi test nếu mục tiêu là khám phá nhiều trường hợp. Có thể kết hợp:

- Seed cố định cho regression.
- Seed thay đổi có ghi nhận cho fuzz/property exploration.
- Lưu input tối giản khi tìm thấy failure.

### 5.3. Network và dependency

Không thể kiểm soát hoàn toàn dịch vụ bên ngoài, nhưng có thể:

- Dùng stub/mock cho unit/component tests.
- Dùng sandbox hoặc contract test cho integration.
- Thiết lập timeout/retry rõ.
- Mô phỏng latency hoặc lỗi ở môi trường được phép.
- Ghi trạng thái dependency và request ID.

Không biến test double thành bằng chứng rằng provider thật hoạt động. Mỗi loại test phải nêu rõ dependency nào được thay.

### 5.4. Scheduler và background jobs

Job chạy theo lịch khó test nếu phải chờ tới giờ thực. Có thể inject scheduler hoặc gọi logic xử lý một lần qua interface phù hợp, sau đó kiểm tra scheduling integration riêng.

Tách:

- Logic xử lý công việc.
- Điều kiện chọn job đến hạn.
- Cơ chế schedule/dispatch.
- Worker thực thi.

Nhờ đó có thể kiểm tra logic với thời gian và dữ liệu xác định, rồi dùng integration tests để xác minh scheduler và worker được kết nối đúng.

## 6. Thiết kế observability để test có oracle

### 6.1. Kết quả phải quan sát được qua boundary

Test nên quan sát qua interface phù hợp:

- API response.
- Public service result.
- Read model hoặc query API.
- Event/test subscriber.
- Metrics endpoint.
- Audit record.

Tránh buộc mọi test phải đọc trực tiếp database production schema hoặc truy cập private memory. White-box test có thể quan sát nội bộ ở cấp unit/component, nhưng system test nên ưu tiên contract/boundary phù hợp.

### 6.2. Log có cấu trúc

Log có cấu trúc nên có các trường như:

- Timestamp và severity.
- Service/component.
- Event name hoặc error code.
- Request/correlation ID.
- Entity ID phù hợp.
- Context không nhạy cảm.

Ví dụ minh họa:

~~~json
{
  "timestamp": "2026-12-14T09:30:00Z",
  "level": "WARN",
  "service": "enrollment-api",
  "event": "enrollment_rejected",
  "reason_code": "DEADLINE_PASSED",
  "request_id": "req-test-104",
  "course_id": "course-test-01"
}
~~~

Log giúp chẩn đoán, nhưng không nên dùng nội dung log làm oracle duy nhất cho business result nếu có nguồn trạng thái đáng tin hơn. Log có thể bị sampling, thay đổi format hoặc thiếu sự kiện.

### 6.3. Metrics

Metrics hỗ trợ quan sát xu hướng và điều kiện vận hành:

- Request count và error rate.
- Latency theo percentile.
- Queue lag.
- Retry count.
- Database pool saturation.
- Worker failures.

Trong test hiệu năng hoặc resilience, metrics giúp phân biệt app chậm do CPU, database, queue hay dependency. Metric label không nên chứa dữ liệu cá nhân hoặc cardinality không kiểm soát.

### 6.4. Distributed tracing

Trace nối một request qua nhiều service bằng trace/span context. Nó hữu ích khi test một luồng bất đồng bộ hoặc tích hợp:

1. API nhận request.
2. Ghi database.
3. Publish event.
4. Worker nhận event.
5. Notification service gửi thông báo.

Nếu mỗi bước có trace/span liên kết, người kiểm thử dễ xác định request dừng ở đâu. Trace cần được cấu hình sampling phù hợp trong môi trường test và không chứa secret.

### 6.5. Error model và error code

Error code ổn định giúp test phân biệt loại failure mà không phụ thuộc câu chữ hiển thị:

- DEADLINE_PASSED
- INSUFFICIENT_CAPACITY
- PAYMENT_UNAVAILABLE
- INVALID_STATE_TRANSITION

Message cho người dùng có thể thay đổi theo localization; error code hoặc structured reason có thể ổn định hơn cho assertion. Tuy nhiên, chỉ assert code nếu code là một phần của contract hoặc test interface được quản lý.

## 7. Quản lý trạng thái và dữ liệu để dễ kiểm thử

### 7.1. State transition rõ ràng

State machine được định nghĩa rõ giúp test:

- Biết trạng thái hợp lệ.
- Biết transition được phép.
- Biết transition bị từ chối.
- Quan sát trạng thái cuối.
- Tạo fixture ở trạng thái cần thiết.

Ví dụ đăng ký lớp:

~~~text
NOT_REGISTERED -> PENDING -> CONFIRMED
                         -> REJECTED
CONFIRMED -> CANCELLED
~~~

Test có thể thiết lập một trạng thái ban đầu và kiểm tra transition. Không nên để state bị thay đổi ngầm qua nhiều service mà không có nguồn quan sát.

### 7.2. API tạo fixture

Trong môi trường test, fixture factory hoặc API hỗ trợ có thể tạo:

- User theo role.
- Course với capacity và deadline xác định.
- Registration ở trạng thái cần kiểm tra.
- Session hoặc token test.
- File/object fixture.

Fixture API phải giới hạn quyền và môi trường, xác minh dữ liệu hợp lệ, có namespace và cleanup. Không tạo endpoint debug công khai có thể sửa dữ liệu tùy ý.

### 7.3. Transaction và cleanup

Unit test có thể rollback transaction hoặc dùng in-memory store. Integration test cần namespace, database/schema riêng hoặc cleanup có kiểm soát. Không giả định rollback tự động bao phủ side effect ở queue, storage hoặc dịch vụ ngoài.

Cleanup nên:

- Xác định owner của fixture.
- Chỉ xóa dữ liệu thuộc run hiện tại.
- Xử lý cả failure giữa chừng.
- Có thể chạy lại an toàn.
- Ghi log kết quả cleanup.

### 7.4. Idempotency

API idempotent giúp test chạy lại cùng request mà không tạo side effect trùng. Đây là thuộc tính hữu ích cho testability và vận hành:

- Dùng idempotency key.
- Trả kết quả nhất quán cho retry.
- Có thể truy vấn operation status.
- Ghi operation ID/correlation ID.

Không nên thêm idempotency chỉ để test dễ hơn nếu nghiệp vụ không cần; nhưng với thao tác có retry hoặc side effect, đây thường là quyết định thiết kế có giá trị.

## 8. Cấu hình và feature flags có thể kiểm soát

### 8.1. Cấu hình tách khỏi code

Timeout, giới hạn upload, feature flag, locale và endpoint nên được quản lý theo cấu hình có schema và validation. Điều này cho phép test nhiều condition mà không sửa source.

Ví dụ:

~~~yaml
enrollment:
  max_per_student: 5
  allow_waitlist: true
  deadline_policy: "server-time"
~~~

Đây là ví dụ minh họa. Cấu hình thực tế cần được xác thực, version hóa và có giá trị an toàn mặc định.

### 8.2. Feature flag

Feature flag có thể giúp kiểm tra cả đường cũ và đường mới, nhưng phải kiểm soát:

- Giá trị flag trong từng test run.
- Scope theo tenant/user.
- Thứ tự rollout.
- Flag phụ thuộc hoặc loại trừ nhau.
- Thời điểm snapshot.

Không để test thay flag dùng chung trong khi test khác đang chạy, vì điều đó tạo nondeterminism.

### 8.3. Không biến test config thành production bypass

Test config phải bị giới hạn trong môi trường thử. Không để cấu hình test vô tình tắt authentication, validation hoặc audit trong production. Nên có policy kiểm tra và fail startup nếu flag nguy hiểm xuất hiện ở môi trường không được phép.

## 9. Khả năng kiểm thử ở các cấp độ

| Cấp độ | Testability cần chú ý | Ví dụ thiết kế |
| --- | --- | --- |
| Unit | Input/output rõ, ít side effect | Pure function, injected clock |
| Component | Ranh giới và dependency rõ | Interface, fake repository, stub gateway |
| Integration | Wiring và trạng thái có thể quan sát | Test namespace, health checks, trace |
| System/E2E | Journey, role, dữ liệu và môi trường kiểm soát | API test interface, fixture factory, correlation ID |
| Acceptance | Kết quả phản ánh nhiệm vụ người dùng | Stable test account, seeded scenario, report rõ |
| Performance | Workload và tài nguyên đo được | Metrics, isolated generator, baseline |
| Security | Principal, scope và evidence rõ | Role fixtures, audit, controlled sandbox |

Một hệ thống không cần dùng cùng cơ chế testability ở mọi tầng. Unit test cần tốc độ và cô lập; integration test cần xác minh tương tác thật; E2E cần một hành trình đại diện; performance/security cần quan sát chuyên biệt.

## 10. Những dấu hiệu thiết kế làm giảm testability

| Dấu hiệu | Hậu quả trong kiểm thử | Hướng cải thiện |
| --- | --- | --- |
| Class tự tạo nhiều dependency bên trong | Khó thay dependency và cô lập | DI và interface phù hợp |
| Global mutable state | Test ảnh hưởng lẫn nhau | Truyền state rõ, instance scope |
| Gọi system clock trực tiếp khắp nơi | Khó kiểm tra deadline/expiry | Clock abstraction |
| Random không kiểm soát | Failure khó tái hiện | Inject generator, lưu seed |
| Side effect không có interface | Khó quan sát hoặc thay thế | Adapter/port rõ |
| Một service làm quá nhiều việc | Setup phức tạp, failure khó định vị | Phân tách trách nhiệm hợp lý |
| Không có correlation ID | Khó nối log giữa service | Trace/context propagation |
| Error chỉ là text tự do | Assertion dễ gãy, khó phân loại | Error code/structured error |
| Dữ liệu không có namespace | Test đụng nhau | Fixture theo run/tenant |
| Background job chỉ chạy theo lịch thật | Test phải chờ | Inject scheduler/clock |
| Debug endpoint mở rộng quyền | Rủi ro bảo mật | Interface test giới hạn môi trường và quyền |

## 11. Đánh đổi khi cải thiện testability

Testability là mục tiêu thiết kế quan trọng, nhưng không phải lý do để thêm abstraction không cần thiết.

### 11.1. Abstraction quá mức

Nếu mỗi hàm chỉ có một implementation nhưng bị bọc qua nhiều interface không tạo ranh giới có ý nghĩa, code có thể khó đọc hơn. Chỉ tạo abstraction khi nó giúp:

- Tách domain khỏi infrastructure.
- Kiểm soát dependency biến động.
- Hỗ trợ nhiều implementation thực sự.
- Tạo seam kiểm thử có giá trị.

### 11.2. Test hook và debug interface

Test hook có thể giúp thiết lập trạng thái hoặc kích hoạt kịch bản, nhưng cần:

- Chỉ bật trong môi trường được phép.
- Xác thực và phân quyền.
- Giới hạn thao tác và dữ liệu.
- Audit các thay đổi quan trọng.
- Không bỏ qua invariant của sản phẩm.
- Không chứa secret hoặc thông tin nhạy cảm trong response.

Không thêm endpoint công khai để tự sửa dữ liệu hoặc cấp quyền tùy ý. Có thể dùng fixture factory trong test harness hoặc seed được quản lý.

### 11.3. Observability và quyền riêng tư

Log/trace chi tiết giúp điều tra nhưng có thể làm lộ dữ liệu. Thiết kế cần:

- Mask token, cookie, password và dữ liệu nhạy cảm.
- Dùng ID giả hoặc pseudonymous identifier trong test.
- Giới hạn retention và quyền truy cập.
- Tránh ghi payload đầy đủ nếu không cần.
- Phân biệt telemetry thử nghiệm và production.

### 11.4. Isolation và tính chân thực

Stub giúp kiểm tra logic cô lập nhưng có thể che lỗi tích hợp. Database fake nhanh nhưng không mô phỏng đầy đủ transaction/locking. Vì vậy, kết hợp test doubles với integration tests và môi trường đại diện theo risk.

### 11.5. Testability và hiệu năng

Thêm logging, tracing hoặc abstraction có thể tạo overhead. Chọn mức telemetry phù hợp môi trường và mục tiêu. Không hy sinh hiệu năng production không cần thiết; có thể dùng sampling, structured event và cấu hình khác nhau có kiểm soát.

## 12. Đánh giá testability trong code review

Khi review một thay đổi, không chỉ hỏi “có unit test không?”. Hãy hỏi thiết kế có cho phép test hành vi quan trọng hay không.

### 12.1. Câu hỏi review

- Dependency có được khai báo rõ không?
- Có thể thay clock, random, network client hoặc storage ở test không?
- Logic nghiệp vụ có tách khỏi side effect không?
- Có thể tạo trạng thái cần thiết mà không thao tác thủ công quá nhiều không?
- Kết quả và hậu trạng thái có thể quan sát qua boundary nào?
- Error có code/context đủ để phân loại không?
- Test có chạy độc lập và song song không?
- Có thể tái hiện failure bằng input/seed/config đã ghi không?
- Test interface có bị giới hạn quyền và môi trường không?

### 12.2. Ghi nhận testability debt

Khi một test khó viết vì thiết kế hiện tại, ghi lại:

- Thành phần hoặc ranh giới gây khó.
- Mục tiêu/risk chưa được kiểm tra đầy đủ.
- Thao tác thủ công đang phải làm.
- Evidence khó thu thập.
- Đề xuất cải thiện nhỏ nhất có tác dụng.
- Chi phí và rủi ro nếu giữ nguyên.

Ví dụ: “Không thể kiểm tra timeout payment một cách ổn định vì client tự tạo timeout và không inject được clock/scheduler. Đề xuất đưa timeout policy qua cấu hình và inject scheduler vào adapter.” Ghi cụ thể như vậy giúp nhóm xử lý testability debt như một công việc kỹ thuật có thể lập kế hoạch.

## 13. Quy trình cải thiện testability cho một thành phần

1. **Chọn hành vi/risk:** xác định điều gì hiện khó kiểm tra và hậu quả.
2. **Quan sát cách test hiện tại:** ghi setup, thao tác, nguồn actual và điểm khó tái hiện.
3. **Tìm nguyên nhân thiết kế:** coupling, hidden state, clock, dependency, side effect hoặc thiếu diagnostics.
4. **Chọn cải thiện nhỏ:** thêm interface, tách pure logic, inject clock, thêm correlation ID hoặc tạo fixture factory.
5. **Bảo vệ semantics:** đảm bảo thay đổi không tạo đường chạy khác production hoặc bỏ qua rule.
6. **Viết test ở tầng phù hợp:** unit/component cho logic, integration cho wiring/contract, E2E cho journey.
7. **Đo lại:** so thời gian setup, độ ổn định, khả năng tái hiện và chất lượng diagnostics.
8. **Review bảo mật:** xác minh test hook, quyền và telemetry không mở rộng rủi ro.

Không cần tái kiến trúc toàn bộ hệ thống cùng lúc. Ưu tiên những điểm gây cản trở cho risk quan trọng và lặp lại nhiều.

## 14. Ví dụ xuyên suốt: cải thiện testability cho đăng ký lớp

### 14.1. Thiết kế ban đầu

EnrollmentService:

- Tự tạo database client trong constructor.
- Gọi đồng hồ hệ thống trực tiếp để kiểm tra deadline.
- Gửi event qua một global publisher.
- Đọc feature flag từ biến global.
- Chỉ ghi log text “enrollment failed”.
- Không có API hoặc query hỗ trợ xác minh registration cuối.

Hệ quả:

- Unit test cần database thật.
- Test deadline phải chờ hoặc sửa thời gian máy.
- Test event phụ thuộc broker.
- Test song song có thể thay flag lẫn nhau.
- Failure khó phân loại.
- Không thể xác minh trạng thái cuối qua boundary được phép.

### 14.2. Thiết kế được cải thiện

Tách các dependency thành interface:

- CourseRepository.
- Clock.
- EventPublisher.
- FeaturePolicy.
- RegistrationReadModel.

Domain service nhận các dependency qua constructor. Production wiring dùng adapter thật; test dùng fake/stub có fixture.

### 14.3. Ví dụ minh họa

~~~python
class EnrollmentService:
    def __init__(self, courses, registrations, clock, publisher, policy):
        self.courses = courses
        self.registrations = registrations
        self.clock = clock
        self.publisher = publisher
        self.policy = policy

    def enroll(self, student_id, course_id):
        course = self.courses.get(course_id)
        if not self.policy.enrollment_enabled(course_id):
            return "DISABLED"
        if self.clock.now() > course.deadline:
            return "CLOSED"
        if self.registrations.exists(student_id, course_id):
            return "DUPLICATE"
        if self.registrations.count(course_id) >= course.capacity:
            return "FULL"

        registration = self.registrations.create(
            student_id=student_id,
            course_id=course_id,
            status="CONFIRMED",
        )
        self.publisher.publish(
            "RegistrationConfirmed",
            {"registration_id": registration.id},
        )
        return registration
~~~

Đây là mã minh họa, chưa thể hiện xử lý concurrency/transaction. Với capacity, kiểm tra count rồi create cần được bảo vệ bằng transaction/locking hoặc constraint phù hợp. Testability không thay thế tính đúng đắn của thiết kế đồng thời.

### 14.4. Các test có thể tạo dễ hơn

| Test objective | Cơ chế testability | Evidence |
| --- | --- | --- |
| Deadline còn hạn | Fixed clock | Kết quả enroll và trạng thái |
| Deadline đã qua | Fixed clock tiến sau deadline | CLOSED, không tạo registration |
| Feature bị tắt | Fake policy | DISABLED, không có side effect |
| Đã đăng ký | Fixture registration | DUPLICATE, không tạo bản ghi mới |
| Lớp đầy | Fixture capacity | FULL, capacity không vượt |
| Event được phát | Recording publisher | Một event với registration ID |
| Lỗi tích hợp broker | Integration test với broker hoặc stub theo mục tiêu | Trace, retry và trạng thái cuối |

### 14.5. Những điều vẫn phải kiểm tra ở integration

Unit test với fake repository không chứng minh:

- Database constraint ngăn đăng ký trùng.
- Transaction bảo vệ capacity khi hai request đồng thời.
- Broker nhận và lưu event bền vững.
- Production wiring inject đúng adapter.
- Read model phản ánh dữ liệu sau xử lý.

Những điều này cần integration/concurrency tests với thành phần thật hoặc môi trường đại diện.

## 15. Bài tập thực hành: đánh giá testability của một dịch vụ

Một PaymentService có thiết kế:

- Tạo HTTP client trực tiếp bên trong class.
- Gọi system clock để tạo request timestamp.
- Sinh idempotency key bằng random toàn cục.
- Ghi log text không có request ID.
- Lưu trạng thái qua một database client singleton.
- Không có cách truy vấn operation status ngoài dashboard production.

Nhóm muốn kiểm tra:

1. Payment APPROVED.
2. Payment DECLINED.
3. Provider timeout sau khi đã nhận request.
4. Retry không tạo giao dịch trùng.
5. Request timestamp nằm trong khoảng hợp lệ.

### Câu hỏi

1. Thuộc tính testability nào đang yếu?
2. Những dependency nào nên được đưa qua interface hoặc injection?
3. Làm sao điều khiển clock và random?
4. Nên thêm observability nào?
5. Những test nào có thể chạy ở unit/component; test nào cần integration?
6. Test hook nào không nên mở công khai?

### Lời giải định hướng

**1. Thuộc tính yếu:** controllability (không điều khiển clock/random/dependency), isolation (HTTP client và database singleton), determinism (random và thời gian), observability (không truy vấn operation status), diagnosability (log thiếu request ID).

**2. Dependency nên inject:** PaymentGateway/HTTP client adapter, Clock, IdempotencyKeyGenerator, PaymentRepository và có thể OperationStatusReader. Interface cần phản ánh boundary thực, không tạo abstraction thừa.

**3. Clock/random:** dùng FixedClock và deterministic generator trong test; production dùng system clock và secure/random generator phù hợp. Ghi seed hoặc key fixture khi test cần tái hiện.

**4. Observability:** request/correlation ID, operation ID, error code, structured logs, trace qua provider adapter và read interface cho trạng thái giao dịch trong test environment. Không log token hoặc dữ liệu thẻ.

**5. Phân tầng:** unit/component test cho APPROVED, DECLINED, mapping lỗi, timestamp và logic retry với stub. Integration test cho HTTP serialization/auth, database transaction, idempotency persistence và provider sandbox. Concurrency/failure-injection test riêng cho retry sau khi provider đã nhận request.

**6. Không mở công khai:** endpoint bỏ qua xác thực, tự sửa payment status, xem secret, tạo giao dịch thật hoặc truy cập dữ liệu khách hàng. Fixture/admin test interface phải giới hạn môi trường, quyền và audit.

## 16. Checklist đánh giá testability

### Điều khiển

- [ ] Có thể tạo trạng thái đầu vào cần thiết?
- [ ] Có thể điều khiển clock, random, scheduler và feature flag khi cần?
- [ ] Dependency có thể được thay hoặc mô phỏng ở test boundary?
- [ ] Có cách tạo fixture và reset dữ liệu an toàn?

### Quan sát

- [ ] Kết quả chính và hậu trạng thái có thể quan sát?
- [ ] Có error code/structured result ổn định?
- [ ] Log, metric, trace và audit phù hợp với risk?
- [ ] Có thể liên kết một operation qua nhiều service?

### Cô lập và tính xác định

- [ ] Module có trách nhiệm và interface rõ?
- [ ] Test không phụ thuộc global mutable state?
- [ ] Test chạy độc lập và song song an toàn?
- [ ] Random, thời gian và dependency ngoài được kiểm soát hoặc ghi nhận?
- [ ] Fixture có namespace và cleanup?

### Chẩn đoán và an toàn

- [ ] Failure message có expected, actual, ID và context?
- [ ] Có thể phân biệt product defect với environment/setup failure?
- [ ] Test hook được giới hạn môi trường và quyền?
- [ ] Log/trace không lộ secret hoặc dữ liệu nhạy cảm?
- [ ] Test doubles không thay thế nhầm ranh giới cần kiểm chứng thật?

### Thiết kế và cải tiến

- [ ] Domain logic tách hợp lý khỏi infrastructure?
- [ ] Dependency injection tạo seam có ý nghĩa?
- [ ] Abstraction không quá mức?
- [ ] Testability debt được ghi nhận cùng risk và đề xuất?
- [ ] Cải thiện testability được đo bằng khả năng tái hiện, tốc độ và chất lượng chẩn đoán?

**Ghi nhớ:** testability là khả năng thiết lập điều kiện, kích hoạt hành vi, quan sát kết quả và chẩn đoán failure. Thiết kế phần mềm hỗ trợ testability qua module có trách nhiệm rõ, dependency được khai báo, clock/random có thể kiểm soát, state và side effect có thể quan sát, cùng dữ liệu và môi trường được cô lập. Hãy cải thiện các điểm cản trở kiểm thử dựa trên risk, giữ test interface an toàn và vẫn dùng integration tests để xác minh những ranh giới thật. Mục tiêu là làm cho hành vi quan trọng dễ kiểm chứng, kết quả đáng tin và failure dễ giải thích.
