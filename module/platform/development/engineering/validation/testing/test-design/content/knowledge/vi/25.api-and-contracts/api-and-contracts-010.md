# Chọn phạm vi unit, integration hoặc contract test cho từng điều kiện

## Mục tiêu và phạm vi

Một yêu cầu phần mềm thường chứa nhiều điều kiện khác nhau. Có điều kiện chỉ liên quan đến quy tắc tính toán trong một hàm; có điều kiện phụ thuộc cách một service làm việc với database, queue hoặc cache; có điều kiện quy định hai hệ thống phải trao đổi request và response theo một hợp đồng chung. Nếu chọn sai phạm vi kiểm thử, nhóm có thể tạo nhiều test nhưng vẫn bỏ sót rủi ro quan trọng. Một unit test dùng mock có thể chứng minh service gọi adapter với object mà test mong đợi, nhưng không chứng minh adapter thực sự serialize request đúng. Một integration test với database thật có thể xác minh transaction, nhưng không chứng minh provider bên ngoài hiểu cùng schema API. Một contract test có thể xác minh cấu trúc request/response nhưng không tự chứng minh quy trình nghiệp vụ nhiều bước hoạt động đúng với dữ liệu thực.

Bài học này hướng dẫn cách chọn unit test, integration test hoặc contract test cho từng điều kiện cụ thể. Quyết định cần dựa trên nơi quy tắc được thực thi, loại bằng chứng cần thu thập, ranh giới có thể quan sát, rủi ro nếu hành vi sai và chi phí duy trì test. Không nên chọn cấp độ theo thói quen, số lượng test hiện có hoặc một tỷ lệ kim tự tháp cố định. Một yêu cầu có thể cần nhiều test bổ sung ở các cấp độ khác nhau nếu mỗi test xác minh một khía cạnh khác nhau; cũng có điều kiện chỉ cần một test ở cấp độ phù hợp.

Trong phạm vi **VALIDATION_TESTING_TEST_DESIGN**, bài học tập trung vào việc chuyển từng điều kiện trong requirement và API contract thành một quyết định kiểm thử có lý do, expected result, test boundary và bằng chứng truy vết. Người kiểm thử cần phân biệt logic nội bộ, tích hợp giữa các thành phần và cam kết tương thích giữa consumer với provider. Mục tiêu là tạo độ bao phủ có ý nghĩa: mỗi test chứng minh một guarantee cụ thể, chạy ở nơi có thể quan sát guarantee đó và tạo thông tin chẩn đoán hữu ích khi thất bại.

Sau bài học, người học có thể:

- Phân rã một requirement thành các điều kiện có thể kiểm chứng.
- Phân biệt unit test, integration test và contract test theo mục tiêu bằng chứng.
- Xác định vị trí quy tắc được thực thi và boundary có thẩm quyền.
- Chọn phạm vi test cho logic nghiệp vụ, persistence, transaction, serialization, API schema và giao tiếp giữa dịch vụ.
- Phân biệt contract của consumer với contract của provider.
- Xác định khi nào cần test double, thành phần thật hoặc provider verification.
- Thiết kế test theo điều kiện thay vì áp một cấp độ cho toàn bộ feature.
- Tránh dùng unit test để khẳng định hành vi chỉ có thể quan sát ở integration hoặc contract boundary.
- Tránh dùng integration test quá rộng cho quy tắc đơn giản có thể xác minh độc lập.
- Kết hợp schema validation với kiểm tra semantics và compatibility.
- Xây dựng ma trận Requirement–Condition–Test–Evidence.
- Đánh giá độ ổn định, tốc độ, khả năng chẩn đoán và chi phí bảo trì của từng test.
- Xác định những điều kiện cần làm rõ trước khi có thể thiết kế test đáng tin cậy.

## 1. Bắt đầu từ điều kiện cần chứng minh

### 1.1. Một requirement thường chứa nhiều guarantee

Ví dụ requirement:

“API tạo đơn chấp nhận khách hàng đang hoạt động, kiểm tra số lượng còn hàng, lưu đơn cùng các dòng hàng trong một transaction, gửi sự kiện OrderCreated sau khi commit và trả response theo schema đã công bố.”

Đây không phải một điều kiện duy nhất. Có thể tách thành:

1. Khách hàng không hoạt động bị từ chối.
2. Số lượng phải lớn hơn 0 và không vượt giới hạn.
3. Hàng phải còn đủ tồn kho.
4. Tổng tiền được tính theo quy tắc giá đã công bố.
5. Đơn và các dòng hàng được lưu nguyên tử.
6. Khi lưu thất bại, không để lại đơn dở dang.
7. Event chỉ được publish sau khi transaction commit.
8. Consumer nhận event có schema và field đúng.
9. API response có status, header và body theo contract.
10. Request lặp theo cùng idempotency key không tạo đơn trùng nếu contract yêu cầu idempotency.

Mỗi điều kiện có điểm thực thi và loại bằng chứng khác nhau. Kiểm tra tất cả bằng một end-to-end test duy nhất có thể phát hiện lỗi nhưng khó xác định nguyên nhân và thường tốn kém. Kiểm tra tất cả bằng unit test có thể chạy nhanh nhưng nhiều guarantee thực tế vẫn chưa được xác minh.

### 1.2. Viết điều kiện có thể kiểm chứng

Một điều kiện tốt cần nêu:

- **Trigger:** thao tác hoặc tình huống kích hoạt.
- **Precondition:** trạng thái và dữ liệu cần có.
- **Expected behavior:** hệ thống phải làm gì.
- **Observable boundary:** nơi có thể quan sát kết quả.
- **Failure behavior:** điều gì không được xảy ra.
- **Source:** requirement, API contract, policy hoặc quyết định nghiệp vụ.

Ví dụ:

| Thành phần | Mô tả |
|---|---|
| Condition ID | ORD-INV-04 |
| Trigger | Gửi yêu cầu tạo đơn với số lượng vượt tồn kho |
| Precondition | Sản phẩm còn 3 đơn vị; request yêu cầu 4 |
| Expected behavior | Từ chối theo mã lỗi tồn kho |
| Forbidden behavior | Không lưu đơn, không trừ tồn kho, không phát OrderCreated |
| Observable boundary | Service, database transaction và event outbox |
| Source | REQ-ORDER-04 |

Condition này có thể cần unit test cho quyết định nghiệp vụ và integration test để chứng minh database/event state không thay đổi. Một test double ở unit level không thể chứng minh transaction thật rollback đúng.

### 1.3. Không chọn test level chỉ từ tên feature

“Test tạo đơn” chưa đủ để chọn cấp độ. Cần hỏi điều gì đang được xác minh:

- Công thức tính tổng? Thường là unit.
- Repository mapping đúng với database? Integration.
- Consumer gửi request đúng schema provider yêu cầu? Contract.
- Provider thực tế chấp nhận request và trả response đúng contract? Contract verification hoặc môi trường provider.
- Transaction ghi nhiều bảng có tính nguyên tử? Integration.
- Luồng người dùng hoàn tất từ API đến hệ thống ngoài? Có thể cần một bài kiểm tra luồng rộng hơn, nhưng không thay thế các test chuyên biệt.

Một feature có thể chứa nhiều điều kiện thuộc các cấp độ khác nhau. Phân rã trước, chọn sau.

## 2. Ba phạm vi kiểm thử và loại bằng chứng

### 2.1. Unit test

Unit test kiểm tra một đơn vị logic trong phạm vi cô lập. Đơn vị có thể là function, class, module hoặc một thành phần nhỏ có ranh giới rõ. Collaborator bên ngoài thường được thay bằng stub, fake hoặc mock để điều khiển tình huống và quan sát tương tác.

Unit test phù hợp khi cần chứng minh:

- Quy tắc tính toán hoặc chuyển đổi dữ liệu.
- Điều kiện phân nhánh.
- Validation logic được định nghĩa tại component.
- Quyết định nghiệp vụ dựa trên input và state đã cung cấp.
- Cách xử lý response hoặc exception từ collaborator.
- Mapping từ domain result sang command hoặc DTO.
- Số lần gọi và tham số tại port nếu đó là yêu cầu của component.

Ví dụ, hàm tính phí vận chuyển nhận khu vực, trọng lượng và phương thức giao hàng. Unit test có thể kiểm tra bảng phí và giá trị biên mà không cần database hoặc dịch vụ vận chuyển thật.

Unit test không chứng minh rằng:

- SQL thực tế chạy đúng trên database.
- ORM mapping tương thích schema đã triển khai.
- HTTP request có header và body chính xác sau serialization.
- Provider bên ngoài chấp nhận request.
- Broker thực sự giao message.
- Transaction và isolation hoạt động đúng trong môi trường thật.

Unit test có thể sử dụng test double để kiểm soát collaborator, nhưng test double chỉ mô phỏng hành vi được cấu hình.

### 2.2. Integration test

Integration test kiểm tra hai hoặc nhiều thành phần hoạt động cùng nhau qua một ranh giới thực hoặc một triển khai gần thực tế. Phạm vi thường bao gồm application code với database, message broker, cache, HTTP client, file storage hoặc adapter.

Integration test phù hợp khi cần chứng minh:

- SQL, query, index hoặc constraint hoạt động đúng.
- ORM mapping và migration tương thích schema.
- Transaction commit/rollback và isolation.
- Serialization/deserialization qua adapter thật.
- Retry được thực hiện ở đúng tầng client.
- Outbox, queue và consumer phối hợp đúng.
- Cache, persistence và application service nhất quán.
- Cấu hình, dependency injection và wiring hoạt động đúng.
- Side effect không xảy ra khi transaction thất bại.

Ví dụ, để kiểm tra tạo đơn và các dòng hàng được lưu nguyên tử, cần database thật hoặc test database tương thích. Mock repository có thể xác minh service gọi save, nhưng không thể chứng minh database rollback toàn bộ khi insert dòng hàng thứ hai thất bại.

Integration test thường chậm và có nhiều phụ thuộc hơn unit test. Cần fixture rõ, dữ liệu cô lập, reset state và quản lý tài nguyên. Một integration test tốt vẫn có phạm vi tập trung và expected result cụ thể.

### 2.3. Contract test

Contract test kiểm tra các bên giao tiếp tuân theo một hợp đồng đã xác định. Contract có thể mô tả request, response, message, schema, header, error semantics, version, ordering guarantee hoặc quy tắc tương tác.

Contract test phù hợp khi cần chứng minh:

- Consumer gửi request theo schema và semantics được provider công bố.
- Provider trả response có cấu trúc và ý nghĩa theo contract.
- Consumer và provider cùng hiểu enum, field bắt buộc, nullability và error code.
- Message producer và consumer tương thích schema.
- API version mới không phá vỡ consumer hiện có.
- Các header, authentication scope hoặc idempotency key được trao đổi đúng.
- Thay đổi contract được phát hiện trước khi triển khai.

Contract test có thể gồm consumer-driven contract, provider contract hoặc schema-based contract verification. Công cụ có thể kiểm tra request/response mẫu, interaction expectation hoặc schema. Phạm vi cần được mô tả rõ: kiểm tra schema không tự chứng minh mọi quy tắc nghiệp vụ hoặc hiệu năng của provider.

Contract test không nhất thiết gọi hệ thống provider production. Consumer contract có thể được xác minh với provider stub; provider verification chạy phía provider để chứng minh implementation đáp ứng contract đã công bố. Một mock được viết tùy ý trong unit test không tự trở thành contract test.

### 2.4. Bảng so sánh

| Khía cạnh | Unit | Integration | Contract |
|---|---|---|---|
| Câu hỏi chính | Logic đơn vị có đúng? | Các thành phần thực có phối hợp đúng? | Hai bên có hiểu cùng hợp đồng? |
| Phạm vi | Một đơn vị logic | Nhiều thành phần và boundary | Consumer/provider interface |
| Dependency | Thường dùng double | Một số dependency thật hoặc tương thích | Contract fixture, stub hoặc provider verification |
| Bằng chứng | Input/output, state cục bộ, decision | Database, request thật, transaction, queue, adapter | Schema, request/response, message và semantics |
| Tốc độ thường gặp | Nhanh | Trung bình hoặc chậm | Thường nhanh đến trung bình |
| Lỗi phát hiện tốt | Logic và nhánh | Wiring, persistence, transaction, protocol implementation | Breaking change và mismatch giữa hai bên |
| Giới hạn | Không chứng minh hạ tầng thật | Không tự chứng minh mọi consumer tương thích | Không tự chứng minh toàn bộ workflow hoặc runtime reliability |

Các mô tả về tốc độ và chi phí là xu hướng, không phải quy luật. Contract test có thể cần môi trường provider phức tạp; integration test dùng container có thể chạy nhanh; unit test dùng fixture quá nặng có thể trở nên chậm.

## 3. Quy tắc quyết định theo từng điều kiện

### 3.1. Xác định nơi quy tắc được thực thi

Hỏi:

- Quy tắc nằm trong pure function hoặc domain component?
- Quy tắc phụ thuộc dữ liệu được lưu trong database?
- Quy tắc được thực thi bởi adapter hoặc protocol?
- Quy tắc là cam kết giữa hai hệ thống độc lập?
- Quy tắc chỉ xuất hiện khi nhiều bước phối hợp?

Chọn test level có thể quan sát trực tiếp nơi guarantee được thực thi. Nếu một quy tắc được chia giữa nhiều lớp, tạo test ở các lớp tương ứng thay vì giả định một test có thể chứng minh tất cả.

### 3.2. Xác định loại bằng chứng cần thiết

Ví dụ:

- Expected amount: kết quả hàm tính toán có thể đủ ở unit level.
- Row được ghi với foreign key hợp lệ: cần integration với database.
- Request body theo schema provider: cần contract hoặc adapter test, tùy mục tiêu.
- Provider thực sự hỗ trợ enum mới: cần provider verification hoặc môi trường tương thích.
- Event chỉ được publish sau commit: cần integration quan sát transaction/outbox.
- Không gọi payment gateway khi validation fail: unit test có thể chứng minh service không gọi port; integration bổ sung nếu có side effect khác ở adapter.

### 3.3. Xác định rủi ro nếu test chỉ ở một cấp độ

Một unit test có thể pass trong khi database schema đã đổi. Một contract test có thể pass trong khi service tính sai amount trước khi tạo request. Một integration test với provider giả có thể pass trong khi provider thật đã bỏ field. Hãy ghi rõ rủi ro chưa được cấp độ hiện tại bao phủ.

### 3.4. Quy tắc chọn nhanh

| Đặc điểm điều kiện | Phạm vi ưu tiên | Bằng chứng chính |
|---|---|---|
| Công thức, branch, rule thuần | Unit | Output hoặc invariant |
| Validation nội bộ trước boundary | Unit | Result và zero-call |
| SQL, ORM, constraint, transaction | Integration | Database state |
| Cache/repository phối hợp | Integration | Cache và persistence behavior |
| Serialization tại adapter | Integration hoặc contract | Request/response trên wire |
| Schema và semantics consumer/provider | Contract | Contract verification |
| Event schema producer/consumer | Contract | Message compatibility |
| Queue delivery, retry, ack, redelivery | Integration | Broker/consumer state |
| Retry logic của service | Unit | Attempts và policy |
| Retry thật của HTTP client | Integration | Network request trace |
| API error mapping nội bộ | Unit | Mapping result |
| Provider error semantics | Contract hoặc provider integration | Error response theo contract |
| Compatibility giữa nhiều phiên bản | Contract | Compatibility matrix |
| Hiệu năng query hoặc số query | Integration/performance | Query count và timing |
| Quyền truy cập dựa trên principal | Unit + integration khi cần | Decision và dữ liệu được truy vấn |

“Phạm vi ưu tiên” là điểm bắt đầu. Nếu requirement chứa nhiều guarantee, cần thêm test khác để kiểm tra từng guarantee ở đúng boundary.

## 4. Phân biệt consumer contract và provider contract

### 4.1. Consumer contract

Consumer contract ghi lại cách consumer dự định sử dụng provider:

- Endpoint hoặc operation được gọi.
- Method, path và header.
- Request fields và kiểu dữ liệu.
- Các response mà consumer cần xử lý.
- Error code hoặc status có ý nghĩa.
- Các điều kiện tương tác cần thiết.

Consumer contract giúp phát hiện khi consumer thay đổi cách gọi hoặc provider thay đổi khiến consumer không còn tương thích.

### 4.2. Provider verification

Provider verification kiểm tra implementation của provider đáp ứng contract đã được thống nhất:

- Nhận request hợp lệ.
- Trả response theo schema.
- Xử lý error case theo semantics.
- Không bỏ qua field bắt buộc.
- Duy trì tương thích với các consumer được hỗ trợ.

Nếu chỉ tạo contract từ consumer rồi chạy với stub do consumer kiểm soát, test có thể pass dù provider thật không đáp ứng. Cần chạy verification phía provider hoặc có bằng chứng tương đương.

### 4.3. Contract không chỉ là schema

Schema thường mô tả:

- Field.
- Type.
- Required/optional.
- Enum.
- Format.
- Nullability.
- Nested object.
- Array constraints.

Nhưng contract có thể còn chứa semantics:

- Amount dùng minor unit hay decimal.
- Timestamp là instant hay local date.
- Page cursor có ổn định qua request không.
- 404 có nghĩa resource không tồn tại hay bị ẩn do quyền.
- Retry có an toàn với cùng idempotency key không.
- Response 202 nghĩa là accepted hay đã hoàn tất.
- Event được phát trước hay sau commit.

Một JSON schema hợp lệ không đảm bảo semantics đúng. Contract test cần đưa các quy tắc này vào assertion hoặc verification phù hợp.

### 4.4. Contract versioning

Khi schema thay đổi, phân biệt:

- **Backward-compatible:** consumer cũ vẫn hoạt động.
- **Forward-compatible:** consumer mới có thể xử lý response từ provider cũ trong phạm vi quy định.
- **Breaking:** consumer hoặc provider cần thay đổi phối hợp.
- **Additive but semantically breaking:** thêm field hoặc enum mới có thể phá consumer đóng cứng danh sách giá trị.
- **Deprecation:** field hoặc endpoint còn được hỗ trợ trong giai đoạn chuyển tiếp.

Không tự kết luận thêm field luôn tương thích. Một consumer strict deserializer có thể fail khi nhận field mới; một consumer switch exhaustive có thể fail khi nhận enum mới.

## 5. Chọn phạm vi cho validation và business rules

### 5.1. Validation của dữ liệu request

Điều kiện như required field, range, string format hoặc enum thường có thể kiểm tra ở unit level nếu validator là logic độc lập. Cần thêm contract test khi schema công bố cho consumer phải khớp với validation thực tế.

Ví dụ:

- Unit: quantity bằng 0 bị validator từ chối.
- Contract: OpenAPI quy định quantity là integer tối thiểu 1.
- Integration: request đi qua HTTP stack thực sự trả status và error body theo API behavior nếu đây là guarantee của endpoint.

Ba test này chứng minh các khía cạnh khác nhau. Không nhất thiết lặp mọi giá trị ở cả ba level. Chọn các trường hợp đại diện và rủi ro cao.

### 5.2. Business rule

Business rule thường phù hợp với unit test nếu quyết định có thể thực hiện trên dữ liệu đầu vào và model được cung cấp:

- Chỉ đơn PENDING mới được xác nhận.
- Discount không vượt subtotal.
- User chỉ được đặt số lượng theo hạn mức.
- Giao dịch DECLINED không được retry.
- Chỉ vai trò Approver mới được phê duyệt.

Nếu rule phụ thuộc vào state thực tế hoặc tính đồng thời, cần integration test bổ sung. Ví dụ, hai request đồng thời cùng mua đơn vị tồn kho cuối cùng có thể đều pass unit test nhưng chỉ một request được phép commit trong database.

### 5.3. Error mapping

Phân biệt hai tầng:

- Mapping exception nội bộ sang domain error: unit.
- Mapping domain error sang HTTP status, header và body: adapter/API integration hoặc contract, tùy contract cần xác minh.

Ví dụ unit test xác minh lỗi InventoryUnavailable được chuyển thành application result tương ứng. API integration test xác minh response thực có status 409 và body theo schema. Contract test xác minh consumer/provider thống nhất ý nghĩa 409.

## 6. Chọn phạm vi cho persistence và transaction

### 6.1. Query và mapping

Unit test có thể kiểm tra mapper hoặc repository policy thuần. Integration test cần kiểm tra:

- Query thực chạy.
- Mapping cột và kiểu.
- Nullability.
- Foreign key.
- Unique constraint.
- Index hoặc pagination query.
- Migration trên schema thực tế.

Mock repository chỉ chứng minh caller đã gọi method với tham số dự kiến. Nó không chứng minh SQL hay ORM mapping đúng.

### 6.2. Transaction và rollback

Nếu requirement nói nhiều thay đổi phải atomic, integration test là phạm vi phù hợp:

1. Tạo trạng thái ban đầu.
2. Gọi use case.
3. Cố ý làm một bước persistence thất bại.
4. Đọc lại database.
5. Xác minh không có dữ liệu dở dang.

Unit test có thể kiểm tra service yêu cầu rollback hoặc phát sinh exception, nhưng không chứng minh database thực rollback đúng.

### 6.3. Concurrency và isolation

Các điều kiện như “không bán vượt tồn kho”, “không tạo hai bản ghi cùng key” hoặc “chỉ một worker xử lý lease” thường cần integration test với database/lock/constraint thực và điều khiển concurrency.

Unit test vẫn hữu ích để kiểm tra quyết định ở từng nhánh, nhưng không thể chứng minh isolation level, locking hoặc uniqueness enforcement của database.

### 6.4. Mẫu chọn test

| Điều kiện | Unit | Integration | Contract |
|---|---|---|---|
| Tính subtotal | Chính | Không bắt buộc | Không |
| Mapping domain object sang entity | Có thể | Chính cho ORM mapping | Không |
| Unique constraint | Không đủ | Chính | Không |
| Rollback nhiều bảng | Không đủ | Chính | Không |
| Không oversell dưới concurrency | Hỗ trợ logic | Chính | Không |
| Error response công bố | Mapping nội bộ | API stack | Contract nếu consumer cần tương thích |

## 7. Chọn phạm vi cho HTTP API và serialization

### 7.1. Request serialization

Unit test có thể kiểm tra mapper tạo request DTO đúng. Integration hoặc adapter test kiểm tra request thực sau serializer:

- Method và URL.
- Content-Type.
- Authorization header.
- Query/path parameters.
- JSON body.
- Date/time format.
- Encoding.
- Signature.
- Timeout và retry config.

Contract test xác minh request đó phù hợp với contract provider. Một object đúng trước serializer không chứng minh JSON trên wire đúng.

### 7.2. Response deserialization

Unit test phù hợp để kiểm tra mapper xử lý DTO đã tạo. Adapter/integration test cần kiểm tra response bytes hoặc HTTP response thực được deserialize đúng, bao gồm:

- Field optional bị thiếu.
- Null.
- Enum chưa biết.
- Number precision.
- Date/time format.
- Error payload.
- Content-Type không đúng.

Contract test giúp xác nhận provider phát response tương thích với consumer.

### 7.3. HTTP status và error semantics

Nếu requirement quy định 400, 401, 403, 404, 409, 422 hoặc 5xx có ý nghĩa cụ thể, cần kiểm tra đúng tầng:

- Unit: domain/application error mapping.
- API integration: status, headers và body từ HTTP stack.
- Contract: consumer và provider hiểu status/error schema cùng semantics.

Không kết luận status 200 có nghĩa nghiệp vụ thành công nếu API có thể trả accepted/pending hoặc response chứa business error.

### 7.4. Pagination và filtering

- Unit: quy tắc tạo page request hoặc predicate.
- Integration: query, cursor, stable ordering và kết quả qua database.
- Contract: tên tham số, kiểu cursor, response envelope và semantics của next cursor.

Nếu thêm bản ghi giữa các trang có thể làm kết quả thay đổi, cần xác định snapshot guarantee trong contract và thiết kế integration test tương ứng.

## 8. Chọn phạm vi cho message và event

### 8.1. Producer logic

Unit test có thể xác minh application service tạo đúng event object khi trạng thái chuyển thành công. Nó không chứng minh event được ghi hoặc publish đúng cách.

### 8.2. Outbox và transaction

Integration test cần xác minh:

- Business record và outbox record được ghi trong cùng transaction.
- Rollback không để lại outbox event.
- Publisher chỉ đọc event đã commit.
- Retry publish không làm mất event.
- Đánh dấu processed đúng theo policy.

### 8.3. Event contract

Contract test xác minh:

- Event name/type.
- Schema version.
- Required fields.
- Field semantics.
- Compatibility với consumer.
- Enum và timestamp.
- Partition key hoặc ordering key nếu được cam kết.

### 8.4. Consumer processing

Unit test kiểm tra logic consumer trên event mẫu. Integration test kiểm tra broker delivery, ack, retry, dead-letter và persistence. Contract test xác minh consumer chấp nhận event schema do producer phát hành.

### 8.5. Ma trận event

| Điều kiện | Unit | Integration | Contract |
|---|---|---|---|
| Tạo đúng event object | Chính | Không bắt buộc | Có thể |
| Outbox atomic với business data | Không đủ | Chính | Không |
| Message serialize đúng schema | Hỗ trợ mapper | Adapter/broker | Chính cho compatibility |
| Consumer xử lý duplicate | Logic idempotency | Persistence/broker | Contract về delivery semantics |
| Event chỉ sau commit | Không đủ nếu commit thật | Chính | Có thể ghi guarantee |
| Schema mới không phá consumer cũ | Không | Có thể hỗ trợ | Chính |

## 9. Chọn phạm vi cho retry, timeout và idempotency

### 9.1. Retry policy ở service

Unit test phù hợp khi policy nằm trong component:

- Chỉ retry lỗi tạm thời.
- Không retry validation hoặc business decline.
- Số lần thử tối đa.
- Backoff và jitter theo cấu hình.
- Dùng cùng idempotency key.
- Dừng khi hết deadline.

Dùng fake clock hoặc injected scheduler để tránh sleep thật.

### 9.2. Retry ở HTTP client hoặc message broker

Integration test cần kiểm tra retry được cấu hình ở đúng tầng và số network attempts/delivery thực tế. Mock service method không quan sát được retry nội bộ của HTTP client hoặc broker.

### 9.3. Idempotency

Unit test có thể kiểm tra cách tạo key và quyết định xử lý duplicate trong logic thuần. Integration test cần kiểm tra key được lưu với unique constraint, request đồng thời, restart và persistence. Contract test có thể quy định phạm vi key, thời hạn, payload conflict và response khi replay.

### 9.4. Timeout và kết quả không xác định

Khi client timeout, provider có thể đã xử lý request. Unit test có thể kiểm tra policy giữ trạng thái pending hoặc yêu cầu reconciliation. Integration/contract test cần kiểm tra cách hệ thống truy vấn trạng thái hoặc retry an toàn theo contract.

## 10. Chọn phạm vi cho security và authorization

### 10.1. Quyết định quyền

Unit test phù hợp để kiểm tra policy thuần:

- Role và scope.
- Resource ownership.
- Tenant boundary.
- Permission theo trạng thái.
- Deny-by-default.

### 10.2. Middleware và identity integration

Integration test cần xác minh:

- Token được parse/verify.
- Claims được ánh xạ thành principal.
- Middleware truyền principal đúng.
- Authentication failure được chuyển thành HTTP response.
- Policy engine hoặc identity provider adapter được wiring đúng.

### 10.3. Contract và identity provider

Contract test có thể kiểm tra token introspection, JWKS/claims contract, OAuth/OIDC interaction hoặc schema của identity response nếu consumer/provider cần tương thích. Không dùng mock token tự tạo để tuyên bố tích hợp identity provider thật đã hoạt động.

### 10.4. Test theo nhiều boundary

Ví dụ user tenant A gửi request truy cập resource tenant B:

- Unit: policy từ chối khi principal và resource tenant khác nhau.
- Integration: API middleware tạo principal đúng và repository không trả resource khác tenant.
- Contract: API response và error semantics được công bố đúng nếu consumer cần dựa vào chúng.

Không nhất thiết kiểm tra cùng một assertion ba lần. Mỗi test chứng minh một lớp guarantee.

## 11. Chọn phạm vi cho hiệu năng và giới hạn tài nguyên

### 11.1. Unit test cho thuật toán

Có thể dùng unit test để kiểm tra độ phức tạp theo cấu trúc hoặc số bước của thuật toán nếu có metric ổn định. Tuy nhiên, wall-clock timing trong unit test thường nhạy với máy chạy và tải.

### 11.2. Integration/performance test cho query và I/O

Nếu yêu cầu nói số query, latency database, cache hit rate hoặc throughput, cần quan sát database/client thật hoặc môi trường tương thích:

- Số truy vấn.
- Execution plan khi phù hợp.
- Connection pool.
- Payload size.
- I/O.
- Cache behavior.
- Concurrent request.

### 11.3. Contract cho quota và rate limit

Nếu provider công bố quota, rate limit headers, retry-after hoặc giới hạn payload, contract test có thể xác minh semantics của các trường và response. Integration test kiểm tra client xử lý thực tế các response đó.

### 11.4. Không dùng timing assertion tùy tiện

Nếu requirement quy định p95 dưới một ngưỡng, cần test performance với dataset, tải, môi trường và phương pháp đo phù hợp. Một unit test chạy nhanh trong CI không chứng minh SLA production.

## 12. Ma trận chọn phạm vi theo loại điều kiện

Bảng dưới đây là gợi ý bắt đầu. Hãy điều chỉnh theo kiến trúc và nơi guarantee được thực thi.

| Loại điều kiện | Unit | Integration | Contract |
|---|---|---|---|
| Pure business calculation | Chính | Chỉ khi phụ thuộc dữ liệu/hạ tầng | Không |
| Input validation | Chính cho rule | API stack nếu cần response thực | Schema/semantics nếu public |
| Domain state transition | Chính cho transition logic | Khi state được lưu đồng thời | Khi state được trao đổi qua API/event |
| Repository query | Không đủ | Chính | Không |
| Database constraint | Không đủ | Chính | Không |
| Transaction rollback | Hỗ trợ | Chính | Không |
| Concurrent update | Hỗ trợ logic | Chính | Có thể nếu guarantee public |
| HTTP request mapping | Mapper logic | Adapter serialization | Provider compatibility |
| HTTP response parsing | Mapper logic | Adapter response handling | Consumer/provider schema |
| Public API schema | Hỗ trợ mapping | API endpoint behavior | Chính |
| API error semantics | Domain mapping | HTTP response | Consumer/provider compatibility |
| Event creation | Chính cho object | Outbox/publish | Event schema |
| Event delivery | Không đủ | Chính | Delivery guarantee/schema |
| Retry policy | Chính cho quyết định | Retry ở client/broker thật | Retry semantics nếu contract |
| Idempotency | Key logic | Persistence/concurrency | Scope và replay semantics |
| Authorization | Policy logic | Middleware/identity/data boundary | Identity/API contract khi cần |
| Cache behavior | Policy logic | Cache integration | Thường không |
| Query count/latency | Không đủ | Chính/performance | Quota nếu public |
| Serialization format | Mapper | Wire format | Schema compatibility |
| Version compatibility | Không đủ | Hỗ trợ | Chính |
| Third-party error mapping | Mapping nội bộ | Adapter behavior | Provider error contract |

## 13. Một điều kiện có thể cần nhiều cấp độ, nhưng không cần lặp vô ích

### 13.1. Phân chia guarantee

Ví dụ requirement: “Khi thanh toán thành công, đơn chuyển PAID, một capture được ghi nhận, event PaymentSucceeded được phát sau commit và provider nhận request theo schema Payment API.”

Có thể tách:

- Unit: trạng thái và policy khi gateway trả approved.
- Unit: request command chứa amount/currency/key đúng.
- Integration: persistence trạng thái PAID và outbox cùng transaction.
- Integration: publisher chỉ đọc outbox sau commit.
- Contract: request Payment API và response schema.
- Provider verification: provider implementation đáp ứng contract nếu thuộc phạm vi tổ chức.

Mỗi test có vai trò riêng. Không cần tạo một test duy nhất gọi tất cả hệ thống để chứng minh mọi guarantee.

### 13.2. Không lặp cùng assertion ở mọi level

Nếu unit test đã kiểm tra công thức subtotal trên nhiều lớp tương đương, integration test không cần lặp mọi tổ hợp. Integration test có thể dùng một vài ví dụ đại diện để xác minh dữ liệu đi qua database không bị biến đổi sai.

Tương tự, contract test không cần lặp mọi giá trị biên của business calculation nếu contract chỉ quy định schema. Chỉ thêm các trường hợp contract-relevant như missing field, null, enum, format và error semantics.

### 13.3. Khi nên có test trùng ở cấp khác?

Có thể cần kiểm tra cùng một kết quả ở hai cấp nếu failure mode khác nhau:

- Unit xác minh policy retry.
- Integration xác minh HTTP client thực sự retry đúng số lần.

Cùng chủ đề retry nhưng khác tầng và bằng chứng. Đây là bổ sung có chủ đích, không phải duplicate test.

## 14. Ví dụ thực hành: API tạo đơn hàng

### 14.1. Requirement minh họa

- Customer phải Active.
- Mỗi item có quantity từ 1 đến 20.
- Tổng tiền dùng đơn vị tiền nhỏ nhất.
- Discount không vượt subtotal.
- Tồn kho phải đủ tại thời điểm commit.
- Order và order items được lưu atomic.
- Payment request theo contract đã công bố.
- OrderCreated chỉ phát sau commit.
- API response theo schema version 2.

### 14.2. Phân rã điều kiện và chọn level

| Condition ID | Điều kiện | Level chính | Lý do |
|---|---|---|---|
| ORD-01 | Customer Active mới được tạo đơn | Unit | Quy tắc quyết định nghiệp vụ |
| ORD-02 | Quantity trong 1..20 | Unit | Miền giá trị validator |
| ORD-03 | Discount không vượt subtotal | Unit | Công thức và business invariant |
| ORD-04 | Tồn kho đủ tại commit | Integration | Cần persistence/concurrency thực |
| ORD-05 | Order và items atomic | Integration | Cần transaction thật |
| ORD-06 | Payment request đúng schema | Contract | Consumer/provider compatibility |
| ORD-07 | Payment adapter serialize đúng bytes | Integration/adapter | Quan sát wire representation |
| ORD-08 | Event chỉ phát sau commit | Integration | Cần transaction và outbox |
| ORD-09 | Event schema version 2 | Contract | Producer/consumer compatibility |
| ORD-10 | Response body theo API v2 | Contract và API integration | Schema compatibility và endpoint behavior |

### 14.3. Ví dụ unit test

~~~python
def test_discount_cannot_exceed_subtotal():
    order = order_with_items(subtotal_minor=10000)

    result = calculate_total(order, discount_minor=10001)

    assert result.error == "DISCOUNT_EXCEEDS_SUBTOTAL"
~~~

Test này kiểm tra business rule thuần. Nó không cần database hoặc payment provider.

### 14.4. Ví dụ integration test transaction

~~~python
def test_order_and_items_rollback_together(database, order_service):
    database.seed_customer(active=True)
    database.seed_products(stock={"P-1": 5, "P-2": 5})
    database.fail_next_insert_for("order_items", product_id="P-2")

    with expect_error("PERSISTENCE_FAILURE"):
        order_service.create(
            customer_id="C-1",
            items=[item("P-1", 1), item("P-2", 1)]
        )

    assert database.count_orders() == 0
    assert database.count_order_items() == 0
~~~

Test này cần database hoặc test database có transaction behavior tương thích. Mock repository không chứng minh được rollback.

### 14.5. Ví dụ contract test

~~~yaml
interaction:
  description: Create payment intent
  request:
    method: POST
    path: /v2/payment-intents
    headers:
      Content-Type: application/json
      Idempotency-Key: ORDER-100-PAY
    body:
      orderId: ORDER-100
      amountMinor: 125000
      currency: VND
  response:
    status: 201
    body:
      paymentIntentId: PAY-900
      status: REQUIRES_ACTION
~~~

Ví dụ này mô tả một interaction contract. Cần bổ sung các case response khác mà consumer thực sự cần xử lý, như decline, validation error, conflict hoặc provider unavailable. Contract phải lấy từ thỏa thuận hai bên; không tự suy ra status 201 hoặc field name nếu API chưa quy định.

### 14.6. Ví dụ integration test event outbox

~~~python
def test_order_event_is_written_atomically(database, order_service):
    database.begin_test_transaction()

    order_service.create(valid_order())

    order = database.find_order()
    events = database.find_outbox_events()

    assert order.status == "CREATED"
    assert len(events) == 1
    assert events[0].type == "OrderCreated"

    database.rollback_test_transaction()
~~~

Test này xác minh record và outbox cùng được tạo trong database test. Một test khác cần kiểm tra rollback khi tạo order thất bại, và publisher cần test riêng cho việc chỉ gửi event đã commit.

## 15. Ví dụ thực hành: consumer/provider API thay đổi schema

### 15.1. Tình huống

Provider bổ sung enum mới vào field paymentStatus. Consumer hiện tại chỉ xử lý:

- PENDING.
- PAID.
- DECLINED.

Provider bổ sung REQUIRES_ACTION.

### 15.2. Phân loại rủi ro

- Unit: consumer xử lý enum chưa biết theo policy, ví dụ chuyển sang trạng thái cần xử lý hoặc trả lỗi có kiểm soát.
- Contract: xác minh provider có thể phát enum mới và consumer được hỗ trợ xử lý tương thích.
- Integration: nếu enum mới kích hoạt một flow redirect hoặc callback, kiểm tra adapter và persistence trong môi trường tích hợp.

### 15.3. Điều cần làm rõ

- Consumer có phải xử lý mọi enum mới không?
- Unknown enum được reject hay giữ raw value?
- Provider có versioning hoặc capability negotiation không?
- Enum mới có xuất hiện với consumer cũ không?
- Có giai đoạn rollout song song không?

Không xem việc thêm enum là backward-compatible nếu consumer đóng cứng tập giá trị.

## 16. Thiết kế test theo ma trận điều kiện và mức độ rủi ro

### 16.1. Chấm mức rủi ro

Có thể đánh giá theo:

- Impact nếu sai.
- Likelihood thay đổi hoặc lỗi.
- Khả năng phát hiện ở production.
- Mức độ phụ thuộc hệ thống ngoài.
- Khả năng phục hồi hoặc rollback.
- Mức độ nhạy cảm về dữ liệu và quyền.

Không cần công thức phức tạp nếu nhóm đã có risk scale. Điều quan trọng là dùng rủi ro để ưu tiên bằng chứng, không dùng để bỏ qua requirement.

### 16.2. Ưu tiên test level theo rủi ro

Ví dụ:

| Condition | Impact | Test strategy |
|---|---|---|
| Tính tổng tiền | Cao | Unit nhiều biên; integration ví dụ đại diện |
| Transaction ghi đơn | Cao | Integration rollback/commit |
| Payment API schema | Cao | Contract và adapter |
| Màu sắc label | Thấp | Unit hoặc UI test phù hợp |
| Enum provider mới | Cao | Contract compatibility và unit handling |
| N+1 query | Trung bình/cao | Integration/performance |
| Tenant isolation | Rất cao | Unit policy + integration boundary |

### 16.3. Coverage theo điều kiện, không theo số lượng test

Một feature có 100 unit test vẫn có thể không có contract test cho API public. Một integration test lớn có thể không chứng minh tất cả nhánh lỗi. Hãy đo:

- Tỷ lệ condition có test.
- Tỷ lệ condition có source/trace.
- Boundary đã được xác minh.
- Failure mode được bao phủ.
- Consumer/provider versions được kiểm tra.
- Điều kiện chưa rõ hoặc chưa thể test.
- Thời gian và độ ổn định của suite.

Không dùng tổng số test làm thước đo duy nhất cho độ bao phủ có ý nghĩa.

## 17. Các anti-pattern khi chọn test scope

### 17.1. Unit test giả vờ là integration test

Test mock repository và verify save được gọi rồi kết luận dữ liệu đã lưu. Nó chỉ chứng minh lời gọi, không chứng minh persistence.

Cách sửa: giữ unit test để kiểm tra orchestration; thêm integration test với database cho persistence guarantee.

### 17.2. Contract test giả vờ là provider test

Consumer test dùng stub do chính consumer định nghĩa rồi kết luận provider thật tương thích. Stub có thể chứa cùng giả định sai của consumer.

Cách sửa: có provider verification hoặc quy trình contract publication/verification ở phía provider.

### 17.3. Integration test kiểm tra quá nhiều logic

Một test khởi động toàn hệ thống để kiểm tra công thức discount đơn giản. Khi fail, không rõ do logic, database, queue hay cấu hình.

Cách sửa: chuyển rule thuần xuống unit; giữ integration test cho persistence hoặc phối hợp cần xác minh.

### 17.4. Lặp toàn bộ bộ test ở mọi cấp

Cùng một ma trận 100 giá trị được chạy ở unit, integration và contract dù chỉ một cấp có ý nghĩa. Suite chậm, nhiều failure trùng và khó bảo trì.

Cách sửa: phân chia theo guarantee. Unit bao phủ nhiều lớp dữ liệu; integration/contract chọn case đại diện cho boundary và compatibility.

### 17.5. Dùng test double không giống contract

Fake hoặc mock trả response không đúng schema, enum hoặc error semantics. Test pass trong khi adapter thật fail.

Cách sửa: sinh double từ contract được quản lý hoặc kiểm tra double bằng contract verification; cập nhật theo version.

### 17.6. Dùng integration test để thay contract test

Hai dịch vụ chạy cùng môi trường staging và một luồng happy path pass. Điều đó chưa chắc kiểm tra các response hiếm, enum mới, field optional hoặc consumer version cũ.

Cách sửa: thêm contract cases tập trung vào compatibility và error semantics.

### 17.7. Chỉ test happy path

Unit, integration và contract đều có thể pass với một request thành công nhưng fail ở null, timeout, duplicate, schema drift hoặc partial failure.

Cách sửa: xác định failure mode cho từng condition và thêm case tương ứng ở cấp độ có thể quan sát nó.

## 18. Quy trình chọn phạm vi test cho từng điều kiện

1. **Đọc nguồn:** xác định requirement, API contract, business rule, SLA hoặc policy.
2. **Phân rã:** tách câu thành các condition có trigger và expected behavior riêng.
3. **Truy vết:** cấp Condition ID và gắn nguồn.
4. **Xác định nơi thực thi:** function, service, repository, adapter, provider hoặc broker.
5. **Xác định boundary quan sát:** output, state, database, wire request, event hoặc provider response.
6. **Xác định loại bằng chứng:** logic, integration behavior hay compatibility.
7. **Chọn level chính:** unit, integration hoặc contract.
8. **Đánh giá thiếu hụt:** xác định guarantee nào chưa được level đó chứng minh.
9. **Bổ sung level khác khi cần:** mỗi test mới phải có mục tiêu khác hoặc failure mode khác.
10. **Thiết kế case:** positive, negative, boundary, duplicate, timeout và version compatibility theo rủi ro.
11. **Chọn dependency:** double, fake, database, broker, provider stub hoặc provider verification.
12. **Kiểm tra khả năng chẩn đoán:** test fail có chỉ rõ condition và boundary không?
13. **Kiểm tra độ ổn định:** fixture, seed, clock, data isolation và cleanup.
14. **Ưu tiên thực thi:** unit thường chạy thường xuyên; integration/contract chạy theo thay đổi và pipeline phù hợp.
15. **Bảo trì:** xem lại khi requirement, schema, provider hoặc architecture thay đổi.

## 19. Mẫu biểu dùng trong thực tế

### 19.1. Mẫu condition register

| Field | Nội dung |
|---|---|
| Condition ID | COND-001 |
| Requirement ID | REQ-001 |
| Condition | Phát biểu có thể kiểm chứng |
| Trigger | Hành động hoặc sự kiện |
| Preconditions | Dữ liệu và trạng thái |
| Expected behavior | Kết quả bắt buộc |
| Forbidden behavior | Side effect không được xảy ra |
| Execution location | Function/service/adapter/provider |
| Observable boundary | Output/state/database/wire/event |
| Risk | Impact và likelihood |
| Open questions | Điều cần làm rõ |

### 19.2. Mẫu test scope decision

| Field | Nội dung |
|---|---|
| Condition ID | COND-001 |
| Primary level | Unit / Integration / Contract |
| Reason | Vì sao cấp độ này có bằng chứng phù hợp |
| Dependency strategy | Double / Real DB / Broker / Provider verification |
| Observation | Assertion hoặc artifact |
| Limitations | Điều test này chưa chứng minh |
| Complementary test | Test bổ sung nếu cần |
| Execution stage | Local / PR / CI / Scheduled |
| Owner | Người chịu trách nhiệm |

### 19.3. Mẫu ma trận truy vết

| Requirement | Condition | Test ID | Level | Evidence |
|---|---|---|---|---|
| REQ-ORDER-01 | COND-01 | TC-UNIT-01 | Unit | Domain result |
| REQ-ORDER-02 | COND-02 | TC-INT-02 | Integration | Database state |
| API-PAY-01 | COND-03 | TC-CON-03 | Contract | Request/response verification |
| EVT-ORDER-01 | COND-04 | TC-INT-04 | Integration | Outbox and publish trace |
| EVT-ORDER-02 | COND-05 | TC-CON-05 | Contract | Event schema compatibility |

### 19.4. Mẫu phân tích gap

| Field | Nội dung |
|---|---|
| Gap ID | GAP-001 |
| Condition ID | COND-001 |
| Existing test | TC-UNIT-01 |
| Missing guarantee | Database rollback |
| Why existing test is insufficient | Repository đang được mock |
| Required evidence | Database state sau lỗi giữa transaction |
| Proposed level | Integration |
| Priority | Theo risk |
| Status | Open / Covered |

### 19.5. Mẫu review test scope

| Câu hỏi | Kết quả |
|---|---|
| Condition có thể kiểm chứng độc lập không? | Yes / No |
| Nguồn requirement đã rõ chưa? | Yes / No |
| Level đã chọn quan sát đúng nơi thực thi chưa? | Yes / No |
| Test double có che giấu boundary cần xác minh không? | Yes / No |
| Có cần provider verification không? | Yes / No |
| Có kiểm tra semantics ngoài schema không? | Yes / No |
| Failure mode quan trọng đã được bao phủ chưa? | Yes / No |
| Test có lặp assertion ở level khác không? | Yes / No |
| Giới hạn bằng chứng đã ghi rõ chưa? | Yes / No |
| Có traceability hai chiều không? | Yes / No |

## 20. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Chọn level theo tên feature | Một test cố chứng minh nhiều guarantee khác nhau | Phân rã thành condition trước |
| Dùng unit test để chứng minh SQL | Không phát hiện query/mapping/constraint sai | Thêm integration test |
| Dùng mock để chứng minh provider thật | Consumer và provider có thể lệch contract | Provider verification |
| Dùng integration cho mọi rule thuần | Suite chậm và khó chẩn đoán | Chuyển logic thuần xuống unit |
| Coi schema hợp lệ là semantics đúng | Sai amount, timezone, enum hoặc error meaning | Bổ sung semantic contract assertions |
| Chỉ test consumer contract | Không biết provider implementation có đáp ứng không | Verify phía provider |
| Chỉ test provider happy path | Bỏ sót consumer compatibility và error cases | Contract cases cho các response quan trọng |
| Lặp toàn bộ case ở mọi level | Chi phí lớn và failure trùng | Chia guarantee theo level |
| Bỏ qua concurrency | Unit pass nhưng race ở database | Integration test đồng thời |
| Coi publish một lần là delivery một lần | Bỏ sót redelivery và duplicate processing | Integration test broker/consumer |
| Không ghi giới hạn bằng chứng | Reviewer hiểu quá mức kết quả test | Ghi limitations và complementary test |
| Dùng timing trong unit test để chứng minh SLA | Kết quả không ổn định | Performance test phù hợp |
| Không truy vết condition | Không biết requirement nào chưa được test | Condition register và matrix |
| Không cập nhật contract test khi version đổi | False pass hoặc false failure | Quản lý contract version và compatibility |

## 21. Checklist trước khi bàn giao

- [ ] Requirement được phân rã thành các condition độc lập.
- [ ] Mỗi condition có ID, trigger, precondition và expected behavior.
- [ ] Nguồn requirement hoặc contract được ghi lại.
- [ ] Vị trí thực thi và boundary quan sát được xác định.
- [ ] Unit, integration và contract test được phân biệt đúng mục tiêu.
- [ ] Unit test không được dùng làm bằng chứng cho database hoặc provider thật.
- [ ] Integration test có fixture, isolation và cleanup rõ ràng.
- [ ] Contract test xác định rõ consumer, provider và contract version.
- [ ] Provider verification được thực hiện khi cần chứng minh provider đáp ứng contract.
- [ ] Schema và semantic rules đều được xem xét.
- [ ] Transaction, concurrency, retry và idempotency được đặt ở đúng level.
- [ ] Request/response serialization được kiểm tra tại boundary phù hợp.
- [ ] Event schema và delivery behavior được phân biệt.
- [ ] Mỗi test có expected result và evidence rõ.
- [ ] Các failure mode quan trọng được ưu tiên theo rủi ro.
- [ ] Không lặp nguyên bộ test ở mọi level nếu không có lý do.
- [ ] Giới hạn bằng chứng của từng test được ghi lại.
- [ ] Test failure có thể chẩn đoán đến condition và boundary.
- [ ] Có ma trận Requirement–Condition–Test–Evidence.
- [ ] Các điều kiện chưa rõ hoặc chưa được bao phủ được đánh dấu.
- [ ] Kế hoạch thực thi phù hợp tốc độ và độ ổn định của từng level.
- [ ] Thay đổi contract hoặc requirement kích hoạt review các test liên quan.

## Kết luận

Chọn phạm vi unit, integration hoặc contract test cần bắt đầu từ từng condition trong requirement. Unit test chứng minh logic của một đơn vị; integration test chứng minh các thành phần thực phối hợp qua database, adapter, queue hoặc hạ tầng; contract test chứng minh consumer và provider hiểu cùng cấu trúc và semantics đã cam kết. Mỗi cấp độ có giới hạn bằng chứng riêng.

Hãy xác định nơi quy tắc được thực thi, boundary có thể quan sát và failure mode cần phát hiện. Một feature có thể cần nhiều cấp độ, nhưng mỗi test phải có vai trò rõ và không lặp assertion vô ích. Ma trận Requirement–Condition–Test–Evidence giúp nhóm biết điều kiện nào đã được chứng minh, bằng chứng nằm ở đâu và rủi ro nào còn mở. Nhờ đó, test suite bao phủ hành vi quan trọng với chi phí và độ chẩn đoán phù hợp.

