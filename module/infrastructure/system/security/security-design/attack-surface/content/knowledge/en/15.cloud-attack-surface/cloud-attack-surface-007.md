# Queue service: bề mặt tấn công của dịch vụ hàng đợi trên cloud

**Queue service** là dịch vụ nhận, lưu giữ và phân phối message giữa các thành phần ứng dụng. Trong môi trường cloud, queue thường được cung cấp dưới dạng dịch vụ quản lý (managed service), message broker, publish/subscribe hoặc nền tảng streaming. Producer gửi message; queue hoặc topic lưu và định tuyến message; consumer nhận rồi xử lý. Cơ chế này giúp tách rời service, hấp thụ tải đột biến, thực hiện công việc bất đồng bộ và tăng khả năng phục hồi.

Queue cũng là một ranh giới tin cậy quan trọng. Message có thể đến từ API công khai, đối tác, webhook, workload nội bộ hoặc pipeline. Message được lưu lại và có thể được xử lý sau nhiều phút hoặc nhiều giờ, bởi một consumer có quyền truy cập database, object storage, email, payment hoặc API quản trị. Nếu quyền gửi message quá rộng, consumer tin payload, queue policy sai hoặc dead-letter queue (DLQ) không được bảo vệ, queue có thể trở thành đường đưa dữ liệu độc hại vào hệ thống và mở rộng tác động của một workload bị xâm phạm.

Trong quản lý cloud attack surface, cần kiểm kê queue, topic, subscription, broker, producer, consumer, trigger, quyền IAM, network endpoint, encryption key, retention, DLQ, schema và luồng dữ liệu. Cần phân biệt quyền quản trị dịch vụ với quyền gửi/nhận message, đồng thời xác định ai có thể tạo, thay đổi, đọc, xóa hoặc redrive message. Từ đó tổ chức có thể thu hẹp caller, bảo vệ dữ liệu lưu trong message, giới hạn quyền consumer và theo dõi các đường xử lý bất thường.

## Queue service hoạt động như thế nào?

Một luồng message cơ bản có các thành phần:

- **Producer:** ứng dụng hoặc workload tạo và gửi message.
- **Queue / topic / broker:** tiếp nhận, lưu giữ và định tuyến message.
- **Subscription:** cấu hình xác định consumer nào nhận message từ topic hoặc stream.
- **Consumer:** workload nhận, xác minh và xử lý message.
- **Acknowledgement / delete:** tín hiệu cho dịch vụ biết message đã được xử lý hoặc có thể loại khỏi hàng đợi.
- **Retry / visibility timeout:** cơ chế thử lại hoặc tạm ẩn message đang được xử lý.
- **Dead-letter queue (DLQ):** nơi chuyển message không xử lý thành công sau số lần thử hoặc điều kiện đã cấu hình.
- **Schema / contract:** mô tả cấu trúc và phiên bản message mà producer và consumer trao đổi.

~~~mermaid
flowchart LR
    SOURCE[API / partner / workload] --> PRODUCER[Producer]
    PRODUCER --> AUTH[Identity and send authorization]
    AUTH --> QUEUE[Managed queue / topic]
    QUEUE --> SUB[Subscription / routing]
    SUB --> CONSUMER[Consumer / worker]
    CONSUMER --> VALIDATE[Validate schema, identity and business rules]
    VALIDATE --> PROCESS[Process with least privilege]
    PROCESS --> ACK[Acknowledge / delete]
    VALIDATE -->|Invalid or repeated failure| DLQ[Dead-letter queue]
    QUEUE --> RETRY[Retry / visibility / retention]
    RETRY --> CONSUMER
    AUDIT[Cloud audit / metrics / logs] -. observe .-> QUEUE
    KEY[KMS / encryption key] -. encrypt .-> QUEUE
~~~

Thực tế có nhiều biến thể. Queue kiểu point-to-point thường phân phối một message cho một consumer trong nhóm; publish/subscribe cho phép nhiều subscription nhận bản sao logic; stream giữ thứ tự hoặc offset theo partition và consumer tự quản lý tiến độ. Managed service có thể tự xử lý replication, scaling và availability, nhưng tổ chức vẫn chịu trách nhiệm cấu hình identity, quyền, dữ liệu, policy, consumer code và giám sát.

## Phân biệt queue, topic, subscription và stream

Các khái niệm có thể khác nhau giữa nhà cung cấp, nhưng cần phân biệt mục đích và quyền trên từng loại tài nguyên.

| Thành phần | Mục đích | Rủi ro cần kiểm soát |
|---|---|---|
| Queue | Lưu message chờ consumer nhận | Đọc trái phép, gửi message giả, retention quá dài, xóa nhầm |
| Topic | Điểm publish để phân phối message đến subscriber | Publish trái phép, fan-out ngoài dự kiến, lộ dữ liệu đến subscriber |
| Subscription | Cấu hình nhận message từ topic hoặc stream | Consumer không rõ owner, filter sai, endpoint nhận không tin cậy |
| Broker | Thành phần điều phối message và connection | Cấu hình listener, authentication, authorization và quản trị |
| Stream | Lưu chuỗi event theo partition/offset hoặc thứ tự xác định | Đọc lại dữ liệu, offset manipulation, retention và partition access |
| Consumer group | Nhóm consumer chia sẻ việc xử lý partition hoặc message | Quyền dùng chung, xử lý trùng, rebalance và tranh chấp tiến độ |
| DLQ | Lưu message thất bại để điều tra hoặc xử lý lại | Lộ dữ liệu, poison message, redrive không kiểm soát |
| Schema registry | Lưu schema và phiên bản message | Thay schema không tương thích, đăng ký schema độc hại hoặc truy cập trái phép |

Không nên giả định mọi queue service đều có cùng ngữ nghĩa. Cần ghi rõ dịch vụ thực tế cung cấp thứ tự, delivery guarantee, retention, retry, deduplication, visibility và transaction như thế nào. Đặc tính “exactly once” nếu có thường chỉ áp dụng trong phạm vi và điều kiện cụ thể; consumer vẫn cần xử lý idempotent và tình huống retry.

## Control plane và data plane

Queue service có ít nhất hai bề mặt quản lý khác nhau:

- **Control plane:** tạo hoặc xóa queue/topic, thay policy, cấu hình subscription, retention, encryption, logging, network access, quota và key association.
- **Data plane:** gửi, nhận, peek, acknowledge, delete, purge hoặc đọc stream/partition.

Một workload có thể chỉ cần gửi message nhưng không cần quyền tạo queue, sửa resource policy hoặc purge toàn bộ dữ liệu. Consumer có thể cần receive/delete trên một queue cụ thể nhưng không cần quyền publish sang queue khác. Phân biệt hai plane giúp giảm quyền IAM và hạn chế tác động nếu credential của workload bị lộ.

Các thao tác control plane nhạy cảm gồm:

- Tạo queue/topic hoặc subscription mới.
- Thay đổi resource policy, access binding hoặc public access.
- Gắn hoặc thay encryption key, key policy và grant.
- Thay retention, visibility timeout, retry policy hoặc DLQ.
- Thay endpoint, network rule, subscription filter hoặc event source mapping.
- Cấp quyền quản trị broker hoặc schema registry.
- Purge queue, xóa subscription, xóa stream hoặc thay đổi consumer group.

Các thao tác data plane nhạy cảm gồm đọc message, publish dữ liệu, xóa message, thay đổi offset, redrive DLQ và tải dữ liệu lịch sử. Cần audit riêng và giới hạn theo resource, operation, principal và môi trường.

## Queue là ranh giới tin cậy, không phải nơi làm sạch dữ liệu

Message được lưu trong dịch vụ cloud không tự động trở thành dữ liệu đáng tin. Queue chỉ vận chuyển và lưu trữ message theo cấu hình; nó thường không biết business rule, quyền trên object hay ý định của producer. Một message hợp lệ về mặt định dạng vẫn có thể chứa lệnh nghiệp vụ không được phép, resource ID của tenant khác hoặc URL dẫn đến hệ thống nội bộ.

Consumer cần xem payload và message attributes là đầu vào không tin cậy, trừ khi có cơ chế xác minh nguồn và tính toàn vẹn phù hợp. Cần:

- Xác minh schema, version, kích thước và kiểu dữ liệu.
- Kiểm tra producer/workload identity hoặc nguồn phát sinh trong metadata đáng tin cậy.
- Xác minh quyền của principal hoặc service đối với hành động được yêu cầu.
- Tra cứu resource ở backend và kiểm tra tenant/owner thay vì tin ID trong payload.
- Áp dụng business rule tại consumer, ngay trước thao tác có tác động.
- Giới hạn URL, path, object key, template và tên tài nguyên do message cung cấp.
- Chống replay và xử lý duplicate delivery.
- Tách payload dữ liệu khỏi lệnh hoặc cấu hình thực thi.

Nếu producer đã xác thực người dùng, không có nghĩa consumer có thể tin mọi trường userId hoặc role được gửi trong message. Cần xác định user context được ký hoặc truyền qua cơ chế tin cậy, và consumer có cần kiểm tra lại quyền hiện tại hay không.

## Producer identity và quyền gửi message

Producer có thể là API backend, worker, hệ thống đối tác hoặc tác vụ định kỳ. Mỗi producer nên có danh tính riêng và chỉ được publish đến queue/topic phục vụ đúng chức năng.

Các kiểm soát:

- Dùng workload identity hoặc service account riêng cho từng producer.
- Cấp quyền send/publish trên queue/topic cụ thể.
- Không cấp quyền receive, delete, purge hoặc quản trị nếu producer không cần.
- Tách quyền giữa môi trường dev, staging và production.
- Với producer đối tác, dùng identity riêng, credential riêng, thời hạn và cơ chế thu hồi rõ ràng.
- Không dùng access key hoặc secret chung được nhúng trong source code, image hoặc biến cấu hình không được bảo vệ.
- Theo dõi producer mới, quyền publish mới và thay đổi resource policy.

Một producer có quyền gửi message không nên được mặc nhiên phép tạo subscription hoặc đọc lại dữ liệu từ queue. Việc tách quyền giúp ngăn workload gửi message giả rồi tự đọc hoặc xóa dấu vết.

## Consumer identity và quyền xử lý

Consumer thường có quyền truy cập tài nguyên phía sau queue. Đây là nơi message có thể biến thành hành động thực tế, vì vậy quyền của consumer cần được giới hạn theo công việc.

Ví dụ:

- Consumer gửi email chỉ cần đọc message thuộc loại thông báo và gọi dịch vụ email với template đã kiểm soát.
- Consumer xử lý hóa đơn có thể cần đọc order record và ghi trạng thái hóa đơn, nhưng không cần quyền thay đổi IAM.
- Consumer tạo thumbnail chỉ cần đọc object đầu vào và ghi object output trong prefix cụ thể.
- Consumer cập nhật tồn kho chỉ cần operation tương ứng trên SKU và warehouse được phép.

Không cấp quyền cloud administrator hoặc database owner cho consumer chỉ để đơn giản hóa triển khai. Dùng role riêng cho từng consumer, tách quyền đọc và ghi, giới hạn resource ARN/URI/project/bucket theo nền tảng, và quản lý quyền truy cập secret riêng.

Nếu một queue phục vụ nhiều loại message hoặc nhiều tenant, cân nhắc tách queue/topic theo mức nhạy cảm, consumer hoặc tenant. Nếu dùng chung, phải có kiểm soát routing, schema, authorization và isolation đủ rõ để tránh message của nhóm này được consumer khác xử lý.

## IAM và resource policy cho queue

Quyền truy cập queue thường được hình thành từ identity policy gắn với principal và resource policy gắn với queue/topic. Tùy nhà cung cấp, còn có organization policy, project policy, broker ACL, subscription policy hoặc policy ở gateway.

Những điểm cần xác minh:

- Principal nào được gửi, nhận, đọc thuộc tính, xóa hoặc purge?
- Quyền được cấp trên queue/topic cụ thể hay wildcard nhiều tài nguyên?
- Có quyền cross-account hoặc cross-project không?
- Resource policy có cho phép public hoặc principal ngoài tổ chức không?
- Consumer có thể tạo subscription hoặc thay đổi endpoint nhận message không?
- Ai có quyền thay encryption key, retention hoặc DLQ?
- Có deny rule hoặc organization guardrail để ngăn public access không?
- Quyền của service account có vượt quá vai trò công việc không?

Nguyên tắc thiết kế:

1. Mỗi producer/consumer có principal riêng.
2. Cấp đúng action cần thiết trên đúng queue/topic.
3. Tách quyền data plane khỏi control plane.
4. Hạn chế wildcard principal, wildcard action và wildcard resource.
5. Review cross-account access và trust relationship.
6. Dùng policy condition theo source account, workload identity, endpoint hoặc context khi nền tảng hỗ trợ.
7. Có quy trình cấp, rà soát, thu hồi và phát hiện quyền không còn dùng.

Không chỉ kiểm tra identity policy. Một resource policy quá rộng có thể cho phép principal bên ngoài truy cập dù role nội bộ được cấu hình hẹp. Cần đánh giá hiệu lực của tất cả lớp policy theo semantics của nhà cung cấp.

## Network exposure và private connectivity

Managed queue có thể được truy cập qua public service endpoint, private endpoint, broker listener hoặc kết nối từ mạng on-premises. Cần hiểu API data plane và control plane dùng endpoint nào, vùng mạng nào được phép kết nối và TLS kết thúc ở đâu.

Các câu hỏi cần kiểm kê:

- Queue/broker có public endpoint không?
- Có private endpoint, VPC endpoint, private link hoặc kết nối riêng tương đương không?
- Security group, firewall, route và network policy giới hạn source như thế nào?
- Broker có listener riêng cho client, replication và administration không?
- Consumer chạy ở subnet hoặc cluster nào?
- Có kết nối cross-region, cross-account hoặc on-premises không?
- Có thể bỏ qua private gateway bằng endpoint khác không?
- DNS và certificate có xác minh đúng hostname dịch vụ không?

Private endpoint giảm khả năng truy cập từ Internet nhưng không thay thế authentication và authorization. Workload trong cùng VPC hoặc cluster vẫn cần identity riêng và quyền theo queue. Nếu dịch vụ dùng endpoint công khai của nhà cung cấp nhưng hỗ trợ policy giới hạn source, cần hiểu giới hạn của policy đó và không coi IP allowlist là bằng chứng duy nhất về caller.

## Mã hóa message và quản lý khóa

Message có thể chứa dữ liệu cá nhân, giao dịch, thông tin định danh, URL, token tham chiếu hoặc dữ liệu nghiệp vụ. Cần đánh giá mã hóa khi truyền và khi lưu:

- **In transit:** dùng TLS cho producer-to-service và consumer-to-service; xác minh certificate và hostname.
- **At rest:** bật encryption của dịch vụ bằng khóa do nền tảng quản lý hoặc customer-managed key theo yêu cầu.
- **Key access:** giới hạn principal có thể dùng key để encrypt/decrypt; tách quyền quản trị key khỏi quyền gửi/nhận message.
- **Rotation:** theo dõi lịch rotation, trạng thái key và khả năng đọc message cũ sau khi thay key.
- **Cross-account:** xác minh key policy, grant và quyền của producer/consumer ở từng account/project.
- **Backup/export:** bảo vệ bản sao message, archive và dữ liệu chuyển ra khỏi queue.

Encryption at rest không ngăn consumer được phép đọc message nhưng sử dụng sai dữ liệu. Nó cũng không tự che payload khỏi log, trace, DLQ hoặc công cụ quản trị có quyền xem message. Nếu threat model yêu cầu chỉ một nhóm consumer được đọc nội dung, có thể cần mã hóa payload đầu-cuối ở tầng ứng dụng, với key riêng cho nhóm nhận.

Không gửi password, private key, bearer token hoặc secret dài hạn trong message nếu có thể truyền một tham chiếu ngắn hạn đến secret manager. Nếu message buộc phải chứa dữ liệu nhạy cảm, giảm payload, giới hạn retention và kiểm soát quyền xem message.

## Message schema, validation và deserialization

Schema giúp producer và consumer thống nhất cấu trúc, nhưng schema validation không đồng nghĩa nội dung được phép về mặt nghiệp vụ. Consumer cần kiểm tra cả cấu trúc lẫn ý nghĩa.

Các trường nên được xác minh:

- Message type và schema version có được hỗ trợ không?
- Required field có tồn tại và đúng kiểu không?
- String, array, nested object và binary payload có giới hạn kích thước không?
- Enum và trạng thái có nằm trong tập giá trị hợp lệ không?
- Timestamp, currency, quantity và identifier có hợp lệ theo nghiệp vụ không?
- URL, path, object key, template hoặc command-like field có bị dùng ở sink nhạy cảm không?
- Có trường nào bị producer không tin cậy tự khai báo principal, tenant, role hoặc quyền không?
- Consumer có từ chối version không tương thích theo cách an toàn không?

Tránh deserialization không an toàn cho object tùy ý hoặc class do payload quyết định. Ưu tiên format dữ liệu có schema rõ như JSON, Avro hoặc Protobuf cùng cấu hình parser an toàn. Không bật cơ chế polymorphic type resolution rộng nếu message producer không hoàn toàn tin cậy. Kiểm tra giới hạn đệ quy, độ sâu và kích thước để tránh tiêu thụ tài nguyên bất thường.

Schema registry cũng là một phần bề mặt tấn công. Chỉ producer được phép mới nên đăng ký hoặc thay schema; consumer cần pin hoặc kiểm soát compatibility policy; thay đổi schema phải được review và audit.

## Replay, duplicate delivery và idempotency

Nhiều queue service sử dụng at-least-once delivery: message có thể được gửi lại nếu acknowledgement bị mất, consumer timeout hoặc dịch vụ retry. Một số hệ thống có deduplication hoặc exactly-once trong phạm vi nhất định, nhưng không nên giả định mọi side effect của consumer được thực hiện đúng một lần.

Nếu consumer xử lý thanh toán, gửi email, tạo tài khoản hoặc cập nhật tồn kho, duplicate delivery có thể tạo hành động lặp. Consumer nên:

- Dùng message ID hoặc business idempotency key duy nhất.
- Ghi nhận trạng thái xử lý trong kho dữ liệu có tính nhất quán phù hợp.
- Kiểm tra trạng thái trước khi thực hiện side effect.
- Thiết kế transaction hoặc outbox/inbox pattern khi cần phối hợp database và message broker.
- Xác định hành vi khi consumer crash sau side effect nhưng trước acknowledgement.
- Không dựa vào timestamp hoặc thứ tự nhận message làm bằng chứng duy nhất chống replay.

Với message nhạy cảm, có thể cần thời hạn hiệu lực, nonce hoặc chữ ký payload. Tuy nhiên, chữ ký không thay thế idempotency: một message có chữ ký hợp lệ vẫn có thể được phát lại.

## Retry, visibility timeout và poison message

Queue thường retry khi consumer không xác nhận thành công. Retry là cần thiết cho lỗi tạm thời nhưng có thể tạo vòng lặp tốn tài nguyên nếu message không thể xử lý.

- **Visibility timeout / lease:** khoảng thời gian message đang được xử lý không hiển thị cho consumer khác. Nếu xử lý lâu hơn thời hạn, message có thể xuất hiện lại.
- **Retry policy:** xác định số lần thử, khoảng cách giữa các lần và loại lỗi được retry.
- **Poison message:** message luôn làm consumer thất bại do dữ liệu sai, lỗi parser hoặc điều kiện nghiệp vụ không thể đáp ứng.
- **DLQ:** nơi chuyển message sau số lần retry hoặc điều kiện đã định.
- **Redrive:** đưa message từ DLQ trở lại queue hoặc luồng xử lý sau khi điều tra.

Các lỗi cấu hình thường gặp:

- Visibility timeout ngắn hơn thời gian xử lý thông thường, gây duplicate processing.
- Retry liên tục không có backoff, gây quá tải downstream.
- Max receive count quá cao, kéo dài vòng lặp poison message.
- DLQ không có encryption, retention hoặc quyền riêng.
- DLQ được redrive hàng loạt mà chưa sửa nguyên nhân.
- Consumer xóa message trước khi side effect được commit.
- Message bị xóa sau lỗi xử lý mà không có audit hoặc quy trình phục hồi.

Nên phân loại lỗi transient và permanent, dùng exponential backoff có giới hạn, đặt visibility/lease theo thời gian xử lý thực tế và cấu hình DLQ. Trước khi redrive, cần xác minh schema, nguyên nhân, quyền producer, tác động nghiệp vụ và khả năng duplicate.

## Ordering, partition và consumer group

Một số queue đảm bảo thứ tự trong phạm vi queue hoặc message group; stream thường phân chia dữ liệu thành partition và bảo đảm thứ tự trong từng partition thay vì toàn bộ stream. Cần hiểu phạm vi ordering thực tế.

Rủi ro gồm:

- Consumer xử lý message theo thứ tự khác với giả định nghiệp vụ.
- Nhiều consumer cùng xử lý một nhóm message gây race.
- Rebalance làm partition chuyển consumer và tiến độ commit không nhất quán.
- Message lỗi chặn các message sau trong cùng group hoặc partition.
- Key phân vùng do producer kiểm soát gây hot partition hoặc mất cân bằng tải.
- Offset hoặc checkpoint bị thay đổi khiến message được đọc lại hoặc bỏ qua.

Thiết kế consumer cần xác định thứ tự nào thật sự quan trọng, dùng partition key phù hợp và không để client tự chọn key gây tập trung tài nguyên. Nếu xử lý song song, cần bảo đảm side effect độc lập hoặc có cơ chế đồng bộ. Với event quan trọng, lưu version hoặc sequence ở domain record và từ chối cập nhật cũ hơn theo quy tắc nghiệp vụ.

## DLQ, redrive và dữ liệu sau lỗi

DLQ thường bị xem như nơi kỹ thuật để giữ message lỗi, nhưng nó có thể chứa dữ liệu nhạy cảm và payload độc hại. Quyền đọc DLQ có thể cho phép xem thông tin mà consumer bình thường không được phép truy cập; quyền redrive có thể kích hoạt lại side effect.

Cần kiểm soát:

- DLQ riêng cho service hoặc nhóm dữ liệu phù hợp.
- Encryption at rest và quyền decrypt theo nhu cầu.
- Producer/consumer role không tự động có quyền đọc hoặc purge DLQ.
- Retention ngắn nhất đáp ứng điều tra và khôi phục.
- Quy trình triage, phân loại, chỉnh sửa và redrive có owner.
- Redrive giới hạn số lượng, tốc độ và phạm vi message.
- Audit người thực hiện, thời gian, lý do và số lượng message.
- Không chỉnh sửa payload thủ công mà không có validation và bằng chứng.
- Xóa dữ liệu theo chính sách retention và yêu cầu privacy.

Trước khi redrive, cần xác minh message không còn chứa dữ liệu hết hạn, hành động đã được thực hiện hoặc yêu cầu không còn hợp lệ. Redrive không nên trở thành thao tác tự động lặp vô hạn.

## Serverless trigger và event source mapping

Queue thường kích hoạt function hoặc serverless worker. Event source mapping, subscription endpoint hoặc trigger configuration quyết định cách message được chuyển đến runtime.

Các điểm cần kiểm kê:

- Function identity và execution role.
- Quyền đọc queue, delete/acknowledge và truy cập downstream.
- Batch size, concurrency, retry và failure destination.
- Cách xử lý partial batch failure.
- Trigger có thể được bật/tắt hoặc gắn vào queue bởi principal nào?
- Function có thể được invoke trực tiếp ngoài queue không?
- Secret, environment variable và network egress của runtime.
- Log, trace và payload có bị ghi đầy đủ không?

Nếu function xử lý batch, một message lỗi có thể ảnh hưởng cả batch tùy cơ chế partial failure. Cần hiểu hành vi của nền tảng và xác minh message thành công không bị xử lý lặp không cần thiết. Giới hạn concurrency để tránh một queue làm quá tải database hoặc API downstream.

## Cloud control plane, cấu hình và shared responsibility

Managed queue giảm gánh nặng vận hành broker nhưng không loại bỏ trách nhiệm bảo mật của khách hàng. Nhà cung cấp thường chịu trách nhiệm cho hạ tầng dịch vụ theo mô hình của họ; tổ chức vẫn cần cấu hình đúng quyền, network, encryption, data retention, producer, consumer, schema và monitoring.

Các cấu hình control plane cần review:

- Public access hoặc resource policy mở cho principal ngoài dự kiến.
- Queue/topic không có encryption hoặc key policy quá rộng.
- Retention, message size, visibility, retry và DLQ không phù hợp.
- Cross-account subscription hoặc publish không rõ owner.
- Logging/audit chưa bật hoặc không giữ đủ thời gian.
- Endpoint và network access vượt nhu cầu.
- Consumer role có quyền cloud rộng.
- Schema registry cho phép mọi producer thay đổi schema.
- Queue cũ không còn consumer nhưng vẫn nhận dữ liệu.
- Quota và concurrency không giới hạn gây tác động chi phí hoặc downstream.

Quản lý cấu hình bằng IaC giúp review và phát hiện drift. Tuy nhiên, cần đối chiếu trạng thái thực tế của cloud với source IaC vì thao tác console hoặc automation khác có thể thay đổi policy sau triển khai.

## Các đường tấn công thường gặp qua queue service

| Đường tấn công | Điều kiện làm tăng rủi ro | Kiểm soát |
|---|---|---|
| Unauthorized publish | Resource policy hoặc IAM cho phép principal rộng | Producer identity riêng, send-only và policy theo resource |
| Unauthorized consume | Receive/read quyền quá rộng hoặc public access | Consumer role riêng, giới hạn resource và audit |
| Message injection | Consumer tin payload và thực hiện side effect | Schema validation, business authorization và allowlist |
| Cross-tenant processing | Queue dùng chung, tenant trong payload được tin | Tách queue hoặc kiểm tra tenant/object ở consumer |
| Replay / duplicate side effect | At-least-once delivery hoặc redrive không kiểm soát | Idempotency key, transaction và replay policy |
| Poison message / resource exhaustion | Message lớn, parser tốn CPU hoặc retry vô hạn | Payload limit, timeout, backoff, DLQ và concurrency cap |
| DLQ data exposure | Quyền đọc DLQ quá rộng hoặc retention dài | Encryption, role riêng, retention và audit |
| DLQ redrive abuse | Người vận hành hoặc automation redrive không kiểm tra | Approval, rate limit, validation và audit |
| Control-plane takeover | Quyền sửa policy, subscription hoặc key quá rộng | Tách admin role, MFA, approval và audit |
| Key misuse | Producer/consumer có quyền quản trị hoặc decrypt quá rộng | KMS policy tối thiểu, tách key admin và data access |
| Lateral movement | Consumer có quyền downstream vượt nhiệm vụ | Workload identity riêng, least privilege và egress restriction |
| Event source abuse | Trigger gắn vào function có quyền lớn hoặc concurrency không giới hạn | Review mapping, execution role, concurrency và downstream limits |

## Thiết kế Queue service inventory

Mỗi queue/topic/broker nên có bản ghi gắn với luồng nghiệp vụ, identity và cấu hình cloud.

| Trường | Nội dung cần ghi |
|---|---|
| Resource ID | Định danh ổn định của queue/topic/stream/broker |
| Provider / account / region | Nhà cung cấp, account/project/subscription và region |
| Environment | Development, staging, production hoặc môi trường khác |
| Resource type | Queue, topic, subscription, stream, broker hoặc DLQ |
| Purpose / data classification | Mục đích, loại message và mức nhạy cảm |
| Owner | Nhóm nghiệp vụ, platform và vận hành |
| Producers | Workload, partner và principal có quyền send/publish |
| Consumers | Workload, function, group và principal có quyền receive |
| IAM / resource policy | Actions, resources, conditions, cross-account và public access |
| Network exposure | Public/private endpoint, subnet, security group, egress và TLS |
| Encryption | In-transit, at-rest, key ID/reference, key policy và rotation |
| Schema / version | Message schema, registry, compatibility và owner |
| Delivery semantics | At-most-once/at-least-once, ordering, partition và deduplication |
| Retry / visibility | Timeout, backoff, max attempts và acknowledgement |
| DLQ / redrive | DLQ resource, retention, access và quy trình redrive |
| Retention / limits | Message retention, size, throughput, quota và concurrency |
| Triggers / mappings | Function, event source mapping, subscription endpoint |
| Logging / monitoring | Audit, metrics, traces, alert và retention |
| Lifecycle | Proposed, active, deprecated, draining hoặc retired |
| Evidence / last verified | IaC, policy export, test, traffic và ngày xác minh |

Không lưu message payload, access key, token, private key hoặc secret vào inventory. Dùng tham chiếu đến secret manager và key management service. Với queue dùng chung, cần ghi quyền và tenant isolation ở mức consumer/operation, không chỉ ghi tên queue.

## Quy trình khám phá và đánh giá Queue service

### 1. Xác định phạm vi cloud

Liệt kê provider, account/project/subscription, region, environment, VPC/VNet, cluster và nhóm service thuộc phạm vi. Xác định nguồn cấu hình được phép xem, owner và môi trường thử nghiệm. Bao gồm queue, topic, stream, broker, subscription, DLQ và schema registry.

### 2. Khám phá tài nguyên và endpoint

Đối chiếu cloud inventory, service catalog, IaC, console/API export, DNS, private endpoint, broker listener và event source mapping. Tìm tài nguyên không có owner, không còn consumer, public exposure hoặc khác biệt giữa cấu hình khai báo và trạng thái thực tế.

### 3. Lập bản đồ producer và consumer

Với mỗi resource, ghi principal, workload, account, purpose, data classification, upstream và downstream. Dùng code, deployment manifest, queue policy và telemetry để xác minh producer/consumer thực tế. Không suy ra caller chỉ từ tên queue.

### 4. Kiểm tra IAM và resource policy

Đánh giá send, receive, delete, purge, create, subscribe, manage, key usage và DLQ actions. Xác minh cross-account, public access, wildcard và điều kiện policy. Tách control plane khỏi data plane và xác định role riêng cho từng workload.

### 5. Kiểm tra network và encryption

Xác minh endpoint, TLS, private connectivity, egress, broker listener và security group. Kiểm tra encryption at rest, key policy, grant, rotation và khả năng đọc message cũ. Đảm bảo log/export/DLQ cũng được bảo vệ.

### 6. Đánh giá message contract và consumer behavior

Kiểm tra schema, version, payload limit, deserialization, business validation, tenant/object authorization, idempotency, retry, visibility, ordering và concurrency. Xác định message có thể kích hoạt URL fetch, file access, command, payment hoặc thao tác đặc quyền nào.

### 7. Kiểm tra DLQ, trigger và monitoring

Xác minh DLQ access, retention, redrive, event source mapping, partial batch failure, concurrency và downstream limits. Kiểm tra audit control-plane, producer/consumer metrics, cảnh báo backlog, poison message, unauthorized access và thay đổi policy.

### 8. Ghi nhận, ưu tiên và cập nhật inventory

Ghi resource, owner, producers, consumers, identity, policy, network, encryption, schema, delivery semantics, DLQ, evidence và mức ưu tiên. Theo dõi remediation, xác minh lại trạng thái cloud và cập nhật khi thêm producer, consumer, subscription hoặc thay đổi policy.

## Ví dụ: xử lý đơn hàng bất đồng bộ

Một ứng dụng thương mại điện tử nhận đơn qua public API. API xác thực người dùng, ghi order record và gửi message chứa order ID cùng event type vào queue. Order worker nhận message, đọc order từ database, kiểm tra trạng thái và quyền nghiệp vụ, giữ hàng qua Inventory API rồi gửi yêu cầu thanh toán qua Payment service. Nếu xử lý thất bại nhiều lần, message được chuyển đến DLQ.

| Thành phần | Quyền và kiểm soát cần có |
|---|---|
| Public API / producer | Chỉ publish event order đã được xác thực; không cho client gửi trực tiếp vào queue |
| Order queue | Resource policy chỉ cho producer và consumer đã khai báo |
| Order worker | Receive/delete trên queue cụ thể; quyền database và downstream đúng nghiệp vụ |
| Inventory API | Workload identity riêng; scope reserve theo tenant/warehouse |
| Payment service | Credential và operation riêng; idempotency theo payment reference |
| DLQ | Encryption, retention, role điều tra riêng và redrive có approval |
| KMS | Key policy tách quyền quản trị key với quyền sử dụng message |
| Monitoring | Backlog, age, retry, DLQ count, unauthorized publish/consume và latency |

Consumer không nên tin trạng thái order hoặc số tiền do message tự khai báo nếu database là nguồn dữ liệu chuẩn. Message nên chứa ID và event metadata tối thiểu; worker tra cứu bản ghi, kiểm tra trạng thái hiện tại và thực hiện side effect với idempotency key. Nếu message bị gửi lại sau khi thanh toán đã hoàn tất, worker phải nhận ra giao dịch đã xử lý và không tạo charge thứ hai.

### Tình huống cần xác minh

| Tình huống | Kết quả mong đợi |
|---|---|
| Producer hợp lệ gửi event đúng schema | Queue nhận message và audit được ghi |
| Principal không có quyền publish | Request bị từ chối |
| Workload khác cố nhận message | Bị từ chối theo IAM/resource policy |
| Payload có order ID thuộc tenant khác | Consumer từ chối theo authorization nghiệp vụ |
| Message được giao lại | Idempotency ngăn side effect lặp |
| Message không thể xử lý | Retry có giới hạn rồi chuyển DLQ |
| Operator redrive DLQ | Có quyền riêng, giới hạn tốc độ, approval/audit và kiểm tra trước |
| Key bị thu hồi hoặc policy thay đổi | Hành vi truy cập bị giới hạn và có cảnh báo |

## Ưu tiên rủi ro Queue service

Các yếu tố nên dùng khi xếp hạng:

- Queue chứa dữ liệu cá nhân, thanh toán, danh tính hoặc thông tin bí mật.
- Producer/consumer có quyền rộng hoặc credential dùng chung.
- Resource policy cho phép public hoặc cross-account không rõ owner.
- Consumer có thể gọi API quản trị, thực thi lệnh, tải URL hoặc truy cập dữ liệu rộng.
- DLQ có dữ liệu nhạy cảm nhưng retention và quyền truy cập không được kiểm soát.
- Retry/visibility/concurrency có thể gây duplicate side effect hoặc quá tải downstream.
- Encryption key và resource policy do cùng một principal quản trị không có separation of duties.
- Không có audit, schema, idempotency hoặc owner.
- Queue cũ vẫn hoạt động hoặc subscription trỏ đến endpoint không còn được quản lý.

| Mức ưu tiên | Dấu hiệu gợi ý | Hành động |
|---|---|---|
| Khẩn cấp | Public/unknown principal có thể đọc hoặc publish vào queue nhạy cảm; consumer có quyền đặc quyền và thực thi payload | Hạn chế quyền theo quy trình ứng phó, thu hồi credential và xác minh dữ liệu/tác động |
| Cao | IAM rộng, consumer thiếu validation/authorization, DLQ lộ dữ liệu hoặc replay gây side effect | Thu hẹp policy, sửa consumer và kiểm soát DLQ/redrive |
| Trung bình | Encryption, logging, schema, quota hoặc lifecycle chưa đầy đủ | Bổ sung kiểm soát theo kế hoạch và xác minh sau thay đổi |
| Thấp | Producer/consumer rõ, quyền tối thiểu, payload được xác minh, retry/DLQ và monitoring đầy đủ | Duy trì rà soát định kỳ |

Đây là khung tham khảo. Mức ưu tiên thực tế cần dựa trên loại dữ liệu, khả năng tiếp cận, quyền hiệu lực, downstream dependency và bằng chứng khai thác được xác minh.

## Kiểm thử Queue service trong phạm vi được phép

Kiểm thử cần xác định rõ cloud account, region, resource, producer, consumer, operation, thời gian và dữ liệu thử nghiệm. Dùng queue riêng hoặc namespace thử nghiệm nếu có thể. Không gửi payload phá hoại vào queue production hoặc redrive message thật khi chưa có phê duyệt.

Các trường hợp kiểm tra:

- Principal không được cấp quyền không thể send, receive, delete, purge hoặc manage.
- Producer chỉ publish vào queue/topic đã chỉ định.
- Consumer chỉ đọc queue/subscription cần thiết và không thể đọc DLQ ngoài quyền.
- Resource policy không mở public hoặc cross-account ngoài mục đích.
- Private endpoint và network policy giới hạn caller theo thiết kế.
- TLS được yêu cầu và certificate/hostname được xác minh.
- Encryption at rest và key policy cho phép đúng producer/consumer cần thiết.
- Payload thiếu field, sai schema, version lạ hoặc quá lớn bị xử lý an toàn.
- Consumer kiểm tra tenant, owner, trạng thái và quyền trên resource.
- Duplicate delivery và replay không lặp side effect.
- Retry, visibility timeout, backoff và DLQ hoạt động đúng theo chính sách.
- Redrive yêu cầu role phù hợp, có audit và giới hạn số lượng/tốc độ.
- Consumer concurrency không làm quá tải downstream.
- Serverless trigger chỉ dùng execution role và mapping đã phê duyệt.
- Logs/metrics không chứa token, secret hoặc payload nhạy cảm không cần thiết.
- Thay đổi control plane được ghi audit và cảnh báo.

Ghi expected result, actual result, resource ID, principal, request/correlation ID, thời điểm, bằng chứng tối thiểu và giới hạn. Nếu kiểm thử phát hiện quyền đọc dữ liệu thật ngoài phạm vi, dừng và báo theo quy trình ứng phó.

## Duy trì Queue inventory theo vòng đời

Queue surface thay đổi khi ứng dụng thêm event, producer, consumer, subscription, region hoặc serverless trigger. Cần cập nhật inventory khi:

- Tạo, đổi tên, xóa hoặc chuyển queue/topic/stream/broker.
- Thêm hoặc gỡ producer, consumer, consumer group hoặc subscription.
- Thay IAM, resource policy, cross-account access hoặc public exposure.
- Thay endpoint, network rule, TLS, encryption key hoặc key grant.
- Thay schema, version, serialization hoặc compatibility policy.
- Thay retry, visibility, retention, ordering, deduplication hoặc DLQ.
- Thay event source mapping, batch size, concurrency hoặc execution role.
- Thay downstream service, dữ liệu hoặc business operation được kích hoạt.
- Phát hiện message replay, poison message, unauthorized publish/consume hoặc DLQ exposure.

Thay đổi nên đi qua review trong IaC hoặc change management. Sau khi ngừng queue, cần xác minh producer không còn gửi, consumer không còn phụ thuộc, subscription và trigger đã được gỡ, message còn lại được xử lý theo retention, quyền IAM bị thu hồi và key được giữ hoặc xóa theo chính sách dữ liệu.

Các chỉ số hữu ích gồm tỷ lệ queue có owner, tỷ lệ producer/consumer có identity riêng, số resource policy public hoặc cross-account chưa xác minh, số consumer có quyền quá rộng, tỷ lệ queue mã hóa, số queue không có DLQ khi cần, số message trong DLQ, tuổi message lớn nhất, retry rate, duplicate rate và thời gian thu hồi quyền sau sự cố.

## Những nhầm lẫn thường gặp

- **Queue nằm trong cloud nên mặc nhiên an toàn.** Managed service bảo vệ hạ tầng theo mô hình nhà cung cấp; cấu hình quyền, message, consumer và dữ liệu vẫn thuộc trách nhiệm tổ chức.
- **Chỉ workload nội bộ mới gửi message.** API, đối tác, webhook, pipeline và dữ liệu lưu trữ có thể là nguồn không tin cậy.
- **Message đã vào queue thì đáng tin.** Queue không tự xác minh business authorization hoặc ý nghĩa payload.
- **Producer có quyền gửi thì cần quyền quản trị queue.** Send/publish và control-plane permissions là các quyền khác nhau.
- **Consumer chỉ cần quyền receive.** Nó có thể cần delete/acknowledge, nhưng không mặc nhiên cần purge, manage hoặc quyền cloud rộng.
- **Private endpoint thay thế IAM.** Private connectivity giới hạn đường mạng, không xác minh principal hoặc operation.
- **Encryption at rest bảo vệ mọi nơi có message.** DLQ, log, trace, export và consumer output cũng cần kiểm soát.
- **Exactly-once delivery loại bỏ duplicate.** Phạm vi bảo đảm có giới hạn; consumer vẫn cần idempotency cho side effect.
- **DLQ chỉ là nơi giữ lỗi kỹ thuật.** DLQ có thể chứa dữ liệu nhạy cảm và quyền redrive có thể kích hoạt hành động nghiệp vụ.
- **Retry nhiều lần luôn tăng độ tin cậy.** Retry không giới hạn có thể tạo poison loop và làm quá tải downstream.
- **Schema hợp lệ nghĩa là hành động hợp lệ.** Consumer vẫn phải xác minh quyền, tenant, trạng thái và business rule.
- **Không thấy message nghĩa là queue không còn được dùng.** Tác vụ định kỳ hoặc consumer hiếm cần được owner xác nhận trước khi ngừng.

## Tự kiểm tra

1. Phân biệt queue, topic, subscription, stream và DLQ.
2. Control plane khác data plane của queue service ở những quyền nào?
3. Vì sao producer và consumer cần workload identity riêng?
4. Vì sao message trong queue vẫn phải được xem là dữ liệu đầu vào không tin cậy?
5. At-least-once delivery tạo rủi ro duplicate side effect như thế nào và idempotency giải quyết ra sao?
6. Visibility timeout, retry policy và DLQ cần phối hợp như thế nào?
7. Encryption at rest không bảo vệ những vị trí nào khác có thể chứa message?
8. Những trường nào cần có trong Queue service inventory?
9. Vì sao private endpoint không thay thế IAM và authorization?
10. Những thay đổi nào cần kích hoạt rà soát lại queue, producer, consumer và subscription?

## Kết luận

Queue service là thành phần trung gian quan trọng trong cloud architecture và đồng thời là ranh giới tin cậy của dữ liệu bất đồng bộ. Quản lý bề mặt tấn công cần kiểm kê queue/topic, producer, consumer, subscription, identity, IAM/resource policy, network, encryption, schema, retry, DLQ và downstream action. Tách control plane khỏi data plane, cấp quyền tối thiểu, xác minh payload tại consumer, xử lý duplicate bằng idempotency, bảo vệ DLQ và giám sát thay đổi giúp giảm nguy cơ message injection, replay, lộ dữ liệu và lateral movement. Khi inventory được đối soát với cấu hình cloud và traffic thực tế qua vòng đời, tổ chức có thể giới hạn rõ ai được gửi, nhận, quản trị và kích hoạt hành động thông qua từng queue.
