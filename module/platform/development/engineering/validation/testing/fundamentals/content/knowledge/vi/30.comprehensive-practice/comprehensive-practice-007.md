# So sánh kiểm thử dùng phụ thuộc thật với thành phần thay thế

Một dịch vụ đặt vé cần lưu booking vào cơ sở dữ liệu và gọi cổng thanh toán. Khi viết unit test cho dịch vụ này, nhóm có thể dùng repository thật kết nối PostgreSQL và payment sandbox thật. Cách đó kiểm tra được nhiều hành vi tích hợp, nhưng test có thể chậm, phụ thuộc mạng, dữ liệu dùng chung và trạng thái bên ngoài. Một lựa chọn khác là thay repository bằng fake chạy trong bộ nhớ và thay payment gateway bằng stub hoặc mock. Test khi đó nhanh, cô lập và dễ điều khiển, nhưng có nguy cơ không phản ánh đúng transaction, constraint, timeout hoặc cách API thật hoạt động.

Không có một lựa chọn phù hợp cho mọi test. Nếu tất cả test đều dùng phụ thuộc thật, suite có thể trở nên chậm và khó ổn định. Nếu tất cả đều dùng thành phần thay thế, test có thể pass trong khi tích hợp thật bị sai. Chất lượng đến từ việc đặt đúng loại test ở đúng ranh giới: dùng phụ thuộc thật để xác minh hành vi tích hợp quan trọng, dùng test double để kiểm soát các tình huống và cô lập logic, rồi kiểm tra hợp đồng giữa hai phía để giảm nguy cơ lệch nhau.

**So sánh phụ thuộc thật với thành phần thay thế là bài toán cân bằng giữa fidelity, tốc độ, cô lập và khả năng bảo trì.** Cần hiểu test đang chứng minh điều gì, phần nào được thay thế, phần nào vẫn thật và rủi ro nào còn chưa được kiểm tra.

Bài học thuộc chương **Thực hành tổng hợp** của mô-đun **VALIDATION_TESTING_FUNDAMENTALS**. Nội dung phân biệt real dependency với stub, mock, fake và in-memory implementation; giải thích độ trung thực của test, tốc độ, isolation, contract drift và hành vi có trạng thái; đưa ra chiến lược kết hợp; và hướng dẫn thực hành trên một use case đặt booking.

## 1. Kết quả học tập

Sau bài học, bạn có thể:

1. Phân biệt phụ thuộc thật và test double, giải thích phạm vi mà mỗi loại có thể xác minh.
2. Phân biệt stub, mock, fake và in-memory implementation qua mục đích và hành vi.
3. Đánh giá trade-off giữa fidelity, tốc độ, isolation, độ ổn định và chi phí bảo trì.
4. Chọn phụ thuộc thật cho những hành vi cần kiểm tra tích hợp như SQL, transaction, constraint và serialization.
5. Dùng stub để điều khiển phản hồi, mock để xác minh tương tác có ý nghĩa và fake để mô phỏng một hợp đồng bằng implementation nhẹ.
6. Nhận diện contract drift khi fake hoặc stub không còn khớp với dịch vụ thật.
7. Thiết kế test cho stateful behavior, retry, idempotency, transaction và eventual consistency.
8. Áp dụng chiến lược hybrid kết hợp test double ở unit level với phụ thuộc thật ở integration/contract level.
9. Thiết kế bộ test có phạm vi rõ, dữ liệu cô lập và bằng chứng phù hợp.
10. Hoàn thành bài thực hành so sánh hai cách kiểm thử cùng một use case và nêu giới hạn của từng cách.

## 2. Phụ thuộc thật và thành phần thay thế là gì?

### 2.1. Phụ thuộc thật (real dependency)

**Phụ thuộc thật** là thành phần thực tế mà ứng dụng dự kiến sử dụng khi vận hành, được đưa vào test trong một môi trường kiểm thử phù hợp. Ví dụ:

- PostgreSQL hoặc MySQL thật, thường chạy trong container hoặc test database riêng.
- Redis thật để kiểm tra TTL, eviction hoặc semantics của cache.
- Message broker thật để xác minh publish, consume, acknowledgement và redelivery.
- HTTP service sandbox do nhà cung cấp cung cấp.
- File system thật trong thư mục tạm thời.
- Browser thật được điều khiển bằng WebDriver hoặc Playwright.

“Thật” ở đây nói đến implementation và semantics của dependency, không có nghĩa phải kết nối production. Một PostgreSQL container với schema và phiên bản tương thích có thể là dependency thật trong test. Một payment sandbox có thể là môi trường thật của nhà cung cấp nhưng vẫn khác production về dữ liệu, giới hạn và khả năng xử lý.

### 2.2. Thành phần thay thế (test double)

**Test double** là một đối tượng hoặc thành phần được đưa vào thay cho dependency để kiểm soát hoặc quan sát tương tác trong test. Tên gọi bao quát gồm dummy, stub, spy, mock và fake; bài học tập trung vào stub, mock và fake.

| Loại | Vai trò chính | Hành vi thường thấy |
|---|---|---|
| Stub | Cung cấp phản hồi đã định trước | Trả về approved, declined hoặc timeout theo setup |
| Mock | Ghi nhận và kiểm tra tương tác được kỳ vọng | Xác minh gateway được gọi một lần với amount và idempotency key đúng |
| Fake | Implementation đơn giản nhưng có hành vi hoạt động | Repository trong bộ nhớ hỗ trợ save/find và có thể mô phỏng một số quy tắc |
| In-memory implementation | Một fake lưu trạng thái trong RAM | Dữ liệu tồn tại trong vòng đời object/test, không có semantics đầy đủ của database |

Các khái niệm có thể giao nhau. In-memory repository thường là một fake. Một fake có thể chứa stub bên trong. Mock framework có thể tạo stubbed response và đồng thời xác minh invocation. Hãy phân loại theo mục đích của test, không chỉ theo API của thư viện.

### 2.3. Dummy và spy trong bức tranh chung

- **Dummy:** giá trị được truyền vào chỉ để thỏa tham số, test không sử dụng nó.
- **Spy:** wrapper hoặc object ghi nhận lời gọi thực tế để test có thể kiểm tra sau đó.

Một thư viện mocking có thể tạo mock, stub hoặc spy tùy cách cấu hình. Tên phương thức trong thư viện không phải lúc nào cũng trùng hoàn toàn với định nghĩa khái niệm.

## 3. So sánh nhanh các lựa chọn

| Tiêu chí | Phụ thuộc thật | Stub | Mock | Fake / in-memory |
|---|---|---|---|---|
| Fidelity với hệ thống thật | Cao hơn trong phạm vi dependency và môi trường tương ứng | Thấp đến trung bình | Thấp đến trung bình | Trung bình, tùy mức mô phỏng |
| Tốc độ | Thường chậm hơn | Rất nhanh | Rất nhanh | Thường nhanh |
| Isolation | Thấp hơn nếu có mạng/tài nguyên ngoài | Cao | Cao | Cao nếu state riêng |
| Kiểm soát tình huống lỗi | Phụ thuộc môi trường hoặc khả năng cấu hình | Rất tốt | Tốt cho tương tác | Tốt nếu fake mô phỏng được |
| Kiểm tra semantics tích hợp | Có | Không đầy đủ | Không đầy đủ | Không đầy đủ |
| Rủi ro contract drift | Thấp hơn với đúng phiên bản/môi trường | Cao nếu response hardcode cũ | Cao nếu kỳ vọng tương tác không phản ánh contract | Cao nếu semantics khác implementation thật |
| Chi phí vận hành | Có thể cao | Thấp | Thấp | Thấp đến trung bình |
| Phù hợp nhất | Integration, persistence, protocol, end-to-end có kiểm soát | Unit test cần điều khiển output | Unit test cần xác minh side effect/tương tác | Unit test hoặc component test cần trạng thái nhẹ |

Bảng là xu hướng chung. Một dependency thật có thể rất nhanh nếu là file tạm; một fake phức tạp có thể chậm và khó bảo trì. Cần đo và đánh giá theo hệ thống cụ thể.

## 4. Fidelity: test có giống hành vi thực tế đến mức nào?

**Fidelity** là mức độ mà môi trường và dependency trong test phản ánh hành vi của hệ thống khi tích hợp hoặc vận hành. Fidelity không phải thuộc tính nhị phân. Một test có thể fidelity cao ở SQL query nhưng thấp ở network latency, hoặc fidelity cao ở HTTP schema nhưng thấp ở quota và rate limit.

### 4.1. Các chiều fidelity

Khi đánh giá một test, hãy xem:

- **Implementation fidelity:** có dùng đúng loại sản phẩm/thư viện hay một bản mô phỏng?
- **Protocol fidelity:** serialization, HTTP status, headers, message format và handshake có đúng không?
- **State fidelity:** transaction, constraint, isolation level, ordering và persistence có được phản ánh không?
- **Timing fidelity:** latency, timeout, retry, clock và eventual consistency có giống thực tế không?
- **Failure fidelity:** dependency thật có thể lỗi theo những cách nào và test double mô phỏng được bao nhiêu?
- **Configuration fidelity:** phiên bản, feature flag, permission, schema và cấu hình có tương ứng không?

Một in-memory repository có thể kiểm tra logic service tốt, nhưng không chứng minh rằng unique constraint của PostgreSQL hoạt động đúng. Một mock HTTP client có thể xác minh service gửi đúng URL trong unit test, nhưng không chứng minh nhà cung cấp thật chấp nhận request.

### 4.2. Fidelity cao không đồng nghĩa test luôn tốt hơn

Test dùng dependency thật thường phát hiện lỗi tích hợp mà test double không thấy. Nhưng nếu mục tiêu là kiểm tra một nhánh xử lý timeout, phụ thuộc vào dịch vụ ngoài thật có thể khiến test khó tái tạo. Stub có thể tạo timeout có kiểm soát để kiểm tra logic retry.

Chọn fidelity phù hợp với câu hỏi:

- “Service tính đúng tổng tiền khi payment approved?” có thể dùng stub payment.
- “Repository có thực thi transaction và constraint đúng trên PostgreSQL?” cần database thật.
- “Client có tuân thủ contract của payment provider?” cần contract test và/hoặc sandbox integration.
- “Ứng dụng xử lý provider timeout thế nào?” stub hoặc fault injection có kiểm soát hữu ích hơn chờ sandbox ngẫu nhiên timeout.

### 4.3. Đừng nhầm test chạy trên container với fake

Container hóa PostgreSQL, Redis hoặc broker vẫn chạy implementation thật của sản phẩm đó. Container là cách cô lập và cấp phát dependency, không biến dependency thành fake. Tuy nhiên, container vẫn có thể khác production về tài nguyên, cấu hình, topology và tải.

## 5. Tốc độ và isolation

### 5.1. Vì sao test double thường nhanh?

Stub, mock và fake thường chạy trong cùng process hoặc cùng test runtime, tránh network round trip, khởi động service và I/O bền vững. Chúng phù hợp để chạy thường xuyên khi developer sửa code.

Ví dụ một unit test service gọi stub payment có thể hoàn tất trong vài mili giây. Một integration test gọi database container và broker cần cấp phát kết nối, thực hiện I/O và cleanup.

### 5.2. Isolation giúp kiểm soát test

Isolation có nghĩa test không bị ảnh hưởng ngoài ý muốn bởi trạng thái hoặc hoạt động của test khác hay môi trường bên ngoài.

Để tăng isolation:

- Mỗi test có instance fake mới hoặc namespace dữ liệu riêng.
- Không dùng static mutable state chia sẻ giữa test.
- Tạo dữ liệu với ID riêng cho từng run.
- Đóng connection, consumer, server và temporary resource.
- Kiểm soát clock, random seed và scheduler khi chúng ảnh hưởng kết quả.
- Không gọi production endpoint hoặc tài khoản dùng chung.

Dependency thật vẫn có thể được cô lập bằng database/schema riêng, transaction rollback, container theo suite, topic riêng hoặc tenant riêng.

### 5.3. Isolation quá mức có thể làm mất vấn đề thực tế

Nếu mọi dependency đều được thay bằng mock, test không kiểm tra cách các thành phần phối hợp. Một service có thể pass khi mock repository luôn trả object hợp lệ, trong khi SQL query thật sai tên cột hoặc transaction không commit.

Isolation phục vụ tính xác định và chẩn đoán. Nó không nên loại bỏ mọi ranh giới tích hợp quan trọng khỏi toàn bộ chiến lược kiểm thử.

## 6. Stub: điều khiển phản hồi của dependency

Stub trả lời một lời gọi bằng dữ liệu hoặc lỗi đã được thiết lập. Nó hữu ích khi test cần kiểm tra logic phụ thuộc vào kết quả của một hệ thống khác.

### 6.1. Ví dụ stub payment

~~~java
interface PaymentGateway {
    PaymentResult charge(
        long amount,
        String idempotencyKey
    );
}

final class ApprovedPaymentStub implements PaymentGateway {
    @Override
    public PaymentResult charge(long amount, String idempotencyKey) {
        return new PaymentResult("PAY-101", PaymentStatus.APPROVED);
    }
}
~~~

Service có thể được test với phản hồi approved mà không gọi mạng:

~~~java
@Test
void confirmsBookingWhenPaymentIsApproved() {
    PaymentGateway gateway = new ApprovedPaymentStub();
    BookingService service = new BookingService(repository, gateway);

    BookingResult result = service.confirm(pendingBooking.id());

    assertEquals(BookingStatus.CONFIRMED, result.status());
}
~~~

### 6.2. Stub điều khiển failure path

Có thể tạo stub cho các phản hồi:

- APPROVED.
- DECLINED.
- TIMEOUT.
- PROVIDER_UNAVAILABLE.
- MALFORMED_RESPONSE.

Test có thể xác minh service giữ booking ở trạng thái thích hợp, trả lỗi đúng và không tạo side effect sai.

### 6.3. Giới hạn của stub

Stub thường chỉ trả những response mà người viết đã cấu hình. Nó có thể không phản ánh:

- Schema provider mới thay đổi.
- Header hoặc signature bắt buộc.
- Rate limit và quota.
- Timeout thực tế và retry-after.
- Response có thứ tự hoặc trạng thái chuyển tiếp.
- Lỗi serialization và TLS.

Vì vậy, stub rất hữu ích cho logic của consumer, nhưng không thay thế kiểm thử contract hoặc integration với provider.

## 7. Mock: xác minh tương tác có ý nghĩa

Mock cho phép đặt kỳ vọng về lời gọi mà đối tượng được kiểm tra phải thực hiện. Sau khi test chạy, framework xác minh tương tác có xảy ra với đối số, số lần hoặc thứ tự mong đợi hay không.

### 7.1. Ví dụ xác minh payment được gọi đúng

Đoạn code giả định repository và booking fixture đã được chuẩn bị trong setup của test class. Các static import Mockito được trình bày ngay trong ví dụ để thấy rõ API tạo mock, cấu hình phản hồi và xác minh lời gọi.

~~~java
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;
import static org.mockito.Mockito.verify;

@Test
void sendsCorrectAmountAndIdempotencyKey() {
    PaymentGateway gateway = mock(PaymentGateway.class);
    when(gateway.charge(750_000, "booking-BKG-101"))
        .thenReturn(new PaymentResult("PAY-101", PaymentStatus.APPROVED));

    BookingService service = new BookingService(repository, gateway);
    service.confirm("BKG-101");

    verify(gateway).charge(750_000, "booking-BKG-101");
}
~~~

Ví dụ dùng cú pháp Mockito. `when(...).thenReturn(...)` cấu hình phản hồi; `verify(...)` xác minh lời gọi. Test nên kiểm tra tương tác khi nó là một phần của contract hoặc side effect quan trọng.

### 7.2. Khi nào interaction verification có giá trị?

- Một email hoặc event phải được gửi đúng một lần.
- Payment gateway phải nhận đúng amount và idempotency key.
- Khi authorization thất bại, service không được gọi repository để cập nhật.
- Một lệnh hủy phải phát ra command đến hệ thống khác theo contract.

### 7.3. Over-mocking và coupling với implementation

Nếu test xác minh mọi lời gọi nội bộ, thay đổi cách tổ chức code có thể làm test fail dù hành vi bên ngoài không đổi. Mock quá nhiều có thể biến test thành bản sao của implementation.

Ưu tiên xác minh tương tác có ý nghĩa đối với boundary, side effect hoặc quy tắc nghiệp vụ. Tránh xác minh các lời gọi private helper, getter hoặc chi tiết nội bộ không phải contract.

## 8. Fake và in-memory implementation

Fake là implementation hoạt động được nhưng đơn giản hơn dependency thật. Nó thường hữu ích khi cần nhiều test thao tác với trạng thái mà không muốn khởi động hệ thống thật.

### 8.1. Ví dụ in-memory repository

~~~java
interface BookingRepository {
    void save(Booking booking);
    Optional<Booking> findById(String id);
}

final class InMemoryBookingRepository implements BookingRepository {
    private final Map<String, Booking> records = new HashMap<>();

    @Override
    public void save(Booking booking) {
        records.put(booking.id(), booking);
    }

    @Override
    public Optional<Booking> findById(String id) {
        return Optional.ofNullable(records.get(id));
    }
}
~~~

Fake này cho phép service test đọc/ghi booking qua cùng interface. Nó nhanh và không cần database. Nhưng nó chưa mô phỏng unique constraint, isolation level, transaction rollback, collation, SQL null semantics, locking hoặc persistence sau khi process dừng.

### 8.2. Fake có thể có hành vi thực

Một fake không chỉ trả về một response cố định. Nó có thể giữ state và thực thi quy tắc đơn giản:

- Repository trong RAM lưu entity.
- Fake clock cho phép tiến thời gian.
- Fake message bus ghi lại message đã publish.
- Fake file store lưu file trong temporary directory hoặc memory.

Fake hữu ích khi test cần tương tác nhiều lần với state. Nhưng càng mô phỏng nhiều semantics, fake càng cần được kiểm chứng và bảo trì.

### 8.3. In-memory không phải lúc nào cũng tương đương database

Ví dụ in-memory map có thể ghi đè record khi ID trùng, trong khi database thật từ chối insert do unique constraint. Test dùng fake pass nhưng production gặp lỗi duplicate key.

Một số khác biệt thường gặp:

| Database thật | In-memory fake đơn giản |
|---|---|
| Unique/foreign key constraints | Có thể không kiểm tra |
| Transaction và rollback | Thường không mô phỏng |
| Isolation/concurrency | Thường đơn giản hoặc không có |
| SQL dialect, null, collation | Không phản ánh |
| Index và query plan | Không phản ánh |
| Persistence sau restart | Thường mất dữ liệu |
| Locking/deadlock | Không phản ánh |

Vì thế, fake repository phù hợp để test logic service; database integration test vẫn cần xác minh repository thật.

## 9. Khi nào nên dùng phụ thuộc thật?

Dùng phụ thuộc thật khi câu hỏi kiểm thử liên quan trực tiếp đến semantics hoặc tích hợp của dependency đó.

### 9.1. Database và persistence

Dùng database thật khi cần xác minh:

- SQL query, mapping và migration.
- Constraint, index và foreign key.
- Transaction commit/rollback.
- Locking và concurrency.
- Isolation level.
- Behavior của dialect hoặc extension.
- Query hiệu năng có rủi ro.

### 9.2. Protocol và serialization

Dùng server/client thật hoặc sandbox khi cần kiểm tra:

- HTTP method, path, header và status.
- Serialization/deserialization.
- TLS, authentication hoặc signature.
- Content type, encoding và schema.
- Compatibility với provider.

### 9.3. Stateful infrastructure

Dùng Redis, broker hoặc object store thật khi cần xác minh:

- TTL và expiration.
- Redelivery, acknowledgement và ordering.
- Persistence, durability và retry.
- Atomic operation.
- Concurrency hoặc locking.

### 9.4. Chọn môi trường thật có thể tái tạo

Ưu tiên môi trường có thể dựng tự động và cô lập:

- Container với version được khóa.
- Test database hoặc schema riêng.
- Sandbox credential và account chuyên dụng.
- Topic/queue riêng theo test run.
- Bucket hoặc prefix riêng.
- Temporary directory và cleanup rõ ràng.

Không cần kết nối production để có integration test có fidelity cao. Mục tiêu là dùng implementation đúng trong môi trường kiểm soát được.

## 10. Contract drift: khi test double lệch khỏi dependency thật

**Contract drift** xảy ra khi cách test double mô phỏng một dependency không còn khớp với contract hoặc hành vi của dependency thật. Drift có thể xuất hiện khi API đổi schema, business rule thay đổi, version được nâng cấp hoặc fake không mô phỏng đúng semantics ngay từ đầu.

### 10.1. Ví dụ response payment thay đổi

Ban đầu provider trả:

~~~json
{
  "status": "APPROVED",
  "transactionId": "PAY-101"
}
~~~

Sau một lần nâng cấp API, provider trả:

~~~json
{
  "outcome": {
    "code": "ACCEPTED"
  },
  "payment": {
    "reference": "PAY-101"
  }
}
~~~

Stub nội bộ vẫn trả cấu trúc cũ. Unit test của service có thể pass vì code test và stub cùng dựa trên contract cũ, trong khi adapter HTTP thật không parse được response mới.

### 10.2. Nguyên nhân phổ biến

- Fake được viết một lần rồi không cập nhật cùng contract.
- Stub hardcode response cũ.
- Test double tự mô phỏng quy tắc nghiệp vụ thay vì dùng implementation chung.
- Provider thay đổi schema hoặc semantics mà nhóm không nhận thông báo.
- In-memory repository không mô phỏng constraint hoặc transaction.
- Test chỉ xác minh mock interaction mà không có integration test tại boundary.
- Version dependency trong CI khác version ở môi trường triển khai.

### 10.3. Cách giảm contract drift

1. Định nghĩa interface/contract rõ tại boundary.
2. Dùng contract test để kiểm tra provider và consumer thống nhất về request/response.
3. Chạy integration test định kỳ với dependency thật hoặc sandbox.
4. Dùng cùng schema, serializer hoặc shared contract artifact khi phù hợp.
5. Phiên bản hóa test fixture và response sample.
6. Review thay đổi API, migration và dependency version.
7. Chạy cùng một bộ contract test cho fake và implementation thật nếu chúng cùng tuyên bố thực hiện một interface.
8. Theo dõi test double như production code: review, refactor và sửa khi contract thay đổi.

### 10.4. Contract test và shared test suite

Contract test kiểm tra một phía có tuân thủ thỏa thuận giao tiếp hay không. Ví dụ consumer mong đợi trường `payment.reference`, provider cần xác minh response của mình cung cấp trường đó theo schema và semantics đã thống nhất.

Một cách thực hành là viết bộ test chung cho interface repository hoặc adapter rồi chạy nó với nhiều implementation:

- In-memory fake.
- PostgreSQL repository thật.
- Adapter khác dùng cùng contract.

Shared test suite giúp phát hiện khác biệt hành vi cơ bản. Tuy nhiên, nó không thay thế test riêng cho transaction, concurrency, SQL dialect hoặc protocol mà chỉ implementation thật mới có.

## 11. Stateful behavior: trạng thái qua nhiều lần gọi

Nhiều dependency không chỉ trả response độc lập. Chúng duy trì trạng thái giữa các lần gọi. Test double đơn giản có thể bỏ qua chính phần semantics quan trọng này.

### 11.1. Các ví dụ stateful

- Booking chuyển từ PENDING sang CONFIRMED rồi CANCELLED.
- Payment chuyển từ CREATED sang APPROVED hoặc DECLINED.
- Redis key có TTL và tự hết hạn.
- Message broker giữ offset, acknowledgement và redelivery.
- Database transaction commit hoặc rollback.
- Provider nhận idempotency key và ghi nhớ kết quả của request trước.
- File store lưu version hoặc metadata qua nhiều thao tác.

### 11.2. Test nhiều bước, không chỉ một response

Ví dụ idempotency:

1. Gửi yêu cầu charge với key K.
2. Provider trả APPROVED và tạo transaction T.
3. Gửi lại cùng request với key K.
4. Provider phải trả lại kết quả tương ứng hoặc response được contract quy định.
5. Không được tạo transaction thứ hai.

Một stub chỉ trả APPROVED cho mọi lần gọi có thể khiến service test pass, nhưng không xác minh semantics idempotency. Có thể tạo fake stateful để kiểm tra logic client trong unit/component test, sau đó dùng provider sandbox hoặc integration test để xác minh hành vi thật.

### 11.3. Ví dụ fake stateful cho idempotency

~~~java
final class FakePaymentGateway implements PaymentGateway {
    private final Map<String, PaymentResult> resultsByKey = new HashMap<>();
    private int transactionCount;

    @Override
    public PaymentResult charge(long amount, String idempotencyKey) {
        PaymentResult previous = resultsByKey.get(idempotencyKey);
        if (previous != null) {
            return previous;
        }

        transactionCount++;
        PaymentResult result = new PaymentResult(
            "PAY-" + transactionCount,
            PaymentStatus.APPROVED
        );
        resultsByKey.put(idempotencyKey, result);
        return result;
    }

    int transactionCount() {
        return transactionCount;
    }
}
~~~

Test có thể xác minh hành vi của client/service với một gateway có state:

~~~java
@Test
void repeatedChargeWithSameKeyDoesNotCreateSecondFakeTransaction() {
    FakePaymentGateway gateway = new FakePaymentGateway();

    PaymentResult first = gateway.charge(750_000, "booking-BKG-101");
    PaymentResult second = gateway.charge(750_000, "booking-BKG-101");

    assertEquals(first.transactionId(), second.transactionId());
    assertEquals(1, gateway.transactionCount());
}
~~~

Test này chứng minh fake của chúng ta giữ idempotency theo cách đã lập trình. Nó chưa chứng minh provider thật có cùng semantics. Cần contract/integration test với provider hoặc sandbox để xác minh contract ngoài.

Fake minh họa chỉ ghi nhớ kết quả theo key và trả lại kết quả cũ cho lần gọi lặp. Nó chưa kiểm tra trường hợp cùng key nhưng payload khác amount; provider thật có thể từ chối trường hợp đó theo contract. Nếu đây là rủi ro của consumer, hãy bổ sung test riêng cho key reuse với payload không khớp.

### 11.4. Transaction và rollback

Một in-memory map thường cập nhật object ngay khi gọi save. Nếu bước sau thất bại, map không tự rollback như database transaction. Để kiểm tra rollback, cần test với database thật hoặc fake được thiết kế để mô phỏng transaction một cách có chủ đích và được kiểm chứng.

Đừng giả định rằng việc dùng chung interface đồng nghĩa hai implementation có cùng semantics. Interface thường mô tả thao tác, nhưng không thể hiện đầy đủ isolation, atomicity, durability hoặc consistency.

### 11.5. Eventual consistency và thời gian

Một fake có thể cập nhật trạng thái ngay lập tức, trong khi hệ thống thật cập nhật read model sau khi event được xử lý. Test cần phân biệt:

- Hành vi đồng bộ trong request.
- Event được publish.
- Consumer nhận và xử lý.
- Read model hội tụ trong giới hạn thời gian.

Dùng clock có thể điều khiển, polling theo điều kiện và timeout rõ ràng. Sleep cố định không chứng minh trạng thái đã hội tụ và có thể làm test chậm hoặc flaky.

## 12. Chọn test double theo mục tiêu

| Câu hỏi cần trả lời | Lựa chọn phù hợp | Lý do |
|---|---|---|
| Service xử lý payment declined ra sao? | Stub | Điều khiển response decline ổn định |
| Service có gửi event đúng một lần không? | Mock hoặc spy | Xác minh side effect ở boundary |
| Logic service lưu rồi đọc booking thế nào? | Fake repository | Test nhanh với state nhẹ |
| SQL query và unique constraint có đúng không? | Database thật | Cần semantics của database |
| Consumer có gửi request đúng schema không? | Mock HTTP client cho unit test; contract test ở boundary | Kiểm tra logic gửi và contract |
| Provider thật có chấp nhận request không? | Sandbox/integration thật | Xác minh protocol và compatibility |
| Retry khi provider timeout có đúng không? | Stub/fault injection; thêm integration khi cần | Timeout được điều khiển và lặp lại |
| Redelivery và acknowledgement của broker có đúng không? | Broker thật | Cần semantics của broker |
| State machine xử lý nhiều lần gọi thế nào? | Fake stateful cho logic; dependency thật cho semantics ngoài | Tách logic khỏi tích hợp |

### 12.1. Một quy tắc quyết định thực tế

Hãy hỏi:

1. Test cần chứng minh logic của component hay semantics của dependency?
2. Dependency có hành vi quan trọng mà test double không thể mô phỏng tin cậy không?
3. Có cần tạo lỗi hiếm hoặc tình huống khó tái hiện không?
4. Nếu test double lệch contract, test nào sẽ phát hiện?
5. Chi phí khởi tạo và bảo trì dependency thật có chấp nhận được không?

Nếu câu hỏi xoay quanh logic của component, test double thường phù hợp. Nếu câu hỏi xoay quanh transaction, protocol, constraint, persistence hoặc stateful behavior của dependency, cần kiểm tra implementation thật.

## 13. Chiến lược hybrid: kết hợp test double và phụ thuộc thật

**Hybrid testing strategy** phân bổ loại test theo ranh giới và rủi ro. Nó không có nghĩa một test phải vừa dùng mock vừa kết nối mọi dependency thật. Thường là một danh mục test gồm các lớp khác nhau, mỗi lớp cung cấp một loại bằng chứng.

### 13.1. Một kim tự tháp thực dụng

~~~text
             End-to-end / sandbox
          Một số luồng quan trọng, ít hơn
          ------------------------------
             Integration / contract
       Database, broker, HTTP boundary thật
       ------------------------------------
                  Component
        Một số fake và một số dependency thật
        --------------------------------------
                     Unit
          Stub, mock, fake; chạy rất nhanh
~~~

Kim tự tháp là hướng dẫn phân bổ, không phải tỷ lệ bắt buộc. Hệ thống có thể cần nhiều integration test hơn nếu rủi ro nằm ở database hoặc protocol. Điều quan trọng là suite có đủ bằng chứng tại những boundary quan trọng.

### 13.2. Ví dụ chiến lược cho dịch vụ booking

| Lớp test | Dependency | Mục tiêu |
|---|---|---|
| Unit BookingService | Fake repository, stub payment | State transition và xử lý approved/declined/timeout |
| Unit policy | Không cần I/O ngoài | Quy tắc giá, quyền và validation |
| Repository integration | PostgreSQL container | SQL, mapping, constraint và transaction |
| Payment adapter contract | Contract fixture/provider verification | Request/response schema và semantics |
| Broker integration | Broker container | Publish, consume, ack và redelivery |
| End-to-end sandbox | Các service test thật | Luồng đặt vé, thanh toán và xác nhận |

### 13.3. Giữ ranh giới rõ trong cùng một test

Một unit test có thể dùng fake repository và stub payment để kiểm tra logic service. Một integration test khác dùng repository PostgreSQL thật nhưng vẫn stub payment để cô lập provider ngoài. Một contract test thứ ba kiểm tra payment adapter với provider sandbox.

Không cần dùng tất cả dependency thật trong mọi integration test. Hãy thay thế dependency không thuộc phạm vi cần kiểm tra, đồng thời giữ dependency đang là đối tượng kiểm tra ở trạng thái thật.

### 13.4. Chọn theo rủi ro, không chỉ theo tầng kiến trúc

Nếu lỗi có hậu quả cao nằm ở idempotency giữa service và provider, cần kiểm tra boundary đó dù nó đi qua nhiều tầng. Nếu rủi ro là một nhánh tính phí thuần túy, unit test có thể đủ mạnh khi expected độc lập và dữ liệu biên tốt.

### 13.5. Chạy nhanh trước, kiểm tra tích hợp theo lịch phù hợp

Một pipeline có thể:

- Chạy unit test với doubles trên mỗi thay đổi nhỏ.
- Chạy integration test với container trong pull request hoặc build chính.
- Chạy sandbox/end-to-end theo lịch, trước release hoặc khi adapter thay đổi.
- Giữ smoke test cho các luồng trọng yếu sau triển khai.

Tần suất phải dựa trên thời gian phản hồi, chi phí sandbox, mức độ thay đổi và rủi ro. Không trì hoãn kiểm tra quan trọng đến sau phát hành chỉ vì suite tốn thời gian.

## 14. Quản lý contract chung giữa fake và implementation thật

Khi nhiều implementation cùng thực hiện một interface, cần một cách kiểm tra hành vi chung.

### 14.1. Shared contract test

Ví dụ repository contract có thể yêu cầu:

- Save rồi find trả về booking tương ứng.
- ID trùng được xử lý theo quy tắc đã định.
- Booking không tồn tại trả về empty.
- Cập nhật trạng thái giữ đúng các trường bất biến.

Một bộ test contract có thể chạy với fake và database implementation:

~~~java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

abstract class BookingRepositoryContract {
    protected abstract BookingRepository repository();

    @Test
    void savesAndFindsBooking() {
        BookingRepository repository = repository();
        Booking booking = aPendingBooking("BKG-101");

        repository.save(booking);

        assertEquals(
            booking,
            repository.findById("BKG-101").orElseThrow()
        );
    }
}
~~~

Fake test có thể kế thừa contract:

~~~java
class InMemoryBookingRepositoryTest extends BookingRepositoryContract {
    @Override
    protected BookingRepository repository() {
        return new InMemoryBookingRepository();
    }
}
~~~

Database test cũng có thể kế thừa contract nhưng tạo database/schema sạch trước mỗi test hoặc dùng transaction/cleanup phù hợp. Cần bảo đảm test isolation và lifecycle tài nguyên.

### 14.2. Shared contract không thay thế test đặc thù

Repository contract chung không thể tự kiểm tra:

- SQL query plan.
- Locking và deadlock.
- Transaction isolation.
- Migration từ schema cũ.
- Concurrency giữa hai transaction.

Các kiểm tra đó thuộc integration suite của implementation thật.

### 14.3. Contract của dịch vụ ngoài

Với HTTP provider, có thể lưu schema và ví dụ request/response được quản lý version. Consumer test xác minh adapter tạo request theo contract. Provider verification hoặc sandbox test xác minh provider trả response tương thích.

Fixture phải được cập nhật qua quy trình review khi contract thay đổi. Không tự động ghi đè fixture bằng response mới nếu chưa xác nhận thay đổi đó là hợp lệ.

## 15. Bài thực hành: cùng một use case với fake và dependency thật

### 15.1. Bối cảnh

Một dịch vụ xác nhận booking cần:

1. Đọc booking PENDING.
2. Gọi payment gateway với số tiền và idempotency key.
3. Nếu payment APPROVED, lưu booking CONFIRMED.
4. Nếu payment DECLINED, giữ booking ở PENDING và trả kết quả từ chối.
5. Không tạo giao dịch thứ hai khi request được gửi lại với cùng idempotency key.

Repository được cung cấp qua interface `BookingRepository`. Payment được cung cấp qua interface `PaymentGateway`.

### 15.2. Phần A – Unit test với test doubles

Tạo:

- Fake repository có state trong bộ nhớ.
- Stub payment trả APPROVED hoặc DECLINED theo cấu hình.
- Mock hoặc spy event publisher nếu cần xác minh event được phát đúng một lần.

Viết test cho:

- Payment approved làm booking chuyển CONFIRMED.
- Payment declined không làm booking chuyển CONFIRMED.
- Payment timeout không tạo booking CONFIRMED.
- Gateway nhận đúng amount và idempotency key.
- Event BookingConfirmed chỉ được phát khi xác nhận thành công.
- Request lặp không làm service tạo side effect trùng trong phạm vi logic mà service chịu trách nhiệm.

Ghi rõ test nào kiểm tra state, test nào kiểm tra interaction. Không cần verify mọi lời gọi getter hoặc helper nội bộ.

### 15.3. Phần B – Integration test với PostgreSQL thật

Dựng PostgreSQL test instance bằng container hoặc môi trường test riêng. Khóa version và schema theo dự án. Tạo database/schema sạch hoặc namespace riêng cho từng test run.

Chạy cùng các repository contract test với PostgreSQL implementation. Bổ sung test đặc thù:

- Lưu rồi đọc booking với mapping đúng.
- Unique constraint ngăn hai booking có cùng business key nếu contract yêu cầu.
- Transaction rollback khi bước cập nhật liên quan thất bại.
- Hai transaction đồng thời giữ cùng ghế không cùng thành công.
- Migration tạo đúng constraint và index.

Có thể tiếp tục stub payment trong các test này để tập trung vào database. Khi mục tiêu là xác minh payment adapter, hãy viết test boundary riêng.

### 15.4. Phần C – So sánh kết quả

Điền bảng sau bằng bằng chứng từ lần chạy:

| Câu hỏi | Fake/in-memory | PostgreSQL thật |
|---|---|---|
| Thời gian khởi tạo và chạy | Ghi thời gian đo | Ghi thời gian đo |
| Save/find theo contract cơ bản | Pass/Fail | Pass/Fail |
| Unique constraint | Có mô phỏng không? | Kết quả thực tế |
| Rollback transaction | Có mô phỏng không? | Kết quả thực tế |
| Concurrency/locking | Phạm vi mô phỏng | Kết quả thực tế |
| Cách cleanup | Reset object | Drop schema/rollback/container |
| Failure khó tái tạo | Có thể cấu hình thế nào? | Có thể tái tạo ra sao? |

Không điền kết quả theo dự đoán. Ghi actual observation và điều kiện môi trường.

### 15.5. Phần D – Phát hiện contract drift

Thử thay đổi một quy tắc của fake, chẳng hạn fake cho phép ID trùng ghi đè record, trong khi PostgreSQL từ chối bằng unique constraint. Chạy shared contract suite với cả hai implementation.

Trả lời:

1. Test nào phát hiện khác biệt?
2. Contract có mô tả rõ hành vi ID trùng chưa?
3. Fake cần sửa hay contract cần làm rõ?
4. Cần thêm integration test đặc thù nào?
5. Có test double nào khác đang mô phỏng cùng quy tắc sai lệch không?

Khôi phục implementation sau thử nghiệm và lưu lại kết luận.

### 15.6. Phần E – Thiết kế hybrid suite

Đề xuất một danh mục test:

| Suite | Dependency | Chạy khi nào? | Bằng chứng |
|---|---|---|---|
| Unit BookingService | Fake repository, stub/mock payment | Mỗi commit/PR | State transition, error path, interaction |
| Repository integration | PostgreSQL thật | PR hoặc build chính | SQL, constraint, transaction, concurrency |
| Payment contract | Contract fixture/provider verification | Khi adapter/contract thay đổi | Request/response compatibility |
| Payment sandbox | Provider sandbox thật | Trước release hoặc theo lịch | Protocol và provider behavior |
| End-to-end booking | Các service test thật | Smoke/release | Luồng nghiệp vụ tích hợp |

Điều chỉnh lịch chạy theo chi phí, thời gian phản hồi và mức độ rủi ro của hệ thống.

### 15.7. Tiêu chí hoàn thành

- Có ít nhất một test dùng stub và một test xác minh interaction có ý nghĩa.
- Có fake stateful và test cho nhiều lần gọi.
- Có integration test chạy với PostgreSQL thật.
- Có bằng chứng về constraint hoặc transaction mà fake không chứng minh được.
- Có shared contract test chạy với cả fake và repository thật.
- Có ghi nhận thời gian chạy và giới hạn của mỗi cách.
- Có chiến lược hybrid gắn từng suite với rủi ro và tần suất chạy.

## 16. Những sai lầm thường gặp

1. **Dùng fake như bằng chứng cho database thật:** fake không tự chứng minh SQL, constraint, transaction hoặc locking. Bổ sung integration test với database thật.
2. **Mock mọi dependency:** test có thể bị gắn chặt với implementation và bỏ lỡ lỗi tích hợp. Giữ test ở boundary quan trọng.
3. **Dùng sandbox cho mọi unit test:** test chậm, dễ bị quota/network và khó tạo lỗi hiếm. Dùng stub để kiểm tra logic, sandbox cho contract/integration phù hợp.
4. **Cho rằng interface bảo đảm semantics giống nhau:** interface thường chỉ mô tả chữ ký thao tác, không mô tả đầy đủ transaction, consistency hay ordering. Viết contract và test đặc thù.
5. **Stub response cũ:** contract drift khiến test pass giả. Version hóa fixture và xác minh với provider.
6. **Mock quá nhiều lời gọi nội bộ:** test fail khi refactor dù hành vi không đổi. Chỉ verify interaction có ý nghĩa ở boundary.
7. **Fake state không được reset:** test phụ thuộc thứ tự hoặc chạy song song bị lỗi. Tạo instance/namespace riêng và cleanup.
8. **Fake mô phỏng quá phức tạp:** fake trở thành một database hoặc broker thứ hai khó tin cậy. Giữ fake nhỏ và dùng dependency thật cho semantics phức tạp.
9. **Chỉ chạy integration test bằng tay:** lỗi tích hợp dễ tái xuất hiện. Tự động hóa các integration test có giá trị và kiểm soát môi trường.
10. **Không ghi rõ phần được thay thế:** người đọc tưởng test đã kiểm tra provider/database thật. Ghi dependency thật, double và giới hạn ngay trong test/report.
11. **Coi mọi lỗi trong test có dependency thật là defect sản phẩm:** môi trường, dữ liệu, quota và sandbox cũng có thể gây lỗi. Thu thập evidence và phân loại đúng.
12. **Dùng lại production data hoặc credential:** tạo rủi ro dữ liệu và side effect. Dùng fixture, account và secret riêng cho test.

## 17. Checklist chọn và review dependency trong test

- [ ] Mục tiêu test và rủi ro cần xác minh được nêu rõ.
- [ ] Dependency nào thật và dependency nào được thay thế được ghi nhận.
- [ ] Stub chỉ điều khiển phản hồi cần thiết.
- [ ] Mock chỉ xác minh tương tác thuộc contract hoặc side effect quan trọng.
- [ ] Fake có phạm vi nhỏ, state rõ và cleanup xác định.
- [ ] In-memory implementation không được coi là tương đương database nếu chưa chứng minh.
- [ ] Fidelity được đánh giá theo implementation, protocol, state, timing, failure và configuration.
- [ ] Test double có contract test hoặc integration test phát hiện drift.
- [ ] Stateful behavior như retry, idempotency, transaction và eventual consistency được kiểm tra đúng nơi.
- [ ] Dependency thật chạy trong môi trường cô lập, version/config được ghi nhận.
- [ ] Test không dùng production credential hoặc dữ liệu không được phép.
- [ ] Test song song không chia sẻ mutable state ngoài ý muốn.
- [ ] Integration test kiểm tra semantics mà fake không thể chứng minh.
- [ ] Bộ test hybrid có tần suất chạy phù hợp với rủi ro và chi phí.
- [ ] Evidence phân biệt rõ observation, expected, actual và giới hạn của môi trường.

## 18. Ghi nhớ

**Phụ thuộc thật và test double tạo ra những loại bằng chứng khác nhau.** Database, broker hoặc service thật giúp xác minh semantics tích hợp như protocol, transaction, constraint, persistence và concurrency. Stub giúp điều khiển phản hồi; mock giúp kiểm tra tương tác có ý nghĩa; fake hoặc in-memory implementation cung cấp hành vi nhẹ và có state để kiểm tra logic nhanh.

Không có test double nào tự động tương đương dependency thật. Fidelity cần được đánh giá theo từng chiều; tốc độ và isolation cần được cân bằng với nguy cơ contract drift. Đặc biệt với stateful behavior, hãy kiểm tra nhiều lần gọi, retry, idempotency, rollback và eventual consistency thay vì chỉ xác minh một response.

Chiến lược hiệu quả thường là hybrid: unit test dùng doubles để phản hồi nhanh và kiểm tra logic; integration/contract test dùng dependency thật tại boundary quan trọng; sandbox hoặc end-to-end test xác minh luồng tích hợp có rủi ro cao. Ghi rõ phần nào đã được thay thế, chạy shared contract suite khi có nhiều implementation và dùng evidence thực tế để quyết định nơi cần kiểm thử tiếp theo.
