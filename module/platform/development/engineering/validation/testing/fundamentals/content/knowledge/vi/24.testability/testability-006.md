# Điểm thay thế phụ thuộc và giới hạn của việc chỉ dùng mock

> **Chương:** Khả năng kiểm thử  
> **Module:** VALIDATION_TESTING_FUNDAMENTALS — xây dựng nền tảng kiểm thử phần mềm từ phân biệt error, defect, failure đến verification, validation, cấp độ và loại kiểm thử; thiết kế test case, chuẩn bị dữ liệu và môi trường, lựa chọn kiểm thử thủ công hoặc tự động, ghi nhận lỗi và đánh giá mức bao phủ theo rủi ro.

## 1. Vì sao cần điểm thay thế phụ thuộc?

Một dịch vụ đặt vé phải kiểm tra ghế còn trống, tạo lượt giữ, tính thời hạn và gửi yêu cầu thanh toán. Nếu code gọi trực tiếp database, đồng hồ hệ thống và payment provider bên trong logic nghiệp vụ, test có thể phải khởi động đủ các dependency đó mới chạy được. Test trở nên chậm, khó kiểm soát dữ liệu và khó tạo các tình huống hiếm như timeout hoặc thời điểm hết hạn chính xác.

Nhóm có thể dùng mock để thay repository, clock và payment provider. Điều này giúp test logic nhanh, nhưng nếu tất cả test đều chỉ dùng mock, nhóm có thể không phát hiện:
- SQL query sai hoặc transaction không hoạt động.
- Adapter thật không chuyển đúng dữ liệu theo interface.
- Cấu hình endpoint hoặc credential bị sai.
- Schema/event contract giữa hai service không tương thích.
- Hành vi của provider khác với những gì mock đã giả định.
- Dependency injection hoặc wiring trong ứng dụng thật bị cấu hình nhầm.

Cần một cách thiết kế cho phép thay dependency trong test mà không phải sửa logic đang kiểm tra, đồng thời vẫn giữ những test cần dependency thật để xác minh tích hợp.

**Điểm thay thế phụ thuộc (dependency seam)** là một ranh giới trong thiết kế phần mềm tại đó có thể thay thế, điều khiển hoặc quan sát một dependency mà không phải thay đổi logic nghiệp vụ đang được kiểm tra. Ví dụ: một interface repository được truyền vào service, một hàm clock được nhận qua tham số, một adapter HTTP được cấu hình ở composition root hoặc một factory tạo client.

Seam làm cho hành vi bên ngoài có thể được điều khiển từ bên ngoài thành phần đang kiểm tra. Nó không nhất thiết là mock. Tại seam có thể dùng mock, stub, fake, implementation thật trong test hoặc một adapter sandbox.

### Mục tiêu học tập

Sau bài này, người học có thể:
- Giải thích dependency seam và vì sao seam làm tăng khả năng kiểm thử.
- Phân biệt seam, dependency injection, interface/port và test double.
- Nhận diện các dependency ẩn như thời gian, random, file, mạng, environment và global state.
- Thiết kế constructor injection, function parameter, factory và adapter boundary phù hợp.
- Chọn mock, stub, fake hoặc dependency thật theo câu hỏi kiểm thử.
- Nhận diện rủi ro khi chỉ dùng mock để kiểm tra mọi tương tác.
- Bổ sung contract test và integration test để xác minh adapter và wiring thật.
- Đánh giá khả năng kiểm thử như một thuộc tính kiến trúc, không chỉ là khả năng viết script.

## 2. Dependency làm test khó như thế nào?

Dependency là thành phần mà code cần sử dụng để hoàn thành công việc. Nó có thể nằm trong cùng process hoặc ở hệ thống bên ngoài.

Ví dụ trong chức năng đặt vé:
- SeatRepository đọc và cập nhật trạng thái ghế.
- PaymentGateway gửi yêu cầu thu tiền.
- Clock cung cấp thời điểm hiện tại.
- IdGenerator tạo mã order/hold.
- NotificationSender gửi email hoặc SMS.
- FeatureFlagProvider đọc cấu hình bật/tắt tính năng.
- FileStore lưu hóa đơn.
- MessagePublisher phát sự kiện.

Nếu code tự tạo hoặc tự truy cập các dependency này, test khó thay đổi chúng.

### 2.1. Dependency bên ngoài và dependency ẩn

| Loại dependency | Ví dụ | Vì sao gây khó test? |
|---|---|---|
| Database | SQL connection, ORM global client | Cần schema, dữ liệu, transaction và môi trường. |
| Network | HTTP client, DNS, TLS | Phụ thuộc mạng, endpoint và thời gian phản hồi. |
| Thời gian | Date.now, system clock | Test phụ thuộc thời điểm chạy và timezone. |
| Random | UUID/random number | Expected result khó cố định. |
| File system | Đọc/ghi đường dẫn mặc định | Phụ thuộc OS, quyền và trạng thái file cũ. |
| Environment | Biến môi trường, config toàn cục | Test phụ thuộc máy/CI và thứ tự khởi tạo. |
| Process/global state | Singleton mutable, static cache | State có thể rò giữa test. |
| Concurrency | Thread, scheduler, queue | Khó tái hiện race và thứ tự xử lý. |

Dependency ẩn nguy hiểm vì chữ ký hàm không cho thấy đầy đủ điều kiện bên ngoài mà hàm đang dựa vào.

### 2.2. Dấu hiệu code khó kiểm thử

- Test phải khởi động toàn bộ ứng dụng chỉ để kiểm tra một quy tắc nhỏ.
- Không thể kiểm tra thời điểm hết hạn mà không chờ thời gian thật.
- Test phải gọi payment provider thật để kiểm tra logic discount.
- Không thể thay ID ngẫu nhiên để so sánh expected result.
- Một test chỉ chạy được sau test khác vì dùng chung singleton.
- Test phải thay đổi global environment hoặc module cache.
- Không thể xác định request đi tới adapter nào.
- Test thất bại do dependency không sẵn sàng dù logic đang kiểm tra không liên quan.

Những dấu hiệu này thường cho thấy cần tạo seam rõ hơn hoặc tách trách nhiệm.

## 3. Seam, enabling point và test double

Ba khái niệm liên quan nhưng không đồng nghĩa.

- **Seam:** vị trí/ranh giới cho phép thay hành vi phụ thuộc.
- **Enabling point:** cơ chế chọn implementation được dùng tại seam, ví dụ constructor argument, factory, configuration hoặc dependency container.
- **Test double:** thành phần thay thế được đưa vào qua seam để phục vụ test, chẳng hạn stub, mock hoặc fake.

Ví dụ:
- Service nhận interface PaymentGateway trong constructor: đó là seam.
- Composition root quyết định truyền HttpPaymentGateway ở production hoặc FakePaymentGateway trong test: đó là enabling point.
- FakePaymentGateway hoặc mock được truyền vào test: đó là test double.

Một interface không tự tạo ra seam hữu ích nếu code vẫn tự khởi tạo implementation thật bên trong. Phải có cơ chế để caller chọn implementation.

### 3.1. Seam không nhất thiết phải là interface

Có thể tạo seam bằng:
- Tham số hàm.
- Constructor parameter.
- Factory.
- Callback.
- Adapter.
- Module boundary.
- Configuration.
- Process/network boundary.
- Storage abstraction.

Chọn cách đơn giản nhất phù hợp với ngôn ngữ và kiến trúc. Không cần tạo interface cho mọi hàm chỉ để có thể mock.

### 3.2. Seam phải giữ nguyên mục tiêu cần kiểm tra

Khi thay dependency, test cần tiếp tục chạy cùng logic nghiệp vụ đang kiểm tra. Nếu test thay luôn chính logic đó bằng mock, test chỉ xác minh mock đã được cấu hình như thế nào.

Ví dụ, khi kiểm tra HoldSeatService, có thể thay repository và clock; không thay HoldSeatService bằng mock rồi kết luận quy tắc giữ ghế đã đúng.

## 4. Các loại seam thường gặp

| Loại seam | Cách tạo | Ví dụ |
|---|---|---|
| Object seam | Truyền collaborator qua constructor hoặc property | Inject SeatRepository vào HoldSeatService. |
| Function seam | Truyền hàm như một tham số | Inject now() hoặc generateId(). |
| Factory seam | Để factory tạo dependency | Inject PaymentClientFactory. |
| Adapter seam | Tách giao tiếp công nghệ khỏi logic ứng dụng | PaymentGateway port và HTTP adapter. |
| Module seam | Thay module ở ranh giới import | Dùng test implementation cho module email. |
| Configuration seam | Chọn endpoint/implementation bằng config | Sandbox payment endpoint. |
| Process seam | Chạy dependency ở process riêng | Test service qua local server/container. |
| Network seam | Thay endpoint hoặc transport | Mock server, sandbox hoặc service thật. |
| Storage seam | Tách truy cập dữ liệu/tệp | Repository hoặc FileStore. |

Một seam có thể thuộc nhiều loại. Ví dụ một adapter HTTP được chọn bằng factory và được cấu hình endpoint qua environment.

## 5. Constructor injection: truyền dependency vào đối tượng

Constructor injection là cách phổ biến để làm dependency tường minh. Thành phần nhận dependency từ bên ngoài thay vì tự tạo chúng.

~~~typescript
interface SeatRepository {
  findActive(showId: string, seatId: string, now: number): Promise<Hold | undefined>;
  createIfNoActiveHold(hold: Hold, now: number): Promise<boolean>;
}

interface Clock {
  now(): number;
}

class HoldSeatService {
  constructor(
    private readonly seats: SeatRepository,
    private readonly clock: Clock
  ) {}

  async hold(input: Hold): Promise<'HELD' | 'UNAVAILABLE'> {
    const now = this.clock.now();
    const created = await this.seats.createIfNoActiveHold(input, now);
    return created ? 'HELD' : 'UNAVAILABLE';
  }
}
~~~

Test có thể truyền FakeSeatRepository và FixedClock. Production composition root truyền DatabaseSeatRepository và SystemClock.

Ở đây createIfNoActiveHold phải là thao tác nguyên tử theo contract: repository tự kiểm tra và tạo trong cùng một thao tác có bảo đảm phù hợp. Không dựa vào chuỗi đọc trước rồi ghi sau, vì hai request đồng thời có thể cùng thấy ghế còn trống. Unit test với Fake chỉ kiểm tra logic gọi port; integration/concurrency test với database thật phải xác minh transaction hoặc constraint thực thi bảo đảm đó.

### 5.1. Lợi ích

- Dependency nhìn thấy ngay trong constructor.
- Test có thể thay từng collaborator.
- Không cần sửa global state để thay dependency.
- Thành phần dễ chạy trong isolation.
- Cấu hình production/test được tập trung ở composition root.

### 5.2. Giới hạn và lưu ý

- Constructor có thể phình to nếu class có quá nhiều trách nhiệm.
- Không nên truyền một service locator lớn rồi để class tự tìm mọi dependency.
- Không inject dependency không cần thiết chỉ để mock.
- Dependency nên được khai báo theo capability mà class thực sự dùng.
- Không để test tự khởi tạo graph phức tạp giống production nếu chỉ cần một unit.

Nếu constructor có hàng chục dependency, đó có thể là dấu hiệu class đang làm quá nhiều việc hoặc ranh giới module chưa hợp lý.

## 6. Function parameter seam: truyền hành vi cần kiểm soát

Một dependency đơn giản có thể là hàm. Không nhất thiết phải tạo class/interface riêng.

Ví dụ cần kiểm tra logic tạo thời hạn giữ ghế:

~~~typescript
type Now = () => number;
type IdGenerator = () => string;

function createHold(
  showId: string,
  seatId: string,
  customerId: string,
  now: Now,
  newId: IdGenerator
): Hold {
  const createdAt = now();

  return {
    id: newId(),
    showId,
    seatId,
    customerId,
    createdAt,
    expiresAt: createdAt + 300000
  };
}
~~~

Test có thể cung cấp hàm cố định:

~~~typescript
const fixedNow = () => 1000000;
const fixedId = () => 'HOLD-TEST-01';

const hold = createHold(
  'SHOW-1',
  'A12',
  'CUSTOMER-1',
  fixedNow,
  fixedId
);

expect(hold.id).toBe('HOLD-TEST-01');
expect(hold.expiresAt).toBe(1300000);
~~~

### 6.1. Khi nào dùng function seam?

- Clock hoặc nguồn thời gian.
- ID generator.
- Random source.
- Policy hoặc predicate nhỏ.
- Callback để ghi nhận event.
- Retry delay/scheduler.
- Bộ đọc cấu hình đơn giản.

Nếu một nhóm hàm có state và contract đáng kể, object/interface có thể rõ hơn. Chọn abstraction theo trách nhiệm, không theo số lượng mock.

## 7. Factory seam: kiểm soát việc tạo dependency

Một số dependency không được tạo trực tiếp ở constructor vì cần cấu hình hoặc khởi tạo theo request. Factory seam giúp thay cách tạo.

~~~typescript
interface PaymentClient {
  charge(input: ChargeRequest): Promise<ChargeResult>;
}

interface PaymentClientFactory {
  create(merchantId: string): PaymentClient;
}

class PaymentService {
  constructor(private readonly factory: PaymentClientFactory) {}

  async charge(merchantId: string, input: ChargeRequest): Promise<ChargeResult> {
    const client = this.factory.create(merchantId);
    return client.charge(input);
  }
}
~~~

Trong test, factory có thể trả về client fake hoặc mock. Trong production, factory tạo HTTP client với credential và endpoint phù hợp.

### 7.1. Cẩn thận với factory toàn cục

Một factory global có thể làm test phụ thuộc thứ tự nếu test thay implementation mà không khôi phục. Ưu tiên truyền factory theo object graph hoặc scope rõ ràng. Nếu buộc dùng registry toàn cục, cần cơ chế reset trong finally và không chạy song song trên cùng mutable registry.

## 8. Ports and adapters: seam ở ranh giới kiến trúc

Ports and adapters (còn gọi là hexagonal architecture) đặt logic ứng dụng ở trung tâm và định nghĩa các port mà ứng dụng cần. Adapter triển khai port để kết nối database, HTTP, message broker hoặc dịch vụ ngoài.

Ví dụ:

~~~text
                  +----------------------+
                  |    Booking API       |
                  +----------+-----------+
                             |
                             v
                  +----------------------+
                  |  Booking Application |
                  |  HoldSeatService     |
                  +---+--------------+---+
                      |              |
             SeatRepository      PaymentGateway
                      |              |
             +--------+---+     +----+-------------+
             | DB Adapter |     | HTTP Adapter     |
             +------------+     +------------------+

          Test có thể thay adapter bằng Fake/Mock
          hoặc dùng adapter thật trong integration test.
~~~

### 8.1. Port thuộc về nhu cầu của ứng dụng

Port mô tả capability mà application cần, không nhất thiết sao chép API của vendor.

Ví dụ, application cần:
- Tạo payment.
- Tra cứu payment theo reference.
- Xử lý kết quả từ chối.

PaymentGateway port nên diễn đạt các hành vi đó. Adapter chịu trách nhiệm chuyển sang request/response cụ thể của provider.

### 8.2. Adapter thật và adapter test

| Port | Adapter production | Adapter test |
|---|---|---|
| SeatRepository | DatabaseSeatRepository | InMemoryFakeSeatRepository |
| PaymentGateway | HttpPaymentGateway | FakePaymentGateway hoặc mock |
| Clock | SystemClock | FixedClock |
| EventPublisher | BrokerEventPublisher | InMemoryEventPublisher |
| FileStore | ObjectStorageFileStore | TemporaryFileStore |

Điều quan trọng là cả hai adapter phải đáp ứng semantics của port trong phạm vi được công bố. Nếu không, test dùng adapter test có thể cho kết quả khác production.

## 9. Seam cho thời gian, random và ID

Các hàm lấy thời gian và random thường bị bỏ qua khi phân tích dependency, nhưng chúng ảnh hưởng trực tiếp tới khả năng tái hiện.

### 9.1. Thời gian

Không gọi trực tiếp system clock ở mọi nơi nếu logic cần kiểm thử chính xác thời điểm. Truyền Clock hoặc now function để test điều khiển:
- Trước thời điểm hết hạn.
- Đúng thời điểm hết hạn.
- Sau thời điểm hết hạn.
- Ngày đổi tháng/năm.
- Timezone và daylight saving nếu áp dụng.

Đồng thời cần integration test cho scheduler hoặc runtime thật nếu chức năng phụ thuộc timer của hệ thống.

### 9.2. Random và ID

Truyền generator giúp:
- Test expected ID ổn định.
- Tái hiện seed.
- Kiểm tra collision handling.
- Kiểm tra idempotency.
- Không phải sửa output sau khi chạy.

Không hard-code ID trong production chỉ để test dễ. Thay nguồn tạo ID tại seam, giữ quy tắc định dạng/uniqueness ở implementation phù hợp.

### 9.3. Environment và feature flags

Đọc environment trực tiếp trong domain logic làm test khó kiểm soát. Có thể parse config ở composition root rồi truyền object cấu hình đã xác thực vào application.

Test cần kiểm tra:
- Giá trị mặc định.
- Giá trị thiếu/sai.
- Khác biệt sandbox/production.
- Feature flag bật/tắt.
- Config không hợp lệ phải fail rõ.

Không dùng config mock để kết luận file cấu hình hoặc secret deployment thật đã được nạp đúng; cần kiểm tra startup/config integration.

## 10. Seam cho HTTP và dịch vụ bên ngoài

HTTP client là một dependency có thể được thay ở nhiều mức:
- Mock method client để kiểm tra request được tạo.
- Fake adapter để trả response theo state.
- Mock server để kiểm tra serialization, header và transport.
- Sandbox provider để kiểm tra contract tích hợp.
- Provider thật theo quy trình được phê duyệt khi cần xác minh production-like behavior.

### 10.1. Chọn mức seam theo câu hỏi

| Câu hỏi kiểm thử | Mức thay thế phù hợp |
|---|---|
| Application có yêu cầu charge đúng amount/currency không? | Mock/Spy tại PaymentGateway port. |
| Adapter có serialize đúng request và parse response không? | Mock HTTP server hoặc contract test adapter. |
| Hệ thống có xử lý callback provider đúng không? | Sandbox hoặc callback fixture theo contract. |
| Credential/endpoint cấu hình đúng không? | Integration test trong môi trường test. |
| Provider có đáp ứng latency/quota thực tế không? | Test có kiểm soát với sandbox hoặc môi trường được phê duyệt. |

Không cần gọi provider thật trong mọi unit test. Nhưng một mock trả APPROVED không chứng minh provider chấp nhận request thật.

### 10.2. Timeout, retry và lỗi mạng

Có thể dùng seam ở transport để mô phỏng:
- Timeout.
- Connection reset.
- HTTP 429/5xx.
- Response sai schema.
- Callback đến trễ hoặc lặp.
- Network unavailable.

Test cần xác minh retry policy, idempotency, circuit breaker và trạng thái cuối. Mock transport chỉ chứng minh logic ứng dụng phản ứng với response đã dựng; integration test vẫn cần xác minh cấu hình timeout/TLS/serialization thật.

## 11. Seam cho database và persistence

Một repository port cho phép application test độc lập với database. Nhưng database có nhiều semantics mà Fake hoặc Mock không thể đại diện đầy đủ.

### 11.1. Mock repository phù hợp khi

- Chỉ cần kiểm tra service xử lý một kết quả trả về cụ thể.
- Cần xác minh một thao tác được gọi với tham số đúng.
- Cần mô phỏng lỗi persistence ở ranh giới application.
- Database behavior không thuộc câu hỏi của test.

### 11.2. Fake repository phù hợp khi

- Cần stateful behavior cho nhiều thao tác.
- Cần lưu/tìm/cập nhật record theo contract đơn giản.
- Cần tạo dữ liệu nhanh, cô lập.
- Cần kiểm tra orchestration hoặc domain service.

### 11.3. Database thật cần được kiểm tra khi

- SQL/query mapping quan trọng.
- Unique/foreign key/check constraint cần xác minh.
- Transaction/rollback/locking/isolation là mục tiêu.
- Migration hoặc index thay đổi.
- Pagination, sorting hoặc query performance quan trọng.
- Concurrency có thể gây lost update hoặc duplicate record.

### 11.4. Ví dụ ranh giới test

- Unit test: HoldSeatService dùng Fake repository để kiểm tra quy tắc ứng dụng.
- Contract test: chạy cùng repository contract trên Fake và DatabaseSeatRepository.
- Integration test: dùng database test thật để xác minh unique constraint và transaction.
- Concurrency test: nhiều transaction thực hiện giữ cùng ghế và xác minh invariant.

Không lấy kết quả unit test với mock repository làm bằng chứng cho transaction của database.

## 12. Seam cho file, queue và notification

Các dependency khác cũng nên có ranh giới rõ.

### 12.1. File system

Một FileStore port có thể định nghĩa write/read/delete. Test dùng temporary directory hoặc in-memory fake. Integration test cần xác minh quyền, encoding, path, dung lượng, atomic write và semantics của storage thật khi chúng thuộc yêu cầu.

### 12.2. Message queue

EventPublisher port giúp application phát event mà không biết broker cụ thể. Test có thể dùng in-memory publisher để kiểm tra event logic; integration test cần xác minh serialization, routing, delivery, retry, ordering và consumer group theo contract.

### 12.3. Email/SMS

NotificationSender seam cho phép test nội dung và điều kiện gửi mà không phát email/SMS thật. Dùng sink hoặc sandbox cho integration test. Không để mock-only test làm nhóm quên kiểm tra template, cấu hình sender, domain authentication hoặc mapping recipient thật khi các yếu tố đó quan trọng.

## 13. Mock giúp gì và giới hạn ở đâu?

Mock là test double được cấu hình để ghi nhận và/hoặc xác minh tương tác. Mock có ích khi câu hỏi của test là “thành phần này có yêu cầu collaborator thực hiện hành động đúng không?”.

Ví dụ:
- PaymentGateway.charge được gọi đúng một lần.
- Request chứa amount và currency đúng.
- NotificationSender không được gọi khi payment bị từ chối.
- EventPublisher được gọi sau khi order chuyển trạng thái hợp lệ.

### 13.1. Mock phù hợp với interaction contract

~~~typescript
const payment = {
  charge: jest.fn().mockResolvedValue({
    status: 'APPROVED',
    reference: 'PAY-TEST-01'
  })
};

const service = new CheckoutService(payment, repository);
await service.checkout(order);

expect(payment.charge).toHaveBeenCalledTimes(1);
expect(payment.charge).toHaveBeenCalledWith({
  orderId: order.id,
  amount: 250000,
  currency: 'VND'
});
~~~

Đây là ví dụ minh họa theo cú pháp Jest. Trong test thực tế, cần đảm bảo repository và order được chuẩn bị đúng, và assertion về tương tác có liên hệ với contract cần kiểm tra.

### 13.2. Mock không chứng minh implementation collaborator hoạt động

Test trên không chứng minh:
- HttpPaymentGateway serialize request đúng.
- Header/signature được tạo đúng.
- TLS, timeout và retry được cấu hình đúng.
- Provider chấp nhận request.
- Callback được xác minh chữ ký đúng.
- Database lưu payment đúng.

Mock chỉ chứng minh CheckoutService yêu cầu payment collaborator theo cách đã assert.

## 14. Rủi ro khi chỉ dùng mock

Mock-only testing là tình trạng hầu hết hoặc toàn bộ dependency được thay bằng mock trong mọi test, kể cả ở những nơi cần bằng chứng về integration hoặc infrastructure.

### 14.1. Test có thể xác nhận implementation thay vì behavior

Nếu test mock từng method và assert thứ tự gọi nội bộ, test có thể pass khi behavior người dùng sai nhưng chuỗi lời gọi vẫn giống kỳ vọng.

Ví dụ service gọi:
1. repository.save(order).
2. payment.charge(amount).
3. ticket.issue(order).

Test có thể pass vì các method được gọi đúng thứ tự, nhưng payment amount thực tế sai do adapter mapping hoặc order total tính sai ở nơi khác.

### 14.2. Mock có thể tạo thế giới không thể xảy ra

Một mock có thể trả về trạng thái không phù hợp với invariant:
- Payment vừa DECLINED vừa APPROVED.
- Repository trả record không tồn tại trong database.
- Queue xác nhận message đã publish dù broker thật từ chối.
- Provider trả response có field mà schema thật không bao giờ phát.

Nếu test không xác định các trạng thái mock có thể xảy ra, nhóm đang kiểm tra logic trên một mô hình không thực tế.

### 14.3. Mock có thể lệch contract

Khi API provider thay đổi:
- Adapter thật gửi field cũ.
- Mock vẫn trả response thành công theo schema cũ.
- Unit test tiếp tục pass.
- Integration failure chỉ xuất hiện sau deploy.

Cần contract test hoặc sandbox test để phát hiện lệch này.

### 14.4. Mock có thể che lỗi wiring và configuration

Tất cả unit tests có thể truyền đúng mock vào service, nhưng production composition root lại:
- Đăng ký nhầm adapter.
- Không truyền credential.
- Chọn sai endpoint.
- Không đăng ký consumer.
- Dùng timeout mặc định không phù hợp.
- Khởi tạo hai instance khác nhau khiến state không nhất quán.

Một số integration/smoke tests phải kiểm tra application được lắp ghép như khi chạy thật.

### 14.5. Mock quá mức làm test mong manh

Nếu test assert:
- Mọi method call.
- Thứ tự nội bộ.
- Số lần gọi không thuộc behavior contract.
- Tên private method hoặc cấu trúc implementation.

Một refactor không đổi behavior cũng làm test fail. Khi đó test cản trở thay đổi an toàn và nhóm có thể mất niềm tin.

### 14.6. Bảng rủi ro mock-only

| Rủi ro | Vì sao mock-only bỏ sót | Bằng chứng bổ sung |
|---|---|---|
| SQL/query sai | Mock không thực thi SQL. | Database integration test. |
| Transaction race | Mock không tái tạo locking/isolation. | Concurrency test với DB thật. |
| HTTP serialization sai | Mock ở port không đi qua adapter. | Adapter contract/mock-server test. |
| Config sai | Test truyền dependency đúng bằng tay. | Composition/startup smoke test. |
| Provider đổi schema | Mock vẫn dùng response cũ. | Contract/sandbox test. |
| Queue routing sai | In-memory mock không dùng broker. | Broker integration test. |
| Permission sai ở storage | Mock bỏ qua policy thật. | Integration/security test. |
| Retry tạo duplicate | Mock có thể không mô phỏng delivery semantics. | Integration test retry/idempotency. |

## 15. Tránh hai cực: mock mọi thứ và không mock gì

Mock quá nhiều làm mất bằng chứng tích hợp. Không mock gì khiến unit test chậm, phụ thuộc mạng và khó tái hiện. Cần chọn mức thay thế theo ranh giới.

| Câu hỏi | Lựa chọn thường phù hợp |
|---|---|
| Logic nghiệp vụ xử lý kết quả collaborator ra sao? | Stub/Fake hoặc Mock tại port. |
| Application gửi command đúng không? | Mock/Spy tại port nếu interaction là contract. |
| State nhiều bước cần được duy trì? | Fake. |
| Adapter chuyển request/response đúng không? | Adapter test với mock server hoặc sandbox. |
| Database constraint/transaction đúng không? | Database thật trong integration test. |
| Hệ thống được wiring/cấu hình đúng không? | Startup/composition smoke test. |
| User workflow có hoạt động end-to-end không? | E2E với dependency đại diện/thật phù hợp. |

### 15.1. Chọn dependency thật theo phạm vi

Không nhất thiết mọi dependency phải thật trong một test. Có thể:
- Dùng database thật nhưng mock email.
- Dùng payment sandbox nhưng fake notification.
- Dùng broker thật nhưng fake external analytics.
- Dùng service thật và giả lập provider không thuộc mục tiêu.

Điều quan trọng là nêu rõ boundary nào được kiểm tra thật và boundary nào được thay thế.

## 16. Contract test nối seam với implementation thật

Contract test kiểm tra implementation đáp ứng một tập hành vi đã thống nhất tại ranh giới.

Ví dụ SeatRepository contract:
- Lưu hold và truy vấn lại.
- Không tạo hold trùng theo rule.
- Xử lý mốc hết hạn đúng.
- Trả not-found đúng semantics.
- Bảo toàn quan hệ show/seat.

Chạy cùng bộ contract test trên:
1. InMemoryFakeSeatRepository.
2. DatabaseSeatRepository.

Nếu Fake pass nhưng implementation thật fail, có thể adapter thật lệch contract hoặc Fake mô hình hóa sai. Cần xác định nguồn contract từ requirement, không tự chọn implementation nào làm chuẩn.

### 16.1. Consumer-driven contract

Với API/service độc lập, consumer có thể mô tả request/response mà nó dựa vào. Provider xác minh mình đáp ứng contract đó. Cách này giúp phát hiện thay đổi schema hoặc semantics trước khi hai service tích hợp trong production.

Contract test không thay thế toàn bộ E2E hoặc performance test. Nó tập trung vào thỏa thuận giữa các thành phần.

## 17. Integration test xác minh điều mock không thể

Integration test đặt hai hoặc nhiều thành phần thật cùng hoạt động qua ranh giới cần kiểm tra.

Ví dụ:
- Application + database thật.
- Adapter HTTP + mock server có schema/transport.
- Service producer + broker + consumer.
- Application + payment sandbox.
- Startup configuration + dependency container.

### 17.1. Giữ integration test tập trung

- Chọn ranh giới và mục tiêu cụ thể.
- Dùng dữ liệu cô lập.
- Quản lý cleanup và side effect.
- Chờ condition bất đồng bộ có timeout.
- Ghi build, config, endpoint và correlation ID.
- Chỉ kiểm tra những semantics mà integration test cần chứng minh.

Integration test có thể chậm hơn unit test, vì vậy nên chọn theo rủi ro thay vì nhân bản mọi unit case.

### 17.2. Test pyramid và portfolio

Một bộ kiểm thử cân bằng có thể gồm:
- Nhiều unit/component tests nhanh.
- Một số lượng vừa phải integration/contract tests.
- Một tập E2E nhỏ cho hành trình quan trọng.
- Manual exploratory và usability sessions theo thay đổi/rủi ro.

Đây là định hướng, không phải tỷ lệ cứng. Hệ thống có ranh giới phức tạp hoặc rủi ro dữ liệu cao có thể cần nhiều integration tests hơn. Chọn theo kiến trúc và failure mode.

## 18. Thiết kế seam mà không làm kiến trúc phức tạp quá mức

Testability là thuộc tính kiến trúc, nhưng không nên tạo abstraction chỉ để framework mock có thể thay mọi class.

### 18.1. Nguyên tắc thiết kế

- Tách domain logic khỏi I/O và framework.
- Đặt dependency ở ranh giới có ý nghĩa nghiệp vụ/kỹ thuật.
- Dùng interface/port cho capability bên ngoài khi có lợi ích thay thế.
- Đưa config và system resource vào composition root.
- Dùng immutable input/output khi phù hợp.
- Truyền clock/random/ID source khi chúng ảnh hưởng expected result.
- Giữ adapter mỏng và dễ kiểm tra contract.
- Không để domain layer import trực tiếp SDK vendor nếu có thể tránh.

### 18.2. Tránh abstraction không cần thiết

Không phải mọi hàm thuần đều cần interface. Không cần mock một hàm tính tổng đơn giản nếu có thể truyền input và kiểm tra output trực tiếp.

Không tạo một interface chỉ có một implementation và không có ranh giới thay thế có ý nghĩa nếu nó chỉ làm code dài hơn. Nhưng một dependency ngoài như payment provider, database hoặc clock thường đáng có boundary rõ.

### 18.3. Composition root

Composition root là nơi ứng dụng lắp ghép các implementation:
- Production chọn database adapter, HTTP payment adapter, system clock.
- Test chọn fake repository, mock gateway hoặc fixed clock.
- Staging chọn sandbox gateway và cấu hình phù hợp.

Không để logic nghiệp vụ tự kiểm tra environment rồi tự tạo adapter production/test ở nhiều nơi. Việc chọn implementation nên tập trung, dễ review và có startup test.

## 19. Những anti-pattern thường gặp

| Anti-pattern | Hậu quả | Cách cải thiện |
|---|---|---|
| Class tự tạo database/client bên trong | Khó thay dependency. | Constructor/factory injection. |
| Mock mọi collaborator trong mọi test | Không có bằng chứng tích hợp. | Bổ sung contract và integration tests. |
| Mock cả class đang kiểm tra | Không kiểm tra logic thực. | Giữ SUT thật, thay dependency của nó. |
| Assert mọi lời gọi nội bộ | Test mong manh khi refactor. | Assert public behavior hoặc interaction contract cần thiết. |
| Global mutable registry cho test | Rò state và xung đột song song. | Dependency scope rõ, instance riêng. |
| Interface cho mọi hàm | Abstraction thừa, khó đọc. | Tạo seam ở boundary có ý nghĩa. |
| Fake và production dùng chung code sai | Common-mode defect, test pass giả. | Contract độc lập và integration tests. |
| Mock response không hợp lệ | Mô hình hóa trạng thái không thể xảy ra. | Dựa trên contract/schema thật. |
| Chỉ test adapter bằng mock adapter | Không chạy code adapter thật. | Mock server/sandbox và contract test. |
| Không test composition root | Wiring/config sai bị bỏ sót. | Startup/smoke test với config test thực tế. |
| Dùng test hook trong production API | Mở bề mặt điều khiển không cần thiết. | Ưu tiên injection/configuration nội bộ có kiểm soát. |
| Thay mọi dependency bằng mock trong E2E | E2E không còn chứng minh tích hợp chính. | Chỉ thay dependency ngoài phạm vi và ghi rõ boundary. |

## 20. Ví dụ tổng hợp: thiết kế seam cho luồng đặt vé

### 20.1. Phân rã trách nhiệm

Booking application cần:
- SeatRepository: kiểm tra và giữ ghế.
- PaymentGateway: thu tiền.
- Clock: xác định thời điểm.
- IdGenerator: tạo order/payment ID.
- EventPublisher: phát BookingConfirmed.

Mỗi dependency là một capability riêng. Service không cần biết database driver, HTTP library, broker hoặc cách tạo UUID.

### 20.2. Chiến lược test

| Test | SeatRepository | PaymentGateway | Clock/ID | Mục tiêu |
|---|---|---|---|---|
| Unit booking rules | Fake | Stub | Fixed | Logic giữ ghế và kết quả nghiệp vụ. |
| Interaction test | Fake | Mock | Fixed | Gửi amount/currency đúng và không gọi payment khi ghế unavailable. |
| Repository contract | Implementation được kiểm tra | Không dùng | Fixed | Semantics lưu/truy vấn hold. |
| Database integration | DB thật | Fake | Fixed | Constraint, transaction, mapping. |
| Payment adapter contract | Không cần DB thật | HTTP mock server hoặc sandbox | Fixed | Request/response, signature và error mapping. |
| End-to-end booking | DB/broker test thật khi thuộc phạm vi | Sandbox | System/controlled clock | Hành trình tích hợp quan trọng. |

### 20.3. Điều gì chưa được chứng minh?

Unit test với Fake repository không chứng minh hai transaction cạnh tranh được database xử lý đúng. Interaction test với Mock payment không chứng minh provider chấp nhận request. Adapter test với mock server không chứng minh endpoint sandbox đang cấu hình đúng. Startup test không chứng minh toàn bộ workflow end-to-end.

Ghi rõ những khoảng trống này trong test strategy để nhóm biết bằng chứng còn thiếu.

## 21. Bài tập thực hành

### Tình huống

Một class CheckoutService hiện:
- Tự tạo SQL client.
- Đọc Date.now() trực tiếp.
- Gọi HTTP payment SDK trực tiếp.
- Sinh UUID trong method.
- Gửi email bằng global notification singleton.

Test hiện tại phải chạy database và mock module HTTP ở cấp toàn cục. Test chạy song song đôi khi dùng nhầm notification state.

**Yêu cầu:**
1. Liệt kê các dependency và phân loại dependency ẩn/tường minh.
2. Đề xuất seam cho database, clock, payment, ID và notification.
3. Chọn constructor injection, function seam hay factory cho từng dependency.
4. Viết phác thảo interface/port cho CheckoutService.
5. Chọn phần nên dùng Mock, Stub, Fake và dependency thật.
6. Đề xuất contract/integration test còn thiếu.
7. Nêu cách kiểm tra composition root và tránh global state.

### Gợi ý lời giải

- Database: tách CheckoutRepository port; dùng Fake cho unit, database thật cho integration.
- Clock: truyền Clock hoặc now function; dùng FixedClock trong unit.
- Payment: tách PaymentGateway; Mock để kiểm tra command, adapter contract/sandbox để kiểm tra HTTP.
- ID: truyền IdGenerator; fixed generator trong test.
- Notification: tách NotificationSender; Spy/Mock để kiểm tra gửi đúng lúc, test sink cho integration.
- Composition root: startup test xác minh implementation và config được đăng ký đúng.
- Parallel safety: instance dependency theo scope, không dùng mutable singleton test-wide.

Không cần tạo interface cho mọi hàm thuần. Chỉ tạo seam tại dependency có side effect, nguồn biến động hoặc ranh giới cần thay thế/quan sát.

## 22. Quy trình đánh giá khả năng kiểm thử

1. Liệt kê các dependency mà thành phần đang dùng, kể cả thời gian, random, file, config và global state.
2. Xác định test question và rủi ro cần kiểm tra.
3. Đánh dấu dependency nào cần điều khiển, quan sát hoặc chạy thật.
4. Chọn seam nhỏ nhất đáp ứng nhu cầu.
5. Tạo enabling point rõ ràng: constructor, function parameter, factory hoặc composition root.
6. Giữ implementation production thật trong các test cần kiểm tra nó.
7. Dùng mock/stub/fake phù hợp cho boundary ngoài phạm vi.
8. Viết contract test cho adapter có semantics quan trọng.
9. Bổ sung integration/smoke test cho wiring, config và hạ tầng.
10. Ghi lại boundary được thay thế và những rủi ro chưa có bằng chứng.

### 22.1. Câu hỏi review thiết kế

- Thành phần có tự khởi tạo dependency không thể kiểm soát?
- Có thể thay clock, random hoặc ID source để test biên không?
- Có thể kiểm tra domain logic mà không cần network/database?
- Mock đang xác minh behavior hay chi tiết implementation?
- Adapter thật đã có contract/integration test chưa?
- Composition root có được kiểm tra với cấu hình gần thực tế không?
- Có global mutable state hoặc singleton gây ảnh hưởng test song song?
- Khi thay dependency, expected result có còn độc lập không?

## 23. Checklist seam và giới hạn mock

**Nhận diện dependency**
- [ ] Đã liệt kê dependency tường minh và dependency ẩn?
- [ ] Đã xác định side effect và nguồn biến động?
- [ ] Đã xác định boundary nào cần được kiểm tra thật?

**Thiết kế seam**
- [ ] Có thể thay dependency mà không sửa logic đang kiểm tra?
- [ ] Enabling point rõ và tập trung?
- [ ] Interface/port diễn đạt nhu cầu ứng dụng thay vì API vendor?
- [ ] Không tạo abstraction không cần thiết?
- [ ] Global state và singleton được kiểm soát?

**Sử dụng mock/test double**
- [ ] Mock chỉ dùng khi interaction là điều cần chứng minh?
- [ ] Stub/Fake được chọn khi cần response/state phù hợp hơn?
- [ ] Test không mock chính logic đang kiểm tra?
- [ ] Mock response phản ánh contract và trạng thái có thể xảy ra?
- [ ] Assertion không gắn chặt chi tiết nội bộ không thuộc contract?

**Bằng chứng tích hợp**
- [ ] Adapter thật có contract test?
- [ ] Database, queue, HTTP hoặc file semantics quan trọng có integration test?
- [ ] Composition root/config có startup hoặc smoke test?
- [ ] Sandbox/provider được kiểm tra ở phạm vi phù hợp?
- [ ] Giới hạn của mock-only testing được ghi rõ?

## 24. Ghi nhớ

**Dependency seam là ranh giới cho phép thay hoặc điều khiển một dependency mà không phải sửa logic đang kiểm tra.** Seam có thể là constructor, function parameter, factory, port/adapter, module, configuration hoặc network boundary. Nó giúp test kiểm soát thời gian, random, dữ liệu, I/O và dịch vụ ngoài.

Mock hữu ích để kiểm tra tương tác tại boundary, nhưng mock-only testing không chứng minh adapter, database, transaction, queue, provider, configuration hoặc wiring thật hoạt động đúng. Dùng Fake khi cần stateful behavior, Stub khi cần response định trước, Mock/Spy khi cần xác minh interaction và dependency thật khi mục tiêu yêu cầu bằng chứng tích hợp.

Hãy giữ logic đang kiểm tra là implementation thật, tạo seam nhỏ và rõ, rồi phân tầng bằng chứng: unit, contract, integration, smoke và end-to-end. Trước khi kết luận một test suite đủ tin cậy, hãy hỏi: **“Những dependency nào đã bị thay, những adapter nào đã được chạy thật, và rủi ro nào vẫn chưa có bằng chứng?”**
