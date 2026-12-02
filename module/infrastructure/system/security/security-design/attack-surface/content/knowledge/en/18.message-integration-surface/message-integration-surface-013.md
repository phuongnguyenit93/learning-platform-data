# Message header

Trong các hệ thống tích hợp, một message thường có payload chứa dữ liệu nghiệp vụ và header chứa metadata mô tả cách message cần được xử lý. Header có thể chỉ ra content type, schema version, message ID, correlation ID, tenant, nguồn phát, thời hạn, routing key, priority, trace context hoặc thông tin xác thực. Các thành phần trung gian như API gateway, reverse proxy, message broker, service mesh và consumer có thể đọc, thêm, xóa hoặc biến đổi những trường này.

**Message header** là tập hợp metadata đi kèm message hoặc request, được dùng để định dạng, định tuyến, xác thực, theo dõi, phân loại và điều khiển quá trình xử lý. Tùy giao thức, header có thể là HTTP header, webhook header, email header, AMQP properties/headers, Kafka record headers hoặc metadata của một event envelope.

Header nằm trên ranh giới tin cậy vì nhiều thành phần dùng nó để quyết định hành động trước khi xử lý payload. Nếu consumer tin một tenant-id, role, source, routing-key hoặc content-type do sender tự khai báo, attacker có thể giả mạo danh tính, chuyển message sang queue khác, kích hoạt parser không phù hợp hoặc làm sai lệch audit. Nếu proxy và ứng dụng diễn giải header khác nhau, một request có thể được xử lý theo hai cách khác nhau.

Thiết kế an toàn cần xác định header nào được tin, header nào chỉ là gợi ý, header nào do hệ thống tạo, header nào được phép truyền qua từng hop và header nào phải bị loại bỏ. Header không thay thế xác thực payload, authorization, schema validation hoặc kiểm soát mạng.

## 1. Vai trò của message header

Header thường mang thông tin điều khiển và ngữ cảnh để các thành phần phối hợp mà không phải phân tích toàn bộ payload.

Các nhóm header phổ biến:

- **Identity và security:** Authorization, token audience, source identity, signature, key ID hoặc security context.
- **Routing:** destination, topic, queue, routing key, partition key hoặc tenant route.
- **Content:** Content-Type, Content-Encoding, schema ID, version hoặc serialization format.
- **Message lifecycle:** message ID, timestamp, expiration, delivery mode, priority, retry count hoặc idempotency key.
- **Observability:** traceparent, tracestate, correlation ID, request ID và baggage.
- **Application metadata:** locale, feature version, producer name hoặc event type.

Không phải mọi trường đều có cùng mức tin cậy. Một header do client gửi thường là dữ liệu đầu vào không tin cậy. Một header do gateway thêm sau khi xác thực có thể đáng tin hơn, nhưng chỉ khi consumer xác minh được gateway là nguồn tạo và đường truyền không cho client giả mạo trường đó.

### 1.1. Header khác payload

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| Header | Metadata điều khiển hoặc mô tả message | Content-Type, message ID, trace ID |
| Payload | Dữ liệu nghiệp vụ được truyền | Order, invoice, payment event |
| Envelope | Cấu trúc bao message, có thể chứa header và payload | Event schema, CloudEvents-style envelope |
| Transport metadata | Thông tin do giao thức hoặc broker quản lý | Delivery tag, partition, offset |

Một số hệ thống đặt metadata trong JSON envelope thay vì transport header. Về bảo mật, vẫn cần phân loại trường nào do sender kiểm soát và trường nào được hệ thống xác minh.

### 1.2. Header không phải bằng chứng danh tính

Trường X-User, X-Role, tenant-id hoặc producer-name không tự chứng minh người gửi là user, role, tenant hay producer đó. Đây chỉ là chuỗi do một bên gửi cung cấp trừ khi được ràng buộc với cơ chế xác thực đáng tin cậy.

Danh tính phải được xác minh bằng credential, chữ ký, mutual TLS, workload identity hoặc cơ chế tương đương. Sau đó, server có thể tạo security context nội bộ và truyền qua các hop được kiểm soát.

## 2. Header trong các giao thức tích hợp

Header có semantics khác nhau giữa giao thức. Không nên áp dụng cùng một giả định về tên trường, thứ tự, cách lặp hoặc cách mã hóa cho tất cả.

### 2.1. HTTP API và webhook

HTTP header truyền metadata của request và response. Ví dụ:

- Authorization: credential xác thực.
- Content-Type: kiểu nội dung request/response.
- Content-Encoding: cách mã hóa hoặc nén body.
- Host hoặc authority: đích của request.
- Origin: nguồn trang web trong một số luồng browser.
- Forwarded và X-Forwarded-* : thông tin proxy chuyển tiếp.
- Idempotency-Key: khóa chống xử lý trùng theo quy ước ứng dụng.
- Signature và timestamp: metadata dùng trong xác minh webhook.
- Traceparent và tracestate: context theo dõi distributed trace.

Header HTTP có quy tắc chuẩn hóa và giới hạn theo HTTP version, proxy và server. Một số header có thể được gộp, bỏ hoặc chuẩn hóa qua proxy. Cần xác minh hành vi của toàn bộ chuỗi trước khi dùng header cho quyết định bảo mật.

### 2.2. Message broker

Message broker có thể cung cấp message properties, application headers, attributes hoặc record headers. Ví dụ:

- AMQP có properties như message_id, correlation_id, content_type, expiration, reply_to và application headers.
- Kafka record có key, value, headers, timestamp, topic, partition và offset.
- Một số cloud queue cung cấp message attributes, system attributes, group ID và deduplication ID.

Các trường do producer tự đặt vẫn là input không tin cậy. Broker có thể xác thực producer ở cấp kết nối, nhưng điều đó không tự bảo đảm nội dung header hoặc tenant claim của producer là đúng.

### 2.3. Email

Email header có From, To, Cc, Subject, Reply-To, Message-ID, Received, Authentication-Results và các trường MIME. Các trường hiển thị như From có thể bị giả mạo nếu không được xác minh qua cơ chế mail authentication và policy của domain.

Khi tạo email từ input người dùng, phải chống header injection. Không nối chuỗi người dùng vào To, Cc, Subject hoặc header tùy ý. Dùng thư viện email có API riêng cho address, subject và body.

### 2.4. Event envelope

Event envelope thường có event ID, source, type, subject, time, schema version, tenant và correlation metadata. Những trường này hỗ trợ routing và consumer compatibility, nhưng phải được xác minh theo nguồn phát và schema contract.

Một event có source là billing-service chưa chắc đến từ billing-service. Cần xác minh identity của producer qua broker ACL, mTLS, signature hoặc workload identity.

## 3. Trust boundary và nguồn gốc header

Để đánh giá header, cần biết ai có thể tạo, sửa, xóa và quan sát nó trong từng hop.

### 3.1. Chuỗi truyền header

~~~mermaid
flowchart LR
  client["External client"] --> gateway["API gateway / edge proxy"]
  gateway --> service["Application service"]
  service --> broker["Message broker"]
  broker --> consumer["Consumer"]
  consumer --> downstream["Downstream service"]
  gateway -. "normalize / add trusted context" .-> service
  broker -. "transport metadata" .-> consumer
~~~

Ở mỗi hop, cần xác định:

- Header nào đến từ client?
- Header nào được gateway hoặc broker tạo?
- Header nào được xác minh và chuyển thành security context?
- Header nào bị xóa hoặc ghi đè?
- Header nào được forward nguyên trạng?
- Thành phần nào được phép sửa routing hoặc tenant?
- Consumer có thể xác định nguồn thực của message không?

### 3.2. Phân loại độ tin cậy

Có thể phân loại header thành:

- **Untrusted input:** do client hoặc producer tự gửi.
- **Verified transport metadata:** do broker hoặc giao thức cấp và có thể xác minh.
- **Trusted internal context:** do một thành phần nội bộ đã xác thực tạo, truyền trên kênh được bảo vệ.
- **Derived metadata:** do consumer tính từ dữ liệu đã xác minh.

Không nên nâng một header từ untrusted thành trusted chỉ bằng cách đổi tên. Cần xác thực nguồn, xóa giá trị giả mạo và tạo trường mới ở ranh giới tin cậy.

### 3.3. Strip và overwrite header

Gateway nên loại bỏ header nội bộ nhạy cảm do client gửi trước khi tạo lại chúng. Ví dụ, nếu hệ thống dùng X-Authenticated-User, gateway phải xóa giá trị cùng tên từ request ngoài, xác thực user và tự tạo header mới trên kênh nội bộ được bảo vệ.

Nếu chỉ forward header client gửi, attacker có thể tự khai báo danh tính. Nếu gateway và service không thống nhất tên trường, một lớp có thể tin header mà lớp khác xem là input.

### 3.4. Không tin mạng nội bộ một cách mặc định

Header đến từ private network vẫn có thể do workload bị xâm phạm, proxy sai cấu hình hoặc tenant khác gửi. Trust cần gắn với identity và policy, không chỉ với địa chỉ IP hoặc việc request đến từ trong cluster.

## 4. Duplicate header và diễn giải không nhất quán

Một số giao thức cho phép header lặp; một số thư viện gộp các giá trị; một số proxy chọn giá trị đầu hoặc cuối. Nếu các thành phần xử lý khác nhau, cùng một message có thể mang ý nghĩa khác nhau tại gateway và backend.

### 4.1. Duplicate header

Ví dụ, request có hai giá trị Content-Length hoặc hai Authorization header. Một proxy có thể dùng giá trị đầu, backend dùng giá trị cuối hoặc thư viện có thể nối chúng lại. Sự không nhất quán này có thể dẫn đến request smuggling, bypass authentication hoặc sai lệch routing tùy giao thức và triển khai.

Biện pháp:

- Xác định header nào được phép lặp.
- Từ chối duplicate đối với header nhạy cảm nếu semantics không rõ.
- Dùng parser và proxy được duy trì, tuân thủ protocol.
- Chuẩn hóa ở edge theo một quy tắc thống nhất.
- Không để proxy và backend tự chọn first/last value khác nhau.
- Kiểm thử end-to-end trên đúng phiên bản proxy, gateway và application server.

### 4.2. Header name case và whitespace

HTTP header name không phân biệt hoa thường theo chuẩn, nhưng code ứng dụng hoặc middleware có thể xử lý sai. Whitespace bất thường, dấu phân cách hoặc ký tự không hợp lệ cũng có thể tạo khác biệt parser.

Không tự viết parser header bằng regex hoặc split chuỗi đơn giản. Dùng thư viện giao thức đã được kiểm chứng và từ chối input không hợp lệ.

### 4.3. Header folding và line break

Các dạng line folding cũ hoặc CR/LF trong giá trị header có thể bị diễn giải khác nhau giữa parser. Header injection xảy ra khi input chứa ký tự xuống dòng làm tạo thêm header hoặc thay đổi ranh giới message.

Biện pháp:

- Từ chối CR, LF và control character không được phép trong giá trị header.
- Dùng API thư viện để set header.
- Không ghép raw input vào HTTP, email hoặc protocol frame.
- Chuẩn hóa encoding trước khi validate.
- Kiểm tra lại sau decode hoặc canonicalization nếu nhiều lớp cùng biến đổi.

## 5. Header injection

Header injection xảy ra khi dữ liệu không tin cậy được đưa vào giá trị header mà không được validate và encode đúng. Tác động phụ thuộc giao thức.

### 5.1. HTTP response splitting

Nếu ứng dụng chèn input người dùng vào response header và cho phép CR/LF, attacker có thể làm xuất hiện header hoặc response giả trong một số triển khai lỗi.

Không xây response header bằng nối chuỗi. Dùng framework API; chỉ cho phép ký tự hợp lệ theo header cụ thể; từ chối CR/LF và control character.

### 5.2. Email header injection

Nếu user input được đưa vào Subject, To, Cc hoặc Reply-To mà không kiểm tra, ký tự newline có thể thêm header hoặc recipient mới. Điều này có thể dẫn tới gửi thư ngoài dự kiến, giả mạo metadata hoặc lạm dụng hệ thống mail.

Dùng thư viện email; parse và validate mailbox; không cho input tự đặt header name; giới hạn recipient theo policy.

### 5.3. Broker metadata injection

Header broker thường được lưu như key-value bytes hoặc typed attributes. Nếu ứng dụng dùng header để tạo SQL, log format, routing expression hoặc command, giá trị độc hại có thể gây injection ở hệ thống downstream.

Validate theo schema và mục đích sử dụng; không xem broker header là an toàn chỉ vì broker đã chấp nhận message.

## 6. Header xác thực và chữ ký message

Một số tích hợp dùng header để truyền token hoặc chữ ký. Đây là các trường nhạy cảm vì có thể cấp quyền truy cập hoặc xác nhận nguồn gốc message.

### 6.1. Authorization header

Token trong Authorization header là credential. Cần:

- Chỉ truyền qua TLS.
- Không ghi token vào log, tracing, error hoặc analytics.
- Kiểm tra issuer, audience, signature, expiry và claims cần thiết.
- Giới hạn scope và thời hạn.
- Không forward token sang downstream nếu downstream không cần.
- Tránh dùng cùng một token cho nhiều service không liên quan.

Nếu gateway xác thực token rồi truyền identity nội bộ, cần dùng kênh service-to-service có xác thực và tạo context mới. Không đơn thuần copy token hoặc claim do client gửi.

### 6.2. Webhook signature

Webhook provider có thể ký request bằng HMAC hoặc chữ ký bất đối xứng. Consumer cần xác minh chữ ký trên đúng nội dung được ký và theo canonicalization contract của provider.

Quy trình thường gồm:

1. Đọc raw request body trước khi parser hoặc middleware biến đổi.
2. Lấy timestamp/signature header theo đúng định dạng.
3. Tạo signing input đúng chuẩn provider.
4. Tính hoặc xác minh chữ ký bằng secret/key được quản lý an toàn.
5. So sánh chữ ký theo constant-time comparison khi dùng HMAC.
6. Kiểm tra timestamp nằm trong cửa sổ cho phép.
7. Kiểm tra event ID hoặc nonce để chống replay.
8. Chỉ sau đó mới parse và xử lý payload.

Không tự thiết kế canonicalization nếu provider đã định nghĩa. Nếu ký raw body, không parse rồi serialize lại trước khi xác minh vì whitespace, thứ tự field hoặc encoding có thể thay đổi.

### 6.3. Chữ ký phải bao phủ trường nào?

Nếu routing hoặc tenant được truyền trong header nhưng không nằm trong signing input, attacker có thể thay đổi metadata trong khi payload vẫn có chữ ký hợp lệ. Signing contract cần bao phủ mọi trường có ảnh hưởng tới quyết định bảo mật, hoặc consumer phải lấy các trường đó từ nguồn đã xác minh độc lập.

Ghi rõ:

- Phiên bản thuật toán.
- Key ID và cách chọn key.
- Các header được ký.
- Thứ tự và cách canonicalize.
- Timestamp và nonce/event ID.
- Quy trình key rotation.
- Hành vi khi thiếu hoặc sai chữ ký.

### 6.4. Replay protection

Chữ ký hợp lệ không ngăn message được gửi lại. Dùng timestamp window, nonce hoặc event ID duy nhất và kho lưu dấu đã xử lý. Cơ chế deduplication phải phù hợp thời hạn retry và delivery semantics của broker.

## 7. Routing header và tenant context

Header có thể điều khiển message đi tới queue, topic, partition, consumer hoặc tenant. Đây là vùng rủi ro cao vì sai routing có thể dẫn tới truy cập chéo hoặc gửi dữ liệu nhầm nơi.

### 7.1. Routing key và destination

Không cho client tự chọn queue/topic nội bộ hoặc routing key tùy ý nếu điều đó có thể vượt qua policy. Dùng mapping ở server từ loại sự kiện và identity đã xác minh sang destination được phép.

Ví dụ, request tạo invoice.created không nên được phép tự đặt routing-key là admin.events. Producer phải được broker ACL giới hạn và service phải xác định routing theo business rule đã kiểm tra.

### 7.2. Tenant ID

Tenant ID trong header có thể hữu ích cho partitioning hoặc filtering, nhưng không tự chứng minh quyền truy cập. Server cần:

- Lấy tenant từ identity đã xác thực hoặc record ownership.
- Kiểm tra producer được phép phát event cho tenant đó.
- Ràng buộc tenant vào signed content hoặc trusted internal context.
- Kiểm tra lại tenant tại consumer trước khi truy cập dữ liệu.
- Không dùng tenant header làm điều kiện authorization duy nhất.

### 7.3. Partition key

Partition key có thể ảnh hưởng thứ tự, locality và phân phối tải. Nếu client kiểm soát tự do, họ có thể làm lệch tải vào một partition, phá cân bằng hoặc tạo hot partition.

Chọn partition key ở server từ ID đã xác minh; giới hạn kích thước và cardinality; theo dõi phân phối và có quota theo producer.

### 7.4. Reply-to và callback destination

Header Reply-To hoặc callback URL có thể khiến consumer gửi dữ liệu tới đích do sender chọn. Đây có thể là SSRF hoặc data exfiltration path.

Không gửi dữ liệu nhạy cảm tới destination tùy ý. Dùng registry destination đã đăng ký, allowlist host và scheme, xác minh ownership, giới hạn redirect, kiểm tra IP đích và áp dụng egress policy.

## 8. Content-Type, encoding và schema header

Header nội dung ảnh hưởng tới parser và cách payload được diễn giải.

### 8.1. Content-Type

Không tin Content-Type do client khai báo một cách tuyệt đối. Kiểm tra format thực tế, schema và giới hạn payload. Tránh chọn parser nguy hiểm chỉ dựa trên một header có thể giả mạo.

Nếu endpoint chỉ chấp nhận JSON, allowlist application/json và từ chối kiểu không hỗ trợ. Với file hoặc binary, kiểm tra magic bytes, cấu trúc và giới hạn giải nén phù hợp.

### 8.2. Content-Encoding

Nén có thể làm giảm băng thông nhưng tạo rủi ro decompression bomb hoặc resource exhaustion. Giới hạn kích thước sau giải nén, tỷ lệ nén, thời gian CPU và số lớp encoding. Chỉ chấp nhận encoding đã hỗ trợ.

### 8.3. Schema ID và version

Schema ID hoặc version trong header giúp consumer chọn schema để parse. Nếu consumer tin schema ID tùy ý, attacker có thể làm parser dùng schema sai, gọi code path cũ hoặc truy cập registry schema ngoài phạm vi.

Biện pháp:

- Allowlist schema registry và subject.
- Ràng buộc schema ID với topic/event type.
- Kiểm tra compatibility và version policy.
- Không tải schema từ URL tùy ý trong header.
- Xác minh payload theo schema sau khi xác minh nguồn.
- Có policy khi schema không biết hoặc đã bị thu hồi.

### 8.4. Content-Type confusion

Nếu gateway tin một Content-Type nhưng backend dùng format sniffing khác, cùng payload có thể được xử lý theo cách không nhất quán. Cần quy định parser rõ, tránh content sniffing ngoài ý muốn và giữ cùng semantics giữa các hop.

## 9. Timestamp, expiry, priority và retry metadata

Header điều khiển thời gian sống và lịch xử lý có thể bị lợi dụng để gây replay, trì hoãn hoặc quá tải.

### 9.1. Timestamp và clock skew

Timestamp do producer gửi không tự chứng minh thời điểm thực. Nếu dùng để xác minh chữ ký hoặc chống replay, cần xác định clock source, timezone, format và cửa sổ clock skew.

Không dùng timestamp do client kiểm soát để quyết định quyền hoặc bỏ qua kiểm tra expiry. Với message broker, phân biệt event time do producer khai báo với broker append time hoặc receive time.

### 9.2. Expiration và TTL

TTL/expiration có thể khiến message bị bỏ qua hoặc hết hạn. Không cho sender tùy ý đặt TTL rất dài cho dữ liệu nhạy cảm hoặc TTL cực ngắn gây bỏ qua quy trình. Áp dụng giới hạn theo loại message và business rule.

### 9.3. Priority

Priority có thể ảnh hưởng thứ tự xử lý và tài nguyên. Nếu mọi producer đều có thể gửi priority cao, queue có thể có starvation. Chỉ cấp quyền priority đặc biệt cho producer hoặc event type được phê duyệt.

### 9.4. Retry count và dead-letter

Không tin retry count do sender tự khai báo nếu broker đã có delivery count đáng tin. Dùng broker metadata hoặc trạng thái server-side. Giới hạn số lần retry, backoff và dead-letter policy; tránh loop message vô hạn.

## 10. Trace context và correlation metadata

Trace ID và correlation ID hỗ trợ theo dõi message qua nhiều service. Chúng cũng có thể làm lộ thông tin hoặc bị lợi dụng để gây nhiễu observability.

### 10.1. Traceparent và tracestate

Distributed tracing có thể dùng W3C Trace Context như traceparent và tracestate. Các trường này là metadata truyền context, không phải credential hoặc bằng chứng authorization.

Không dùng trace ID để cấp quyền hoặc xác định tenant. Kiểm tra định dạng, độ dài và số lượng trường; tránh tin dữ liệu baggage từ client để tạo quyết định bảo mật.

### 10.2. Baggage và PII

Baggage có thể được forward qua nhiều service và exporter. Không đưa email, access token, customer data, session ID hoặc dữ liệu nhạy cảm vào baggage. Giới hạn kích thước, key được phép và số hop.

### 10.3. Correlation ID

Correlation ID giúp liên kết request và event nhưng có thể do client gửi. Nếu dùng để tìm log, không dùng nó làm khóa truy cập. Có thể tạo ID nội bộ mới và giữ external correlation ID như metadata không tin cậy.

## 11. Header trong message broker

Broker có thể cung cấp xác thực kết nối, ACL theo topic/queue và transport metadata. Tuy nhiên, quyền producer gửi message không đồng nghĩa mọi application header bên trong đều đáng tin.

### 11.1. Producer identity và broker ACL

- Xác thực producer bằng identity riêng.
- Giới hạn quyền publish theo topic/queue.
- Tách quyền publish và consume.
- Không dùng credential chung cho nhiều service.
- Kiểm tra producer identity trong broker audit log.
- Không cho client bên ngoài publish trực tiếp vào internal topic nếu không cần.

### 11.2. Header size và số lượng

Giới hạn tổng header bytes, số trường, độ dài key/value và encoding. Header quá lớn có thể tăng memory, network và log cost; header lặp có thể gây parser ambiguity.

### 11.3. Header filtering

Broker hoặc gateway có thể cho phép một số header và loại bỏ header khác. Dùng allowlist cho metadata được forward giữa trust domain. Không forward toàn bộ header không cần thiết tới consumer hoặc downstream service.

### 11.4. Consumer validation

Consumer cần xác minh:

- Producer hoặc source identity.
- Event type và schema.
- Tenant và resource scope.
- Message ID và replay status.
- Timestamp và expiry.
- Content type và encoding.
- Header size và giá trị hợp lệ.
- Quyền xử lý action được yêu cầu.

Broker ACL không thay thế consumer authorization. Một producer hợp lệ vẫn có thể gửi payload hoặc header sai mục đích nếu application không kiểm tra.

## 12. HTTP proxy và header forwarding

Reverse proxy và load balancer thường thêm hoặc sửa header để chuyển tiếp thông tin client. Nếu backend tin header từ nguồn không được kiểm soát, attacker có thể giả mạo IP, scheme, host hoặc identity.

### 12.1. X-Forwarded-For và Forwarded

Các header này có thể mang địa chỉ client qua nhiều proxy. Không lấy giá trị đầu tiên hoặc cuối cùng một cách tùy tiện. Cần cấu hình danh sách proxy tin cậy và chỉ xử lý hop được proxy đó ghi nhận.

Không dùng X-Forwarded-For do client tự gửi làm bằng chứng danh tính hoặc làm cơ sở duy nhất cho authorization. Dùng network policy, identity và proxy chain đã cấu hình.

### 12.2. X-Forwarded-Host và X-Forwarded-Proto

Các trường này có thể ảnh hưởng URL được tạo, redirect, callback và cookie security. Nếu không kiểm tra host/proto, attacker có thể gây password reset link poisoning, redirect sai hoặc tạo callback tới domain không mong muốn.

Dùng canonical public host từ cấu hình hoặc allowlist; chỉ tin proxy được xác định; không tạo link bảo mật từ host header tùy ý.

### 12.3. Header nội bộ

Các header như X-Authenticated-User, X-Internal-Role hoặc X-Original-Tenant cần được xóa từ request ngoài và tạo lại bởi gateway sau khi xác thực. Backend chỉ được tin chúng khi kết nối tới gateway đã được xác thực và không có đường bypass.

### 12.4. Hop-by-hop header

HTTP có các header hop-by-hop chỉ áp dụng cho một kết nối và không nên forward nguyên trạng qua proxy. Proxy cần xử lý Connection và các trường liên quan theo protocol. Cấu hình sai có thể gây rò rỉ, sai semantics hoặc lỗi parser.

## 13. Header leakage và privacy

Header thường được ghi trong access log, broker log, tracing, error report và analytics. Một số header chứa credential hoặc metadata nhạy cảm.

Không ghi nguyên văn:

- Authorization, Cookie và Set-Cookie.
- Webhook signature hoặc secret-derived token.
- Signed URL và query token.
- API key và session credential.
- PII trong baggage hoặc custom metadata.
- Internal hostname, tenant ID hoặc routing metadata nếu không cần.

Dùng redaction theo allowlist log field. Đặt retention và access control cho broker metadata và trace. Header bị loại khỏi log vẫn cần có audit metadata đủ để điều tra, chẳng hạn key ID, verification result và message ID.

## 14. Header limits và resource exhaustion

Header là input có kích thước và số lượng do sender tác động. Nếu không có giới hạn, message có thể gây memory exhaustion, parser slowdown hoặc log flooding.

### 14.1. Giới hạn cần đặt

- Tổng header bytes trên mỗi message/request.
- Số lượng header fields.
- Độ dài tên và giá trị.
- Số lượng giá trị lặp.
- Kích thước trace baggage.
- Kích thước custom attributes.
- Số lần retry và độ sâu dead-letter chain.
- Thời gian parse và xử lý.

Giới hạn phải nhất quán giữa gateway, broker và consumer. Nếu gateway cho phép header lớn hơn backend, có thể xuất hiện lỗi hoặc khác biệt xử lý.

### 14.2. Backpressure và rate limit

Giới hạn message theo producer identity, tenant và event type. Áp dụng quota, queue depth alert, consumer concurrency và backpressure. Không để header priority hoặc routing key do sender tự đặt vượt qua quota.

## 15. Header inventory

Inventory giúp biết hệ thống dùng header nào, ai tạo, ai tin và chúng ảnh hưởng tới quyết định gì.

### 15.1. Trường thông tin nên có

| Trường | Mục đích |
|---|---|
| Header name | Tên trường |
| Protocol | HTTP, webhook, AMQP, Kafka, email hoặc event envelope |
| Producer | Thành phần có thể tạo |
| Consumer | Thành phần đọc hoặc sử dụng |
| Trust level | Untrusted, verified transport, trusted internal hoặc derived |
| Purpose | Authentication, routing, content, lifecycle, tracing |
| Validation | Schema, allowlist, signature hoặc canonicalization |
| Mutability | Có được proxy/broker thay đổi không |
| Propagation | Các hop được phép forward |
| Sensitive data | Credential, PII hoặc internal metadata |
| Logging policy | Redaction và retention |
| Size limit | Độ dài và số lượng tối đa |
| Failure behavior | Reject, ignore, default hoặc quarantine |
| Owner | Nhóm chịu trách nhiệm |
| Last reviewed | Ngày rà soát |

### 15.2. Ví dụ header contract

~~~yaml
message_type: invoice.created
headers:
  message-id:
    source: producer
    trust: untrusted_until_deduplicated
    required: true
    max_length: 128
  content-type:
    source: producer
    allowed:
      - application/json
  schema-version:
    source: producer
    allowed:
      - "3"
  tenant-id:
    source: verified_identity_context
    trust: trusted_internal
    mutable_by_client: false
  traceparent:
    source: external_or_internal
    trust: observability_only
    max_length: 256
  signature:
    source: webhook_provider
    validation: hmac_over_raw_body_and_timestamp
    required: true
~~~

Đây là ví dụ contract khái niệm. Tên trường và cú pháp thực tế cần phù hợp giao thức, provider và thư viện đang sử dụng.

### 15.3. Header allowlist

Định nghĩa header được chấp nhận theo từng endpoint hoặc message type. Trường không được hỗ trợ nên bị từ chối hoặc bỏ qua theo policy rõ ràng; không cho custom header tự động trở thành cấu hình hoặc quyền điều khiển.

## 16. Quy trình thiết kế header an toàn

### Bước 1: Xác định giao thức và contract

Ghi rõ HTTP, webhook, broker hay email; header bắt buộc, tùy chọn, kiểu dữ liệu, độ dài và semantics.

### Bước 2: Xác định nguồn tạo và trust boundary

Với mỗi header, xác định producer, proxy, broker, consumer và thành phần có thể thay đổi giá trị.

### Bước 3: Phân loại theo mục đích

Phân biệt identity, routing, content, lifecycle, tracing và application metadata. Không dùng một trường cho nhiều mục đích bảo mật không liên quan.

### Bước 4: Xác thực và canonicalize

Dùng parser chuẩn, từ chối duplicate/invalid value theo contract, kiểm tra signature trên đúng byte sequence và chuẩn hóa một lần ở trust boundary.

### Bước 5: Áp dụng authorization

Lấy principal và tenant từ danh tính đã xác minh. Kiểm tra consumer có quyền xử lý message và destination có được phép không.

### Bước 6: Giới hạn và redaction

Đặt size/count limits, loại header không cần forward và redaction các credential hoặc PII khỏi log.

### Bước 7: Kiểm thử end-to-end

Kiểm thử qua đúng proxy, gateway, broker, middleware và consumer. Không chỉ test parser ở một service đơn lẻ.

### Bước 8: Audit và thay đổi contract

Version hóa schema/header contract; theo dõi producer và consumer; có migration plan và rollback khi thay đổi.

## 17. Kiểm thử bảo mật message header

Chỉ kiểm thử endpoint, broker, producer và consumer thuộc phạm vi được phê duyệt. Dùng message fixture và tenant thử nghiệm; tránh gửi payload độc hại vào hệ thống production không có kế hoạch.

### 17.1. Ma trận kiểm thử

| Hạng mục | Tình huống | Kết quả mong đợi |
|---|---|---|
| Identity spoofing | Client tự đặt X-Authenticated-User hoặc role | Gateway xóa/ghi đè; backend không tin giá trị client |
| Tenant spoofing | Producer đặt tenant ID khác | Consumer xác minh và từ chối |
| Duplicate headers | Authorization hoặc Content-Length lặp | Bị từ chối hoặc xử lý nhất quán theo contract |
| Case variation | Header name đổi hoa/thường | Semantics không thay đổi |
| CR/LF injection | Giá trị chứa newline/control chars | Request/message bị từ chối |
| Header size | Header vượt giới hạn | Bị từ chối trước khi tiêu thụ tài nguyên lớn |
| Content-Type | Header khai báo khác payload | Validation thất bại |
| Content-Encoding | Compression bomb hoặc encoding không hỗ trợ | Bị giới hạn/từ chối |
| Schema ID | Schema ngoài allowlist | Consumer từ chối hoặc quarantine |
| Signature | HMAC/chữ ký sai | Không xử lý payload |
| Replay | Gửi lại event đã xử lý | Deduplication ngăn side effect trùng |
| Timestamp | Timestamp ngoài cửa sổ | Bị từ chối theo policy |
| Routing | Producer cố gửi tới topic/queue không được cấp | Broker ACL hoặc application policy chặn |
| Reply-To | Destination không được phép | Không gửi callback tới đích đó |
| Proxy forwarding | Client giả mạo X-Forwarded-For/Host | Chỉ proxy tin cậy được dùng |
| Trace baggage | Baggage chứa PII hoặc token | Bị lọc/redact |
| Logging | Authorization/signature xuất hiện trong log | Credential được che |
| Retry metadata | Sender giả retry count hoặc priority | Consumer dùng broker metadata/policy |
| Propagation | Header không được phép đi qua trust boundary | Bị strip |
| Compatibility | Producer và consumer khác version | Contract validation rõ, không fallback nguy hiểm |

### 17.2. Kiểm thử proxy và backend

Gửi fixture qua đúng chuỗi proxy/gateway/backend. So sánh cách mỗi hop diễn giải duplicate header, whitespace, case, Content-Length/Transfer-Encoding và forwarded fields. Kiểm tra request bị từ chối thống nhất thay vì mỗi hop xử lý một kiểu.

### 17.3. Kiểm thử webhook signature

Tạo request thử nghiệm hợp lệ, sau đó thay đổi body, timestamp, signature, key ID và event ID. Chỉ request hợp lệ, trong cửa sổ thời gian và chưa được xử lý mới được chấp nhận.

### 17.4. Kiểm thử broker

Dùng producer identity khác nhau để xác minh ACL publish, header allowlist, tenant context, message size và consumer authorization. Kiểm tra broker retry, dead-letter và duplicate delivery không làm bỏ qua idempotency.

## 18. Giám sát và ứng phó sự cố

### 18.1. Tín hiệu bất thường

- Tỷ lệ header invalid hoặc duplicate tăng.
- Producer gửi header mới ngoài contract.
- Message chứa tenant hoặc routing key không phù hợp identity.
- Signature verification thất bại hoặc replay tăng.
- Header size hoặc baggage tăng bất thường.
- Producer cố gửi tới topic/queue không được cấp.
- Proxy và backend ghi nhận khác nhau về host, source IP hoặc content length.
- Credential xuất hiện trong log hoặc trace.
- Consumer nhận schema ID hoặc content type ngoài allowlist.
- Priority, retry hoặc TTL có giá trị bất thường.

### 18.2. Khi nghi header bị giả mạo

1. Xác định message ID, producer identity, topic/queue và consumer.
2. Lưu raw message hoặc request theo quy trình bảo toàn evidence, tránh log thêm secret.
3. Xác định hop nào tạo, sửa hoặc forward header.
4. So sánh giá trị header ở gateway, broker và consumer.
5. Kiểm tra chữ ký, timestamp, issuer, audience và replay state.
6. Xác định routing, tenant hoặc action bị ảnh hưởng.
7. Chặn producer hoặc credential nếu có dấu hiệu bị xâm phạm.
8. Cách ly message trong quarantine/dead-letter khi phù hợp.
9. Thu hồi hoặc rotate key nếu signing secret bị lộ.
10. Sửa header contract, proxy normalization hoặc consumer validation.
11. Kiểm thử lại trên toàn chuỗi và rà soát log.
12. Cập nhật inventory và owner.

## 19. Những sai lầm thường gặp

- **Tin header danh tính do client gửi:** có thể giả mạo user hoặc role.
- **Dùng tenant header làm authorization:** mở đường truy cập chéo tenant.
- **Chỉ xác thực broker connection:** producer hợp lệ vẫn có thể gửi metadata sai.
- **Không xử lý duplicate header:** proxy và backend có thể diễn giải khác nhau.
- **Tự parse header:** dễ sai chuẩn và tạo injection.
- **Ký payload nhưng bỏ qua routing header:** attacker có thể đổi destination hoặc tenant.
- **Không chống replay:** message có chữ ký vẫn có thể được phát lại.
- **Tin Content-Type:** parser có thể xử lý payload khác dự kiến.
- **Cho Reply-To tùy ý:** consumer có thể gửi dữ liệu tới host attacker.
- **Forward mọi header:** làm lộ credential hoặc metadata nội bộ qua nhiều service.
- **Dùng trace ID để cấp quyền:** biến metadata observability thành security control không hợp lệ.
- **Không giới hạn header size:** tạo resource exhaustion.
- **Ghi Authorization hoặc signed URL vào log:** làm lộ credential.
- **Tin X-Forwarded-For do client gửi:** có thể giả mạo nguồn.
- **Không version hóa contract:** thay đổi producer có thể làm consumer xử lý sai.

## 20. Checklist thiết kế và vận hành

Trước khi đưa message integration vào production, hãy kiểm tra:

- [ ] Mỗi header có mục đích, kiểu dữ liệu, owner và nguồn tạo rõ ràng.
- [ ] Trust level được xác định cho từng hop.
- [ ] Header identity/tenant do client gửi được xác minh hoặc ghi đè ở trust boundary.
- [ ] Backend không thể bị gọi bypass gateway nếu nó tin internal header.
- [ ] Header allowlist được định nghĩa theo endpoint hoặc message type.
- [ ] Duplicate và invalid header được xử lý nhất quán.
- [ ] CR/LF và control character không hợp lệ bị từ chối.
- [ ] Parser chuẩn được dùng ở mọi giao thức.
- [ ] Signature bao phủ metadata ảnh hưởng tới routing và authorization.
- [ ] Timestamp, nonce hoặc event ID chống replay.
- [ ] Content-Type, Content-Encoding và schema ID được validate.
- [ ] Routing key, tenant và Reply-To không do sender tùy ý quyết định.
- [ ] Broker ACL giới hạn producer và consumer theo topic/queue.
- [ ] Header size, count và value length có giới hạn.
- [ ] Trace baggage không chứa PII hoặc credential.
- [ ] Authorization, Cookie, signature và signed URL được redacted khỏi log.
- [ ] Proxy forwarding chỉ tin hop đã cấu hình.
- [ ] Contract được version hóa và có migration plan.
- [ ] Có kiểm thử end-to-end qua proxy, broker và consumer.
- [ ] Có audit và quy trình ứng phó khi header bị giả mạo.

## 21. Ví dụ thực hành: webhook invoice.created

Giả sử hệ thống nhận webhook invoice.created từ một nhà cung cấp thanh toán. Provider gửi HTTP request gồm JSON payload và các header message ID, timestamp, signature và content type.

### 21.1. Header contract

| Header | Mục đích | Cách xử lý |
|---|---|---|
| Content-Type | Định dạng payload | Chỉ chấp nhận application/json |
| X-Provider-Event-Id | Chống xử lý trùng | Kiểm tra định dạng và lưu deduplication state |
| X-Provider-Timestamp | Chống replay | Kiểm tra format và time window |
| X-Provider-Signature | Xác minh nguồn gốc | Verify theo raw body và timestamp |
| Traceparent | Correlation | Chỉ dùng cho observability |

Tenant ID và account mapping được xác định từ cấu hình tích hợp đã xác minh hoặc từ dữ liệu provider đã ký; không lấy tenant từ một header tùy ý.

### 21.2. Xử lý request

1. Edge chỉ nhận HTTPS và giới hạn request size.
2. Gateway xóa các internal identity header do client gửi.
3. Webhook service đọc raw body và kiểm tra Content-Type.
4. Service xác minh signature, timestamp và key ID.
5. Service kiểm tra event ID đã xử lý hay chưa.
6. Service ánh xạ provider account tới tenant nội bộ.
7. Payload được parse theo schema đã phê duyệt.
8. Event được publish tới topic nội bộ bằng producer identity riêng.
9. Consumer xác minh producer context, event type, tenant và schema trước khi cập nhật dữ liệu.
10. Audit ghi verification result và event ID, không ghi secret hoặc signature nguyên văn.

### 21.3. Kiểm thử

- Sửa body nhưng giữ signature cũ phải bị từ chối.
- Timestamp quá cũ hoặc quá xa trong tương lai phải bị từ chối.
- Event ID đã xử lý không tạo side effect lần hai.
- Header tenant giả mạo không thay đổi tenant mapping.
- Content-Type không hỗ trợ bị từ chối.
- Client không thể gửi X-Authenticated-User để giả mạo identity.
- Producer không được publish sang topic ngoài ACL.
- Traceparent không được dùng để quyết định quyền.

Ví dụ này cho thấy header cần được xác minh theo mục đích. Signature bảo vệ tính xác thực của nội dung đã ký; event ID hỗ trợ chống replay; tenant mapping phải đến từ identity và cấu hình đã tin cậy; trace context chỉ phục vụ quan sát.

## 22. Tự kiểm tra

1. Vì sao message header được xem là input không tin cậy?
2. Header do gateway thêm trở nên đáng tin trong điều kiện nào?
3. Duplicate header có thể gây khác biệt xử lý giữa proxy và backend ra sao?
4. Vì sao chữ ký payload không đủ nếu routing header không được bảo vệ?
5. Cần làm gì để webhook signature chống replay?
6. Vì sao tenant ID và Reply-To không nên được tin trực tiếp?
7. Content-Type và schema ID có thể ảnh hưởng parser như thế nào?
8. Traceparent và baggage có vai trò gì, và không nên dùng cho việc gì?
9. Những header nào cần redaction khỏi log?

Message header có thể điều khiển xác thực, định tuyến, parser, retry và observability, vì vậy chúng là một phần trực tiếp của integration attack surface. Thiết kế an toàn xác định nguồn tạo và trust level của từng trường; chuẩn hóa và validate nhất quán; ký đúng metadata quan trọng; chống replay; giới hạn routing và kích thước; đồng thời lọc header khi qua trust boundary và redaction dữ liệu nhạy cảm. Header contract, inventory và kiểm thử end-to-end giúp phát hiện sớm sự khác biệt giữa cách proxy, broker và consumer diễn giải cùng một message.
