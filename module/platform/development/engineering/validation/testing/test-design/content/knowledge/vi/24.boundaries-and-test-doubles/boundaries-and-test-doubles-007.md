# Xác định phần cần kiểm tra lại với dependency thật

Test double như stub, mock hoặc fake giúp kiểm tra một component trong môi trường nhanh và có thể kiểm soát. Tuy nhiên, test pass với dependency giả lập chưa chứng minh component tích hợp đúng với database, message broker, dịch vụ HTTP hoặc hệ thống bên ngoài thật. Double chỉ mô phỏng những hành vi mà người viết test đã cấu hình; nó có thể bỏ qua khác biệt về giao thức, transaction, serialization, thứ tự sự kiện, timeout, retry hoặc giới hạn của dependency thực tế.

Vì vậy, cần xác định **phần hành vi nào phải được kiểm tra lại với dependency thật**. Không phải mọi test đều cần chạy trên toàn bộ hệ thống thật. Hãy tìm các ranh giới mà hành vi phụ thuộc vào đặc tính triển khai của dependency, đánh giá rủi ro nếu mô phỏng sai và thiết kế một tập contract/integration test đủ để xác minh những điểm đó.

Trong **VALIDATION_TESTING_TEST_DESIGN**, test case cần có đầu vào, kết quả kỳ vọng và khả năng truy vết tới yêu cầu. Bài viết này trình bày cách phân biệt phần có thể kiểm tra bằng double với phần cần dependency thật, cách lựa chọn theo rủi ro và cách thiết kế retest có kiểm soát cho database, message broker và dịch vụ bên ngoài.

## 1. Test double chứng minh được điều gì?

Test double là một đối tượng hoặc thành phần thay thế dependency thật trong một test. Nó cho phép điều khiển đầu vào, kết quả và lỗi để kiểm tra logic của component đang xét.

| Loại double | Vai trò | Ví dụ |
|---|---|---|
| Dummy | Giá trị được truyền vào nhưng không dùng trong test | Một context rỗng để đáp ứng chữ ký hàm |
| Stub | Trả về kết quả đã định trước | Repository trả về một đơn hàng đã biết |
| Mock | Kiểm tra tương tác hoặc lời gọi được mong đợi | Xác minh adapter gọi `publish(event)` đúng một lần |
| Spy | Ghi nhận lời gọi trong khi vẫn có thể thực thi hành vi | Ghi lại tham số gửi tới gateway giả |
| Fake | Triển khai đơn giản nhưng có hành vi thực thi được | Repository in-memory có lưu và truy vấn dữ liệu |

Double hữu ích khi kiểm tra:

- Logic quyết định của component với các kết quả dependency đã biết.
- Cách xử lý lỗi, timeout hoặc phản hồi bất thường được chủ động mô phỏng.
- Số lần gọi, tham số và thứ tự tương tác mà component phải thực hiện.
- Các nhánh khó tái hiện ổn định với dependency thật.
- Các trường hợp biên mà chi phí gọi hệ thống ngoài quá cao.

Nhưng một test double thường không chứng minh được rằng:

- Request thực tế được serialize đúng theo giao thức của dependency.
- Query chạy đúng trên engine database, schema, collation hoặc isolation level thật.
- Transaction, lock, constraint và rollback hoạt động đúng.
- Message broker thực hiện ack, retry, redelivery, partition hoặc ordering như dự kiến.
- Dịch vụ bên ngoài áp dụng đúng hợp đồng, authentication, rate limit và định dạng lỗi.
- Cấu hình mạng, TLS, DNS, credential, timeout và connection pool hoạt động trong môi trường tích hợp.

Điểm mấu chốt là double xác minh cách component phản ứng với mô hình dependency đã dựng; test với dependency thật xác minh mô hình đó có phản ánh triển khai thật hay không.

## 2. Phân định ranh giới cần retest

Trước khi quyết định dùng dependency thật, hãy vẽ ranh giới giữa component đang kiểm thử và các hệ thống mà nó tương tác.

```mermaid
flowchart LR
    A[Test / Caller] --> B[Component under test]
    B --> C[Adapter / Port]
    C --> D[(Real database)]
    C --> E[Message broker]
    C --> F[External service]
    G[Test doubles] -. thay thế trong unit test .-> C
```

Một luồng thường có ba vùng:

1. **Logic nội bộ:** quyết định nghiệp vụ, kiểm tra điều kiện, tính toán và chuyển trạng thái. Phần này thường được kiểm tra tốt bằng unit test và double.
2. **Adapter hoặc lớp tích hợp:** ánh xạ dữ liệu, serialization, query, giao thức, xử lý lỗi và quản lý kết nối. Đây là vùng cần contract test hoặc integration test với dependency thật.
3. **Hành vi xuyên hệ thống:** transaction qua nhiều thành phần, xử lý bất đồng bộ, eventual consistency, retry và side effect. Cần kiểm tra trên môi trường tích hợp đại diện, đôi khi cần end-to-end test có chọn lọc.

Không phải mọi phần của adapter đều cần một kịch bản end-to-end. Có thể kiểm tra mapping thuần bằng unit test; phần phụ thuộc vào driver, giao thức hoặc engine thực tế mới cần chạy với dependency thật.

## 3. Khi nào kết quả từ test double chưa đủ?

Hãy xem xét retest với dependency thật khi một hoặc nhiều điều kiện sau xuất hiện:

- **Hành vi do sản phẩm dependency quyết định:** query planner, transaction isolation, broker acknowledgement hoặc quy tắc retry của nhà cung cấp.
- **Giao thức hoặc serialization quan trọng:** tên header, kiểu dữ liệu, encoding, schema version, signature hoặc cấu trúc lỗi.
- **Tính nhất quán và đồng thời:** nhiều request cập nhật cùng bản ghi, lock, race condition hoặc duplicate delivery.
- **Side effect khó mô phỏng đầy đủ:** ghi dữ liệu, phát message, thu tiền, gửi thông báo hoặc tạo file.
- **Thay đổi dependency hoặc adapter:** nâng phiên bản driver, SDK, schema, broker hoặc API contract.
- **Hậu quả nghiệp vụ cao:** mất tiền, sai tồn kho, mất dữ liệu, cấp quyền sai hoặc xử lý giao dịch lặp.
- **Double quá đơn giản so với dependency:** fake không hỗ trợ transaction, mock không mô phỏng được thứ tự sự kiện hoặc stub luôn trả về phản hồi lý tưởng.
- **Lỗi đã từng xảy ra ở môi trường tích hợp:** lỗi chỉ xuất hiện khi dùng cấu hình, dữ liệu hoặc giao thức thật.

Ngược lại, nếu test chỉ cần xác minh một nhánh logic nội bộ khi repository trả về `not found`, stub có thể là lựa chọn phù hợp. Không cần khởi động database thật cho mọi biến thể của quy tắc nghiệp vụ.

## 4. Phân loại hành vi theo mức cần dependency thật

Có thể dùng bảng sau làm bước đầu khi lập test plan:

| Hành vi cần kiểm tra | Double thường đủ cho | Cần dependency thật để xác minh |
|---|---|---|
| Quy tắc nghiệp vụ | Nhánh quyết định, tính toán, quyền và trạng thái | Một số quy tắc có tác động phụ thuộc constraint hoặc dữ liệu được lưu thật |
| Mapping dữ liệu | Mapping thuần giữa object nội bộ | Schema, kiểu dữ liệu, encoding và serialization qua driver/giao thức |
| Database | Logic chọn repository method, xử lý kết quả giả lập | Query, index, constraint, transaction, lock, isolation, migration |
| Message broker | Cách component tạo event và xử lý response giả lập | Publish/consume, ack, redelivery, ordering, partition, schema registry |
| HTTP dependency | Logic xử lý status code và payload đã định trước | TLS, auth, headers, serialization, contract, timeout và sandbox behavior |
| Retry | Chính sách số lần thử, backoff và nhánh lỗi | Kết nối bị ngắt, timeout thật, duplicate request và khả năng phục hồi |
| Idempotency | Logic phát hiện key trùng trong mô hình giả lập | Unique constraint, race condition và side effect thực tế chỉ xảy ra một lần |
| Observability | Việc tạo log/metric/event ở mức component | Correlation ID, propagation và khả năng quan sát qua nhiều dịch vụ |

Phân loại này không phải quy tắc cứng. Nếu một fake database mô phỏng không đầy đủ transaction semantics, không dùng kết quả từ fake để kết luận về transaction. Nếu broker được triển khai bằng sản phẩm cụ thể, contract của sản phẩm đó cần được xác minh trong môi trường phù hợp.

## 5. Chọn phạm vi retest theo rủi ro

Không thể chạy mọi tổ hợp trên toàn bộ dependency thật với chi phí hợp lý. Hãy ưu tiên theo xác suất xảy ra, tác động và mức độ không chắc chắn của mô hình giả lập.

### 5.1. Các yếu tố đánh giá

- **Impact:** nếu hành vi sai, hậu quả về tiền, dữ liệu, bảo mật hoặc vận hành là gì?
- **Likelihood:** luồng có thường xuyên xảy ra hoặc dễ bị kích hoạt không?
- **Dependency sensitivity:** kết quả có phụ thuộc mạnh vào engine, driver, broker hoặc nhà cung cấp không?
- **Model uncertainty:** double/fake có mô phỏng thiếu hoặc đơn giản hóa hành vi nào?
- **Change exposure:** dependency, SDK, schema, adapter hoặc cấu hình vừa thay đổi không?
- **Detectability:** lỗi có được phát hiện qua log/metric hay chỉ lộ ra khi người dùng bị ảnh hưởng?

### 5.2. Ma trận ưu tiên tham khảo

| Mức ưu tiên | Dấu hiệu | Phạm vi kiểm tra đề xuất |
|---|---|---|
| Cao | Tác động lớn, dependency semantics phức tạp, có thay đổi gần đây hoặc từng có incident | Retest với dependency thật cho luồng chính, biên quan trọng và lỗi phục hồi |
| Trung bình | Có phụ thuộc giao thức hoặc cấu hình nhưng hậu quả giới hạn | Contract test và một tập integration test đại diện |
| Thấp | Logic thuần, dependency ổn định và double mô phỏng đủ hợp đồng cần dùng | Unit test với double; retest thật theo lịch hoặc khi dependency thay đổi |

Không dùng mức ưu tiên thay cho phân tích cụ thể. Một luồng hiếm nhưng có thể gây mất dữ liệu có thể cần ưu tiên cao hơn luồng phổ biến nhưng hậu quả nhỏ.

## 6. Thiết kế retest với database thật

Database thật ở đây là engine database thực tế được dự án hỗ trợ, chạy trong môi trường kiểm thử riêng. Nó có thể là instance tạm, container, ephemeral environment hoặc dịch vụ test được quản lý; không cần dùng dữ liệu hay tài khoản production.

### 6.1. Hành vi cần kiểm tra

- Query và mapping kết quả chạy trên engine thật.
- Constraint như primary key, unique, foreign key, check và not-null.
- Transaction commit/rollback khi có nhiều thao tác.
- Isolation level và race condition trong các cập nhật đồng thời.
- Locking, deadlock và timeout theo cấu hình thực tế.
- Migration từ schema phiên bản trước.
- Collation, timezone, precision và kiểu dữ liệu.
- Connection pool, reconnect và xử lý mất kết nối.

### 6.2. Ví dụ: không tạo hai giao dịch cùng idempotency key

Giả sử yêu cầu quy định cùng một idempotency key chỉ tạo một giao dịch. Unit test với mock repository có thể xác minh service gọi `findByKey` rồi `save` theo thứ tự mong đợi. Nhưng mock không chứng minh unique constraint hoặc transaction bảo vệ dữ liệu khi hai request chạy đồng thời.

Integration test với database thật nên:

1. Tạo schema và unique constraint giống cấu hình được triển khai.
2. Chuẩn bị fixture sạch.
3. Gửi hai request đồng thời với cùng key.
4. Chờ cả hai thao tác hoàn tất.
5. Truy vấn database và xác minh chỉ có một giao dịch nghiệp vụ.
6. Kiểm tra response của hai request theo hợp đồng, kể cả trường hợp một request nhận kết quả đã tồn tại.
7. Dọn dữ liệu và xác nhận test có thể chạy lại.

| Test ID | Đầu vào / điều kiện | Kết quả kỳ vọng | Vì sao cần DB thật |
|---|---|---|---|
| DB-IDEM-01 | Hai request đồng thời, cùng key | Chỉ một bản ghi giao dịch | Kiểm tra unique constraint và race condition |
| DB-TX-02 | Ghi header thành công nhưng ghi detail thất bại | Không còn dữ liệu dở dang nếu hợp đồng yêu cầu atomicity | Kiểm tra transaction rollback |
| DB-MIG-03 | Nâng schema từ phiên bản trước | Dữ liệu cũ vẫn đọc đúng và constraint mới được áp dụng | Kiểm tra migration trên engine thực |

### 6.3. Kiểm soát test database

- Dùng database/schema riêng cho test.
- Tạo và hủy dữ liệu bằng fixture hoặc transaction phù hợp.
- Không phụ thuộc thứ tự test hoặc dữ liệu còn sót từ lần chạy trước.
- Ghi phiên bản engine, driver, migration và isolation level.
- Dùng dữ liệu tổng hợp; không sao chép thông tin nhạy cảm.
- Nếu test concurrency, xác định đồng hồ chờ, số worker và điều kiện đồng bộ rõ ràng.

## 7. Thiết kế retest với message broker thật

Mock publisher có thể chứng minh component gọi hàm publish với payload mong muốn. Nó không chứng minh broker nhận message, lưu message, phân phối, retry hoặc xác nhận acknowledgement đúng.

### 7.1. Hành vi cần xác minh

- Topic/queue/exchange và routing key được cấu hình đúng.
- Payload được serialize theo schema và version đúng.
- Consumer nhận và deserialize message thực tế.
- Ack/nack, redelivery và dead-letter policy hoạt động đúng.
- Ordering và partition key phù hợp yêu cầu.
- Consumer xử lý duplicate message an toàn.
- Message không bị mất khi producer hoặc consumer gặp lỗi trong phạm vi bảo đảm của broker.
- Correlation ID và metadata được truyền qua ranh giới.

### 7.2. Ví dụ: xử lý message lặp

Giả sử consumer nhận sự kiện `OrderPaid` và cập nhật trạng thái đơn. Unit test có thể mock repository và xác minh hàm cập nhật chỉ được gọi theo logic dự kiến. Nhưng broker có thể redeliver message sau khi consumer xử lý xong nhưng chưa ack.

Integration test cần đưa cùng message qua broker hai lần hoặc mô phỏng redelivery theo cơ chế thật, sau đó xác minh:

- Đơn chỉ chuyển sang `Paid` một lần về mặt nghiệp vụ.
- Không tạo hai hóa đơn hoặc hai lần gửi thông báo.
- Consumer ack đúng theo chính sách.
- Nếu xử lý thất bại tạm thời, message được retry hoặc đưa vào dead-letter theo cấu hình.

| Test ID | Tình huống | Kết quả kỳ vọng |
|---|---|---|
| MQ-ACK-01 | Consumer xử lý message hợp lệ | Message được ack sau khi xử lý thành công |
| MQ-REDELIVERY-02 | Cùng message được giao lại | Không tạo side effect nghiệp vụ trùng |
| MQ-RETRY-03 | Consumer lỗi tạm thời | Retry theo policy, không mất message trong phạm vi bảo đảm |
| MQ-DLQ-04 | Message không thể xử lý sau số lần retry quy định | Message tới dead-letter queue và có metadata truy vết |

### 7.3. Điều kiện môi trường

Dùng broker cùng loại hoặc cấu hình tương thích với môi trường triển khai. Nếu dự án dùng tính năng đặc thù của sản phẩm, fake hoặc broker khác không đủ để xác minh. Ghi phiên bản broker, topology, retention, retry policy và schema registry nếu có.

## 8. Thiết kế retest với HTTP service hoặc nhà cung cấp bên ngoài

Stub HTTP rất hữu ích để kiểm tra mọi nhánh response: thành công, lỗi xác thực, lỗi nghiệp vụ, rate limit, timeout và payload sai. Nhưng stub không xác minh service thật có chấp nhận request đúng như dự kiến hay không.

### 8.1. Phần cần kiểm tra

- URL, method, header và content type.
- Authentication, token scope, chữ ký và thời hạn credential.
- Serialization, encoding và trường bắt buộc.
- Mã trạng thái và cấu trúc response thực tế.
- Quy tắc idempotency của nhà cung cấp.
- Rate limit, retry-after, timeout và lỗi mạng.
- Callback/webhook, chữ ký webhook và xử lý sự kiện lặp.
- Phiên bản API và tương thích khi nhà cung cấp thay đổi.

### 8.2. Ví dụ: tích hợp cổng thanh toán

Unit test với stub có thể ép gateway trả `DECLINED` hoặc `TIMEOUT` để kiểm tra service cập nhật trạng thái đơn. Integration test với sandbox của nhà cung cấp xác minh request thật được chấp nhận, chữ ký và header hợp lệ, mapping response đúng và callback có thể được xác minh.

| Test ID | Phạm vi | Kết quả kỳ vọng |
|---|---|---|
| PAY-UNIT-01 | Stub trả `DECLINED` | Đơn không chuyển sang Paid; lỗi được ánh xạ đúng |
| PAY-SBX-02 | Gửi giao dịch thử tới sandbox | Request được sandbox nhận và trả response theo contract |
| PAY-SBX-03 | Callback hợp lệ có chữ ký | Trạng thái cập nhật đúng một lần |
| PAY-SBX-04 | Callback lặp hoặc đến muộn | Không tạo giao dịch hoặc side effect trùng; xử lý theo state machine |
| PAY-SBX-05 | Credential hết hạn hoặc scope sai | Lỗi xác thực được nhận diện, không đánh dấu thanh toán thành công |

Không dùng giao dịch tiền thật để kiểm tra thông thường. Dùng sandbox, test credential hoặc môi trường được nhà cung cấp chỉ định; xác nhận rõ các hành động sandbox có side effect mô phỏng nào và giới hạn nào khác production.

## 9. Contract test và integration test bổ sung cho nhau

Contract test xác minh hai phía đồng ý về cấu trúc và quy tắc giao tiếp. Tùy cách triển khai, contract có thể được kiểm tra bằng provider verification, consumer-driven contract hoặc schema validation. Integration test xác minh các thành phần thực sự tương tác được trong môi trường đại diện.

| Loại test | Trọng tâm | Có cần dependency thật không? |
|---|---|---|
| Unit test với double | Logic component và phản ứng với kết quả đã điều khiển | Không |
| Consumer contract test | Request/response hoặc message mà consumer kỳ vọng | Có thể dùng mock/provider state; không nhất thiết gọi provider thật |
| Provider contract verification | Provider thực tế đáp ứng contract đã công bố | Thường cần provider implementation hoặc môi trường verification phù hợp |
| Integration test | Adapter và dependency thực sự kết nối, trao đổi dữ liệu | Có |
| End-to-end test | Luồng nghiệp vụ xuyên nhiều hệ thống | Có, nhưng nên giới hạn số lượng và phạm vi |

Contract test giúp phát hiện sai lệch giao tiếp sớm và nhanh. Integration test phát hiện vấn đề mà contract tĩnh không thể bao quát, như cấu hình kết nối, transaction, serialization thực tế hoặc broker semantics. Không nên xem một trong hai là thay thế hoàn toàn cho bên còn lại.

## 10. Quyết định phần nào cần retest: phương pháp từng bước

1. **Liệt kê dependency:** database, broker, HTTP service, file system, cache, identity provider, clock hoặc hệ thống khác.
2. **Xác định boundary:** adapter, port, SDK, driver và nơi dữ liệu đi qua.
3. **Liệt kê hành vi được double mô phỏng:** response, lỗi, thứ tự, side effect và trạng thái.
4. **Tìm khác biệt có thể tồn tại:** giao thức, transaction, consistency, timeout, ordering, auth, schema và concurrency.
5. **Đánh giá rủi ro:** impact, likelihood, dependency sensitivity, uncertainty và thay đổi gần đây.
6. **Chọn bằng chứng:** unit test, contract test, integration test hoặc E2E có mục tiêu.
7. **Chọn test đại diện:** happy path, boundary, lỗi quan trọng, retry, duplicate và recovery theo rủi ro.
8. **Chuẩn bị môi trường:** sandbox hoặc dependency thật cô lập, fixture, credential, reset và cleanup.
9. **Thực thi và quan sát:** xác minh cả request/response, dữ liệu lưu, message, side effect và log.
10. **Truy vết và duy trì:** liên kết test với requirement, contract, dependency version và quyết định phạm vi retest.

### 10.1. Bảng quyết định mẫu

| Câu hỏi | Nếu có | Hướng xử lý |
|---|---|---|
| Hành vi có phụ thuộc semantics riêng của dependency không? | Có | Retest với đúng loại dependency hoặc môi trường tương thích |
| Double có mô phỏng transaction/order/retry đầy đủ không? | Không | Tạo integration test cho đặc tính đó |
| Dependency hoặc adapter vừa nâng phiên bản? | Có | Chạy contract và integration regression liên quan |
| Hậu quả sai lệch có lớn không? | Có | Ưu tiên dependency thật cho luồng chính và failure recovery |
| Hành vi chỉ là logic nội bộ, kết quả dependency đã được kiểm soát? | Có | Unit test với double thường đủ |
| Nhà cung cấp không có sandbox hoặc không thể kiểm thử trực tiếp? | Có | Dùng contract verification, simulator chính thức và ghi rõ giới hạn bằng chứng |

## 11. Xác định tập retest tối thiểu có ý nghĩa

Một tập retest không cần lặp lại mọi tổ hợp đã có trong unit test. Hãy chọn những ca xác minh đặc tính mà double không thể chứng minh.

Với mỗi dependency, cân nhắc tối thiểu:

- Một happy path qua giao thức thật.
- Một trường hợp biên của schema hoặc kiểu dữ liệu.
- Một failure mode quan trọng như timeout, unavailable hoặc authentication failure.
- Một trường hợp retry hoặc duplicate nếu dependency có thể giao lặp.
- Một kiểm tra trạng thái/dữ liệu cuối cùng sau tương tác.
- Một kiểm tra cleanup và khả năng chạy lặp lại.

Đây là điểm bắt đầu, không phải danh sách bắt buộc cho mọi dependency. Nếu dependency không hỗ trợ retry hoặc không có side effect, bỏ trường hợp không liên quan và ghi lý do. Với luồng tài chính hoặc dữ liệu quan trọng, có thể cần thêm concurrency, rollback và reconciliation.

## 12. Quản lý dữ liệu, môi trường và tính tái lập

Test với dependency thật thường chậm và dễ bị ảnh hưởng bởi môi trường hơn unit test. Nếu không kiểm soát, kết quả có thể flaky hoặc tạo side effect khó dọn dẹp.

### 12.1. Cô lập môi trường

- Dùng instance, schema, namespace, topic hoặc tenant riêng cho test.
- Ưu tiên container/ephemeral environment hoặc sandbox chính thức.
- Không trỏ test tự động tới production.
- Cấp credential có quyền tối thiểu và giới hạn phạm vi dữ liệu.
- Chỉ dùng dữ liệu tổng hợp hoặc dữ liệu đã được phép sử dụng.

### 12.2. Reset và cleanup

- Chuẩn bị fixture xác định trước mỗi test.
- Dùng ID duy nhất hoặc namespace riêng để tránh va chạm.
- Dọn dữ liệu, message, file hoặc giao dịch mô phỏng sau khi test.
- Nếu không thể rollback, có quy trình cleanup hoặc expiry rõ ràng.
- Đảm bảo test thất bại giữa chừng vẫn không để lại dữ liệu làm hỏng lần chạy sau.

### 12.3. Kiểm soát tính không ổn định

- Ghi phiên bản dependency, driver, SDK, schema và cấu hình.
- Đồng bộ clock hoặc dùng thời gian giả lập nếu dependency cho phép.
- Dùng timeout hữu hạn và retry có giới hạn.
- Chờ điều kiện hoàn tất có thể quan sát thay vì sleep cố định.
- Ghi correlation ID, request ID và timestamp để truy vết.
- Phân biệt lỗi sản phẩm với lỗi môi trường, quota hoặc sandbox.

## 13. Ví dụ ma trận phân bổ test double và dependency thật

Giả sử service xử lý đơn hàng dùng database, broker và payment provider:

| Yêu cầu / hành vi | Unit với double | Contract test | Integration với dependency thật |
|---|---|---|---|
| Tính tổng và giảm giá | Bao phủ đầy đủ lớp và biên | Không cần nếu không có contract ngoài | Chỉ kiểm tra mapping/persist tổng tiền khi cần |
| Lưu đơn và chi tiết atomic | Có thể mô phỏng lỗi repository | Không đủ để chứng minh transaction | Kiểm tra rollback trên DB thật |
| Tạo thanh toán | Bao phủ mapping trạng thái và nhánh lỗi | Xác minh request/response contract | Gọi sandbox và xác minh giao dịch thử |
| Phát `OrderCreated` | Xác minh payload và số lần gọi publisher | Kiểm tra schema event | Publish/consume qua broker thật |
| Xử lý message lặp | Bao phủ logic idempotent với fake | Xác minh schema và consumer contract | Kiểm tra redelivery và side effect trên broker/DB |
| Timeout nhà cung cấp | Mô phỏng timeout và nhánh retry | Kiểm tra kiểu lỗi trong contract | Một số ca sandbox/network fault có kiểm soát |

Ma trận giúp nhìn ra phần nào đã được kiểm tra ở mức logic và phần nào còn thiếu bằng chứng tích hợp. Nếu một hành vi có hậu quả lớn nhưng chỉ có mock test, đó là ứng viên rõ ràng cho retest với dependency thật.

## 14. Khi dependency thật không thể dùng trong mọi test

Một số dependency đắt, giới hạn quota, không có sandbox hoặc không thể tạo lỗi theo yêu cầu. Trong trường hợp đó, có thể phối hợp nhiều nguồn bằng chứng:

- Consumer/provider contract test.
- Simulator hoặc sandbox chính thức.
- Test double cho lỗi hiếm và nhánh khó tái lập.
- Integration test định kỳ trong môi trường có kiểm soát.
- Canary hoặc synthetic monitoring sau triển khai, theo quy trình vận hành được phê duyệt.
- Review cấu hình và bằng chứng từ nhà cung cấp.

Hãy ghi rõ giới hạn. Ví dụ, test với simulator chứng minh component tuân theo mô hình simulator; nó không chứng minh hoàn toàn hành vi của nhà cung cấp thật. Đừng mô tả mức bằng chứng cao hơn những gì đã kiểm tra.

## 15. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Tin rằng mock pass nghĩa là tích hợp đúng | Bỏ sót sai lệch giao thức hoặc cấu hình | Bổ sung contract/integration test tại boundary |
| Dùng dependency thật cho mọi unit test | Test chậm, khó cô lập và khó xác định nguyên nhân | Giữ logic nội bộ ở unit level; retest đúng phần phụ thuộc semantics |
| Fake database nhưng kết luận transaction đúng | Fake có thể không mô phỏng isolation và rollback | Xác minh transaction trên engine thật |
| Chỉ kiểm tra publisher được gọi | Không biết broker có nhận và phân phối message không | Kiểm tra publish/consume qua broker thật |
| Chỉ kiểm tra response thanh toán | Bỏ sót giao dịch trùng hoặc callback sai | Kiểm tra transaction reference, trạng thái và side effect |
| Retest trên production | Có thể tạo giao dịch hoặc thay đổi dữ liệu thật | Dùng sandbox hoặc môi trường test cô lập |
| Không reset dữ liệu | Test phụ thuộc thứ tự và gây flaky | Dùng fixture riêng và cleanup xác định |
| Không ghi phiên bản dependency | Khó tái lập sau khi SDK/engine đổi | Ghi version, config và contract baseline |
| Retest toàn bộ nhưng không theo rủi ro | Tốn thời gian, ít tập trung vào điểm yếu | Ưu tiên boundary có semantics và hậu quả cao |

## 16. Checklist xác định phần cần kiểm tra lại với dependency thật

- Đã liệt kê dependency và boundary liên quan chưa?
- Đã ghi rõ điều gì được stub/mock/fake mô phỏng chưa?
- Có hành vi nào phụ thuộc engine, giao thức hoặc provider semantics không?
- Transaction, concurrency, ordering, retry và idempotency đã có bằng chứng phù hợp chưa?
- Schema, serialization, authentication và version compatibility đã được xác minh chưa?
- Các điểm có impact cao đã được ưu tiên không?
- Test double có đang mô phỏng một hợp đồng không đúng hoặc quá đơn giản không?
- Đã có contract test và integration test cho các ranh giới quan trọng chưa?
- Môi trường test có cô lập, có cleanup và credential phù hợp không?
- Kết quả có thể truy vết tới requirement, dependency version và test ID không?
- Các giới hạn khi không thể dùng dependency thật có được ghi rõ không?

## 17. Kết luận

Test double giúp kiểm tra logic nhanh và có kiểm soát, nhưng không chứng minh các đặc tính do dependency thật quyết định. Hãy retest những phần phụ thuộc vào giao thức, serialization, transaction, consistency, concurrency, ordering, retry, idempotency, authentication và cấu hình triển khai. Chọn phạm vi theo rủi ro và mức độ mà double đơn giản hóa hành vi thật.

Một chiến lược cân bằng dùng unit test với double để bao phủ nhiều quy tắc và failure branch, contract test để xác minh thỏa thuận giao tiếp, integration test để kiểm tra tương tác với dependency thật và một số E2E có chọn lọc để xác nhận luồng xuyên hệ thống. Mỗi test cần có đầu vào, expected result, dữ liệu và bằng chứng rõ; môi trường cần cô lập và tái lập được. Nhờ đó, nhóm biết chính xác phần nào đã được kiểm chứng bằng mô phỏng và phần nào đã được xác minh với dependency triển khai thực tế.
