# Kiểm thử hợp đồng giữa các phiên bản cùng tồn tại

Trong một lần rolling update, canary hoặc blue-green deployment, phiên bản cũ và phiên bản mới có thể cùng hoạt động trong một khoảng thời gian. Trong thời gian đó, một service có thể nhận request từ nhiều phiên bản consumer, gửi response đến nhiều phiên bản client hoặc đọc message do producer cũ và mới tạo ra. Một thay đổi API tưởng như hợp lý với phiên bản mới vẫn có thể làm hỏng consumer chưa được cập nhật.

Contract testing (kiểm thử hợp đồng) kiểm tra những quy tắc mà hai thành phần cần tuân thủ khi giao tiếp: cấu trúc request/response, kiểu dữ liệu, header, status code, event schema và một số hành vi có thể quan sát được. Khi các phiên bản cùng tồn tại, bài kiểm thử cần xác minh những cặp consumer/provider thực sự có thể gặp nhau trong quá trình rollout và rollback.

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, bài học này tập trung vào contract testing giữa các phiên bản cùng tồn tại. Trọng tâm là xác định hợp đồng của API và message, kiểm thử tương thích theo ma trận phiên bản, xác minh provider, quản lý contract trong CI/CD và dùng kết quả kiểm thử làm gate trước khi chuyển traffic hoặc loại bỏ phiên bản cũ.

## 1. Contract testing là gì?

Contract testing kiểm tra một bên cung cấp dịch vụ (provider) có đáp ứng những kỳ vọng giao tiếp của bên sử dụng dịch vụ (consumer) hay không. Hợp đồng mô tả phần giao tiếp mà consumer phụ thuộc vào, thay vì kiểm tra toàn bộ triển khai nội bộ của provider.

Ví dụ:

- Consumer gửi request GET đến endpoint lấy hồ sơ người dùng.
- Provider chấp nhận path, query parameter và header được quy định.
- Provider trả status code và response body có các field, kiểu dữ liệu và semantics mà consumer cần.
- Consumer xử lý được các response hợp lệ và lỗi được công bố.

Contract test thường gồm hai phần:

1. **Consumer contract:** ghi lại những request mà consumer gửi và phần response mà consumer yêu cầu để hoạt động.
2. **Provider verification:** chạy các interaction đó với provider để xác minh provider thực sự đáp ứng hợp đồng.

Một số cách tiếp cận khác dùng schema hoặc API specification làm hợp đồng trung tâm, sau đó kiểm tra consumer và provider tuân thủ schema đó. Có thể kết hợp consumer-driven contract với schema validation và provider-driven contract.

### 1.1. Contract khác gì integration test và end-to-end test?

| Loại kiểm thử | Phạm vi | Câu hỏi chính |
|---|---|---|
| Unit test | Một hàm hoặc module | Logic nội bộ có đúng không? |
| Contract test | Giao diện giữa consumer và provider | Hai bên có hiểu và tuân thủ cùng hợp đồng không? |
| Integration test | Nhiều thành phần được kết nối | Các thành phần có phối hợp đúng trong môi trường tích hợp không? |
| End-to-end test | Luồng nghiệp vụ qua nhiều lớp | Người dùng có hoàn thành được hành trình thực tế không? |

Contract test thường chạy nhanh và ít phụ thuộc môi trường hơn end-to-end test. Nó giúp phát hiện thay đổi giao diện có thể phá vỡ consumer trước khi triển khai. Tuy nhiên, nó không chứng minh toàn bộ nghiệp vụ, hiệu năng production, bảo mật runtime hoặc mọi dependency đều hoạt động đúng.

### 1.2. Contract mô tả hành vi quan sát được

Hợp đồng nên mô tả những gì bên kia có thể quan sát và phụ thuộc:

- HTTP method, path, query parameter và header.
- Request body, response body, kiểu dữ liệu và field bắt buộc.
- Status code và cấu trúc lỗi.
- Quy tắc xác thực và authorization ở mức giao diện.
- Event name, message key, payload schema và metadata.
- Quy tắc tương thích về thứ tự, retry hoặc idempotency khi thuộc giao thức.

Không nên đưa chi tiết triển khai nội bộ như tên class, cấu trúc database riêng hoặc thuật toán không ảnh hưởng giao diện vào contract. Điều đó làm hợp đồng mong manh và cản trở provider thay đổi nội bộ.

## 2. Vì sao cần kiểm thử khi nhiều phiên bản cùng tồn tại?

Trong triển khai liên tục, không phải mọi instance được thay thế cùng một thời điểm. Một request có thể đi đến instance cũ hoặc mới; một service mới có thể gọi dependency chưa được nâng cấp; một queue có thể chứa message được tạo từ phiên bản trước.

Các tình huống thường gặp:

- API provider mới đổi tên field trong response trong khi consumer cũ vẫn đọc tên cũ.
- Consumer mới gửi một enum value mà provider cũ không nhận diện.
- Provider mới đổi status code hoặc error body khiến consumer cũ xử lý sai.
- Producer mới phát message theo schema mới trong khi consumer cũ vẫn đọc queue.
- Consumer mới yêu cầu một endpoint chưa được provider hiện tại hỗ trợ.
- Rollback consumer về phiên bản cũ trong khi provider vẫn đang chạy phiên bản mới.
- Một phiên bản mới được triển khai ở region này trước region khác.

Một test chỉ kiểm tra consumer mới với provider mới sẽ bỏ sót những cặp phiên bản có thể cùng hoạt động trong rollout. Cần xác định rõ thứ tự triển khai và kiểm thử các cặp được phép cùng tồn tại.

### 2.1. Tương thích hai chiều

Hai chiều tương thích cần được xem xét:

- **Consumer compatibility:** provider đáp ứng được request và response mà consumer đang dùng.
- **Provider compatibility:** consumer có thể xử lý response và hành vi do provider đang cung cấp.

Khi provider được nâng cấp trước consumer, provider mới thường phải tiếp tục hỗ trợ consumer cũ. Khi consumer được nâng cấp trước provider, consumer mới cần có khả năng làm việc với provider hiện tại hoặc rollout phải bảo đảm provider mới sẵn sàng trước.

Không phải mọi tổ hợp cũ/mới đều phải được hỗ trợ. Điều quan trọng là release plan nêu rõ tổ hợp nào có thể xuất hiện và kiểm thử chính những tổ hợp đó.

## 3. Ma trận phiên bản consumer và provider

Giả sử một hệ thống có:

- Consumer C1: phiên bản đang chạy.
- Consumer C2: phiên bản mới.
- Provider P1: phiên bản đang chạy.
- Provider P2: phiên bản mới.

Ma trận cơ bản:

| Consumer | Provider | Câu hỏi |
|---|---|---|
| C1 | P1 | Tổ hợp hiện tại có tiếp tục hoạt động? |
| C1 | P2 | Provider mới có giữ tương thích với consumer cũ? |
| C2 | P1 | Consumer mới có làm việc với provider hiện tại? |
| C2 | P2 | Hai phiên bản mới có hoạt động đúng cùng nhau? |

Trong một số release, chỉ có C1/P1, C1/P2 và C2/P2 xuất hiện vì provider được deploy trước consumer. Nếu consumer được deploy trước, có thể cần C1/P1, C2/P1 và C2/P2. Nếu rollback có thể đưa consumer cũ trở lại sau khi provider mới đã deploy, C1/P2 vẫn cần được hỗ trợ trong rollback window.

### 3.1. Xác định ma trận từ rollout plan

Trước khi viết test:

1. Liệt kê consumer và provider có thể giao tiếp.
2. Xác định thứ tự deploy của từng service.
3. Xác định thời gian overlap và khả năng rollback.
4. Xác định phiên bản có thể cùng xử lý request hoặc message.
5. Chọn các cặp cần hỗ trợ.
6. Đặt điều kiện kết thúc hỗ trợ phiên bản cũ.

Không nên kiểm thử mọi tổ hợp phiên bản trong lịch sử nếu chúng không thể gặp nhau và không nằm trong chính sách hỗ trợ. Ngược lại, không được bỏ qua một tổ hợp có thể xuất hiện chỉ vì nó chỉ tồn tại trong vài phút khi rollout.

### 3.2. Kiểm thử cả đường rollback

Rollback thường tập trung vào việc đưa binary cũ trở lại, nhưng giao diện provider hoặc dữ liệu đã thay đổi có thể khiến consumer cũ không còn hoạt động.

Ví dụ, provider P2 đã loại bỏ field cũ và consumer C2 đang chạy. Nếu rollback C2 về C1, C1 có thể không đọc được response P2. Do đó, contract test cần kiểm tra khả năng C1/P2 hoạt động trong thời gian rollback còn mở, hoặc release plan phải dùng phương án roll-forward/compatibility adapter khác.

## 4. Consumer-driven contract testing

Consumer-driven contract testing (CDCT) bắt đầu từ nhu cầu thực tế của consumer. Mỗi consumer mô tả các interaction mà nó sử dụng, sau đó provider xác minh rằng mình đáp ứng những interaction đó.

Ví dụ, frontend có thể chỉ cần:

- Gọi GET /customers/{id}.
- Nhận field id, display_name và status.
- Xử lý trường status là active hoặc suspended.

Nếu provider có thêm nhiều field mà frontend không dùng, contract của frontend không cần phụ thuộc vào tất cả chúng. Điều này giúp provider thay đổi phần không được consumer sử dụng mà không làm test thất bại không cần thiết.

### 4.1. Consumer contract nên cụ thể nhưng không quá chặt

Contract nên mô tả:

- Request method, path, query và header cần thiết.
- Các field request mà consumer thực sự gửi.
- Response field consumer cần sử dụng.
- Kiểu dữ liệu và constraint có ý nghĩa.
- Status code và error behavior consumer phải xử lý.
- Provider state cần có để tạo response kiểm thử.

Tránh kiểm tra toàn bộ response JSON theo phép so sánh byte-for-byte nếu consumer không phụ thuộc vào mọi field. Một thay đổi thêm metadata không liên quan không nên làm consumer contract fail.

### 4.2. Provider state

Provider state là trạng thái dữ liệu hoặc điều kiện được chuẩn bị trước một interaction. Ví dụ:

- Customer với ID cụ thể tồn tại và đang active.
- Customer đã bị suspend.
- Không có customer tương ứng.
- Request có quyền hợp lệ.
- Một order đã được thanh toán.

Provider verification cần chuẩn bị state độc lập và dọn dẹp sau test. Không nên phụ thuộc vào dữ liệu production hoặc thứ tự chạy của test khác.

### 4.3. Contract là artifact có version

Contract được tạo ra cần có metadata:

- Consumer name và consumer version.
- Provider name và provider version được kiểm tra.
- Contract revision hoặc checksum.
- Interaction và provider state.
- Thời điểm tạo và kết quả verification.
- Build/release ID liên quan.

Contract nên được lưu trong contract broker/registry hoặc artifact store có versioning. Khi provider deploy, pipeline có thể truy vấn các contract đang được consumer sử dụng và kiểm tra provider có đáp ứng chúng không.

## 5. Provider verification

Provider verification chạy contract của consumer với provider implementation hoặc provider build candidate. Mục tiêu là xác minh response thực tế phù hợp với expectation được công bố.

### 5.1. Các bước xác minh

1. Lấy contract của các consumer đang được hỗ trợ.
2. Xác định consumer version và provider state.
3. Khởi chạy provider candidate trong môi trường cô lập.
4. Chuẩn bị state hoặc fixture cho từng interaction.
5. Gửi request theo contract.
6. Kiểm tra status, header, body và semantics cần thiết.
7. Thu kết quả theo từng consumer/interaction.
8. Lưu verification result gắn với provider build/digest.

Provider verification nên chạy trên đúng artifact candidate hoặc build identity được promote. Nếu test chạy trên source khác hoặc artifact khác với production, bằng chứng không còn trực tiếp áp dụng cho release.

### 5.2. Provider state không được tạo side effect production

Contract test cần dùng database, queue, email gateway và API sandbox. Test setup có thể tạo dữ liệu hoặc gọi thao tác ghi, vì vậy phải cô lập môi trường và credential. Không chạy provider verification với production secret hoặc dữ liệu người dùng thật nếu không có quy trình được phê duyệt.

### 5.3. Kiểm tra cả success và error contract

Consumer cần biết cả trường hợp thành công và lỗi:

- Resource không tồn tại.
- Request không hợp lệ.
- Không được xác thực hoặc không đủ quyền.
- Rate limit.
- Dependency unavailable.
- Conflict hoặc trạng thái nghiệp vụ không cho phép.

Nếu provider đổi lỗi từ 404 sang 200 với body đặc biệt, hoặc đổi error schema mà không có kế hoạch, consumer có thể hiểu sai trạng thái. Error response là một phần của contract.

## 6. Kiểm thử hợp đồng HTTP/API

Với HTTP API, contract có thể được mô tả bằng OpenAPI hoặc một định dạng consumer-driven. Cần kiểm tra cả cấu trúc và hành vi có ý nghĩa đối với consumer.

### 6.1. Request contract

Các phần cần xác minh:

- Method và path.
- Path parameter, query parameter.
- Header bắt buộc và content type.
- Request body và schema.
- Authentication scheme, token audience và scope nếu liên quan.
- Validation rule và status code khi input không hợp lệ.

Không nên bắt provider chấp nhận header hoặc field mà consumer không thực sự cần gửi, trừ khi đó là yêu cầu giao thức hoặc bảo mật.

### 6.2. Response contract

Kiểm tra:

- Status code.
- Content type.
- Field bắt buộc và kiểu dữ liệu.
- Nullable/optional semantics.
- Format của timestamp, identifier và decimal.
- Error code và error body.
- Pagination, sorting và filtering nếu consumer phụ thuộc.

Việc thêm field thường tương thích với consumer bỏ qua field lạ, nhưng không phải mọi client hoặc deserializer đều bỏ qua. Cần kiểm tra hành vi thực tế của client SDK và các consumer được hỗ trợ.

### 6.3. Thay đổi thường tương thích và phá vỡ

| Thay đổi | Rủi ro tương thích |
|---|---|
| Thêm response field optional | Thường tương thích nếu consumer bỏ qua field lạ |
| Xóa hoặc đổi tên response field đang dùng | Breaking change |
| Đổi kiểu integer thành string | Có thể breaking |
| Thêm request field optional có default | Thường tương thích nếu provider xử lý đúng |
| Thêm request field bắt buộc | Có thể phá consumer cũ |
| Thay status code hoặc error schema | Có thể phá logic xử lý lỗi |
| Thêm enum value | Rủi ro nếu consumer không xử lý unknown value |
| Đổi semantics mà giữ nguyên field name | Breaking change dù schema không đổi |
| Thay pagination hoặc sorting behavior | Có thể làm sai kết quả consumer |

Tương thích cú pháp không đồng nghĩa tương thích nghiệp vụ. Ví dụ, field total vẫn là number nhưng chuyển từ đơn vị đồng sang nghìn đồng có thể làm consumer tính sai dù schema validation vẫn pass.

### 6.4. Ví dụ response contract

Provider hiện tại trả:

~~~json
{
  "id": "cust-2048",
  "display_name": "An Nguyen",
  "status": "active"
}
~~~

Provider mới thêm locale:

~~~json
{
  "id": "cust-2048",
  "display_name": "An Nguyen",
  "status": "active",
  "locale": "vi-VN"
}
~~~

Nếu consumer cũ chỉ dùng id, display_name và status, việc thêm locale thường không phá contract. Nhưng nếu provider đổi status thành một object hoặc đổi enum value, cần xác minh mọi consumer cũ xử lý được trước khi promote.

## 7. Kiểm thử hợp đồng bất đồng bộ và message

Hợp đồng không chỉ áp dụng cho HTTP. Producer và consumer của queue/event cũng cần hiểu cùng schema và semantics.

Các thành phần của message contract:

- Topic/queue hoặc event type.
- Message key và routing metadata.
- Payload schema.
- Schema version hoặc event version.
- Timestamp, correlation ID và causation ID.
- Ordering, partitioning và delivery semantics.
- Retry, dead-letter và duplicate handling.

### 7.1. Producer và consumer có thể nâng cấp lệch thời điểm

Trong rolling deployment, producer mới có thể phát message schema mới trong khi consumer cũ vẫn đang đọc queue. Nếu consumer cũ không hiểu payload, message có thể bị retry liên tục hoặc chuyển vào dead-letter queue.

Ngược lại, consumer mới có thể được triển khai trước producer mới. Nó cần đọc được message cũ cho đến khi producer được nâng cấp và backlog cũ đã được xử lý.

### 7.2. Schema compatibility

Với JSON, Avro, Protobuf hoặc schema registry khác, cần xác định policy tương thích:

- Thêm field có default phù hợp.
- Giữ field cũ trong thời gian chuyển tiếp.
- Không tái sử dụng field number hoặc enum value đã bị loại bỏ trong Protobuf.
- Không thay đổi semantics hoặc units mà không version hóa.
- Reader xử lý unknown field/value theo quy tắc an toàn.
- Producer chỉ phát schema mà mọi consumer đang được hỗ trợ có thể đọc.

Policy cụ thể phụ thuộc định dạng và schema registry. Cần kiểm tra quy tắc của công cụ đang dùng thay vì áp dụng một quy tắc chung cho mọi schema format.

### 7.3. Contract test cho message

Test nên xác minh:

- Producer tạo message đúng schema và metadata.
- Consumer đọc message từ producer cũ và mới trong các tổ hợp được hỗ trợ.
- Consumer xử lý unknown/optional field theo policy.
- Duplicate message không tạo side effect trùng nếu hệ thống yêu cầu idempotency.
- Ordering và retry behavior không bị phá vỡ bởi thay đổi.
- Message lỗi được xử lý hoặc đưa vào dead-letter theo quy tắc.

Contract test không thay thế kiểm thử độ bền, throughput hoặc exactly-once semantics. Những thuộc tính đó cần kiểm thử tích hợp và vận hành riêng.

## 8. Kiểm thử theo chiến lược rollout

Thứ tự deploy quyết định ma trận contract cần kiểm tra.

### 8.1. Provider-first rollout

Provider được triển khai trước consumer:

1. Provider mới phải đáp ứng contract của consumer cũ.
2. Triển khai provider mới theo rolling hoặc canary.
3. Xác minh mọi instance provider đang chạy hỗ trợ consumer cũ.
4. Triển khai consumer mới.
5. Xác minh consumer mới hoạt động với provider mới.
6. Chỉ bỏ hỗ trợ contract cũ sau khi consumer cũ đã ngừng và rollback window kết thúc.

### 8.2. Consumer-first rollout

Consumer được triển khai trước provider:

1. Consumer mới phải làm việc với provider hiện tại.
2. Deploy consumer mới theo phạm vi có thể rollback.
3. Xác minh consumer mới vẫn xử lý response của provider cũ.
4. Triển khai provider mới.
5. Xác minh interaction mới và cũ trong thời gian overlap.
6. Thu hồi compatibility code khi không còn consumer cũ.

### 8.3. Canary

Canary có thể đưa một tỷ lệ request đến consumer/provider candidate. Contract test cần chạy trước khi mở traffic; sau đó telemetry runtime kiểm tra hành vi thực tế.

Contract pass là điều kiện cần, nhưng canary vẫn cần theo dõi:

- Error rate theo consumer/provider version.
- Latency và timeout.
- Tỷ lệ response mismatch hoặc business failure.
- Retry và dead-letter volume.
- Dependency saturation.

### 8.4. Blue-green

Trong blue-green, môi trường green có thể chứa provider mới trong khi consumer hoặc dependency bên ngoài vẫn ở phiên bản cũ. Contract matrix phải phản ánh các kết nối xuyên môi trường có thể xảy ra khi chuyển traffic và rollback.

Không nên giả định chuyển traffic sang green sẽ đồng thời chuyển tất cả consumer. Service-to-service call, queue backlog, mobile client và external integration có thể tiếp tục dùng contract cũ.

## 9. Compatibility policy và contract registry

Khi có nhiều consumer, provider cần biết những contract nào còn được sử dụng. Một contract registry/broker lưu contract, consumer version, provider verification và trạng thái hỗ trợ.

### 9.1. Những metadata cần lưu

- Consumer name/version.
- Provider name.
- Contract revision và checksum.
- Interaction hoặc schema reference.
- Provider verification result.
- Artifact digest hoặc build ID được xác minh.
- Môi trường và thời điểm kiểm thử.
- Trạng thái consumer đang active, deprecated hoặc retired.
- Thời hạn hỗ trợ và owner.

Registry giúp pipeline biết provider mới phải tương thích với consumer nào. Nếu không có registry, đội ngũ dễ bỏ sót consumer ít được triển khai thường xuyên hoặc client bên ngoài tổ chức.

### 9.2. Consumer version đang hoạt động

Một contract cũ không nên bị xóa chỉ vì phiên bản mới đã được phát hành. Cần xác minh consumer cũ đã ngừng gửi traffic, queue backlog cũ đã được xử lý và external client đã hết thời gian hỗ trợ.

Với mobile app hoặc client do bên thứ ba quản lý, provider có thể phải hỗ trợ nhiều contract trong thời gian dài. Chính sách deprecation cần có thông báo, metric adoption và thời điểm kết thúc rõ.

### 9.3. Contract verification matrix

Pipeline có thể tạo ma trận:

| Provider candidate | Consumer contract | Kết quả |
|---|---|---|
| P2 | C1 contract | PASS/FAIL |
| P2 | C2 contract | PASS/FAIL |
| P2 | External client contract | PASS/FAIL |
| P2 | Producer/consumer event schema | PASS/FAIL |

Promotion gate nên fail nếu một contract bắt buộc không đạt. Nếu contract đã retired hoặc có exemption, quyết định cần được ghi rõ với owner và thời hạn.

## 10. Đưa contract testing vào CI/CD

Contract testing hiệu quả nhất khi chạy tự động và gắn với artifact/version cụ thể.

### 10.1. Trong pipeline của consumer

1. Consumer chạy test interaction với provider mock hoặc stub.
2. Test tạo contract artifact.
3. Contract được publish cùng consumer version.
4. CI kiểm tra schema và quy tắc contract.
5. Kết quả được gắn với commit/build ID.

Mock chỉ giúp consumer test tạo contract. Nó không chứng minh provider thật đáp ứng contract cho đến khi provider verification chạy.

### 10.2. Trong pipeline của provider

1. Provider lấy danh sách contract đang active.
2. Khởi chạy candidate build.
3. Chạy provider verification cho từng contract.
4. Thu kết quả theo consumer version và interaction.
5. Publish verification result gắn với provider artifact digest.
6. Chặn promotion nếu contract bắt buộc thất bại.

### 10.3. Trước production

Production gate có thể yêu cầu:

- Contract verification cho mọi consumer đang active.
- Compatibility matrix bao phủ các cặp phiên bản trong rollout.
- Schema registry không có breaking change chưa được duyệt.
- Contract result gắn với đúng provider artifact digest.
- Rollback compatibility được xác minh.
- Có danh sách consumer/contract được phép deprecate.

### 10.4. Ví dụ pipeline ở mức khái niệm

~~~yaml
contract_verification:
  provider: customer-api
  candidate:
    version: 4.8.0
    artifact_digest: sha256:abc123...789
  required_consumers:
    - name: checkout-web
      version: 7.2.0
    - name: order-service
      version: 3.6.1
    - name: customer-mobile
      version: supported-range
  gates:
    - verify_consumer_contracts
    - verify_error_contracts
    - verify_event_schemas
    - verify_rollback_pairs
~~~

Đây là pseudoconfiguration, không phải schema chung của một CI/CD tool. Tên consumer, version range và gate cần được lấy từ contract registry cùng chính sách release thực tế.

## 11. Những điều contract test không chứng minh

Contract test tập trung vào giao diện. Một contract pass không chứng minh:

- Logic nghiệp vụ cho mọi input đều đúng.
- Database migration an toàn hoặc dữ liệu đã backfill đầy đủ.
- Hệ thống đạt throughput, latency hoặc availability mục tiêu.
- Authorization được cấu hình đúng trong production.
- TLS, DNS, network route và secret runtime hoạt động.
- Dependency bên ngoài luôn sẵn sàng.
- Message được xử lý đúng thứ tự trong mọi tình huống.
- Retry không tạo duplicate side effect nếu chưa kiểm tra riêng.

Vì vậy, contract testing nên là một lớp trong hệ thống kiểm thử gồm unit, integration, schema validation, performance, security, smoke và post-deployment verification.

## 12. Các lỗi thường gặp khi kiểm thử hợp đồng

| Lỗi | Hậu quả | Cách cải thiện |
|---|---|---|
| Chỉ test consumer mới với provider mới | Bỏ sót tổ hợp old/new trong rollout | Tạo ma trận phiên bản theo rollout và rollback |
| Contract kiểm tra toàn bộ response quá chặt | Thay đổi không liên quan cũng làm test fail | Chỉ ràng buộc field và semantics consumer dùng |
| Chỉ dùng mock, không verify provider | Mock pass nhưng provider thật không tuân thủ | Chạy provider verification trên candidate |
| Bỏ qua error response | Consumer xử lý sai lỗi hoặc retry | Đưa status/error schema vào contract |
| Thêm enum mới nhưng old consumer không hiểu | Consumer có thể crash hoặc xử lý sai | Unknown value policy và compatibility test |
| Đổi semantics nhưng giữ nguyên schema | Schema pass nhưng nghiệp vụ sai | Contract mô tả units và semantics |
| Không version hóa contract | Không biết consumer nào cần được hỗ trợ | Lưu consumer/provider version và checksum |
| Xóa contract cũ ngay sau release | Rollback hoặc client cũ bị phá | Retire theo adoption và support window |
| Provider state dùng dữ liệu chung không cô lập | Test phụ thuộc thứ tự và có thể gây side effect | Fixture riêng, sandbox và cleanup |
| Không gắn test với artifact digest | Evidence không chứng minh đúng binary đã test | Ghi digest/build ID trong verification |
| Chỉ kiểm tra API sync, bỏ qua event schema | Queue backlog có thể chứa message không đọc được | Test producer/consumer schema cùng phiên bản |
| Coi contract pass là đủ để release | Bỏ qua runtime, performance và data risk | Kết hợp với các gate khác |

## 13. Checklist contract testing cho release

### Phạm vi và phiên bản

- [ ] Đã liệt kê consumer, provider, producer và message consumer liên quan.
- [ ] Đã xác định thứ tự deploy, overlap và rollback window.
- [ ] Compatibility matrix bao phủ các cặp phiên bản có thể cùng tồn tại.
- [ ] Contract cũ vẫn được giữ nếu consumer cũ còn active.
- [ ] External/mobile client có support window rõ ràng.

### Hợp đồng và kiểm thử

- [ ] Request, response, status và error behavior được mô tả.
- [ ] Event/message schema và metadata được kiểm tra.
- [ ] Unknown field/enum có hành vi được định nghĩa.
- [ ] Semantics, unit, pagination và ordering được kiểm tra khi cần.
- [ ] Consumer contract được tạo từ interaction thực tế.
- [ ] Provider verification chạy trên candidate build.
- [ ] Provider state và fixture được cô lập.
- [ ] Không có side effect production trong test.

### CI/CD và bằng chứng

- [ ] Contract có version, checksum, owner và trạng thái active/retired.
- [ ] Verification result gắn với provider artifact digest.
- [ ] Promotion gate chặn contract bắt buộc bị fail.
- [ ] Exemption có lý do, owner và thời hạn.
- [ ] Rollback pair được kiểm tra.
- [ ] Kết quả được lưu cùng release evidence.

### Sau triển khai

- [ ] Theo dõi lỗi theo consumer/provider version.
- [ ] Theo dõi error rate, timeout, retry và dead-letter.
- [ ] Xác minh client thực tế đã chuyển phiên bản theo kế hoạch.
- [ ] Chỉ deprecate contract cũ khi consumer không còn sử dụng.
- [ ] Có kế hoạch xử lý nếu contract violation xuất hiện sau deploy.

## 14. Đo lường chất lượng contract và compatibility

Một số chỉ số hữu ích:

- **Contract coverage:** tỷ lệ consumer/provider interaction quan trọng có contract.
- **Provider verification pass rate:** tỷ lệ contract bắt buộc được provider candidate đáp ứng.
- **Compatibility matrix coverage:** tỷ lệ tổ hợp phiên bản có thể tồn tại đã được kiểm thử.
- **Breaking change detection rate:** số thay đổi phá vỡ được phát hiện trước promotion.
- **Contract drift count:** số trường hợp implementation khác contract đã công bố.
- **Deprecated contract usage:** mức traffic còn sử dụng contract sắp ngừng hỗ trợ.
- **Post-deploy contract error rate:** tỷ lệ lỗi giao tiếp theo consumer/provider version sau phát hành.
- **Rollback compatibility coverage:** tỷ lệ đường rollback cần thiết đã được kiểm thử.
- **Time to resolve contract failure:** thời gian từ lúc test fail đến khi có quyết định sửa hoặc exemption.

Không nên tối ưu coverage bằng cách tạo contract cho mọi chi tiết nội bộ. Ưu tiên interaction có ảnh hưởng đến release, consumer đang hoạt động và giao diện có rủi ro thay đổi. Một contract nhỏ nhưng đúng với hành vi phụ thuộc thực tế có giá trị hơn một contract lớn nhưng không phản ánh cách consumer sử dụng provider.

## 15. Kết luận

Contract testing giúp xác minh consumer và provider tuân thủ cùng giao diện trong khi nhiều phiên bản có thể cùng hoạt động. Với rolling, canary và blue-green deployment, cần xác định ma trận phiên bản dựa trên thứ tự deploy, thời gian overlap và khả năng rollback. Consumer contract ghi lại interaction thực tế; provider verification kiểm tra candidate có đáp ứng contract đó hay không.

Hợp đồng cần bao phủ request/response, lỗi, schema và message semantics có ảnh hưởng đến consumer. Contract phải được version hóa, lưu cùng metadata và gắn với artifact/build identity. Khi tích hợp vào CI/CD, promotion gate có thể chặn thay đổi phá vỡ consumer còn active. Kết hợp contract testing với integration, performance, security và post-deployment verification giúp phát hiện sớm lỗi giao tiếp trước khi mở rộng traffic hoặc loại bỏ phiên bản cũ.
