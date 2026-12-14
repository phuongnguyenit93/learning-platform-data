# Phản hồi từ phép kiểm thử khó viết đến việc xem lại thiết kế

> **Mục tiêu học tập:** Sau bài này, người học có thể (1) giải thích testability là khả năng tạo, điều khiển và quan sát bằng chứng về hành vi của phần mềm; (2) nhận diện dấu hiệu một test khó viết có thể bắt nguồn từ thiết kế, requirement, dữ liệu hoặc môi trường; (3) phân tích khó khăn theo các chiều controllability, observability, isolation, determinism và diagnosability; (4) chuyển một triệu chứng trong test thành câu hỏi review thiết kế có thể kiểm chứng; (5) áp dụng dependency injection, seam, pure function, adapter và state transition rõ ràng khi chúng giải quyết vấn đề thực; (6) cải thiện khả năng quan sát bằng log, metric, trace, correlation ID và lỗi có cấu trúc; (7) tránh biến test thành lý do để phơi bày chi tiết nội bộ hoặc tạo abstraction thừa; và (8) lập kế hoạch cải thiện testability theo rủi ro, chi phí và bằng chứng thu được.

Bài thuộc chương **Khả năng kiểm thử** của mô-đun **VALIDATION_TESTING_FUNDAMENTALS**. Mô-đun xây dựng nền tảng kiểm thử phần mềm từ phân biệt *error – defect – failure*, *verification – validation*, cấp độ và loại kiểm thử đến thiết kế test case, chuẩn bị dữ liệu/môi trường, lựa chọn kiểm thử thủ công hoặc tự động, ghi nhận lỗi và đánh giá mức bao phủ theo rủi ro. Bài này tập trung vào một nguồn phản hồi quan trọng trong công việc kiểm thử: **khi một phép test liên tục khó thiết kế, khó thiết lập hoặc khó chẩn đoán, hãy xem đó là dữ liệu để đánh giá lại thiết kế và ranh giới của hệ thống**.

## 1. Testability là gì?

**Testability (khả năng kiểm thử)** là mức độ dễ dàng mà một hệ thống hoặc thành phần có thể được kiểm tra để xác định nó có đáp ứng yêu cầu hay không. Một hệ thống có testability tốt cho phép nhóm:
- đưa hệ thống vào trạng thái cần kiểm;
- cung cấp input và dependency có kiểm soát;
- kích hoạt hành vi;
- quan sát output và side effect;
- xác định kết quả đúng/sai;
- tái hiện failure;
- cô lập nguyên nhân khi test không đạt.

Testability không chỉ là việc có thể gọi một hàm trong unit test. Nó liên quan đến thiết kế phần mềm, kiến trúc, giao diện, dữ liệu, môi trường, telemetry và cách nhóm hiểu requirement.

Một chức năng có thể chạy đúng trong production nhưng khó kiểm chứng nếu:
- chỉ khởi động được khi kết nối hàng chục dịch vụ;
- phụ thuộc trực tiếp vào thời gian hệ thống;
- tạo side effect không thể quan sát;
- trạng thái bị giữ trong singleton hoặc biến toàn cục;
- lỗi bị bắt rồi bỏ qua;
- không có cách tái tạo dữ liệu;
- không thể phân biệt request của test này với request khác.

Ngược lại, một component có boundary rõ, dependency được truyền vào, state transition minh bạch và kết quả quan sát được thường dễ kiểm tra hơn.

### 1.1. Testability không đồng nghĩa với số lượng test

Một dự án có hàng nghìn test vẫn có thể khó kiểm thử nếu:
- test phụ thuộc nhau;
- test chỉ xác minh implementation detail;
- assertion yếu;
- dữ liệu và môi trường không ổn định;
- failure không thể chẩn đoán;
- các luồng quan trọng không có oracle độc lập.

Testability tốt giúp tạo ra bằng chứng đáng tin cậy với chi phí hợp lý. Số lượng test chỉ là một chỉ số về quy mô, không phải bằng chứng tự thân về khả năng kiểm thử.

### 1.2. Testability là thuộc tính của cả hệ thống làm việc

Khi một test không chạy được, nguyên nhân có thể nằm ở nhiều nơi:

| Vùng | Ví dụ trở ngại | Câu hỏi đầu tiên |
|---|---|---|
| Requirement | Expected result mơ hồ | Quy tắc nào xác định kết quả đúng? |
| Thiết kế phần mềm | Logic và I/O trộn lẫn | Có thể kiểm logic mà không gọi hệ thống ngoài không? |
| API/interface | Không thể đưa trạng thái vào | Có cách tạo tiền điều kiện hợp lệ không? |
| Dữ liệu | Không tái tạo được fixture | Dữ liệu nào thuộc quyền sở hữu của test? |
| Môi trường | Dependency không ổn định | Có thể cô lập hoặc thay thế dependency không? |
| Quan sát | Không biết hệ thống đã làm gì | Có output, event, log hoặc trace đủ rõ không? |
| Test harness | Setup/cleanup không đáng tin | Test có chạy độc lập và lặp lại được không? |

Không nên vội kết luận mọi khó khăn đều là lỗi kiến trúc. Cần xác định đúng lớp nguyên nhân trước khi thay đổi thiết kế.

## 2. Năm chiều quan trọng của khả năng kiểm thử

Có thể dùng năm chiều sau như một khung review. Chúng liên quan nhau nhưng giúp phân tích vấn đề cụ thể.

### 2.1. Controllability – khả năng điều khiển

Tester có thể đặt input, trạng thái và dependency vào điều kiện cần thiết hay không?

Dấu hiệu controllability thấp:
- không thể tạo account ở trạng thái locked;
- không thể mô phỏng payment timeout;
- phải chờ đến một ngày cụ thể mới kiểm được expiry;
- không thể đặt random seed;
- trạng thái chỉ thay đổi qua một workflow dài;
- dependency bị tạo trực tiếp bên trong component.

Cải thiện có thể gồm:
- truyền dependency qua constructor hoặc function parameter;
- dùng factory hoặc fixture có kiểm soát;
- cung cấp API quản trị/test data trong môi trường test;
- trừu tượng hóa clock và random source;
- tạo state transition qua command hoặc fixture hợp lệ.

### 2.2. Observability – khả năng quan sát

Tester có thể xác định component đã nhận input gì, thực hiện hành vi nào và tạo kết quả gì hay không?

Dấu hiệu observability thấp:
- API chỉ trả một thông báo lỗi chung;
- event không có correlation ID;
- background job không công bố trạng thái;
- không biết request bị từ chối ở validation hay authorization;
- không có cách đọc trạng thái cuối;
- log thiếu context hoặc không liên kết được giữa service.

Cải thiện có thể gồm:
- output và error code có cấu trúc;
- event/state query rõ;
- log có correlation ID;
- metric và trace phù hợp;
- diagnostic endpoint chỉ đọc trong môi trường được kiểm soát;
- báo cáo failure có actual, expected và resource ID.

### 2.3. Isolation – khả năng cô lập

Có thể kiểm tra một hành vi mà không bị trạng thái của test khác hoặc dependency ngoài làm nhiễu hay không?

Dấu hiệu isolation thấp:
- test dùng chung tài khoản hoặc database record;
- một test phải chạy sau test khác;
- global configuration bị thay đổi;
- side effect gửi email thật;
- cache và queue không có namespace;
- cleanup có thể xóa dữ liệu của worker khác.

Cải thiện:
- dữ liệu riêng theo test/run;
- dependency injection và test double ở boundary phù hợp;
- transaction hoặc container riêng khi phù hợp;
- cleanup theo owner;
- tránh global mutable state;
- giữ concurrency trong test riêng khi đó là hành vi cần kiểm.

### 2.4. Determinism – khả năng cho kết quả xác định

Cùng một input và điều kiện tương đương có tạo ra kết quả nhất quán không?

Dấu hiệu determinism thấp:
- phụ thuộc wall clock;
- random không kiểm soát;
- thứ tự message không được bảo đảm;
- test dựa vào timing;
- nhiều worker tranh chấp resource;
- dữ liệu bên ngoài thay đổi theo thời gian.

Cải thiện:
- fake clock cho logic thời gian;
- random seed có thể ghi lại;
- chờ theo condition với deadline;
- xác định contract về ordering;
- namespace và dữ liệu riêng;
- mô phỏng lỗi có chủ đích.

### 2.5. Diagnosability – khả năng chẩn đoán

Khi test fail, nhóm có thể xác định nguyên nhân và tái hiện failure nhanh không?

Dấu hiệu diagnosability thấp:
- chỉ thấy test timeout;
- không có request/trace ID;
- exception bị nuốt;
- log không ghi trạng thái trước và sau;
- test không lưu seed hoặc dữ liệu;
- failure biến mất khi chạy lại nhưng không giữ artifact.

Cải thiện:
- lỗi có loại, mã và context;
- log/trace liên kết qua các service;
- lưu test input và seed không chứa secret;
- ghi thời gian, worker và resource ID;
- giữ screenshot, response và trace khi failure;
- phân loại product, test, data và environment failure.

## 3. Khi test khó viết, hãy xem triệu chứng như tín hiệu

Khó khăn khi viết test có thể chỉ ra một ranh giới thiết kế chưa rõ. Ví dụ, nếu muốn kiểm quy tắc tính phí nhưng phải khởi động browser, database, payment provider và email service, logic nghiệp vụ có thể đang phụ thuộc quá chặt vào I/O.

Tuy nhiên, một test khó viết chưa đủ để kết luận thiết kế sai. Có thể requirement chưa được quyết định, expected result chưa có nguồn độc lập, test framework thiếu công cụ hoặc môi trường chưa được chuẩn bị.

### 3.1. Bảng chuyển triệu chứng thành câu hỏi review

| Triệu chứng khi viết/chạy test | Nguyên nhân có thể | Câu hỏi review thiết kế |
|---|---|---|
| Phải gọi dịch vụ thật để kiểm một rule đơn giản | Logic gắn với I/O | Có thể tách domain logic khỏi adapter không? |
| Không thể đặt thời gian kiểm thử | Clock bị hard-code | Có thể truyền clock vào boundary cần thời gian không? |
| Test phải tạo nhiều record không liên quan | Coupling hoặc fixture quá rộng | Component có nhận quá nhiều trách nhiệm không? |
| Phải mock hàng chục method | Object có quá nhiều collaborator hoặc API quá chi tiết | Boundary có rõ và dependency có đúng mức không? |
| Không thể biết vì sao request bị từ chối | Error handling thiếu cấu trúc | Có thể phân biệt validation, authorization và conflict không? |
| Test fail tùy thứ tự | Shared mutable state | Ai sở hữu state và ai có quyền cleanup? |
| Không thể tái hiện lỗi ngẫu nhiên | Random/timing không quan sát được | Có seed, clock và trace để tái tạo không? |
| Test end-to-end quá chậm | Kiểm mọi rule ở tầng cao | Rule nào có thể kiểm ở unit/API layer? |
| Không thể kiểm một failure mode | Không có seam hoặc fault injection | Có thể mô phỏng failure tại boundary an toàn không? |
| Test cần gọi private method | Public behavior chưa thể quan sát hoặc logic bị đóng gói sai | Có thể kiểm qua behavior hoặc tách domain function không? |

Bảng này tạo giả thuyết để điều tra, không phải danh sách lệnh refactor tự động.

### 3.2. Ghi lại ma sát kiểm thử

Khi gặp trở ngại, ghi lại:
- test objective;
- hành vi cần kiểm;
- setup cần thiết;
- dependency phải khởi động;
- thao tác không thể điều khiển;
- output không thể quan sát;
- thời gian setup và chạy;
- failure không thể tái hiện;
- phần nào phải mock;
- nguyên nhân được xác nhận sau điều tra.

Một ghi nhận cụ thể như “để kiểm chính sách phí, test phải gọi payment sandbox vì service tạo client trực tiếp” hữu ích hơn nhận xét chung “code khó test”.

### 3.3. Phân biệt nguyên nhân trước khi sửa

Hãy phân loại:
1. **Requirement gap:** chưa có rule hoặc expected result.
2. **Oracle gap:** không có nguồn độc lập để xác định expected.
3. **Design gap:** trách nhiệm, boundary hoặc dependency không rõ.
4. **Environment gap:** thiếu môi trường, quyền hoặc dữ liệu.
5. **Harness gap:** framework, fixture hoặc cleanup có vấn đề.
6. **Observation gap:** thiếu output, event, log hoặc trace.

Chỉ thay đổi kiến trúc khi có bằng chứng vấn đề thuộc thiết kế. Nếu nguyên nhân là requirement, hãy làm rõ rule; nếu là môi trường, cải thiện setup; nếu là harness, sửa test infrastructure.

## 4. Thiết kế dependency có thể thay thế tại boundary

Một cách cải thiện testability là đặt dependency bên ngoài sau một interface hoặc boundary có trách nhiệm rõ. Component nghiệp vụ nhận dependency qua constructor hoặc function parameter thay vì tự tạo nó ở giữa logic.

### 4.1. Thiết kế khó kiểm thử

~~~ts
class CheckoutService {
  async checkout(order: Order) {
    const client = new PaymentHttpClient(process.env.PAYMENT_URL!);
    const response = await client.charge(order.total);

    await database.orders.update(order.id, {
      status: response.approved ? "paid" : "payment_failed"
    });

    return response;
  }
}
~~~

Vấn đề:
- service tự tạo HTTP client;
- đọc environment trực tiếp;
- truy cập database global;
- khó thay provider response;
- khó kiểm logic khi provider không sẵn sàng;
- trách nhiệm điều phối, giao tiếp và persistence bị trộn lẫn.

### 4.2. Đưa dependency vào qua constructor

~~~ts
interface PaymentGateway {
  charge(amount: Money): Promise<PaymentResult>;
}

interface OrderRepository {
  updateStatus(id: string, status: OrderStatus): Promise<void>;
}

class CheckoutService {
  constructor(
    private readonly gateway: PaymentGateway,
    private readonly orders: OrderRepository
  ) {}

  async checkout(order: Order) {
    const payment = await this.gateway.charge(order.total);

    const status = payment.approved
      ? "paid"
      : "payment_failed";

    await this.orders.updateStatus(order.id, status);

    return { payment, status };
  }
}
~~~

Service không cần biết HTTP client hoặc database engine cụ thể. Test có thể truyền stub gateway và fake repository để kiểm quy tắc điều phối.

Ở integration test, nhóm truyền adapter thật và repository thật. Cùng một component được kiểm ở các tầng khác nhau.

### 4.3. Interface phải đại diện cho contract có ý nghĩa

Không nên tạo interface chỉ để mọi class có thể bị mock. Interface hữu ích khi nó biểu diễn một boundary có semantics rõ:
- PaymentGateway;
- BookingRepository;
- Clock;
- MessagePublisher;
- IdentityProvider.

Một interface quá rộng với hàng chục method có thể chỉ chuyển coupling sang một abstraction khác. Hãy thiết kế theo vai trò mà consumer thực sự cần.

### 4.4. Dependency injection không bắt buộc phải có framework

Dependency injection có thể đơn giản là truyền object vào constructor hoặc function. Không cần đưa một container phức tạp vào dự án nhỏ nếu cách khởi tạo tường minh đã đủ.

Mục tiêu là làm dependency rõ, có thể thay thế và có vòng đời xác định.

## 5. Tách logic thuần khỏi side effect

**Pure function** là hàm mà kết quả phụ thuộc vào input, không thay đổi state bên ngoài và không tạo side effect quan sát được ngoài giá trị trả về.

Logic thuần thường dễ kiểm:
- tính phí;
- kiểm điều kiện đủ tuổi;
- xác định trạng thái;
- phân bổ discount;
- đánh giá quyền theo claims đã chuẩn hóa;
- chuyển đổi dữ liệu.

### 5.1. Logic và I/O bị trộn

~~~ts
async function calculateShipping(order: Order) {
  const config = await fetchShippingConfig();
  const now = new Date();
  const zone = process.env.DEFAULT_ZONE;

  if (order.total > config.freeShippingThreshold) {
    await sendAuditEvent(order.id);
    return 0;
  }

  return order.weight * config.rate;
}
~~~

Hàm này:
- lấy config từ mạng;
- đọc clock;
- đọc environment;
- phát event;
- tính toán.

Để kiểm phép tính, test phải xử lý nhiều dependency không liên quan.

### 5.2. Tách policy thành hàm thuần

~~~ts
type ShippingPolicy = {
  freeShippingThreshold: Money;
  ratePerKg: Decimal;
};

function calculateShipping(
  order: Order,
  policy: ShippingPolicy
): Money {
  if (order.total.gte(policy.freeShippingThreshold)) {
    return Money.zero(order.currency);
  }

  return Money.fromDecimal(
    order.weightKg.multiply(policy.ratePerKg),
    order.currency
  );
}
~~~

Phần điều phối bên ngoài có thể:
1. đọc policy;
2. gọi hàm thuần;
3. lưu kết quả;
4. phát event nếu cần.

Test của hàm thuần không cần database, network hoặc clock. Test integration riêng kiểm các side effect và thứ tự phù hợp.

### 5.3. Không ép mọi logic thành pure function

Không phải mọi hành vi đều có thể hoặc cần thuần:
- cập nhật database;
- gửi message;
- cấp ID;
- xử lý concurrency;
- đọc trạng thái provider.

Hãy tách phần quyết định khỏi phần thực thi khi điều đó làm boundary rõ hơn. Không tạo nhiều lớp nhỏ chỉ để đạt một hình thức kiến trúc.

## 6. Làm rõ state transition và invariant

State machine hoặc mô hình trạng thái tường minh giúp test dễ thiết kế hơn vì:
- các trạng thái hợp lệ được liệt kê;
- transition có điều kiện rõ;
- trạng thái cuối có thể quan sát;
- transition bất hợp lệ có thể kiểm;
- test data có thể tạo từ trạng thái xác định.

### 6.1. Ví dụ trạng thái booking

~~~mermaid
stateDiagram-v2
  [*] --> Draft
  Draft --> Confirmed: payment approved
  Draft --> Cancelled: user cancels
  Confirmed --> Cancelled: cancellation allowed
  Confirmed --> Completed: appointment finished
  Draft --> PaymentPending: provider timeout
  PaymentPending --> Confirmed: reconciliation approved
  PaymentPending --> Cancelled: payment rejected
~~~

Đây là sơ đồ minh họa. Quy tắc thực tế cần được xác nhận từ requirement.

### 6.2. Viết test theo transition

Ví dụ:
- Draft + payment approved → Confirmed.
- Draft + user cancel → Cancelled.
- Confirmed + completion event → Completed.
- Completed + cancel request → reject hoặc xử lý theo policy.

Mỗi test cần:
- state ban đầu;
- command/event;
- điều kiện;
- expected state;
- side effect;
- invariant phải giữ.

### 6.3. Invariant làm oracle rõ hơn

Ví dụ invariant:
- booking không được có hai trạng thái cuối đồng thời;
- một slot không được có hai booking confirmed;
- một payment ID chỉ được gắn với một order theo contract;
- số dư không được âm;
- một idempotency key không tạo hai giao dịch.

Invariant giúp test kiểm tính đúng đắn mà không cần phụ thuộc vào một chuỗi method call nội bộ.

## 7. Thiết kế khả năng điều khiển thời gian, random và ID

Clock, random và ID generator là nguồn nondeterminism phổ biến. Khi chúng bị hard-code, test thường phải chờ hoặc phụ thuộc vào kết quả khó đoán.

### 7.1. Truyền clock

~~~ts
interface Clock {
  now(): Instant;
}

class SystemClock implements Clock {
  now(): Instant {
    return Instant.fromDate(new Date());
  }
}

class FakeClock implements Clock {
  constructor(private current: Instant) {}

  now(): Instant {
    return this.current;
  }

  advance(duration: Duration): void {
    this.current = this.current.plus(duration);
  }
}
~~~

Production dùng SystemClock. Test dùng FakeClock để kiểm:
- trước/tại/sau expiry;
- retry schedule;
- lịch nhắc;
- ngày chuyển trạng thái;
- grace period.

Không cần fake clock cho mọi hàm. Chỉ đưa nó vào nơi thời gian là dependency có ý nghĩa.

### 7.2. Kiểm soát random

Nếu thuật toán dùng random:
- truyền random source;
- cho phép seed trong test;
- ghi seed khi failure;
- kiểm property hoặc phân phối thay vì một output cố định nếu thuật toán không deterministic.

Không nên làm production random yếu đi chỉ để test dễ. Test seam phải không làm giảm bảo mật hoặc tính ngẫu nhiên cần thiết.

### 7.3. ID generator

Có thể truyền ID generator khi ID ảnh hưởng expected hoặc cần tái hiện:
- test dùng deterministic ID;
- production dùng UUID/sequence phù hợp;
- không để ID giả được chấp nhận qua public endpoint;
- test integration vẫn kiểm constraint và uniqueness thật.

## 8. Cải thiện observability và khả năng chẩn đoán

Một hệ thống có thể chạy đúng nhưng khó kiểm chứng nếu không có cách quan sát phù hợp. Observability cần được thiết kế theo hành vi quan trọng và ranh giới vận hành.

### 8.1. Output có cấu trúc

API nên phân biệt lỗi theo contract, ví dụ:
- VALIDATION_ERROR;
- AUTHORIZATION_DENIED;
- RESOURCE_NOT_FOUND;
- STATE_CONFLICT;
- DEPENDENCY_TIMEOUT.

Không nhất thiết phơi bày stack trace hoặc thông tin nhạy cảm. Client/test cần mã lỗi ổn định và thông tin đủ để xác định loại kết quả.

### 8.2. Correlation ID và trace

Trong luồng nhiều service, một correlation ID giúp liên kết:
- request đầu vào;
- event được publish;
- consumer xử lý;
- database update;
- notification;
- lỗi hoặc retry.

Test có thể dùng ID riêng và tìm toàn bộ trace theo ID đó. Điều này giảm thời gian phân loại lỗi khi event bất đồng bộ.

### 8.3. Metric và trạng thái có ý nghĩa

Các metric có thể giúp xác minh:
- số job pending/completed/failed;
- retry count;
- queue lag;
- số booking conflict;
- số payment reconciliation;
- thời gian xử lý.

Metric không thay thế assertion chức năng. Nó bổ sung bằng chứng về trạng thái và hoạt động của hệ thống.

### 8.4. Diagnostic interface phải an toàn

Có thể cung cấp endpoint hoặc query chỉ đọc cho môi trường test/operations để xem:
- trạng thái job;
- resource ID;
- event correlation;
- health dependency;
- version/config đang chạy.

Không tạo backdoor cho phép tùy ý đổi state trong production. Mọi diagnostic surface cần xác thực, phân quyền, audit và giới hạn dữ liệu.

## 9. Thiết kế lỗi có thể quan sát và tái hiện

Một lỗi có cấu trúc giúp test xác minh đúng loại failure và người vận hành hiểu nguyên nhân.

Thay vì:
~~~ts
throw new Error("Something went wrong");
~~~

Có thể dùng domain error:
~~~ts
class BookingConflictError extends Error {
  readonly code = "BOOKING_SLOT_UNAVAILABLE";

  constructor(
    readonly slotId: string,
    readonly bookingId?: string
  ) {
    super("The selected slot is unavailable");
  }
}
~~~

Test có thể kiểm:
- mã lỗi;
- HTTP mapping;
- không tạo booking mới;
- không phát event confirmed;
- log chứa correlation ID;
- không lộ thông tin nhạy cảm.

Không đưa dữ liệu bí mật, token hoặc thông tin cá nhân vào exception/log. Observability phải đi cùng data minimization và access control.

## 10. Khi nào cần seam, adapter hoặc test hook?

**Seam** là ranh giới tại đó có thể thay đổi hành vi hoặc dependency mà không phải sửa phần còn lại của hệ thống. Adapter chuyển đổi giữa contract nội bộ và công nghệ bên ngoài.

Các seam thường hữu ích:
- network client;
- filesystem;
- database repository;
- clock;
- random source;
- message publisher;
- identity/payment provider;
- external command runner.

### 10.1. Adapter bảo vệ domain khỏi công nghệ cụ thể

Ví dụ domain chỉ cần thao tác:
- charge;
- refund;
- get transaction status.

Payment adapter chịu trách nhiệm:
- HTTP method/path;
- credential;
- serialization;
- provider response;
- retry policy;
- mapping lỗi.

Domain test có thể dùng fake interface. Adapter test dùng HTTP stub server. Sandbox integration test kiểm provider.

### 10.2. Test hook có giới hạn

Một test hook có thể giúp:
- seed dữ liệu;
- advance fake clock;
- kích hoạt worker;
- đọc trạng thái job;
- inject lỗi dependency.

Chỉ dùng trong test environment hoặc được bảo vệ bằng cơ chế vận hành phù hợp. Không để một endpoint chỉ dành cho test trở thành quyền bỏ qua business rule trong production.

### 10.3. Không thêm seam cho mọi dòng code

Một abstraction chỉ có giá trị nếu nó giải quyết coupling, điều khiển hoặc quan sát thực tế. Nếu một hàm thuần chỉ cần gọi trực tiếp, thêm interface và factory có thể làm code phức tạp hơn mà không tăng testability.

## 11. Phân biệt thiết kế khó test với test đang kiểm sai tầng

Có trường hợp test khó vì đang kiểm hành vi ở tầng quá cao.

Ví dụ muốn kiểm 30 biến thể tính phí nhưng mỗi ca đều chạy browser, đăng nhập, tạo giỏ hàng và gọi payment sandbox. Nếu mục tiêu chỉ là phép tính phí, test có thể nên đặt ở unit hoặc API/component layer.

### 11.1. Chọn tầng phù hợp

| Mục tiêu | Tầng thường phù hợp | Bằng chứng |
|---|---|---|
| Công thức tính phí | Unit/domain | Output với input xác định |
| Mapping request/response | Adapter/contract | Schema, header, error mapping |
| Transaction và constraint | Repository integration | Database state và invariant |
| Quyền qua API | API/security | Status, data visibility, side effect |
| Hành trình đặt lịch | System/UI | Workflow end-to-end |
| Khả năng khám phá và usability | Exploratory/manual | Quan sát và phản hồi người dùng |

Không dùng unit test để kết luận toàn bộ tích hợp. Cũng không dùng end-to-end test cho mọi biến thể logic nếu chi phí và độ mong manh quá cao.

### 11.2. Test có thể khó vì oracle chưa rõ

Nếu hai người đọc requirement và đưa ra expected khác nhau, vấn đề có thể là specification chứ không phải kiến trúc. Cần:
- làm rõ rule;
- tạo decision table;
- xác định boundary;
- xác nhận expected độc lập;
- ghi acceptance criteria.

Thay đổi code để test dễ viết trong khi expected chưa rõ có thể làm sai thiết kế.

## 12. Quy trình biến khó khăn kiểm thử thành cải thiện thiết kế

Một quy trình review có thể thực hiện theo các bước:

1. **Nêu mục tiêu test:** hành vi và rủi ro cần kiểm.
2. **Ghi ma sát:** setup, dependency, state, output, thời gian, failure.
3. **Phân loại nguyên nhân:** requirement, oracle, design, data, environment hay harness.
4. **Tạo giả thuyết thiết kế:** ví dụ logic bị gắn với network hoặc clock.
5. **Đề xuất thay đổi nhỏ nhất:** tách function, inject dependency, thêm state query hoặc correlation ID.
6. **Kiểm tra tác động:** behavior, security, performance, complexity và backward compatibility.
7. **Viết test ở tầng phù hợp:** unit, component, contract hoặc integration.
8. **Xác minh dependency thật:** giữ test cần thiết để bảo vệ integration.
9. **Đo trước/sau:** setup time, run time, triage time, flake rate và số dependency.
10. **Review lại:** thay đổi có thực sự tăng bằng chứng và giảm ma sát không?

### 12.1. Định dạng ghi nhận testability issue

~~~text
Test objective:
Verify booking expiry at the exact boundary.

Observed friction:
The service reads the system clock directly.
The test must wait until the actual expiry time.

Evidence:
The test is timing-dependent and cannot reliably reproduce
the before / at / after boundary.

Likely cause:
Time is an implicit dependency inside the domain service.

Proposed design review:
Introduce a Clock dependency at the service boundary.

Expected benefit:
Use a fake clock in unit tests and keep a smaller integration
test for runtime clock configuration.

Risks to review:
Ensure production still uses the approved system clock.
Do not expose a public endpoint that changes production time.
~~~

Ghi nhận này đủ cụ thể để nhóm thảo luận mà không mặc định phải chấp nhận một phương án implementation duy nhất.

## 13. Ví dụ xuyên suốt: một service đặt lịch khó kiểm thử

### 13.1. Thiết kế ban đầu

BookingService:
- tự đọc clock;
- tự tạo database client;
- gọi payment provider;
- phát event trực tiếp;
- cập nhật trạng thái;
- bắt mọi exception và trả false.

Một test muốn kiểm slot hết hạn phải:
1. tạo database;
2. tạo user và booking;
3. chờ đến giờ expiry;
4. gọi payment sandbox;
5. đọc queue;
6. kiểm database;
7. suy đoán vì sao kết quả false.

Các vấn đề:
- controllability thấp vì không đặt được clock;
- isolation thấp vì có nhiều dependency thật;
- observability thấp vì exception bị chuyển thành false;
- diagnosability thấp vì không biết bước nào fail;
- determinism thấp vì thời gian và provider không ổn định.

### 13.2. Review và chia boundary

Có thể tách:
- BookingPolicy: logic xác định booking có còn hiệu lực;
- BookingService: điều phối command và state transition;
- BookingRepository: persistence;
- PaymentGateway: tích hợp thanh toán;
- EventPublisher: phát event;
- Clock: nguồn thời gian.

Không nhất thiết phải tạo một interface cho từng class nhỏ. Chỉ tạo boundary nơi dependency hoặc side effect thực sự cần kiểm soát.

### 13.3. Bộ test sau khi thiết kế lại

| Test | Dependency | Mục tiêu |
|---|---|---|
| BookingPolicy unit | Không có I/O | Trước/tại/sau expiry |
| BookingService unit | Fake repository, stub gateway, fake clock, spy publisher | State transition và side effect |
| Repository integration | Database thật trong container | Transaction, constraint và mapping |
| Payment adapter integration | HTTP client thật, stub server | Request, response và timeout |
| Event integration | Broker thật | Serialization, ack và retry |
| System test | Application và dependency cần thiết | Hành trình đặt lịch |

Test suite nhỏ hơn ở tầng cao nhưng có bằng chứng rõ ở mỗi boundary. Việc tách tầng không làm mất integration test; nó đặt mỗi bằng chứng vào nơi phù hợp.

### 13.4. Cách đánh giá cải thiện

So sánh trước và sau:
- thời gian setup;
- số dependency phải khởi động;
- khả năng chạy test riêng;
- khả năng tạo expiry boundary;
- khả năng xác định lỗi;
- thời gian triage;
- flaky rate;
- độ phức tạp của production code;
- số test ở mỗi tầng.

Nếu test dễ hơn nhưng production code có nhiều abstraction không cần thiết, cần xem lại trade-off. Mục tiêu là cải thiện khả năng kiểm chứng mà vẫn giữ thiết kế dễ hiểu.

## 14. Rủi ro khi cải thiện testability sai cách

### 14.1. Phơi bày implementation detail

Không nên thêm public method chỉ để test đọc biến private hoặc gọi một bước nội bộ. Điều đó có thể khóa thiết kế vào cấu trúc hiện tại và làm API sản phẩm rộng hơn không cần thiết.

Ưu tiên kiểm behavior qua contract công khai hoặc tách logic thuần có ý nghĩa domain.

### 14.2. Tạo quá nhiều abstraction

Nếu mỗi dependency đều có ba lớp interface, factory và wrapper dù không có nhu cầu thay thế, code khó hiểu hơn. Chỉ tạo seam tại ranh giới có side effect, thay đổi độc lập hoặc cần điều khiển.

### 14.3. Mock che mất lỗi tích hợp

Nếu mọi test đều dùng fake repository, có thể bỏ sót unique constraint hoặc transaction bug. Giữ integration test với công nghệ thật ở nơi semantics đó là rủi ro.

### 14.4. Test hook trở thành backdoor

Một endpoint có thể seed account admin hoặc bỏ qua payment là rủi ro nếu bị triển khai nhầm hoặc không bảo vệ. Hãy tách test environment, kiểm tra cấu hình build/deploy, phân quyền và audit.

### 14.5. Observability làm lộ dữ liệu

Log và trace có thể chứa token, email, số điện thoại hoặc dữ liệu thanh toán. Thiết kế observability cần:
- masking/redaction;
- access control;
- retention;
- không ghi secret;
- chỉ giữ field cần chẩn đoán.

### 14.6. Tối ưu testability gây giảm performance hoặc security

Ví dụ:
- thêm endpoint đọc toàn bộ database;
- tắt authentication trong test rồi vô tình dùng cùng cấu hình production;
- mở port debug;
- cho phép clock override toàn cục;
- disable rate limit mà không phân biệt môi trường.

Mọi seam hoặc diagnostic surface cần đánh giá theo threat model và deployment boundary.

## 15. Bài thực hành: review testability của một dịch vụ tính phí

### Bối cảnh

Một FeeService:
- đọc giá từ database;
- lấy thời gian hiện tại;
- gọi DiscountProvider;
- tính thuế;
- cập nhật order;
- phát event;
- trả một boolean khi có lỗi.

Test hiện tại phải khởi động database và provider sandbox cho mọi trường hợp. Test đôi khi fail khi chạy song song và không biết lỗi đến từ discount, database hay event broker.

### 15.1. Nhiệm vụ

1. Xác định các chiều testability đang yếu.
2. Phân loại phần nào là logic thuần, phần nào là I/O.
3. Chỉ ra dependency nào nên truyền vào.
4. Đề xuất lỗi có cấu trúc thay cho boolean.
5. Chọn test double và dependency thật theo từng tầng.
6. Xác định invariant cần kiểm.
7. Đề xuất telemetry và correlation ID.
8. Liệt kê rủi ro của thay đổi thiết kế.

### 15.2. Gợi ý đáp án

**Controllability:** clock và DiscountProvider chưa điều khiển được. Có thể truyền Clock và DiscountGateway vào service.

**Observability:** boolean không cho biết lỗi gì. Có thể trả result type hoặc domain error với code ổn định, đồng thời ghi correlation ID.

**Isolation:** test dùng chung database/provider. Dùng dữ liệu riêng và stub provider cho logic service; database container cho persistence; sandbox cho một số integration test.

**Determinism:** fake clock, deterministic test data và không dùng random không seed.

**Diagnosability:** log bước xử lý, order ID, request ID, dependency outcome và trạng thái cuối; không ghi secret hoặc dữ liệu nhạy cảm.

**Tách logic:**
- FeePolicy tính discount, tax và total từ input/policy;
- FeeService điều phối;
- FeeRepository lưu;
- DiscountGateway lấy discount;
- EventPublisher phát event;
- Clock cung cấp thời gian.

**Invariant:**
- total không âm;
- discount không vượt giới hạn;
- order chỉ được cập nhật khi policy hợp lệ;
- event chỉ phát sau khi commit theo contract;
- retry không tạo event hoặc charge trùng.

**Tầng test:** unit cho policy; service test với doubles; repository integration với database thật; adapter contract/integration cho provider; system test cho workflow.

**Rủi ro:** abstraction quá mức, fake lệch contract, test hook lộ ra production, log lộ dữ liệu và transaction/event ordering chưa được bảo đảm.

### Câu hỏi tự kiểm tra

1. Testability là gì và khác số lượng test như thế nào?
2. Controllability khác observability ra sao?
3. Isolation và determinism ảnh hưởng đến độ tin cậy thế nào?
4. Diagnosability giúp giảm chi phí nào?
5. Vì sao test khó viết chưa đủ để kết luận thiết kế sai?
6. Khi nào dependency injection giúp tăng testability?
7. Vì sao tách pure function khỏi I/O thường hữu ích?
8. State machine và invariant hỗ trợ thiết kế test thế nào?
9. Vì sao clock và random nên là dependency ở nơi phù hợp?
10. Correlation ID giúp điều tra failure bất đồng bộ ra sao?
11. Khi nào cần dependency thật thay vì fake?
12. Vì sao không nên phơi bày private method để test?
13. Test hook cần được bảo vệ như thế nào?
14. Làm sao chứng minh một thay đổi thiết kế thực sự cải thiện testability?
15. Khi nào cần dừng việc thêm abstraction?

**Định hướng trả lời:** (1) Là khả năng điều khiển, quan sát và đánh giá hành vi; không đồng nghĩa số test. (2) Controllability đặt hệ thống vào điều kiện cần kiểm; observability nhìn thấy hành vi/kết quả. (3) Cô lập tránh nhiễu, determinism giúp lặp lại cùng điều kiện. (4) Thời gian phân loại, tái hiện và sửa failure. (5) Requirement, oracle, dữ liệu, môi trường hoặc harness cũng có thể là nguyên nhân. (6) Khi component tự tạo dependency khiến không thể điều khiển hoặc thay thế ở boundary. (7) Logic thuần có thể kiểm nhanh với input/expected rõ. (8) Liệt kê state, transition và invariant tạo oracle có cấu trúc. (9) Để kiểm thời gian và randomness có thể tái hiện mà không thay đổi bảo mật production. (10) Liên kết request, event, worker và side effect cùng một luồng. (11) Khi cần kiểm SQL, transaction, protocol, broker semantics hoặc tích hợp thực. (12) Vì test sẽ khóa implementation và làm API rộng không cần thiết. (13) Giới hạn môi trường, authentication, authorization, audit và không triển khai như backdoor. (14) Đo setup, run, triage, flake rate, dependency và chất lượng bằng chứng trước/sau. (15) Khi abstraction không giải quyết coupling hoặc ma sát có thật và làm code khó hiểu hơn.

## 16. Checklist review thiết kế từ phản hồi kiểm thử

**Hiểu vấn đề**
- [ ] Test objective và expected result đã rõ?
- [ ] Khó khăn thuộc requirement, oracle, design, data, environment hay harness?
- [ ] Triệu chứng và bằng chứng được ghi cụ thể?
- [ ] Đã tái hiện được vấn đề ở điều kiện xác định?

**Thiết kế và khả năng kiểm soát**
- [ ] Dependency ngoài có boundary rõ?
- [ ] Có thể thay dependency tại boundary cần kiểm?
- [ ] Clock/random/ID có thể điều khiển khi chúng ảnh hưởng hành vi?
- [ ] State transition và invariant có thể xác định?
- [ ] Dữ liệu và cleanup có thể cô lập?
- [ ] Logic thuần được tách khỏi side effect khi có lợi ích thực?

**Quan sát và chẩn đoán**
- [ ] Output/error code đủ rõ?
- [ ] Request/event có correlation ID?
- [ ] Log/trace có context nhưng không lộ secret?
- [ ] Có cách quan sát trạng thái cuối?
- [ ] Failure lưu seed, input và artifact cần thiết?

**Đánh giá thay đổi**
- [ ] Test ở đúng tầng?
- [ ] Integration test với dependency thật vẫn bảo vệ semantics quan trọng?
- [ ] Không thêm public API hoặc test hook thiếu kiểm soát?
- [ ] Không tạo abstraction chỉ để mock?
- [ ] Đã đo setup, runtime, triage và flaky rate trước/sau?
- [ ] Lợi ích về bằng chứng lớn hơn độ phức tạp mới?

---

**Ghi nhớ:** Một phép test khó viết là tín hiệu để đặt câu hỏi về requirement, oracle, dữ liệu, môi trường và thiết kế. Hãy xác định nguyên nhân trước khi refactor. Khi thiết kế là nút thắt, xem lại dependency boundary, state, side effect, clock/random, output và telemetry. Tăng controllability để tạo điều kiện kiểm, observability để thấy kết quả, isolation và determinism để lặp lại, diagnosability để tìm nguyên nhân. Dùng dependency injection, pure function, adapter và state machine khi chúng giải quyết coupling thực; giữ integration test với dependency thật ở nơi cần bằng chứng thực tế. **Thiết kế tốt giúp hành vi quan trọng dễ điều khiển, dễ quan sát và dễ giải thích khi có failure, mà không làm production code phức tạp chỉ để chiều theo test.**
