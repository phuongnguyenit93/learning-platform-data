# Thiết kế test double theo hợp đồng của dependency

Một thành phần phần mềm hiếm khi hoạt động độc lập. Dịch vụ ghi danh có thể gọi kho dữ liệu, cổng thanh toán, bộ gửi thông báo, đồng hồ hệ thống và dịch vụ quản lý quyền. Khi kiểm thử một thành phần, việc gọi dependency thật có thể làm test chậm, khó tái lập, tốn chi phí hoặc phụ thuộc môi trường bên ngoài. **Test double** là một đối tượng thay thế được dùng trong test để mô phỏng một dependency tại ranh giới đã xác định.

Test double chỉ hữu ích khi nó phản ánh đúng những gì thành phần đang kiểm thử được phép kỳ vọng từ dependency. Nếu một mock luôn trả về thành công dù dependency thật có thể timeout, nếu fake bỏ qua quy tắc duy nhất của kho dữ liệu, hoặc nếu test kiểm tra thứ tự gọi nội bộ không thuộc hợp đồng, bộ test có thể tạo cảm giác an toàn sai.

Thiết kế test double theo hợp đồng nghĩa là bắt đầu từ giao diện và hành vi được dependency cam kết: đầu vào, đầu ra, trạng thái, lỗi, tác dụng phụ, tính nhất quán, thứ tự và giới hạn thời gian. Sau đó chọn loại test double phù hợp với câu hỏi cần kiểm tra. Bài học này giúp phân biệt dummy, stub, fake, spy và mock; chọn mức mô phỏng phù hợp; kiểm tra độ trung thực của double; và tránh để test bị khóa vào chi tiết triển khai.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích ranh giới dependency và vai trò của test double.
- Phân biệt dummy, stub, fake, spy và mock.
- Xác định hợp đồng của dependency trước khi viết double.
- Chọn loại double theo mục tiêu kiểm thử và loại hành vi cần quan sát.
- Mô phỏng phản hồi thành công, lỗi, timeout, retry và trạng thái có ý nghĩa.
- Thiết kế fake đủ trung thực mà không xây dựng lại toàn bộ dependency.
- Dùng contract test để kiểm tra double và dependency thật theo cùng một hợp đồng.
- Tránh over-mocking và assertion phụ thuộc chi tiết triển khai.
- Kiểm tra dependency bất đồng bộ, có trạng thái hoặc có tác dụng phụ.
- Duy trì test double khi hợp đồng dependency thay đổi.

## 1. Ranh giới dependency và test double

Một dependency là thành phần mà mã đang kiểm thử cần gọi hoặc dựa vào. Dependency có thể nằm trong cùng tiến trình, trong cùng ứng dụng hoặc ở hệ thống bên ngoài.

Ví dụ trong quy trình ghi danh:

- EnrollmentService gọi EnrollmentRepository để lưu bản ghi.
- EnrollmentService gọi PaymentGateway để thu phí.
- EnrollmentService gọi CourseCatalog để kiểm tra khóa học còn mở và còn chỗ.
- EnrollmentService gọi NotificationClient để gửi thông báo.
- EnrollmentService dùng Clock để xác định thời hạn.

Khi kiểm thử EnrollmentService, ta có thể thay một hoặc nhiều dependency bằng test double. Test vẫn chạy logic của EnrollmentService nhưng kiểm soát được phản hồi và quan sát tương tác ở ranh giới.

### 1.1. Vì sao cần test double?

Test double có thể giúp:

- Tái lập lỗi hiếm gặp như timeout, từ chối thanh toán hoặc phản hồi sai định dạng.
- Tránh phụ thuộc mạng, database, nhà cung cấp bên ngoài hoặc thời gian thực.
- Kiểm soát dữ liệu và trạng thái để test một nhánh cụ thể.
- Xác minh một tác dụng phụ quan trọng có được yêu cầu hay không.
- Chạy test nhanh và ổn định hơn.
- Kiểm tra hành vi của thành phần mà không cần dựng toàn bộ hệ thống.

Tuy nhiên, test double không chứng minh dependency thật hoạt động đúng. Một fake repository trong bộ nhớ có thể không phản ánh transaction, collation, khóa đồng thời hoặc tính nhất quán của database thật. Vì vậy cần phối hợp unit test với contract test và integration test ở ranh giới quan trọng.

### 1.2. Ranh giới cần được xác định rõ

Ranh giới là nơi thành phần trao đổi dữ liệu hoặc quyền điều khiển với dependency. Nó thường là:

- Interface hoặc port trong kiến trúc.
- Hàm gọi thư viện hoặc SDK.
- HTTP client, message publisher hoặc consumer.
- Repository hoặc adapter truy cập dữ liệu.
- Clock, random source hoặc hệ thống tệp.

Test double nên được đặt tại ranh giới ổn định. Nếu thay trực tiếp nhiều hàm nội bộ hoặc private method, test có thể bị phụ thuộc vào cấu trúc code và thất bại khi refactor dù hành vi bên ngoài không đổi.

## 2. Hợp đồng của dependency gồm những gì?

Không nên định nghĩa hợp đồng chỉ bằng chữ ký hàm. Một interface có thể cho biết tên phương thức và kiểu dữ liệu, nhưng không nói hết ý nghĩa của chúng.

Hợp đồng dependency cần xem xét:

| Thành phần | Câu hỏi cần trả lời |
|---|---|
| Giao diện | Phương thức, tham số, kiểu dữ liệu và giá trị trả về là gì? |
| Ngữ nghĩa đầu vào | Giá trị nào hợp lệ, giá trị nào bị từ chối? |
| Ngữ nghĩa đầu ra | Thành công, không tìm thấy và trạng thái trung gian được biểu diễn thế nào? |
| Tác dụng phụ | Có ghi dữ liệu, phát sự kiện, gửi tiền hoặc thay đổi trạng thái không? |
| Lỗi | Exception, mã lỗi hoặc kết quả lỗi nào có thể xuất hiện? |
| Tính lặp | Gọi lại cùng yêu cầu có tạo tác dụng phụ trùng không? |
| Thứ tự | Các thao tác có yêu cầu trình tự hoặc phụ thuộc nhau không? |
| Tính nhất quán | Dữ liệu đọc sau khi ghi có xuất hiện ngay không? |
| Thời gian | Có timeout, deadline hoặc giới hạn thời gian phản hồi không? |
| Đồng thời | Nhiều lời gọi cùng lúc được xử lý thế nào? |
| Vòng đời | Có mở/đóng, acquire/release hoặc cleanup không? |
| Phiên bản | Schema và quy tắc tương thích giữa các phiên bản là gì? |

Không phải dependency nào cũng cần mọi mục. Hãy xác định các phần có ảnh hưởng đến hành vi đang kiểm thử và rủi ro của hệ thống.

### 2.1. Hợp đồng chức năng và hợp đồng vận hành

Hợp đồng chức năng mô tả ý nghĩa của yêu cầu và phản hồi. Ví dụ, reserveSeat(courseId, learnerId) chỉ tạo reservation khi khóa học còn chỗ và người học đủ điều kiện.

Hợp đồng vận hành mô tả cách dependency hoạt động trong môi trường: timeout, retry, giới hạn tốc độ, thứ tự sự kiện, tính sẵn sàng, bảo mật và khả năng phục hồi.

Một stub chỉ trả về true có thể đủ để kiểm tra một nhánh thành công của service. Nhưng nếu service phải xử lý timeout và retry, cần double có thể mô phỏng lỗi và thời điểm xảy ra lỗi theo hợp đồng vận hành.

### 2.2. Hợp đồng không phải chi tiết cài đặt

Hợp đồng nên mô tả điều caller có quyền dựa vào. Ví dụ:

- Caller có thể dựa vào mã lỗi PaymentDeclined.
- Caller có thể dựa vào việc cùng idempotency key không thu tiền hai lần trong thời hạn quy định.
- Caller có thể dựa vào bản ghi đã lưu được trả về với ID ổn định.

Caller thường không nên dựa vào:

- Database dùng câu SQL cụ thể nào.
- Adapter gọi một helper nội bộ bao nhiêu lần.
- Một hàm private được gọi trước hàm private khác.
- Cấu trúc lớp bên trong SDK.

Nếu test kiểm tra các chi tiết này mà chúng không thuộc hợp đồng, việc refactor có thể làm test hỏng dù hành vi vẫn đúng.

## 3. Các loại test double

Tên gọi có thể được dùng khác nhau giữa tài liệu và framework. Bảng sau dùng cách phân loại phổ biến trong kiểm thử.

| Loại | Vai trò chính | Ví dụ |
|---|---|---|
| Dummy | Được truyền vào nhưng không dùng | Đối tượng placeholder để hoàn thành tham số constructor |
| Stub | Trả về phản hồi được thiết lập trước | Repository trả một khóa học cố định |
| Fake | Triển khai đơn giản nhưng có hành vi thật ở mức giới hạn | Repository trong bộ nhớ hỗ trợ lưu và truy vấn |
| Spy | Ghi nhận lời gọi hoặc dữ liệu đã nhận | Ghi lại sự kiện được publish |
| Mock | Định nghĩa kỳ vọng tương tác và kiểm tra chúng | Xác minh cổng thanh toán nhận đúng amount và idempotency key |

Một đối tượng có thể kết hợp nhiều vai trò, nhưng cần biết test đang dựa vào hành vi nào. Tránh gọi mọi test double là mock vì điều đó làm mờ sự khác biệt giữa phản hồi, trạng thái và kỳ vọng tương tác.

### 3.1. Dummy

Dummy là đối tượng được cung cấp để đáp ứng chữ ký hoặc cấu trúc cần thiết nhưng không được dùng trong test đó.

Ví dụ:

~~~typescript
const unusedLogger = {} as Logger;
const service = new EnrollmentService(repository, unusedLogger);
~~~

Dummy không cần mô phỏng hành vi vì test không đi qua nhánh dùng logger. Nếu code bắt đầu sử dụng logger trong đường đi đang kiểm tra, dummy có thể gây lỗi hoặc không đủ khả năng đáp ứng.

Chỉ dùng dummy khi dependency thực sự không liên quan đến mục tiêu test. Nếu dependency có tác dụng phụ quan trọng, không nên thay bằng placeholder im lặng.

### 3.2. Stub

Stub trả về dữ liệu hoặc lỗi đã được thiết lập trước để kiểm soát đường đi.

Ví dụ:

~~~typescript
const courseCatalog = {
  getCourse: async () => ({
    id: "course-101",
    registrationOpen: true,
    remainingSeats: 3
  })
};
~~~

Stub phù hợp khi câu hỏi là “service phản ứng thế nào nếu dependency trả về dữ liệu này?”. Nó không nhất thiết xác minh dependency được gọi đúng bao nhiêu lần hoặc với tham số nào.

Có thể thiết lập stub cho:

- Thành công.
- Không tìm thấy.
- Từ chối nghiệp vụ.
- Exception.
- Timeout.
- Dữ liệu thiếu hoặc sai schema.
- Các phản hồi khác nhau theo lần gọi.

Không nên để stub luôn trả thành công trong mọi test nếu nhánh lỗi là một phần của hợp đồng cần bảo vệ.

### 3.3. Fake

Fake là triển khai đơn giản có hành vi thực tế ở mức giới hạn. Ví dụ, một fake repository lưu bản ghi trong Map và hỗ trợ truy vấn theo ID.

~~~typescript
class InMemoryEnrollmentRepository {
  private records = new Map<string, Enrollment>();

  async save(enrollment: Enrollment): Promise<void> {
    this.records.set(enrollment.id, enrollment);
  }

  async findById(id: string): Promise<Enrollment | undefined> {
    return this.records.get(id);
  }
}
~~~

Fake phù hợp khi test cần tương tác trạng thái qua nhiều thao tác, ví dụ lưu ghi danh rồi đọc lại. Nó có thể đơn giản hơn database thật nhưng cần giữ các quy tắc quan trọng của hợp đồng.

Một fake repository không nên âm thầm bỏ qua uniqueness nếu hợp đồng yêu cầu mã ghi danh duy nhất. Nếu test dựa vào tính duy nhất, fake cần mô phỏng quy tắc đó hoặc test phải dùng integration test với database thật.

### 3.4. Spy

Spy ghi lại tương tác để test có thể kiểm tra sau khi hành động xảy ra.

Ví dụ:

~~~typescript
class RecordingEventPublisher implements EventPublisher {
  readonly events: DomainEvent[] = [];

  async publish(event: DomainEvent): Promise<void> {
    this.events.push(event);
  }
}
~~~

Test có thể kiểm tra event nào được phát, payload có đúng và số lần phát có phù hợp không.

Spy hữu ích khi tương tác là một phần của hợp đồng, chẳng hạn service phải phát EnrollmentConfirmed sau khi ghi danh thành công. Không nên kiểm tra mọi lời gọi nội bộ chỉ vì spy có thể ghi nhận chúng.

### 3.5. Mock

Mock định nghĩa kỳ vọng về tương tác: phương thức nào được gọi, với đối số nào, bao nhiêu lần và trong một số trường hợp theo thứ tự nào.

Ví dụ giả mã:

~~~typescript
const paymentGateway = mock<PaymentGateway>();
expect(paymentGateway.charge).toHaveBeenCalledWith({
  orderId: "order-42",
  amount: 120000,
  idempotencyKey: "enroll-42"
});
~~~

Mock phù hợp khi tương tác với dependency chính là hành vi cần xác minh, ví dụ:

- Không gọi cổng thanh toán khi người học không đủ điều kiện.
- Gửi đúng số tiền và đơn vị tiền tệ.
- Dùng idempotency key theo hợp đồng.
- Không phát event xác nhận nếu lưu dữ liệu thất bại.

Mock có thể làm test mong manh nếu kỳ vọng quá chi tiết. Chỉ kiểm tra các tương tác có ý nghĩa bên ngoài ranh giới, không kiểm tra mọi lời gọi helper hoặc thứ tự nội bộ không được cam kết.

## 4. Chọn loại double theo câu hỏi kiểm thử

Hãy bắt đầu bằng câu hỏi cần trả lời, sau đó chọn double. Không nên bắt đầu từ framework hoặc loại mock đang quen dùng.

| Câu hỏi | Double thường phù hợp | Lý do |
|---|---|---|
| Nếu dependency trả về một khóa học đã đóng thì service phản ứng ra sao? | Stub | Cần điều khiển phản hồi |
| Lưu rồi đọc lại có giữ đúng trạng thái không? | Fake | Cần mô phỏng hành vi có trạng thái |
| Service có phát event xác nhận sau thành công không? | Spy | Cần quan sát tác dụng phụ |
| Service có gọi thanh toán đúng amount không? | Mock hoặc spy | Tương tác ở ranh giới là điều cần xác minh |
| Dependency không liên quan có thể bỏ qua trong test này không? | Dummy | Chỉ cần đáp ứng cấu trúc |
| Adapter có tuân thủ giao thức thực tế không? | Dependency thật trong contract/integration test | Double không đủ chứng minh tương thích |

### 4.1. State verification và interaction verification

Có hai cách quan sát thường gặp:

- **State verification:** kiểm tra trạng thái sau hành động. Ví dụ, sau khi ghi danh, repository chứa một bản ghi có trạng thái Confirmed.
- **Interaction verification:** kiểm tra tương tác đã xảy ra. Ví dụ, service gửi yêu cầu thanh toán với amount và idempotency key đúng.

Ưu tiên state verification khi kết quả có thể quan sát trực tiếp và hợp đồng tập trung vào trạng thái. Dùng interaction verification khi tác dụng phụ hoặc lời gọi tới dependency là một phần của hợp đồng mà không thể quan sát đầy đủ qua trạng thái cuối.

Không nên xác minh tương tác chỉ để chứng minh code đã đi qua một dòng. Một lời gọi nội bộ có thể thay đổi khi refactor mà không làm thay đổi hành vi.

### 4.2. Một test không cần mock mọi dependency

Nếu test dùng fake repository và stub course catalog, không nhất thiết phải mock logger, clock, mapper và mọi helper khác. Mỗi double thêm vào làm tăng thiết lập và có thể tạo một mô hình khác xa hệ thống thật.

Hãy chỉ thay dependency khi cần kiểm soát hoặc quan sát nó. Với dependency đơn giản, ổn định và không tạo tác dụng phụ đáng kể, có thể dùng implementation thật trong test.

## 5. Xác định hợp đồng trước khi tạo double

Một cách làm có hệ thống là viết bảng hợp đồng nhỏ cho từng dependency.

Ví dụ PaymentGateway:

| Thành phần | Hợp đồng cần xác định |
|---|---|
| Input | order ID, amount, currency, idempotency key |
| Success | Trả payment ID và trạng thái đã thu |
| Decline | Trả lỗi từ chối thanh toán có mã ổn định |
| Timeout | Caller không biết chắc nhà cung cấp đã xử lý hay chưa |
| Retry | Cùng key không tạo khoản thu trùng trong thời hạn cam kết |
| Amount | Số tiền dương, đơn vị tiền tệ được hỗ trợ |
| Side effect | Có thể ghi nợ tài khoản bên ngoài |
| Security | Không ghi thông tin thanh toán nhạy cảm vào log |

Từ bảng này, test double cần hỗ trợ ít nhất những hành vi liên quan đến service:

- Trả thành công.
- Từ chối.
- Timeout sau khi đã nhận yêu cầu.
- Retry với cùng key.
- Phản hồi không hợp lệ nếu service phải xử lý.

Không cần fake toàn bộ giao thức thanh toán nếu test chỉ xác minh service ánh xạ lỗi. Nhưng nếu test xác minh retry/idempotency, double phải mô phỏng trạng thái đã nhận yêu cầu và nhận diện key, nếu không test có thể kiểm tra một mô hình sai.

### 5.1. Hợp đồng đầu vào

Kiểm tra:

- Giá trị bắt buộc và tùy chọn.
- Giới hạn, đơn vị và độ chính xác.
- Chuẩn hóa hoặc mã hóa.
- Giá trị null, rỗng và không hợp lệ.
- Điều kiện quyền và ngữ cảnh gọi.

Double nên từ chối đầu vào sai nếu hợp đồng dependency quy định từ chối. Nếu fake chấp nhận mọi dữ liệu, nó có thể cho test PASS dù service gửi request sai.

### 5.2. Hợp đồng đầu ra và lỗi

Kiểm tra:

- Kiểu và ý nghĩa của kết quả thành công.
- Không tìm thấy khác với lỗi hệ thống như thế nào.
- Exception có được ném hay trả dưới dạng Result.
- Mã lỗi có ổn định không.
- Có giữ correlation ID hoặc cause không.
- Lỗi có thể retry hay không.

Stub nên tạo đúng loại lỗi và trạng thái theo hợp đồng. Đừng dùng một exception tổng quát cho mọi lỗi nếu service cần xử lý khác nhau.

### 5.3. Hợp đồng tác dụng phụ và thứ tự

Một dependency có thể tạo tác dụng phụ bên ngoài. Cần xác định:

- Tác dụng phụ xảy ra khi nào?
- Có được phép gọi lặp không?
- Nếu bước tiếp theo thất bại, có cần bù trừ không?
- Có thứ tự bắt buộc giữa lưu dữ liệu, thu tiền và phát sự kiện không?
- Caller có thể quan sát trạng thái trung gian nào?

Nếu thứ tự không được hợp đồng cam kết, tránh kiểm tra thứ tự cứng trong mock. Nếu thứ tự có ý nghĩa nghiệp vụ, ví dụ chỉ phát event sau khi ghi dữ liệu thành công, cần kiểm tra bằng trạng thái hoặc interaction test có mục tiêu.

## 6. Ví dụ: thiết kế double cho EnrollmentService

Giả sử service có trách nhiệm:

1. Kiểm tra người học và khóa học.
2. Xác nhận khóa học còn chỗ.
3. Thu phí nếu khóa học yêu cầu thanh toán.
4. Lưu ghi danh.
5. Phát sự kiện xác nhận.

Một interface đơn giản:

~~~typescript
interface CourseCatalog {
  getCourse(courseId: string): Promise<Course>;
}

interface PaymentGateway {
  charge(request: ChargeRequest): Promise<PaymentReceipt>;
}

interface EnrollmentRepository {
  save(enrollment: Enrollment): Promise<void>;
  findById(id: string): Promise<Enrollment | undefined>;
}

interface EventPublisher {
  publish(event: DomainEvent): Promise<void>;
}
~~~

### 6.1. Thiết lập các double

Có thể dùng:

- Stub cho CourseCatalog để trả về khóa học đang mở, đóng hoặc hết chỗ.
- Stub cho PaymentGateway để mô phỏng thành công, từ chối và timeout.
- Fake cho EnrollmentRepository để lưu và đọc trạng thái.
- Spy cho EventPublisher để ghi lại sự kiện.

Mỗi double có một vai trò cụ thể. Nếu cần xác minh service không gọi thanh toán khi khóa học đóng, mock hoặc spy ở cổng thanh toán có thể phù hợp hơn stub chỉ trả một kết quả.

### 6.2. Test thành công

**Tiền điều kiện**

- Người học hoạt động và đủ điều kiện.
- Khóa học mở, còn chỗ và có phí.
- PaymentGateway trả receipt thành công.

**Thực hiện**

1. Gọi EnrollmentService.enroll.
2. Đọc bản ghi từ fake repository.
3. Kiểm tra sự kiện trong recording publisher.

**Kết quả cần xác minh**

- Ghi danh được lưu với trạng thái theo hợp đồng.
- Payment ID được liên kết đúng.
- Sự kiện EnrollmentConfirmed được phát với enrollment ID phù hợp.
- Không có tác dụng phụ trùng.

### 6.3. Test khóa học đã đóng

Thiết lập CourseCatalog trả về khóa học đã đóng.

Kết quả:

- Service trả lỗi nghiệp vụ hoặc kết quả từ chối theo hợp đồng.
- Repository không lưu ghi danh.
- PaymentGateway không được gọi.
- Không phát sự kiện EnrollmentConfirmed.

Ở đây, việc không gọi thanh toán là một ràng buộc có ý nghĩa vì thanh toán là tác dụng phụ bên ngoài. Không cần xác minh thứ tự gọi mọi helper nội bộ.

### 6.4. Test thanh toán bị từ chối

Thiết lập PaymentGateway từ chối thanh toán với mã lỗi PaymentDeclined.

Kết quả:

- Service ánh xạ lỗi đúng theo hợp đồng.
- Không tạo ghi danh Confirmed.
- Không phát event EnrollmentConfirmed.
- Reservation tạm được giải phóng nếu service đã giữ chỗ trước thanh toán.
- Thông tin lỗi không làm lộ dữ liệu nhạy cảm.

Double cần mô phỏng chính xác điểm thất bại. Nếu payment decline xảy ra trước khi provider ghi nợ, không được mô phỏng nó như timeout sau khi đã thu tiền.

### 6.5. Test timeout và retry

Timeout là trường hợp khó vì caller có thể không biết provider đã xử lý hay chưa.

Một fake PaymentGateway có thể giữ trạng thái theo idempotency key:

~~~typescript
class FakePaymentGateway implements PaymentGateway {
  private receipts = new Map<string, PaymentReceipt>();
  failAfterAcceptOnce = false;

  async charge(request: ChargeRequest): Promise<PaymentReceipt> {
    const existing = this.receipts.get(request.idempotencyKey);
    if (existing) return existing;

    const receipt = {
      paymentId: "payment-1",
      status: "PAID"
    };
    this.receipts.set(request.idempotencyKey, receipt);

    if (this.failAfterAcceptOnce) {
      this.failAfterAcceptOnce = false;
      throw new PaymentTimeout();
    }

    return receipt;
  }
}
~~~

Đây là fake minh họa cho hợp đồng idempotency, không phải mô phỏng đầy đủ một nhà cung cấp thanh toán. Test cần xác minh:

- Lần đầu provider nhận request rồi caller timeout.
- Lần retry dùng cùng idempotency key.
- Provider không tạo khoản thu thứ hai.
- Service đối soát hoặc nhận lại receipt theo hợp đồng.
- Trạng thái cuối của ghi danh và thanh toán nhất quán.

Nếu fake chỉ ném timeout trước khi ghi nhận request, nó không kiểm tra được tình huống “provider đã xử lý nhưng phản hồi bị mất”. Điểm phát sinh lỗi phải khớp với hợp đồng cần bảo vệ.

## 7. Contract test: kiểm tra double có trung thực không

Một test double có thể mô phỏng sai dependency. Để giảm rủi ro, có thể viết contract test dùng chung cho fake và adapter thật.

Ví dụ hợp đồng repository:

- save lưu bản ghi theo ID.
- findById trả lại bản ghi đã lưu.
- Lưu cùng ID tuân theo chính sách thay thế hoặc từ chối đã xác định.
- Bản ghi không tồn tại trả undefined hoặc NotFound theo interface.

Một bộ contract test có thể chạy với:

- InMemoryEnrollmentRepository.
- SqlEnrollmentRepository dùng database test.

Mục tiêu là xác nhận cả hai implementation tuân thủ cùng hành vi quan sát được. Không cần hai implementation có cùng cấu trúc bên trong.

### 7.1. Ví dụ contract test dạng factory

~~~typescript
function repositoryContract(
  createRepository: () => EnrollmentRepository
) {
  describe("EnrollmentRepository contract", () => {
    it("returns a saved enrollment by id", async () => {
      const repository = createRepository();
      const enrollment = makeEnrollment({ id: "enr-1" });

      await repository.save(enrollment);

      await expect(repository.findById("enr-1"))
        .resolves.toEqual(enrollment);
    });

    it("returns undefined for a missing id", async () => {
      const repository = createRepository();

      await expect(repository.findById("missing"))
        .resolves.toBeUndefined();
    });
  });
}
~~~

Sau đó cấu hình factory cho fake và implementation thật trong môi trường test. Với database thật, cần tạo schema, transaction hoặc database riêng và dọn dữ liệu giữa các test.

### 7.2. Contract test không phải lúc nào cũng đủ

Contract test có thể kiểm tra interface và hành vi cơ bản, nhưng có thể chưa bao phủ:

- Transaction và concurrency.
- Collation hoặc khác biệt kiểu dữ liệu của database.
- TLS, authentication và cấu hình mạng.
- Retry, rate limit và timeout của SDK.
- Schema tương thích giữa các phiên bản provider.

Các rủi ro này cần integration test hoặc kiểm thử môi trường phù hợp.

## 8. Consumer-driven contract cho API và dịch vụ ngoài

Khi consumer và provider được phát triển độc lập, hợp đồng giữa hai bên có thể được kiểm tra bằng consumer-driven contract testing.

Consumer mô tả những request và response mà nó dựa vào. Provider chạy xác minh để chứng minh implementation đáp ứng các tương tác đó.

Ví dụ consumer của CourseCatalog cần:

- Gọi endpoint lấy khóa học theo ID.
- Nhận trường registrationOpen dạng Boolean.
- Nhận remainingSeats là số nguyên không âm theo schema.
- Nhận lỗi NotFound nếu khóa học không tồn tại.

Contract test giúp phát hiện thay đổi như:

- Provider đổi tên trường.
- Provider thay kiểu dữ liệu.
- Provider đổi mã lỗi.
- Provider bỏ một trường bắt buộc.
- Consumer gửi một request không còn được chấp nhận.

Test double phía consumer có thể mô phỏng response theo contract, nhưng provider vẫn phải chạy xác minh contract trên implementation thật. Nếu chỉ kiểm tra mock response do consumer tự viết, hai phía có thể cùng hiểu sai hợp đồng.

## 9. Độ trung thực của test double

Độ trung thực (fidelity) là mức độ double phản ánh hành vi dependency thật ở những khía cạnh quan trọng với test.

Không cần double mô phỏng mọi chi tiết. Cần mô phỏng đúng những phần có thể làm thay đổi kết luận của test.

### 9.1. Các chiều fidelity

| Chiều | Câu hỏi |
|---|---|
| Schema | Kiểu dữ liệu và trường có giống hợp đồng không? |
| Ngữ nghĩa | Kết quả và lỗi có đúng ý nghĩa không? |
| Trạng thái | Các thao tác liên tiếp có tạo trạng thái hợp lý không? |
| Tính lặp | Retry có phản ánh idempotency không? |
| Thời gian | Timeout, deadline và thứ tự sự kiện có phù hợp không? |
| Tác dụng phụ | Ghi dữ liệu, phát event hoặc thu phí có được mô phỏng đúng mức không? |
| Đồng thời | Các lời gọi song song có hành vi cần thiết không? |
| Tính nhất quán | Đọc sau ghi có tuân theo cam kết không? |

### 9.2. Fake đơn giản nhưng trung thực ở phần cần thiết

Một fake trong bộ nhớ có thể không hỗ trợ transaction thực, nhưng cần mô phỏng:

- ID duy nhất nếu hợp đồng yêu cầu.
- Tìm kiếm và lọc đúng ngữ nghĩa được dùng trong test.
- Trạng thái sau khi lưu hoặc xóa.
- Lỗi NotFound hoặc Duplicate nếu caller phụ thuộc vào chúng.

Nếu test cần xác minh transaction rollback, fake đơn giản có thể không đủ. Dùng database test thật hoặc một fake có mô hình transaction rõ ràng.

### 9.3. Tránh fake quá phức tạp

Nếu fake bắt đầu chứa nhiều logic giống sản phẩm, nó có thể trở thành một implementation thứ hai cần bảo trì. Khi đó:

- Chuyển một số test sang dependency thật trong môi trường cô lập.
- Dùng contract test để giữ hành vi chung.
- Giữ fake chỉ cho các quy tắc cần kiểm soát trong unit test.
- Tránh sao chép thuật toán hoặc truy vấn nội bộ.

## 10. Over-mocking và test mong manh

Over-mocking xảy ra khi test thay thế quá nhiều dependency hoặc xác minh quá nhiều chi tiết tương tác. Test có thể PASS dù hệ thống thật không hoạt động đúng vì tất cả dependency đều trả dữ liệu được lập trình sẵn.

### 10.1. Dấu hiệu over-mocking

- Test cần mock gần như mọi lớp trong call stack.
- Một thay đổi refactor nhỏ làm nhiều test thất bại.
- Test kiểm tra thứ tự gọi helper không thuộc hợp đồng.
- Mock trả kết quả mà implementation thật không thể trả.
- Test chỉ xác minh phương thức được gọi, không kiểm tra kết quả nghiệp vụ.
- Fake và stub không mô phỏng trạng thái hoặc lỗi quan trọng.

### 10.2. Cách giảm

- Thay dependency ở ranh giới bên ngoài hoặc port ổn định.
- Dùng implementation thật cho logic thuần và dependency nhẹ.
- Dùng fake cho hành vi có trạng thái cần nhiều thao tác.
- Dùng stub cho phản hồi được kiểm soát.
- Dùng mock cho tác dụng phụ hoặc tương tác có ý nghĩa.
- Kiểm tra trạng thái cuối khi có thể.
- Giữ một số integration test để xác nhận wiring và adapter thật.

### 10.3. Không kiểm tra mọi thứ đã được gọi

Ví dụ, nếu test xác minh ghi danh đã lưu đúng và event đã phát đúng, không nhất thiết cần xác minh từng helper nội bộ được gọi theo thứ tự. Chỉ kiểm tra thứ tự khi hợp đồng yêu cầu, chẳng hạn không được phát event trước khi dữ liệu được lưu thành công.

## 11. Dependency bất đồng bộ, timeout và retry

Với dependency trả Promise, Future hoặc Task, test double phải phản ánh đúng thời điểm hoàn tất và lỗi.

### 11.1. Không trả kết quả đồng bộ giả cho mọi tình huống

Một stub luôn resolve ngay lập tức có thể bỏ qua:

- Timeout.
- Cancellation.
- Race condition.
- Retry.
- Lỗi xảy ra sau khi provider đã nhận request.
- Tác dụng phụ xảy ra trước khi response về.

Nếu mục tiêu test liên quan đến những hành vi này, dùng fake hoặc stub có thể điều khiển Promise, clock hoặc thứ tự sự kiện.

### 11.2. Kiểm soát thời gian

Không dùng sleep dài để chờ timeout nếu có thể dùng fake clock hoặc timer điều khiển được. Test cần:

- Thiết lập deadline rõ.
- Điều khiển thời gian tiến lên.
- Xác minh timeout được kích hoạt đúng.
- Xác minh tác vụ nền được hủy hoặc tiếp tục theo hợp đồng.
- Xác minh cleanup hoàn tất.

Fake clock chỉ trung thực nếu code đang kiểm thử thực sự sử dụng abstraction Clock được inject. Nếu code gọi trực tiếp thời gian hệ thống, fake clock trong test có thể không điều khiển được.

### 11.3. Retry cần mô phỏng trạng thái

Nếu dependency có thể đã xử lý request trước khi caller timeout, stub chỉ ném lỗi rồi trả success ở lần sau có thể chưa đủ. Fake cần ghi nhận request đã được chấp nhận và xử lý idempotency key để kiểm tra không tạo tác dụng phụ trùng.

## 12. Kiểm thử dependency có trạng thái và tác dụng phụ

Dependency có trạng thái cần double có thể phản ánh chuỗi thao tác, không chỉ một lần trả dữ liệu.

Ví dụ repository:

1. Tạo bản ghi.
2. Đọc lại.
3. Cập nhật trạng thái.
4. Đọc lại lần nữa.
5. Xóa hoặc lưu trữ.

Fake cần bảo đảm trạng thái chuyển đổi theo hợp đồng. Nếu mỗi lần gọi stub đều trả cùng một đối tượng bất kể thao tác trước đó, test có thể bỏ qua lỗi quản lý trạng thái.

### 12.1. Tác dụng phụ cần quan sát

Tùy dependency, có thể kiểm tra:

- Bản ghi được tạo hoặc cập nhật.
- Event được phát.
- Message được gửi.
- Tài nguyên được đóng.
- Khoản thanh toán được ghi nhận.
- Reservation được giải phóng.

Hãy ưu tiên trạng thái hoặc bằng chứng ở ranh giới. Nếu dùng spy, ghi lại đúng payload và số lần theo hợp đồng.

### 12.2. Tránh kiểm tra tác dụng phụ không thuộc phạm vi

Một service có thể gọi logger nội bộ nhiều lần sau khi refactor. Nếu số lần ghi log không phải hợp đồng, không cần mock logger để kiểm tra chính xác từng lời gọi. Ngược lại, audit event bắt buộc có thể là một phần của yêu cầu và cần được xác minh.

## 13. Những tình huống test double không thay thế được dependency thật

Một số vấn đề chỉ xuất hiện khi dùng dependency thật:

- SQL, index, transaction và locking.
- Serialization hoặc encoding thực tế.
- Authentication, TLS và certificate.
- Rate limit của provider.
- Mạng, DNS và proxy.
- Thứ tự message trong broker.
- Hành vi driver và connection pool.
- Khác biệt phiên bản API.

Trong các trường hợp này, test double vẫn hữu ích để kiểm tra logic caller, nhưng cần integration test hoặc contract test chạy với dependency thật ở môi trường được kiểm soát.

### 13.1. Ma trận chọn cấp test

| Rủi ro cần xác minh | Unit test với double | Contract test | Integration test |
|---|---|---|---|
| Ánh xạ lỗi provider thành lỗi nghiệp vụ | Rất phù hợp | Có thể xác minh mã lỗi | Có thể bổ sung |
| Request có đúng schema | Stub/mock có thể kiểm tra phía caller | Rất phù hợp | Có thể kiểm tra wiring |
| SQL uniqueness và transaction | Fake chỉ mô phỏng một phần | Không đủ | Cần database thật |
| Retry cùng idempotency key | Fake có trạng thái | Có thể kiểm tra contract provider | Cần xác minh adapter/provider |
| TLS và authentication | Không đủ | Có thể kiểm tra cấu hình contract hạn chế | Cần môi trường thật |
| Event được phát sau khi lưu thành công | Spy và fake repository | Có thể kiểm tra schema event | Cần tích hợp broker nếu rủi ro cao |

## 14. Quy trình thiết kế test double theo hợp đồng

Áp dụng quy trình sau:

1. **Xác định mục tiêu test.** Nêu hành vi của component cần kiểm tra.
2. **Xác định dependency và ranh giới.** Liệt kê các port, adapter, API hoặc thư viện được gọi.
3. **Đọc hợp đồng.** Ghi input, output, lỗi, tác dụng phụ, trạng thái, thời gian và tính lặp liên quan.
4. **Chọn cách quan sát.** State verification hay interaction verification.
5. **Chọn loại double.** Dummy, stub, fake, spy hoặc mock theo câu hỏi.
6. **Thiết lập hành vi cần thiết.** Thành công, lỗi, timeout, dữ liệu bất thường hoặc chuỗi trạng thái.
7. **Viết assertion theo hợp đồng.** Kiểm tra kết quả, trạng thái và tác dụng phụ có ý nghĩa.
8. **Đánh giá fidelity.** Xem double có bỏ qua quy tắc nào làm sai kết luận không.
9. **Viết contract test nếu phù hợp.** Chạy cùng bộ kiểm tra cho fake và implementation thật.
10. **Bổ sung integration test cho rủi ro còn lại.** Đặc biệt với transaction, concurrency, mạng và provider.
11. **Rà soát over-mocking.** Loại kỳ vọng không thuộc hợp đồng.
12. **Duy trì truy vết.** Liên kết test, double và hợp đồng dependency.

## 15. Các sai lầm thường gặp

| Sai lầm | Hậu quả | Cách cải thiện |
|---|---|---|
| Dùng mock cho mọi dependency | Test bị khóa vào chi tiết triển khai | Chọn double theo mục tiêu và ranh giới |
| Stub luôn trả thành công | Nhánh lỗi và phục hồi không được kiểm tra | Thiết lập response lỗi theo hợp đồng |
| Fake bỏ qua quy tắc quan trọng | Unit test PASS nhưng dependency thật hành xử khác | Viết contract test và tăng fidelity đúng phần cần |
| Mock kiểm tra mọi lời gọi nội bộ | Refactor làm test hỏng không cần thiết | Chỉ kiểm tra tương tác thuộc hợp đồng |
| Double trả dữ liệu không thể có ngoài thực tế | Test bảo vệ một trạng thái giả | Xác minh schema và ngữ nghĩa response |
| Dùng fake để kết luận transaction thật đúng | Bỏ sót locking, rollback và isolation | Chạy integration test với database thật |
| Timeout giả lập xảy ra trước khi provider xử lý | Không kiểm tra tình huống phản hồi bị mất sau tác dụng phụ | Mô phỏng điểm lỗi sau khi provider đã nhận request |
| Không kiểm tra idempotency | Retry có thể tạo tác dụng phụ trùng | Fake có trạng thái theo idempotency key và kiểm tra provider |
| Không reset trạng thái fake | Test phụ thuộc thứ tự chạy | Tạo instance mới hoặc dọn trạng thái giữa test |
| Chia sẻ một mock toàn cục | Test song song ảnh hưởng lẫn nhau | Cô lập double theo từng test |
| Không kiểm tra contract sau khi dependency đổi | Double lỗi thời | Chạy contract test và cập nhật theo phiên bản |

## 16. Checklist rà soát test double

- [ ] Mục tiêu test và hành vi cần xác minh đã rõ.
- [ ] Dependency được thay thế tại ranh giới hợp lý.
- [ ] Hợp đồng gồm input, output, lỗi và tác dụng phụ đã được xem xét.
- [ ] Loại double phù hợp với câu hỏi kiểm thử.
- [ ] Stub không che mất nhánh lỗi cần kiểm tra.
- [ ] Fake mô phỏng đủ trạng thái và quy tắc có liên quan.
- [ ] Spy/mock chỉ kiểm tra tương tác thuộc hợp đồng.
- [ ] Không xác minh chi tiết nội bộ không ổn định.
- [ ] Dữ liệu double tuân theo schema và miền hợp lệ.
- [ ] Timeout, retry và idempotency được mô phỏng đúng điểm lỗi khi cần.
- [ ] Trạng thái double được cô lập giữa các test.
- [ ] Contract test được dùng khi fake và implementation thật cần cùng tuân thủ một hành vi.
- [ ] Integration test bao phủ rủi ro mà double không thể chứng minh.
- [ ] Test có assertion về kết quả, trạng thái hoặc tác dụng phụ có ý nghĩa.
- [ ] Double được rà soát khi hợp đồng dependency thay đổi.
- [ ] Test và double truy vết được đến yêu cầu hoặc hợp đồng nguồn.

## Kết luận

Test double giúp cô lập thành phần và kiểm soát dependency, nhưng chỉ đáng tin khi phản ánh đúng phần hợp đồng mà test đang dựa vào. Dummy đáp ứng tham số không dùng; stub điều khiển phản hồi; fake mô phỏng hành vi có trạng thái; spy ghi nhận tương tác; mock xác minh kỳ vọng ở ranh giới. Hãy chọn loại double theo mục tiêu, mô tả hợp đồng gồm dữ liệu, lỗi, tác dụng phụ, thời gian và tính lặp, rồi kiểm tra độ trung thực của mô hình. Contract test và integration test bổ sung bằng chứng ở những nơi fake không thể đại diện cho dependency thật. Cách tiếp cận này giữ test tập trung vào hành vi có ý nghĩa và giảm sự phụ thuộc vào chi tiết triển khai.
