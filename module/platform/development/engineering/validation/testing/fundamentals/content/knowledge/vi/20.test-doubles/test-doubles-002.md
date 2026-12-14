# Dummy: đối tượng chỉ để hoàn thiện đầu vào

## 1. Khi một tham số bắt buộc không liên quan đến hành vi đang kiểm tra

Một dịch vụ đặt phòng có phương thức tạo booking nhận ba đầu vào: yêu cầu đặt phòng, người thực hiện và thông tin audit context. Trong một test chỉ kiểm tra quy tắc tính khoảng thời gian, người kiểm thử cần truyền đủ ba tham số để gọi phương thức. Tuy nhiên, test không sử dụng audit context và kết quả cần kiểm tra cũng không phụ thuộc vào nó. Nhóm có thể truyền một đối tượng giữ chỗ tối thiểu để đáp ứng chữ ký phương thức.

Đối tượng giữ chỗ này là **Dummy**: một test double được đưa vào để hoàn thiện danh sách đầu vào nhưng không được dùng trong hành vi đang kiểm tra. Dummy không cung cấp kết quả nghiệp vụ, không mô phỏng phản hồi của dependency và không phải đối tượng mà test cần xác minh tương tác.

Dummy hữu ích khi API hoặc constructor yêu cầu một tham số mà test hiện tại không quan tâm. Nó giúp test tập trung vào hành vi mục tiêu và tránh phải dựng các dependency không cần thiết. Nhưng nếu dùng nhầm Dummy ở vị trí cần một Stub, Fake hoặc Mock, test có thể chạy qua mà không kiểm tra được điều gì quan trọng.

Trong chương **Thành phần thay thế** của module **VALIDATION_TESTING_FUNDAMENTALS**, bài học này tập trung vào một loại test double cụ thể: Dummy. Bạn sẽ học cách nhận diện đúng trường hợp cần Dummy, tạo đối tượng tối thiểu an toàn, phân biệt Dummy với các loại double khác và tránh để dữ liệu giữ chỗ che giấu lỗi.

Sau bài học, bạn có thể:

1. Định nghĩa Dummy và giải thích vì sao nó chỉ tồn tại để hoàn thiện đầu vào.
2. Xác định tham số nào thật sự không được sử dụng trong hành vi đang kiểm tra.
3. Tạo Dummy tối thiểu, rõ nghĩa và không chứa dữ liệu nhạy cảm.
4. Phân biệt Dummy với Stub, Mock, Fake, Spy và Null Object.
5. Nhận biết khi một Dummy vô tình ảnh hưởng đến kết quả hoặc làm test yếu đi.
6. Thiết kế test để chứng minh dependency không liên quan không bị gọi hoặc đọc.
7. Chọn giữa Dummy, constructor overload, builder, factory hoặc thiết kế lại API.
8. Ghi chú và bảo trì Dummy khi interface hoặc constructor thay đổi.

**Tình huống xuyên suốt (giả định học tập):** hệ thống đặt phòng có BookingService, RoomRepository, Clock, NotificationGateway và AuditContext. Các tên lớp và dữ liệu trong bài là ví dụ giảng dạy, không phải cấu trúc bắt buộc của một sản phẩm cụ thể.

## 2. Dummy là gì?

### 2.1. Định nghĩa

**Dummy object** là đối tượng được truyền vào hoặc lưu giữ chỉ để đáp ứng yêu cầu về tham số, trường hoặc dependency trong một lời gọi. Hành vi đang kiểm tra không cần đọc hoặc sử dụng nó.

Ví dụ, một hàm có chữ ký nhận bốn tham số:

- booking request,
- user identity,
- audit context,
- tracing metadata.

Nếu test chỉ kiểm tra cách hàm xác thực khoảng thời gian booking và hợp đồng xác định hai tham số cuối không tham gia vào logic đó, test có thể truyền Dummy cho audit context và tracing metadata.

Điểm cốt lõi không phải là đối tượng có tên Dummy hay có nội dung rỗng. Điểm cốt lõi là **đối tượng không được dùng trong đường thực thi mà test đang kiểm tra**.

### 2.2. Dummy tồn tại để hoàn thiện đầu vào

Một Dummy thường xuất hiện vì:

- Constructor yêu cầu một dependency mà test không cần cho hành vi mục tiêu.
- Hàm nhận nhiều tham số, nhưng một số tham số không liên quan đến trường hợp đang kiểm tra.
- Interface cũ có tham số bắt buộc chưa thể loại bỏ.
- Một collaborator chỉ được chuyển tiếp qua lớp hiện tại nhưng không được truy cập trong scenario.
- Test cần tạo một object hợp lệ về kiểu dữ liệu mà không cần mô phỏng hành vi.

Ví dụ: test kiểm tra hàm tính phí đặt phòng không cần gửi email. Nếu constructor của BookingService yêu cầu NotificationGateway nhưng test gọi một nhánh không sử dụng gateway, một Dummy gateway có thể đáp ứng dependency.

### 2.3. Dummy không phải là dữ liệu kỳ vọng

Một Dummy không nên được dùng làm expected result hoặc nguồn dữ liệu mà logic cần đọc để tạo kết quả. Nếu test cần một kết quả cố định từ dependency, đó thường là vai trò của Stub. Nếu test cần xác minh lời gọi, đó là vai trò của Mock hoặc Spy.

### 2.4. Ví dụ khái niệm

~~~text
calculateBookingDuration(
    startTime,
    endTime,
    auditContext
)

Test:
    result = calculateBookingDuration(
        09:00,
        10:30,
        DummyAuditContext
    )

Expected:
    result = 90 minutes
~~~

Trong ví dụ này, nếu hàm chỉ dùng startTime và endTime, DummyAuditContext chỉ giúp hoàn thiện lời gọi. Nếu hàm bắt đầu đọc auditContext để quyết định kết quả, giả định “tham số này không được sử dụng” không còn đúng và test cần được xem xét lại.

## 3. Dummy khác gì với các loại test double khác?

### 3.1. Tổng quan

Các loại test double thường gặp gồm Dummy, Stub, Mock, Fake và Spy. Chúng đều thay thế hoặc hỗ trợ một collaborator trong test, nhưng mục đích khác nhau.

| Loại double | Vai trò chính | Ví dụ |
| --- | --- | --- |
| **Dummy** | Chỉ hoàn thiện đầu vào; không được sử dụng | Đối tượng audit context không được đọc |
| **Stub** | Trả dữ liệu hoặc phản hồi đã định trước | Clock stub trả về một thời điểm cố định |
| **Mock** | Ghi nhận và xác minh tương tác mong đợi | Xác minh NotificationGateway được gọi một lần |
| **Fake** | Cung cấp triển khai đơn giản nhưng hoạt động được | Repository lưu dữ liệu trong bộ nhớ |
| **Spy** | Ghi nhận lời gọi thực tế, thường bọc hoặc quan sát một object | Ghi lại số lần phương thức được gọi |

Một framework có thể dùng thuật ngữ hoặc API khác nhau. Hãy chọn theo vai trò trong test, không chỉ theo tên lớp do framework cung cấp.

### 3.2. Dummy và Stub

Stub cung cấp phản hồi để điều khiển đường chạy hoặc kết quả.

Ví dụ: Clock Stub trả về 08:00 để kiểm tra quy tắc hủy booking trước giờ họp 120 phút. Hàm đang kiểm tra đọc giá trị từ Clock, nên Clock không phải Dummy.

Ngược lại, nếu một tham số metadata được truyền vào nhưng không được đọc, nó có thể là Dummy.

Câu hỏi phân biệt:

- Test cần giá trị từ đối tượng để tính kết quả? Có thể là Stub.
- Đối tượng chỉ có mặt để đáp ứng tham số, không được đọc? Có thể là Dummy.

### 3.3. Dummy và Mock

Mock được dùng để xác minh tương tác. Test có thể kiểm tra một collaborator được gọi đúng số lần, với đối số phù hợp hoặc theo thứ tự yêu cầu.

Dummy không được dùng để xác minh tương tác. Nếu test cần khẳng định NotificationGateway không được gọi, một Mock có expectation zero calls hoặc Spy phù hợp hơn Dummy.

Không nên truyền một object im lặng rồi suy ra rằng nó không bị gọi. Một Dummy có thể nhận lời gọi mà không làm gì, khiến test vẫn xanh dù hành vi sai.

### 3.4. Dummy và Fake

Fake là một triển khai đơn giản có hành vi thật ở mức giới hạn, ví dụ InMemoryBookingRepository lưu record trong một map. Test có thể đọc lại record từ Fake để xác minh luồng.

Dummy không cần cung cấp chức năng lưu, tìm hoặc tính toán. Nó chỉ đáp ứng vị trí tham số.

### 3.5. Dummy và Spy

Spy quan sát tương tác thực tế. Nó có thể ghi lại số lần gọi, đối số hoặc trạng thái trước/sau.

Dummy không cung cấp bằng chứng về tương tác. Nếu cần biết một dependency có bị sử dụng hay không, dùng Spy/Mock hoặc một cơ chế quan sát phù hợp.

### 3.6. Dummy và Null Object

**Null Object** là một triển khai có hành vi có chủ đích, thường cung cấp phản ứng mặc định an toàn để caller không cần kiểm tra null. Ví dụ NullNotificationGateway có thể nhận lệnh gửi và cố ý không gửi thông báo trong một chế độ được cấu hình.

Dummy không được kỳ vọng thực hiện hành vi như vậy. Nó chỉ tồn tại để hoàn thiện đầu vào và không nên được dùng trong đường chạy cần tương tác.

Nếu một đối tượng được gọi và phản hồi theo chính sách, nó không còn là Dummy thuần túy.

## 4. Khi nào nên dùng Dummy?

### 4.1. Tham số không liên quan đến test objective

Ví dụ test kiểm tra hàm định dạng nhãn booking. Hàm nhận thêm một context phục vụ telemetry, nhưng context không ảnh hưởng tới nội dung nhãn. Nếu contract cho phép một giá trị giữ chỗ và hàm không truy cập nó, Dummy có thể phù hợp.

### 4.2. Dependency chỉ được yêu cầu bởi constructor

Một service có constructor nhận nhiều dependency. Test một phương thức độc lập với một số dependency, nhưng thiết kế hiện tại vẫn yêu cầu chúng khi tạo service.

Dummy có thể giảm phần setup:

- Không cần dựng toàn bộ client ngoài.
- Không cần khởi chạy database nếu nhánh test không dùng repository.
- Không cần cấu hình notification provider khi test chỉ tính validation.

Tuy nhiên, nếu constructor bắt buộc nhiều dependency không liên quan cho hầu hết test, đó có thể là dấu hiệu thiết kế cần tách nhỏ hoặc dùng factory/builder rõ ràng.

### 4.3. Tham số phục vụ tương thích API

Một interface có thể giữ tham số để tương thích với caller hiện tại, dù một implementation hoặc scenario không dùng đến nó. Dummy có thể hữu ích trong test cho implementation đó.

Cần ghi rõ lý do tham số không được dùng. Không nên dựa vào giả định ngầm vì implementation tương lai có thể bắt đầu sử dụng nó.

### 4.4. Đối tượng chỉ được chuyển tiếp

Một lớp có thể chuyển một context qua một API khác nhưng test đang kiểm tra nhánh không đi tới điểm chuyển tiếp. Nếu context không bị đọc hoặc chuyển tiếp trong nhánh này, Dummy có thể phù hợp.

Nếu test kiểm tra việc chuyển tiếp context, cần một Spy/Mock hoặc assertion trên đối tượng đích để xác minh đúng giá trị.

### 4.5. Không dùng Dummy chỉ để né setup cần thiết

Không nên thay dependency bằng Dummy nếu:

- Hành vi đang kiểm tra phụ thuộc vào phản hồi của dependency.
- Test cần xác minh lời gọi hoặc không lời gọi.
- Đối tượng tạo side effect quan trọng.
- Giá trị giữ chỗ có thể ảnh hưởng kết quả.
- Dummy che giấu việc code gọi nhầm dependency.
- Test cần xác minh dữ liệu được lưu hoặc đọc.

Trong những trường hợp này, chọn Stub, Mock, Fake, Spy hoặc triển khai thật trong môi trường phù hợp.

## 5. Tạo Dummy rõ nghĩa và an toàn

### 5.1. Chọn giá trị tối thiểu hợp lệ

Một Dummy nên:

- Đúng kiểu dữ liệu hoặc interface.
- Đáp ứng constraint tối thiểu để lời gọi hợp lệ.
- Không chứa dữ liệu thật hoặc secret.
- Không có side effect.
- Không đưa thêm giả định nghiệp vụ.
- Có tên thể hiện rõ đây là giá trị giữ chỗ.

Không dùng một object phức tạp với nhiều trường thật nếu test không cần chúng. Giá trị càng nhiều càng có khả năng vô tình ảnh hưởng kết quả hoặc làm người đọc hiểu nhầm.

### 5.2. Đặt tên để tránh nhầm

Tên có thể là:

- UNUSED_AUDIT_CONTEXT
- DUMMY_TRACE_METADATA
- unusedPolicyContext
- dummyRequestMetadata

Tránh tên chung chung như data, context hoặc config nếu người đọc không biết giá trị đó có vai trò gì.

### 5.3. Ví dụ với object tối thiểu

~~~typescript
type AuditContext = {
  actorId: string;
  source: string;
};

function calculateDuration(
  startMinutes: number,
  endMinutes: number,
  auditContext: AuditContext
): number {
  return endMinutes - startMinutes;
}

const UNUSED_AUDIT_CONTEXT: AuditContext = {
  actorId: "TEST-NOT-USED",
  source: "test-placeholder"
};

const duration = calculateDuration(
  9 * 60,
  10 * 60 + 30,
  UNUSED_AUDIT_CONTEXT
);

// Expected: 90
~~~

Ví dụ minh họa một tham số có mặt trong chữ ký nhưng không được đọc. Nếu audit context là bắt buộc theo contract hoặc có side effect khi truyền vào, không được áp dụng cách này một cách máy móc.

### 5.4. Ví dụ với constructor

~~~java
class BookingService {
    private final BookingRepository repository;
    private final NotificationGateway notifications;
    private final AuditContext auditContext;

    BookingService(
        BookingRepository repository,
        NotificationGateway notifications,
        AuditContext auditContext
    ) {
        this.repository = repository;
        this.notifications = notifications;
        this.auditContext = auditContext;
    }

    int calculateDuration(int start, int end) {
        return end - start;
    }
}

BookingRepository repository = new UnusedRepositoryDummy();
NotificationGateway notifications = new UnusedNotificationDummy();
AuditContext audit = new UnusedAuditContext();

BookingService service =
    new BookingService(repository, notifications, audit);

assertEquals(90, service.calculateDuration(540, 630));
~~~

Đoạn code chỉ minh họa ý tưởng. Trong dự án thực tế, nếu method không dùng repository, notification hoặc audit, việc phải tạo ba object để gọi một hàm tính toán có thể cho thấy service đang gom quá nhiều trách nhiệm. Có thể tách DurationCalculator thành một thành phần độc lập để test đơn giản hơn.

### 5.5. Tránh dữ liệu nhạy cảm trong Dummy

Không đưa vào Dummy:

- Email hoặc số điện thoại của nhân viên thật.
- Token, password hoặc API key.
- Nội dung cuộc họp thật.
- ID có thể truy ngược tới dữ liệu production.
- Credential dùng chung.

Dùng dữ liệu tổng hợp có tiền tố test và domain dành riêng cho kiểm thử.

## 6. Dummy không được vô tình ảnh hưởng đến kết quả

### 6.1. Giá trị giữ chỗ vẫn có thể được code đọc

Một object có thể trông như Dummy nhưng thực tế lại được dùng:

- Hàm đọc field của object.
- Constructor lưu và dùng object về sau.
- Getter có side effect.
- Lazy property khởi tạo kết nối.
- Serializer đọc toàn bộ field.
- Logging ghi nội dung object.
- Object được chuyển tới dependency khác.

Do đó, việc đặt tên UNUSED không chứng minh object thực sự không được sử dụng.

### 6.2. Kiểm tra đường thực thi

Để xác định tham số có thật sự không được dùng trong scenario:

1. Đọc code hoặc contract của đường thực thi liên quan.
2. Kiểm tra nhánh điều kiện và method được gọi.
3. Kiểm tra constructor, getter và serializer nếu có.
4. Quan sát tương tác bằng Spy/Mock khi cần.
5. Chạy test với giá trị giữ chỗ tối thiểu.
6. Kiểm tra kết quả có phụ thuộc vào giá trị Dummy không.
7. Khi thay đổi implementation, review lại giả định.

Không phải test nào cũng cần instrument mọi trường. Chọn mức quan sát phù hợp với rủi ro.

### 6.3. Dùng giá trị sentinel để phát hiện truy cập ngoài dự kiến

Một giá trị sentinel có thể giúp nhận diện khi code vô tình dùng tham số:

- Một object chỉ có trường tối thiểu.
- Getter ném lỗi nếu bị gọi, nếu ngôn ngữ/framework cho phép.
- Một proxy test ghi nhận việc đọc property.
- Một Mock được cấu hình fail nếu có tương tác ngoài dự kiến.

Khi dùng cơ chế fail-on-use, hãy chắc chắn test đang kiểm tra đúng điều kiện: nếu tham số thực sự không được dùng, test sẽ hoàn thành; nếu code truy cập, test sẽ báo rõ. Đây là cơ chế phát hiện việc dùng nhầm, không phải cách biến Dummy thành một dependency có hành vi nghiệp vụ.

### 6.4. Đừng để Dummy làm test luôn xanh

Ví dụ NotificationGateway Dummy bỏ qua mọi lệnh gửi. Nếu test mục tiêu là “booking Confirmed phát một notification event”, dùng Dummy sẽ làm mất khả năng quan sát và test có thể Pass dù event không được phát.

Trong trường hợp đó, dùng Mock để xác minh lệnh gửi hoặc Fake gateway ghi lại message. Dummy chỉ phù hợp nếu notification hoàn toàn nằm ngoài claim của test.

## 7. Dummy trong các cấp độ kiểm thử

### 7.1. Unit testing

Dummy thường hữu ích trong unit test khi constructor hoặc method yêu cầu một tham số không liên quan đến hành vi đang kiểm tra.

Ví dụ: test hàm tính thời lượng, format tên hoặc validate một trường độc lập. Các dependency không được dùng trong nhánh có thể là Dummy.

Nếu unit test cần kết quả từ collaborator, dùng Stub. Nếu cần kiểm tra collaborator được gọi, dùng Mock/Spy. Nếu cần hành vi lưu trữ đơn giản, dùng Fake.

### 7.2. Component testing

Trong test một component, Dummy có thể hoàn thiện đầu vào của component khi một context hoặc metadata không tham gia vào scenario.

Cần xác định ranh giới component: nếu context đi qua boundary hoặc tạo side effect, không thể mặc định nó là Dummy.

### 7.3. Integration testing

Dummy ít phù hợp hơn ở integration test vì mục tiêu thường là xác minh tương tác giữa các thành phần. Tuy vậy, một tham số ngoài phạm vi integration có thể vẫn được giữ chỗ nếu contract cho phép và nó không tham gia vào luồng.

Ví dụ, một test tích hợp Booking API với database có thể không cần một metadata field phục vụ analytics. Nhưng nếu audit event là một phần yêu cầu tích hợp, không được thay audit service bằng Dummy.

### 7.4. System và end-to-end testing

Trong system/E2E test, thường nên xác minh luồng từ góc nhìn hệ thống. Dummy chỉ phù hợp ở các điểm mở rộng test harness hoặc dữ liệu không thuộc claim và được thiết kế để bỏ qua rõ ràng.

Không thay thế dependency thực của sản phẩm bằng Dummy nếu mục tiêu là kiểm tra tích hợp, resilience hoặc trải nghiệm người dùng.

### 7.5. Bảng lựa chọn theo cấp độ

| Cấp độ | Vai trò Dummy có thể phù hợp | Cảnh báo |
| --- | --- | --- |
| Unit | Tham số không dùng trong method | Không che dependency thực sự ảnh hưởng kết quả |
| Component | Metadata ngoài phạm vi component | Kiểm tra ranh giới và contract |
| Integration | Trường phụ không tham gia luồng tích hợp | Không bỏ qua collaborator thuộc mục tiêu |
| System | Context của test harness không thuộc claim | Không giả lập mất tích hợp cần xác minh |
| End-to-end | Thường rất hạn chế | Giữ các dependency người dùng thực sự tương tác |

## 8. Ví dụ: test tính thời lượng booking

### 8.1. Yêu cầu giả định

Một helper nhận:

- start time.
- end time.
- audit context.

Quy tắc: thời lượng bằng end time trừ start time; nếu end không sau start, trả lỗi validation. Audit context chỉ phục vụ một luồng khác và không tham gia helper này.

### 8.2. Test case với Dummy

**TC-DUMMY-DURATION-01 — Tính thời lượng không phụ thuộc audit context**

- **Mục tiêu:** xác minh helper tính thời lượng đúng.
- **Test basis:** quy tắc duration đã được xác nhận.
- **Precondition:** helper được gọi với giá trị phút trong cùng ngày.
- **Input:** start = 540, end = 630; DummyAuditContext tối thiểu.
- **Steps:** gọi helper → đọc kết quả.
- **Expected:** kết quả là 90 phút.
- **Oracle:** đối chiếu phép trừ theo quy tắc.
- **Evidence:** test ID, input, actual, build và test run.
- **Giới hạn:** test không kiểm tra audit logging hoặc việc truyền context.

### 8.3. Test biên

| Start | End | Expected theo quy tắc giả định | Dummy có vai trò gì? |
| ---: | ---: | --- | --- |
| 540 | 630 | 90 phút | Chỉ hoàn thiện tham số |
| 540 | 540 | Validation error | Không ảnh hưởng oracle |
| 630 | 540 | Validation error | Không ảnh hưởng oracle |
| 540 | 600 | 60 phút | Chỉ hoàn thiện tham số |

Dummy không làm cho các test biên đúng. Expected vẫn đến từ test basis và oracle.

## 9. Ví dụ: constructor quá nhiều dependency

### 9.1. Vấn đề

Một lớp BookingService cần tám dependency trong constructor. Test chỉ kiểm tra phương thức formatConfirmationMessage, nhưng vẫn phải tạo đủ tám object.

Một cách ngắn hạn là truyền Dummy cho các dependency không được sử dụng trong method. Tuy nhiên, nếu nhiều test liên tục phải tạo hàng loạt Dummy, đây là tín hiệu thiết kế:

- Lớp có thể đang có quá nhiều trách nhiệm.
- Constructor có thể gom dependency của nhiều use case.
- Một số method có thể thuộc service khác.
- Test có thể phụ thuộc vào cấu trúc nội bộ quá nhiều.

### 9.2. Cải thiện thiết kế

Có thể tách một thành phần nhỏ:

~~~text
BookingService
    - BookingRepository
    - NotificationGateway
    - AuditService
    - CalendarGateway

ConfirmationMessageFormatter
    - format(booking)
~~~

Test formatter chỉ cần input booking và không cần Dummy cho repository, notification hay calendar.

### 9.3. Khi nào giữ Dummy?

Nếu việc tách lớp không nằm trong phạm vi thay đổi hiện tại và constructor contract chưa thể sửa, Dummy có thể là giải pháp test tạm thời. Hãy ghi rõ:

- Vì sao tham số không liên quan.
- Test nào dùng Dummy.
- Giả định nào cần review nếu implementation đổi.
- Có cần tạo task cải thiện thiết kế hay không.

Không biến workaround thành kiến trúc vĩnh viễn mà không đánh giá.

## 10. Rủi ro và anti-pattern khi dùng Dummy

### 10.1. Dummy có hành vi ngoài dự kiến

Một object giữ chỗ lại mở kết nối, ghi log, gọi network hoặc thay đổi trạng thái khi được khởi tạo. Khi đó nó không còn là placeholder vô hại.

Cách phòng tránh:

- Constructor nhẹ, không có side effect.
- Không khởi tạo client thật.
- Không dùng dữ liệu thật.
- Ưu tiên object immutable và tối thiểu.
- Kiểm tra setup có phát sinh I/O không.

### 10.2. Dùng Dummy ở vị trí cần Stub

Nếu logic đọc dữ liệu từ dependency, một Dummy rỗng có thể gây null error hoặc trả giá trị mặc định không đúng. Test không đạt mục tiêu.

Cách xử lý: dùng Stub với phản hồi đã định trước và assertion đúng expected.

### 10.3. Dùng Dummy ở vị trí cần Mock

Nếu test cần xác minh không gửi notification, một Dummy im lặng không chứng minh điều đó. Code có thể gọi Dummy nhiều lần mà test vẫn xanh.

Cách xử lý: dùng Mock/Spy và assertion về số lần gọi, đối số hoặc thứ tự nếu đó là contract.

### 10.4. Dummy che lỗi thiết kế

Quá nhiều Dummy có thể cho thấy constructor hoặc method có quá nhiều tham số, interface quá rộng hoặc trách nhiệm chưa tách rõ.

Cách xử lý:

- Review dependency graph.
- Tách interface theo use case.
- Dùng parameter object có ý nghĩa.
- Tách pure function khỏi service có side effect.
- Dùng builder/factory để tạo object test hợp lệ.
- Chỉ giữ Dummy cho tham số thực sự không được dùng.

### 10.5. Dummy làm sai dữ liệu nghiệp vụ

Nếu Dummy có ID, tenant hoặc role không hợp lệ nhưng code vô tình đọc nó, kết quả test có thể không đại diện hoặc bị lệch.

Cách xử lý:

- Dùng sentinel rõ nghĩa.
- Không giả định giá trị mặc định là vô hại.
- Kiểm tra đường thực thi.
- Nếu dữ liệu ảnh hưởng business rule, dùng fixture hợp lệ thay vì Dummy.

### 10.6. Quá nhiều Dummy khiến test khó đọc

Một lời gọi có sáu tham số đều là Dummy khiến người đọc khó hiểu tham số nào quan trọng. Cân nhắc:

- Named argument.
- Builder với giá trị mặc định hợp lệ.
- Factory tạo context test.
- Tách method.
- Parameter object có ý nghĩa.
- Constructor riêng cho use case nếu phù hợp với thiết kế.

## 11. Cách kiểm tra Dummy có thật sự không được sử dụng

### 11.1. Kiểm tra từ code và contract

Xác định:

- Method có đọc field/getter không?
- Dependency có được lưu và dùng về sau không?
- Có chuyển tiếp tham số sang collaborator không?
- Serializer/logging có đọc object không?
- Có callback hoặc lazy evaluation không?
- Có nhánh khác của test case kích hoạt nó không?

### 11.2. Kiểm tra bằng Spy hoặc Mock trong một test riêng

Nếu cần chứng minh collaborator không được gọi, có thể tạo một test dùng Mock với expectation không có lời gọi. Đây là test về tương tác, không còn là test dùng Dummy thuần túy.

Ví dụ:

~~~text
Arrange:
    notificationMock expects zero calls

Act:
    calculateDuration(start, end, auditContext)

Assert:
    duration = 90
    notificationMock received zero calls
~~~

### 11.3. Kiểm tra độ nhạy của kết quả

Thay Dummy bằng hai giá trị giữ chỗ khác nhau, cả hai đều hợp lệ theo kiểu nhưng khác nội dung. Nếu kết quả thay đổi, tham số có thể đang ảnh hưởng logic hoặc test basis chưa đầy đủ.

Đây chỉ là kỹ thuật chẩn đoán. Không chứng minh tuyệt đối rằng object không được truy cập, đặc biệt khi việc truy cập không ảnh hưởng output quan sát được.

### 11.4. Kiểm tra side effect lúc khởi tạo

Đảm bảo Dummy không:

- Mở socket hoặc database connection.
- Đọc file nhạy cảm.
- Ghi dữ liệu.
- Gửi notification.
- Tạo thread hoặc timer.
- Gọi external service.

Một placeholder tốt nên đơn giản, nhanh và không tạo tác động ngoài ý muốn.

## 12. Chọn Dummy, thiết kế lại API hay dùng cơ chế khác?

### 12.1. Cây quyết định

~~~mermaid
flowchart TD
    A["Test cần truyền một tham số/dependency"] --> B{"Hành vi đang kiểm tra có đọc hoặc gọi nó?"}
    B -->|"Không"| C{"Contract bắt buộc tham số?"}
    C -->|"Có"| D["Có thể dùng Dummy tối thiểu"]
    C -->|"Không"| E["Cân nhắc bỏ tham số hoặc tách API"]
    B -->|"Có, cần giá trị cố định"| F["Dùng Stub"]
    B -->|"Có, cần xác minh tương tác"| G["Dùng Mock hoặc Spy"]
    B -->|"Có, cần triển khai hoạt động đơn giản"| H["Dùng Fake"]
    D --> I["Xác minh không có side effect và ghi rõ giới hạn"]
    E --> I
    F --> I
    G --> I
    H --> I
~~~

### 12.2. Các câu hỏi quyết định

- Test objective là gì?
- Tham số có ảnh hưởng kết quả không?
- Có cần kiểm tra lời gọi hay không?
- Có cần dữ liệu phản hồi cố định không?
- Có cần triển khai lưu trữ/hoạt động thực không?
- Interface có bắt buộc tham số không?
- Dummy có tạo side effect khi khởi tạo không?
- Nhiều Dummy có cho thấy thiết kế cần cải thiện không?

### 12.3. Khi nào không nên dùng Dummy?

Không dùng Dummy nếu:

- Dependency là một phần của claim.
- Test cần xác minh tương tác.
- Test cần phản hồi từ dependency.
- Dữ liệu tham số ảnh hưởng quyền, tenant hoặc trạng thái.
- Dummy có thể che giấu việc code gọi nhầm collaborator.
- Việc tạo Dummy đòi hỏi cấu hình phức tạp hơn dùng fixture đúng.

## 13. Quản lý Dummy trong test suite

### 13.1. Tạo factory hoặc helper khi lặp lại

Nếu nhiều test cần cùng một placeholder, có thể tạo helper:

~~~typescript
function unusedAuditContext(): AuditContext {
  return {
    actorId: "TEST-NOT-USED",
    source: "test-placeholder"
  };
}
~~~

Helper cần tên rõ, không chứa dữ liệu thật và không có side effect. Tránh tạo một factory quá tổng quát khiến người đọc không biết object nào được tạo.

### 13.2. Tránh shared mutable Dummy

Nếu Dummy có thể bị thay đổi, dùng chung giữa nhiều test có thể gây phụ thuộc thứ tự. Ưu tiên:

- Immutable object.
- Factory tạo mới cho mỗi test.
- Không lưu trạng thái toàn cục.
- Không chia sẻ object mutable giữa test song song.

### 13.3. Review khi interface thay đổi

Khi constructor hoặc interface thêm field/method:

- Xem Dummy có cần cập nhật type không.
- Xác minh field mới có thật sự không liên quan.
- Kiểm tra default có làm sai nghĩa không.
- Review test dùng Dummy.
- Không thêm giá trị tùy tiện chỉ để compiler hết báo lỗi.
- Nếu tham số mới có ý nghĩa nghiệp vụ, cập nhật test basis và test design.

### 13.4. Không để Dummy trở thành dữ liệu production

Đặt tên, namespace và ID test riêng. Tránh để Dummy record được ghi vào production hoặc external system thật. Nếu test chạy gần production, kiểm soát môi trường và side effect rõ ràng.

## 14. Bài thực hành: xác định tham số nào cần Dummy

### 14.1. Tình huống

Một lớp BookingPolicyEvaluator có method đánh giá thời lượng và quyền đặt phòng. Constructor nhận:

- Clock.
- UserDirectory.
- AuditContext.
- NotificationGateway.
- FeatureFlagProvider.

Hai test cần viết:

- Test A: kiểm tra thời lượng hợp lệ từ start/end.
- Test B: kiểm tra user có quyền đặt phòng theo role và tenant.

**Nhiệm vụ:**

1. Xác định tham số nào có thể là Dummy trong Test A.
2. Xác định dependency nào cần Stub để điều khiển thời gian.
3. Xác định dependency nào cần Mock/Spy nếu muốn xác minh không gửi notification.
4. Với Test B, xác định vì sao UserDirectory không thể là Dummy nếu quyền được đọc từ đó.
5. Đề xuất cách tách thiết kế để Test A không cần khởi tạo năm dependency.
6. Viết một test case có Dummy và nêu rõ claim mà test hỗ trợ.
7. Viết một test riêng để xác minh collaborator không được gọi.
8. Liệt kê rủi ro nếu Dummy chứa tenant ID hoặc role không hợp lệ nhưng code vô tình đọc chúng.

### 14.2. Gợi ý phân tích

| Thành phần | Test A: tính thời lượng | Test B: đánh giá quyền |
| --- | --- | --- |
| Clock | Có thể không cần nếu input là thời điểm cố định; nếu method đọc clock thì dùng Stub | Có thể cần nếu policy phụ thuộc thời gian |
| UserDirectory | Dummy nếu chắc chắn không được đọc; nếu lấy role/tenant thì cần Stub/Fake | Stub/Fake phù hợp để cung cấp user và membership |
| AuditContext | Có thể là Dummy nếu không được dùng | Có thể là Dummy nếu không thuộc claim |
| NotificationGateway | Dummy nếu không được gọi và không phải claim; Mock nếu cần xác minh zero calls | Tương tự, tùy hành vi |
| FeatureFlagProvider | Dummy nếu nhánh không đọc; Stub nếu flag điều khiển logic | Stub nếu policy phụ thuộc feature flag |

Không có câu trả lời cố định chỉ dựa vào tên dependency. Vai trò phụ thuộc vào đường thực thi và claim của từng test.

### 14.3. Tiêu chí tự đánh giá

Bài làm tốt khi:

- Xác định đúng tham số không được sử dụng.
- Không dùng Dummy thay cho dữ liệu mà logic cần đọc.
- Phân biệt Dummy với Stub/Mock/Fake/Spy.
- Nêu được bằng chứng cho giả định “không được sử dụng”.
- Nhận diện được dấu hiệu thiết kế quá nhiều dependency.
- Giới hạn kết luận đúng với test đã chạy.

## 15. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách làm tốt hơn |
| --- | --- | --- |
| Gọi mọi test double là Dummy | Chọn sai công cụ và mất mục tiêu kiểm tra | Phân biệt vai trò từng loại |
| Dùng Dummy để cung cấp kết quả | Logic nhận dữ liệu không phù hợp hoặc test không kiểm soát được output | Dùng Stub |
| Dùng Dummy để xác minh không gọi | Test không phát hiện lời gọi ngoài ý muốn | Dùng Mock/Spy |
| Dummy chứa dữ liệu thật | Rò rỉ thông tin không cần thiết | Dùng sentinel hoặc synthetic value |
| Dummy có constructor side effect | Test tạo kết nối hoặc thay đổi trạng thái ngoài ý muốn | Dùng object tối thiểu, không I/O |
| Thêm default tùy tiện khi interface đổi | Che thay đổi contract hoặc lỗi thiết kế | Review vai trò và test basis |
| Quá nhiều Dummy trong một test | Test khó đọc, constructor có thể quá rộng | Builder, factory hoặc tách lớp |
| Không kiểm tra object có bị đọc | Giả định sai về vai trò Dummy | Review code/contract và quan sát tương tác |
| Dùng chung Dummy mutable | Test phụ thuộc thứ tự hoặc chạy song song bị nhiễu | Immutable hoặc tạo mới |
| Dùng Dummy trong integration cần kiểm tra dependency | Bỏ qua chính luồng cần xác minh | Dùng collaborator thật hoặc double phù hợp |
| Không ghi giới hạn test | Người đọc suy rộng kết luận | Ghi rõ dependency bị bỏ qua |

## 16. Mẫu hồ sơ sử dụng trong dự án

### 16.1. Dummy decision record

~~~text
Test ID:
Test objective / claim:
Parameter or dependency:
Why it is not used in this scenario:
Test basis / contract:
Dummy representation:
Required type / minimal fields:
Potential side effects:
How non-use was checked:
What this test does not verify:
Owner / review date:
~~~

### 16.2. Test double selection record

~~~text
Collaborator:
Does the test need its behavior?
Does the test need a fixed response?
Does the test need interaction verification?
Does the test need a working lightweight implementation?
Selected double (Dummy / Stub / Mock / Fake / Spy / Real):
Reason:
Evidence / assertions:
Limitations:
~~~

### 16.3. Review checklist

- [ ] Dummy chỉ được dùng để hoàn thiện đầu vào.
- [ ] Đối tượng đúng kiểu và có giá trị tối thiểu hợp lệ.
- [ ] Không chứa dữ liệu thật, secret hoặc ID production.
- [ ] Không có side effect khi tạo hoặc truyền.
- [ ] Đường thực thi không đọc hoặc gọi Dummy ngoài dự kiến.
- [ ] Nếu cần kết quả cố định, đã cân nhắc Stub.
- [ ] Nếu cần xác minh tương tác, đã cân nhắc Mock/Spy.
- [ ] Nếu cần hành vi lưu trữ, đã cân nhắc Fake.
- [ ] Số lượng Dummy không che giấu vấn đề thiết kế.
- [ ] Giới hạn của test được ghi rõ.

## 17. Tổng kết: Dummy chỉ hoàn thiện đầu vào, không thay thế hành vi cần kiểm tra

Dummy là một test double có vai trò hẹp: nó được truyền vào để đáp ứng chữ ký method, constructor hoặc interface, nhưng không được sử dụng trong hành vi mà test đang kiểm tra. Vì vậy, Dummy phù hợp khi tham số không liên quan đến claim và contract vẫn yêu cầu phải truyền nó.

Hãy nhớ sáu nguyên tắc:

1. **Bắt đầu từ test objective:** xác định tham số có ảnh hưởng đến hành vi đang kiểm tra không.
2. **Dùng giá trị tối thiểu:** đúng kiểu, rõ nghĩa, không có dữ liệu nhạy cảm hoặc side effect.
3. **Phân biệt vai trò:** Stub cung cấp phản hồi, Mock xác minh tương tác, Fake cung cấp triển khai đơn giản, Spy quan sát lời gọi.
4. **Xác minh giả định không sử dụng:** không dựa vào tên UNUSED để kết luận object không bị đọc.
5. **Nhận diện vấn đề thiết kế:** quá nhiều Dummy có thể chỉ ra constructor hoặc service có trách nhiệm quá rộng.
6. **Giới hạn kết luận:** test dùng Dummy không chứng minh dependency bị bỏ qua hoạt động đúng.

Một Dummy tốt giúp test tập trung vào hành vi mục tiêu. Một Dummy đặt sai chỗ có thể làm test xanh trong khi dependency quan trọng chưa hề được kiểm tra. Hãy chọn test double theo điều cần chứng minh và ghi rõ phần nào nằm ngoài phạm vi của test.
