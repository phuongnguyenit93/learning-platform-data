# Lựa chọn phụ thuộc thật hoặc thành phần thay thế theo mục tiêu

> **Mục tiêu học tập:** Sau bài này, người học có thể (1) giải thích sự khác nhau giữa kiểm thử với phụ thuộc thật và kiểm thử với thành phần thay thế; (2) xác định mục tiêu kiểm thử trước khi quyết định dùng real dependency, fake, stub, mock, spy hoặc dummy; (3) đánh giá mức độ trung thực, khả năng điều khiển, khả năng quan sát, tốc độ và chi phí của từng lựa chọn; (4) nhận biết rủi ro over-mocking và false confidence; (5) thiết kế chiến lược kiểm thử nhiều tầng kết hợp test double, container, sandbox và dịch vụ thật; (6) xác minh contract để hạn chế sai lệch giữa double và dependency thực; (7) chọn cách kiểm tra phù hợp cho database, HTTP API, payment provider, clock và message broker; và (8) ghi lại lý do chọn dependency cùng giới hạn bằng chứng.

Bài thuộc chương **Thành phần thay thế** của mô-đun **VALIDATION_TESTING_FUNDAMENTALS**. Mô-đun xây dựng nền tảng kiểm thử phần mềm từ phân biệt *error – defect – failure*, *verification – validation*, cấp độ và loại kiểm thử đến thiết kế test case, chuẩn bị dữ liệu/môi trường, lựa chọn kiểm thử thủ công hoặc tự động, ghi nhận lỗi và đánh giá mức bao phủ theo rủi ro. Bài này tập trung vào quyết định thiết kế môi trường và test: **nên kết nối phụ thuộc thật hay thay nó bằng một thành phần kiểm soát được, và làm sao biết lựa chọn đó vẫn cung cấp bằng chứng phù hợp?**

## 1. Bắt đầu từ mục tiêu kiểm thử

Một ứng dụng đặt lịch có thể gọi database, payment provider, message broker, email service và clock hệ thống. Khi viết test cho ứng dụng, không phải lúc nào cũng cần kết nối tất cả dịch vụ thật. Nhưng cũng không thể thay mọi dependency bằng mock rồi kết luận toàn bộ tích hợp hoạt động.

Quyết định phải bắt đầu từ câu hỏi: **test cần xác minh điều gì?**

Ví dụ:
- Khi kiểm tra quy tắc tính phí, nhóm muốn cô lập logic nghiệp vụ khỏi mạng và payment provider.
- Khi kiểm tra việc ghi booking vào database, nhóm cần xác minh SQL, transaction, constraint và mapping thật.
- Khi kiểm tra giao tiếp với payment provider, nhóm cần xác minh request/response, authentication, timeout và contract.
- Khi kiểm tra toàn bộ hành trình thanh toán, nhóm cần một môi trường tích hợp đủ thật để xác minh các thành phần phối hợp.

Cùng một dependency có thể được thay thế ở một tầng và phải là thật ở tầng khác. Payment provider có thể là stub trong unit test, sandbox trong integration test và một phần của môi trường release verification được phê duyệt. Không có quy tắc “luôn mock” hoặc “luôn dùng thật” áp dụng cho mọi test.

### 1.1. Hai lựa chọn cơ bản

**Phụ thuộc thật (real dependency)** là dịch vụ, database, thư viện hoặc thành phần thực tế mà ứng dụng sẽ sử dụng trong môi trường mục tiêu, hoặc một instance thật của cùng công nghệ được triển khai cho test.

Ví dụ:
- PostgreSQL container chạy engine thật;
- Redis instance thật;
- HTTP server sandbox của nhà cung cấp;
- message broker thật;
- thư viện runtime thực tế;
- hệ thống filesystem của môi trường test.

**Thành phần thay thế (test double)** là một đối tượng hoặc dịch vụ được đưa vào vị trí dependency để phục vụ mục tiêu kiểm thử. Double có thể mô phỏng một phần hành vi, ghi nhận lời gọi hoặc cung cấp dữ liệu kiểm soát được.

Ví dụ:
- stub payment trả về kết quả được định trước;
- fake repository lưu dữ liệu trong bộ nhớ;
- mock xác minh adapter gọi provider đúng tham số;
- fake clock cho phép cố định thời gian;
- dummy object được truyền vào nhưng không được sử dụng.

Test double không nhất thiết phải mô phỏng hoàn chỉnh dependency thật. Giá trị của nó phụ thuộc vào mục tiêu và giới hạn đã biết.

### 1.2. Câu hỏi quyết định

Trước khi chọn, hãy trả lời:
1. Điều gì là đối tượng cần kiểm tra: logic nội bộ, adapter, contract hay toàn hành trình?
2. Lỗi nào test cần có khả năng phát hiện?
3. Những hành vi nào của dependency ảnh hưởng đến kết quả?
4. Có cần kiểm protocol, transaction, concurrency, latency hoặc failure mode thật không?
5. Có thể điều khiển dữ liệu và trạng thái của dependency không?
6. Có thể quan sát đủ request, response, state và side effect không?
7. Dependency thật có ổn định, an toàn, nhanh và sẵn sàng cho test không?
8. Nếu dùng double, có cách nào xác minh double không lệch contract?
9. Phần bằng chứng nào vẫn chưa được kiểm khi thay dependency thật bằng double?

## 2. So sánh phụ thuộc thật và test double

| Tiêu chí | Phụ thuộc thật | Test double |
|---|---|---|
| Mức trung thực | Cao hơn với hành vi thực của dependency được triển khai | Chỉ trung thực trong phạm vi được mô phỏng |
| Tốc độ | Có thể chậm do khởi động, mạng hoặc I/O | Thường nhanh và ít overhead |
| Khả năng điều khiển | Có giới hạn; cần cấu hình hoặc dữ liệu thật | Có thể thiết kế phản hồi, lỗi và trạng thái cụ thể |
| Tính lặp lại | Có thể chịu ảnh hưởng mạng, thời gian, quota và state | Thường dễ lặp lại nếu deterministic |
| Khả năng quan sát | Có thể cần log, trace và metric nhiều thành phần | Có thể ghi lời gọi và kiểm tra tương tác trực tiếp |
| Phạm vi lỗi phát hiện | Lỗi tích hợp, protocol, transaction, cấu hình và hành vi thực | Lỗi logic trong component và cách component tương tác theo kịch bản đã mô phỏng |
| Chi phí vận hành | Cần môi trường, credential, dữ liệu và cleanup | Cần duy trì double và kiểm soát độ lệch |
| Rủi ro chính | Flaky do môi trường, dữ liệu dùng chung, side effect hoặc chi phí | Mô phỏng sai, bỏ sót hành vi thật, test gắn chặt implementation |

Không có lựa chọn nào luôn tốt hơn. Một test double có thể tạo bằng chứng mạnh cho logic được cô lập nhưng yếu cho tích hợp. Một dependency thật có thể phản ánh môi trường gần production hơn nhưng làm test khó lặp và khó điều khiển.

### 2.1. Fidelity: mức độ trung thực

**Fidelity** mô tả mức độ thành phần test đại diện cho dependency thật trong các hành vi liên quan đến mục tiêu.

Một fake repository có thể đủ trung thực cho việc kiểm tra cách service xử lý bản ghi đã lưu, nhưng không mô phỏng:
- SQL syntax;
- transaction isolation;
- unique constraint;
- lock;
- query plan;
- collation;
- driver behavior.

Vì vậy, không nên nói “test repository đã pass” rồi suy ra database thật hoạt động đúng nếu test chỉ dùng fake trong memory.

### 2.2. Controllability và observability

- **Controllability:** khả năng đưa dependency vào trạng thái cần thiết hoặc tạo ra phản hồi/lỗi xác định.
- **Observability:** khả năng nhìn thấy hành vi và kết quả đủ để đánh giá.

Stub thường tăng controllability: có thể yêu cầu provider trả timeout, lỗi xác thực hoặc response cụ thể. Spy tăng observability: có thể kiểm tra request được gửi và số lần gọi.

Dependency thật có thể cho fidelity cao nhưng khó điều khiển lỗi hiếm hoặc trạng thái khó tái hiện. Double giúp điều khiển, nhưng phải xác minh các kịch bản được mô phỏng phù hợp contract.

## 3. Các loại test double

Các tên dưới đây là cách phân loại phổ biến. Một số framework dùng từ mock theo nghĩa rộng để chỉ mọi thành phần thay thế; trong bài này, phân biệt theo vai trò để dễ thiết kế.

### 3.1. Dummy

**Dummy** là đối tượng được truyền vào chỉ để đáp ứng chữ ký hoặc dependency của hàm, nhưng không được dùng trong test.

Ví dụ:
- một logger rỗng khi test logic không liên quan logging;
- một context không được đọc trong nhánh đang kiểm;
- một collaborator bắt buộc bởi constructor nhưng không tham gia hành vi.

Dummy không cung cấp hành vi đáng kể và không nên được dùng để xác minh lời gọi.

### 3.2. Stub

**Stub** cung cấp phản hồi đã định trước để test kiểm soát đường chạy.

Ví dụ stub payment gateway:
- trả về payment success;
- trả về declined;
- trả về timeout;
- trả về response không hợp lệ.

~~~ts
class PaymentGatewayStub {
  constructor(private result: PaymentResult) {}

  async charge(request: ChargeRequest): Promise<PaymentResult> {
    return this.result;
  }
}

const gateway = new PaymentGatewayStub({
  status: "declined",
  reason: "insufficient_funds"
});

const service = new CheckoutService(gateway);
const result = await service.checkout(order);

expect(result.status).toBe("payment_failed");
~~~

Stub giúp kiểm tra cách CheckoutService xử lý response. Nó không chứng minh provider thật sẽ trả đúng response đó hoặc adapter gửi request đúng protocol.

### 3.3. Spy

**Spy** ghi nhận cách một dependency được gọi trong khi có thể vẫn thực thi hành vi thật hoặc chuyển tiếp đến một implementation khác.

Có thể dùng spy để kiểm tra:
- phương thức nào được gọi;
- số lần gọi;
- tham số;
- thứ tự lời gọi;
- exception hoặc kết quả.

Ví dụ:
- xác minh email service chỉ được gọi một lần sau khi booking thành công;
- xác minh không gửi email khi validation fail;
- ghi nhận event publisher được gọi với booking ID chính xác.

Spy hữu ích khi tương tác là một phần của contract. Tránh kiểm tra quá nhiều chi tiết nội bộ không có ý nghĩa với người dùng hoặc requirement, vì test sẽ dễ vỡ khi refactor.

### 3.4. Mock

**Mock** là double được cấu hình với kỳ vọng về tương tác, sau đó xác minh các kỳ vọng đó có được đáp ứng hay không.

Ví dụ:
~~~ts
const publisher = createMock<EventPublisher>();

publisher.expect("publish")
  .once()
  .with({ type: "BookingConfirmed", bookingId: "B-100" });

await bookingService.confirm("B-100");

publisher.verify();
~~~

Mock phù hợp khi việc gọi collaborator là một phần hành vi cần kiểm. Tuy nhiên, test có thể trở nên quá gắn với cách implementation phối hợp các object.

Nếu requirement chỉ yêu cầu người dùng nhận được xác nhận, có thể tốt hơn khi kiểm trạng thái và event ở ranh giới phù hợp thay vì bắt buộc service phải gọi một method nội bộ theo đúng thứ tự không có trong contract.

### 3.5. Fake

**Fake** là implementation đơn giản nhưng có thể hoạt động được, thường dùng để thay dependency thật trong test.

Ví dụ:
- in-memory repository;
- fake clock;
- fake message bus;
- fake filesystem;
- fake cache.

~~~ts
class InMemoryBookingRepository {
  private records = new Map<string, Booking>();

  async save(booking: Booking): Promise<void> {
    this.records.set(booking.id, structuredClone(booking));
  }

  async findById(id: string): Promise<Booking | undefined> {
    const value = this.records.get(id);
    return value ? structuredClone(value) : undefined;
  }
}
~~~

Fake repository cho phép test service nhanh. Nhưng nó không tự mô phỏng transaction, SQL constraint, lock hoặc lỗi mạng của database thật. Cần test khác để kiểm những hành vi đó.

### 3.6. Phân biệt nhanh

| Loại | Vai trò chính | Ví dụ |
|---|---|---|
| Dummy | Đáp ứng dependency nhưng không được dùng | Logger rỗng |
| Stub | Trả phản hồi đã định trước | Provider trả declined |
| Spy | Ghi nhận lời gọi | Đếm số lần gửi email |
| Mock | Xác minh kỳ vọng tương tác | Publisher phải phát event một lần |
| Fake | Implementation thay thế có hành vi đơn giản | Repository trong memory |

Một object có thể kết hợp nhiều vai trò. Điều quan trọng là nhóm biết test đang dựa vào hành vi nào và bằng chứng nào được tạo ra.

## 4. Chọn theo cấp độ và mục tiêu kiểm thử

Chiến lược phổ biến là dùng double ở nơi cần cô lập logic, dùng dependency thật ở nơi cần xác minh tích hợp, và kết hợp ở những tầng cần cả hai.

### 4.1. Unit test

Mục tiêu: kiểm tra một đơn vị logic nhỏ, nhanh, tập trung.

Thường phù hợp với:
- stub để tạo response;
- fake để cung cấp collaborator đơn giản;
- mock/spy khi tương tác là kết quả cần xác minh;
- fake clock để kiểm thời gian.

Ví dụ:
- phí hủy lịch được tính đúng theo policy;
- booking service từ chối slot đã kín;
- timeout payment chuyển trạng thái order sang pending reconciliation.

Unit test không nên khởi động toàn bộ database và message broker nếu mục tiêu chỉ là quy tắc thuần. Nhưng nếu một logic phụ thuộc semantics thực của database, cần test ở tầng khác.

### 4.2. Component hoặc integration test

Mục tiêu: kiểm tra ranh giới giữa một vài thành phần.

Có thể kết hợp:
- service thật với database container;
- adapter thật với HTTP stub server;
- publisher/consumer thật với broker container;
- application component thật với fake clock;
- database thật nhưng payment provider được stub.

Không cần làm mọi dependency thật. Hãy chọn những dependency nằm trong ranh giới đang kiểm.

### 4.3. Contract test

Mục tiêu: xác minh hai bên thống nhất về request, response, schema, protocol và semantics đã cam kết.

Có thể dùng:
- consumer contract;
- provider verification;
- schema validation;
- compatibility test;
- test vector cho protocol.

Contract test giảm rủi ro double hoặc adapter bị lệch so với provider thật. Nó không thay thế toàn bộ end-to-end test, nhưng giúp kiểm tra ranh giới tích hợp với chi phí thấp hơn.

### 4.4. System và end-to-end test

Mục tiêu: kiểm tra hành trình qua nhiều thành phần trong môi trường gần thực tế.

Nên dùng dependency thật cho những phần quan trọng với mục tiêu:
- database engine;
- authentication provider hoặc cấu hình xác thực gần thật;
- message broker;
- service integration;
- cache;
- routing và network path.

Có thể vẫn thay một dịch vụ bên ngoài khó kiểm soát bằng sandbox hoặc stub có contract rõ. Khi đó phải ghi rõ phần nào là thật, phần nào là thay thế và bằng chứng nào chưa có.

### 4.5. Acceptance test

Mục tiêu: xác minh tiêu chí chấp nhận và giá trị nghiệp vụ.

Có thể chạy qua giao diện hoặc API trong môi trường đại diện, dùng dữ liệu được kiểm soát và dependency theo phạm vi acceptance. Người đánh giá cần biết nếu kết quả thanh toán đang dùng sandbox hoặc fake, vì điều đó giới hạn kết luận về thanh toán thật.

## 5. Ma trận chọn real dependency hay test double

Bảng sau là gợi ý quyết định. Cần điều chỉnh theo rủi ro, kiến trúc và khả năng môi trường.

| Dependency | Khi thường dùng double | Khi cần dependency thật |
|---|---|---|
| Database | Kiểm logic service, mapping nghiệp vụ đơn giản | SQL, transaction, constraint, lock, migration, query behavior |
| HTTP API | Kiểm xử lý success/error/timeout theo kịch bản | TLS, auth, protocol, contract, network, provider compatibility |
| Payment provider | Kiểm logic checkout với response kiểm soát | Sandbox payment flow, callback, idempotency, reconciliation |
| Message broker | Kiểm logic xử lý event hoặc nhánh retry | Ordering, ack, redelivery, consumer group, partition |
| Clock | Cố định thời điểm và kiểm boundary | Kiểm đồng bộ clock hoặc timezone của môi trường thật |
| Cache | Kiểm logic cache policy với fake | TTL, eviction, serialization, invalidation và failover |
| Filesystem | Kiểm logic xử lý file bằng temp/fake | Permission, locking, path, encoding và storage integration |
| Email/SMS | Kiểm nội dung và điều kiện gửi bằng stub | Provider sandbox, template rendering và delivery integration |
| Identity provider | Kiểm logic role/claim với token fixture | OIDC/SAML flow, signature, key rotation và callback |
| Search engine | Kiểm logic query builder bằng fake | Query syntax, analyzer, ranking, indexing và refresh behavior |

### 5.1. Quy tắc thực tế

- Nếu dependency là **đối tượng đang kiểm**, thường cần dùng implementation thật hoặc một reference có thẩm quyền.
- Nếu dependency chỉ là **đầu vào để kích hoạt logic**, double có thể phù hợp.
- Nếu test cần kiểm **contract tại ranh giới**, dùng contract test hoặc server/provider thật trong sandbox.
- Nếu test cần kiểm **failure mode hiếm**, double thường hữu ích để điều khiển lỗi.
- Nếu test cần kiểm **tương tác đồng thời hoặc semantics hạ tầng**, cần dependency thật hoặc môi trường có fidelity đủ cao.
- Nếu dependency thật gây chi phí hoặc side effect không an toàn, dùng double ở tầng sớm và một số integration test có kiểm soát.

## 6. Ví dụ: kiểm tra payment flow

Một CheckoutService:
1. xác thực đơn;
2. gọi payment gateway;
3. cập nhật trạng thái;
4. phát event;
5. gửi thông báo.

### 6.1. Unit test với stub

Mục tiêu: kiểm logic xử lý kết quả provider.

Các kịch bản:
- payment success;
- declined;
- timeout;
- response thiếu transaction ID;
- lỗi tạm thời;
- lỗi không retry.

Stub cho phép tạo từng phản hồi mà không cần gọi provider. Expected kiểm:
- order state;
- payment state;
- có/không phát event;
- có/không retry theo policy.

### 6.2. Adapter integration test với HTTP stub server

Mục tiêu: kiểm adapter thực sự tạo request đúng và parse response đúng.

Dùng HTTP server cục bộ có thể:
- nhận request thật từ adapter;
- kiểm method, path, header và body;
- trả status code và payload cụ thể;
- giả lập delay, disconnect hoặc malformed response.

Adapter và HTTP client là thật; server phía provider được điều khiển. Test này phát hiện lỗi serialization, header, mapping và timeout configuration trong adapter. Nó không xác minh provider bên ngoài thật đang hoạt động.

### 6.3. Sandbox integration test

Mục tiêu: xác minh luồng giao tiếp với provider trong môi trường sandbox.

Kiểm:
- credential;
- request/response contract;
- payment intent hoặc transaction;
- webhook callback;
- idempotency;
- refund;
- reconciliation.

Cần dùng merchant/account riêng, dữ liệu test riêng và cleanup theo quy tắc sandbox. Sandbox có thể khác production về tải, fraud rule, settlement và một số trạng thái. Báo cáo phải ghi giới hạn đó.

### 6.4. End-to-end test

Mục tiêu: xác minh người dùng có thể thanh toán và nhận kết quả đúng qua hệ thống.

Môi trường có thể gồm:
- frontend và backend thật;
- database thật;
- queue thật;
- payment sandbox;
- email capture service.

Test cần kiểm cả trạng thái order/payment và thông báo. Nếu provider sandbox không mô phỏng một số tình huống production, cần test bổ sung bằng stub hoặc kiểm tra vận hành phù hợp.

## 7. Ví dụ: database thật hay fake repository?

Giả sử BookingService dùng BookingRepository.

### 7.1. Fake repository cho logic service

Dùng fake để kiểm:
- slot đã kín thì service từ chối;
- booking hợp lệ được lưu;
- trạng thái được chuyển theo quy tắc;
- service xử lý repository trả về không có bản ghi.

Ưu điểm:
- nhanh;
- dữ liệu dễ kiểm soát;
- không phụ thuộc database engine.

Giới hạn:
- fake có thể cho phép lưu hai booking cùng slot;
- fake không có unique constraint;
- không mô phỏng transaction hoặc lock;
- fake có thể trả kết quả khác semantics query thật.

### 7.2. Database thật cho persistence behavior

Dùng database engine thực tế để kiểm:
- schema và migration;
- unique constraint cho slot;
- transaction rollback;
- isolation level;
- concurrent insert/update;
- mapping timestamp;
- index và query behavior;
- constraint và cascade.

Một SQLite in-memory test không nhất thiết đại diện cho PostgreSQL hoặc SQL Server nếu production dùng engine khác. Cần chọn đúng engine khi hành vi đặc thù của engine là rủi ro.

### 7.3. Kết hợp

- Unit test: service + fake repository.
- Repository integration: repository thật + database container.
- Concurrency test: database thật + nhiều request đồng thời.
- System test: application thật + database thật + các dependency cần thiết.

Cách này giữ unit test nhanh nhưng vẫn có bằng chứng ở tầng persistence.

## 8. Ví dụ: fake clock hay thời gian thật?

Thời gian hệ thống làm test khó lặp:
- test chạy vào ngày khác;
- timezone máy khác;
- daylight saving time;
- thời gian chờ dài;
- race quanh thời điểm hết hạn.

### 8.1. Fake clock

Fake clock cho phép cố định hoặc tiến thời gian:
- đặt now ở ngay trước expiry;
- tiến qua thời điểm hết hạn;
- kiểm lịch nhắc;
- xác minh retry delay;
- kiểm token hết hạn.

~~~ts
const clock = new FakeClock("2030-06-30T23:59:59Z");
const service = new CouponService(repository, clock);

const beforeExpiry = await service.isValid("C-100");
expect(beforeExpiry).toBe(true);

clock.advanceBy(2000);

const afterExpiry = await service.isValid("C-100");
expect(afterExpiry).toBe(false);
~~~

Đây là ví dụ minh họa. Cần xác định rõ expiry inclusive/exclusive theo chính sách.

### 8.2. Khi vẫn cần thời gian thật

Cần kiểm:
- đồng bộ clock giữa các node;
- timezone cấu hình của runtime;
- scheduler thực;
- clock skew;
- độ trễ queue;
- hành vi hệ điều hành.

Fake clock không chứng minh NTP, timezone hoặc scheduler production hoạt động đúng. Dùng fake cho logic thời gian và test môi trường thật cho các rủi ro hạ tầng.

## 9. Ví dụ: message broker thật hay fake event bus?

Fake event bus phù hợp để kiểm:
- service phát event đúng loại;
- payload chứa ID cần thiết;
- event chỉ phát sau khi transaction thành công;
- xử lý lỗi khi publisher trả failure.

Broker thật cần thiết để kiểm:
- serialization;
- partition/key;
- consumer group;
- ack;
- retry và redelivery;
- ordering guarantee;
- dead-letter queue;
- offset/commit;
- reconnect và broker outage.

Một fake event bus thường thực hiện publish ngay trong memory, trong khi broker thật có network, persistence và semantics giao nhận. Không thể dùng kết quả fake để kết luận consumer sẽ nhận message đúng trong môi trường phân tán.

## 10. Rủi ro over-mocking và false confidence

**Over-mocking** là thay quá nhiều dependency hoặc kiểm quá chi tiết tương tác nội bộ đến mức test không còn đại diện cho hành vi có ý nghĩa của component.

Dấu hiệu:
- test phải mock gần như mọi method;
- đổi tên method hoặc refactor nội bộ làm hàng loạt test fail dù behavior không đổi;
- test xác minh thứ tự gọi không có trong contract;
- test pass nhưng lỗi tích hợp xuất hiện ở staging;
- fake/mock có logic phức tạp gần bằng sản phẩm;
- không có contract hoặc integration test để kiểm double với dependency thật.

### 10.1. False confidence

Test có thể pass vì:
- mock trả response mà provider thật không bao giờ trả;
- fake repository bỏ qua constraint;
- stub không kiểm header hoặc schema;
- fake queue không mô phỏng redelivery;
- mock clock che lỗi timezone;
- test không kiểm transaction hoặc side effect thật.

Khi đó nhóm có nhiều test pass nhưng thiếu bằng chứng về các ranh giới quan trọng.

### 10.2. Giảm over-mocking

- Mock ở ranh giới bên ngoài hoặc collaborator cần điều khiển.
- Dùng object thật cho logic thuần và value object đơn giản.
- Ưu tiên state/behavior assertion thay vì kiểm mọi lời gọi nội bộ.
- Tạo integration test cho contract quan trọng.
- Giữ double nhỏ, đơn giản và có owner.
- Không xây một fake engine phức tạp để thay thế database nếu mục tiêu là database semantics.
- Review test sau refactor để phân biệt test bảo vệ behavior và test khóa implementation.

## 11. Contract test giúp giữ double đồng bộ với dependency thật

Nếu component dùng stub/fake trong nhiều test, có nguy cơ double mô phỏng sai contract. **Contract testing** kiểm tra các bên thống nhất về giao diện và semantics đã cam kết.

### 11.1. Consumer contract

Consumer mô tả cách nó sử dụng provider:
- endpoint;
- method;
- request fields;
- headers;
- authentication;
- response fields;
- status codes;
- error behavior.

Contract được xác minh với provider hoặc một provider verification environment.

### 11.2. Provider verification

Provider xác minh implementation của mình đáp ứng các contract đã công bố:
- schema;
- status;
- required fields;
- semantics;
- backward compatibility;
- error mapping.

Contract test không chứng minh mọi performance, security hoặc failure mode. Nó tập trung vào cam kết giao tiếp.

### 11.3. Dùng contract để kiểm stub

Một quy trình:
1. Consumer định nghĩa contract.
2. Stub server được tạo từ contract hoặc fixture có version.
3. Unit/adapter test chạy với stub.
4. Provider verification kiểm implementation thật đáp ứng contract.
5. Khi contract đổi, test và double được cập nhật có review.

Như vậy, test double không phải một mô hình tự phát mà được ràng buộc bởi một nguồn contract được chia sẻ.

## 12. Container, sandbox và dịch vụ thật trong môi trường test

### 12.1. Container dependency

Container có thể cung cấp dependency thật với cấu hình tái lập:
- database;
- Redis;
- message broker;
- search engine;
- local object storage emulator nếu phù hợp.

Ưu điểm:
- dùng engine thật;
- dễ tạo môi trường riêng;
- có thể pin version;
- cleanup theo test run.

Giới hạn:
- container không tự bảo đảm cấu hình giống production;
- network và resource limit có thể khác;
- dữ liệu seed cần quản lý;
- startup/readiness cần kiểm;
- test vẫn có thể chia sẻ volume hoặc port ngoài ý muốn.

### 12.2. Sandbox provider

Sandbox hữu ích khi cần kiểm giao tiếp ngoài:
- API payment;
- identity provider;
- email/SMS provider;
- shipping provider.

Cần xem:
- dữ liệu sandbox có reset không;
- credential có quota không;
- webhook có thể cấu hình riêng không;
- sandbox có mô phỏng đủ trạng thái không;
- latency và availability có đại diện production không;
- side effect có thể phát ra bên ngoài không.

### 12.3. Production verification có giới hạn

Một số đặc tính chỉ quan sát được trên production, nhưng kiểm tra phải tuân thủ quy trình release và quyền vận hành:
- smoke test không gây side effect;
- canary;
- synthetic transaction được phê duyệt;
- read-only verification;
- monitoring và trace.

Không dùng production làm sandbox tùy tiện. Nếu test tạo giao dịch hoặc gửi thông báo, cần quy trình kiểm soát và cleanup/đối soát được duyệt.

## 13. Lựa chọn theo loại failure cần phát hiện

Một cách quyết định hữu ích là hỏi: nếu dependency có lỗi, test cần phát hiện loại lỗi nào?

| Failure cần phát hiện | Lựa chọn thường phù hợp | Bằng chứng |
|---|---|---|
| Logic xử lý declined/timeout | Stub | Service chuyển state đúng |
| Adapter tạo request sai | HTTP stub server hoặc contract test | Method/path/header/body đúng |
| Provider đổi schema | Contract/provider verification | Consumer và provider tương thích |
| SQL constraint thiếu | Database thật | Insert vi phạm bị từ chối |
| Transaction không atomic | Database thật | Rollback/state consistency |
| Broker redelivery | Broker thật hoặc môi trường có semantics tương đương | Duplicate được xử lý idempotent |
| Clock boundary | Fake clock | Kết quả trước/sau mốc cố định |
| Clock skew giữa node | Nhiều node/môi trường thật | Timestamp và behavior dưới skew |
| Network disconnect | Fault injection hoặc proxy kiểm soát | Retry, timeout và recovery |
| End-to-end workflow | Nhiều dependency thật hoặc sandbox | State và side effect xuyên hệ thống |

Một test có thể dùng double để tạo failure và một test khác dùng dependency thật để kiểm cơ chế phục hồi. Hai test hỗ trợ nhau.

## 14. Quy trình quyết định và ghi nhận lựa chọn

### 14.1. Các bước

1. **Xác định objective:** test muốn chứng minh điều gì?
2. **Xác định boundary:** dependency nào nằm trong phạm vi cần kiểm?
3. **Liệt kê failure mode:** protocol, state, timing, concurrency, data, availability?
4. **Đánh giá lựa chọn:** real, container, sandbox, stub, fake, mock hoặc kết hợp.
5. **Đánh giá fidelity:** double có mô phỏng đúng hành vi liên quan?
6. **Đánh giá controllability/observability:** có tạo và quan sát được tình huống?
7. **Xác định bằng chứng còn thiếu:** phần nào phải test ở tầng khác?
8. **Thiết kế contract/integration checks:** khi dùng double lặp lại ở nhiều test.
9. **Ghi lý do và giới hạn:** owner, version, environment, cleanup và review.
10. **Xem lại khi thay đổi:** dependency, contract, risk hoặc kiến trúc thay đổi.

### 14.2. Mẫu ghi nhận dependency strategy

~~~yaml
test_scope: checkout-service-unit
objective: Verify order state handling for payment outcomes
dependency:
  name: PaymentGateway
  production_kind: External HTTP provider
  test_strategy: Stub
  double_kind: Stub
  controlled_scenarios:
    - approved
    - declined
    - timeout
  contract_reference: payment-provider-contract-v3
  fidelity_limit:
    - Does not verify provider availability
    - Does not verify real TLS or credential configuration
  complementary_tests:
    - payment-adapter-contract
    - provider-sandbox-integration
owner: checkout-team
review_trigger:
  - Provider contract changes
  - Retry policy changes
~~~

Đây là ví dụ cấu trúc tài liệu, không phải format bắt buộc. Cần ghi đủ để người review hiểu test đang chứng minh điều gì và điều gì chưa được chứng minh.

## 15. Ví dụ xuyên suốt: chọn chiến lược cho hệ thống đặt lịch

### 15.1. Kiến trúc rút gọn

Một ứng dụng đặt lịch gồm:
- Booking API;
- BookingService;
- BookingRepository;
- database;
- PaymentAdapter;
- payment provider;
- event publisher;
- message broker;
- notification worker;
- email provider.

### 15.2. Chiến lược theo tầng

| Tầng test | Thành phần thật | Thành phần thay thế | Mục tiêu |
|---|---|---|---|
| Unit BookingService | Domain objects | Fake repository, fake clock | Quy tắc đặt/hủy lịch |
| Unit Payment handling | CheckoutService | Stub gateway, spy publisher | Xử lý success/failure/timeout |
| Repository integration | Repository và database container | Các dịch vụ ngoài không tham gia | SQL, mapping, constraint, transaction |
| Adapter integration | HTTP client và PaymentAdapter | Local stub server | Request/response, timeout, error mapping |
| Broker integration | Publisher, consumer và broker container | Email provider stub | Serialization, ack, retry, duplicate |
| System test | Booking API, database, broker, worker | Payment sandbox, email capture | Hành trình xuyên thành phần |
| Release verification | Các thành phần theo môi trường release | Chỉ dùng double cho phần được phê duyệt | Readiness, monitoring và business outcome |

### 15.3. Bằng chứng không được suy rộng

- Unit test pass không chứng minh database thật có constraint.
- Repository integration pass không chứng minh payment provider hoạt động.
- Adapter test với stub server không chứng minh credential production đúng.
- Sandbox payment pass không chứng minh settlement production hoàn tất.
- System test dùng email capture không chứng minh email đến inbox người dùng thật.

Mỗi test chỉ hỗ trợ kết luận trong phạm vi dependency và điều kiện đã dùng.

## 16. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách cải thiện |
|---|---|---|
| Mock mọi dependency | Không kiểm được tích hợp và semantics thật | Chọn double theo objective, thêm integration test |
| Dùng dependency thật cho mọi unit test | Chậm, khó lặp và khó cô lập | Dùng double cho logic thuần, giữ test thật ở tầng phù hợp |
| Fake database quá đơn giản | Bỏ sót SQL, transaction và constraint | Chạy database engine thật trong integration test |
| Mock quá nhiều chi tiết nội bộ | Test dễ vỡ khi refactor | Kiểm behavior và contract có ý nghĩa |
| Stub response không hợp contract | Test pass trên tình huống không thể xảy ra | Tạo fixture từ contract và xác minh provider |
| Không kiểm double với provider | Double lệch theo thời gian | Contract/provider verification |
| Dùng sandbox như production | Kết luận quá mức về tải và availability | Ghi giới hạn sandbox, bổ sung test khác |
| Không ghi phần bằng chứng còn thiếu | Người đọc hiểu nhầm phạm vi pass | Báo rõ real/double và test bổ sung |
| Dùng fake clock nhưng không test clock thật | Bỏ sót timezone/skew/scheduler | Bổ sung môi trường kiểm thời gian thật |
| Mock event bus rồi kết luận broker đúng | Bỏ sót ack, ordering và redelivery | Broker integration test |
| Double có logic phức tạp | Tạo thêm một hệ thống cần kiểm | Giữ double nhỏ và tập trung |
| Không quản lý version của double/contract | Kết quả khó tái hiện | Version hóa contract, fixture và test config |

## 17. Bài thực hành: chọn phụ thuộc cho dịch vụ thanh toán

### Bối cảnh

CheckoutService gọi:
- OrderRepository;
- PaymentGateway;
- EventPublisher;
- Clock.

Nhóm cần kiểm bốn mục tiêu:
1. Quy tắc đơn hàng không cho thanh toán khi order đã hủy.
2. PaymentAdapter gửi request đúng và xử lý timeout.
3. Database bảo đảm một payment record cho mỗi idempotency key.
4. Toàn bộ hành trình checkout cập nhật order, payment và event đúng.

### 17.1. Nhiệm vụ

1. Chọn real dependency hoặc double cho từng mục tiêu.
2. Nêu loại double phù hợp và lý do.
3. Liệt kê failure mode mà lựa chọn có thể phát hiện.
4. Ghi phần bằng chứng còn thiếu.
5. Đề xuất contract/integration test bổ sung.
6. Nêu điều kiện cần dùng sandbox thay vì provider production.

### 17.2. Gợi ý đáp án

**Mục tiêu 1 – business rule:**
- Dùng CheckoutService thật, fake repository, stub gateway và fake clock nếu có điều kiện thời gian.
- Kiểm order hủy bị từ chối, không charge và không publish event.
- Không cần provider thật vì mục tiêu là quy tắc service.
- Bằng chứng còn thiếu: database transaction và provider integration.

**Mục tiêu 2 – adapter request/timeout:**
- Dùng PaymentAdapter và HTTP client thật với local stub server.
- Kiểm method, path, header, body, timeout và mapping lỗi.
- Bằng chứng còn thiếu: provider thật, credential, TLS và sandbox semantics.
- Bổ sung contract test.

**Mục tiêu 3 – unique payment record:**
- Dùng database engine thật và repository thật.
- Gửi thao tác đồng thời với cùng idempotency key.
- Xác minh unique constraint và state cuối.
- Fake repository không đủ để chứng minh constraint của database.

**Mục tiêu 4 – end-to-end:**
- Dùng application, database và broker thật trong môi trường test; payment sandbox; email capture.
- Kiểm order/payment state, event và thông báo.
- Ghi giới hạn của sandbox và email capture.
- Không dùng giao dịch production thật nếu không có quy trình được phê duyệt.

### Câu hỏi tự kiểm tra

1. Phụ thuộc thật khác test double ở điểm nào?
2. Vì sao quyết định dùng mock phải bắt đầu từ test objective?
3. Dummy, stub, spy, mock và fake khác nhau như thế nào?
4. Fidelity, controllability và observability có ý nghĩa gì?
5. Khi nào database thật là bắt buộc?
6. Vì sao stub payment provider không chứng minh provider thật hoạt động?
7. Over-mocking có thể làm test khó bảo trì như thế nào?
8. Contract testing giúp giữ double đồng bộ ra sao?
9. Khi nào cần container hoặc sandbox?
10. Vì sao fake clock cần được bổ sung bằng test thời gian thật?
11. Làm sao ghi phần bằng chứng còn thiếu?
12. Một unit test pass có đủ để kết luận release readiness không?

**Định hướng trả lời:** (1) Dependency thật là implementation/dịch vụ thực tế; double là thành phần thay thế có hành vi được kiểm soát. (2) Vì mục tiêu xác định loại failure cần phát hiện và mức fidelity cần thiết. (3) Dummy không dùng; stub trả kết quả định trước; spy ghi nhận lời gọi; mock xác minh kỳ vọng tương tác; fake là implementation đơn giản có thể hoạt động. (4) Mức trung thực, khả năng điều khiển tình huống và khả năng quan sát hành vi. (5) Khi cần kiểm SQL, constraint, transaction, lock, migration hoặc semantics engine. (6) Stub chỉ mô phỏng response, không xác minh provider, credential, TLS hay availability. (7) Nó khóa test vào chi tiết nội bộ và gây fail khi refactor không đổi behavior. (8) Contract được consumer/provider xác minh và có thể làm nguồn cho stub/fixture. (9) Khi cần công nghệ thật hoặc giao tiếp sandbox có kiểm soát. (10) Fake clock kiểm logic; clock thật cần kiểm timezone, scheduler và synchronization. (11) Ghi rõ dependency thật/double, giới hạn và test bổ sung. (12) Không; cần bằng chứng ở các tầng và thuộc tính rủi ro liên quan.

## 18. Checklist lựa chọn phụ thuộc

**Mục tiêu và phạm vi**
- [ ] Test objective được mô tả rõ?
- [ ] Dependency nào nằm trong boundary cần kiểm đã được xác định?
- [ ] Failure mode cần phát hiện được liệt kê?
- [ ] Mức fidelity cần thiết được xác định?

**Lựa chọn và thực thi**
- [ ] Real dependency, container, sandbox hay double được chọn có lý do?
- [ ] Loại double và hành vi mô phỏng được ghi?
- [ ] Double đủ đơn giản và có thể điều khiển?
- [ ] Test quan sát được output, state và side effect cần thiết?
- [ ] Contract hoặc fixture có version và owner?
- [ ] Cleanup, dữ liệu, quota và credential được quản lý?

**Bằng chứng và bảo trì**
- [ ] Giới hạn của double/sandbox được nêu?
- [ ] Test bổ sung với dependency thật đã được xác định?
- [ ] Contract/provider verification được dùng khi cần?
- [ ] Không over-mock chi tiết implementation không thuộc contract?
- [ ] Kết quả không bị suy rộng quá phạm vi đã kiểm?
- [ ] Chiến lược được review khi dependency, contract hoặc risk thay đổi?

---

**Ghi nhớ:** Hãy chọn dependency dựa trên điều test cần chứng minh. Test double giúp cô lập, điều khiển và tái hiện tình huống; dependency thật giúp kiểm protocol, transaction, constraint, concurrency và hành vi tích hợp thực tế. Dummy, stub, spy, mock và fake có vai trò khác nhau; không dùng tên gọi thay cho việc mô tả bằng chứng. Kết hợp unit test nhanh, integration/contract test và system test có chọn lọc. Khi dùng double hoặc sandbox, hãy ghi rõ fidelity và giới hạn, xác minh contract và bổ sung kiểm tra với dependency thật ở nơi rủi ro yêu cầu. **Một test pass chỉ chứng minh hành vi trong phạm vi dependency và điều kiện mà test thực sự sử dụng.**
