# Webhook receiver

## Mục tiêu bài học

Sau bài này, bạn có thể xác định bề mặt tấn công của endpoint nhận webhook; phân biệt xác thực sender với xác thực người dùng thông thường; triển khai xác minh chữ ký trên raw request body, timestamp và chống replay; quản lý secret và vòng đời key; xác thực event, tenant và schema; xử lý retry, duplicate delivery và queue một cách an toàn; đồng thời giới hạn tài nguyên, bảo vệ dữ liệu và theo dõi hoạt động bất thường. Bạn cũng sẽ biết cách kiểm thử webhook trong môi trường được phê duyệt và điều tra khi signing secret hoặc endpoint có dấu hiệu bị lộ.

## 1. Webhook receiver là gì?

**Webhook receiver** là endpoint mạng tiếp nhận thông điệp HTTP do một hệ thống khác chủ động gửi đến khi xảy ra sự kiện. Hệ thống gửi thường được gọi là provider hoặc sender; hệ thống nhận là consumer hoặc receiver. Ví dụ, payment provider gửi sự kiện thanh toán, source control gửi sự kiện push, nền tảng SaaS gửi thông báo thay đổi subscription hoặc dịch vụ giao hàng gửi trạng thái vận đơn.

Webhook giúp hệ thống tích hợp theo hướng event-driven mà không cần polling liên tục. Tuy nhiên, endpoint nhận webhook thường được công khai hoặc cho phép kết nối từ một mạng bên ngoài, và nội dung request có thể ảnh hưởng đến dữ liệu hoặc hành động nội bộ. Vì vậy, webhook receiver là một điểm vào trong attack surface của ứng dụng.

Một webhook flow thường có các thành phần:

- Provider tạo event và serialize payload.
- Provider ký request hoặc dùng cơ chế xác thực đã thỏa thuận.
- Request đi qua DNS, Internet, CDN/WAF, load balancer hoặc API gateway.
- Receiver giới hạn request, xác minh sender và kiểm tra payload.
- Ứng dụng xác định event type, tenant và quyền xử lý.
- Event được ghi nhận, chống trùng lặp và đưa vào queue hoặc xử lý đồng bộ.
- Worker thực hiện nghiệp vụ và phát sinh audit/telemetry.
- Provider có thể retry nếu không nhận được phản hồi thành công.

```mermaid
flowchart LR
    P[Webhook provider] -->|HTTPS + signature| E[Edge / WAF / API gateway]
    E --> R[Webhook receiver]
    R --> V[Verify sender, timestamp, schema]
    V --> D[Deduplicate and persist]
    D --> Q[Durable queue]
    Q --> W[Worker / business handler]
    W --> A[Audit and monitoring]
    R -->|2xx after durable acceptance| P
```

Webhook không phải một cơ chế xác thực mặc định. HTTPS bảo vệ đường truyền và xác minh server endpoint, nhưng không tự chứng minh request đến từ provider hợp lệ. Receiver cần xác minh nguồn gửi bằng chữ ký, mTLS, token hoặc cơ chế khác được thiết kế rõ ràng.

## 2. Lập bản đồ webhook attack surface

Mỗi webhook endpoint cần được kiểm kê như một điểm vào độc lập. Một ứng dụng có thể có nhiều receiver cho nhiều provider, tenant, event type hoặc môi trường; không nên gộp tất cả vào một cấu hình chung nếu trust boundary khác nhau.

| Trường | Nội dung cần ghi nhận |
|---|---|
| Webhook ID | Định danh ổn định của integration/endpoint |
| Provider | Hệ thống gửi và owner bên ngoài |
| Endpoint | Hostname, path, listener và environment |
| Exposure | Public, private, partner network, gateway hoặc VPN |
| Authentication | HMAC, asymmetric signature, mTLS, token hoặc provider-specific scheme |
| Signing key | Secret/key reference, version, owner và rotation status |
| Event types | Danh sách event được phép nhận và xử lý |
| Tenant mapping | Cách xác định tenant từ endpoint/key/account đã xác minh |
| Payload schema | Content type, version, size và validation policy |
| Replay/idempotency | Timestamp tolerance, event ID và dedupe window |
| Processing path | Sync handler, durable queue, worker và downstream services |
| Rate/resource limits | Request rate, body size, timeout, concurrency và quota |
| Data classification | Dữ liệu cá nhân, payment metadata hoặc thông tin nội bộ |
| Owner | Team chịu trách nhiệm endpoint và business integration |
| Evidence/last verified | Nguồn inventory, test và thời điểm review |

Nguồn khám phá gồm API gateway route, ingress/load balancer config, application router, provider dashboard, integration registry, DNS, WAF policy, secret manager, queue subscription, event handler code và log. Cần tìm cả endpoint cũ không còn được dùng nhưng vẫn nhận request hoặc giữ secret.

## 3. Xác định trust boundary và trách nhiệm sender/receiver

Provider kiểm soát thời điểm gửi, payload và một phần header; receiver kiểm soát xác minh, mapping danh tính, xử lý nghiệp vụ và phản hồi. Hai hệ thống có thể khác nhau về thời gian, retry semantics, schema version và khả năng đồng bộ.

Khi thiết kế, cần trả lời:

- Provider nào được phép gửi đến endpoint này?
- Endpoint có dùng chung cho nhiều provider hoặc tenant không?
- Sender được xác minh bằng bằng chứng nào?
- Bằng chứng xác thực có gắn với body, timestamp, method, path hoặc key ID không?
- Event type nào được chấp nhận và event type nào bị bỏ qua?
- Tenant được xác định từ đâu và có được ràng buộc với signing key không?
- Payload có thể yêu cầu receiver gọi URL hoặc service khác không?
- Request được xử lý trước hay sau khi ghi bền vững?
- Provider retry thế nào và receiver xử lý duplicate ra sao?
- Ai có quyền tạo, sửa, disable hoặc rotate webhook integration?

Không coi các trường `source`, `tenant_id`, `account_id` hoặc `event_type` trong JSON là bằng chứng danh tính. Các trường này là dữ liệu do sender cung cấp; chỉ sử dụng sau khi request được xác thực và đối chiếu với cấu hình integration đã được cấp.

## 4. Bảo vệ endpoint và đường truyền

Webhook receiver thường cần nhận request từ Internet, nhưng có thể giới hạn exposure bằng edge policy và cấu hình mạng phù hợp.

Các kiểm soát cơ bản:

- Chỉ mở HTTPS; chuyển HTTP sang HTTPS hoặc từ chối theo thiết kế.
- Dùng chứng thư hợp lệ, TLS policy hiện hành và quản lý gia hạn.
- Chỉ công khai hostname/path cần thiết; không đưa admin console hoặc debug endpoint vào cùng route.
- Đặt receiver sau API gateway, reverse proxy hoặc WAF nếu phù hợp.
- Giới hạn source network theo provider khi provider có dải IP chính thức, ổn định và được duy trì.
- Dùng rate limit, connection limit, body-size limit và timeout.
- Hạn chế method và content type theo contract.
- Giữ backend receiver không public trực tiếp nếu edge là điểm kiểm soát bắt buộc.
- Ghi log request metadata an toàn và correlation ID.

IP allowlist chỉ là lớp phòng vệ bổ sung. Dải IP của provider có thể thay đổi, dùng chung cho nhiều customer hoặc đi qua CDN. IP source không thay thế signature verification. Nếu dùng allowlist, cần lấy danh sách từ kênh chính thức, cập nhật có kiểm soát và theo dõi thay đổi.

### 4.1. Path và endpoint identity

Endpoint path có thể là một định danh integration, nhưng không nên dùng một URL khó đoán làm cơ chế xác thực duy nhất. Nếu provider bắt buộc dùng token trong URL path, xem token đó như bearer secret: không ghi vào access log, analytics, referrer hoặc error report; có cơ chế rotate và revoke.

Tránh đặt secret trong query string vì URL thường xuất hiện trong log, proxy, browser history và telemetry. Ưu tiên header chữ ký hoặc cơ chế xác thực được provider hỗ trợ.

### 4.2. WAF và proxy

WAF có thể chặn request bất thường, giới hạn kích thước hoặc rate, nhưng không thay thế xác minh chữ ký. Một rule WAF có thể làm thay đổi body, header hoặc encoding; receiver phải xác minh đúng dữ liệu mà provider đã ký. Nếu proxy giải nén hoặc chuẩn hóa body, cần bảo đảm quá trình signature verification vẫn dùng đúng representation theo provider contract.

## 5. Xác minh sender bằng chữ ký

Nhiều provider dùng HMAC hoặc chữ ký bất đối xứng để xác minh webhook. Chữ ký thường được gửi trong header cùng timestamp hoặc key identifier. Receiver tính toán hoặc xác minh chữ ký trên dữ liệu nhận được rồi so sánh với giá trị được gửi.

### 5.1. HMAC

HMAC dùng một secret chung giữa provider và receiver. Provider tính MAC từ payload hoặc một chuỗi canonical gồm timestamp và payload; receiver dùng cùng secret để tính lại và so sánh.

Luồng khái quát:

1. Đọc raw request body dưới giới hạn kích thước.
2. Đọc signature header và timestamp/key ID theo provider contract.
3. Chọn signing secret đã được cấu hình cho integration.
4. Tạo MAC theo đúng thuật toán và canonicalization của provider.
5. So sánh chữ ký theo cách constant-time.
6. Kiểm tra timestamp và replay policy.
7. Chỉ sau khi xác minh thành công mới parse và xử lý payload theo schema.

Ví dụ minh họa HMAC-SHA256 bằng Python:

```python
import hashlib
import hmac

def verify_hmac(raw_body: bytes, supplied_signature: str, secret: bytes) -> bool:
    expected = hmac.new(secret, raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, supplied_signature)
```

Đây chỉ là ví dụ khái niệm. Provider có thể ký timestamp, method, path hoặc chuỗi canonical khác thay vì chỉ raw body; định dạng header, prefix, encoding và thuật toán phải theo tài liệu provider. Không tự chọn canonicalization riêng rồi giả định tương thích.

### 5.2. Dùng raw body

Một lỗi phổ biến là parse JSON rồi serialize lại trước khi tính chữ ký. Khoảng trắng, thứ tự key, Unicode escaping hoặc định dạng số có thể thay đổi, làm chữ ký không còn khớp hoặc tạo khác biệt giữa dữ liệu được xác minh và dữ liệu được xử lý.

Nếu provider ký raw body, hãy xác minh trên đúng byte sequence nhận được trước khi JSON parser biến đổi nội dung. Middleware không được sửa body trước bước xác minh. Sau khi signature hợp lệ, parse cùng raw body đó và chuyển object đã kiểm tra cho handler.

### 5.3. Constant-time comparison

Không dùng phép so sánh chuỗi thông thường nếu thư viện có hàm constant-time dành cho MAC/signature. So sánh constant-time giúp giảm rò rỉ thông tin qua thời gian xử lý. Đồng thời kiểm tra format và độ dài chữ ký trước khi so sánh, nhưng tránh tạo khác biệt phản hồi tiết lộ từng phần của secret.

### 5.4. Chữ ký bất đối xứng

Một số hệ thống dùng private key để ký và public key để xác minh. Receiver chỉ cần public key của sender; private key được giữ ở phía provider. Cần kiểm tra key ID, thuật toán, key validity, rotation và nguồn phân phối public key. Không chấp nhận thuật toán yếu hoặc thuật toán do request tùy ý chọn nếu policy không cho phép.

## 6. Timestamp và chống replay

Một request có chữ ký hợp lệ vẫn có thể bị ghi lại rồi gửi lại. Replay có thể khiến một hành động được thực hiện nhiều lần nếu receiver không có cơ chế chống trùng lặp.

Các biện pháp:

- Provider ký timestamp cùng payload nếu giao thức hỗ trợ.
- Receiver từ chối request có timestamp ngoài cửa sổ thời gian cho phép.
- Đồng bộ thời gian server bằng nguồn đáng tin và theo dõi clock drift.
- Lưu event ID hoặc delivery ID đã xử lý trong thời gian phù hợp.
- Dùng unique constraint hoặc atomic deduplication để tránh race giữa hai request đồng thời.
- Kết hợp idempotency ở tầng nghiệp vụ cho thao tác có side effect.

Timestamp window chỉ giảm khả năng replay trong khoảng thời gian cũ; nó không ngăn duplicate trong cùng cửa sổ hoặc provider retry hợp lệ. Event ID và idempotent handler vẫn cần thiết.

Không dùng timestamp từ payload chưa xác thực làm căn cứ cho quyết định bảo mật. Chỉ đánh giá timestamp sau khi chữ ký bao phủ trường đó đã được xác minh.

## 7. Secret, key ID và rotation

HMAC secret là credential có thể cho phép tạo request giả mạo. Nếu secret bị lộ, attacker có thể ký payload giả cho đến khi key bị thu hồi hoặc thay thế.

Nguyên tắc quản lý:

- Sinh secret đủ mạnh bằng cơ chế tạo ngẫu nhiên an toàn.
- Lưu trong secret manager/vault, không lưu trong source code, database log hoặc dashboard không được bảo vệ.
- Giới hạn quyền đọc secret cho receiver/service identity cần thiết.
- Dùng secret riêng cho từng provider, integration, tenant hoặc environment khi phù hợp.
- Có key ID/version để hỗ trợ rotation mà không cần thử tất cả secret.
- Có quy trình overlap ngắn khi provider hỗ trợ hai key đồng thời.
- Thu hồi key cũ sau thời hạn chuyển đổi và xác minh không còn request hợp lệ dùng key đó.
- Audit truy cập, thay đổi và export secret.
- Không gửi secret qua email/chat hoặc ghi vào ticket.

Khi rotate, cần đồng bộ provider và receiver theo thứ tự được hỗ trợ bởi giao thức. Tránh khoảng thời gian receiver chấp nhận vô thời hạn cả key cũ lẫn key mới. Nếu nghi ngờ compromise, ưu tiên revoke key cũ, phát key mới qua kênh an toàn và kiểm tra event bất thường trong khoảng thời gian bị ảnh hưởng.

## 8. Xác thực event, schema và business authorization

Chữ ký hợp lệ chứng minh request được tạo bởi bên nắm giữ key tương ứng theo giao thức; nó không tự chứng minh mọi event type hoặc hành động trong payload đều được phép.

Sau khi xác minh sender, receiver cần:

- Kiểm tra `event_type` nằm trong allowlist đã đăng ký.
- Kiểm tra schema và version; từ chối cấu trúc sai hoặc không hỗ trợ.
- Giới hạn độ dài string, số phần tử, độ sâu object và kích thước nested data.
- Xác minh event reference thuộc provider account/integration đã cấu hình.
- Ánh xạ integration/key ID sang tenant từ server-side configuration.
- Kiểm tra trạng thái integration: active, suspended hoặc revoked.
- Áp dụng quy tắc nghiệp vụ trước khi thay đổi dữ liệu.
- Không tin role, tenant ID hoặc quyền do payload tự khai báo.

Ví dụ, một webhook `subscription.updated` có thể cập nhật trạng thái subscription nhưng không được phép tự thay đổi billing owner hoặc quyền quản trị tenant chỉ vì payload chứa các trường đó. Event phải được xử lý theo hợp đồng và quyền đã xác định.

### 8.1. Schema versioning

Provider có thể thêm trường mới, thay kiểu dữ liệu hoặc gửi event version khác. Receiver nên có schema version được hỗ trợ, quy tắc tương thích và cách xử lý event không nhận biết. Không âm thầm bỏ qua field quan trọng làm thay đổi ý nghĩa nghiệp vụ; không deserialize object tùy ý thành class có side effect.

### 8.2. Content type và encoding

Chỉ chấp nhận content type được contract cho phép, thường là JSON hoặc một định dạng xác định khác. Kiểm tra charset/encoding và từ chối body mơ hồ hoặc không hợp lệ. Không tự động parse XML, multipart hoặc file upload nếu webhook không cần các định dạng đó.

## 9. Tenant isolation và mapping integration

Trong SaaS, một receiver có thể nhận event từ nhiều khách hàng. Việc xác định tenant là bước bảo mật quan trọng.

Các nguyên tắc:

- Dùng endpoint ID, provider account ID hoặc signing key mapping đã được lưu phía server để xác định integration.
- Không lấy `tenant_id` trong body làm căn cứ duy nhất.
- Ràng buộc provider account, key ID và tenant theo cấu hình đã xác minh.
- Mỗi tenant có secret/key riêng nếu provider và kiến trúc hỗ trợ.
- Kiểm tra event object thuộc account/tenant tương ứng trước khi cập nhật dữ liệu.
- Đưa tenant context vào queue message từ server-side mapping, không sao chép mù quáng trường tenant từ payload.
- Dùng database constraint hoặc authorization ở worker để tránh ghi nhầm tenant.
- Có audit cho việc tạo, thay đổi, disable và rotate integration.

Nếu một provider dùng chung signing secret cho nhiều customer, receiver cần thêm bằng chứng ràng buộc account/event với tenant, ví dụ provider account ID đã đăng ký hoặc resource ownership được xác minh qua API chính thức. Không suy ra tenant chỉ từ email, tên hiển thị hoặc một trường tự khai báo.

## 10. Idempotency và xử lý duplicate delivery

Webhook provider thường dùng cơ chế at-least-once delivery: nếu không nhận được phản hồi đúng hạn, provider có thể gửi lại cùng event. Receiver phải giả định duplicate có thể xảy ra, kể cả khi lần xử lý trước đã thành công nhưng response bị mất.

Thiết kế idempotent:

- Dùng event ID/delivery ID ổn định theo provider.
- Tạo unique key kết hợp provider/integration và event ID.
- Ghi nhận trạng thái tiếp nhận trong transaction hoặc thao tác nguyên tử.
- Không thực hiện side effect trước khi dedupe được bảo đảm.
- Handler có thể chạy lại mà không tạo thanh toán, cấp quyền hoặc gửi thông báo trùng.
- Lưu trạng thái processing, succeeded, failed và retryable theo mô hình rõ ràng.
- Đặt retention cho dedupe record theo thời gian provider có thể retry và yêu cầu nghiệp vụ.

Không chỉ kiểm tra event ID trong cache rồi xử lý sau; hai request đồng thời có thể cùng thấy ID chưa tồn tại. Dùng unique constraint hoặc atomic insert/claim để chỉ một request nhận quyền xử lý event.

Idempotency key cần được xác định đúng scope. Hai provider khác nhau có thể dùng cùng một chuỗi event ID; vì vậy nên kết hợp provider hoặc integration ID để tránh collision.

## 11. Đồng bộ, bất đồng bộ và durable queue

Webhook handler có thể xử lý nghiệp vụ ngay trong HTTP request hoặc ghi event vào queue để worker xử lý sau. Xử lý bất đồng bộ thường giúp giảm timeout và tách request intake khỏi tác vụ nặng.

Một pattern an toàn:

1. Nhận request và áp dụng giới hạn mạng/body.
2. Xác minh chữ ký, timestamp và schema cơ bản.
3. Xác định integration/tenant từ cấu hình server-side.
4. Ghi event và dedupe key vào durable store/queue theo thao tác nguyên tử.
5. Trả response 2xx sau khi event đã được chấp nhận bền vững.
6. Worker xử lý nghiệp vụ, cập nhật trạng thái và retry có giới hạn.

Không trả 2xx trước khi event được lưu bền vững nếu hệ thống không có cơ chế phục hồi tương ứng. Nếu process crash sau response nhưng trước khi ghi event, provider sẽ không gửi lại và event có thể mất.

Ngược lại, không giữ HTTP request mở quá lâu để chờ tác vụ nặng nếu provider có timeout ngắn. Thiết kế response code và retry theo provider contract. Một số provider coi 2xx là đã nhận; một số dùng response cụ thể khác. Không giả định mọi provider có cùng semantics.

### 11.1. Transactional outbox và inbox

Inbox pattern lưu event đã nhận cùng trạng thái xử lý và unique key. Transactional outbox có thể dùng khi xử lý webhook làm phát sinh event nội bộ cần publish cùng transaction database. Chọn pattern phù hợp để tránh tình trạng dữ liệu đã commit nhưng queue publish thất bại hoặc ngược lại.

### 11.2. Dead-letter queue

Event không xử lý được sau số lần retry giới hạn có thể chuyển vào dead-letter queue (DLQ). DLQ cần quyền truy cập hạn chế, retention rõ ràng và quy trình redrive có kiểm soát. Không tự động replay tất cả event lỗi mà không xác minh nguyên nhân và idempotency.

## 12. Retry, response code và ordering

Provider có thể retry khi timeout, lỗi mạng hoặc response thuộc nhóm không thành công. Receiver cần hiểu chính sách retry của từng provider:

- Khoảng thời gian và số lần retry.
- Backoff và jitter.
- Có gửi lại cùng event ID hay tạo delivery ID mới không.
- Có bảo đảm thứ tự event không?
- Có API để xem lại hoặc redeliver event không?
- Response code nào được xem là accepted?

Không dùng response 2xx cho request chưa xác thực hoặc payload không hợp lệ nếu provider cần biết lỗi để xử lý; nhưng cũng không tiết lộ chi tiết nội bộ trong response. Chọn 4xx/5xx theo contract và policy retry. Nếu event hợp lệ nhưng xử lý bất đồng bộ, response có thể xác nhận đã lưu bền vững chứ không nhất thiết nghiệp vụ đã hoàn tất.

Webhook có thể đến sai thứ tự. Nếu event `payment.updated` đến trước `payment.created`, hoặc event cũ đến sau event mới, handler cần kiểm tra version, sequence number, object updated-at hoặc trạng thái hiện tại trước khi ghi đè. Không dựa hoàn toàn vào thứ tự nhận HTTP request.

## 13. Payload không đáng tin và SSRF

Payload webhook có thể chứa URL, hostname, file reference, callback address hoặc resource locator. Nếu receiver tự động truy cập các giá trị này, webhook có thể trở thành điểm khởi phát SSRF hoặc data exfiltration.

Ví dụ rủi ro:

- Event chứa URL ảnh và backend tải URL đó để tạo preview.
- Payload chứa callback URL và worker gửi request đến đó.
- Integration import nội dung từ link do sender truyền.
- Receiver tải file đính kèm từ một URL không được xác minh.

Biện pháp:

- Không tự động fetch URL chỉ vì payload đã được ký.
- Nếu nghiệp vụ cần fetch, xác định destination allowlist và kiểm tra scheme/host/IP tại thời điểm kết nối.
- Chặn loopback, private, link-local, metadata và control-plane destination ngoài nhu cầu.
- Kiểm tra DNS và redirect; tắt redirect nếu không cần.
- Giới hạn port, timeout, số redirect, response size và content type.
- Dùng egress proxy/network policy độc lập với validation trong ứng dụng.
- Không chuyển tiếp credential nội bộ sang URL trong payload.
- Lưu file vào vùng staging riêng và quét/parse trong worker có quyền hạn chế.

Chữ ký hợp lệ chứng minh payload đến từ sender có key, nhưng sender có thể bị xâm nhập hoặc gửi dữ liệu sai. Sender không được mặc nhiên có quyền yêu cầu receiver truy cập mọi địa chỉ mạng.

## 14. Giới hạn tài nguyên và chống DoS

Webhook endpoint có thể bị gửi request quá lớn, quá nhiều hoặc được thiết kế để làm parser/worker tiêu tốn tài nguyên.

Áp dụng giới hạn:

- Request body size và header size.
- Request rate theo endpoint, provider, integration hoặc source network.
- Concurrent connection và worker concurrency.
- Read timeout, total request timeout và queue timeout.
- Số phần tử, độ sâu JSON và độ dài field.
- Số event được enqueue và dung lượng queue.
- Retry count, backoff và redrive rate.
- CPU/memory/disk cho parser, file processing và worker.
- Quota theo tenant và provider.

Rate limit không nên chỉ dựa vào IP nếu provider dùng shared NAT hoặc CDN. Kết hợp endpoint/integration identity, signature key ID, source network và global limit. Tuy nhiên, không dùng key ID chưa xác thực làm danh tính đáng tin; nó chỉ có thể hỗ trợ chọn cấu hình hoặc áp dụng giới hạn sơ bộ.

## 15. Xử lý lỗi và phản hồi an toàn

Response không nên tiết lộ signing secret, thuật toán nội bộ, trạng thái tenant khác, database ID hoặc stack trace. Lỗi chi tiết cần được ghi trong log bảo vệ với correlation ID.

Nguyên tắc:

- Dùng response body ngắn, ổn định và không chứa dữ liệu nhạy cảm.
- Không phản hồi lại payload nguyên dạng.
- Không trả thông tin “signature đúng một phần” hoặc key tồn tại/không tồn tại nếu có thể hỗ trợ dò đoán.
- Phân loại lỗi authentication, validation, rate limit, persistence và downstream processing.
- Dùng correlation ID để liên kết request với event record và worker.
- Tránh log body, signature header, token hoặc secret nguyên dạng.
- Đảm bảo exception không làm lộ connection string, internal URL hoặc stack trace.

Với webhook đã xác thực nhưng event type không được hỗ trợ, xử lý theo provider contract: có thể từ chối, lưu vào quarantine hoặc acknowledge và bỏ qua có audit. Không âm thầm xử lý một event không nhận biết như event hợp lệ khác.

## 16. Quản lý provider integration và vòng đời endpoint

Integration cần có trạng thái và owner:

- Pending setup: chưa hoàn tất xác minh endpoint/secret.
- Active: được phép gửi event trong phạm vi đã cấu hình.
- Suspended: tạm dừng do sự cố hoặc yêu cầu owner.
- Rotating: đang chuyển key theo quy trình có thời hạn.
- Revoked: không còn chấp nhận request của integration.
- Retired: endpoint và credential đã được thu hồi, log/metadata giữ theo retention.

Quy trình onboarding nên xác minh provider account, endpoint ownership, signing mechanism, event types, test delivery và secret storage. Quy trình offboarding cần disable provider delivery, revoke key, xóa route hoặc credential không còn cần thiết, dọn queue/retry còn tồn đọng theo policy và cập nhật inventory.

Nếu endpoint dùng chung cho nhiều tenant, mỗi integration cần mapping rõ và có khả năng disable riêng. Không để việc thu hồi một tenant làm ảnh hưởng integration của tenant khác.

## 17. Logging, audit và monitoring

Webhook telemetry cần đủ để xác định ai gửi, event nào được nhận, xác minh ra sao và worker xử lý kết quả gì mà không lưu dữ liệu nhạy cảm không cần thiết.

Các trường hữu ích:

- Webhook/integration ID và provider ID.
- Request ID, delivery ID và event ID đã chuẩn hóa.
- Timestamp nhận và timestamp đã xác minh.
- Signature verification result và key version/reference; không ghi signature/secret nguyên dạng.
- Event type/schema version và payload size.
- Tenant mapping reference được xác định từ cấu hình.
- Source network metadata và edge policy result.
- Dedupe result, queue message ID và processing status.
- Worker latency, retry count và DLQ state.
- Response code và provider delivery reference.

### 17.1. Cảnh báo bất thường

Theo dõi:

- Tỷ lệ signature failure tăng đột biến.
- Request timestamp quá cũ hoặc clock drift bất thường.
- Nhiều event ID duplicate hoặc replay pattern.
- Event type lạ hoặc schema version không được hỗ trợ.
- Integration gửi volume khác baseline hoặc ngoài thời gian thường lệ.
- Payload size/field count tăng bất thường.
- Queue backlog, worker failure hoặc DLQ tăng.
- Request từ source network không thuộc provider baseline.
- Key ID không nhận biết hoặc rotation thất bại.
- Event được xác thực nhưng yêu cầu truy cập URL/destination ngoài policy.

Một chữ ký sai không nhất thiết là tấn công; có thể do provider rotate key, proxy sửa body hoặc cấu hình sai. Kết hợp provider status, key history, edge log và deployment change để triage.

### 17.2. Bảo vệ log và payload archive

Payload webhook có thể chứa email, địa chỉ, order metadata, payment reference hoặc dữ liệu cá nhân. Chỉ lưu trường cần cho vận hành và audit. Nếu phải lưu raw payload để điều tra, dùng storage mã hóa, retention ngắn, access control và quy trình redaction. Không đưa payload đầy đủ vào log mặc định.

## 18. Ứng phó sự cố webhook

Khi nghi ngờ signing secret bị lộ, request giả mạo hoặc event xử lý sai:

1. Xác định integration, provider, endpoint, key version và khoảng thời gian liên quan.
2. Tạm dừng integration hoặc thu hồi key theo mức độ ảnh hưởng và quy trình incident.
3. Phát key mới qua kênh quản lý secret được phê duyệt và đồng bộ với provider.
4. Xem xét event đã nhận trong cửa sổ nghi ngờ: signature result, event ID, tenant, event type và side effect.
5. Kiểm tra duplicate/replay, queue, worker, DLQ và event đã redrive.
6. Thu hồi credential downstream nếu payload hoặc worker có thể làm lộ chúng.
7. Kiểm tra URL fetch, file staging và egress log nếu event kích hoạt truy cập ra ngoài.
8. Bảo toàn audit và metadata cần thiết; tránh sao chép raw payload nhạy cảm không cần thiết.
9. Khôi phục integration bằng key/policy mới và test delivery vô hại.
10. Cập nhật inventory, detection, owner và post-incident review.

Nếu event giả mạo đã tạo side effect như thanh toán, cấp quyền hoặc thay đổi subscription, phối hợp business owner để xác định giao dịch cần đảo ngược hoặc đối soát. Không chỉ xóa event record nếu dữ liệu nghiệp vụ phía sau đã thay đổi.

## 19. Kiểm thử webhook receiver có kiểm soát

Kiểm thử cần có scope rõ ràng: endpoint, provider sandbox, signing key thử nghiệm, event types, tenant test, source network, rate và thời gian. Không gửi payload giả đến endpoint production hoặc tạo side effect thật nếu chưa có phê duyệt cụ thể.

Quy trình tham khảo:

1. **Xác nhận scope:** ghi endpoint, environment, provider account, integration, test tenant và owner.
2. **Kiểm tra transport:** xác minh HTTPS, certificate, listener, WAF/gateway và exposure IPv4/IPv6.
3. **Kiểm tra chữ ký hợp lệ:** dùng test secret/provider sandbox và payload fixture để xác minh request được nhận.
4. **Kiểm tra chữ ký sai:** dùng fixture không hợp lệ để xác minh request bị từ chối mà không tạo side effect.
5. **Kiểm tra raw-body behavior:** xác minh middleware không biến đổi body trước signature verification.
6. **Kiểm tra timestamp/replay:** dùng event test có timestamp ngoài cửa sổ và gửi duplicate theo kịch bản được duyệt.
7. **Kiểm tra key rotation:** xác minh key mới, key cũ trong giai đoạn overlap và revoke theo policy.
8. **Kiểm tra schema/event authorization:** gửi event type/version không hỗ trợ và xác minh không kích hoạt nghiệp vụ ngoài phạm vi.
9. **Kiểm tra tenant isolation:** dùng integration test của hai tenant và xác minh mapping không thể bị payload ghi đè.
10. **Kiểm tra queue/idempotency:** gửi cùng event nhiều lần và đồng thời; xác minh side effect chỉ xảy ra theo semantics mong muốn.
11. **Kiểm tra resource limit:** dùng body và tốc độ trong giới hạn test plan để xác minh 413/429/timeout và queue protection.
12. **Kiểm tra payload URL:** dùng mock destination trong staging để xác minh receiver không fetch private/metadata hoặc redirect ngoài policy.
13. **Kiểm tra logging:** xác minh không ghi secret, signature, token hoặc raw payload nhạy cảm.
14. **Retest:** xác minh remediation, retry behavior và monitoring sau thay đổi.

Ưu tiên provider sandbox, test secret, dữ liệu giả và mock service. Không cần thử truy cập metadata endpoint thật, gửi lượng lớn request hoặc sử dụng secret production để chứng minh một lỗi. Nếu provider không có sandbox, tạo test integration tách biệt và phê duyệt rõ side effect.

## 20. Ghi nhận phát hiện và ưu tiên xử lý

Một finding webhook nên ghi endpoint, provider, integration, authentication scheme, key reference (không ghi key), event type, tenant mapping, processing path, bằng chứng và owner.

| Phát hiện | Tác động có thể có | Hướng khắc phục |
|---|---|---|
| Chỉ dùng HTTPS, không xác minh sender | Request giả mạo | Signature verification hoặc cơ chế sender auth phù hợp |
| Tính HMAC trên JSON đã parse/serialize lại | Sai lệch giữa nội dung xác minh và xử lý | Xác minh đúng raw bytes theo provider contract |
| So sánh chữ ký không constant-time | Rò rỉ thông tin qua timing trong một số điều kiện | Dùng thư viện constant-time compare |
| Không kiểm tra timestamp/event ID | Replay và duplicate side effect | Timestamp window, dedupe nguyên tử và idempotency |
| Dùng chung secret cho nhiều tenant | Một key compromise ảnh hưởng nhiều tenant | Key riêng và server-side integration mapping |
| Tin tenant ID từ payload | Ghi dữ liệu nhầm tenant | Ánh xạ tenant từ cấu hình đã xác minh |
| Trả 2xx trước khi lưu bền vững | Mất event khi process crash | Durable inbox/queue trước acknowledge |
| Xử lý đồng bộ quá lâu | Timeout và retry storm | Durable queue, timeout và worker |
| Tự fetch URL trong payload | SSRF và data exfiltration | Destination allowlist, DNS/redirect control và egress policy |
| Log raw payload/signature/secret | Lộ dữ liệu và credential | Redaction, metadata logging và retention |

Ưu tiên theo khả năng giả mạo sender, mức nhạy cảm của event, side effect, số tenant bị ảnh hưởng, quyền downstream và thời gian phát hiện. Một webhook có thể thay đổi thanh toán hoặc cấp quyền cần mức kiểm soát cao hơn event chỉ cập nhật telemetry.

## 21. Ví dụ: webhook thanh toán cho SaaS

Một nền tảng SaaS nhận event từ payment provider khi thanh toán thành công, thất bại hoặc subscription thay đổi. Receiver có một integration cho từng merchant account và xử lý event qua queue.

Luồng được thiết kế như sau:

1. Provider gửi HTTPS request đến endpoint đã đăng ký, kèm signature và timestamp theo contract.
2. Edge giới hạn body size, request rate và chỉ chuyển đến receiver route.
3. Receiver lấy raw body, xác minh HMAC bằng key version được cấu hình và kiểm tra timestamp.
4. Receiver xác định integration/merchant từ key mapping phía server; không lấy tenant từ body làm nguồn sự thật.
5. Schema validator kiểm tra event type, version và field cần thiết.
6. Inbox store ghi event ID với unique constraint và lưu payload tối thiểu cần xử lý.
7. Khi event đã được lưu bền vững, receiver trả 2xx theo provider contract.
8. Worker kiểm tra trạng thái payment qua API chính thức nếu cần đối soát, rồi cập nhật subscription theo idempotent rule.
9. Audit ghi integration, event ID, tenant reference, trạng thái chữ ký và kết quả nghiệp vụ mà không lưu secret.

Trong review, nhóm dùng provider sandbox để gửi cùng một event hai lần, gửi timestamp cũ và dùng chữ ký sai. Họ xác minh event giả bị từ chối, duplicate không tạo thanh toán hoặc thông báo lặp, event đúng tenant mới được xử lý và queue vẫn giữ event khi worker tạm thời lỗi. Nhóm cũng kiểm tra key rotation và bảo đảm URL trong payload không được tự động fetch.

## 22. Theo dõi thay đổi webhook receiver

Webhook surface thay đổi khi thêm provider, tenant integration, event type, secret, endpoint, schema hoặc worker. Nên theo dõi:

- Endpoint/route mới hoặc thay đổi exposure.
- Provider account, signing key, key ID hoặc authentication scheme thay đổi.
- Event type/schema version mới được bật.
- Integration được tạo, suspend, rotate hoặc revoke.
- Thay đổi timestamp tolerance, dedupe window hoặc idempotency logic.
- Thay đổi body limit, rate limit, timeout và queue configuration.
- Handler bắt đầu fetch URL hoặc tạo outbound connection mới.
- Thay đổi tenant mapping, database write path hoặc downstream permission.
- Thay đổi log fields, raw payload retention hoặc DLQ access.
- Provider retry policy hoặc delivery semantics thay đổi.

Đưa webhook contract, schema và policy vào version control. Review thay đổi ảnh hưởng authentication, event authorization, tenant mapping và side effect. Với integration mới, yêu cầu owner, test delivery và kế hoạch offboarding ngay từ đầu.

Chỉ số hữu ích:

- Tỷ lệ webhook có owner, provider, auth scheme và key rotation date.
- Tỷ lệ request có signature hợp lệ.
- Số signature failure, replay và duplicate event theo integration.
- Tỷ lệ event được lưu bền vững trước response 2xx.
- Queue lag, processing latency, retry count và DLQ volume.
- Số integration dùng chung key hoặc key quá hạn rotation.
- Số event type/schema chưa có owner hoặc contract.
- Số request bị chặn do body/rate/resource policy.
- Số payload-triggered outbound request và destination được phê duyệt.

## 23. Những hiểu lầm thường gặp

- **“HTTPS chứng minh request đến từ provider.”** HTTPS xác minh receiver và mã hóa đường truyền; cần sender authentication riêng.
- **“IP allowlist là đủ.”** IP có thể dùng chung hoặc thay đổi; chữ ký vẫn cần thiết.
- **“Chữ ký hợp lệ nghĩa payload an toàn.”** Sender có thể bị xâm nhập và payload vẫn cần schema/business validation.
- **“Parse JSON rồi serialize lại để xác minh HMAC cũng được.”** Byte sequence có thể thay đổi; dùng đúng representation được provider ký.
- **“Timestamp ngăn mọi replay.”** Duplicate trong time window vẫn có thể xảy ra; cần event ID và idempotency.
- **“Webhook luôn gửi event đúng một lần.”** Nhiều provider retry và có semantics at-least-once.
- **“Trả 2xx ngay khi nhận byte đầu tiên là đủ.”** Event có thể mất nếu chưa được lưu bền vững.
- **“Tenant ID trong payload xác định khách hàng.”** Tenant phải được ánh xạ từ integration/key đã xác minh.
- **“Payload đã ký có thể tin mọi URL.”** Sender có thể bị chiếm; URL vẫn cần SSRF controls.
- **“Một secret dùng chung giúp vận hành đơn giản.”** Nó làm tăng blast radius và khó thu hồi theo tenant/provider.
- **“Log toàn bộ body giúp debug tốt hơn.”** Raw payload có thể chứa dữ liệu cá nhân và secret.
- **“Queue tự giải quyết duplicate.”** Queue không thay thế atomic dedupe và idempotent business handler.

## 24. Checklist webhook receiver review

- [ ] Đã inventory mọi provider, endpoint, integration, event type và owner chưa?
- [ ] Endpoint có HTTPS, TLS policy và exposure phù hợp không?
- [ ] Sender được xác minh bằng signature, mTLS hoặc cơ chế được phê duyệt chưa?
- [ ] HMAC/signature được xác minh trên đúng raw bytes/canonical input theo provider contract chưa?
- [ ] So sánh MAC/signature dùng thư viện constant-time phù hợp chưa?
- [ ] Timestamp, clock drift, replay window và event ID deduplication đã được xử lý chưa?
- [ ] Secret/key được lưu an toàn, tách theo integration và có rotation/revoke không?
- [ ] Event type, schema version, content type và payload limits có allowlist không?
- [ ] Tenant được ánh xạ từ cấu hình server-side đã xác minh chưa?
- [ ] Business authorization và object ownership được kiểm tra trước side effect chưa?
- [ ] Duplicate delivery và concurrent request có được xử lý atomic/idempotent không?
- [ ] Event được lưu bền vững trước khi acknowledge theo provider contract chưa?
- [ ] Queue, retry, backoff, DLQ và redrive có giới hạn/owner không?
- [ ] URL/file reference trong payload có SSRF-safe handling và egress policy không?
- [ ] Rate limit, body/header size, timeout, concurrency và quota có phù hợp không?
- [ ] Response và log có tránh lộ secret, signature, raw payload và stack trace không?
- [ ] Audit bao gồm key rotation, integration lifecycle và event processing không?
- [ ] Kiểm thử dùng sandbox, test key, tenant thử nghiệm và dữ liệu giả chưa?
- [ ] Sau remediation đã retest signature, replay, dedupe, tenant isolation và queue behavior chưa?

## Kết luận

Webhook receiver là điểm vào cho dữ liệu và sự kiện từ hệ thống bên ngoài. Khi xác minh sender bằng chữ ký đúng representation, chống replay và duplicate, quản lý key theo từng integration, kiểm tra event/schema/tenant, lưu event bền vững trước acknowledge, xử lý nghiệp vụ idempotent và giới hạn mọi outbound action từ payload, đội ngũ có thể giảm nguy cơ giả mạo request, xử lý lặp, truy cập sai tenant, SSRF và rò rỉ dữ liệu qua luồng tích hợp.
