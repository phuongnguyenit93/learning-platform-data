# Message consumer

Message consumer (thành phần tiêu thụ thông điệp) là ứng dụng hoặc worker nhận message từ queue, topic, stream hoặc subscription để xử lý một sự kiện hay yêu cầu bất đồng bộ. Consumer có thể đọc message từ message broker, xác minh nội dung, thực hiện nghiệp vụ, ghi dữ liệu, gọi dịch vụ khác rồi xác nhận message đã được xử lý. Các hệ thống phổ biến gồm Kafka consumer, RabbitMQ consumer, worker dùng cloud queue, subscriber của publish/subscribe và consumer của event streaming platform.

Trong message và integration attack surface, consumer là một ranh giới tin cậy quan trọng vì message có thể đến từ nhiều producer, tenant, ứng dụng hoặc hệ thống bên ngoài. Một message được broker chuyển tới đúng queue không có nghĩa nội dung của nó đáng tin cậy. Nếu consumer xử lý dữ liệu thiếu xác thực, deserialize không an toàn, gọi URL do message cung cấp, chạy lệnh hoặc ghi dữ liệu mà không kiểm tra quyền, attacker có thể biến một message thành đường thực thi mã, truy cập dữ liệu, làm sai lệch trạng thái hoặc gây cạn tài nguyên.

Bảo vệ consumer cần quản lý danh tính kết nối broker, quyền đọc theo queue/topic, xác minh nguồn và schema message, xử lý an toàn dữ liệu, kiểm soát retry và dead-letter queue, thiết kế idempotency, giới hạn concurrency, bảo vệ secret và giám sát hành vi. Cần coi message là input không đáng tin cậy ngay cả khi nó được gửi qua broker nội bộ hoặc producer thuộc cùng tổ chức.

## 1. Vai trò của consumer trong message flow

Một luồng message thường gồm producer, broker và consumer:

1. Producer tạo sự kiện hoặc command từ hoạt động nghiệp vụ.
2. Producer xác thực dữ liệu, gắn metadata và gửi message tới broker.
3. Broker xác thực producer, áp dụng quyền publish và định tuyến message.
4. Consumer xác thực với broker và nhận message từ queue, topic hoặc subscription.
5. Consumer kiểm tra envelope, schema, nguồn và điều kiện nghiệp vụ.
6. Consumer xử lý nghiệp vụ, có thể gọi database hoặc service khác.
7. Consumer xác nhận message hoặc để broker retry theo cơ chế đã chọn.
8. Message lỗi lặp lại có thể được chuyển vào dead-letter queue để điều tra.

Mỗi bước tạo ra một ranh giới tin cậy. Broker giúp vận chuyển và lưu trữ message; broker không tự bảo đảm consumer thực hiện nghiệp vụ an toàn. Producer hợp lệ cũng có thể bị xâm nhập hoặc gửi dữ liệu lỗi. Consumer cần tự kiểm tra input và quyền trước khi thực hiện side effect.

Cần phân biệt event và command. Event mô tả điều đã xảy ra; command yêu cầu thực hiện một hành động. Command thường cần authorization rõ ràng hơn vì nó có thể trực tiếp kích hoạt thay đổi trạng thái. Không nên dùng một event tự khai báo trong payload làm bằng chứng rằng caller có quyền thực hiện hành động.

## 2. Các loại consumer và mô hình phân phối

Consumer có thể hoạt động theo nhiều mô hình:

| Mô hình | Cách hoạt động | Điểm cần kiểm soát |
|---|---|---|
| Queue worker | Nhận message từ queue và xử lý một lần theo cơ chế broker | Visibility timeout, acknowledgment, retry và DLQ |
| Pub/sub subscriber | Nhận bản sao message từ topic qua subscription | Quyền subscribe, fan-out và tenant isolation |
| Stream consumer | Đọc dữ liệu theo partition và offset | Consumer group, offset commit, ordering và replay |
| Competing consumers | Nhiều worker cùng đọc một queue | Concurrency, duplicate delivery và idempotency |
| Scheduled/delayed consumer | Nhận message sau một khoảng thời gian | Message expiration, retry schedule và replay |
| Push subscription | Broker gọi HTTP endpoint của consumer | Xác thực request, chống giả mạo và rate limiting |
| Pull subscription | Consumer chủ động kéo message | Credential, polling và giới hạn batch |

Cần xác định delivery semantics của nền tảng. At-most-once có thể mất message nếu xử lý hoặc xác nhận sai thời điểm; at-least-once có thể gửi trùng; exactly-once thường chỉ áp dụng trong phạm vi và điều kiện cụ thể của hệ thống, không tự bảo đảm side effect ở database hoặc dịch vụ ngoài được thực hiện đúng một lần.

Thiết kế consumer phải giả định message có thể được giao lại, xử lý chậm, đến không đúng thứ tự hoặc bị replay. Cần ghi rõ semantics thực tế thay vì dựa vào tên tính năng của broker.

## 3. Kiểm kê consumer và trust boundary

Mỗi consumer cần có inventory để liên kết ứng dụng, broker, dữ liệu và quyền thực thi.

| Trường | Nội dung cần ghi |
|---|---|
| Consumer ID | Định danh service hoặc worker |
| Owner | Nhóm chịu trách nhiệm và liên hệ vận hành |
| Environment | Development, staging, production hoặc recovery |
| Broker/cluster | Nền tảng và endpoint được sử dụng |
| Queue/topic/subscription | Tên resource và namespace |
| Consumer group | Group ID hoặc subscription identity |
| Identity | Service account, workload identity hoặc certificate |
| Permissions | Read, consume, acknowledge, seek, replay hoặc manage |
| Message types | Schema, version và loại sự kiện/command |
| Data classification | Dữ liệu cá nhân, nội bộ, bí mật hoặc công khai |
| Downstream dependencies | Database, API, storage và dịch vụ được gọi |
| Processing behavior | Concurrency, retry, timeout và side effect |
| Failure handling | DLQ, quarantine và alert |
| Evidence | Config, policy, test và thời điểm review |

Xác định trust boundary giữa producer, broker, consumer, database và dịch vụ downstream. Cần biết message có thể đến từ tenant nào, hệ thống nào có thể publish, broker có xác minh publisher không và consumer có thể làm gì sau khi nhận message.

Không dùng tên queue hoặc topic như bằng chứng về mức độ tin cậy. Một topic tên internal có thể nhận message từ nhiều producer hoặc account nếu ACL cho phép.

## 4. Consumer identity và quyền truy cập broker

Consumer cần danh tính riêng để kết nối broker. Danh tính này nên đại diện cho workload cụ thể, không dùng chung credential giữa nhiều ứng dụng hoặc môi trường.

Nguyên tắc least privilege:

- Chỉ cấp quyền đọc queue/topic/subscription cần thiết.
- Tách quyền consume khỏi quyền publish nếu consumer không cần gửi message.
- Không cấp quyền tạo/xóa queue, topic, subscription hoặc thay đổi ACL cho worker runtime.
- Tách quyền acknowledge/commit khỏi quyền quản trị broker khi nền tảng hỗ trợ.
- Giới hạn quyền seek, reset offset, purge hoặc replay vì các thao tác này có thể gây xử lý lại dữ liệu hàng loạt.
- Tách identity theo ứng dụng, environment và tenant boundary khi cần.
- Dùng workload identity hoặc credential ngắn hạn nếu nền tảng hỗ trợ.
- Thu hồi identity khi service ngừng hoạt động hoặc có dấu hiệu compromise.

Một consumer chỉ cần đọc một subscription không nên có quyền đọc mọi topic trong cluster. Quyền rộng làm tăng phạm vi dữ liệu bị lộ khi credential bị đánh cắp và có thể cho phép attacker tiêu thụ hoặc phá hoại message của dịch vụ khác.

## 5. Authentication, TLS và kết nối broker

Kết nối broker cần xác thực client và bảo vệ dữ liệu trên đường truyền. Cơ chế cụ thể tùy nền tảng, có thể gồm SASL, OAuth/OIDC, client certificate, workload identity, IAM-based authentication hoặc token do broker hỗ trợ.

Cần kiểm tra:

- Endpoint broker dùng TLS và client xác minh certificate/hostname.
- Không tắt certificate validation trong production.
- Credential có scope và thời hạn phù hợp.
- Token có audience, issuer và expiry được xác minh.
- Client certificate có quy trình cấp, rotation và thu hồi.
- Broker không cho anonymous access ngoài thiết kế.
- Secret không xuất hiện trong source, image, log hoặc command line.
- Kết nối giữa các broker, proxy và replication endpoint cũng được bảo vệ.
- DNS và endpoint discovery không thể bị thay đổi ngoài quy trình.

Private network không thay thế TLS hoặc authentication. Message có thể đi qua nhiều node, overlay network, proxy hoặc kết nối giữa cloud account. Cần bảo vệ cả consumer-to-broker và broker-to-consumer nếu dùng push delivery.

## 6. Quyền đọc, subscribe và tenant isolation

Quyền đọc message cần giới hạn theo resource và phạm vi dữ liệu. Một consumer không nên subscribe vào topic chứa dữ liệu của tenant khác nếu nghiệp vụ không yêu cầu.

Các câu hỏi cần trả lời:

- Consumer có thể đọc queue/topic nào?
- Có thể đọc toàn bộ partition hoặc subscription không?
- Có thể xem metadata, headers và message body của tenant khác không?
- Consumer group có dùng chung giữa môi trường hoặc ứng dụng không?
- Có thể tạo subscription mới hoặc thay đổi filter không?
- Có thể đọc message đã lưu từ trước hoặc replay lịch sử không?
- Broker có hỗ trợ policy theo principal, namespace hoặc resource tag không?
- Message chứa tenant ID có được kiểm tra với danh tính và subscription không?

Không chỉ dựa vào tenant ID trong message để phân quyền. Giá trị tenant do producer gửi có thể bị giả mạo nếu không được xác minh. Consumer phải xác định tenant context từ nguồn tin cậy hoặc kiểm tra message metadata với policy được quản lý.

Tách queue/topic hoặc subscription theo tenant có thể giảm rủi ro cross-tenant, nhưng cần cân nhắc chi phí và khả năng vận hành. Dù dùng mô hình chia sẻ, consumer vẫn phải áp dụng authorization theo tenant ở tầng nghiệp vụ.

## 7. Message là input không đáng tin cậy

Consumer cần coi cả message body, headers, key, attributes và metadata là dữ liệu đầu vào có thể bị giả mạo, sai định dạng hoặc chứa nội dung độc hại.

Nguồn message có thể gồm:

- Producer nội bộ đã bị xâm nhập.
- Tích hợp đối tác hoặc webhook bridge.
- User action được chuyển thành event.
- Import job hoặc batch process.
- Dead-letter replay và công cụ vận hành.
- Topic dùng chung giữa nhiều ứng dụng.
- Message cũ được giữ lại trước khi schema hoặc policy thay đổi.

Không coi message đáng tin cậy chỉ vì broker đã xác thực publisher. Producer có thể có bug, bị compromise hoặc được cấp quyền publish quá rộng. Consumer cần kiểm tra schema, phạm vi dữ liệu, trạng thái nghiệp vụ và authorization trước side effect.

Headers cũng có thể chứa correlation ID, tenant ID, routing key, trace context hoặc thông tin do caller kiểm soát. Không dùng header tùy ý làm quyền hoặc lệnh điều khiển đặc quyền.

## 8. Schema validation và message versioning

Schema validation giúp consumer xác định cấu trúc, kiểu dữ liệu, trường bắt buộc, giới hạn kích thước và phiên bản message. Dùng schema registry có thể hỗ trợ quản lý tương thích, nhưng consumer vẫn cần kiểm tra dữ liệu sau khi decode.

Cần xác định:

- Message type và schema version.
- Trường bắt buộc, optional và default.
- Giới hạn độ dài chuỗi, số phần tử và độ sâu lồng nhau.
- Kiểu số, khoảng giá trị và enum được phép.
- Format timestamp, timezone và identifier.
- Quy tắc xử lý trường không biết hoặc version không hỗ trợ.
- Compatibility giữa producer và consumer.
- Chính sách sunset cho schema cũ.

Không giả định JSON hợp lệ đồng nghĩa dữ liệu hợp lệ. Một trường quantity có thể là số âm, timestamp có thể ở tương lai, ID có thể thuộc tenant khác hoặc mảng có thể lớn bất thường. Validation cần bao gồm cả cấu trúc và quy tắc nghiệp vụ.

Khi thay đổi schema, ưu tiên thay đổi tương thích có kế hoạch. Consumer có thể nhận message cũ trong thời gian dài do retention, retry hoặc replay. Cần test các version đang tồn tại và tránh xóa field mà consumer cũ vẫn cần.

## 9. Serialization và deserialization an toàn

Deserialization chuyển byte hoặc chuỗi message thành object trong chương trình. Một số định dạng và thư viện có thể tạo rủi ro nếu cho phép khởi tạo type tùy ý, gọi constructor, resolve class hoặc nạp object phức tạp từ input không tin cậy.

Nguyên tắc:

- Ưu tiên định dạng dữ liệu có schema rõ ràng như JSON hoặc Protobuf theo cấu hình an toàn.
- Tránh deserialize native object hoặc polymorphic type tùy ý từ message không tin cậy.
- Tắt cơ chế auto type hoặc class loading không cần thiết.
- Giới hạn kích thước message trước khi parse.
- Giới hạn độ sâu, số phần tử và thời gian parse.
- Kiểm tra encoding và từ chối dữ liệu malformed.
- Cập nhật thư viện parser/serializer.
- Xử lý lỗi decode mà không ghi toàn bộ payload nhạy cảm vào log.

Ngay cả JSON parser cũng có thể bị lạm dụng bằng payload quá lớn, lồng nhau quá sâu hoặc cấu trúc làm tiêu tốn CPU/memory. Cần đặt giới hạn và timeout phù hợp.

## 10. Injection và thao tác downstream

Message thường mang dữ liệu được dùng trong truy vấn database, command, template, đường dẫn file hoặc request HTTP. Nếu consumer nối trực tiếp dữ liệu vào lệnh downstream, message có thể trở thành vector injection.

Các sink cần rà soát:

- SQL query hoặc NoSQL filter được tạo từ message field.
- Shell command, process argument hoặc script engine.
- File path, archive extraction và object key.
- URL, hostname hoặc HTTP header trong request outbound.
- Template engine, HTML renderer hoặc log formatter.
- Dynamic query, expression hoặc class name.
- LDAP, search query và broker routing expression.

Biện pháp:

- Dùng parameterized query cho database.
- Tránh shell invocation; nếu bắt buộc, truyền argument theo API an toàn và allowlist executable/option.
- Chuẩn hóa và giới hạn file path trong thư mục đích.
- Parse URL bằng thư viện chuẩn và allowlist scheme/host/port khi consumer gọi URL.
- Không đánh giá expression hoặc deserialize type tùy ý từ message.
- Dùng output encoding đúng ngữ cảnh khi dữ liệu được hiển thị.
- Xác minh quyền trước khi gọi service downstream.

Một message hợp lệ theo schema vẫn có thể chứa giá trị nguy hiểm trong ngữ cảnh sử dụng. Validation cấu trúc không thay thế kiểm soát sink.

## 11. SSRF và URL do message cung cấp

Một số consumer nhận URL trong message để tải tài liệu, gọi webhook, lấy ảnh hoặc đồng bộ dữ liệu. Nếu URL do producer hoặc người dùng kiểm soát, consumer có thể bị lợi dụng để gửi request tới dịch vụ nội bộ, metadata endpoint hoặc hệ thống quản trị.

Cần:

- Ưu tiên mapping ID nghiệp vụ sang endpoint đã cấu hình thay vì nhận URL tùy ý.
- Allowlist scheme, hostname, port và path cần thiết.
- Chặn loopback, link-local, private network và metadata endpoint nếu use case không cần.
- Kiểm tra DNS resolution và địa chỉ sau redirect.
- Giới hạn số redirect và từ chối redirect sang host ngoài allowlist.
- Áp dụng timeout, response size limit và content type validation.
- Không gửi credential nội bộ tới URL do message cung cấp.
- Dùng egress proxy hoặc network policy để hạn chế đường outbound.
- Ghi log destination đã chuẩn hóa, tránh lưu query string có secret.

Nếu nghiệp vụ cần truy cập URL do khách hàng cung cấp, cần thiết kế sandbox hoặc fetch service chuyên biệt có network egress giới hạn. Không để mọi worker có quyền truy cập toàn bộ mạng nội bộ.

## 12. Idempotency và duplicate delivery

At-least-once delivery có thể khiến cùng một message được giao nhiều lần. Consumer cần tránh thực hiện side effect trùng, chẳng hạn trừ tiền hai lần, gửi email lặp hoặc tạo nhiều đơn hàng.

Các biện pháp:

- Dùng message ID ổn định hoặc business idempotency key.
- Lưu trạng thái xử lý cùng kết quả trong một transaction phù hợp.
- Tạo unique constraint hoặc deduplication record.
- Thiết kế thao tác update theo trạng thái hoặc version.
- Chỉ acknowledge sau khi side effect được ghi nhận bền vững.
- Xác định thời gian lưu deduplication key phù hợp với retention và replay window.
- Đảm bảo retry sau timeout không tạo side effect mới nếu lần trước đã thành công.

Không chỉ dùng message ID do producer tự khai báo nếu producer không đáng tin cậy hoặc có thể tái sử dụng ID. Kết hợp ID với tenant, event type và business key theo quy tắc của hệ thống. Idempotency cần được thiết kế ở ranh giới side effect, không chỉ ở vòng lặp consumer.

## 13. Acknowledgment, offset và commit strategy

Acknowledgment hoặc offset commit thông báo cho broker rằng consumer đã xử lý tới một vị trí nhất định. Thời điểm xác nhận ảnh hưởng khả năng mất message và duplicate delivery.

Các nguyên tắc:

- Không acknowledge trước khi side effect quan trọng được ghi nhận bền vững.
- Nếu xử lý thất bại, dùng retry hoặc để message được giao lại theo semantics của broker.
- Với stream, commit offset sau khi xử lý các record tương ứng.
- Khi xử lý song song, bảo đảm commit không vượt qua record chưa hoàn tất.
- Xử lý crash giữa side effect và acknowledgment bằng idempotency.
- Cấu hình visibility timeout hoặc lease phù hợp với thời gian xử lý.
- Gia hạn lease khi xử lý dài nếu nền tảng hỗ trợ.
- Theo dõi message unacknowledged, lag và số lần delivery.

Không có một chiến lược acknowledgment phù hợp cho mọi hệ thống. Cần cân bằng throughput, khả năng phục hồi và yêu cầu nghiệp vụ; kiểm thử crash ở các thời điểm giữa nhận, xử lý, ghi dữ liệu và commit.

## 14. Retry, backoff và dead-letter queue

Retry giúp xử lý lỗi tạm thời như network timeout hoặc dependency unavailable. Tuy nhiên, retry không giới hạn có thể tạo vòng lặp, làm tăng tải và trì hoãn message khác.

Thiết kế retry cần:

- Phân loại lỗi transient và permanent.
- Dùng exponential backoff và jitter cho lỗi tạm thời.
- Đặt giới hạn số lần retry hoặc tổng thời gian.
- Cấu hình visibility timeout/lease đủ cho thời gian xử lý.
- Tránh retry đồng bộ quá nhanh khi downstream đang quá tải.
- Chuyển message lỗi lặp lại sang dead-letter queue (DLQ).
- Ghi lý do, attempt count, first/last failure và consumer version.
- Đặt owner và cảnh báo cho DLQ.
- Quy định cách sửa, replay hoặc loại bỏ message trong DLQ.

DLQ cũng là một kho dữ liệu nhạy cảm. Message trong đó có thể chứa PII, token, payload lỗi hoặc dữ liệu chưa xử lý. Cần giới hạn quyền đọc, retention, encryption và audit. Không mở quyền đọc DLQ rộng cho mọi developer chỉ để debug.

## 15. Poison message và replay an toàn

Poison message là message luôn làm consumer lỗi hoặc gây hành vi bất thường, ví dụ payload malformed, dữ liệu không tương thích schema, kích thước quá lớn hoặc một giá trị kích hoạt lỗi nghiệp vụ.

Cách xử lý:

1. Xác định message ID, schema, producer và số lần delivery.
2. Cô lập message vào DLQ hoặc quarantine theo policy.
3. Lưu bằng chứng cần thiết với quyền truy cập hạn chế.
4. Phân loại lỗi do dữ liệu, producer, consumer hay dependency.
5. Sửa nguyên nhân và kiểm thử với payload đã được làm sạch.
6. Chỉ replay sau khi xác minh schema, quyền và side effect.
7. Theo dõi duplicate và backlog trong quá trình replay.

Replay có thể kích hoạt lại thao tác cũ. Cần xác định replay có giữ nguyên message ID, business key, timestamp và tenant context hay không. Có thể cần replay vào môi trường staging trước hoặc dùng consumer version đã được phê duyệt.

Không chỉnh sửa message trực tiếp trong broker nếu thao tác làm mất tính toàn vẹn hoặc audit. Ưu tiên công cụ replay có kiểm soát, lưu người yêu cầu, người duyệt, phạm vi và kết quả.

## 16. Ordering, partition và concurrency

Một số nghiệp vụ phụ thuộc thứ tự message, ví dụ trạng thái đơn hàng hoặc cập nhật tài khoản. Broker có thể bảo đảm thứ tự trong một queue hoặc partition nhưng không nhất thiết bảo đảm thứ tự toàn cục khi có nhiều partition hoặc consumer.

Cần xác định:

- Ordering guarantee của broker.
- Partition key hoặc message grouping key.
- Số consumer trong group.
- Cách xử lý message chậm hoặc retry.
- Có thể xử lý song song trong cùng key hay không.
- Cách commit offset khi có nhiều worker.
- Hành vi khi rebalance hoặc consumer restart.
- Quy tắc xử lý event đến muộn hoặc duplicate.

Concurrency cao giúp tăng throughput nhưng có thể gây race condition, vượt quota downstream hoặc làm sai thứ tự. Đặt giới hạn theo capacity của database/API và dùng partitioning hoặc serialization theo business key khi cần.

Không giả định timestamp do producer gửi là thứ tự đáng tin cậy. Clock có thể lệch, message có thể đến muộn và producer có thể gửi timestamp sai. Dùng sequence hoặc version do hệ thống tin cậy quản lý khi nghiệp vụ cần thứ tự chính xác.

## 17. Backpressure, resource limits và denial of service

Consumer có thể bị quá tải bởi message rate cao, payload lớn, retry storm hoặc dependency chậm. Nếu worker nhận nhiều message hơn khả năng xử lý, queue lag tăng, memory đầy hoặc downstream bị sập dây chuyền.

Cần:

- Giới hạn message size, batch size và prefetch.
- Giới hạn concurrency theo capacity thực tế.
- Dùng backpressure hoặc pause/resume khi backlog hoặc dependency vượt ngưỡng.
- Đặt timeout cho parse, database và outbound request.
- Dùng circuit breaker cho dependency dễ quá tải.
- Giới hạn retry và áp dụng jitter.
- Đặt quota theo producer, tenant hoặc message type nếu nền tảng hỗ trợ.
- Theo dõi queue depth, consumer lag, processing latency và error rate.
- Tách workload nặng khỏi queue xử lý thời gian thực.
- Có capacity plan và load test.

Không tăng số worker tự động mà không giới hạn downstream. Autoscaling theo queue depth có thể làm database hoặc API bị quá tải nếu không có concurrency ceiling.

## 18. Message confidentiality và dữ liệu nhạy cảm

Message có thể chứa dữ liệu cá nhân, thông tin thanh toán, token, hồ sơ khách hàng hoặc nội dung nghiệp vụ. Broker, DLQ, log, tracing, replay tool và backup có thể giữ bản sao của dữ liệu này.

Cần:

- Phân loại dữ liệu theo message type.
- Chỉ đưa vào message trường cần cho consumer.
- Tránh truyền password, private key và access token nếu có thể dùng reference an toàn.
- Mã hóa kết nối và dữ liệu lưu trữ theo yêu cầu.
- Giới hạn quyền đọc theo topic, subscription và tenant.
- Áp dụng retention phù hợp và xóa theo nghĩa vụ dữ liệu.
- Redact payload trong log và tracing.
- Bảo vệ DLQ, archive, export và replay tool.
- Xem xét encryption ở tầng ứng dụng cho dữ liệu có độ nhạy cảm cao.
- Không ghi message body đầy đủ vào error report.

Encryption at rest của broker không ngăn consumer hoặc operator có quyền hợp lệ đọc dữ liệu. Cần quản lý identity, key và quyền truy cập độc lập.

## 19. Multi-tenant consumer và context isolation

Consumer dùng chung có thể xử lý message của nhiều tenant. Nếu tenant context không được xác minh hoặc state bị dùng chung sai, dữ liệu có thể bị ghi nhầm hoặc lộ chéo.

Nguyên tắc:

- Xác minh tenant từ nguồn tin cậy hoặc subscription binding.
- Kiểm tra tenant ID trong message với quyền của producer và consumer.
- Gắn tenant context xuyên suốt transaction và downstream request.
- Dùng query có tenant predicate và authorization ở data layer.
- Không lưu tenant context trong biến global hoặc mutable singleton dùng chung giữa task.
- Cô lập cache, deduplication key và idempotency record theo tenant.
- Giới hạn DLQ, replay và support tooling theo tenant.
- Tránh để một tenant tạo backlog ảnh hưởng mọi tenant nếu yêu cầu isolation cao.
- Kiểm thử cross-tenant message và IDOR-like access qua message.

Tenant ID trong payload không phải bằng chứng authorization. Consumer phải xác định caller/producer được phép gửi message cho tenant đó và consumer được phép thực hiện nghiệp vụ trên tenant tương ứng.

## 20. Transaction, outbox và side effect

Một consumer thường cần cập nhật database rồi gửi message tiếp theo hoặc gọi dịch vụ khác. Nếu side effect và acknowledgment không nằm trong cùng transaction, crash có thể tạo trạng thái không nhất quán.

Các mẫu thiết kế:

- **Transactional outbox:** ứng dụng ghi business change và outbox record trong cùng transaction; publisher gửi record sau.
- **Inbox/deduplication:** consumer ghi nhận message đã xử lý cùng transaction với business update.
- **Saga:** chia quy trình nhiều bước thành hành động và compensation có kiểm soát.
- **Idempotent API:** downstream chấp nhận idempotency key để tránh thao tác trùng.
- **Transactional consume/process/commit:** dùng khi broker và datastore hỗ trợ transaction phù hợp.

Không giả định broker transaction tự bao phủ database hoặc HTTP API bên ngoài. Cần mô tả rõ ranh giới transaction và hành vi khi process crash, timeout hoặc retry. Với thao tác không thể đảo ngược như thanh toán hoặc gửi lệnh ra thiết bị, cần cơ chế xác nhận và đối soát phù hợp.

## 21. Consumer deployment và runtime hardening

Consumer thường chạy lâu dài với quyền đọc broker và truy cập downstream. Cấu hình runtime ảnh hưởng trực tiếp đến tác động nếu worker bị xâm nhập.

Cần:

- Chạy bằng user không có quyền root khi có thể.
- Dùng container image tối giản, được scan và pin theo digest.
- Giới hạn Linux capabilities, filesystem writable và privilege.
- Không mount Docker socket hoặc host path không cần thiết.
- Dùng read-only filesystem và resource request/limit phù hợp.
- Tách service account và secret theo consumer.
- Áp dụng network policy chỉ cho broker và dependency cần thiết.
- Giới hạn egress, DNS và metadata endpoint.
- Cập nhật runtime, framework và parser.
- Có health check riêng cho liveness, readiness và consumer lag.
- Tắt debug/admin endpoint không cần thiết.
- Quản lý graceful shutdown để không mất message đang xử lý.

Liveness chỉ chứng minh process còn sống; readiness của consumer cần xem xét khả năng nhận việc và trạng thái dependency. Restart liên tục có thể làm tăng redelivery hoặc gây retry storm nếu không có shutdown và acknowledgment phù hợp.

## 22. Logging, tracing và giám sát consumer

Observability giúp phát hiện message lỗi, hành vi bất thường và sự cố downstream. Tuy nhiên, message body và header có thể chứa dữ liệu nhạy cảm.

Các chỉ số cần theo dõi:

- Queue depth và consumer lag.
- Message receive, ack, nack và redelivery rate.
- Processing latency theo message type.
- Retry count và DLQ depth.
- Parse/schema validation failure.
- Authentication và authorization failure tới broker.
- Consumer restart, rebalance và partition assignment.
- Downstream timeout, circuit breaker và error rate.
- Payload size distribution và message age.
- Số lần replay và thao tác thủ công.
- Credential rotation và policy change.

Log nên ghi consumer ID, message ID hoặc hash phù hợp, message type, schema version, producer identity nếu được xác minh, tenant context đã chuẩn hóa, attempt count, outcome và correlation ID. Không ghi token, secret hoặc payload đầy đủ theo mặc định.

Trace context từ message có thể do producer cung cấp. Cần kiểm tra định dạng và giới hạn giá trị; không dùng trace header làm identity hoặc authorization. Cẩn thận với high-cardinality label như message ID hoặc tenant ID trong metrics.

## 23. Kiểm thử bảo mật consumer

Kiểm thử cần xác minh quyền broker, validation, failure handling và side effect trong môi trường được phép.

Các nhóm kiểm tra:

1. **Broker access:** consumer chỉ đọc queue/topic/subscription được cấp.
2. **Identity isolation:** credential của consumer A không đọc được resource của consumer B.
3. **Message validation:** payload thiếu field, sai kiểu, version lạ hoặc tenant không hợp lệ bị xử lý an toàn.
4. **Deserialization:** payload malformed, lồng sâu hoặc quá lớn không gây crash hoặc cạn tài nguyên.
5. **Injection:** dữ liệu không thể biến thành SQL, command, path, template hoặc URL ngoài policy.
6. **SSRF:** URL/hostname không thể truy cập metadata hoặc mạng nội bộ ngoài nhu cầu.
7. **Duplicate delivery:** side effect chỉ xảy ra đúng theo idempotency contract.
8. **Crash recovery:** crash giữa xử lý và acknowledgment không làm mất hoặc nhân đôi tác động ngoài dự kiến.
9. **Retry/DLQ:** lỗi transient và permanent đi theo chính sách phù hợp.
10. **Poison message:** message lỗi được cô lập và không tạo retry storm.
11. **Ordering/concurrency:** message theo business key không làm sai trạng thái.
12. **Tenant isolation:** message của tenant này không truy cập dữ liệu tenant khác.
13. **Secret handling:** payload và credential không lộ trong log, trace hoặc DLQ tooling.
14. **Backpressure:** tải cao không làm cạn tài nguyên hoặc quá tải dependency.
15. **Replay:** replay có authorization, audit và kiểm soát idempotency.
16. **Runtime:** worker không có quyền host hoặc network vượt nhu cầu.

Ghi lại broker, resource, consumer version, message type, điều kiện thử, kết quả và bằng chứng. Dùng dữ liệu giả hoặc đã được làm sạch; không gửi payload kiểm thử tới queue production nếu chưa có phạm vi và phê duyệt phù hợp.

## 24. Incident response khi consumer hoặc message bị compromise

Khi phát hiện consumer bị xâm nhập, message độc hại hoặc credential broker bị lộ, cần xác định phạm vi queue, dữ liệu và side effect đã xảy ra.

Quy trình tham khảo:

1. Xác định consumer, broker, queue/topic, consumer group và thời điểm.
2. Bảo toàn audit log, broker log, deployment record, trace và message metadata.
3. Cô lập worker hoặc giới hạn identity bị ảnh hưởng theo kế hoạch.
4. Thu hồi credential và cấp identity mới với scope tối thiểu.
5. Tạm dừng consumer hoặc subscription nếu tiếp tục xử lý có thể gây hại.
6. Xác định message ID, producer, tenant, schema version và attempt history.
7. Kiểm tra DLQ, replay, offset commit và message đã được acknowledge.
8. Đánh giá side effect trong database, API, storage hoặc hệ thống bên ngoài.
9. Chặn message type, producer hoặc schema bị lạm dụng theo policy.
10. Khôi phục từ checkpoint hoặc replay có kiểm soát sau khi sửa lỗi.
11. Xác minh idempotency và trạng thái nghiệp vụ trước khi xử lý lại.
12. Cập nhật ACL, schema, validation, egress policy và cảnh báo.

Không xóa message hoặc DLQ trước khi bảo toàn bằng chứng cần thiết. Nếu message chứa dữ liệu nhạy cảm, cần đánh giá phạm vi truy cập, retention và nghĩa vụ xử lý dữ liệu liên quan.

## 25. Chỉ số quản lý message consumer

Có thể theo dõi:

- **Tỷ lệ consumer có owner và inventory:** đo khả năng chịu trách nhiệm.
- **Tỷ lệ consumer dùng identity riêng:** giảm credential dùng chung.
- **Tỷ lệ queue/topic có ACL theo least privilege:** đo kiểm soát truy cập.
- **Tỷ lệ message type có schema/version được quản lý:** hỗ trợ validation.
- **Tỷ lệ consumer có idempotency protection:** giảm tác động duplicate.
- **Tỷ lệ consumer có retry/DLQ policy:** kiểm soát lỗi lặp.
- **Số message poison và DLQ backlog:** phát hiện lỗi producer/consumer.
- **Consumer lag và processing latency:** đo sức khỏe xử lý.
- **Tỷ lệ log/trace đã redacted:** giảm lộ dữ liệu nhạy cảm.
- **Số finding SSRF/injection/deserialization:** theo dõi rủi ro input.
- **Tỷ lệ replay có approval và audit:** đo kiểm soát vận hành.
- **Thời gian thu hồi credential bị lộ:** đo khả năng phản ứng.

Không nên chỉ tối ưu throughput hoặc số message xử lý mỗi giây. Một consumer nhanh nhưng có quyền quá rộng, không idempotent hoặc ghi log payload nhạy cảm vẫn có thể tạo rủi ro lớn. Cần kết hợp chỉ số bảo mật, độ tin cậy và kết quả nghiệp vụ.

## 26. Sai lầm thường gặp

- **Tin message vì broker nội bộ:** producer hoặc credential có thể bị xâm nhập.
- **Dùng chung credential giữa consumer:** tăng phạm vi ảnh hưởng và khó truy vết.
- **Cấp quyền đọc toàn cluster:** làm lộ dữ liệu của ứng dụng hoặc tenant khác.
- **Tin tenant ID trong payload:** cho phép giả mạo context nếu không xác minh.
- **Deserialize object tùy ý:** có thể dẫn tới thực thi hoặc hành vi ngoài dự kiến.
- **Chỉ validate schema:** bỏ qua quy tắc nghiệp vụ và quyền truy cập.
- **Acknowledge trước side effect:** có thể mất message khi process crash.
- **Không xử lý duplicate:** tạo giao dịch hoặc hành động lặp.
- **Retry vô hạn:** gây retry storm và backlog.
- **DLQ mở rộng quyền đọc:** làm lộ dữ liệu nhạy cảm.
- **Replay không kiểm soát:** kích hoạt lại side effect cũ.
- **Không giới hạn concurrency:** làm quá tải downstream.
- **Gọi URL tùy ý từ message:** mở đường SSRF và truy cập mạng nội bộ.
- **Ghi toàn bộ payload vào log:** làm tăng phạm vi lộ dữ liệu.
- **Dùng message header làm danh tính:** metadata có thể do producer kiểm soát.
- **Coi exactly-once là bảo đảm end-to-end:** side effect ngoài broker vẫn có thể bị lặp.

## 27. Checklist thực hành

Khi thiết kế hoặc rà soát message consumer, hãy kiểm tra:

- [ ] Consumer có owner, purpose, environment và inventory rõ ràng không?
- [ ] Broker, queue/topic/subscription và consumer group đã được xác định chưa?
- [ ] Consumer dùng identity riêng và quyền read/consume tối thiểu không?
- [ ] Quyền publish, consume, manage, purge, seek và replay được tách không?
- [ ] Kết nối broker dùng TLS và xác minh certificate không?
- [ ] Credential có scope, expiry, rotation và nơi lưu an toàn không?
- [ ] Message body, headers, key và metadata được coi là input không tin cậy không?
- [ ] Schema, version, size, depth và business validation được kiểm tra không?
- [ ] Deserialization có tránh native object hoặc polymorphic type tùy ý không?
- [ ] Database, command, path, template và URL sink được bảo vệ khỏi injection không?
- [ ] URL do message cung cấp có allowlist và SSRF protection không?
- [ ] Tenant context được xác minh từ nguồn tin cậy và cô lập xuyên suốt không?
- [ ] Duplicate delivery được xử lý bằng idempotency/deduplication không?
- [ ] Acknowledgment/offset commit chỉ diễn ra sau khi side effect được ghi nhận đúng không?
- [ ] Retry có backoff, jitter, giới hạn và DLQ không?
- [ ] DLQ có encryption, access control, retention và owner không?
- [ ] Replay có authorization, approval, audit và kiểm soát side effect không?
- [ ] Ordering, partition, concurrency và backpressure phù hợp với nghiệp vụ không?
- [ ] Payload nhạy cảm được giảm thiểu, mã hóa và redacted trong log/trace không?
- [ ] Runtime có non-root, resource limit, image trust và network egress tối thiểu không?
- [ ] Có theo dõi lag, retry, DLQ, auth failure và downstream error không?
- [ ] Có kiểm thử duplicate, crash, poison message, tenant isolation, SSRF và replay không?
- [ ] Có incident playbook để cô lập consumer, thu hồi credential và đánh giá side effect không?

Message consumer là điểm thực thi nghiệp vụ trên dữ liệu bất đồng bộ, vì vậy mọi message cần được xác minh như input không đáng tin cậy. Khi consumer có identity riêng, quyền broker tối thiểu, validation và deserialization an toàn, xử lý idempotent, retry/DLQ có kiểm soát, tenant isolation và observability phù hợp, tổ chức có thể giảm nguy cơ injection, replay, lộ dữ liệu và tác động dây chuyền khi producer, broker hoặc worker bị xâm nhập.
