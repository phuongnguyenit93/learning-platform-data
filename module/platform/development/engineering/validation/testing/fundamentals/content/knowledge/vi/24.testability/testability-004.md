# Phụ thuộc tường minh giúp xác định ranh giới phép kiểm thử

**Chương:** Khả năng kiểm thử  
**Học phần:** VALIDATION_TESTING_FUNDAMENTALS

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích dependency là gì và vì sao phụ thuộc ẩn làm một thành phần khó kiểm thử.
2. Nhận diện database, mạng, filesystem, thời gian, số ngẫu nhiên, biến môi trường và trạng thái toàn cục như những nguồn phụ thuộc.
3. Phân biệt dependency tường minh với dependency ẩn trong chữ ký hàm, constructor và luồng khởi tạo.
4. Sử dụng dependency injection để cung cấp collaborator phù hợp cho production và test.
5. Xác định ranh giới kiểm thử qua interface, port, adapter và composition root.
6. Tách logic nghiệp vụ thuần khỏi thao tác I/O và side effect.
7. Dùng stub, fake, mock hoặc implementation thật ở đúng phạm vi cần kiểm chứng.
8. Kiểm soát clock, random, network và filesystem để test có thể tái lập.
9. Nhận diện service locator, global singleton và constructor có quá nhiều trách nhiệm.
10. Cải thiện khả năng kiểm thử theo từng bước mà vẫn giữ hành vi của hệ thống.

## 1. Dependency là gì?

Một thành phần phần mềm hiếm khi hoạt động hoàn toàn độc lập. Hàm tính tổng đơn hàng có thể cần bảng giá; dịch vụ checkout cần kho hàng và cổng thanh toán; bộ xử lý tệp cần filesystem; một tác vụ hết hạn cần biết thời gian hiện tại.

Những thành phần hoặc nguồn lực mà một thành phần cần sử dụng được gọi là **dependency (phụ thuộc)**. Dependency có thể là:

- Một object hoặc module khác.
- Một API hoặc dịch vụ bên ngoài.
- Database, cache, message broker hoặc filesystem.
- Đồng hồ hệ thống, bộ sinh số ngẫu nhiên.
- Cấu hình, biến môi trường hoặc secret.
- Trạng thái dùng chung trong bộ nhớ.
- Một thư viện hoặc runtime cung cấp chức năng.

Ví dụ, OrderService cần lưu đơn hàng và yêu cầu thanh toán. Nếu hai chức năng đó được gọi trực tiếp bên trong service, service đang phụ thuộc vào cách triển khai cụ thể của database và payment SDK.

Dependency không phải điều xấu. Phần mềm thực tế luôn cần cộng tác giữa các thành phần. Vấn đề xuất hiện khi dependency không được thể hiện rõ, khó thay thế, khó quan sát hoặc khiến test phải khởi động quá nhiều hệ thống ngoài mục tiêu đang kiểm tra.

## 2. Phụ thuộc tường minh và phụ thuộc ẩn

### 2.1. Dependency tường minh

Một dependency tường minh được khai báo tại nơi thành phần cần nó. Người đọc có thể nhìn chữ ký hàm, constructor hoặc cấu hình khởi tạo để biết thành phần cần gì.

Ví dụ:

~~~typescript
interface OrderRepository {
  save(order: Order): Promise<void>;
}

interface PaymentGateway {
  authorize(request: PaymentRequest): Promise<PaymentResult>;
}

class CheckoutService {
  constructor(
    private readonly orders: OrderRepository,
    private readonly payments: PaymentGateway
  ) {}
}
~~~

Khi nhìn constructor, ta biết CheckoutService cần một nơi lưu đơn và một cổng thanh toán. Test có thể cung cấp fake repository và stub gateway. Ứng dụng thật có thể cung cấp adapter kết nối database và provider.

### 2.2. Dependency ẩn

Dependency ẩn được lấy từ nơi khác mà chữ ký thành phần không thể hiện. Ví dụ:

~~~typescript
class CheckoutService {
  async checkout(order: Order) {
    const db = GlobalDatabase.instance();
    const payment = await PaymentSdk.charge(order.total);
    const now = new Date();
    await db.orders.insert({ ...order, createdAt: now });
    return payment;
  }
}
~~~

Đoạn code trên có nhiều phụ thuộc:

- Global database singleton.
- Payment SDK tĩnh.
- Đồng hồ hệ thống.
- Cấu hình và kết nối mà các singleton sử dụng.

Nhưng constructor không thể hiện bất kỳ phụ thuộc nào. Khi viết test, người kiểm thử phải tìm cách thay thế trạng thái toàn cục, cấu hình SDK hoặc kết nối thật.

### 2.3. So sánh

| Khía cạnh | Dependency tường minh | Dependency ẩn |
|---|---|---|
| Khả năng đọc | Thấy được thành phần cần gì | Phải đọc sâu implementation |
| Thay thế trong test | Có thể truyền stub/fake | Thường cần monkey patch hoặc global reset |
| Cô lập | Dễ xác định ranh giới | Dễ kéo theo nhiều thành phần khác |
| Tái lập | Có thể kiểm soát clock, dữ liệu, client | Dễ phụ thuộc máy và môi trường |
| Bảo trì | Thay adapter ít ảnh hưởng logic | Chi tiết hạ tầng lan vào nghiệp vụ |
| Khởi tạo | Composition root chịu trách nhiệm | Thành phần tự tìm hoặc tự tạo dependency |

### 2.4. Không phải giá trị nào cũng cần injection

Không cần biến mọi hằng số hoặc giá trị cục bộ thành dependency. Chỉ đưa ra ranh giới khi một thành phần cần cộng tác với nguồn lực bên ngoài, có vòng đời riêng, có side effect hoặc cần thay thế/kiểm soát trong test.

Ví dụ, phép cộng hai số không cần một service hay dependency injection. Một hàm thuần nhỏ có thể kiểm thử trực tiếp.

## 3. Dependency ảnh hưởng đến khả năng kiểm thử như thế nào?

Khả năng kiểm thử (testability) là mức độ dễ dàng để thiết lập điều kiện, kích hoạt hành vi, quan sát kết quả và cô lập nguyên nhân khi test thất bại.

Một thành phần dễ kiểm thử thường có:

- Đầu vào và phụ thuộc có thể xác định.
- Hành vi có thể kích hoạt mà không cần khởi động toàn bộ hệ thống.
- Kết quả và side effect có thể quan sát.
- Dependency có thể thay bằng test double khi phù hợp.
- Trạng thái trước/sau có thể thiết lập và dọn dẹp.
- Lỗi có thể tái hiện với cùng điều kiện.

Khi dependency bị ẩn hoặc kết nối quá chặt, test có thể gặp các vấn đề:

1. **Khởi động quá nhiều:** unit test phải mở database hoặc gọi Internet.
2. **Kết quả không ổn định:** phụ thuộc thời gian thật, dữ liệu dùng chung hoặc dịch vụ ngoài.
3. **Khó tạo tình huống hiếm:** không dễ mô phỏng timeout, lỗi mạng hoặc phản hồi đặc biệt.
4. **Khó quan sát:** không biết một lời gọi có xảy ra hoặc side effect nào được tạo.
5. **Khó chẩn đoán:** test thất bại ở nhiều thành phần cùng lúc.
6. **Khó bảo trì:** thay đổi SDK hoặc storage kéo theo sửa logic nghiệp vụ.

Dependency tường minh giúp xác định ranh giới: phần nào cần kiểm tra thật, phần nào có thể thay thế và phần nào cần quan sát riêng.

## 4. Dependency Injection là gì?

**Dependency Injection (DI)** là cách cung cấp dependency từ bên ngoài cho một thành phần, thay vì để chính thành phần đó tự tìm hoặc tự tạo mọi dependency.

DI không phải một framework cụ thể. Đây là nguyên tắc thiết kế. Có thể thực hiện bằng constructor, tham số hàm, property hoặc container cấu hình dependency.

### 4.1. Constructor injection

Constructor injection truyền dependency khi tạo object:

~~~typescript
interface Clock {
  now(): Date;
}

interface OrderRepository {
  save(order: Order): Promise<void>;
}

class CreateOrderService {
  constructor(
    private readonly repository: OrderRepository,
    private readonly clock: Clock
  ) {}

  async create(input: CreateOrderInput): Promise<Order> {
    const order = buildOrder(input, this.clock.now());
    await this.repository.save(order);
    return order;
  }
}
~~~

Ưu điểm:

- Dependency bắt buộc được thể hiện ngay khi khởi tạo.
- Object không ở trạng thái thiếu dependency sau khi constructor hoàn tất.
- Test có thể cung cấp fake clock và fake repository.
- Người đọc biết những cộng tác viên chính của service.

Constructor injection thường là lựa chọn phù hợp cho dependency bắt buộc và ổn định trong suốt vòng đời object.

### 4.2. Function parameter injection

Với hàm nhỏ, truyền dependency qua tham số có thể đơn giản hơn:

~~~typescript
type ExchangeRateProvider = {
  getRate(from: string, to: string): Promise<number>;
};

async function convertMoney(
  amount: number,
  from: string,
  to: string,
  rates: ExchangeRateProvider
): Promise<number> {
  const rate = await rates.getRate(from, to);
  return amount * rate;
}
~~~

Test truyền một provider giả trả về tỷ giá đã biết. Không cần tạo container hoặc object service nếu một hàm là đủ.

### 4.3. Property injection

Property injection gán dependency sau khi object được tạo. Cách này có thể hữu ích với framework hoặc dependency tùy chọn, nhưng dễ tạo object ở trạng thái chưa sẵn sàng.

Nếu dependency là bắt buộc, constructor injection thường an toàn và dễ hiểu hơn. Nếu property có thể chưa được gán, test cần kiểm tra cả trạng thái thiếu dependency và hành vi tương ứng.

### 4.4. Method injection

Method injection truyền dependency chỉ cần cho một thao tác cụ thể:

~~~typescript
class ReportService {
  async export(report: Report, storage: FileStorage): Promise<string> {
    const content = renderReport(report);
    return storage.write(content);
  }
}
~~~

Cách này phù hợp khi dependency không cần được giữ trong toàn bộ vòng đời object. Tuy nhiên, nếu nhiều method cùng cần một dependency, constructor injection có thể làm API rõ hơn.

## 5. Xác định ranh giới bằng interface, port và adapter

Một interface mô tả điều thành phần cần, không nhất thiết mô tả cách bên ngoài triển khai điều đó.

### 5.1. Port

Trong kiến trúc ports and adapters (còn gọi là hexagonal architecture), **port** là hợp đồng mà logic ứng dụng sử dụng để giao tiếp với một khả năng bên ngoài hoặc một use case.

Ví dụ:

~~~typescript
interface InventoryPort {
  reserve(productId: string, quantity: number): Promise<ReservationResult>;
}

interface PaymentPort {
  authorize(input: PaymentInput): Promise<PaymentResult>;
}
~~~

CheckoutService chỉ cần biết cách gọi reserve và authorize. Nó không cần biết provider dùng HTTP, message queue hay SDK.

### 5.2. Adapter

Adapter triển khai port bằng công nghệ cụ thể:

- PostgresOrderRepository lưu đơn trong PostgreSQL.
- HttpPaymentGateway gọi API của provider.
- InMemoryInventoryFake giữ tồn kho trong bộ nhớ cho test.
- FixedClock trả về một thời điểm cố định.

Adapter có thể được thay thế mà không làm thay đổi quy tắc nghiệp vụ, miễn là vẫn tuân thủ hợp đồng.

### 5.3. Sơ đồ ranh giới

~~~mermaid
flowchart LR
    A["CheckoutService"] --> P1["InventoryPort"]
    A --> P2["PaymentPort"]
    A --> P3["OrderRepository"]
    P1 --> I1["Inventory API Adapter"]
    P1 --> F1["Inventory Fake"]
    P2 --> I2["HTTP Payment Adapter"]
    P2 --> F2["Payment Stub"]
    P3 --> I3["Database Adapter"]
    P3 --> F3["In-memory Repository"]
~~~

Trong test, ta có thể kiểm tra logic CheckoutService với fake/stub. Trong integration test, dùng adapter thật trỏ tới database hoặc sandbox. Mỗi cách kiểm tra trả lời một câu hỏi khác nhau.

### 5.4. Hợp đồng cần rõ ràng

Interface không chỉ là danh sách method. Cần hiểu:

- Đầu vào hợp lệ và không hợp lệ.
- Kết quả thành công và lỗi.
- Timeout hoặc exception có thể xảy ra.
- Tính idempotent nếu có.
- Quy tắc dữ liệu và trạng thái.
- Thread-safety hoặc concurrency nếu liên quan.

Nếu fake và adapter thật có hành vi khác nhau, test với fake có thể tạo cảm giác an toàn giả. Hãy kiểm tra contract ở nơi phù hợp và giữ một số integration test cho adapter thật.

## 6. Composition root: nơi lắp ghép dependency

Nếu mỗi thành phần tự tạo dependency của riêng mình, cấu hình và vòng đời sẽ phân tán. **Composition root** là điểm tập trung khởi tạo ứng dụng và nối các interface với implementation cụ thể.

Ví dụ:

~~~typescript
const database = new PostgresDatabase(config.databaseUrl);
const orderRepository = new PostgresOrderRepository(database);
const paymentGateway = new HttpPaymentGateway(config.paymentBaseUrl, paymentClient);
const clock = new SystemClock();

const checkoutService = new CheckoutService(
  orderRepository,
  inventoryAdapter,
  paymentGateway,
  clock
);
~~~

Ở môi trường test, composition root có thể lắp ghép:

~~~typescript
const checkoutService = new CheckoutService(
  new InMemoryOrderRepository(),
  new InventoryFake({ "product-1": 5 }),
  new PaymentStub({ outcome: "APPROVED" }),
  new FixedClock("2026-12-14T09:00:00Z")
);
~~~

### 6.1. Trách nhiệm của composition root

- Đọc cấu hình theo môi trường.
- Tạo implementation phù hợp.
- Cấp dependency cho thành phần.
- Quản lý vòng đời và đóng tài nguyên.
- Không để logic nghiệp vụ bị trộn vào bước khởi tạo.

### 6.2. Không biến composition root thành service locator

Composition root biết các implementation cụ thể và lắp chúng lại. Service locator cho phép mọi thành phần tùy ý hỏi một registry toàn cục để lấy dependency. Hai cách này khác nhau.

Composition root là nơi tập trung wiring; service locator thường che giấu dependency ở nơi sử dụng.

## 7. Những dependency thường cần kiểm soát trong test

Không chỉ database và API bên ngoài mới là dependency. Một số nguồn không hiển nhiên cũng có thể khiến test không ổn định.

### 7.1. Thời gian và múi giờ

Code gọi trực tiếp đồng hồ hệ thống phụ thuộc thời điểm máy chạy. Test kiểm tra token hết hạn, ngày khuyến mãi hoặc SLA có thể thay đổi theo thời gian.

Đưa clock thành dependency:

~~~typescript
interface Clock {
  now(): Date;
}

class SystemClock implements Clock {
  now(): Date {
    return new Date();
  }
}

class FixedClock implements Clock {
  constructor(private readonly instant: Date) {}

  now(): Date {
    return new Date(this.instant);
  }
}
~~~

Test có thể cố định thời điểm ngay trước, tại hoặc sau mốc hết hạn.

### 7.2. Số ngẫu nhiên và ID

Nếu code tự gọi bộ sinh số ngẫu nhiên hoặc UUID generator, test có thể khó tái hiện hoặc không biết trước ID.

Có thể truyền một IdGenerator hoặc RandomSource:

~~~typescript
interface IdGenerator {
  next(): string;
}

class FixedIdGenerator implements IdGenerator {
  private index = 0;
  next(): string {
    this.index += 1;
    return "test-id-" + this.index;
  }
}
~~~

Trong production dùng generator thật; trong test dùng generator xác định. Với kiểm thử thuộc tính hoặc fuzzing, có thể dùng seed để tái lập chuỗi đầu vào.

### 7.3. Filesystem

Một hàm đọc file trực tiếp từ ổ đĩa phụ thuộc đường dẫn, quyền truy cập, encoding và nội dung trên máy chạy test. Có thể định nghĩa FileStorage hoặc FileReader để truyền nguồn đọc/ghi.

Test logic với fake storage; integration test riêng kiểm tra adapter filesystem trên thư mục tạm.

### 7.4. Network và HTTP client

Đóng gói HTTP client sau một interface hoặc adapter. Test logic bằng stub response; test adapter bằng contract và sandbox. Không để unit test gọi Internet ngoài ý muốn.

### 7.5. Environment variables và cấu hình

Code đọc biến môi trường ở nhiều nơi tạo dependency ẩn và khiến test phải sửa trạng thái toàn cục. Hãy đọc cấu hình một lần tại composition root, xác thực cấu hình rồi truyền một object cấu hình bất biến tới thành phần cần dùng.

### 7.6. Locale và timezone

Format số, tiền, ngày tháng và chuỗi có thể thay đổi theo locale/timezone máy. Đưa locale hoặc formatter vào ranh giới khi nó ảnh hưởng kết quả nghiệp vụ hoặc nội dung hiển thị.

### 7.7. Cache, queue và trạng thái dùng chung

Cache, queue, static collection hoặc singleton có thể giữ dữ liệu từ test trước. Hãy xác định vòng đời, cách reset và mức cô lập. Nếu mục tiêu là kiểm tra cache hoặc broker thật, dùng integration test riêng thay vì vô tình kéo chúng vào mọi unit test.

## 8. Tách logic thuần khỏi side effect

Một hàm thuần (pure function) cho cùng đầu vào luôn trả cùng đầu ra và không làm thay đổi trạng thái bên ngoài. Hàm thuần dễ kiểm thử vì không cần khởi tạo database, mạng hoặc đồng hồ.

### 8.1. Ví dụ logic bị trộn I/O

~~~typescript
async function calculateOrderTotal(orderId: string): Promise<number> {
  const order = await database.orders.find(orderId);
  const taxRate = await http.getTaxRate(order.region);
  const total = order.items.reduce(
    (sum, item) => sum + item.price * item.quantity,
    0
  );
  return total * (1 + taxRate);
}
~~~

Hàm này vừa đọc database, gọi HTTP vừa tính toán. Test công thức cần database và HTTP hoặc phải patch global.

### 8.2. Tách phần tính toán

~~~typescript
type OrderLine = { price: number; quantity: number };

function calculateSubtotal(lines: OrderLine[]): number {
  return lines.reduce(
    (sum, line) => sum + line.price * line.quantity,
    0
  );
}

function calculateTotal(subtotal: number, taxRate: number): number {
  return subtotal * (1 + taxRate);
}
~~~

Logic tính toán có thể được kiểm thử bằng đầu vào cụ thể, bao gồm giá trị biên và dữ liệu không hợp lệ. Phần lấy dữ liệu và gọi dịch vụ thuế được kiểm thử ở ranh giới riêng.

### 8.3. Functional core, imperative shell

Một cách tổ chức thường gặp:

- **Functional core:** logic nghiệp vụ thuần, tính toán, quyết định và chuyển trạng thái.
- **Imperative shell:** nhận request, đọc/ghi database, gọi API, gửi event và quản lý side effect.

Mô hình này không bắt buộc mọi hệ thống phải thuần hoàn toàn. Mục tiêu là giữ phần quyết định nghiệp vụ dễ kiểm tra, còn I/O nằm ở ranh giới có thể thay thế và kiểm chứng riêng.

## 9. Dùng test double đúng mục đích

Khi dependency được khai báo qua interface, test có thể cung cấp một implementation thay thế. Các implementation dùng trong test thường được gọi là test double.

| Loại | Vai trò | Ví dụ |
|---|---|---|
| Dummy | Được truyền vào nhưng không thực sự dùng | Object rỗng cho tham số bắt buộc |
| Stub | Trả kết quả định trước | PaymentStub trả APPROVED |
| Fake | Có triển khai đơn giản hoạt động được | In-memory repository |
| Mock | Ghi nhận/xác minh tương tác | Kiểm tra gateway được gọi đúng một lần |
| Spy | Ghi lại lời gọi trong khi vẫn chạy hành vi | Spy logger hoặc notifier |

### 9.1. Stub cho kết quả

~~~typescript
const payment = new PaymentStub({
  outcome: "DECLINED"
});

const result = await checkoutService.checkout(order);

expect(result.status).toBe("PAYMENT_DECLINED");
~~~

Stub giúp kiểm tra cách logic xử lý một kết quả dependency cụ thể.

### 9.2. Fake cho trạng thái

~~~typescript
const repository = new InMemoryOrderRepository();
await repository.save(order);

const loaded = await repository.findById(order.id);
expect(loaded).toEqual(order);
~~~

Fake hữu ích khi cần thao tác nhiều lần trên một mô hình đơn giản. Nhưng fake in-memory không chứng minh transaction hoặc locking của database thật.

### 9.3. Mock cho tương tác có ý nghĩa

~~~typescript
expect(paymentGateway.authorize).toHaveBeenCalledWith(
  expect.objectContaining({
    orderId: order.id,
    idempotencyKey: order.paymentKey
  })
);
~~~

Chỉ kiểm tra tương tác khi việc gọi đó là một phần quan trọng của hợp đồng. Không nên assertion mọi lời gọi nội bộ hoặc thứ tự implementation không có ý nghĩa nghiệp vụ.

### 9.4. Không mock mọi thứ

Mock quá mức có thể khiến test chỉ xác nhận code đã được viết theo cách hiện tại. Test có thể PASS trong khi thành phần không hoạt động khi lắp ghép thật.

Kết hợp:

- Unit test với fake/stub cho logic.
- Contract test cho interface và adapter.
- Integration test cho các ranh giới quan trọng.
- Một số E2E test cho hành trình chính.

## 10. Service locator, global singleton và các dạng coupling khó kiểm thử

### 10.1. Service locator

Ví dụ:

~~~typescript
class InvoiceService {
  create(invoice: Invoice) {
    const repository = Container.resolve(InvoiceRepository);
    repository.save(invoice);
  }
}
~~~

Dependency không xuất hiện trong constructor hoặc tham số. Test phải cấu hình container toàn cục và bảo đảm không có test khác thay đổi registry.

Giải pháp: nhận repository qua constructor hoặc tham số method. Container chỉ nên được dùng ở composition root để lắp ghép.

### 10.2. Global singleton

Singleton có thể hợp lý cho một số tài nguyên có vòng đời ứng dụng, nhưng nếu logic nghiệp vụ trực tiếp truy cập singleton, test khó thay thế và có thể rò trạng thái giữa các test.

Giải pháp: bọc khả năng cần dùng sau interface và truyền vào thành phần. Quản lý singleton ở composition root hoặc infrastructure boundary.

### 10.3. Static method có side effect

Static method thuần như phép tính tiền có thể kiểm thử dễ dàng. Nhưng static method gọi network hoặc đọc cấu hình toàn cục tạo dependency ẩn.

Không cần cấm mọi static method. Hãy phân biệt phép tính thuần với thao tác I/O.

### 10.4. Constructor tự khởi tạo hạ tầng

Nếu constructor tự mở database, đọc secret và khởi động HTTP client, test chỉ muốn kiểm tra một quy tắc cũng phải dựng hạ tầng.

Constructor nên nhận dependency đã được tạo sẵn và tập trung thiết lập trạng thái hợp lệ cho object. Việc mở kết nối, đọc cấu hình và quản lý tài nguyên thuộc composition root hoặc adapter.

### 10.5. Mutable shared state

Biến static có thể thay đổi giữa test, cache không reset hoặc registry dùng chung làm kết quả phụ thuộc thứ tự chạy. Hãy giảm trạng thái có thể thay đổi, cô lập instance và cung cấp cách reset rõ ràng cho integration test.

## 11. Xác định ranh giới test phù hợp

Không phải mọi dependency đều cần thay thế trong mọi loại test. Hãy chọn ranh giới theo mục tiêu.

| Mục tiêu | Dependency nên dùng | Điều đang kiểm chứng |
|---|---|---|
| Logic tính giá | Đầu vào trực tiếp | Quy tắc tính toán |
| Checkout orchestration | Fake repository, stub payment/inventory | Thứ tự quyết định và xử lý kết quả |
| Repository adapter | Database test thật hoặc container cô lập | Mapping, query, transaction |
| HTTP payment adapter | HTTP stub server hoặc sandbox | Serialization, status mapping, auth và contract |
| Clock-sensitive service | Fixed clock | Hành vi trước/tại/sau thời hạn |
| File processor | Fake storage cho logic; temp directory cho adapter | Quy tắc xử lý và I/O |
| Event consumer | Fake publisher hoặc broker test | Xử lý event, retry và idempotency |
| Hành trình E2E | Các dependency tích hợp trong môi trường test | Kết quả xuyên hệ thống |

### 11.1. Quy tắc chọn ranh giới

Hãy hỏi:

1. Test cần chứng minh logic nào?
2. Dependency nào nằm ngoài logic đó?
3. Phần nào cần hành vi thật để có bằng chứng?
4. Phần nào có thể thay bằng test double mà không làm mất ý nghĩa?
5. Có cần một contract/integration test bổ sung không?

### 11.2. Không giả lập chính thứ đang cần kiểm tra

Nếu mục tiêu là kiểm tra SQL query, không thể chỉ mock repository. Nếu mục tiêu là kiểm tra HTTP serialization, không nên chỉ mock method ở trên HTTP client. Nếu mục tiêu là xác minh payment provider thật nhận request, stub nội bộ không đủ.

Chọn ranh giới sao cho dependency cần kiểm tra vẫn là thật trong test tương ứng.

## 12. Thiết kế dependency để kiểm tra lỗi và tình huống hiếm

Dependency tường minh giúp test chủ động tạo phản hồi khó xảy ra trong môi trường thật.

### 12.1. Timeout và lỗi mạng

Một stub gateway có thể được cấu hình:

- Trả APPROVED.
- Trả DECLINED.
- Trả PENDING.
- Ném timeout.
- Trả 429 hoặc 503.
- Trả response không đúng schema.

Test có thể xác minh checkout giữ trạng thái phù hợp, retry theo chính sách và không tạo charge trùng.

### 12.2. Thời gian biên

Với FixedClock, kiểm tra:

- Một giây trước hạn.
- Đúng thời điểm hết hạn.
- Một giây sau hạn.
- Qua nửa đêm hoặc chuyển ngày.
- Thời điểm ở timezone khác.

Không cần thay đổi đồng hồ hệ điều hành hoặc chờ thật đến thời điểm hết hạn.

### 12.3. Random và lỗi khó tái hiện

Truyền RandomSource hoặc seed cố định để tái tạo đầu vào. Khi dùng property-based testing, lưu seed và dữ liệu đã shrink để có thể chạy lại trường hợp thất bại.

### 12.4. Lỗi filesystem

Fake storage có thể mô phỏng:

- File không tồn tại.
- Không có quyền đọc.
- Hết dung lượng.
- Nội dung rỗng.
- Ghi thất bại giữa chừng.

Integration test với thư mục tạm xác minh adapter xử lý đường dẫn, encoding và quyền truy cập thực tế.

## 13. Ví dụ thực hành: cải thiện CheckoutService

### 13.1. Phiên bản khó kiểm thử

~~~typescript
class CheckoutService {
  async checkout(input: CheckoutInput) {
    const stock = await InventorySdk.getStock(input.productId);
    if (stock < input.quantity) {
      throw new Error("Out of stock");
    }

    const payment = await PaymentSdk.charge(input.total);
    await GlobalDb.orders.insert({
      ...input,
      paymentId: payment.id,
      createdAt: new Date()
    });
  }
}
~~~

Vấn đề:

- Inventory SDK, Payment SDK và GlobalDb bị truy cập trực tiếp.
- Thời gian được lấy từ hệ thống.
- Không thể truyền kết quả dependency một cách dễ dàng.
- Test logic phải cấu hình SDK và database toàn cục.
- Lỗi có thể phụ thuộc mạng, credential và môi trường.
- Trạng thái và thứ tự side effect khó quan sát nếu không dựng hạ tầng.

### 13.2. Khai báo các port cần thiết

~~~typescript
interface InventoryPort {
  available(productId: string): Promise<number>;
}

interface PaymentPort {
  charge(input: {
    amount: number;
    idempotencyKey: string;
  }): Promise<{ id: string; status: "APPROVED" | "DECLINED" }>;
}

interface OrderRepository {
  save(order: Order): Promise<void>;
}

interface Clock {
  now(): Date;
}
~~~

### 13.3. Logic sử dụng dependency tường minh

~~~typescript
class CheckoutService {
  constructor(
    private readonly inventory: InventoryPort,
    private readonly payments: PaymentPort,
    private readonly orders: OrderRepository,
    private readonly clock: Clock
  ) {}

  async checkout(input: CheckoutInput): Promise<Order> {
    const available = await this.inventory.available(input.productId);
    if (available < input.quantity) {
      throw new OutOfStockError(input.productId);
    }

    const payment = await this.payments.charge({
      amount: input.total,
      idempotencyKey: input.idempotencyKey
    });

    if (payment.status !== "APPROVED") {
      throw new PaymentDeclinedError();
    }

    const order = {
      ...input,
      paymentId: payment.id,
      status: "PAID" as const,
      createdAt: this.clock.now()
    };

    await this.orders.save(order);
    return order;
  }
}
~~~

Đây là ví dụ rút gọn để minh họa ranh giới. Hệ thống thật cần xử lý thêm transaction, reservation, trạng thái thanh toán không xác định, compensation và idempotency theo hợp đồng.

### 13.4. Test với dependency giả lập

~~~typescript
const inventory = {
  available: async () => 5
};

const payments = {
  charge: async () => ({ id: "pay-test-1", status: "APPROVED" as const })
};

const orders = new InMemoryOrderRepository();
const clock = new FixedClock(new Date("2026-12-14T09:00:00Z"));

const service = new CheckoutService(inventory, payments, orders, clock);
const result = await service.checkout({
  productId: "product-test-1",
  quantity: 2,
  total: 200000,
  idempotencyKey: "checkout-test-1"
});

expect(result.status).toBe("PAID");
expect(result.createdAt.toISOString()).toBe("2026-12-14T09:00:00.000Z");
expect(await orders.findById(result.id)).toEqual(result);
~~~

### 13.5. Các test bổ sung

| Điều kiện | Dependency giả lập | Expected |
|---|---|---|
| Tồn kho không đủ | Inventory trả số lượng nhỏ hơn yêu cầu | Ném OutOfStockError, không gọi payment |
| Payment DECLINED | Payment trả DECLINED | Không lưu đơn PAID |
| Payment timeout | Payment từ chối Promise do timeout | Trạng thái được xử lý theo chính sách, không tạo giao dịch mới tùy tiện |
| Lưu đơn lỗi | Repository ném lỗi | Xử lý compensation/đối soát theo thiết kế |
| Thời điểm cố định | FixedClock | createdAt đúng thời điểm đã cấp |

Mỗi test kiểm tra một mục tiêu chính. Integration test riêng cần xác minh adapter repository và payment hoạt động với môi trường test thật.

## 14. Các lỗi thường gặp khi thiết kế dependency

| Cách làm chưa tốt | Hệ quả | Cách cải thiện |
|---|---|---|
| Gọi SDK trực tiếp trong logic nghiệp vụ | Khó thay thế và khó kiểm thử | Đặt adapter sau interface |
| Đọc biến môi trường ở khắp nơi | Cấu hình ẩn và test phụ thuộc máy | Nạp config tại composition root |
| Gọi đồng hồ hệ thống trực tiếp | Test thời gian khó tái lập | Truyền Clock |
| Sinh ID ngẫu nhiên trong logic | Khó kiểm soát và tái hiện | Truyền IdGenerator |
| Dùng global singleton có trạng thái | Test rò trạng thái | Truyền dependency và quản lý vòng đời |
| Dùng service locator trong mọi class | Dependency bị che giấu | Constructor/function injection |
| Mock toàn bộ hệ thống | Test chỉ kiểm tra các mock đã cấu hình | Giữ integration/contract test cho ranh giới quan trọng |
| Fake khác contract thật | Test PASS giả | Xác minh contract và adapter thật |
| Constructor tự mở kết nối | Khởi tạo test tốn kém và side effect | Tách wiring ra composition root |
| Interface quá lớn | Fake phải triển khai nhiều method không liên quan | Chia interface theo vai trò cần dùng |
| Truyền quá nhiều dependency rời rạc | Constructor khó hiểu, coupling cao | Gom nhóm hợp lý theo năng lực hoặc context |
| Dependency mặc định toàn cục | Test khó biết đang dùng implementation nào | Cấu hình rõ tại composition root |

## 15. Các bước cải thiện một thành phần khó kiểm thử

Không nhất thiết viết lại toàn bộ kiến trúc. Có thể cải thiện dần theo các bước:

1. **Quan sát hiện trạng:** liệt kê lời gọi network, database, filesystem, clock, random và global state.
2. **Xác định mục tiêu test:** chọn một quy tắc hoặc hành vi đang khó kiểm chứng.
3. **Tách logic thuần:** chuyển tính toán và quyết định độc lập ra khỏi I/O.
4. **Khai báo port/interface nhỏ:** chỉ mô tả khả năng thành phần thực sự cần.
5. **Truyền dependency:** dùng constructor hoặc tham số hàm.
6. **Tạo test double tối thiểu:** stub cho kết quả, fake cho trạng thái, mock khi cần kiểm tra tương tác.
7. **Viết test cho các nhánh:** thành công, từ chối, timeout và tình huống biên.
8. **Giữ test adapter thật:** xác minh mapping và contract ở ranh giới.
9. **Lắp ghép tại composition root:** chọn implementation theo môi trường.
10. **Loại bỏ đường truy cập cũ:** tránh giữ đồng thời global access và injection nếu không có lý do.

Sau mỗi bước, chạy test hiện có và so sánh hành vi. Mục tiêu là thay đổi cấu trúc để tăng khả năng kiểm thử mà không vô tình thay đổi quy tắc nghiệp vụ.

## 16. Checklist đánh giá dependency có tường minh và kiểm thử được

### Nhận diện dependency

- [ ] Đã liệt kê database, network, filesystem, clock, random, config và shared state.
- [ ] Biết dependency nào bắt buộc và dependency nào tùy chọn.
- [ ] Biết ai tạo, ai sở hữu và ai đóng tài nguyên.
- [ ] Biết side effect nào có thể xảy ra.

### Thiết kế ranh giới

- [ ] Dependency quan trọng xuất hiện trong constructor hoặc tham số phù hợp.
- [ ] Interface/port phản ánh nhu cầu của thành phần.
- [ ] Logic nghiệp vụ không phụ thuộc SDK hoặc storage cụ thể khi không cần.
- [ ] I/O và side effect nằm ở adapter hoặc ranh giới phù hợp.
- [ ] Composition root chịu trách nhiệm lắp ghép implementation.

### Khả năng kiểm thử

- [ ] Có thể cung cấp stub/fake cho test logic.
- [ ] Clock và random có thể kiểm soát khi cần.
- [ ] Test có thể quan sát trạng thái và side effect.
- [ ] Có contract/integration test cho adapter quan trọng.
- [ ] Không có lời gọi Internet hoặc production ngoài ý muốn.
- [ ] Test độc lập, tái lập và dọn trạng thái đúng cách.

## 17. Bài tập vận dụng

### Bài tập 1 — Tìm dependency ẩn

**Tình huống:** Hàm generateInvoice đọc biến môi trường, lấy thời gian hiện tại, truy vấn database và ghi file PDF.

Hãy liệt kê dependency và đề xuất ranh giới.

**Gợi ý đáp án:**

- Config: truyền object cấu hình đã xác thực.
- Clock: truyền Clock.
- Database: truyền InvoiceRepository.
- File output: truyền FileStorage hoặc PdfWriter.
- Logic dựng nội dung hóa đơn: tách thành hàm thuần nhận dữ liệu và trả nội dung.
- Test logic bằng đầu vào cố định; test adapter database và file riêng.

### Bài tập 2 — Chọn cách injection

**Tình huống:** Một service luôn cần repository và clock trong mọi thao tác. Một hàm export chỉ cần storage cho lần gọi đó.

Hãy chọn cách truyền dependency.

**Gợi ý đáp án:**

Constructor injection phù hợp cho repository và clock vì chúng là dependency bắt buộc của service. Method parameter injection phù hợp với storage nếu chỉ một thao tác cần nó và không cần giữ trong vòng đời object.

### Bài tập 3 — Fake hay integration test?

**Tình huống:** Nhóm dùng in-memory repository để kiểm tra logic lưu đơn, sau đó tuyên bố hệ thống đảm bảo transaction khi hai request cập nhật đồng thời.

Nhận định này có đủ căn cứ không?

**Gợi ý đáp án:**

Không. Fake in-memory chỉ chứng minh hành vi của fake và logic sử dụng nó. Transaction, isolation và locking cần được kiểm tra bằng integration test với database thật hoặc môi trường tương đương.

### Bài tập 4 — Kiểm soát thời gian

**Tình huống:** Test mã giảm giá hết hạn lúc 00:00 thường lúc PASS, lúc FAIL tùy thời điểm chạy.

Hãy đề xuất cách làm.

**Gợi ý đáp án:**

Đưa clock thành dependency và dùng FixedClock. Tạo test cho thời điểm trước, đúng tại và sau mốc hết hạn. Xác định timezone và quy tắc biên trong requirement; không chờ đồng hồ thật hoặc thay đổi đồng hồ máy chạy test.

## 18. Câu hỏi tự kiểm tra

**Câu 1.** Dependency tường minh là gì?  
**Đáp án:** Dependency được khai báo tại nơi thành phần cần nó, thường qua constructor hoặc tham số hàm, nên có thể nhận biết và cung cấp có chủ đích.

**Câu 2.** Dependency injection có phải là một framework không?  
**Đáp án:** Không. Đó là nguyên tắc cung cấp dependency từ bên ngoài; framework chỉ là một cách hỗ trợ wiring.

**Câu 3.** Composition root làm nhiệm vụ gì?  
**Đáp án:** Tạo và lắp ghép implementation cụ thể vào các thành phần, quản lý cấu hình và vòng đời dependency.

**Câu 4.** Vì sao clock nên được truyền vào khi kiểm tra thời hạn?  
**Đáp án:** Để cố định thời điểm và tái lập các trường hợp trước, tại hoặc sau ngưỡng.

**Câu 5.** Fake repository có chứng minh transaction của database thật không?  
**Đáp án:** Không. Cần integration test với database phù hợp để xác minh transaction, locking và isolation.

**Câu 6.** Vì sao không nên mock mọi dependency?  
**Đáp án:** Test có thể chỉ kiểm tra giả lập và bỏ lỡ lỗi mapping, contract hoặc wiring giữa các thành phần thật.

**Câu 7.** Khi nào service locator trở thành vấn đề?  
**Đáp án:** Khi thành phần tùy ý truy xuất registry để lấy dependency, làm phụ thuộc bị ẩn và khó thay thế hoặc cô lập trong test.

## Ghi nhớ

Dependency là những thành phần và nguồn lực mà một phần mềm cần để thực hiện công việc. Khi dependency được khai báo tường minh, người đọc biết thành phần cần gì, test có thể cung cấp implementation phù hợp và nhóm xác định được ranh giới cần kiểm tra.

Dùng constructor hoặc tham số hàm để cung cấp dependency bắt buộc; dùng port/interface để tách logic nghiệp vụ khỏi công nghệ cụ thể; lắp ghép implementation tại composition root. Kiểm soát clock, random, filesystem, network và cấu hình khi chúng ảnh hưởng kết quả. Tách logic thuần khỏi side effect, dùng test double đúng mục đích và giữ integration test cho các adapter cần xác minh thật.

Không cần mock mọi thứ hoặc tạo interface cho mọi hàm. Hãy chọn ranh giới dựa trên mục tiêu kiểm thử và bằng chứng cần có. Một thiết kế có khả năng kiểm thử tốt giúp test cô lập, tái lập, dễ quan sát và dễ chẩn đoán mà vẫn giữ được hành vi nghiệp vụ của hệ thống.
