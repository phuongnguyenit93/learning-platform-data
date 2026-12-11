# Nhận diện test pass do giả lập không phản ánh hợp đồng thực tế

Một test có thể PASS dù hệ thống tích hợp thật vẫn lỗi. Điều này thường xảy ra khi test thay dịch vụ phụ thuộc bằng mock, stub hoặc fake có hành vi đơn giản hơn provider thật. Test xác nhận được logic của thành phần đang kiểm tra trong điều kiện giả lập, nhưng không chứng minh hai hệ thống thực sự hiểu đúng giao thức, schema, quy tắc xác thực, lỗi, timeout hoặc ngữ nghĩa dữ liệu.

Trong vận hành kiểm thử, giả lập là công cụ hữu ích để tạo điều kiện xác định, cô lập lỗi và chạy nhanh. Rủi ro xuất hiện khi nhóm diễn giải kết quả giả lập như bằng chứng cho tích hợp thật. Một mock được lập trình để trả về HTTP 200 với JSON hợp lệ theo mong đợi có thể khiến test pass ngay cả khi API thật đã đổi tên trường, thay mã lỗi, yêu cầu header mới hoặc áp dụng quy tắc retry khác.

Bài này hướng dẫn phân biệt mức độ bằng chứng từ mock, stub, fake và sandbox; nhận diện các dấu hiệu test pass giả tạo; kiểm tra hợp đồng giữa consumer và provider; thiết kế test theo nhiều lớp; và ghi nhận giới hạn để kết luận không vượt quá điều đã được xác minh.

## 1. Phân biệt kết quả test với phạm vi bằng chứng

Trạng thái PASS chỉ có ý nghĩa trong phạm vi điều kiện mà test thực sự kiểm tra. Khi một dependency được giả lập, test không gọi provider thật và không thể tự chứng minh provider đang tuân thủ hành vi giả lập đó.

Ví dụ, service đặt hàng gọi dịch vụ thanh toán. Test tạo mock thanh toán trả về:

~~~json
{
  "status": "APPROVED",
  "transactionId": "txn-test-001"
}
~~~

Sau đó kiểm tra service trả về trạng thái đơn hàng đã thanh toán. Kết quả PASS chứng minh code xử lý đúng response mà mock cung cấp. Nó chưa chứng minh:

- Provider thật trả đúng cấu trúc JSON này.
- Provider dùng đúng kiểu dữ liệu và tên trường.
- HTTP status, header và content type phù hợp.
- Cơ chế xác thực và quyền truy cập hoạt động.
- Provider xử lý idempotency key đúng.
- Timeout, retry, rate limit và lỗi mạng được xử lý đúng.
- Giao dịch thực sự được ghi nhận ở hệ thống thanh toán.

Vì vậy, báo cáo nên nói rõ test đang xác minh logic nội bộ, hợp đồng giao tiếp hay tích hợp thực tế.

## 2. Mock, stub, fake và service ảo khác nhau thế nào?

Các thuật ngữ có thể được dùng hơi khác nhau giữa nhóm và framework. Cần thống nhất cách gọi trong dự án.

| Loại | Mục đích | Đặc điểm | Giới hạn chính |
|---|---|---|---|
| Stub | Trả về câu trả lời định trước | Cung cấp dữ liệu cho tình huống test | Không mô phỏng đầy đủ quy tắc provider |
| Mock | Thiết lập kỳ vọng và xác minh tương tác | Kiểm tra lời gọi, tham số, số lần gọi hoặc thứ tự | Có thể xác nhận implementation detail thay vì hợp đồng |
| Fake | Cài đặt đơn giản nhưng có hành vi thực thi | Có thể lưu dữ liệu trong bộ nhớ hoặc mô phỏng repository | Không tương đương mọi đặc tính của hệ thống thật |
| Simulator | Mô phỏng một phần hành vi hoặc trạng thái hệ thống | Có thể có nhiều trạng thái và kịch bản | Phạm vi mô phỏng có giới hạn |
| Service virtualization | Thay thế dịch vụ phụ thuộc qua giao thức mạng | Consumer gọi endpoint giả lập như một service | Chỉ đáng tin trong phạm vi cấu hình và model được duy trì |
| Sandbox của provider | Môi trường thử nghiệm do nhà cung cấp vận hành | Dùng endpoint, credential và quy tắc thử nghiệm của provider | Có thể khác production về dữ liệu, quota, cấu hình hoặc tính sẵn sàng |

Mock và stub thường nằm trong process của test. Service virtualization thường đứng ở ranh giới mạng và có thể mô phỏng HTTP, messaging hoặc giao thức khác. Sandbox có provider thật ở phía sau, nhưng vẫn là môi trường thử nghiệm với các giới hạn riêng.

Không nên gọi tất cả các loại trên là “API thật”. Ghi chính xác loại dependency được dùng trong mỗi test.

## 3. Khi nào giả lập là lựa chọn đúng?

Giả lập đặc biệt hữu ích khi mục tiêu là kiểm tra logic của consumer trong những điều kiện có thể kiểm soát.

Các trường hợp phù hợp:

- Kiểm tra consumer xử lý response thành công và lỗi.
- Tạo timeout, lỗi mạng hoặc response bất thường khó tái hiện ổn định.
- Kiểm tra logic retry, fallback và circuit breaker.
- Tách test đơn vị khỏi tốc độ hoặc tính sẵn sàng của dịch vụ ngoài.
- Tránh tạo giao dịch thật hoặc tác động đến hệ thống bên ngoài.
- Kiểm tra nhánh hiếm như rate limit, token hết hạn hoặc provider trả dữ liệu không đầy đủ.
- Giữ test chạy nhanh và xác định trong CI.

Giả lập cần phản ánh hợp đồng mà consumer được phép dựa vào. Nếu mock được viết chỉ để thỏa mãn code hiện tại, nó có thể xác nhận một giả định sai. Ví dụ, consumer mong response luôn có trường customerId dù hợp đồng provider cho phép trường này vắng mặt; mock luôn điền trường đó sẽ che lỗi xử lý null hoặc optional field.

## 4. Dấu hiệu test pass do giả lập quá dễ dãi

Một số dấu hiệu thường gặp:

- Mock trả về response thành công cố định cho mọi request.
- Mock chấp nhận bất kỳ URL, header, query parameter hoặc payload nào.
- Mock không kiểm tra kiểu dữ liệu, field bắt buộc, enum hoặc format.
- Mock bỏ qua xác thực, authorization và tenant boundary.
- Mock không mô phỏng timeout, retry-after, rate limit hoặc lỗi kết nối.
- Mock được cập nhật cùng lúc với consumer mà không có kiểm tra độc lập với provider.
- Test chỉ xác minh mock đã được gọi, không kiểm tra nội dung request.
- Fake bỏ qua transaction, concurrency, persistence hoặc thứ tự sự kiện.
- Sandbox chỉ được kiểm tra một happy path với một tài khoản.
- Contract hoặc schema không có owner và không được cập nhật khi provider thay đổi.

Một dấu hiệu quan trọng là test chỉ có thể pass nếu mock được cấu hình đúng theo kỳ vọng của chính test. Nếu mock và assertion được tạo từ cùng một giả định không được kiểm chứng, hai phần có thể cùng sai nhưng vẫn nhất quán với nhau.

## 5. Ví dụ: mock xác nhận logic nhưng bỏ sót sai hợp đồng

Giả sử consumer gửi yêu cầu tạo thanh toán. Hợp đồng provider yêu cầu trường JSON là `amountMinor`, đơn vị là đơn vị tiền nhỏ nhất, và header `Idempotency-Key`.

Code consumer lại gửi:

~~~json
{
  "amount": 1250,
  "currency": "VND"
}
~~~

Mock test có thể chỉ kiểm tra endpoint đã được gọi và trả response thành công:

~~~java
when(paymentClient.charge(any()))
    .thenReturn(new PaymentResult("APPROVED", "txn-01"));
~~~

Test service pass vì mock không xác minh request thực tế. Nhưng provider có thể từ chối request do thiếu `amountMinor` hoặc idempotency header.

Cách cải thiện là xác minh request ở ranh giới consumer:

~~~java
ArgumentCaptor<PaymentRequest> captor =
    ArgumentCaptor.forClass(PaymentRequest.class);

verify(paymentClient).charge(captor.capture());

PaymentRequest request = captor.getValue();
assertEquals(1250, request.amountMinor());
assertEquals("VND", request.currency());
assertNotNull(request.idempotencyKey());
~~~

Ví dụ trên kiểm tra object mà consumer đưa cho client. Nếu serialization, HTTP header hoặc adapter có thể làm biến đổi request, cần thêm test ở lớp HTTP client hoặc contract test để xác minh dữ liệu được gửi trên wire.

## 6. Kiểm tra request thực sự được gửi

Một mock ở tầng service có thể chỉ nhìn thấy object trước khi serialize. Những lỗi ở tầng HTTP adapter vẫn có thể lọt qua:

- Sai path hoặc HTTP method.
- Sai tên header hoặc thiếu header bắt buộc.
- Sai content type hoặc accept header.
- Sai encoding hoặc serialization.
- Sai cách truyền query parameter.
- Sai cách xử lý URL path và percent encoding.
- Sai timeout hoặc cấu hình TLS.
- Token được gắn sai audience hoặc sai scope.

Có thể dùng mock HTTP server như WireMock hoặc công cụ tương tự để nhận request thật từ HTTP client của ứng dụng. Test sau đó kiểm tra method, URL, header và body.

Ví dụ WireMock theo phong cách Java:

~~~java
stubFor(post(urlEqualTo("/v1/payments"))
    .withHeader("Content-Type", containing("application/json"))
    .withHeader("Idempotency-Key", matching(".+"))
    .withRequestBody(matchingJsonPath("$.amountMinor", equalTo("1250")))
    .willReturn(aResponse()
        .withStatus(201)
        .withHeader("Content-Type", "application/json")
        .withBody("""
            {
              "status": "APPROVED",
              "transactionId": "txn-test-001"
            }
            """)));
~~~

Đây vẫn là server giả lập. Nó giúp kiểm tra request trên giao thức HTTP và cách client xử lý response, nhưng chưa chứng minh provider thật có cùng hành vi. Độ tin cậy phụ thuộc vào việc stub được đối chiếu với hợp đồng chính thức và được provider verification hoặc sandbox test hỗ trợ.

## 7. Hợp đồng tích hợp gồm những gì?

Hợp đồng (contract) mô tả cách consumer và provider giao tiếp. Hợp đồng có thể là OpenAPI, AsyncAPI, schema message, tài liệu giao thức, protobuf definition hoặc consumer-driven contract.

Một hợp đồng thường bao gồm:

- Endpoint, method, operation hoặc message topic.
- Request path, query, header và body.
- Kiểu dữ liệu, trường bắt buộc, optional field và enum.
- Format ngày giờ, tiền tệ, số thập phân và timezone.
- Authentication, authorization, scope và tenant.
- Response status, header và body.
- Mã lỗi và cấu trúc lỗi.
- Quy tắc idempotency, pagination và ordering.
- Timeout, retry, rate limit và retry-after nếu được định nghĩa.
- Event ordering, delivery guarantee và schema version với hệ thống bất đồng bộ.
- Quy tắc tương thích khi thêm, sửa hoặc loại bỏ trường.

Một tài liệu mô tả API không nhất thiết bao quát mọi đặc tính vận hành. Ví dụ, OpenAPI có thể mô tả response và status code nhưng không đủ để chứng minh rate limit thực tế, độ trễ hoặc khả năng sẵn sàng của provider.

## 8. Consumer-driven contract testing

Consumer-driven contract testing kiểm tra các tương tác mà consumer thực sự cần provider hỗ trợ. Consumer định nghĩa kỳ vọng về request và response; contract được lưu và provider xác minh rằng implementation của mình đáp ứng các tương tác đó.

Luồng khái quát:

~~~text
Consumer test
     |
     v
Define expected request/response
     |
     v
Publish versioned contract
     |
     v
Provider verification
     |
     v
Compatibility result
     |
     v
Deploy / release decision
~~~

Quy trình thường gồm:

1. Consumer viết test cho một tương tác cần thiết.
2. Contract tool ghi lại request và response kỳ vọng.
3. Contract được publish với consumer version và provider version hoặc branch.
4. Provider chạy verification trên implementation của mình.
5. Kết quả được lưu và liên kết với build.
6. Pipeline kiểm tra compatibility trước khi triển khai hoặc phát hành.

Pact là một ví dụ về hệ sinh thái consumer-driven contract testing. Công cụ cụ thể không quan trọng bằng việc contract được version hóa, provider thực sự xác minh và kết quả được kiểm tra trong pipeline.

## 9. Provider verification không giống chạy mock test

Mock test thường chạy ở phía consumer với response giả lập. Provider verification chạy các tương tác contract đối với provider implementation hoặc môi trường verification phù hợp.

Provider verification cần xác nhận:

- Provider nhận được request có cấu trúc như contract.
- Provider trả response có status và body tương thích.
- Trường bắt buộc, optional và enum tuân theo contract.
- Authentication hoặc provider state được thiết lập phù hợp.
- Những trạng thái dữ liệu được yêu cầu có thể được chuẩn bị.
- Provider không thay đổi hành vi đã công bố mà không cập nhật contract.

Một provider verification pass cho biết các interaction được xác minh tương thích trong điều kiện verification. Nó không tự chứng minh mọi luồng production, hiệu năng, độ sẵn sàng hoặc cấu hình triển khai đều đúng.

Nếu provider verification chỉ dùng một test database hoặc stub downstream, ghi rõ ranh giới đó. Tránh tuyên bố toàn bộ tích hợp đã được kiểm tra end-to-end khi một phần dependency vẫn giả lập.

## 10. Kiểm tra schema và serialization độc lập

Một trong những nguồn gây lỗi phổ biến là schema drift: consumer và provider không còn thống nhất về cấu trúc hoặc ngữ nghĩa dữ liệu.

Cần kiểm tra:

- Tên và kiểu dữ liệu của field.
- Field required và optional.
- Nullable so với absent.
- Enum values và cách xử lý giá trị chưa biết.
- Numeric precision, scale và đơn vị.
- Timestamp format, timezone và độ chính xác.
- Encoding, escaping và Unicode.
- Nested object, array và cardinality.
- Unknown field policy.
- Versioning và backward compatibility.

Ví dụ schema response đơn giản:

~~~json
{
  "type": "object",
  "required": ["status", "transactionId"],
  "properties": {
    "status": {
      "type": "string",
      "enum": ["APPROVED", "DECLINED", "PENDING"]
    },
    "transactionId": {
      "type": "string",
      "minLength": 1
    },
    "message": {
      "type": ["string", "null"]
    }
  },
  "additionalProperties": true
}
~~~

Schema minh họa cho thấy `message` có thể là null hoặc không xuất hiện, trong khi `status` và `transactionId` là bắt buộc. Hợp đồng thật cần quy định rõ thêm format, semantic constraints và hành vi tương thích.

Không chỉ kiểm tra schema bằng một mẫu JSON thành công. Cần có test cho field thiếu, kiểu sai, enum mới, null, giá trị biên và unknown field theo chính sách của consumer.

## 11. Kiểm tra mã lỗi và hành vi lỗi

Giả lập thường chỉ mô phỏng response thành công. Provider thật có thể trả lỗi theo cách khác, khiến consumer xử lý sai hoặc retry không đúng.

Các tình huống nên xem xét:

- 400 hoặc lỗi validation.
- 401 khi token thiếu hoặc hết hạn.
- 403 khi thiếu quyền hoặc sai tenant.
- 404 khi resource không tồn tại.
- 409 khi conflict hoặc idempotency key được dùng lại sai cách.
- 422 khi request hợp lệ về cú pháp nhưng sai nghiệp vụ.
- 429 khi vượt rate limit.
- 5xx khi provider gặp sự cố.
- Timeout, connection reset hoặc response không hợp lệ.
- Response body rỗng hoặc không parse được.

Không mặc định mọi lỗi đều retry. Retry 400 hoặc 403 thường không giải quyết nguyên nhân; retry 429 cần tôn trọng retry-after nếu hợp đồng quy định; retry 5xx cần giới hạn số lần và có backoff. Với thao tác không idempotent, retry có thể tạo giao dịch trùng nếu không có cơ chế idempotency phù hợp.

Test cần xác minh cả status, body lỗi, hành vi retry và tác động đến trạng thái nghiệp vụ.

## 12. Xác minh authentication và authorization

Mock thường bỏ qua phần xác thực để test service đơn giản hơn. Điều này hợp lý với unit test, nhưng không đủ để xác minh tích hợp.

Cần có test phù hợp cho:

- Token hợp lệ, hết hạn, thiếu hoặc sai chữ ký.
- Audience, issuer và scope.
- Role và permission.
- Tenant hoặc account boundary.
- Credential rotation.
- Mutual TLS hoặc certificate khi sử dụng.
- Hành vi khi provider từ chối truy cập.

Không lưu token thật trong fixture hoặc log. Dùng credential sandbox được quản lý an toàn hoặc token ngắn hạn. Báo cáo cần nêu loại identity và scope đã kiểm tra, không ghi giá trị bí mật.

Nếu mock luôn trả 200 bất kể token, test chỉ xác minh logic sau khi đã có response. Nó không chứng minh client tạo, gắn hoặc refresh credential đúng cách.

## 13. Xác minh timeout, retry và rate limit

Service virtualization có thể mô phỏng latency hoặc lỗi mạng, nhưng mô phỏng chỉ chứng minh consumer xử lý đúng kịch bản đã cấu hình.

Cần xác định:

- Timeout kết nối và timeout đọc response.
- Deadline tổng của operation.
- Số lần retry tối đa.
- Backoff và jitter.
- Mã lỗi nào được retry.
- Cách xử lý retry-after.
- Circuit breaker và trạng thái half-open.
- Rate limit theo account, endpoint hoặc tenant.
- Hành vi khi response đến sau timeout.
- Khả năng hủy request và giải phóng connection.

Ví dụ một request bị timeout ở consumer không có nghĩa provider chưa xử lý. Provider có thể đã hoàn tất giao dịch nhưng response bị mất. Với thao tác tạo giao dịch, cần kiểm tra idempotency hoặc trạng thái reconciliation để tránh tạo bản ghi trùng.

Sandbox có thể dùng quota thấp hoặc mô hình rate limit khác production. Ghi giới hạn này trong báo cáo và không suy ra tải production từ một vài request sandbox.

## 14. Kiểm thử hệ thống bất đồng bộ và message broker

Với queue, event bus hoặc webhook, hợp đồng không chỉ là payload. Cần xem cả metadata và ngữ nghĩa giao nhận:

- Topic, queue hoặc routing key.
- Message schema và schema version.
- Header, correlation ID và causation ID.
- Delivery semantics: at-most-once, at-least-once hoặc cơ chế khác.
- Ordering trong phạm vi partition/key.
- Duplicate delivery và idempotent consumer.
- Retry, dead-letter queue và poison message.
- Acknowledgement và visibility timeout.
- Eventual consistency và thời gian hội tụ.

Một fake queue trong memory có thể trả message ngay lập tức và giữ đúng thứ tự. Message broker thật có thể giao lặp, trì hoãn, phân phối lại hoặc thay đổi thứ tự giữa partition. Test pass trên fake không chứng minh consumer xử lý đúng các đặc tính đó.

Nên có integration test với broker tương thích thực tế hoặc container được quản lý, cùng contract test cho schema và header. Kiểm tra cả duplicate, redelivery, malformed payload và dead-letter behavior.

## 15. Sandbox của provider: có ích nhưng không phải production

Sandbox thường cho phép kiểm tra request/response qua API của nhà cung cấp mà không tạo tác động production. Đây là lớp bằng chứng mạnh hơn mock về giao tiếp với provider, nhưng vẫn có giới hạn.

Sandbox có thể khác production ở:

- Phiên bản hoặc cấu hình dịch vụ.
- Dataset và trạng thái tài khoản.
- Credential, scope và luồng xác thực.
- Rate limit, quota và latency.
- Tính năng hoặc loại giao dịch được hỗ trợ.
- Tích hợp downstream.
- Lịch bảo trì và độ sẵn sàng.
- Cơ chế webhook và thời gian giao event.

Cần ghi endpoint environment, provider version nếu có, loại credential, account/test fixture, thời gian và giới hạn đã biết. Không đưa secret vào báo cáo.

Nếu sandbox không hỗ trợ một kịch bản, đánh dấu test chưa xác minh hoặc dùng giả lập có nêu rõ giới hạn. Không chuyển trạng thái thành PASS chỉ vì không thể thực hiện.

## 16. Thiết kế chiến lược kiểm thử nhiều lớp

Không một loại test đơn lẻ có thể chứng minh toàn bộ hành vi tích hợp. Nên kết hợp nhiều lớp có mục đích riêng.

| Lớp kiểm thử | Dependency | Mục tiêu | Bằng chứng |
|---|---|---|---|
| Unit test | Mock/stub/fake | Logic consumer trong điều kiện xác định | Assertion và interaction |
| Adapter test | Mock HTTP server hoặc local broker | Serialization, URL, header, protocol client | Request/response thực trên wire giả lập |
| Contract test | Contract có version | Consumer expectation và provider compatibility | Contract artifact và verification result |
| Provider verification | Provider implementation hoặc verification environment | Provider đáp ứng interaction đã công bố | Provider verification report |
| Integration test | Dependency thật hoặc container tương thích | Kết nối và hành vi giữa các thành phần | Log, trace, state và result |
| Sandbox test | Sandbox của provider | Giao tiếp qua endpoint thử nghiệm của nhà cung cấp | Request ID và sandbox result |
| End-to-end test | Hệ thống gần production hoặc môi trường được phê duyệt | Luồng nghiệp vụ xuyên nhiều hệ thống | Trace và trạng thái cuối toàn luồng |

Unit test có số lượng lớn và chạy nhanh. Integration và sandbox test thường ít hơn, chậm hơn và có phụ thuộc môi trường. Cần chọn tập test theo rủi ro, không cố biến mọi unit test thành end-to-end.

## 17. Tránh contract drift giữa mock và provider

Contract drift xảy ra khi mock, schema hoặc fixture không còn phản ánh hợp đồng hiện tại.

Cách giảm drift:

1. Dùng contract có version làm nguồn tham chiếu.
2. Sinh client model hoặc stub từ schema khi phù hợp.
3. Kiểm tra request/response mock với schema.
4. Chạy provider verification trong pipeline của provider.
5. Publish contract artifact và giữ lịch sử.
6. Kiểm tra consumer/provider compatibility trước khi release.
7. Có owner chịu trách nhiệm cập nhật contract.
8. Theo dõi thay đổi breaking và backward compatibility.
9. Tránh cập nhật mock chỉ để test pass mà không cập nhật contract.
10. Lưu phiên bản contract được dùng trong mỗi Run ID.

Sinh code từ schema có thể giảm lỗi đánh máy nhưng không tự chứng minh ngữ nghĩa nghiệp vụ. Cần test các quy tắc như amount là đơn vị tiền nhỏ nhất, timestamp là UTC hoặc status transition được phép.

## 18. Consumer và provider thay đổi độc lập

Trong hệ thống nhiều nhóm, consumer và provider thường phát hành ở thời điểm khác nhau. Contract test giúp phát hiện thay đổi không tương thích trước khi tích hợp.

Ví dụ:

- Consumer mới bắt đầu gửi field `regionCode`.
- Provider cũ không biết field này nhưng bỏ qua unknown field.
- Consumer mới yêu cầu response có field `settlementStatus`.
- Provider hiện tại chưa cung cấp field đó.

Thay đổi đầu tiên có thể backward compatible nếu provider chấp nhận unknown field; thay đổi thứ hai có thể breaking với consumer mới nếu field bắt buộc không tồn tại.

Cần xác định hướng tương thích:

- Provider mới có phục vụ consumer cũ không?
- Consumer mới có hoạt động với provider đang triển khai không?
- Field mới là optional hay required?
- Enum mới có thể làm consumer cũ parse thất bại không?
- Thay đổi default hoặc semantics có ảnh hưởng mà schema không thể biểu diễn không?

Compatibility matrix nên được lưu cùng release plan. Contract verification chỉ kiểm tra các interaction đã khai báo; cần bổ sung integration hoặc exploratory testing cho các hành vi ngoài contract.

## 19. Test state và dữ liệu của provider

Provider verification hoặc sandbox test cần trạng thái dữ liệu có thể tái lập. Nếu provider state không ổn định, cùng một request có thể trả kết quả khác nhau.

Cần chuẩn bị:

- Tài khoản hoặc tenant thử nghiệm.
- Resource ID hoặc fixture có owner.
- Trạng thái trước khi gọi API.
- Cách tạo và reset provider state.
- Idempotency key riêng cho Run ID.
- Thời hạn dữ liệu và cleanup policy.
- Cách xử lý test chạy song song.

Không dùng cùng một giao dịch hoặc resource mutable cho nhiều test nếu chúng có thể thay đổi trạng thái của nhau. Với sandbox dùng chung, tạo identifier riêng theo Run ID hoặc test case. Nếu provider không hỗ trợ reset, ghi rõ trạng thái phụ thuộc và tránh tuyên bố test có thể tái lập hoàn toàn.

## 20. Quan sát và bằng chứng khi kiểm thử dependency

Để điều tra lỗi tích hợp, cần liên kết thông tin từ consumer đến provider:

- Run ID và Test Case ID.
- Build/commit và contract version.
- Environment ID và dataset/fixture version.
- Request ID, correlation ID và trace ID.
- Endpoint, method hoặc message topic.
- Timestamp và timezone.
- HTTP status hoặc broker acknowledgement.
- Log đã loại bỏ secret.
- Provider response hoặc event reference.
- Kết quả cleanup và trạng thái dữ liệu.

Một response thành công cần gắn với request cụ thể. Không lưu toàn bộ payload nếu chứa thông tin nhạy cảm; dùng dữ liệu tổng hợp, masking hoặc chỉ giữ trường cần thiết.

Nếu không có quyền truy cập log provider, ghi rõ bằng chứng chỉ đến từ phía consumer. Đừng kết luận provider đã xử lý nghiệp vụ thành công chỉ từ log “request sent”.

## 21. Phân loại kết quả theo loại dependency

Báo cáo nên thể hiện dependency thực tế được dùng:

| Loại dependency | Kết luận có thể đưa ra | Điều chưa được chứng minh |
|---|---|---|
| Mock/stub trong process | Consumer xử lý phản hồi đã định nghĩa | Serialization, network, provider behavior |
| Fake implementation | Consumer làm việc với hành vi đơn giản của fake | Đặc tính đầy đủ của hệ thống thật |
| Mock HTTP server | HTTP client tạo request và xử lý response theo kịch bản | Provider thật có cùng contract |
| Contract verification | Interaction được khai báo tương thích với provider được xác minh | Mọi luồng, hiệu năng và production topology |
| Provider sandbox | Endpoint thử nghiệm provider chấp nhận và xử lý các kịch bản đã chạy | Cấu hình và hành vi production hoàn toàn giống sandbox |
| Integration với dependency thật | Thành phần kết nối và hoạt động trong môi trường được dùng | Mọi cấu hình, tải và trạng thái production |
| End-to-end | Luồng đã chọn hoạt động xuyên các thành phần trong môi trường đã kiểm tra | Các luồng ngoài phạm vi và mọi điều kiện production |

Khi test suite trộn nhiều loại dependency, báo cáo tổng hợp cần tách kết quả theo lớp. Một tỷ lệ PASS chung có thể che khuất việc toàn bộ test tích hợp chỉ chạy với mock.

## 22. Ví dụ: luồng thanh toán có mock, contract và sandbox

Giả sử hệ thống đặt hàng gọi provider thanh toán để tạo giao dịch.

**Unit test với mock**

- Cho payment client trả APPROVED.
- Xác minh order service cập nhật trạng thái theo logic.
- Kiểm tra response DECLINED, timeout và lỗi.
- Kết luận: logic consumer được kiểm tra với response đã định nghĩa.

**Adapter test với mock HTTP server**

- Gọi HTTP client thật của ứng dụng.
- Xác minh POST path, header, body và serialization.
- Trả các response thành công và lỗi.
- Kết luận: HTTP adapter gửi và nhận dữ liệu đúng theo kịch bản server giả lập.

**Contract test**

- Consumer ghi nhận request/response kỳ vọng.
- Contract được version hóa và publish.
- Provider verification kiểm tra implementation đáp ứng interaction.
- Kết luận: các interaction được khai báo tương thích trong môi trường verification.

**Sandbox test**

- Gửi request qua endpoint sandbox của provider.
- Dùng credential và tài khoản thử nghiệm.
- Xác minh request ID, transaction state và callback nếu có.
- Kết luận: các luồng đã chạy hoạt động với sandbox tại thời điểm kiểm thử, trong giới hạn được ghi nhận.

Không gộp bốn kết quả thành một câu “đã kiểm tra tích hợp thanh toán đầy đủ”. Mỗi lớp trả lời một câu hỏi khác nhau.

## 23. Xử lý khi mock test pass nhưng integration test fail

Khi unit test dùng mock pass nhưng integration test fail, không nên vội kết luận test integration sai. So sánh các lớp theo thứ tự:

1. **Request construction:** object nội bộ và payload serialize có khác nhau không?
2. **Protocol:** method, URL, header, content type và encoding có đúng không?
3. **Contract:** schema, required field, enum và status có tương thích không?
4. **Identity:** token, scope, role và tenant có đúng không?
5. **Provider state:** dữ liệu và trạng thái resource có đúng điều kiện không?
6. **Operational behavior:** timeout, retry, rate limit, TLS và network có ảnh hưởng không?
7. **Downstream dependency:** provider có gọi dịch vụ khác và trả lỗi từ đó không?
8. **Test setup:** sandbox có sẵn sàng và fixture có còn hiệu lực không?

Thu thập request ID, trace, response và cấu hình trước khi thay đổi mock. Nếu cập nhật mock để phù hợp với integration result, cần cập nhật contract hoặc giải thích vì sao mock cũ sai. Không sửa mock theo cách làm mất dấu lỗi thật.

## 24. Checklist đánh giá độ tin cậy của test giả lập

~~~markdown
# Mock and external dependency test checklist

## Phạm vi và loại giả lập
- [ ] Ghi rõ mock, stub, fake, simulator, virtual service hay sandbox
- [ ] Xác định phần nào của hệ thống thật sự được thực thi
- [ ] Test objective phù hợp với loại dependency
- [ ] Kết luận không vượt quá phạm vi đã kiểm tra

## Hợp đồng và request/response
- [ ] Request method, path, query và header được xác minh
- [ ] Serialization và content type được kiểm tra
- [ ] Required, optional, nullable và enum được kiểm tra
- [ ] Success và error response phù hợp contract
- [ ] Authentication, authorization và tenant được xem xét
- [ ] Schema/contract có version và owner

## Hành vi lỗi và vận hành
- [ ] Timeout, retry và cancellation được kiểm tra
- [ ] Rate limit và retry-after được xử lý theo contract
- [ ] Idempotency và duplicate request được xem xét
- [ ] Network/TLS và connection failure có kịch bản phù hợp
- [ ] Async event, ordering và redelivery được xem xét nếu có

## Bằng chứng và truy vết
- [ ] Contract version và provider version được ghi
- [ ] Run ID, request ID và trace ID được liên kết
- [ ] Sandbox endpoint và giới hạn được ghi
- [ ] Secret và dữ liệu nhạy cảm không xuất hiện trong log
- [ ] Provider verification hoặc integration evidence có thể truy cập
- [ ] Kết quả mock và kết quả dependency thật được báo cáo riêng
~~~

Checklist cần điều chỉnh theo loại dependency. Một hệ thống REST, message broker, file transfer hoặc database connector có các rủi ro hợp đồng khác nhau.

## 25. Duy trì chất lượng kiểm thử phụ thuộc bên ngoài

Mock, contract và integration test cần được bảo trì cùng lúc với thay đổi consumer/provider. Khi provider phát hành version mới, nhóm cần kiểm tra contract compatibility, cập nhật adapter và chạy các test có liên quan. Khi mock thay đổi, cần có lý do và tham chiếu đến hợp đồng hoặc provider behavior đã xác minh.

Các chỉ số có thể theo dõi:

- Tỷ lệ integration test so với mock-only test cho các luồng quan trọng.
- Số contract verification pass/fail theo provider version.
- Số lần schema drift được phát hiện.
- Số defect chỉ xuất hiện ở sandbox hoặc integration.
- Tỷ lệ mock fixture có version và owner.
- Tỷ lệ test có request/response assertion đầy đủ.
- Số lỗi do timeout, retry, auth hoặc rate limit.
- Thời gian từ provider change đến khi consumer compatibility được xác minh.

Định kỳ rà soát mock không còn được dùng, fixture lỗi thời và contract không có owner. Với dependency quan trọng, cần có ít nhất một lớp kiểm chứng độc lập với mock để giảm rủi ro giả lập tự xác nhận chính nó.

## 26. Nguyên tắc kết luận

Test pass với mock là bằng chứng có giá trị cho logic consumer trong những phản hồi đã được mô phỏng. Nó không tự chứng minh provider thật tuân thủ hợp đồng hoặc hệ thống tích hợp hoạt động đúng. Test với mock HTTP server bổ sung bằng chứng về serialization và giao thức phía client; contract verification kiểm tra các interaction đã khai báo; sandbox và integration test xác minh những hành vi thực tế trong môi trường cụ thể.

Mỗi kết luận cần nêu loại dependency, contract version, môi trường, dữ liệu, phạm vi tương tác và giới hạn bằng chứng. Khi mock và provider không khớp, giữ lại bằng chứng request/response và điều tra contract drift trước khi sửa giả lập.

Chuỗi truy vết cần được duy trì từ **test objective → dependency type → contract/schema version → request/response → provider verification hoặc sandbox evidence → Run ID/trace → giới hạn kết luận**. Khi chuỗi này rõ ràng, nhóm có thể dùng giả lập để tăng tốc mà vẫn nhận diện được những khoảng trống giữa test pass và hành vi tích hợp thực tế.

