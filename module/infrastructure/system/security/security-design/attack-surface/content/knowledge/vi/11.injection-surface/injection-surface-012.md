# Injection through message broker

Message broker là thành phần trung gian nhận, lưu tạm, định tuyến và phân phối thông điệp giữa producer và consumer. Các hệ thống thường dùng broker để tách rời dịch vụ, xử lý tác vụ nền, đồng bộ dữ liệu và tích hợp với đối tác. Ví dụ gồm Kafka, RabbitMQ, ActiveMQ, các nền tảng AMQP, MQTT broker và dịch vụ hàng đợi được quản lý trên cloud.

Injection through message broker là nhóm rủi ro xuất hiện khi dữ liệu không tin cậy đi qua broker rồi được diễn giải như cú pháp, lệnh, bộ lọc hoặc cấu trúc điều khiển ở broker hay hệ thống nhận. Bản thân broker thường chỉ vận chuyển payload theo giao thức và cấu hình; nhiều lỗi injection thực tế xảy ra khi producer tạo routing metadata không an toàn, broker áp dụng selector hoặc plugin, hoặc consumer dùng nội dung thông điệp để ghép truy vấn, câu lệnh, đường dẫn hay template.

Một thông điệp có thể đến từ ứng dụng nội bộ, thiết bị IoT, đối tác, webhook gateway, tác vụ nhập dữ liệu hoặc một consumer khác. Việc thông điệp nằm trong queue nội bộ không chứng minh dữ liệu đáng tin cậy. Nếu producer bị xâm nhập hoặc một tài khoản có quyền publish quá rộng, payload độc hại có thể được chuyển tới nhiều consumer và lan truyền qua hệ thống.

Bài học này hướng dẫn cách nhận diện injection surface trong luồng message broker, phân biệt lỗi ở routing và selector với lỗi ở consumer, thiết kế message contract an toàn, xác thực producer, kiểm soát quyền publish/subscribe, xử lý serialization, bảo vệ sink downstream và kiểm thử trong phạm vi được phê duyệt.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Mô tả luồng dữ liệu qua producer, broker, topic/queue và consumer.
- Phân biệt injection vào routing metadata, selector, header, payload và hệ thống downstream.
- Nhận diện dữ liệu không tin cậy trong event, message key, topic, routing key và reply-to.
- Thiết kế message schema có kiểu dữ liệu, version và quy tắc xác thực rõ ràng.
- Xác thực producer, giới hạn quyền publish/subscribe và cô lập tenant.
- Ngăn payload điều khiển truy vấn SQL/NoSQL, lệnh hệ điều hành, template, LDAP hoặc đường dẫn.
- Giảm rủi ro deserialization không an toàn và dynamic type resolution.
- Xử lý retry, duplicate delivery, dead-letter queue và idempotency.
- Thiết lập logging, monitoring và kiểm thử message broker injection có kiểm soát.

## 1. Message broker trong kiến trúc ứng dụng

Message broker nhận message từ producer và chuyển message tới consumer theo mô hình queue, topic, exchange hoặc subscription. Broker giúp dịch vụ hoạt động độc lập về thời gian và tải, nhưng cũng tạo thêm ranh giới tin cậy và điểm đưa dữ liệu vào hệ thống.

Một luồng xử lý điển hình:

1. Producer nhận sự kiện từ người dùng, API, thiết bị hoặc hệ thống nguồn.
2. Producer xác thực dữ liệu và tạo message theo contract.
3. Producer xác thực với broker bằng credential hoặc workload identity.
4. Broker kiểm tra quyền publish, lưu hoặc định tuyến message.
5. Consumer có quyền subscribe nhận message.
6. Consumer parse, validate và áp dụng quy tắc nghiệp vụ.
7. Consumer gọi database, filesystem, API, template engine hoặc hệ thống khác.
8. Consumer xác nhận xử lý hoặc chuyển message sang retry/dead-letter flow.
9. Hệ thống ghi audit và metrics cho toàn bộ quá trình.

~~~mermaid
flowchart LR
    U[User, API, device, partner] --> P[Producer service]
    P --> V[Schema and semantic validation]
    V -->|Valid message| B[Message broker]
    V -->|Invalid| R[Reject and audit]
    B --> Q[Topic, queue or exchange]
    Q --> C[Consumer]
    C --> D[Parse and validate again]
    D -->|Valid| S[Business logic and safe sinks]
    D -->|Invalid| DLQ[Quarantine or dead-letter]
    S --> DB[(Database)]
    S --> API[Downstream API]
    S --> FS[File or object storage]
    B --> M[Broker audit and metrics]
    C --> M
~~~

Producer validation giúp phát hiện dữ liệu sai sớm, nhưng consumer vẫn phải xác minh lại vì broker có thể nhận message từ nhiều producer, dữ liệu có thể được replay hoặc thay đổi trong một hệ thống trung gian, và contract có thể thay đổi theo thời gian.

### 1.1. Các thành phần và ranh giới tin cậy

| Thành phần | Vai trò | Câu hỏi bảo mật |
|---|---|---|
| Producer | Tạo và publish message | Danh tính producer có được xác minh và quyền publish có giới hạn không? |
| Broker listener/endpoint | Tiếp nhận kết nối và giao thức | TLS, authentication và quota có được áp dụng không? |
| Topic/queue/exchange | Phân vùng và định tuyến message | Ai được publish, subscribe, bind hoặc tạo tài nguyên? |
| Routing layer | Chọn đích dựa trên topic, key hoặc binding | Input có thể làm message đi tới consumer ngoài dự kiến không? |
| Header/metadata | Mang loại message, tenant, correlation và delivery data | Consumer có tin metadata do producer tự đặt không? |
| Schema/serialization | Biểu diễn và parse payload | Có cho phép type hoặc class tùy ý được khởi tạo không? |
| Consumer | Xử lý nghiệp vụ | Payload có được validate và encode theo sink không? |
| Retry/DLQ | Xử lý lỗi và message độc | Message có thể lặp vô hạn hoặc làm lộ dữ liệu không? |
| Broker admin plane | Quản lý user, policy, plugin và binding | Quyền quản trị có được tách biệt và audit không? |

Ranh giới tin cậy không kết thúc ở broker. Mỗi consumer tạo ra một ranh giới mới khi diễn giải payload hoặc đưa dữ liệu vào hệ thống khác. Một event hợp lệ về mặt schema vẫn có thể chứa giá trị gây hại nếu consumer dùng nó trong ngữ cảnh cú pháp mà không xử lý đúng cách.

## 2. Injection through message broker là gì?

Đây là tên gọi cho một nhóm lỗi có chung đặc điểm: dữ liệu đi qua luồng message được diễn giải như cú pháp hoặc điều khiển luồng xử lý ở một thành phần phía sau. Nó không phải một lỗi giao thức duy nhất và không có một payload chung áp dụng cho mọi broker.

Có thể chia thành các nhóm:

| Nhóm | Điểm xảy ra | Ví dụ rủi ro |
|---|---|---|
| Routing/topic injection | Topic, routing key, queue name hoặc subscription filter | Message được định tuyến tới consumer không dự kiến |
| Selector/filter injection | Message selector, broker rule hoặc plugin filter | Input thay đổi điều kiện chọn message |
| Header/metadata injection | Type, tenant, reply-to, content-type hoặc custom header | Consumer chọn sai handler, tenant hoặc đích phản hồi |
| Payload-to-sink injection | Consumer dùng payload trong truy vấn hoặc lệnh | SQL, NoSQL, shell, LDAP, template hoặc path injection |
| Deserialization injection | Parser khởi tạo object hoặc type theo dữ liệu message | Khởi tạo class ngoài allowlist hoặc thực thi gadget chain |
| Protocol/parser abuse | Dữ liệu giao thức hoặc frame không hợp lệ | Lỗi parser, resource exhaustion hoặc xử lý sai ranh giới |
| Admin/configuration injection | API quản trị, plugin, binding hoặc policy | Cấu hình động bị thay đổi ngoài quyền dự kiến |

Cần xác định chính xác thành phần nào diễn giải dữ liệu. Broker có thể chỉ chuyển tiếp payload opaque, trong khi consumer mới là nơi payload được ghép vào SQL hoặc shell command. Ngược lại, một broker có selector, rule engine hoặc plugin có thể diễn giải metadata ngay tại lớp định tuyến.

## 3. Threat model và nguồn dữ liệu không tin cậy

Không nên mặc định mọi message nội bộ đều đáng tin. Dữ liệu có thể đến từ:

- Người dùng thông qua API hoặc giao diện.
- Đối tác gửi webhook hoặc event.
- Thiết bị IoT và client ngoài tổ chức.
- Tác vụ import CSV, file hoặc dữ liệu từ SaaS.
- Producer nội bộ có lỗi hoặc bị xâm nhập.
- Consumer khác chuyển tiếp message mà không giữ nguyên nguồn gốc.
- Retry, replay hoặc dead-letter redrive.
- Tài khoản service có quyền publish quá rộng.
- Công cụ quản trị hoặc pipeline triển khai.

### 3.1. Tài sản cần bảo vệ

- Nội dung message, thông tin cá nhân và dữ liệu nghiệp vụ.
- Topic, queue, exchange, subscription và binding.
- Danh tính producer/consumer và credential kết nối.
- Schema registry, serializer, deserializer và plugin.
- Database, filesystem, API và hệ thống nhận dữ liệu.
- Quyền tenant, role và trạng thái nghiệp vụ.
- Message ordering, delivery guarantees và tính toàn vẹn sự kiện.
- Audit log, DLQ và dữ liệu lưu tạm.

### 3.2. Các câu hỏi threat modeling

Với mỗi luồng, hãy xác định:

1. Ai có thể publish message?
2. Producer được phép publish tới topic, queue hoặc exchange nào?
3. Ai có thể subscribe hoặc bind tới nguồn dữ liệu đó?
4. Có thể tạo topic, queue, binding hoặc selector động không?
5. Những header nào được broker tạo và header nào do producer cung cấp?
6. Consumer diễn giải payload theo định dạng hoặc ngôn ngữ nào?
7. Payload được đưa vào sink nào và có thể tạo side effect gì?
8. Message có thể được retry, replay, redrive hoặc xử lý đồng thời không?
9. Tenant và principal được xác định từ đâu?
10. Có thể truy vết message từ producer tới mọi consumer không?

## 4. Routing key, topic và queue injection

Routing metadata có thể quyết định message đi tới consumer nào. Nếu producer cho phép client điều khiển tự do topic, routing key, queue name hoặc subscription filter, dữ liệu đầu vào có thể thay đổi phạm vi phân phối.

### 4.1. RabbitMQ và AMQP topic exchange

Trong RabbitMQ topic exchange, routing key thường gồm các từ phân tách bằng dấu chấm. Binding pattern có thể dùng dấu sao để khớp một từ và dấu thăng để khớp không hoặc nhiều từ. Nếu producer được phép tạo routing key tùy ý và binding được cấu hình quá rộng, message có thể tới nhiều queue hơn dự kiến.

Ví dụ minh họa:

~~~text
orders.created
orders.eu.created
orders.internal.audit
~~~

Không nên dùng giá trị từ request làm routing key mà không ánh xạ qua danh sách sự kiện được phép. Producer chỉ nên chọn các event type và namespace đã được định nghĩa. Binding cần được rà soát để không vô tình subscribe cả namespace nhạy cảm.

### 4.2. Kafka topic và message key

Trong Kafka, producer gửi record tới một topic được chỉ định; record key thường ảnh hưởng tới partitioning và thứ tự theo key, không tự chọn topic đích. Vì vậy, cần phân biệt quyền chọn topic với dữ liệu key.

Nếu topic được lấy trực tiếp từ input, producer có thể ghi vào topic ngoài phạm vi nếu ACL cho phép. Nếu message key do client kiểm soát, dữ liệu đó có thể ảnh hưởng tới phân vùng, tính thứ tự hoặc phân phối tải. Consumer không nên xem key là bằng chứng danh tính hoặc tenant nếu chưa được xác minh.

### 4.3. MQTT topic và subscription filter

Trong MQTT, topic name dùng cho publish không chứa wildcard; wildcard + và # được dùng trong topic filter của subscription. Một subscription filter quá rộng có thể khiến client nhận message từ nhiều nhánh topic. Không tạo subscription filter từ input không tin cậy nếu chưa kiểm tra namespace và quyền.

ACL cần ràng buộc client identity với topic prefix được phép publish hoặc subscribe. Không dựa vào việc client tự gửi tenant name trong topic để cấp quyền tenant.

### 4.4. Queue name và namespace

Tên queue thường là cấu hình hoặc tài nguyên được quản lý. Nếu API cho người dùng tạo queue hoặc chọn queue bằng chuỗi tùy ý, họ có thể truy cập luồng dữ liệu khác hoặc tạo lượng lớn tài nguyên.

Biện pháp:

- Dùng allowlist event type, topic và queue.
- Tách namespace theo ứng dụng, môi trường và tenant khi phù hợp.
- Không cho client tự chọn tài nguyên broker tùy ý.
- Giới hạn quyền tạo, xóa, bind và cấu hình queue.
- Đặt quota cho số queue, binding và subscription.
- Kiểm tra routing thực tế bằng test message không nhạy cảm.

## 5. Selector và filter injection

Một số nền tảng cho phép chọn message bằng selector hoặc biểu thức lọc. Nếu selector được tạo bằng cách nối chuỗi từ dữ liệu người dùng, input có thể làm thay đổi biểu thức.

### 5.1. JMS message selector

JMS selector dùng biểu thức có cú pháp gần với một phần điều kiện SQL-92 để chọn message dựa trên header và property. Selector thường được cấu hình khi consumer tạo consumer hoặc subscription.

Không ghép giá trị người dùng trực tiếp vào selector. API selector chuẩn không cung cấp cơ chế bind parameter phổ quát giống prepared statement SQL. Vì vậy, ưu tiên selector cố định trong mã nguồn hoặc builder chuyên biệt có xử lý literal theo grammar selector. Nếu cần lọc theo giá trị động, cân nhắc lấy message theo subscription hẹp rồi kiểm tra điều kiện nghiệp vụ ở consumer.

### 5.2. Broker rule và plugin filter

Một số broker hoặc dịch vụ quản lý hỗ trợ rule, transformation, header matching, SQL-like filter hoặc plugin. Cần phân loại rõ biểu thức nào là cấu hình quản trị và biểu thức nào được tạo từ request.

- Chỉ quản trị viên hoặc pipeline được ủy quyền mới được thay đổi rule.
- Không đưa input người dùng vào expression hoặc script.
- Dùng allowlist field và operator.
- Kiểm tra version, quyền và nguồn triển khai của plugin.
- Audit thay đổi selector, binding, policy và routing rule.
- Giới hạn quyền thực thi của plugin và script runtime.

Không phải mọi broker đều dùng cùng ngôn ngữ selector. Hãy xác minh grammar và hành vi của sản phẩm cụ thể trước khi thiết kế encoder.

## 6. Header và metadata injection

Message header có thể ảnh hưởng đến cách consumer xử lý dữ liệu. Một số trường do broker hoặc giao thức quản lý, một số trường do producer tự đặt. Không được mặc định mọi header đều đáng tin chỉ vì chúng nằm trong message envelope.

Các trường cần xem xét:

| Header/metadata | Tác động có thể có | Kiểm soát |
|---|---|---|
| Content-Type | Chọn parser hoặc deserializer | Allowlist MIME/type được hỗ trợ |
| Message-Type | Chọn handler hoặc class | Ánh xạ enum sang handler cố định |
| Tenant-ID | Chọn phạm vi dữ liệu | Xác minh từ danh tính producer hoặc chữ ký đáng tin |
| Reply-To | Chọn nơi gửi response | Allowlist endpoint/queue và ngăn SSRF |
| Correlation-ID | Liên kết log và trace | Giới hạn độ dài, chuẩn hóa và tránh log injection |
| Priority | Ảnh hưởng lịch xử lý | Giới hạn miền giá trị và quyền đặt |
| Expiration/TTL | Điều khiển thời gian sống | Áp dụng giới hạn server-side |
| Delivery mode | Ảnh hưởng độ bền | Chỉ cho phép cấu hình phù hợp |
| Custom properties | Có thể điều khiển nhánh nghiệp vụ | Schema, allowlist và validation |

### 6.1. Không tin header để cấp quyền

Một message có trường tenant_id hoặc user_role không chứng minh producer được phép đại diện tenant hoặc role đó. Consumer cần lấy danh tính producer từ broker authentication context hoặc một cơ chế xác thực thông điệp đáng tin cậy, sau đó kiểm tra quyền publish trên event và tenant.

Nếu broker hoặc gateway thêm header danh tính, bảo đảm producer không thể ghi đè trường đó. Dùng namespace header được bảo vệ hoặc envelope có chữ ký; không dùng một header do client tự đặt làm nguồn thẩm quyền duy nhất.

### 6.2. Reply-To và nguy cơ chuyển tiếp

Nếu consumer gửi response tới địa chỉ reply-to do message cung cấp, kẻ gửi có thể khiến consumer gửi dữ liệu tới host, queue hoặc endpoint không mong muốn. Đây có thể dẫn tới rò rỉ dữ liệu, SSRF hoặc truy cập tài nguyên ngoài phạm vi.

Ánh xạ correlation/request ID sang response destination đã đăng ký ở server. Nếu reply-to động là yêu cầu bắt buộc, xác minh scheme, host, namespace, quyền và tenant trước khi gửi; không cho phép endpoint tùy ý.

## 7. Payload injection ở consumer

Broker thường không hiểu ý nghĩa nghiệp vụ của payload. Consumer là nơi message được parse và chuyển thành hành động. Do đó, payload phải được xem là dữ liệu không tin cậy cho tới khi xác minh schema, nguồn và ngữ nghĩa.

Một payload có thể hợp lệ JSON nhưng vẫn chứa chuỗi độc hại khi được đưa vào SQL, shell, HTML, template, LDAP filter hoặc đường dẫn. Schema validation kiểm tra hình dạng dữ liệu; nó không tự bảo đảm dữ liệu an toàn trong mọi sink.

### 7.1. SQL injection

Không nối giá trị message vào SQL string. Dùng parameterized query hoặc ORM binding. Tên bảng, tên cột và sort direction thường không thể bind như giá trị; nếu cần lựa chọn động, ánh xạ từ enum allowlist sang identifier cố định.

Ví dụ thiết kế:

~~~sql
SELECT id, status
FROM orders
WHERE external_reference = ?
~~~

Giá trị message được truyền qua parameter binding. Không tạo câu SQL bằng cách nối chuỗi payload.

### 7.2. NoSQL injection

Một message JSON có thể chứa object thay vì chuỗi đơn giản. Nếu consumer đưa trực tiếp object vào MongoDB query hoặc bộ lọc, dữ liệu có thể được hiểu như operator hoặc cấu trúc query.

- Xác định kiểu dữ liệu cho từng field.
- Chỉ nhận giá trị scalar khi nghiệp vụ yêu cầu scalar.
- Xây dựng query bằng API có kiểu.
- Không cho payload định nghĩa operator hoặc biểu thức query.
- Allowlist các field có thể lọc và sort.
- Kiểm tra schema và ngữ nghĩa ở consumer.

### 7.3. Command và shell injection

Không truyền dữ liệu message vào shell command bằng nối chuỗi. Nếu cần gọi chương trình hệ điều hành, dùng API tạo process với executable cố định và danh sách argument tách biệt; kiểm tra từng argument theo nghiệp vụ. Ưu tiên thư viện chuyên dụng thay cho shell.

Không cho message quyết định executable, script path, shell flags hoặc environment variable tùy ý. Giới hạn quyền của process và filesystem.

### 7.4. LDAP, XPath và các query language khác

Nếu payload được dùng để tạo LDAP filter, DN, XPath hoặc biểu thức tương tự, cần dùng builder/encoder đúng ngữ cảnh. Không dùng một hàm escape chung cho mọi ngôn ngữ. Giữ cấu trúc truy vấn ở phía server và chỉ đưa giá trị đã xử lý vào assertion value.

### 7.5. Template và HTML injection

Consumer có thể tạo email, PDF, báo cáo hoặc trang quản trị từ message. Dữ liệu phải được encode theo ngữ cảnh output: HTML text, HTML attribute, URL, JavaScript hoặc CSS. Nếu dùng template engine, bật auto-escaping và không đánh dấu dữ liệu message là trusted HTML.

Không cho message chọn template file hoặc expression engine tùy ý. Nếu cần chọn mẫu, dùng mã template allowlist.

### 7.6. Path và object key injection

Nếu payload chứa filename, directory hoặc object key, không nối trực tiếp thành đường dẫn filesystem. Dùng ID nội bộ để ánh xạ tới vị trí lưu trữ, chuẩn hóa đường dẫn và xác minh nó nằm trong root được phép. Với object storage, giới hạn bucket/prefix và quyền workload.

## 8. Serialization và deserialization

Message broker thường vận chuyển bytes hoặc payload đã serialize. Deserialization có thể trở thành injection surface khi dữ liệu điều khiển type, class hoặc object graph được khởi tạo.

### 8.1. Rủi ro dynamic type resolution

Một số định dạng hoặc thư viện hỗ trợ type metadata để khởi tạo class theo dữ liệu đầu vào. Nếu consumer cho phép type name tùy ý, message có thể yêu cầu khởi tạo class không được dự kiến. Trong hệ sinh thái có gadget chain, việc deserialization có thể gây side effect nghiêm trọng.

Nguyên tắc:

- Ưu tiên định dạng dữ liệu thuần, có schema rõ ràng như JSON với type mapping cố định, Avro hoặc Protocol Buffers.
- Không bật polymorphic deserialization toàn cục cho dữ liệu không tin cậy.
- Không dùng Java native serialization cho message từ nguồn không tin cậy.
- Không dùng Python pickle để nhận message từ producer không được tin cậy.
- Tránh BinaryFormatter và cơ chế tương tự không an toàn; dùng serializer được hỗ trợ và có allowlist.
- Chỉ ánh xạ event type sang handler hoặc class đã đăng ký.
- Giới hạn độ sâu object, kích thước collection và tổng payload.
- Cập nhật serializer và parser theo khuyến nghị bảo mật.

JSON không tự ngăn injection ở downstream sink. Avro hoặc Protobuf cũng không tự xác minh danh tính producer. Schema giúp kiểm soát cấu trúc; authorization và sink-safe handling vẫn cần riêng.

### 8.2. Schema registry

Schema registry có thể kiểm soát version và compatibility của message contract. Cần:

- Xác thực client truy cập registry.
- Giới hạn quyền tạo, sửa hoặc xóa schema.
- Kiểm tra compatibility khi publish version mới.
- Không coi schema ID là bằng chứng producer đáng tin.
- Không cho producer chọn schema ngoài subject hoặc namespace được cấp.
- Rà soát thay đổi field, default value và logical type.
- Kiểm tra consumer xử lý unknown field và version không hỗ trợ theo hướng an toàn.

### 8.3. Content-Type và parser confusion

Không để một header Content-Type tùy ý quyết định parser có quyền cao. Ánh xạ content type sang danh sách parser được hỗ trợ; từ chối loại không mong đợi. Không tự động thử nhiều parser cho đến khi một parser thành công nếu hành vi đó có thể tạo ambiguity hoặc bypass kiểm soát.

## 9. Message contract và kiểm tra dữ liệu

Một message contract tốt mô tả cả cấu trúc và ý nghĩa của event. Producer và consumer cần thống nhất schema version, field type, required/optional, giới hạn và quy tắc nghiệp vụ.

Envelope tham chiếu:

~~~json
{
  "event_id": "evt-01HXYZ",
  "event_type": "order.created",
  "schema_version": 2,
  "occurred_at": "2026-11-28T10:00:00Z",
  "producer": "order-api",
  "tenant_ref": "tenant-123",
  "correlation_id": "req-456",
  "payload": {
    "order_id": "ord-789",
    "amount_minor": 125000,
    "currency": "VND"
  }
}
~~~

Đây chỉ là ví dụ cấu trúc. Trường producer hoặc tenant_ref trong payload không tự xác minh danh tính. Consumer phải đối chiếu producer với broker principal, quyền publish và tenant được phép. Với dữ liệu có yêu cầu toàn vẹn end-to-end, có thể dùng chữ ký message hoặc MAC theo key quản lý an toàn.

### 9.1. Validation nhiều lớp

- **Transport validation:** giới hạn frame, payload size, encoding và content type.
- **Schema validation:** field, type, required, enum, version và cấu trúc.
- **Semantic validation:** giá trị nằm trong miền nghiệp vụ, quan hệ giữa các field hợp lệ.
- **Authorization validation:** producer được phép phát event và tác động lên resource/tenant tương ứng.
- **Sink validation:** dữ liệu được bind hoặc encode đúng ngữ cảnh khi gọi hệ thống downstream.

Validation cần nhất quán giữa producer và consumer. Consumer vẫn phải validate vì nó có thể nhận message từ nhiều nguồn, queue replay, DLQ redrive hoặc producer cũ chưa cập nhật contract.

### 9.2. Canonicalization

Chuẩn hóa dữ liệu cần có quy tắc rõ ràng về Unicode, chữ hoa/thường, whitespace, timestamp, số thập phân và định dạng ID. Không chuẩn hóa tùy tiện sau khi xác minh chữ ký vì có thể làm thay đổi nội dung đã ký. Với signed message, xác minh theo canonicalization được đặc tả trước khi xử lý.

## 10. Xác thực producer và kiểm soát quyền broker

Broker cần biết client nào đang kết nối và client đó được phép làm gì. Chỉ dựa vào tên topic hoặc metadata do producer khai báo là không đủ.

### 10.1. Authentication

Dùng cơ chế phù hợp với nền tảng: TLS client certificate, SASL, OAuth/OIDC integration, workload identity hoặc credential được quản lý. Tránh tài khoản dùng chung cho nhiều ứng dụng vì khó truy vết và khó thu hồi đúng phạm vi.

### 10.2. Authorization

Cấp quyền tối thiểu theo hành động và tài nguyên:

- Producer chỉ publish tới topic/queue/exchange cần thiết.
- Consumer chỉ subscribe nguồn dữ liệu cần xử lý.
- Tách quyền configure, bind, create, delete và manage.
- Tách quyền đọc message khỏi quyền quản trị broker.
- Phân tách môi trường dev, test và production.
- Giới hạn namespace và tenant.
- Rà soát quyền định kỳ và khi workload thay đổi.

Nếu một producer có thể publish vào topic dùng chung cho nhiều consumer, hãy xác định event type và tenant nào producer được phép phát. Consumer cần kiểm tra quyền theo nghiệp vụ, không chỉ dựa vào ACL topic.

### 10.3. Bảo vệ kết nối và secret

- Bắt buộc TLS theo cấu hình bảo mật của nền tảng.
- Xác minh chứng thư server và client khi dùng mTLS.
- Lưu credential trong secret manager.
- Xoay vòng và thu hồi credential khi workload bị thay thế hoặc xâm nhập.
- Không nhúng secret vào image, source code hoặc message.
- Giới hạn network access tới listener và management endpoint.
- Theo dõi kết nối bất thường và authentication failure.

## 11. Cô lập tenant và nguồn gốc message

Trong hệ thống đa tenant, message cần có ranh giới dữ liệu rõ ràng. Một tenant không được publish hoặc subscribe message của tenant khác chỉ bằng cách thay một trường trong payload.

Các nguyên tắc:

- Tách topic/queue hoặc namespace theo tenant khi phù hợp.
- Dùng ACL broker để ràng buộc principal với namespace.
- Xác định tenant từ identity hoặc mapping phía server.
- Kiểm tra tenant ownership trên từng resource ở consumer.
- Không tin tenant ID do producer gửi nếu chưa có ràng buộc xác thực.
- Giữ producer identity và event provenance qua các bước chuyển tiếp.
- Không cho consumer nâng quyền chỉ vì message đến từ topic nội bộ.

Nếu một service tổng hợp được phép xử lý nhiều tenant, quyền đó cần được cấp rõ ràng và audit. Khi service phát lại message sang topic khác, cần giữ nguồn gốc và xác minh quyền đại diện.

## 12. Retry, duplicate delivery và dead-letter queue

Broker có thể cung cấp at-most-once, at-least-once hoặc cơ chế delivery khác tùy nền tảng. Với at-least-once, message có thể được giao nhiều lần. Đây là hành vi vận hành cần xử lý trong thiết kế.

### 12.1. Idempotent consumer

Consumer nên xử lý cùng event ID nhiều lần mà không tạo side effect trùng. Có thể lưu event ID cùng trạng thái xử lý và cập nhật trạng thái nghiệp vụ trong transaction phù hợp. Nếu xử lý thất bại giữa các bước, cần cơ chế inbox/outbox hoặc workflow có thể phục hồi.

Idempotency không thay thế authentication hoặc authorization. Một message trùng vẫn phải được xác minh nguồn và quyền; idempotency chỉ kiểm soát tác động lặp.

### 12.2. Retry policy

- Giới hạn số lần retry và tổng thời gian retry.
- Dùng exponential backoff và jitter khi phù hợp.
- Phân biệt lỗi tạm thời với lỗi dữ liệu không hợp lệ.
- Không retry vô hạn message poison.
- Giữ correlation ID và event ID qua retry.
- Tránh retry ngay lập tức tạo vòng lặp tải.
- Không biến lỗi authorization thành retry vô hạn.

### 12.3. Dead-letter queue

DLQ có thể chứa payload nhạy cảm hoặc độc hại. Cần:

- Giới hạn ai được đọc, publish, redrive hoặc xóa message DLQ.
- Mã hóa và đặt retention phù hợp.
- Không hiển thị payload nguyên vẹn trong dashboard không được bảo vệ.
- Ghi lý do dead-letter, nguồn và số lần thử.
- Quét và validate lại message trước khi redrive.
- Yêu cầu phê duyệt cho redrive có tác động cao.
- Không thay đổi event identity hoặc tenant khi redrive.

DLQ không phải nơi “làm sạch” message. Message được redrive vẫn là dữ liệu không tin cậy và phải đi qua validation cùng authorization như lần đầu.

## 13. Kiểm soát kích thước và resource exhaustion

Message có payload quá lớn, nesting sâu, số lượng field lớn hoặc chuỗi gây tốn chi phí parse có thể làm consumer hoặc broker cạn tài nguyên. Đây không nhất thiết là injection theo cú pháp, nhưng thuộc cùng bề mặt xử lý dữ liệu.

Giới hạn nên gồm:

- Maximum message size ở broker và ứng dụng.
- Maximum header/property count và độ dài.
- Maximum nesting depth, collection size và string length.
- Parse timeout hoặc giới hạn CPU/memory theo runtime.
- Quota publish theo principal, topic và tenant.
- Giới hạn consumer concurrency và prefetch.
- Retention, queue length và disk usage.
- Rate limit cho connection, subscription và message rate.

Kiểm tra cả trường hợp message nén. Giới hạn kích thước sau giải nén để giảm nguy cơ decompression bomb. Không log toàn bộ payload lớn khi có lỗi.

## 14. Broker admin plane, plugin và cấu hình động

Quản trị broker có thể thay đổi ACL, topic, binding, exchange, selector, plugin, retention và routing. Nếu management API hoặc plugin interface được mở rộng, nó trở thành một attack surface riêng.

Biện pháp:

- Tách management endpoint khỏi listener dữ liệu.
- Chỉ cho phép truy cập từ mạng quản trị và danh tính quản trị.
- Dùng MFA hoặc cơ chế xác thực mạnh cho admin plane khi hỗ trợ.
- Tách quyền read-only monitoring với quyền cấu hình.
- Audit mọi thay đổi policy, plugin, binding và schema.
- Quản lý plugin như software dependency: nguồn tin cậy, version, chữ ký và quy trình review.
- Không cho message payload gọi trực tiếp management API.
- Không đánh giá hoặc thực thi script từ message trừ khi có sandbox, allowlist và phê duyệt kiến trúc riêng.

Một plugin có quyền truy cập rộng có thể làm mất hiệu lực nhiều kiểm soát ở broker. Cần rà soát quyền của plugin và service account chạy plugin.

## 15. Logging, tracing và bảo vệ dữ liệu

Observability giúp theo dõi message qua nhiều dịch vụ, nhưng log có thể trở thành nơi lưu payload độc hại hoặc dữ liệu nhạy cảm.

Nên ghi:

- Message/event ID.
- Producer principal hoặc client ID đã xác minh.
- Topic, queue hoặc exchange.
- Event type và schema version.
- Consumer group hoặc subscription.
- Correlation ID và trace ID đã chuẩn hóa.
- Kết quả validation, authorization và xử lý.
- Retry count, DLQ reason và thời gian xử lý.
- Kích thước message và số lượng field ở mức cần thiết.

Không ghi mặc định:

- Mật khẩu, token, API key, private key hoặc credential.
- Payload đầy đủ chứa dữ liệu cá nhân hoặc bí mật.
- Nội dung message DLQ nguyên vẹn.
- Header có thể dùng như credential.
- Signed URL hoặc thông tin xác thực nằm trong custom property.

Nếu cần lưu mẫu payload để điều tra, áp dụng masking, quyền truy cập, retention và quy trình phê duyệt. Log phải chống log injection: chuẩn hóa ký tự điều khiển và ghi dữ liệu có cấu trúc thay vì nối chuỗi không kiểm soát.

## 16. Kiểm thử injection through message broker trong phạm vi được duyệt

Kiểm thử dùng broker, producer, consumer, topic/queue và dữ liệu tổng hợp được cấp. Không publish payload tới broker production hoặc consumer bên ngoài scope. Không thử tạo topic, binding hay subscription ngoài quyền được phê duyệt.

### 16.1. Routing và ACL

- Xác minh producer chỉ publish tới topic/queue được cấp.
- Thử event type hoặc routing key ngoài allowlist trong môi trường thử nghiệm.
- Kiểm tra MQTT subscription filter không thể mở rộng ngoài namespace.
- Kiểm tra Kafka producer không ghi được topic ngoài ACL.
- Kiểm tra RabbitMQ binding pattern không định tuyến message tới queue ngoài dự kiến.
- Xác minh client không thể tạo hoặc xóa tài nguyên broker nếu không có quyền.

### 16.2. Selector và metadata

- Kiểm tra selector động không nối trực tiếp input.
- Gửi header content-type hoặc message-type không được hỗ trợ và xác minh bị từ chối.
- Thử tenant ID không khớp danh tính producer.
- Kiểm tra reply-to không thể trỏ tới endpoint hoặc queue ngoài allowlist.
- Xác minh custom header không thể ghi đè metadata do broker hoặc gateway bảo vệ.

### 16.3. Payload và consumer sink

- Gửi chuỗi thử nghiệm chứa ký tự đặc biệt vào field được lưu hoặc tìm kiếm.
- Xác minh consumer dùng parameterized query thay vì nối SQL.
- Gửi object thay vì scalar ở field chỉ cho phép chuỗi và xác minh schema/semantic validation từ chối.
- Kiểm tra payload không thể chọn shell executable, template hoặc đường dẫn tùy ý.
- Xác minh output được encode đúng ngữ cảnh HTML/template.
- Kiểm tra deserializer chỉ khởi tạo type đã allowlist.

### 16.4. Retry, DLQ và resource limits

- Gửi cùng event ID nhiều lần và xác minh không tạo side effect trùng.
- Gửi message sai schema và xác minh được reject/quarantine theo chính sách.
- Kiểm tra retry có giới hạn và poison message không tạo vòng lặp vô hạn.
- Xác minh DLQ có ACL, retention và redrive approval phù hợp.
- Kiểm tra message quá kích thước hoặc nesting depth bị từ chối.
- Xác minh quota và concurrency limit hoạt động theo principal/tenant.

### 16.5. Điều kiện dừng

Dừng kiểm thử nếu message tới consumer hoặc tenant ngoài scope, có side effect trên dữ liệu thật, broker tăng lỗi/độ trễ bất thường, DLQ chứa dữ liệu không thuộc bộ thử nghiệm hoặc quyền quản trị bị thay đổi ngoài dự kiến. Lưu message ID, correlation ID, thời điểm và kết quả; không lưu credential hoặc payload nhạy cảm. Báo đầu mối theo Rules of Engagement.

## 17. Ví dụ: event tạo đơn hàng

Một nền tảng thương mại điện tử có Order API publish event order.created. Billing consumer nhận event và tạo khoản phải thu; Notification consumer gửi email xác nhận.

Nếu Order API cho client gửi tùy ý event type, topic hoặc tenant, message có thể được định tuyến sai. Nếu consumer dùng payload để ghép SQL hoặc template, một field hợp lệ về kiểu chuỗi vẫn có thể gây injection ở sink.

Thiết kế tham chiếu:

| Thành phần | Kiểm soát |
|---|---|
| Producer identity | Workload identity riêng cho Order API |
| Publish permission | Chỉ publish topic order-events |
| Event type | Enum cố định order.created hoặc order.cancelled |
| Schema | Versioned schema với field type và semantic constraints |
| Tenant | Xác định từ context đã xác minh, không tin client field |
| Message key | Order ID đã validate; chỉ dùng cho partitioning/ordering |
| Consumer authorization | Xác minh producer/event/tenant và quyền tác động |
| Database | Parameterized query và transaction |
| Notification | Template ID allowlist và context-aware output encoding |
| Retry | Giới hạn lần thử, backoff và idempotent handling |
| DLQ | ACL riêng, retention và redrive có kiểm soát |
| Audit | Event ID, producer, tenant reference, result và correlation ID |

Luồng xử lý:

1. Order API xác thực người dùng và kiểm tra quyền tạo đơn.
2. API tạo event theo schema cố định, gắn event ID và tenant reference từ context phía server.
3. Producer publish tới topic được ACL cho phép.
4. Billing consumer xác minh schema, event type, nguồn producer và tenant.
5. Consumer kiểm tra order state, rồi ghi dữ liệu bằng parameterized query trong transaction.
6. Consumer lưu event ID đã xử lý để chống side effect trùng.
7. Notification consumer chọn template từ allowlist và encode các field theo ngữ cảnh email.
8. Lỗi dữ liệu được chuyển DLQ; chỉ redrive sau khi điều tra và xác minh lại.

## 18. Mẫu hồ sơ kiểm soát message broker

YAML sau minh họa cách ghi nhận một luồng event. Tên trường và giá trị cần được điều chỉnh theo broker và kiến trúc thực tế.

~~~yaml
message_flow:
  id: order-created-v2
  environment: production
  producer:
    service: order-api
    identity: workload_identity
    publish_allowlist:
      - order-events
  broker:
    type: kafka
    tls_required: true
    topic: order-events
    acl:
      producer_publish: allowed
      consumer_read: scoped
      admin_configure: restricted
  message:
    event_type_allowlist:
      - order.created
      - order.cancelled
    schema_version: 2
    content_type: application/json
    max_payload_bytes: policy_defined
    dynamic_type_resolution: disabled
    client_controlled_topic: forbidden
    client_controlled_tenant: forbidden
  consumer:
    service: billing-worker
    schema_validation: required
    semantic_validation: required
    producer_authorization: required
    tenant_authorization: required
    parameterized_queries: required
    idempotency: required
  routing:
    topic_from_allowlist: true
    reply_to_from_allowlist: true
    selector_from_untrusted_input: forbidden
  retry:
    max_attempts: policy_defined
    backoff: exponential_with_jitter
    dead_letter_queue: order-events-dlq
    redrive_approval: required
  logging:
    log_event_id: true
    log_producer_identity: true
    log_full_payload: false
    log_credentials: false
  ownership:
    asset_owner: order_platform_team
    security_owner: application_security_team
    review_date: "2026-11-28"
~~~

Các giá trị policy_defined là chỗ cần điền sau khi đánh giá throughput, độ trễ, kích thước payload, retention và yêu cầu nghiệp vụ. Không sao chép mẫu thành cấu hình mặc định cho mọi broker.

## 19. Chỉ số giám sát

Kết hợp broker metrics với application telemetry để phát hiện bất thường ở cả lớp vận chuyển và xử lý.

| Chỉ số | Điều cần quan sát |
|---|---|
| Publish rate by principal | Tốc độ publish theo producer identity |
| Unauthorized publish attempts | Số lần publish tới tài nguyên ngoài ACL |
| Topic/queue creation changes | Tài nguyên mới hoặc thay đổi namespace bất thường |
| Routing fan-out | Số queue/consumer nhận một message |
| Subscription breadth | Độ rộng topic filter hoặc binding |
| Schema validation failures | Message sai schema hoặc version |
| Semantic validation failures | Field hợp lệ về kiểu nhưng sai quy tắc nghiệp vụ |
| Deserialization errors | Lỗi parser, type hoặc object graph |
| Consumer sink errors | Lỗi truy vấn, template, filesystem hoặc API |
| Retry and DLQ rate | Message retry, poison message và DLQ tăng bất thường |
| Duplicate event rate | Event ID hoặc idempotency conflict bị lặp |
| Payload size distribution | Kích thước và độ sâu payload bất thường |
| Broker authentication failures | Kết nối thất bại hoặc credential bị thử sai |
| Admin configuration changes | Thay đổi ACL, plugin, binding, selector hoặc policy |

Xây dựng baseline theo producer, topic, consumer và tenant. Một đợt import hoặc replay được phê duyệt có thể làm tăng publish rate; đối chiếu lịch triển khai và change record trước khi kết luận có tấn công.

## 20. Sai lầm thường gặp

**Tin message nội bộ là dữ liệu đáng tin.** Producer có thể bị xâm nhập hoặc message đến từ hệ thống đối tác. Consumer phải validate và authorize độc lập.

**Cho client chọn topic hoặc queue tùy ý.** Message có thể đi tới luồng dữ liệu khác. Ánh xạ event type sang tài nguyên allowlist và dùng ACL broker.

**Dùng routing key làm bằng chứng tenant.** Routing metadata có thể do producer kiểm soát. Xác minh tenant từ identity hoặc mapping phía server.

**Ghép input vào JMS selector hoặc broker expression.** Input có thể thay đổi điều kiện lọc. Dùng selector cố định hoặc builder đúng grammar.

**Tin header type hoặc content-type.** Header có thể chọn parser hoặc handler nguy hiểm. Dùng allowlist và mapping cố định.

**Cho payload quyết định class cần deserialize.** Dynamic type resolution có thể khởi tạo class ngoài dự kiến. Dùng schema và type registry allowlist.

**Chỉ validate schema rồi coi message an toàn.** Schema không ngăn SQL, shell, template hoặc path injection. Xử lý theo từng sink.

**Nối payload vào SQL hoặc shell command.** Dữ liệu có thể trở thành cú pháp thực thi. Dùng parameter binding và API process an toàn.

**Tin tenant ID trong payload.** Một producer có thể giả mạo tenant khác. Ràng buộc producer identity với tenant và kiểm tra quyền trên resource.

**Không giới hạn retry.** Poison message có thể tạo vòng lặp tải hoặc liên tục gây lỗi consumer. Có retry budget, backoff và DLQ.

**Redrive DLQ không kiểm tra.** Message cũ hoặc độc hại được đưa lại vào luồng xử lý. Validate, authorize và phê duyệt redrive.

**Ghi toàn bộ payload vào log.** Log có thể làm lộ dữ liệu và chứa chuỗi log injection. Dùng structured logging, masking và retention phù hợp.

## 21. Quy trình rà soát injection surface qua message broker

Một vòng rà soát có thể thực hiện theo trình tự:

1. Lập danh sách broker, listener, topic, queue, exchange, subscription và management endpoint.
2. Xác định producer, consumer, service identity, tenant, owner và dữ liệu được truyền.
3. Vẽ luồng message từ nguồn đầu vào qua broker tới từng consumer và downstream sink.
4. Phân loại dữ liệu điều khiển routing, selector, header, schema, payload và reply destination.
5. Kiểm tra ACL publish/subscribe/configure, TLS, secret và namespace isolation.
6. Xác minh topic, routing key, queue, selector và reply-to được kiểm soát bằng allowlist.
7. Rà soát schema, serializer, deserializer, type mapping và giới hạn payload.
8. Kiểm tra consumer validation, authorization và cách xử lý theo từng sink.
9. Xác minh retry, idempotency, DLQ, redrive và message provenance.
10. Kiểm tra logging, tracing, quota, alert và audit management plane.
11. Thực hiện kiểm thử với producer, consumer và dữ liệu tổng hợp trong scope được duyệt.
12. Ghi phát hiện, bằng chứng, Owner, mức ưu tiên và thời hạn khắc phục; cập nhật attack surface inventory.

Mỗi luồng message cần có producer owner, consumer owner, broker resource, ACL, schema version, event type, tenant boundary, downstream sink, retry/DLQ policy và bằng chứng kiểm thử. Khi các thông tin này được duy trì, tổ chức có thể xác định nơi dữ liệu không tin cậy đi vào hệ thống và kiểm soát cách nó được định tuyến, diễn giải và thực thi.

## Kết luận

Message broker tạo ra một đường truyền dữ liệu giữa nhiều thành phần và mở rộng phạm vi mà một message có thể tác động. Injection có thể xuất hiện ở topic/routing key, selector, header, deserialization hoặc khi consumer đưa payload vào SQL, shell, template, LDAP và các sink khác. Phòng ngừa cần xác thực producer, giới hạn ACL, giữ routing và selector trong allowlist, dùng schema có version, tránh dynamic type resolution, validate và authorize ở consumer, xử lý dữ liệu theo đúng ngữ cảnh đích, đồng thời kiểm soát retry và DLQ. Khi toàn bộ luồng producer-broker-consumer được kiểm kê và kiểm thử, tổ chức có thể giảm nguy cơ định tuyến sai, thực thi dữ liệu ngoài ý muốn và lan truyền payload độc hại qua các dịch vụ.
