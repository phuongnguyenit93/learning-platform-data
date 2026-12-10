# Phân biệt lỗi dependency thật với lỗi do giả lập không đúng hợp đồng

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích vì sao test double có thể tạo ra lỗi giả hoặc che giấu lỗi reliability của dependency thật.
- Xác định contract của dependency gồm giao thức, schema, semantics thành công/thất bại, timeout, retry, ordering và tính nhất quán.
- Phân biệt mock, stub, fake, simulator, sandbox và dependency thật; chọn mức fidelity phù hợp với mục tiêu test.
- Đối chiếu hành vi của test double với provider thực tế bằng contract test và bằng chứng vận hành.
- Thiết kế fault simulation phản ánh đúng failure mode, thời điểm lỗi và kết quả có thể quan sát.
- Nhận biết các sai lệch phổ biến như response code sai, timeout giả, retry không đúng, idempotency thiếu hoặc message acknowledgment không tương thích.
- Xây dựng ma trận kiểm thử để tách lỗi của service-under-test, lỗi dependency thật và lỗi do harness/giả lập.
- Xác minh SLI/SLO, dữ liệu và khả năng phục hồi bằng các nguồn bằng chứng có thể truy vết.

## 1. Vì sao phải phân biệt lỗi dependency thật và lỗi giả lập

Một service thường phụ thuộc database, cache, message broker, identity provider, payment provider, DNS, object storage hoặc API nội bộ. Trong kiểm thử, các dependency này có thể được thay bằng mock, stub, fake server hoặc simulator để test nhanh và có tính lặp lại. Cách làm đó hữu ích, nhưng chỉ khi test double phản ánh đúng hợp đồng mà service thực sự sử dụng.

Nếu giả lập trả lỗi khác contract, test có thể thất bại dù service xử lý đúng với provider thật. Ngược lại, giả lập quá đơn giản có thể khiến test pass trong khi production gặp lỗi vì timeout, connection reset, retry semantics, eventual consistency, rate limit hoặc response body khác dự kiến.

Ví dụ, một payment provider thật có thể trả `202 Accepted` kèm trạng thái `PENDING`, sau đó gửi webhook xác nhận kết quả. Một mock trả `200 OK` với trạng thái `SUCCESS` ngay lập tức sẽ bỏ qua cả trạng thái pending, webhook trễ và khả năng callback lặp. Test service với mock đó có thể pass, nhưng không chứng minh service xử lý đúng contract thật.

Trong reliability testing, mục tiêu không phải loại bỏ test double. Mục tiêu là biết chính xác phần nào được mô phỏng, phần nào được xác minh với provider thật và giới hạn nào còn lại. Khi một test fail, cần xác định nó phản ánh:

1. Lỗi trong service-under-test.
2. Hành vi lỗi thật của dependency.
3. Test double không tuân thủ contract.
4. Test harness hoặc môi trường tạo ra tín hiệu sai.
5. Sự khác nhau giữa contract được tài liệu hóa và hành vi provider đang triển khai.

Không được mặc định mọi lỗi chỉ xuất hiện khi dùng mock là lỗi của mock. Một service có thể phụ thuộc vào hành vi không được contract bảo đảm; khi chuyển sang provider thật, sự khác biệt đó có thể là lỗi sản phẩm cần sửa.

## 2. Contract của dependency gồm những gì?

Contract là tập quy tắc mà consumer và provider cùng dựa vào. Contract không chỉ là URL hoặc cấu trúc JSON. Với reliability, cần xét cả semantics của tương tác và hành vi khi có lỗi.

### 2.1 Giao thức và cấu trúc dữ liệu

- HTTP method, path, header, content type và status code.
- JSON/XML schema, field bắt buộc, kiểu dữ liệu, enum và version.
- gRPC service, method, protobuf field, status code và metadata.
- Message schema, key, header, partition, ordering và serialization.
- Database schema, constraint, isolation level và transaction behavior.
- TLS, certificate, authentication, authorization và credential rotation.

### 2.2 Semantics của kết quả

- Khi nào provider xem request là accepted, committed hoặc completed.
- Response có thể đồng bộ hay chỉ xác nhận đã nhận công việc.
- Một response lỗi có nghĩa request chắc chắn chưa tạo side effect hay không.
- Một timeout có thể xảy ra sau khi provider đã commit hay không.
- Consumer có thể nhận callback/webhook nhiều lần hay không.
- Message có thể được giao lại hoặc đảo thứ tự trong phạm vi nào.
- Dữ liệu đọc sau ghi có nhất quán ngay hay có độ trễ hội tụ.

### 2.3 Semantics về thời gian và tải

- Connect timeout, request timeout và deadline tổng.
- Retryable/non-retryable error và retry budget.
- Rate limit, quota, burst allowance và `Retry-After`.
- Connection keep-alive, pool reuse, idle timeout và connection reset.
- Backpressure, queue capacity, visibility timeout và lease.
- Latency distribution, maintenance window và thời gian failover.

### 2.4 Semantics về tính đúng đắn và phục hồi

- Idempotency key và thời hạn lưu deduplication record.
- Transaction boundary và commit acknowledgment.
- Ordering theo key, partition hoặc aggregate.
- Replay, duplicate delivery, compensation và reconciliation.
- Recovery point, watermark, version và consistency boundary.
- Error response có chứa correlation ID hoặc trạng thái để tra cứu hay không.

Contract cần được lấy từ nguồn có thẩm quyền: API specification, schema registry, provider documentation, service owner hoặc contract test đã được duy trì. Không suy ra semantics chỉ từ một response tình cờ quan sát được trong một lần chạy.

## 3. Phân biệt các loại test double

Các tên mock/stub/fake đôi khi được dùng lẫn nhau. Điều quan trọng là ghi rõ test double làm gì và contract nào nó mô phỏng.

| Loại | Đặc điểm | Dùng phù hợp khi | Giới hạn chính |
| --- | --- | --- | --- |
| Stub | Trả kết quả đã định trước cho lời gọi | Kiểm tra nhánh xử lý đơn giản và input/output | Không mô phỏng đầy đủ state, timing hoặc failure semantics. |
| Mock | Gắn expectation về lời gọi, tham số hoặc thứ tự tương tác | Kiểm tra service có gọi dependency đúng cách | Expectation quá chi tiết có thể khóa test vào implementation. |
| Fake | Triển khai đơn giản nhưng có hành vi stateful, ví dụ in-memory repository | Test logic và workflow với state có thể kiểm soát | Có thể khác transaction, locking, persistence và concurrency của provider thật. |
| Simulator | Mô hình hóa một tập hành vi, tải hoặc failure mode | Thử nghiệm scenario có thể điều khiển thời gian/tải | Chỉ đáng tin trong phạm vi mô hình đã được xác minh. |
| Protocol-compatible test server | Nói cùng giao thức và schema với provider | Contract/integration test có thể lặp lại | Có thể thiếu chi tiết vận hành hoặc semantics đặc thù của provider. |
| Sandbox | Môi trường do provider cung cấp, thường gần contract thật | Xác minh authentication, schema và workflow provider | Có thể khác quota, latency, data volume và failure behavior production. |
| Dependency thật | Kết nối provider/service thực tế | End-to-end, compatibility, performance và resilience validation | Chi phí, biến động, dữ liệu và quyền kiểm soát có thể hạn chế. |

Không có một loại test double phù hợp cho mọi test. Một unit test có thể dùng stub; một integration test cần fake database hoặc container thật; một contract test cần kiểm tra schema/semantics; một resilience test có thể cần dependency thật trong môi trường cô lập hoặc simulator đã được hiệu chỉnh.

## 4. Failure fidelity: giả lập phải đúng loại lỗi và đúng semantics

Một giả lập lỗi chỉ có giá trị nếu nó tạo ra trạng thái tương đương với failure mode mà service cần chịu đựng. Trả về một HTTP 500 không mô phỏng được mọi sự cố dependency.

Các dạng lỗi khác nhau:

- **Connect failure:** không thiết lập được TCP/TLS connection; provider có thể chưa nhận request.
- **Connection reset:** kết nối bị đóng bất ngờ; request có thể đã tới provider.
- **Read timeout:** client không nhận response trong deadline; provider có thể đã xử lý xong.
- **HTTP/gRPC error response:** provider chủ động trả lỗi có status và body theo contract.
- **Slow response:** provider phản hồi chậm nhưng cuối cùng vẫn thành công.
- **Partial response/stream interruption:** một phần dữ liệu đã được gửi trước khi kết nối gián đoạn.
- **Rate limit/quota:** provider từ chối do giới hạn theo thời gian hoặc consumer.
- **Unavailable/failover:** endpoint không sẵn sàng trong một khoảng rồi phục hồi.
- **Stale/inconsistent read:** provider trả dữ liệu cũ hoặc chưa hội tụ theo consistency model.
- **Duplicate/out-of-order event:** callback/message được gửi lại hoặc tới sai thứ tự được bảo đảm.

Ví dụ, HTTP 500 thường là một response hoàn chỉnh. Read timeout là kết quả không rõ: provider có thể đã commit side effect nhưng client không nhận được phản hồi. Nếu test double dùng HTTP 500 để thay cho read timeout, test sẽ không kiểm tra đúng nhánh unknown outcome và idempotency.

### 4.1 Phân loại theo khả năng provider đã nhận request

Khi mô phỏng lỗi, cần biết lỗi xảy ra trước hay sau khi provider nhận và xử lý request:

| Thời điểm lỗi | Trạng thái có thể có | Hành vi consumer cần kiểm tra |
| --- | --- | --- |
| Trước khi kết nối | Provider chưa nhận request | Retry có thể an toàn nếu policy cho phép. |
| Sau khi gửi một phần request | Provider có thể nhận một phần hoặc từ chối | Không tự giả định request chưa được xử lý. |
| Sau khi provider nhận nhưng trước commit | Kết quả có thể chưa durable | Retry theo contract và idempotency. |
| Sau commit nhưng trước response | Side effect đã xảy ra, client không biết | Tra cứu bằng operation ID/idempotency key trước khi retry. |
| Sau response nhưng trước local persistence | Provider thành công nhưng consumer chưa lưu kết quả | Recovery/reconciliation cần khôi phục trạng thái local. |
| Sau publish nhưng trước acknowledgment | Message có thể được giao lại | Deduplication và idempotent handler. |

Giả lập cần cho phép tiêm fault tại đúng cửa sổ liên quan. Chỉ cấu hình “return 500” không đủ để kiểm tra các trạng thái này.

## 5. Contract test và kiểm tra tính tương thích

Contract test xác minh consumer và provider đồng thuận về cấu trúc và semantics của giao tiếp. Contract có thể được kiểm tra từ phía consumer (consumer-driven contract), phía provider (provider verification) hoặc qua schema/protocol conformance.

### 5.1 Consumer-driven contract

Consumer mô tả những request/response hoặc event mà nó thực sự sử dụng. Provider xác minh implementation đáp ứng contract đó. Cách này giúp tránh giả định rằng mọi field của API đều được consumer dùng, đồng thời phát hiện thay đổi gây breaking behavior.

Contract nên bao gồm cả trường hợp lỗi quan trọng:

- Status code và error body.
- Field có thể vắng mặt/null và enum mới.
- Timeout/retry semantics nếu có thể biểu diễn.
- Duplicate event hoặc callback.
- Version/schema compatibility.
- Idempotency và operation status lookup.

Không nên chỉ kiểm tra happy path. Một provider có thể tương thích ở response thành công nhưng không tương thích ở rate limit, pending state hoặc error mapping.

### 5.2 Provider verification

Provider chạy contract suite để xác nhận API/event thực tế đáp ứng các consumer contract đã đăng ký. Cần kiểm tra contract theo version và deployment environment. Nếu provider triển khai thay đổi status code hoặc schema, pipeline cần chỉ ra consumer nào có nguy cơ bị ảnh hưởng.

### 5.3 Schema compatibility không đảm bảo semantic compatibility

Hai response có thể cùng JSON schema nhưng semantics khác. Ví dụ field `status` vẫn là string, nhưng provider thêm giá trị `REVIEW_PENDING`. Consumer dùng enum đóng có thể lỗi khi gặp giá trị mới. Hoặc `200` vẫn hợp schema nhưng trước đây có nghĩa “đã hoàn tất”, nay chỉ có nghĩa “đã tiếp nhận”.

Contract test cần kiểm tra các giá trị và semantics quan trọng, không chỉ validate JSON shape.

## 6. So sánh giả lập với dependency thật

Một quy trình đối chiếu có thể gồm:

1. Chốt contract và version của provider.
2. Chọn tập request/response đại diện, gồm success, error, pending, retry và edge case.
3. Chạy cùng contract suite với test double và sandbox/provider thật.
4. Chuẩn hóa dữ liệu biến động như ID, timestamp và correlation token.
5. So sánh status, schema, state transition, timing envelope và side effect.
6. Ghi khác biệt có chủ đích và khác biệt chưa giải thích.
7. Cập nhật test double hoặc sửa consumer theo contract có thẩm quyền.
8. Chạy lại test reliability với failure mode cần thiết.

Không so sánh byte-for-byte nếu response chứa field ngẫu nhiên hoặc timestamp. So sánh semantic fields, invariant và state transition. Với timing, so sánh phân bố và giới hạn đã định thay vì yêu cầu hai môi trường có latency giống hệt nhau.

### 6.1 Test double drift

Test double có thể lệch dần khỏi provider khi API thay đổi. Các nguyên nhân:

- Schema mới không được cập nhật.
- Error mapping trong mock chỉ dựa trên hiểu biết cũ.
- Mock trả response ngay lập tức, bỏ qua async/pending state.
- Không mô phỏng rate limit, retry-after hoặc quota reset.
- Không mô phỏng duplicate callback, eventual consistency hoặc connection reset.
- Fake database không có constraint/isolation giống database thật.
- Simulator giả định latency hoặc failure distribution không còn đại diện.

Giảm drift bằng contract verification tự động, schema version pinning, periodic sandbox test và ownership rõ cho test double. Khi provider contract thay đổi, consumer và test double cần được review cùng lúc.

## 7. HTTP/API dependency: các sai lệch giả lập thường gặp

### 7.1 Status code và error body

Test double cần trả status và body đúng semantics. Một số khác biệt dễ bị bỏ qua:

- `400` do request không hợp lệ không giống `409` do conflict.
- `401` chưa xác thực không giống `403` đã xác thực nhưng không được phép.
- `404` không tồn tại không nhất thiết giống resource bị ẩn theo policy.
- `409` conflict có thể cần đọc lại trạng thái trước khi retry.
- `429` cần quota/rate-limit semantics và có thể kèm `Retry-After`.
- `503` có thể biểu thị service tạm thời unavailable.
- `202` chỉ xác nhận accepted, không phải business completion.

Nếu mock trả `500` cho tất cả lỗi, consumer không thể kiểm tra chính sách retry và xử lý theo từng loại lỗi.

### 7.2 Header, authentication và TLS

Provider thật có thể yêu cầu header version, idempotency key, correlation ID, authorization scope hoặc certificate. Mock không kiểm tra các yếu tố này có thể làm test pass dù production request bị từ chối.

Contract test nên xác minh header bắt buộc, credential scope và hành vi khi token hết hạn/rotate. Không lưu token thật trong fixture hoặc log; dùng secret test được quản lý đúng cách.

### 7.3 Timeout và connection behavior

Mock HTTP server trả response tức thì không kiểm tra được:

- Connect timeout khác read timeout.
- Keep-alive và idle connection expiry.
- Connection reset sau khi request đã được gửi.
- Slow headers hoặc slow body.
- Partial response/stream interruption.
- Client cancellation và deadline propagation.

Để kiểm tra những tình huống này, cần fault proxy, network shaping, server có khả năng điều khiển thời gian hoặc dependency sandbox có thể tạo delay. Phải xác định fault ở phía client, network hay provider để hiểu kết quả.

## 8. Database dependency: fake/in-memory khác database thật

In-memory fake thường hữu ích cho business logic nhưng không thể đại diện đầy đủ cho database production.

Những khác biệt có thể ảnh hưởng reliability:

- Transaction isolation và visibility.
- Locking, deadlock và lock timeout.
- Unique constraint, foreign key và deferred constraint.
- Query planner, index và execution plan.
- Replication lag và failover.
- Durability, WAL/binlog và commit semantics.
- Connection pool, network reset và prepared statement.
- Timezone, collation, numeric precision và null behavior.

Một fake repository có thể cho phép hai transaction cùng cập nhật record mà database thật sẽ khóa hoặc báo conflict. Test logic vẫn hữu ích, nhưng cần integration test với engine/version tương ứng cho transaction và concurrency.

### 8.1 Kiểm tra contract database

Chọn các test xác minh:

- Migration chạy trên schema thực và có thể resume.
- Constraint từ chối dữ liệu không hợp lệ.
- Transaction rollback/commit theo mong đợi.
- Lock wait/deadlock được xử lý đúng.
- Read-after-write và replica consistency theo contract.
- Connection loss trước/sau commit tạo outcome được phân loại.
- Backup/restore giữ được dữ liệu và transaction boundary.

Không dùng database fake để kết luận RTO/RPO hoặc durability của production engine.

## 9. Message broker dependency: semantics quan trọng hơn API shape

Hai broker có thể cùng hỗ trợ publish/consume nhưng khác nhau về delivery guarantee, ordering, acknowledgment, visibility timeout, retention và consumer rebalance.

Test double cần phản ánh đúng các đặc điểm mà consumer dựa vào:

- At-most-once, at-least-once hoặc semantics khác theo broker.
- Ordering toàn queue, theo partition hay theo key.
- Ack trước/sau commit và redelivery khi consumer crash.
- Offset commit và rebalance behavior.
- Visibility timeout và lease extension.
- Retention, compaction và message expiry.
- DLQ, retry topic và backoff.
- Transactional publish hoặc outbox integration.

Một in-memory queue đơn giản thường không mô phỏng được rebalance, duplicate delivery hoặc persistence sau broker restart. Dùng nó cho unit test logic, sau đó bổ sung integration/reliability test với broker tương thích.

## 10. Payment/identity/cloud provider: sandbox và production khác nhau

Sandbox giúp test workflow mà không tạo side effect thật, nhưng thường có giới hạn:

- Latency thấp hoặc ổn định hơn production.
- Không có quota/rate limit giống production.
- Không mô phỏng đầy đủ outage, network partition hoặc maintenance.
- Callback/webhook có thể được gửi theo lịch đơn giản.
- Data volume và concurrency nhỏ.
- Một số trạng thái lỗi chỉ có thể kích hoạt bằng test card hoặc fixture đặc biệt.
- Credential, certificate và permission khác production.

Không kết luận sandbox chứng minh khả năng chịu tải production. Hãy ghi rõ phần nào đã xác minh bằng sandbox và phần nào cần test ở môi trường production-like hoặc provider thật.

Đối với payment, kiểm tra pending, success, decline, duplicate webhook, webhook trễ, timeout sau authorization/capture và tra cứu trạng thái theo provider reference. Đối với identity provider, kiểm tra token expiry, key rotation, JWKS cache, clock skew, rate limit và outage của discovery endpoint. Đối với cloud API, kiểm tra quota, throttling, eventual consistency và resource state transition.

## 11. Thiết kế simulator/fault proxy có contract rõ

Một simulator hữu ích nên có cấu hình khai báo thay vì hành vi ẩn trong code. Mỗi fault profile có thể chứa:

- Dependency/endpoint được tác động.
- Loại fault: connect failure, delay, reset, status code, malformed response, duplicate callback hoặc stale read.
- Tỷ lệ áp dụng và phân bố thời gian.
- Điểm fault: trước nhận request, sau nhận, sau commit hoặc trước response.
- Thời lượng và điều kiện tự gỡ.
- Request filter/correlation ID để giới hạn phạm vi.
- Expected observation và guardrail.
- Version của contract/schema đang mô phỏng.

Ví dụ cấu hình minh họa:

```yaml
profile: payment-read-timeout-after-commit
contractVersion: v3
target: payment-authorize
fault:
  type: response_delay_then_reset
  injectionPoint: after-provider-commit
  probability: 0.05
  delay: 3s
scope:
  testRunId: reliability-run-042
limits:
  maxAffectedRequests: 100
  duration: 2m
expected:
  operationOutcome: queryable-by-idempotency-key
  duplicateCharge: 0
```

Đây là ví dụ khái niệm, không phải schema chuẩn của một công cụ cụ thể. Simulator phải công bố semantics của từng fault và được kiểm tra bằng test riêng. Nếu `after-provider-commit` chỉ delay response nhưng không thực sự lưu state, nó không mô phỏng đúng unknown outcome sau commit.

### 11.1 Simulator phải có trạng thái và lịch sử

Với dependency stateful, cần lưu trạng thái operation, idempotency key, event đã phát và callback đã gửi. Có thể cần điều khiển thời gian để test TTL, retry-after hoặc webhook delay. Trạng thái phải cô lập theo test run để tránh một test ảnh hưởng test khác.

### 11.2 Không giả lập mọi lỗi bằng một exception

Một `IOException` chung không thể phân biệt DNS failure, connection refused, reset, timeout hoặc TLS handshake error. Consumer có thể xử lý các trường hợp này khác nhau. Nếu contract hoặc resilience policy phân biệt, simulator cũng phải phân biệt.

## 12. Phân loại nguồn lỗi khi test thất bại

Khi test fail, dùng một quy trình điều tra thống nhất:

1. Xác định assertion nào thất bại và contract nào đang được kiểm tra.
2. Thu test run ID, seed, service build, dependency version và simulator profile.
3. Đối chiếu request/response hoặc message ở cả hai phía nếu có.
4. Kiểm tra provider thật/sandbox có thực sự tuân thủ contract tại thời điểm đó không.
5. Kiểm tra simulator có tạo đúng failure point, timing và side effect không.
6. Kiểm tra service-under-test có xử lý đúng semantics được tài liệu hóa không.
7. Phân loại observed fact, hypothesis và unknown.
8. Tạo regression scenario sau khi xác định nguyên nhân.

### 12.1 Ma trận phân loại

| Bằng chứng | Phân loại có khả năng | Hành động tiếp theo |
| --- | --- | --- |
| Provider thật trả status/schema ngoài contract | Dependency thật hoặc provider regression | Lưu response, provider version/time; xác minh tài liệu và báo owner/provider. |
| Provider thật đúng contract, mock trả khác | Test double drift | Sửa simulator/contract fixture rồi chạy lại. |
| Mock và provider đều đúng contract, service xử lý sai | Lỗi service-under-test | Sửa consumer và thêm regression test. |
| Chỉ fail trên runner, request không tới provider | Harness/network/environment | Kiểm tra DNS, proxy, resource và generator. |
| Timeout xảy ra sau provider commit nhưng test coi là chưa xử lý | Contract/test semantics sai hoặc consumer bug | Kiểm tra operation lookup và idempotency. |
| Sandbox pass nhưng production có quota/latency khác | Môi trường chưa đại diện | Bổ sung test profile và ghi giới hạn áp dụng. |
| Không có trace/correlation ID để đối chiếu | Chưa đủ bằng chứng | Ghi `inconclusive`, bổ sung observability rồi tái chạy. |

Không buộc phải chọn một nguyên nhân duy nhất nếu có nhiều yếu tố. Ví dụ simulator sai timeout nhưng consumer cũng thiếu xử lý unknown outcome; cần ghi cả hai vấn đề riêng.

## 13. Ví dụ: payment provider timeout sau khi đã nhận giao dịch

Giả sử order service gọi payment provider để authorize khoản thanh toán. Provider có contract:

- Request chứa idempotency key duy nhất cho một lần authorize logic.
- `200` với `AUTHORIZED` nghĩa là provider đã authorize.
- `202` với `PENDING` nghĩa là provider đã nhận và đang xử lý.
- `429` có thể kèm `Retry-After`.
- Client timeout không chứng minh provider chưa xử lý request.
- Consumer có thể tra trạng thái theo idempotency key hoặc provider reference.
- Webhook có thể được gửi lại và cần deduplicate.

### 13.1 Mock sai contract

Mock hiện tại chỉ có hai hành vi:

- Trả `200 AUTHORIZED` ngay lập tức.
- Trả `500 FAILED` ngay lập tức.

Mock không có `PENDING`, `429`, timeout sau commit hoặc duplicate webhook. Test pass không chứng minh order service xử lý đúng các trạng thái thật.

### 13.2 Thiết kế scenario đúng hơn

Tạo simulator stateful:

1. Nhận authorize request và ghi operation theo idempotency key.
2. Với một nhóm request, commit trạng thái `AUTHORIZED`.
3. Delay response vượt read timeout hoặc reset connection.
4. Cho consumer tra cứu trạng thái theo cùng idempotency key.
5. Gửi webhook trễ, sau đó gửi lại cùng event ID.
6. Xác minh order service không tạo authorize thứ hai và webhook chỉ áp dụng side effect một lần.

Một scenario khác trả `202 PENDING`, rồi chuyển state thành `AUTHORIZED` và gửi callback. Consumer phải giữ trạng thái pending, không đánh dấu đơn hàng đã thanh toán trước khi có bằng chứng hoàn tất theo contract.

### 13.3 Bằng chứng cần thu

- Request ID, order ID, idempotency key và provider reference.
- Timestamp gửi, provider receive/commit, timeout và webhook.
- Provider operation state và response/error code.
- Order/payment state transition trong database.
- Số lần authorize logic và số side effect thực tế.
- Webhook delivery count và deduplication record.
- SLI latency/error và thời gian reconciliation.

Nếu mock không có provider state bền vững, test không thể xác minh unknown outcome. Khi đó cần nâng simulator hoặc chạy integration test với sandbox hỗ trợ workflow tương đương.

## 14. Ví dụ: broker fake không mô phỏng redelivery

Một fake queue trong unit test thực hiện `receive()` rồi xóa message ngay lập tức. Worker xử lý database transaction và sau đó gọi `ack()`. Nếu worker crash sau commit nhưng trước ack, fake queue đã xóa message nên test không giao lại. Test pass dù broker thật dùng at-least-once và sẽ redeliver message.

Để kiểm tra đúng:

1. Fake cần giữ message invisible/in-flight cho tới ack hoặc visibility timeout.
2. Khi worker crash trước ack, message phải trở lại trạng thái có thể giao.
3. Worker mới nhận lại cùng message ID.
4. Inbox/idempotency phải ngăn side effect trùng.
5. Test đối chiếu database, outbox và broker state.
6. Integration test với broker tương thích xác nhận behavior thật về visibility/ack/rebalance.

Nếu fake không mô phỏng semantics này, nó vẫn hữu ích cho test business logic đơn giản nhưng không phù hợp để chứng minh crash recovery của consumer.

## 15. Chọn tầng test phù hợp với câu hỏi reliability

| Tầng test | Dependency thường dùng | Câu hỏi có thể trả lời | Điều không nên kết luận |
| --- | --- | --- | --- |
| Unit | Stub/mock/fake | Logic mapping, retry decision, state machine | Provider thật có latency/failure giống mock. |
| Contract | Provider verification/schema fixture | Consumer/provider có cùng giao thức và semantics đã khai báo không? | Hệ thống chịu được outage hoặc peak load. |
| Integration | Container, fake có fidelity cao hoặc sandbox | Transaction, protocol, persistence, acknowledgment có đúng không? | Production capacity hoặc region DR đạt mục tiêu. |
| End-to-end | Nhiều dependency thật/sandbox | Critical journey hoạt động qua các service không? | Tất cả failure mode hiếm đã được bao phủ. |
| Reliability/fault injection | Dependency thật trong môi trường cô lập, fault proxy hoặc simulator đã hiệu chỉnh | Timeout, failover, overload, retry và recovery có giữ invariant không? | Môi trường khác có hành vi giống hệt nếu topology/capacity khác. |
| Production observability/game day | Production telemetry hoặc thử nghiệm được phê duyệt | Hành vi thực tế và giới hạn áp dụng ra sao? | Một lần chạy đại diện cho mọi tải và mọi failure mode. |

Kết hợp nhiều tầng để vừa có tốc độ feedback vừa có fidelity. Không cần gọi provider thật trong mọi unit test; cũng không nên dùng mock duy nhất để chứng minh khả năng phục hồi của dependency.

## 16. Kiểm tra SLI/SLO và độ tin cậy của test double

Test double có thể ảnh hưởng đến kết quả đo. Nếu mock trả response trong 1 ms trong khi provider thật có p99 400 ms, test latency end-to-end sẽ đánh giá quá lạc quan. Nếu simulator tạo delay cố định 2 giây, nó có thể không phản ánh tail distribution hoặc burst của provider.

Để sử dụng simulator cho performance/reliability:

- Ghi nguồn phân bố latency và failure rate.
- Hiệu chỉnh theo telemetry hoặc contract/provider sandbox khi có thể.
- Mô phỏng correlation giữa tải và lỗi nếu có cơ sở.
- Tách thời gian của simulator khỏi thời gian xử lý service-under-test.
- Kiểm tra generator/simulator không trở thành bottleneck.
- Ghi version và profile để kết quả có thể tái lập.
- Báo rõ kết luận chỉ áp dụng trong phạm vi mô hình đã xác minh.

Một simulator tạo đúng status code nhưng latency không đại diện vẫn có thể dùng cho functional resilience test, nhưng không đủ cho capacity conclusion. Hãy ghi rõ mục tiêu test để tránh dùng một profile ngoài phạm vi.

## 17. Checklist trước khi chấp nhận kết quả

- [ ] Contract dependency có version và nguồn có thẩm quyền.
- [ ] Giao thức, schema và error semantics được mô tả.
- [ ] Timeout, retry, rate limit, idempotency và ordering được xác định.
- [ ] Test double được phân loại rõ: stub, mock, fake, simulator hoặc sandbox.
- [ ] Failure profile chỉ rõ fault type và điểm xảy ra trước/sau receive/commit/response.
- [ ] Contract test bao gồm cả happy path và error/pending/retry cases quan trọng.
- [ ] Provider verification hoặc sandbox test kiểm tra test double không drift.
- [ ] Database/broker fake không được dùng để kết luận semantics chưa mô phỏng.
- [ ] Test có correlation ID, request/message ID và artifact đủ để đối chiếu.
- [ ] Timeout/unknown outcome được phân biệt với lỗi chắc chắn chưa xử lý.
- [ ] Duplicate, missing, ordering và business invariant được kiểm tra.
- [ ] SLI/SLO và latency claim chỉ dùng profile có fidelity phù hợp.
- [ ] Lỗi được phân loại thành service, dependency, simulator, harness hoặc inconclusive.
- [ ] Giới hạn môi trường và phần chưa được xác minh được ghi trong report.

## Kết luận

Một dependency failure test chỉ đáng tin khi test double phản ánh đúng contract và failure semantics mà consumer gặp trong thực tế. Hãy xác định giao thức, state transition, timeout, retry, idempotency, ordering và consistency; kiểm tra simulator bằng contract test và đối chiếu định kỳ với sandbox hoặc provider thật. Khi test fail, thu bằng chứng hai phía để phân biệt lỗi service, dependency, giả lập và harness. Chỉ kết luận về reliability, SLI/SLO hoặc recovery trong phạm vi fidelity đã được xác minh; nếu thiếu bằng chứng, ghi rõ chưa đủ cơ sở thay vì gọi đó là lỗi giả.
