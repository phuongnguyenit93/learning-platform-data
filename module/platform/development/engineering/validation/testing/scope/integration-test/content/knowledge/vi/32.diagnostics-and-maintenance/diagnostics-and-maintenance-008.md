# Loại bỏ test trùng hoặc lỗi thời mà không mất bảo vệ quan trọng

## 1. Vấn đề: bộ test lớn không đồng nghĩa với độ tin cậy cao

Một hệ thống đặt hàng có hơn 700 bài kiểm thử. Sau nhiều lần sửa lỗi và mở rộng chức năng, cùng một HTTP request `POST /api/orders` xuất hiện trong 12 test classes. Mỗi test tạo Spring context và PostgreSQL container, dùng fixture gần giống nhau, kiểm tra `201 Created`, đôi khi cùng so `response.status = CONFIRMED`. Pipeline kéo dài hơn, chi phí bảo trì tăng và các thay đổi hợp lệ làm hàng loạt test cùng đỏ.

Đội ngũ muốn xóa những test trùng. Nhưng trong 12 test ấy có thể có:

- Hai test thật sự kiểm tra cùng mapping HTTP và cùng assertion.
- Một test đi qua HTTP nhưng chỉ xác nhận JSON.
- Một test kiểm tra commit PostgreSQL và ràng buộc unique.
- Một test xác minh outbox được ghi atomically cùng đơn hàng.
- Một test phát hiện Kafka consumer xử lý lặp mà không tạo hai shipment.
- Một test kiểm tra người dùng khác tenant không được đọc dữ liệu.
- Một test về lỗi timeout sau khi payment đã authorize, rồi client retry cùng key.

Nhìn chung tất cả có cùng “tạo đơn hàng”, nhưng **không bảo vệ cùng một rủi ro**. Xóa theo tên method, số dòng trùng hoặc độ giống nhau của input sẽ bỏ sót regression nguy hiểm.

Trong chương **Chẩn đoán và bảo trì** của module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**, mục tiêu là học thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài; thực hành JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu nhằm tạo bộ test ổn định trong CI.

**Nguyên tắc của bài:** chỉ được coi một test là bỏ được khi **hành vi và rủi ro mà nó bảo vệ đã được kiểm chứng bằng bằng chứng khác tương đương hoặc mạnh hơn**, hoặc hợp đồng nghiệp vụ đã chính thức không còn áp dụng. Chi phí thực thi là yếu tố tối ưu; nó không tự chứng minh test có thể xóa.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt test trùng thực sự, trùng một phần, kiểm thử bổ trợ và test lỗi thời.
2. Lập ma trận **requirement → risk → scenario → boundary → assertions → evidence**.
3. Đánh giá bằng chứng API, service, PostgreSQL, transaction, outbox, Kafka, provider và security theo từng cấp.
4. Phân biệt assertions yếu “status 2xx” với bằng chứng bền vững về commit và side effect.
5. Phát hiện test lỗi thời do contract thay đổi, fixture cũ, migration hoặc implementation refactor.
6. Sử dụng coverage, mutation testing, fault injection và failure history như tín hiệu bổ sung, không thay thế suy xét nghiệp vụ.
7. Quyết định **giữ, gộp, nâng cấp, chuyển cấp độ, thay thế rồi xóa, hoặc xóa có giải thích**.
8. Tránh làm mất regression guard khi chuyển test full integration thành unit/slice test.
9. Kiểm chứng test thay thế đã được discover, đã chạy thật trong CI, và có đủ assertion.
10. Quản trị việc dọn test có thể rollback, đo hiệu quả và không ngụy tạo test suite xanh.

## 2. “Trùng” có nhiều mức khác nhau

| Tình huống | Ví dụ | Nhận định |
|---|---|---|
| Trùng nguyên văn | Hai test cùng HTTP request, same fixture, same response assertions, cùng scope | Có thể gộp/xóa nếu không khác môi trường |
| Trùng mục tiêu nhưng khác dữ liệu | 5 test quantity âm/0/quá lớn đều dự kiến 422 | Có thể parameterize, không bỏ các lớp biên quan trọng |
| Trùng một phần | Cùng POST nhưng một test check DB commit, một check JSON | Không trùng bằng chứng |
| Khác rủi ro cùng workflow | Happy path và concurrent idempotency | Cần giữ |
| Khác boundary | Repository test và HTTP–DB test | Tối thiểu cần đánh giá riêng |
| Khác failure window | Rollback trước commit và lost response sau commit | Cần giữ nếu contract quan trọng |
| Khác provider behavior | WireMock 503 trước xử lý và 503 sau authorization | Hai kết quả nghiệp vụ khác |
| Test lỗi thời | Assert response field đã bị contract chính thức loại bỏ | Cần xem version/consumer còn hỗ trợ |
| Test không còn chạy | `@Disabled`, class không được test task discover | Không tạo bằng chứng bảo vệ dù source tồn tại |
| Test có false green | Assert query đếm row cũ, không filter test ID | Cần sửa trước khi dùng làm test thay thế |

**Giống mã nguồn không nhất thiết giống ý nghĩa**. **Khác mã nguồn không nhất thiết khác coverage**. Đánh giá sự dư thừa dựa trên hợp đồng quan sát được, failure mode và nguồn bằng chứng.

### Một test có thể bảo vệ nhiều rủi ro

Một full integration test đi qua HTTP, database và outbox có thể cùng xác nhận validation, mapping, transaction và event contract. Nếu gộp nhiều tests vào một test khổng lồ, khi nó fail tại HTTP 400, các assertions ở DB/Kafka có thể không chạy; report mất khả năng định vị lỗi. Tối ưu số test cần giữ **tính độc lập của các tín hiệu** và khả năng chẩn đoán.

## 3. Mô hình bảo vệ: test là bằng chứng chống lại loại regression nào?

Hãy mô tả mỗi test theo năm chiều:

1. **Contract:** điều kiện Given/When/Then và kỳ vọng của người dùng hoặc consumer.
2. **Failure mode:** lỗi cụ thể test sẽ phát hiện, ví dụ transaction chỉ ghi nửa dữ liệu.
3. **Boundary thật:** HTTP socket, Spring controller, service, PostgreSQL, Kafka, external HTTP stub.
4. **Oracle/assertions:** expected được xác định độc lập với production implementation.
5. **Isolation/CI:** fixture và dependencies đủ thật, test có được chạy thường xuyên và ổn định không?

Một mẫu ngắn:

```text
Test ID: OrderCreationIT.createsOrderWithOutbox
Requirement: ORD-CREATE-001
Risk: API 201 nhưng outbox không commit cùng order
Input class: valid quantity, authenticated tenant, sufficient stock
Boundary: HTTP RANDOM_PORT -> service -> PostgreSQL (Testcontainers)
Oracle: response.orderId matches order row; one outbox event;
        amount equals fixture price * quantity
Failure modes: wrong JSON mapping, missing DB commit, missing outbox,
               duplicate outbox
Non-goals: Kafka consumer processing, real payment provider semantics
CI task: integrationTest
```

Nếu hai test có cùng toàn bộ mô tả trên, có thể tồn tại một phương án thay thế an toàn. Nếu một test có thêm boundary hoặc failure mode, không được coi là duplicate chỉ vì body request giống.

## 4. Ma trận truy vết rủi ro và bằng chứng

Một ví dụ cho chức năng checkout:

| Rủi ro | HTTP response | DB commit | Outbox/Kafka | Provider/consumer | Guard đề xuất |
|---|---|---|---|---|---|
| Validation sai quantity | 422/code rõ | Không order mới | Không outbox | Không payment | HTTP negative integration |
| Tính tổng sai | Total đúng | Amount đúng | Payload đúng nếu cần | — | Domain oracle + một HTTP–DB test |
| Trả 201 trước commit | 201 | Đọc row đã commit | Intent durable | — | HTTP RANDOM_PORT + JDBC |
| Commit order thiếu outbox | Có thể 201 | Order tồn tại | Outbox thiếu | Consumer không nhận | DB transaction/outbox IT |
| Idempotency trùng request | Replay semantics | Một order | Một logical event | Một authorization | Concurrent HTTP/DB/provider IT |
| Cross-tenant data leak | 403/404 | Row tenant khác không bị sửa | Không event | Không effect | Security integration |
| Event schema sai | HTTP không nói gì | Outbox có payload | Consumer deserialize lỗi | Không projection | Kafka contract/consumer IT |
| Kafka replay double effect | HTTP đã xong | Order đúng | Event redelivery | Projection double | Consumer/inbox IT |
| Payment response mất | 502/unknown | State có thể đã commit | Reconcile intent | Ledger authorization tồn tại | Provider fault-injection IT |
| Rollback một phần | 5xx/error contract | Không partial writes | Không orphan outbox | Theo compensation policy | Transaction failure IT |

Khi chuẩn bị xóa test, hãy hỏi **ô nào của ma trận trở thành không được bảo vệ**. Không gộp các cột “DB commit” và “Kafka processed”: chúng là hai completion boundaries khác nhau.

### Ba mức nguồn bằng chứng

- **Invocation evidence:** Mockito `verify(adapter)` chứng minh lời gọi nội bộ đã xảy ra.
- **Transport evidence:** WireMock nhận HTTP, Kafka broker nhận record; không bảo đảm business effect hoàn tất.
- **Business effect evidence:** PostgreSQL row đã commit, provider ledger hoặc consumer projection được cập nhật đúng.

Không được thay test `Kafka consumer ghi projection` bằng test `verify(kafkaTemplate).send` rồi tuyên bố cùng khả năng bảo vệ. Hai bằng chứng khác hẳn.

## 5. Kiểm kê trước khi gộp hoặc xóa test

Mỗi test cần một record kiểm kê tối thiểu:

| Trường | Tác dụng |
|---|---|
| Test class/method và CI task | Biết test tồn tại và thực sự được chạy |
| Module/chapter/product feature | Chủ sở hữu và phạm vi |
| Requirement/bug ticket ID | Lý do test được viết |
| Given/When/Then | Ý định của scenario |
| Assertion oracle | Expected value có độc lập không |
| Boundaries thật vs mock | Test bảo vệ integration nào |
| Failure mode | Test có thể bắt loại regression nào |
| Test data/fixture scope | Có collision hoặc phụ thuộc thứ tự không |
| Historical failures | Test từng phát hiện regression thật chưa |
| Runtime median/p95 | Chi phí chạy |
| Flake/skip/quarantine status | Độ tin cậy của kết quả |
| Replacement candidate | Ai đang giữ cùng guard |
| Owner và quyết định | Trách nhiệm thay đổi |

**Không cần đọc mọi file trong repository để bắt đầu:** inventory có thể được tạo bằng báo cáo test, source index, review của người sở hữu tính năng và telemetry CI trong workflow chuyên môn. Trong bài học này, các ví dụ là minh họa phương pháp, không phải yêu cầu chạy công cụ trên module đang soạn.

### Thế nào là cùng “logical scenario”?

Hai test cùng HTTP POST nhưng khác role, tenant, idempotency key, transaction failure window hoặc timing không nhất thiết cùng scenario. Ngược lại, hai class tên khác nhau có cùng fixture/expected và cùng loại test-double có thể trùng.

## 6. Đặt giả thuyết trùng thay vì kết luận từ tên

Ví dụ có các test:

```text
OrderControllerTest.shouldReturn201ForValidRequest
OrderApiIT.shouldCreateOrder
OrderPersistenceIT.shouldPersistOrderAndOutbox
CheckoutRetryIT.shouldReturnSameOrderForSameKey
OrderEventConsumerIT.shouldApplyEventOnce
```

Không xóa 4 test cuối chỉ vì test đầu đã tạo order. Muốn đánh giá trùng, so:

1. Có cùng đường đi code tới cùng integration boundary không?
2. Test nào bị fail nếu bỏ mapper JSON, nếu bỏ SQL insert, nếu bỏ outbox?
3. Assertion nào phân biệt lỗi trả response với lỗi commit?
4. Có failure windows hoặc concurrency behaviors nào chỉ một test kiểm tra?
5. Test có dùng mock adapter khiến một boundary trở thành giả lập không?
6. Có test nào chỉ là legacy snapshot của contract đã hết hiệu lực?

Kết luận có thể là: giữ một kiểm tra mapping controller nhỏ, giữ một HTTP–DB–outbox test mạnh, và giữ hai test retry/consumer riêng. Không có luật bắt buộc mọi feature có đúng một test.

## 7. Vì sao coverage phần trăm không đủ để quyết định xóa?

Statement/line/branch coverage đo code có được thực thi, nhưng không biết assertions có đúng, boundary có thật hay không.

Ví dụ hai test cùng thực thi phương thức:

```java
@Transactional
public Order create(CreateOrderCommand cmd) {
    Order order = orderRepository.save(buildOrder(cmd));
    outboxRepository.save(buildEvent(order));
    return order;
}
```

- Test A chỉ assert `order != null` sau khi gọi service mock repository.
- Test B gọi HTTP server thật, đọc PostgreSQL sau commit và kiểm tra outbox row.

Cùng cover các dòng code trong một số cách đo; **B bảo vệ transaction boundary mà A không có**. Branch coverage cao vẫn bỏ sót duplicate effects, lost response, database constraints, wire-format incompatibilities.

### Chỉ số coverage hữu ích khi biết giới hạn

| Chỉ số | Tín hiệu | Không chứng minh |
|---|---|---|
| Line coverage | Code nào được chạy | Assertions có phát hiện lỗi |
| Branch coverage | Nhánh nào được đi qua | Interleaving/failure window đúng |
| API endpoint coverage | Route nào có test | DB/provider effects đúng |
| Contract scenario coverage | Requirement conditions có test | Test có chạy/đủ ổn định |
| Mutation score | Một số thay đổi nhân tạo bị bắt | Mọi lỗi thực tế sẽ bị bắt |
| Fault injection | Behavior khi một loại lỗi xảy ra | Đã bao quát mọi lỗi phân tán |
| Historical bug detection | Test từng bắt regression | Test còn phù hợp với contract mới |

**Coverage bằng không** ở một boundary quan trọng là cảnh báo. **Coverage cao** không phải giấy phép tự động xóa test.

## 8. Mutation testing hỗ trợ phát hiện test yếu

Mutation testing thay đổi nhỏ code (ví dụ đổi dấu so sánh, bỏ lời gọi, đổi return value) rồi chạy test. Nếu mutation làm test fail, nó được gọi là *killed* trong phạm vi công cụ; nếu vẫn pass, nó có thể *survive*.

Ví dụ:

```java
if (quantity <= 0) {
    throw new InvalidQuantityException();
}
```

Mutant đổi `<=` thành `<`. Nếu suite chỉ test quantity -1 mà không test 0, mutant có thể survive.

### Dùng vào quyết định xóa thế nào?

1. Xác định mutations gắn requirement/failure modes quan trọng.
2. Chạy candidate suite trước và sau khi bỏ test.
3. Nếu mutation từng bị bắt giờ survive, **chưa có bằng chứng thay thế**; giữ test hoặc bổ sung assertion.
4. Đánh giá survived mutants: một số là tương đương hoặc không thể quan sát, không phải lúc nào cũng là bug.
5. Mutation tools chủ yếu thao tác code trong process; không tự mô phỏng partition, crash sau commit hoặc Kafka redelivery.

Một test kiểm tra rollback cross-service có thể ít làm thay đổi mutation score nhưng vẫn cực kỳ quan trọng. **Mutation score là chỉ báo phụ trợ, không phải oracle duy nhất để xóa integration test**.

## 9. Fault injection quan trọng hơn khi rủi ro ở boundary

Một test liên quan transaction hoặc resilience có thể không khác happy path ở input, nhưng khác ở **điểm tạo lỗi**.

| Điểm tạo lỗi | Điều test cần chứng minh |
|---|---|
| Sau insert order, trước commit outbox | Cả order và outbox rollback |
| Sau DB commit, trước HTTP response | Retry không tạo order thứ hai |
| Sau provider authorize, trước response | Reconcile cùng idempotency key |
| Sau Kafka ACK, trước outbox mark published | Republish có thể xảy ra nhưng consumer idempotent |
| Sau consumer DB commit, trước offset commit | Redelivery không nhân projection |
| Khi migration áp schema mới | Older data + new code vẫn tương thích theo rollout |
| Khi authentication/tenant lookup fail | Không lộ/mutate dữ liệu ngoài quyền |

Không thay toàn bộ các test này bằng một test `returns 500 when dependency fails`. Lỗi “dependency failed” không đủ mô tả outcome đã commit hay chưa.

### Dùng latch/barrier thay cho timing ngẫu nhiên

Nếu cần chặn tại failure point, dùng test seam, transaction callback, Toxiproxy hoặc fake provider có trạng thái; không dùng `Thread.sleep(200)` rồi hy vọng đúng failure window. Test bị xóa có thể đang là bằng chứng duy nhất cho một interleaving khó tái hiện.

## 10. Test lỗi thời là gì?

Một test có thể lỗi thời khi:

- Yêu cầu nghiệp vụ đã thay đổi và được xác nhận.
- Endpoint/version cũ đã chính thức ngừng hỗ trợ, không còn consumer.
- Database column hoặc event schema cũ đã được migrate và hết compatibility window.
- Test phụ thuộc behavior thư viện/implementation không còn là contract.
- Test fixture không còn phù hợp với domain model/validation.
- Assertions dựa vào trạng thái ngẫu nhiên, timezone mặc định, thứ tự rows hay message offsets.
- Test từng kiểm tra workaround cho bug của dependency mà version mới đã loại bỏ, **và** không còn nguy cơ tương tự.
- Test bị `@Disabled` lâu ngày, hoặc source không được task nào discover; đây còn là vấn đề hiệu lực bảo vệ.

**Không phải cứ test đỏ sau refactor là lỗi thời.** Test đỏ có thể là test tốt nhất phát hiện regression. Trước khi sửa/xóa, xác định contract mới bằng product/consumer evidence, không lấy kết quả build mong muốn làm căn cứ.

## 11. Phân biệt thay đổi contract và thay đổi implementation

### Implementation refactor

Thay repository từ JPA sang JDBC nhưng API, transaction và event contract giữ nguyên. Test tích hợp ở API–DB boundary thường phải tiếp tục pass. Nếu test phụ thuộc `verify(entityManager.persist)`, nó có thể lỗi thời vì bám implementation. Nên giữ một guard behavioral mạnh hơn rồi bỏ assertion về lời gọi nội bộ.

### Contract change

API chuyển từ `201 Created` đồng bộ sang `202 Accepted` và trả `operationId`; worker ghi order bất đồng bộ. Test cũ assert DB row có ngay sau response sẽ fail **đúng theo contract mới** nếu thay đổi được phê duyệt. Nhưng xóa nó ngay sẽ làm mất guard cho durable enqueue và final completion.

Thay thế bằng:
- `202` + operation ID và durable job/outbox intent.
- Poll operation status tới terminal state theo deadline.
- Readback DB state, projection và side effects được contract mới cam kết.
- Assert error paths và idempotency như trước.

Chỉ sau đó mới xóa test cũ. **Thay đổi semantics cần test thay thế, không chỉ xóa assertion làm đỏ.**

## 12. Compatibility window: đừng xóa test của client vẫn tồn tại

Một API `v1` có thể bị đánh dấu deprecated nhưng vẫn phục vụ mobile app hoặc partner chưa upgrade. Test `v1` không lỗi thời chỉ vì codebase đã có `v2`.

### Checklist để kết thúc compatibility

- Có quyết định ngừng hỗ trợ được phê duyệt?
- Client/consumer inventory và usage metrics xác nhận không còn consumer bắt buộc?
- Event schema old-version consumer còn triển khai hay replay từ retention không?
- Database migration có rollback/dual-read/write period không?
- Các integration tests cũ có thuộc supported LTS/maintenance branch không?
- Phạm vi đề xuất xóa test là nhánh hiện tại hay mọi release lines?

Với Kafka, một consumer mới có thể vẫn cần đọc event schema cũ được giữ trong topic/DLT hoặc event store. Xóa contract test cũ vì producer không phát version đó nữa có thể phá replay.

## 13. Flaky test không đồng nghĩa test thừa

Một test đôi khi fail do shared fixture, polling sai thời điểm, external time hoặc test cleanup race. Nó có thể là **test rất quan trọng** đang bắt một race thực tế.

| Triệu chứng | Cần điều tra | Không nên làm |
|---|---|---|
| Fail khi chạy parallel | Shared state, DB locks, WireMock journal | Xóa chỉ vì “flake” |
| Kafka test timeout | Listener assignment, consumer lag, DLT | Tăng sleep vô hạn |
| HTTP/DB mismatch ngẫu nhiên | Response trước commit, replica lag | Xóa assertion readback |
| Test fail trên CI timezone khác | Implicit ZoneId/clock | Bỏ các date boundaries |
| Test retry lại pass | Race hoặc infrastructure transient | Coi lần chạy đầu vô giá trị |
| Test luôn bị skip | Discovery/filter/tag config | Tính test vào coverage đang có |

### Cách xử lý flaky test

1. Lưu failure evidence, request ID, source state và CI attempt.
2. Phân loại product bug vs harness/environment issue.
3. Sửa fixture/readiness/assertions, không làm yếu oracle.
4. Nếu cần quarantine tạm thời, có owner, issue, deadline, vẫn chạy ở suite quan sát phù hợp.
5. Đừng tuyên bố feature được bảo vệ bởi test bị loại khỏi required CI gate.

**Quarantine không phải xóa rủi ro.** Nó chỉ thay cách xử lý signal trong thời gian hữu hạn.

## 14. False green: test tồn tại nhưng chẳng bắt được lỗi

Ví dụ:

```java
@Test
void createsOrder() {
    service.create(command);
    assertThat(orderRepository.count()).isPositive();
}
```

Nếu database đã có orders từ trước, test pass dù request không tạo row nào.

Một test tương tự có thể kiểm tra response 201 nhưng không xác minh body/DB; cũng dễ false green khi controller trả hard-coded response.

### Cách làm có bằng chứng hơn

- Sinh `operationId`/`tenantId` duy nhất cho test.
- Xác minh một row tương ứng chính ID của request.
- Kiểm tra giá trị domain, không chỉ “row tồn tại”.
- Với commit, dùng fresh JDBC readback sau HTTP response.
- Với outbox, query theo `aggregateId`/`eventId`.
- Với provider, phân biệt request journal và ledger state.
- Với async, đợi terminal condition, không đoán bằng sleep.

Khi một test yếu trùng một test mạnh, có thể **nâng cấp hoặc bỏ test yếu** nếu đã chắc rằng test mạnh bảo vệ cùng requirement và được chạy trong required CI scope. Không giả định test mạnh có đủ oracle chỉ vì dài hơn.

## 15. Hệ phân cấp test: thay đổi cấp độ không được làm mất boundary

| Cấp kiểm thử | Giá trị nhanh/độc lập | Điều thường chưa chứng minh |
|---|---|---|
| Pure unit | Algorithm, branch, domain invariant | Spring wiring, serialization, DB/HTTP |
| Controller slice `@WebMvcTest` | Routing, validation, JSON/error mapping | DB transaction, Kafka, provider |
| Persistence slice `@DataJpaTest` + PostgreSQL | ORM/SQL/constraint mapping | HTTP layer, event consumer |
| Service integration | Spring bean wiring, DB transaction | Real HTTP server nếu không RANDOM_PORT |
| Full HTTP–DB IT | Request tới server thật, DB commit | Broker/provider khi được mock |
| HTTP–DB–Kafka IT | Messaging và consumer projection | Provider production behavior |
| Contract test | Schema/wire compatibility | Full business workflow/side effects |
| Staging E2E | Deployed integration và real infrastructure hơn | Các crash windows có kiểm soát |

**Không tự động nâng hoặc hạ cấp tất cả.** Chiến lược thường hiệu quả là nhiều unit/slice tests rẻ cho edge cases, ít nhưng có chủ đích full integration tests cho các critical boundaries.

### Ví dụ lựa chọn đúng

Có 15 tests kiểm tra validation trường `quantity` bằng full Spring Boot context + PostgreSQL, nhưng validation chỉ ở DTO/HTTP mapping. Có thể chuyển phần lớn thành `@WebMvcTest` hoặc parameterized test, **giữ** một full integration negative case để chứng minh validation fail không gây DB/outbox/provider side effect.

Đây là giảm runtime và redundancy nhưng vẫn bảo vệ integration safety.

## 16. Test tối ưu không phải test nhồi nhiều assertion tùy ý

Một phương án sai khi dọn:

```java
@Test
void everythingWorks() {
    // Create order
    // Reject invalid quantity
    // Retry payment
    // Publish Kafka event
    // Cancel order
    // Verify security
}
```

Nếu assertion đầu tiên fail, phần còn lại không được chạy; setup/cleanup phức tạp, failure khó định vị. Test quá lớn còn có thể cần phụ thuộc thứ tự và state, làm giảm cô lập.

### Mẫu chia hợp lý

- Một test cho happy path xuyên HTTP–DB–outbox.
- Một nhóm parameterized validation tests nhanh.
- Một test security cross-tenant negative.
- Một test idempotency cạnh tranh đồng thời.
- Một test Kafka consumer idempotency/replay.
- Một test payment outcome unknown + recovery.
- Một test transaction rollback ở failure window quan trọng.

“Ít test hơn” không phải đích cuối; **ít công việc trùng lặp hơn nhưng giữ những bằng chứng độc lập quan trọng** mới là mục tiêu.

## 17. Parameterized tests: gộp lặp có chủ đích

Nếu các test chỉ khác dữ liệu đầu vào, parameterization có thể giúp rõ coverage. Ví dụ kiểm tra validation `quantity`:

```java
@ParameterizedTest(name = "quantity={0} rejected")
@ValueSource(ints = {-10, -1, 0})
void rejectsNonPositiveQuantity(int quantity) {
    CreateOrderRequest request =
        new CreateOrderRequest("P-100", quantity);

    assertThatThrownBy(
        () -> validator.validate(request)
    ).isInstanceOf(InvalidQuantityException.class);
}
```

Đây là **unit/domain validation** minh họa; nếu validation xảy ra ở controller/Jakarta Bean Validation, test đúng cấp có thể dùng `MockMvc` và assert 400/422 theo contract.

### Đừng parameterize bằng cách bỏ mất edge cases

| Input | Phân lớp tương đương | Lý do giữ |
|---|---|---|
| -1 | Negative boundary | Invalid quantity |
| 0 | Exact lower boundary | Bắt mutation `<=` thành `<` |
| 1 | Minimum valid | Chứng minh không reject quá rộng |
| Max allowed | Upper boundary | Limit semantics |
| Max+1 | Outside upper boundary | Reject exceed limit |
| Non-numeric JSON | Parsing error | HTTP binding, không chỉ domain validation |

Nếu hai tests -1 và -10 cùng một equivalence class, có thể gộp bớt; nhưng 0 thường là boundary riêng đáng giữ. Đừng xóa ngay các cases để đạt “ít methods”.

### Ưu điểm của JUnit parameterized naming

Tên mỗi invocation chứa tham số giúp CI report xác định case fail. Nếu dùng một loop trong một `@Test`, assertion fail ở phần tử đầu có thể ngăn chạy các giá trị còn lại. Parameterized invocation thường giữ reporting và isolation tốt hơn.

## 18. Table-driven contract cases và giới hạn

Một bảng Given/When/Then là cách tốt để thấy trùng logic:

| Scenario | Given | When | Then | Boundary |
|---|---|---|---|---|
| V1 | Quantity -1 | POST order | 422 + no side effect | HTTP + DB |
| V2 | Quantity 0 | POST order | 422 + no side effect | HTTP + DB |
| V3 | Quantity 1 | POST order | 201 + committed row | HTTP + DB |
| A1 | Wrong tenant | GET order | 403/404 + no leak | Security |
| R1 | Same key, same payload | Retry POST | Same business result | HTTP + DB |
| R2 | Same key, different payload | Retry POST | 409, unchanged order | HTTP + DB |
| E1 | Duplicate eventId | Kafka replay | One projection effect | Kafka + DB |

Có thể gộp V1/V2 ở cấp validation nhanh; nhưng V2 đặc biệt bắt zero boundary. A1, R1, R2 và E1 không phải duplicates vì business risks khác nhau dù chia sẻ order fixture.

## 19. Ví dụ: inventory thực tế trước và sau dọn

Giả sử đội ngũ có 10 tests:

| ID | Loại | Assertion hiện tại | Quyết định |
|---|---|---|---|
| T1 | Controller slice | Valid order → 201 + JSON | Giữ hoặc gộp validation mapping |
| T2 | Controller slice | Same request → 201 + JSON | Xóa sau kiểm tra T1 thật sự tương đương |
| T3 | HTTP full context | 201 only | Nâng cấp hoặc bỏ khi T4 thay thế |
| T4 | HTTP + PostgreSQL | 201 + order commit | Giữ |
| T5 | HTTP + PostgreSQL | 201 + outbox atomically | Gộp có chủ đích vào T4 hoặc giữ riêng failure signal |
| T6 | HTTP | Quantity -1 → 422 | Parameterize với T7, giữ negative side-effect check ở IT |
| T7 | HTTP | Quantity 0 → 422 | Parameterize, giữ zero boundary |
| T8 | Kafka IT | Duplicate event replay | Giữ |
| T9 | Payment IT | Lost response, retry | Giữ |
| T10 | Legacy v1 contract | Old field required | Xem compatibility window trước khi xóa |

**Không được kết luận đã giảm từ 10 còn 4 chỉ vì ít tên hơn.** Khi gộp T4/T5, phải bảo đảm assertions về order + outbox trong một transaction vẫn chạy trên PostgreSQL thật. Nếu gộp không giữ test lỗi rollback trước commit, cần thêm test cho failure window.

### Kế hoạch thay thế

```text
Current:
  T1 + T2 (duplicate mapping)
  T3 (weak happy path)
  T4 (committed order)
  T5 (committed outbox)

Target:
  T1 mapping test
  T4+T5 HTTP -> PostgreSQL order and outbox test
  T_transactionRollback test (if not covered elsewhere)

Delete:
  T2 after equivalence confirmed
  T3 only after strong T4+T5 passes in required CI
```

Chi phí test giảm, nhưng protection của rollback/outbox không được hy sinh.

## 20. Spring Boot: test context trùng có chi phí nhưng cũng là bằng chứng wiring

Hai `@SpringBootTest` classes cùng test validation có thể lặp context. Đổi một thành `@WebMvcTest` có thể tiết kiệm thời gian, nhưng hãy nhớ:

- Slice test có thể dùng mocked services/repositories.
- Spring Security filter, Jackson modules và exception advice chỉ hiện diện theo cấu hình slice.
- `@SpringBootTest(webEnvironment=RANDOM_PORT)` mới chứng minh request tới server HTTP thật.
- Full context có thể bắt bean wiring, migration startup và configuration bugs mà slice không bắt.
- Spring context cache giúp cùng cấu hình dùng lại context trong JVM; xóa test không chắc giảm startup nếu context đã được cache.

Đánh giá runtime theo **setup + test body + teardown**, không lấy annotation làm proxy cho chi phí.

### Không dùng `@DirtiesContext` chỉ để làm mọi test độc lập

Nếu các tests cần reset static/global mutable state thì việc dirty context có thể che thiết kế fixture kém và tăng startup. Sửa root cause hoặc cô lập riêng những tests mutate context; không tăng tốc bằng xóa một test đang bắt pollution hợp lệ.

## 21. PostgreSQL Testcontainers: bằng chứng khi thay test persistence

Ví dụ minh họa một integration test dùng database thật; schema `orders` và `outbox_event` do migration của ứng dụng tạo.

```java
@Testcontainers
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class OrderCommitEvidenceIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("order_it");

    @DynamicPropertySource
    static void database(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.datasource.url", postgres::getJdbcUrl
        );
        registry.add(
            "spring.datasource.username", postgres::getUsername
        );
        registry.add(
            "spring.datasource.password", postgres::getPassword
        );
    }

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;
    @Autowired ObjectMapper mapper;

    @Test
    void createOrder_commitsOrderAndOutboxTogether()
            throws Exception {

        UUID operationId = UUID.randomUUID();
        HttpHeaders headers = authenticatedHeaders();
        headers.set(
            "Idempotency-Key", operationId.toString()
        );

        ResponseEntity<String> response = http.exchange(
            "/api/orders",
            HttpMethod.POST,
            new HttpEntity<>(
                """
                {"productId":"P-100","quantity":2}
                """,
                headers
            ),
            String.class
        );

        assertThat(response.getStatusCode())
            .isEqualTo(HttpStatus.CREATED);

        JsonNode body =
            mapper.readTree(response.getBody());
        UUID orderId = UUID.fromString(
            body.path("orderId").asText()
        );

        Map<String, Object> row = jdbc.queryForMap(
            """
            SELECT order_id, quantity, total_amount, status
            FROM orders
            WHERE order_id = ?
            """,
            orderId
        );

        assertThat(row.get("order_id")).isEqualTo(orderId);
        assertThat(row.get("quantity")).isEqualTo(2);
        assertThat((BigDecimal) row.get("total_amount"))
            .isEqualByComparingTo("250000.00");

        Long events = jdbc.queryForObject(
            """
            SELECT COUNT(*) FROM outbox_event
            WHERE aggregate_id = ?
              AND event_type = 'OrderCreated'
            """,
            Long.class,
            orderId
        );

        assertThat(events).isEqualTo(1L);
    }
}
```

**Giả định của ví dụ:** controller, security fixture `authenticatedHeaders()`, DTO, PostgreSQL schema, product price fixture và migration tồn tại trong ứng dụng học tập. Đây không phải một source file hoàn chỉnh có thể build độc lập. `TestRestTemplate` khi gọi endpoint xác thực cần token/cookie test hợp lệ, không được giả định bất kỳ client nào cũng tự có quyền.

### Nó bảo vệ điều gì?

- HTTP contract tối thiểu, mapping `orderId`.
- Service/repository thật chạy trong Spring context.
- Row đã commit có giá trị mong đợi.
- Outbox có một intent cho đúng order.

### Nó chưa bảo vệ điều gì?

- Kafka broker đã nhận event.
- Consumer đã xử lý/persist projection.
- Payment authorization thực tế.
- Rollback nếu insert outbox fail.
- Duplicate request race hoặc cross-tenant authorization.

Nếu test cũ bao phủ một trong các điểm sau, không được coi nó bị thay thế bởi ví dụ trên.

## 22. Assertion mạnh cần oracle độc lập

Đối chiếu `response.total` và `db.total` là cần thiết, nhưng chưa đủ. Nếu cả service và DB cùng ghi tổng sai `200000`, chúng có thể “đồng nhất nhưng đều sai”.

Cần fixture với unit price biết trước và expected tính độc lập:

```java
BigDecimal expectedTotal =
    new BigDecimal("125000.00")
        .multiply(new BigDecimal("2"));

assertThat(responseTotal)
    .isEqualByComparingTo(expectedTotal);

assertThat(databaseTotal)
    .isEqualByComparingTo(expectedTotal);
```

Dữ liệu expected không được lấy qua cùng production pricing implementation đang kiểm tra nếu mục tiêu là phát hiện lỗi tính giá. Với discount/tax phức tạp, xây bảng oracle có business examples được phê duyệt; không sao chép thuật toán production sang test rồi tự gọi đó là independent.

### So sánh đúng semantics

- BigDecimal: dùng `isEqualByComparingTo` nếu contract không yêu cầu scale cụ thể.
- Timestamps: so `Instant` và precision phù hợp DB, không so local display string.
- JSON objects: field order thường không có ý nghĩa, dùng `JsonNode` hoặc JSONPath.
- Events: dùng `eventId`/schema/semantic values; Kafka record offset có thể thay đổi theo replay.
- Rows: filter đúng operation/tenant, không query “latest row”.

Một test có nhiều assertions nhưng oracle yếu vẫn không xứng đáng thay thế test có bằng chứng độc lập.

## 23. Database rollback test không được mất khi gộp happy path

Một happy-path test order + outbox commit không đủ phát hiện lỗi partial write khi insert outbox ném exception. Nếu hệ thống cam kết atomicity, cần kịch bản riêng:

```text
Given:
  unique operationId K
  product inventory prepared and committed

When:
  Inject failure after order insert, before outbox commit

Then:
  response follows failure contract
  orders(K) = 0
  outbox(K) = 0
  reservation(K) = 0 if in same transaction
  no external side effects prohibited by contract
```

### Điều cần kiểm tra trong test

- Failure injection thực sự được kích hoạt tại đúng điểm.
- Query PostgreSQL sau request bằng connection khác.
- Không dùng `@Transactional` của JUnit như bằng chứng rollback server thread.
- Không suy “HTTP 500 nghĩa là DB rollback”.
- Không xóa rows trước khi assertion; không để fixture cũ làm false green.

Nếu test cũ có lỗi giả lập này còn test mới chỉ happy path, **chưa thể xóa**.

## 24. Kafka và messaging: test publish khác test consume

Một ứng dụng có thể dùng transactional outbox:

```mermaid
flowchart LR
    A["HTTP POST"] --> B["Orders + outbox committed"]
    B --> C["Outbox relay"]
    C --> D["Kafka broker"]
    D --> E["Consumer"]
    E --> F["Inbox + projection committed"]
```

Ít nhất ba risk boundaries:

1. **Durable intent:** order và outbox cùng commit.
2. **Publish:** relay thực sự đưa event tới broker (có thể at-least-once).
3. **Consume:** consumer deserialize/process và commit read model/inbox.

### Các test nhìn giống nhau nhưng không trùng

| Test | Assertion | Failure mode |
|---|---|---|
| Order outbox IT | Một outbox row cùng transaction | Dual-write gap |
| Outbox relay IT | EventId E tới Kafka | Relay/publish lỗi |
| Consumer contract IT | Event schema E deserialize hợp lệ | Event schema drift |
| Consumer projection IT | Projection đúng sau event | Handler/DB mapping lỗi |
| Consumer replay IT | Cùng event E hai lần nhưng một effect | Dedupe/inbox lỗi |

Khi xóa duplicate messaging tests, phải giữ các boundary có contract. Nếu event gửi qua Kafka nhưng test thay thế chỉ mock `KafkaTemplate`, không còn chứng minh broker/consumer tương tác thật.

### At-least-once không có nghĩa một Kafka record

Một logical event có thể được publish hai lần do relay crash sau broker ACK trước khi cập nhật outbox. Test có thể cho phép nhiều transport records nhưng phải giữ một business effect. Đừng hợp nhất test replay vào một test “Kafka records = 1” làm sai kỳ vọng hệ thống.

## 25. Contract tests và E2E: overlap có thể có ích

Một HTTP consumer contract test và một full E2E test đều gọi `GET /orders` nhưng guard khác:

- Contract test kiểm schema, mã lỗi, optional/required fields và khả năng tương thích consumer nhanh.
- E2E test xác minh routing, auth, deployed services và một luồng nghiệp vụ tiêu biểu.

Không thay contract test bằng E2E chỉ vì E2E đã gọi cùng endpoint; E2E thường không đi qua mọi schema corner case. Ngược lại, contract tests không bảo đảm transaction/messaging end-to-end.

**Overlapping coverage có chủ đích** hữu ích ở critical paths: unit test nhanh xác minh business rule, integration test xác minh boundary, staging smoke test xác minh triển khai. Mục tiêu là mỗi test có **lý do tồn tại rõ**, không phải không có overlap tuyệt đối.

## 26. Security tests không được “tối ưu” bằng happy path

Các tình huống 401/403, tenant isolation, privilege escalation, resource ownership và token propagation là **failure modes khác** với success response 200/201.

Một test authentication mock unit có thể kiểm policy branch. Nhưng một API security integration test qua actual Spring Security filter chain có thể bắt sai cấu hình filter, bean, method security, tenant resolution và header propagation.

Ví dụ:

```text
Given: user from tenant B
And: order O belongs to tenant A
When: user B requests GET /orders/O
Then: API returns 403 or 404 by contract
And: no sensitive field is leaked
And: no state/side effect is changed
```

Không xóa test này vì đã có `OrderApiIT.shouldReturn200ForOwner`. Success và unauthorized access không cùng business invariant.

## 27. Isolation và CI parallel execution ảnh hưởng quyết định xóa

Hai tests giống nhau về nội dung nhưng một test chạy khi suite parallel có thể bắt shared-state bugs mà test sequential không thấy. Cần phân biệt test đó thật sự có assertion đặc thù về isolation hay chỉ tình cờ chạy song song.

- Giữ một suite-level guard kiểm tài nguyên shared quan trọng, không cần nhân bản hàng trăm HTTP happy-path tests.
- Dùng IDs, tenant, topic/group namespace, dynamic ports, per-test fixtures.
- Không dựa `@Transactional` rollback test thread cho HTTP `RANDOM_PORT` hoặc Kafka listener.
- Tránh `WireMock.resetAll()` chung giữa parallel tests.
- Không dọn DB/topic khi consumer vẫn đang xử lý.
- Không coi `@ResourceLock` là cơ chế cross-JVM nếu Gradle forks tách process.

Khi dọn duplicate tests, có thể thay đổi scheduling/interleaving và làm một race khó xuất hiện hơn. Với concurrency requirements quan trọng, giữ **test chủ động dùng barrier/latch/fault injection**, không phụ thuộc “suite đủ đông thì tự đụng race”.

## 28. Lựa chọn giữa KEEP, MERGE, REPLACE, REPAIR và DELETE

| Quyết định | Khi phù hợp | Điều kiện trước khi merge |
|---|---|---|
| **KEEP** | Unique risk/boundary, historical regression, consumer contract | Ghi rõ lý do và owner |
| **MERGE** | Cùng fixture/boundary/oracle; cases chỉ khác dữ liệu | Parameterized/reporting không mất boundary |
| **REPLACE** | Test mới có evidence tương đương/mạnh hơn hoặc chuyển sang cấp phù hợp | Test mới có mặt trong required CI và đã chứng minh behavior |
| **REPAIR** | Flaky/false green nhưng risk còn quan trọng | Sửa root cause, không xóa oracle |
| **DELETE** | Full duplicate đã có guard, hoặc contract hết hiệu lực xác nhận | Coverage trace và change review |
| **QUARANTINE (temporary)** | Test không ổn định khiến gate hỏng, cần chẩn đoán | Owner, issue, deadline, separate monitoring; không tính là bảo vệ gate |
| **BLOCK** | Không xác định được contract/consumer hoặc replacement | Không xóa cho đến khi có bằng chứng |

Không đưa “thường fail” hoặc “chạy lâu” làm lý do DELETE duy nhất. Chúng có thể là tín hiệu REPAIR/REPLACE.

### Decision tree

```mermaid
flowchart TD
    A["Test đề xuất loại bỏ"] --> B{"Contract còn hiệu lực?"}
    B -->|"Chưa rõ"| X["BLOCK: xác minh owner/consumer"]
    B -->|"Không"| C{"Compatibility window đã hết?"}
    C -->|"Không"| X
    C -->|"Có"| D["DELETE có trace/approval"]
    B -->|"Có"| E{"Có test thay thế tương đương?"}
    E -->|"Không"| F["KEEP hoặc REPAIR"]
    E -->|"Có"| G{"Cùng boundary + failure mode + oracle?"}
    G -->|"Không"| F
    G -->|"Có"| H{"Replacement có chạy trong required CI?"}
    H -->|"Không"| I["Fix discovery/gate trước"]
    H -->|"Có"| J["MERGE / REPLACE, xác minh rồi DELETE"]
```

## 29. Quy trình “thay thế trước, xóa sau” trong 10 bước

1. **Chọn scope hẹp:** một feature hoặc một cụm test tương đương, không dọn cả module bằng regex.
2. **Đóng băng baseline:** cùng commit, build profiles, Docker image versions, test list và CI runner class.
3. **Lập risk/evidence matrix:** mỗi test bảo vệ invariant và boundary nào.
4. **Xác minh contract:** owner, API spec, consumers, compatibility window, recent bugs.
5. **Tìm test thay thế:** ưu tiên test đúng level với oracle/boundary rõ; bổ sung tests nếu còn gap.
6. **Chạy hai phiên bản cùng tồn tại:** replacement pass và old test pass trên cùng môi trường đủ số lần; quan sát flaky/coverage/diagnostics.
7. **Fault-inject/mutate có chọn lọc:** bảo đảm changes quan trọng vẫn làm ít nhất một required test fail.
8. **Xóa/gộp một thay đổi nhỏ:** code review thấy old→new mapping, không chỉ “remove unused tests”.
9. **Xác minh CI discovery và chất lượng:** task chạy đúng required tests, zero unexpectedly skipped, coverage gap không tăng.
10. **Theo dõi hậu merge:** failures, escaped bugs, performance và khả năng rollback; lưu lý do trong PR/issue.

Đây là quy trình có thể điều chỉnh theo tổ chức. Không phải mọi test xóa đều cần chạy mutation toàn dự án, nhưng **critical failure modes** cần bằng chứng tương xứng trước khi xóa.

## 30. Biểu mẫu đề xuất loại bỏ test

```text
Change ID: TEST-MAINT-042
Feature/owner: Checkout / Order Team
Candidate: OrderApiIT.shouldReturn201ForValidQuantity
Reason: Same valid HTTP request/body/assertions as OrderCommitIT
Risk protected by old test:
  HTTP routing + status + JSON fields
Replacement:
  OrderCommitIT.createOrder_commitsOrderAndOutboxTogether
Boundary proof:
  RANDOM_PORT HTTP server + PostgreSQL Testcontainers
Missing guard:
  Response Content-Type assert not in replacement -> ADD BEFORE DELETE
Required CI:
  integrationTest, PR gate
Validation:
  discovery count, replacement green, fault injection,
  smoke of serialization mistake
Decision:
  REPLACE after adding Content-Type assertion
Owner approval:
  API owner + test maintainer
Rollback:
  revert focused PR if regression evidence appears
```

Mẫu này buộc câu trả lời cụ thể: test thay thế tên gì, thuộc CI gate nào, và **assertions nào đang thiếu**. Không dùng một bảng “test count giảm 5%” làm bằng chứng.

## 31. Test discovery: source còn đó không có nghĩa CI đang chạy

Một số tests không còn tác dụng vì:

- Tên class/method không khớp include pattern của Gradle/Maven.
- Test task chỉ chạy unit tests, không chạy `integrationTest`.
- `@Disabled` hoặc tag filter bỏ qua nhóm quan trọng.
- Build cache/report của task khiến người đọc tưởng test đã chạy.
- Test engine/dependency mismatch, JUnit 4/Vintage/Jupiter config không đúng.
- Test bị đánh dấu aborted do assumption nhưng report tổng bị đọc sai.
- Chỉ chạy subset theo `--tests` hoặc IDE filter.
- CI chỉ chạy khi có path trigger hiếm.

### Kiểm tra trước và sau khi xóa

- Liệt kê required test task và include/exclude rules.
- Kiểm tra số lượng tests **executed**, failures, skipped, aborted.
- Xác minh các replacement test IDs xuất hiện trong JUnit XML/report của required gate.
- Phân biệt compile success với test execution success.
- Nếu test mới `@Disabled` hoặc bị exclude, nó **chưa thay thế** test cũ.
- Một suite có zero tests nhưng task exit 0 không được tự coi là đầy đủ.

Ví dụ lệnh dùng trong một dự án Gradle có task tương ứng:

```bash
./gradlew integrationTest --tests "com.example.order.OrderCommitIT"
```

Đây là **minh họa lệnh** để người học hiểu cách chọn test; bài học hiện tại không chạy Gradle. Task `integrationTest`/class package giả định cần được cấu hình trong project. Nếu dùng Maven Surefire/Failsafe, thay bằng cấu hình/lệnh tương ứng.

## 32. Metrics: lợi ích dọn test phải đo được

| Metric | Vì sao cần | Rủi ro diễn giải |
|---|---|---|
| Total test count | Quy mô suite | Ít hơn không tự tốt hơn |
| Tests executed in required CI | Bằng chứng suite chạy | Skipped/discovery gap |
| Wall-clock runtime | Developer feedback latency | Cold/warm cache, runner noise |
| p95/p99 test duration | Long-tail bottleneck | Không phản ánh toàn workflow |
| Container/context starts | Chi phí integration setup | Cache/lifecycle khác nhau |
| Flaky rate | Độ ổn định | Retry có thể che product defects |
| Escaped regressions | Chất lượng protection thực tế | Quan sát hiếm, attribution khó |
| Boundary coverage | Rủi ro nào có test | Không có công thức chuẩn chung |
| Mutation/fault-injection result | Assertion sensitivity | Công cụ không bao quát distributed failures |
| Maintenance effort | Chi phí cập nhật fixture/test | Khó đo khách quan |
| CI resource use | CPU/memory/network/DB | Scaling và contention |

**Đừng đặt KPI “phải xóa 20% tests”.** KPI đó khuyến khích loại bỏ guard. Mục tiêu tốt hơn: giảm duplicate cost và runtime **với rủi ro trọng yếu được bảo vệ không giảm**.

### Benchmark đúng cách

Giữ runner class, commit/code behavior, Docker images và cache condition gần nhau; đo nhiều lần, báo median và range. Một build nhanh hơn do CI runner nhàn hơn không phải bằng chứng test deletion tạo lợi ích.

## 33. Thế nào là “không mất bảo vệ quan trọng”?

Một tiêu chí thực dụng là một **protection ledger**:

| Requirement/Risk | Trước | Sau | Status |
|---|---|---|---|
| Validation lower boundary 0 | T6/T7 | Parameterized validation + HTTP negative | PRESERVED |
| HTTP mapping + total | T1/T3/T4 | T1 + T4 enhanced | PRESERVED |
| Order commit | T4 | T4 enhanced | PRESERVED |
| Outbox atomic commit | T5 + rollback IT | T4 enhanced + rollback IT | PRESERVED |
| Kafka consumer replay | T8 | T8 | PRESERVED |
| Lost payment response | T9 | T9 | PRESERVED |
| v1 contract | T10 | Unknown client | BLOCKED |
| Cross-tenant isolation | SecurityIT | SecurityIT | PRESERVED |

“Preserved” đòi hỏi test thay thế **được chạy và có assertion thật**. Các ô “UNKNOWN” hoặc “BLOCKED” không được lặng lẽ chuyển thành xanh.

### Độ ưu tiên theo rủi ro

Không phải mọi test có trọng số ngang nhau. Có thể đánh giá:

- Mức ảnh hưởng nếu regression xảy ra (payment duplicate, data leak, lost event).
- Tần suất thay đổi code/boundary.
- Mức khó phát hiện tại production.
- Mức phụ thuộc external behavior.
- Khả năng rollback/đối soát.
- Lịch sử lỗi và mức độ phức tạp failure window.

Điểm risk chỉ là hỗ trợ ưu tiên; đừng dùng công thức “risk score thấp nên xóa” nếu chưa chứng minh coverage.

## 34. Case study A: 7 validation tests chạy full Spring Boot

### Tình trạng ban đầu

Bảy tests kiểm input quantity -10, -1, 0, 1, 100, 101 và null. Mỗi test tạo HTTP request, khởi động context/DB; assertions chỉ là HTTP 422 hoặc 201. Chúng chồng lặp ở validation logic nhưng có lớp biên khác nhau.

### Phương án an toàn

- Chuyển test matrix validation sang `@WebMvcTest` hoặc parameterized MVC contract test.
- Giữ exact boundaries (0, 1, max, max+1, null, non-numeric JSON) theo contract.
- Giữ một HTTP–DB negative integration test: validation reject **không tạo order/outbox/payment effect**.
- Giữ một HTTP–DB happy-path test: commit đúng after 201.
- Nếu Bean Validation config thay đổi trong full context, có một Spring context smoke test để phát hiện config drift.

### Trường hợp không được bỏ

Nếu validator lấy rule từ DB/feature flag hoặc dùng tenant-specific limit, test không chỉ là pure DTO validation; cần giữ integration scenario kiểm source-of-truth. Chọn level từ **dependency thực của rule**, không từ tên test.

## 35. Case study B: xóa “test giống nhau” làm mất Kafka regression guard

### Trước thay đổi

- Test A: `POST /orders` → HTTP 201 + order row.
- Test B: `POST /orders` → outbox event.
- Test C: `OrderCreated` Kafka → projection updated.
- Test D: same event delivered twice → one projection effect.

Người dọn thấy bốn tests đều “create order” và chỉ giữ A. Sau đó một refactor consumer bỏ idempotency insert vào inbox, Kafka redelivery tạo hai shipments.

### Phân tích

A không đi qua Kafka consumer. Nó không thể phát hiện regression của D. B kiểm durable intent, C kiểm normal consume, D kiểm replay semantics; các failure modes độc lập.

### Thay đổi hợp lý

Có thể gộp A/B vào một HTTP–DB test nếu giữ cả committed row và outbox assertions. C/D cần được giữ hoặc thay bằng test consumer có điều khiển redelivery, không phụ thuộc repeated POST ở HTTP.

**Bài học:** tên hoặc input trùng không phải bằng chứng redundancy ở distributed workflow.

## 36. Case study C: test lỗi thời do API 201 chuyển sang 202

### Contract mới

Hệ thống chuyển tạo invoice sang `202 Accepted`, trả `operationId`; worker xử lý bất đồng bộ.

### Test cũ

`POST /invoices` → 201, invoice row có ngay. Nó đỏ sau thay đổi.

### Quy trình thay

1. Xác nhận contract mới và client migration.
2. Viết test 202 + response operation ID/Location.
3. Đọc durable job/outbox record đã commit ngay khi 202 được trả.
4. Await terminal operation state có deadline hợp lý.
5. Readback invoice row và các required effects.
6. Test retry cùng idempotency key không tạo invoice thứ hai.
7. Giữ negative auth/validation guards.
8. Chỉ sau khi mọi guard mới chạy trong required CI mới xóa assertion 201 cũ.

Nếu có clients vẫn cần v1 synchronous API, giữ v1 contract test trong compatibility window.

## 37. Case study D: flake thực ra phát hiện shared-state defect

### Triệu chứng

Một integration test về payment retry chỉ fail khi chạy cùng test về refund. Cả hai dùng WireMockServer static và gọi `resetAll()` trong `@BeforeEach`.

### Sai lầm

Đánh dấu test retry `@Disabled` vì “không ổn định” rồi xóa sau 30 ngày.

### Cách đúng

- Instrument request IDs và WireMock journal.
- Xác minh reset của refund test xóa stub trong lúc retry test đang gửi request.
- Scope WireMock per test/class hoặc isolate paths/keys và lifecycle.
- Đảm bảo fake ledger reset theo operation ID, không reset global giữa parallel tests.
- Chạy lại song song nhiều lần và giữ test retry guard.
- Nếu test chậm, tối ưu setup hoặc stub state, không bỏ requirement retry.

**Flakiness có thể là bằng chứng test harness thiếu isolation**, không có nghĩa nghiệp vụ được bảo vệ không còn quan trọng.

## 38. Quản lý vòng đời test qua thay đổi dài hạn

Một vòng đời hợp lý:

```text
New behavior / bug
   -> Test records risk and contract
   -> CI required execution
   -> Periodic review of cost/overlap/stability
   -> Contract or architecture changes
   -> Replacement/equivalence evidence
   -> Focused delete/merge with owner approval
   -> Monitor and rollback if guard gap discovered
```

Trong code review, tránh chỉ nhìn số lines deleted. Hãy xem:

- Test bị xóa từng bắt bug nào?
- Có test thay thế cho đúng failure mode không?
- Trong CI gate nào?
- Có test data/cleanup hỗ trợ chạy song song không?
- Một team downstream có phụ thuộc compatibility behavior không?
- Có cách nhanh revert nếu regression xuất hiện không?

Git history lưu nội dung test đã xóa, **nhưng Git history không thực thi assertion trong CI**. “Có thể khôi phục từ lịch sử” không đồng nghĩa với “protection vẫn còn”.

## 39. Sắp xếp ownership và phê duyệt

Một quy trình thay đổi hữu ích:

| Vai trò | Trách nhiệm |
|---|---|
| Test maintainer | Inventory, equivalence analysis, code change |
| Feature/product owner | Xác nhận contract và rủi ro nghiệp vụ |
| API/consumer owner | Xác nhận backward compatibility |
| Data/messaging owner | Transaction, schema, event replay risks |
| Security owner khi cần | Auth/tenant/isolation guard |
| CI/build owner | Required tasks, test discovery, reports |
| Reviewer | Kiểm traceability, không chỉ style |

Không nhất thiết cần mọi role cho một unit test nhỏ. Nhưng xóa guard liên quan payment, authorization, data migration hay Kafka replay nên được review bởi người hiểu failure mode tương ứng.

## 40. Anti-pattern khi “dọn cho sạch”

| Anti-pattern | Vì sao nguy hiểm | Thay bằng |
|---|---|---|
| Xóa tests tên giống nhau | Không biết scope/boundary | Risk/evidence matrix |
| Chỉ nhìn line coverage | Không đo oracle | Assertions + mutation/fault injection |
| Chọn test chạy nhanh nhất | Có thể dùng mock, mất DB proof | So boundary và completion |
| Chỉ giữ end-to-end test | Edge cases khó định vị, chạy chậm | Layers bổ trợ có chủ đích |
| Chỉ giữ unit tests | Mất integration proof | Một số critical full IT |
| Gộp mọi scenario vào một method | Fail sớm làm mất assertions sau | Chia theo behavior/failure mode |
| Xóa flaky tests | Có thể che product bug/race | Repair/root-cause |
| Đổi expected cho build xanh | Hợp thức hóa regression | Xác minh contract mới |
| @Disabled không deadline | Protection biến mất | Owner/issue/date, active monitoring |
| Delete trước khi replacement chạy CI | Guard gap | Replace-first |
| Xóa Kafka test vì có outbox test | Publish ≠ consume | Giữ consumer evidence |
| Xóa migration compatibility sớm | Old clients/data vẫn tồn tại | Support window check |
| Không lưu lý do xóa | Rủi ro tái diễn | Focused PR/trace ledger |
| Dùng static/global fixtures | False green/flake | Namespace per test |
| Chỉ đo số test giảm | Quality không được đo | Speed + stability + protection |

## 41. Thực hành A: kiểm kê và tìm duplicate thật

**Bối cảnh:** một module có PostgreSQL, REST API, Kafka và payment HTTP fake. Có hai tests cùng tên gần giống nhau về create order.

**Yêu cầu:**

1. Viết Given/When/Then của từng test.
2. Ghi boundary thật và dependency được mock.
3. Xác định failure mode mà test sẽ bắt.
4. Thêm owner, required CI task, median runtime, historical failures.
5. Chỉ đề xuất DELETE nếu có replacement tương đương.
6. Nếu còn assertion khác biệt, chọn KEEP hoặc MERGE có giữ logic đó.

**Đầu ra mong đợi:** một hàng traceability old test → replacement + các assertions còn thiếu + điều kiện CI.

## 42. Thực hành B: gộp validation mà vẫn giữ side-effect guard

**Given:** quantity -1, 0, 1, >max và null, các tests đang chạy full context.

**When:** thiết kế test mới.

**Then:**

- Parameterized MVC validation cases đủ input classes/boundaries.
- Một test HTTP negative kiểm `422` và không ghi order/outbox/payment.
- Một test happy path HTTP–DB kiểm `201`/order commit.
- CI reports hiện mỗi parameterized invocation và integration test mới.
- Không giả định mock repository chứng minh PostgreSQL rollback.

**Câu hỏi:** Nếu validation lấy hạn mức theo tenant từ DB, phần nào phải giữ integration? Trả lời: test rule lấy dữ liệu thật/tenant resolution phải qua dependency tương ứng.

## 43. Thực hành C: mutation và fault injection để tìm protection gap

**Given:** hai tests kiểm order + outbox.

**Thí nghiệm:**

1. Tạo mutant bỏ outbox insert trong transaction.
2. Xem test nào fail và vì sao.
3. Thêm fault injection ném exception sau order insert.
4. Xem test nào chứng minh rollback toàn write set.
5. Bỏ tạm candidate duplicate khỏi **bản thử nghiệm riêng**, xác minh remaining suite vẫn bắt hai lỗi.
6. Nếu gap, bổ sung/giữ test trước khi xóa.

**Đáp án nguyên tắc:** happy path test kiểm outbox presence bắt missing insert; rollback test mới bắt partial atomicity. Không kết luận từ mutation score tổng quát nếu không biết mutant nào quan trọng.

## 44. Thực hành D: bảo vệ Kafka consumer khi giảm số tests

**Given:** event `OrderCreated(E)` được publish, consumer có inbox/projection.

**When:** nhận cùng event E hai lần, cách nhau một lần DB commit.

**Then:** inbox có một marker cho E, projection có đúng một business effect, group offset được kiểm tra phù hợp. Nếu consumer fail trước commit, message retry theo policy; nếu commit DB xong nhưng offset chưa commit, redelivery không double.

**Không được thay:** `verify(listener).onMessage` hoặc test producer ACK rồi xóa test consumer replay.

## 45. Thực hành E: contract thay đổi có kiểm soát

**Given:** endpoint đổi từ 201 đồng bộ sang 202 bất đồng bộ.

**When:** loại bỏ test cũ.

**Then:**

- Contract/consumer approval được ghi nhận.
- Test response 202 + operation ID tồn tại.
- Durable enqueue được xác minh ngay sau response.
- Terminal state/projection được await theo SLA.
- Retry/cancel/authorization scenarios giữ semantics.
- Required CI chạy test thay thế, không skip.
- Old test chỉ được xóa khi support window kết thúc.

## 46. Mẫu phiếu phê duyệt dọn test

| Hạng mục | Nội dung phải điền |
|---|---|
| Candidate test(s) | Full class/method names |
| Contract and owner | Requirement ID, owner, version |
| Failure modes protected | Validation, commit, outbox, replay... |
| Existing boundary | Unit/slice/full integration, real vs mocks |
| Replacement test(s) | IDs và CI task |
| Assertion equivalence | Bảng đối chiếu old→new |
| Missing guard | NONE hoặc công việc bổ sung |
| Contract deprecation evidence | Client/support window status |
| Baseline quality | Executed count, flake, runtime |
| Validation evidence | Replacement run, targeted mutant/fault, JUnit XML |
| Decision | KEEP/MERGE/REPLACE/REPAIR/DELETE/BLOCK |
| Rollback plan | Revert, monitor related failures |
| Approval | Feature/consumer/test maintainer khi cần |

Một phiếu có trường **Missing guard = UNKNOWN** chưa đủ để xóa test quan trọng.

## 47. Checklist review trước khi merge

- [ ] Mọi test đề xuất xóa đều có contract/risk/failure-mode mô tả được?
- [ ] Đã phân biệt code duplication và assertion/boundary equivalence?
- [ ] Đã biết test dùng resource thật nào và dependency nào bị mock?
- [ ] Không xóa HTTP–DB commit guard chỉ vì controller unit test đã xanh?
- [ ] Không xóa outbox atomicity guard chỉ vì order row tồn tại?
- [ ] Không xóa Kafka consumer/inbox guard chỉ vì producer ACK thành công?
- [ ] Không xóa external provider recovery guard chỉ vì request journal có call?
- [ ] Negative auth/tenant isolation cases vẫn được bảo vệ?
- [ ] Validation boundaries 0, 1, max, max+1, malformed JSON vẫn có test phù hợp?
- [ ] Contract mới được phê duyệt, không tự đổi expected để build xanh?
- [ ] Compatibility window của API/event/schema cũ đã kết thúc?
- [ ] Test thay thế có oracle độc lập, không chỉ so response với DB đều có thể sai?
- [ ] Test thay thế có kiểm DB state sau commit, không chỉ first-level JPA cache?
- [ ] Có test rollback/failure window riêng nếu transaction atomicity là requirement?
- [ ] Idempotency concurrent và retry/lost response vẫn được kiểm tra?
- [ ] Mutation testing chỉ dùng làm tín hiệu phụ, không quyết định bằng score duy nhất?
- [ ] Fault injection critical boundaries vẫn làm required suite fail khi behavior sai?
- [ ] Flaky tests đã được điều tra root cause thay vì xóa?
- [ ] Không biến `@Disabled` hoặc quarantine thành coverage giả?
- [ ] Parameterized tests có tên cases và báo cáo độc lập?
- [ ] Không gộp mọi failure scenario vào một method khó chẩn đoán?
- [ ] Spring TestContext cache và Testcontainers lifecycle không bị hỏng sau refactor?
- [ ] Kafka topic/group và WireMock journal cô lập khi CI parallel?
- [ ] Mọi fixture/cleanup query được filter theo test/tenant/operation ID?
- [ ] Required CI task vẫn discover và chạy replacement tests?
- [ ] Số tests skipped/aborted không tăng bất thường?
- [ ] Test reports được giữ cả khi setup fail, không chỉ khi build xanh?
- [ ] Có baseline runtime và stability trước khi xóa?
- [ ] Đã đo lại quality/throughput trên runner có thể so sánh?
- [ ] PR có old→new mapping, owner approval và rollback plan?
- [ ] Những ô UNKNOWN/BLOCKED trong protection ledger chưa bị bỏ qua?
- [ ] Không đánh đổi một critical risk guard chỉ để đạt KPI số test giảm?

## 48. Câu hỏi tự kiểm tra

**1. Hai test có cùng HTTP request và cùng status assertion có chắc là duplicate?** Chưa. Chúng có thể khác boundary/fixture/side effects, cần so failure mode và oracle.

**2. Hai tests tên khác nhau có thể duplicate không?** Có, nếu cùng contract, input class, boundary và assertions, cùng failure modes.

**3. Vì sao line coverage không đủ để xóa integration test?** Nó không chứng minh DB commit, messaging completion hay assertions sẽ bắt lỗi.

**4. Test Controller dùng mock service có thay một HTTP–PostgreSQL test không?** Không nếu yêu cầu là chứng minh transaction/persistence qua server thật.

**5. Một test happy path có thay rollback failure test không?** Không. Chúng kiểm tra các failure windows khác nhau.

**6. Gộp 5 tests quantity âm vào parameterized có thể an toàn khi nào?** Khi vẫn giữ equivalence classes/boundaries và reporting, không bỏ test side-effect quan trọng.

**7. Quantity 0 có nên xóa vì đã có quantity -1?** Không tự động; zero là exact boundary có thể bắt lỗi `<=` đổi thành `<`.

**8. Kafka producer ACK chứng minh consumer xử lý xong chưa?** Chưa. Cần inbox/projection evidence.

**9. Kafka event E được publish hai lần có luôn là bug không?** Không nếu at-least-once; điều quan trọng là business effect không bị nhân đôi.

**10. Vì sao payment timeout test không trùng với payment 503 test đơn giản?** Provider có thể đã authorize trước khi response mất; outcome unknown cần reconcile, khác lỗi trước effect.

**11. Test đỏ sau refactor có luôn lỗi thời?** Không. Có thể đang phát hiện regression của contract hiện hành.

**12. `@Disabled` test có bảo vệ required CI gate không?** Không nếu không thực thi trong gate đó.

**13. Mutation score không giảm có đủ chứng minh an toàn khi xóa test?** Không; distributed failure windows và unmodeled behaviors có thể không được mutators mô phỏng.

**14. Nên xóa test flaky hay sửa?** Điều tra trước; nếu risk còn cần, ưu tiên sửa và giữ signal. Quarantine chỉ tạm, có owner và deadline.

**15. Khi API đổi 201 sang 202, cần giữ evidence nào?** Durable accepted intent, operation status, eventual commit/effects và retry semantics theo contract mới.

**16. Vì sao Git history không được coi là bảo vệ hiện tại?** Test cũ trong lịch sử không chạy trong CI.

**17. Nên tối ưu số tests hay thời gian/chi phí mà vẫn bảo vệ risk?** Mục tiêu thứ hai; số tests giảm là kết quả phụ.

**18. Khi nào một test có cùng scenario nên được giữ ở hai cấp?** Khi một cấp kiểm logic nhanh, cấp khác kiểm integration boundary quan trọng và hai guards có giá trị khác nhau.

**19. Điều kiện tối thiểu trước DELETE test critical là gì?** Contract/risk được xác minh, replacement tương đương đã chạy trong required CI, evidence không bị suy yếu, review/rollback rõ.

**20. Câu hỏi quan trọng nhất khi loại bỏ một test là gì?** **Nếu regression mà test này từng được tạo để bắt xuất hiện ngày mai, test nào còn chạy trong CI sẽ fail, bằng assertion nào, tại boundary nào?**

**Kết luận:** Bảo trì bộ integration tests không phải cuộc thi giảm số lượng methods hoặc line coverage. Một test chỉ thật sự dư thừa khi requirement, failure mode, boundary, oracle và CI evidence của nó đã được bảo vệ nơi khác; một test chỉ lỗi thời khi contract và compatibility obligations đã được xác nhận thay đổi. Hãy kiểm kê bằng risk/evidence matrix, phân biệt overlap hữu ích với duplicate thực sự, giữ transaction/outbox/Kafka/provider/security failure guards, sửa false-green/flaky tests, parameterize những cases tương đương và thay thế trước khi xóa. Với JUnit, Spring TestContext, Testcontainers, PostgreSQL và messaging thực, quy trình này giúp suite chạy nhanh, dễ chẩn đoán hơn mà không làm mất bảo vệ quan trọng trên CI.
