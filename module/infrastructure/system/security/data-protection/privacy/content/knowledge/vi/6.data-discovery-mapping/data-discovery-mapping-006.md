# Dữ liệu trong message queue và cache

> **Chương:** Khám phá và lập bản đồ dữ liệu  
> **Phạm vi:** SECURITY_DATA_PROTECTION_PRIVACY — tìm hiểu cách dữ liệu cá nhân đi qua hệ thống bất đồng bộ và các lớp bộ nhớ đệm, từ đó xác định mục đích, giảm thu thập, kiểm soát chia sẻ, lưu giữ, xóa và đánh giá tác động quyền riêng tư.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Mô tả đường đi của dữ liệu cá nhân trong **message queue / event stream** và **cache**, kể cả các bản sao dễ bị bỏ sót.
2. Nhận diện dữ liệu cá nhân trong **payload, header, khóa định tuyến, key cache, metadata, log, dead-letter queue và bản sao lưu**, thay vì chỉ xem cơ sở dữ liệu chính.
3. Xây dựng **data inventory** và **data flow map** cho hàng đợi, luồng sự kiện, bộ xử lý và các tầng cache.
4. Phân biệt cơ chế **TTL, retention, acknowledgment, eviction, compaction, replay và deletion**, hiểu vì sao chúng không tự đồng nghĩa với việc dữ liệu đã được xóa ở mọi nơi.
5. Đề xuất kiểm soát theo **Privacy by Design**, gồm giảm dữ liệu, phân quyền, mã hóa, giới hạn lưu giữ, quy trình xóa và ngăn tái xuất hiện dữ liệu sau khi xóa.
6. Phân tích một tình huống thực tế để lập bản đồ dữ liệu và đánh giá rủi ro quyền riêng tư.

## 1. Tình huống: tài khoản đã xóa nhưng dữ liệu vẫn xuất hiện

Một nền tảng học trực tuyến cho phép người học cập nhật email và yêu cầu xóa tài khoản. Cơ sở dữ liệu chính đã xóa hồ sơ theo quy trình. Tuy nhiên, vài ngày sau:

- Nhân viên hỗ trợ tìm thấy email cũ trong một **dead-letter queue (DLQ)** chứa sự kiện gửi thông báo lỗi.
- Một dịch vụ đề xuất vẫn hiển thị tên hiển thị cũ do đọc từ **cache**.
- Một consumer chạy lại lịch sử sự kiện và **tạo lại một phần hồ sơ** đã xóa.
- Hệ thống giám sát có log ghi toàn bộ payload của các lần xử lý thất bại.

Ứng dụng có thể đã xử lý đúng lệnh xóa ở database, nhưng **dữ liệu vẫn tồn tại và có thể tiếp tục được xử lý trong các thành phần trung gian**.

Đây là vấn đề trọng tâm của khám phá và lập bản đồ dữ liệu: phải biết dữ liệu đi **qua đâu**, được **sao chép ở đâu**, **ai truy cập được**, tồn tại **bao lâu** và sẽ xảy ra điều gì khi người dùng chỉnh sửa, rút lại lựa chọn hoặc có yêu cầu xóa hợp lệ.

## 2. Vì sao queue và cache cũng thuộc phạm vi bảo vệ dữ liệu?

Message queue và cache thường được gọi là “hạ tầng kỹ thuật”. Nhưng xét theo quyền riêng tư, chúng vẫn có thể **lưu trữ, chuyển tiếp và xử lý dữ liệu cá nhân**.

**Message queue** giúp các thành phần gửi và nhận thông điệp không cần thực thi đồng thời. Message broker hoặc hệ thống streaming có thể giữ thông điệp chờ consumer, phục vụ retry hoặc replay tùy sản phẩm và cấu hình. Ví dụ: hàng đợi email, luồng sự kiện đăng ký tài khoản, thông báo hoàn thành bài học.

**Cache** giữ bản sao dữ liệu hoặc kết quả tính toán để giảm độ trễ và tải hệ thống. Cache có thể đặt trong bộ nhớ tiến trình, Redis/Memcached, tại API gateway, CDN, trình duyệt hoặc nhiều tầng cùng lúc. Ví dụ: thông tin hồ sơ hiển thị, quyền truy cập đã tính toán, kết quả tìm kiếm cá nhân hóa.

### 2.1. Khác biệt về mục đích và hình thái dữ liệu

| Khía cạnh | Message queue / event stream | Cache |
| --- | --- | --- |
| **Mục đích chính** | Chuyển giao công việc, sự kiện hoặc dữ liệu giữa các thành phần | Phục vụ lại dữ liệu nhanh hơn hoặc tránh tính toán lặp |
| **Cách tạo bản sao** | Producer phát thông điệp; broker lưu/chuyển; consumer có thể ghi thêm nơi khác | Ứng dụng ghi giá trị vào cache hoặc cache tự lưu nội dung phản hồi |
| **Vị trí có dữ liệu** | Payload, header, key, topic/queue, retry, DLQ, consumer, log, backup | Key, value, index, memory, replica, snapshot, disk persistence, CDN, browser |
| **Cơ chế vòng đời** | Acknowledgment, thời hạn giữ thông điệp, giới hạn kích thước, offset, retry, DLQ, compaction tùy loại | TTL, invalidation, eviction, cập nhật, replica, backup, trình duyệt/CDN |
| **Rủi ro điển hình** | Dữ liệu tồn tại ngoài dự kiến, bị replay, retry nhiều lần, lan qua nhiều consumer | Trả dữ liệu cũ/sai chủ thể, lộ qua key, dùng chung cache, lưu quá lâu hoặc không vô hiệu hóa |
| **Điểm cần kiểm tra** | Producer, broker, subscription/consumer, schema, config, DLQ, nơi lưu kết quả | Bên tạo/đọc cache, cấu trúc key, TTL, namespace, chính sách cache HTTP, invalidation và bản sao |

**Lưu ý:** không phải mọi queue đều giữ message sau khi consumer xử lý, và không phải mọi cache đều ghi xuống đĩa. Hành vi thực tế phụ thuộc loại hệ thống, chế độ triển khai và cấu hình. Vì vậy bản đồ dữ liệu phải dựa trên triển khai thật, không suy ra từ tên công nghệ.

### 2.2. Minh họa một luồng bất đồng bộ có cache

~~~~mermaid
flowchart LR
    U[Người học] --> API[API hồ sơ]
    API --> DB[(CSDL tài khoản)]
    API --> P[Producer: profile.updated]
    P --> Q[(Broker / Topic)]
    Q --> C1[Consumer thông báo]
    Q --> C2[Consumer cập nhật cache]
    C1 --> M[Dịch vụ gửi email]
    C1 --> DQ[(Retry / DLQ)]
    C2 --> K[(Cache hồ sơ)]
    K --> B[Trang hồ sơ]
    DB --> API
~~~~

Mỗi mũi tên có thể là một **luồng xử lý dữ liệu cá nhân**. Nếu email hiện diện trong message, thì broker, consumer thông báo, DLQ và log lỗi có thể là những vị trí lưu hoặc truyền email; nếu tên hiển thị được cache, key và value của cache cũng cần được đưa vào kiểm kê.

## 3. Tìm dữ liệu cá nhân ở đâu trong message queue?

Nhiều nhóm chỉ tìm trường cá nhân trong phần **message body/payload**. Cách này dễ bỏ sót dữ liệu nằm ngoài body hoặc được nhân bản trong hệ thống.

### 3.1. Cấu trúc thông điệp cần khám phá

Một message có thể có những thành phần sau:

| Thành phần | Ví dụ | Rủi ro |
| --- | --- | --- |
| **Payload / body** | Email nhận thông báo, tên, nội dung yêu cầu hỗ trợ, lịch sử học | Chứa thông tin vượt mục đích; lưu ở broker và nhiều consumer |
| **Message key / partition key** | User ID, email, số điện thoại, mã phiên | Dễ xuất hiện trong công cụ giám sát, log và ảnh chụp vận hành |
| **Header / attribute** | Tenant ID, request ID, token, tên người nhận, mã theo dõi | Header cũng có thể được sao chép, lưu và chuyển tiếp |
| **Routing key / topic / queue name** | Phân loại theo khách hàng hoặc người dùng | Định danh lộ trong metadata hoặc tên tài nguyên |
| **Timestamp / offset / delivery metadata** | Thời điểm phát, số lần retry, ID consumer | Có thể giúp tái dựng hành vi hoặc liên kết với bản ghi khác |
| **Lỗi xử lý** | Exception chứa nguyên payload, request URL hoặc tham số | Thông tin chuyển sang log, error tracker và DLQ |
| **Bản sao phía consumer** | Bảng lịch sử, bộ nhớ đệm, kho phân tích, email đã gửi | Dữ liệu ra khỏi broker và chịu vòng đời riêng |

Ví dụ một message dùng để báo thay đổi hồ sơ:

~~~~json
{
  "key": "user-42",
  "headers": {
    "event_type": "profile.updated",
    "trace_id": "trace-demo-123"
  },
  "payload": {
    "user_id": "user-42",
    "email": "learner@example.test",
    "display_name": "Nguoi hoc minh hoa",
    "updated_at": "2026-11-30T09:00:00+07:00"
  }
}
~~~~

Các định danh và email trong ví dụ là dữ liệu giả. Ngay cả khi thay email bằng mã nội bộ, mã đó vẫn có thể liên kết đến một cá nhân qua database hoặc hệ thống khác; **giả danh không tự biến dữ liệu thành ẩn danh**.

### 3.2. Các loại hạ tầng cần phân biệt

- **Hàng đợi công việc (work queue):** consumer lấy việc, xử lý và xác nhận; cần xem cơ chế giữ message chưa xử lý, retry, timeout và DLQ.
- **Luồng sự kiện / nhật ký phân tán (event streaming):** nhiều consumer có thể đọc cùng sự kiện, quản lý offset riêng; cần xem thời hạn lưu sự kiện và khả năng đọc lại.
- **Pub/sub:** thông điệp có thể được phát đến nhiều subscriber; cần kiểm kê từng subscriber và kênh lưu trữ riêng.
- **Hàng đợi trì hoãn / lập lịch (delayed queue):** thông điệp có thể nằm chờ nhiều giờ hoặc nhiều ngày trước khi xử lý; không thể coi thời gian gửi là thời điểm kết thúc lưu.
- **Retry queue và DLQ:** thông điệp lỗi thường tồn tại lâu hơn đường xử lý chính và có thể chứa cả payload lẫn nguyên nhân lỗi.

Ví dụ công nghệ có thể gặp gồm Kafka, RabbitMQ, SQS, Pub/Sub hoặc dịch vụ tương đương. Tên sản phẩm **không đủ để xác định chính sách lưu giữ**; phải đọc cấu hình đang áp dụng cho topic, queue, subscription và phương án sao lưu cụ thể.

### 3.3. Dữ liệu “ẩn” trong log, trace và công cụ quan sát

Khi consumer gặp lỗi, developer có thể thêm:

~~~~text
ERROR cannot process event: {"user_id":"user-42","email":"learner@example.test",...}
~~~~

Dù hệ thống broker xóa hoặc hết hạn message, log lỗi này vẫn có thể nằm trong nền tảng giám sát. Các điểm cần rà soát gồm:

1. Log producer trước khi gửi.
2. Log broker, audit log và bảng quản trị.
3. Log consumer khi parse schema hoặc xử lý lỗi.
4. Trace, metric label, correlation ID và crash report.
5. Dữ liệu gửi tới nhà cung cấp logging/observability.
6. Hàng đợi retry, DLQ, công cụ replay và bản export do người vận hành tải về.

**Nguyên tắc:** không đưa payload cá nhân đầy đủ vào log chỉ để debug. Dùng mã lỗi, loại sự kiện, ID theo phạm vi và thông tin vận hành tối thiểu; nếu thật sự cần nội dung nhạy cảm để xử lý sự cố, phải giới hạn truy cập và thời gian lưu.

## 4. Tìm dữ liệu cá nhân ở đâu trong cache?

Cache có nhiều tầng, mỗi tầng có thể giữ những loại dữ liệu và cơ chế xóa khác nhau.

### 4.1. Những nơi cache dễ bị bỏ sót

| Lớp | Ví dụ | Cần xác định |
| --- | --- | --- |
| **Local / in-process cache** | Map trong service, bộ nhớ của worker | Giá trị là gì, khi nào refresh, có tách theo tenant/user không, dữ liệu tồn tại qua bao nhiêu phiên? |
| **Distributed cache** | Redis, Memcached, hệ thống key-value | Key, value, TTL, replica, eviction, backup/persistence, quyền quản trị và phạm vi môi trường |
| **Application / query cache** | Kết quả truy vấn, ORM cache, kết quả tổng hợp | Cache theo tham số nào, user nào có thể nhận lại kết quả, invalidation thế nào? |
| **HTTP / reverse proxy cache** | Gateway, proxy, edge | Header cache, cache key, nội dung riêng tư có bị lưu dùng chung không? |
| **CDN / edge cache** | Trang hoặc phản hồi được cache tại nhiều điểm | Nội dung công khai hay cá nhân hóa, thời hạn, purge và phạm vi địa lý |
| **Browser / client storage** | Cache HTTP, service worker, IndexedDB, localStorage | Dữ liệu nào được lưu trên thiết bị, qua đăng xuất còn tồn tại không, ai dùng chung thiết bị? |
| **Cache của bên thứ ba** | SDK, công cụ phân tích hoặc dịch vụ tìm kiếm | Điều khoản xử lý, nơi nhận dữ liệu, vòng đời và khả năng xóa |

Một bản đồ dữ liệu chỉ liệt kê Redis nhưng không xem cache HTTP hoặc bộ nhớ trình duyệt có thể bỏ sót bản sao nằm ngoài máy chủ.

### 4.2. Cache key cũng có thể chứa dữ liệu cá nhân

Ví dụ key **không nên mặc định dùng**:

~~~~text
profile:learner@example.test
search:user-42:sensitive-keyword
session:phone-number
~~~~

Key thường xuất hiện trong bảng điều khiển, log, câu lệnh chẩn đoán, danh sách key hoặc metric; vì thế, **không nên coi chỉ value mới cần bảo vệ**. Ưu tiên key được thiết kế theo mục đích, dùng định danh nội bộ phù hợp, tránh đưa trực tiếp email, số điện thoại, truy vấn nhạy cảm hoặc bí mật vào tên key. Dù dùng ID nội bộ, key vẫn có thể là dữ liệu cá nhân nếu có khả năng liên kết trở lại.

### 4.3. Cache value và nguy cơ trộn dữ liệu giữa người dùng

Một ví dụ dễ gây lỗi:

~~~~text
cache_key = "dashboard:latest"
cache_value = personalized_dashboard_for_current_user
~~~~

Nếu nhiều người dùng cùng truy vấn key không có thông tin phạm vi phù hợp, người sau có thể nhận dashboard của người trước. Đây vừa là rủi ro bảo mật (truy cập sai người), vừa là tác động quyền riêng tư.

Với dữ liệu cần tách theo người dùng hoặc tenant, phải bảo đảm **khóa cache, điều kiện truy cập và logic trả kết quả phản ánh đúng phạm vi**. Không chỉ thêm user ID vào key rồi coi là đủ: ứng dụng vẫn phải xác thực và kiểm tra quyền ở nơi truy cập dữ liệu.

### 4.4. HTTP cache và nội dung cá nhân hóa

Một API trả hồ sơ riêng có thể dùng chính sách HTTP cache hạn chế lưu bản sao ở các cache dùng chung. Ví dụ:

~~~~http
Cache-Control: no-store
Content-Type: application/json
~~~~

Đây là ví dụ cho phản hồi chứa thông tin nhạy cảm **không cần cache**. Cần chọn cấu hình theo mục đích, loại phản hồi và hành vi thực tế của hệ thống. Với dữ liệu được phép cache riêng theo người dùng, cần thiết kế rõ phạm vi cache, xác thực, thời hạn và cơ chế xóa/invalidate. Không nên dùng mặc định cache công khai cho phản hồi được cá nhân hóa.

## 5. Lập bản đồ luồng dữ liệu: nhìn xuyên các thành phần

Để khám phá dữ liệu trong queue/cache, cần nối được **nguồn → trung gian → bên xử lý → kho lưu → người nhận → điểm xóa**.

### 5.1. Bản đồ tham chiếu

~~~~mermaid
flowchart TD
    U[Chủ thể dữ liệu] --> API[API / Ứng dụng]
    API --> DB[(Database chính)]
    API --> PC[Producer / Outbox]
    PC --> BR[(Queue / Event broker)]
    BR --> W1[Consumer hồ sơ]
    BR --> W2[Consumer thông báo]
    BR --> W3[Consumer phân tích]
    BR --> RETRY[(Retry / DLQ)]
    W1 --> REDIS[(Distributed cache)]
    W2 --> EXT[Nhà cung cấp thông báo]
    W3 --> DW[(Kho phân tích)]
    API --> LOCAL[(Local cache)]
    API --> EDGE[(CDN / Browser cache)]
    API -. Log / Trace .-> OBS[(Observability)]
    W1 -. Log / Trace .-> OBS
    W2 -. Log / Trace .-> OBS
    W3 -. Log / Trace .-> OBS
    DB -. Sao lưu .-> BACKUP[(Backup)]
    REDIS -. Snapshot / Replica nếu cấu hình .-> RBACK[(Cache replica / backup)]
~~~~

Sơ đồ chỉ mô tả các khả năng thường gặp. Trong hệ thống thật có thể có nhiều nhóm consumer, nhiều topic, nhiều vùng triển khai, bản sao lưu và dịch vụ bên thứ ba. Mỗi nhánh mang dữ liệu phải được kiểm tra độc lập.

### 5.2. Bảng kiểm kê dữ liệu mẫu

| Thành phần | Trường dữ liệu có thể hiện diện | Mục đích | Ai sở hữu / truy cập | Lưu giữ / xóa |
| --- | --- | --- | --- | --- |
| Topic `profile.updated` | User ID, thuộc tính thay đổi, timestamp | Đồng bộ hồ sơ | Đội nền tảng; các consumer đã đăng ký | Kiểm tra retention, retry, replay và bản sao |
| DLQ của `profile.updated` | Message lỗi, header, nguyên nhân xử lý thất bại | Điều tra và xử lý lại | Đội vận hành được phân quyền | Quy trình xử lý lỗi và xóa DLQ |
| Redis cache hồ sơ | Key tài khoản, tên hiển thị, lựa chọn giao diện | Tăng tốc tải hồ sơ | API hồ sơ, bộ phận vận hành có quyền | TTL, invalidation khi cập nhật/xóa, replica/backup |
| Event analytics | ID liên kết, loại sự kiện, thời điểm, tiến độ | Đo hiệu quả và cải thiện nội dung | Đội phân tích; nhà cung cấp nếu có | Thời gian dữ liệu thô và tổng hợp riêng |
| Log xử lý lỗi | Event type, trace ID, có thể kèm message | Khắc phục sự cố | Đội kỹ thuật, nền tảng giám sát | Chính sách lọc PII, quyền truy cập, retention |
| Browser cache | Phản hồi/tệp và có thể dữ liệu cá nhân hóa | Truy cập nhanh phía người dùng | Ứng dụng và thiết bị người dùng | Chính sách cache, đăng xuất, xóa tại thiết bị |

Bảng cần được hoàn thiện bằng **giá trị cấu hình và chủ sở hữu thực tế**, không nên điền thời hạn “mặc định” theo suy đoán. Với mỗi thành phần, phải phân biệt cấu hình dự kiến, giá trị đang hoạt động và cách kiểm chứng.

### 5.3. Mẫu metadata nên ghi cho từng luồng

Khi lập inventory, một dòng nên trả lời tối thiểu:

- **Tên và ID tài nguyên:** hệ thống, môi trường, topic/queue/cache namespace, vùng triển khai; tránh ghi bí mật vào tài liệu.
- **Producer và consumer:** dịch vụ tạo, dịch vụ nhận, subscription, đầu mối kỹ thuật chịu trách nhiệm.
- **Data subject:** dữ liệu liên quan đến ai (người dùng, nhân viên, người thứ ba trong tệp).
- **Schema / định dạng:** event type, payload, header, key; trường nào là dữ liệu cá nhân.
- **Mục đích và cơ sở xử lý:** xử lý để làm gì, mức dữ liệu nào cần cho chức năng, điều kiện áp dụng.
- **Đường truyền và bên nhận:** hệ thống nội bộ, nhà cung cấp, nhà thầu phụ hoặc vùng xử lý khác.
- **Kiểm soát truy cập:** tài khoản dịch vụ, vai trò quản trị, phân quyền đọc/ghi/xuất.
- **Vòng đời:** TTL, retention, retry, DLQ, replay, compaction, eviction, snapshot/backup, purge.
- **Quyền của cá nhân:** cách xác định, chỉnh sửa, hạn chế hoặc xóa dữ liệu theo yêu cầu hợp lệ.
- **Bằng chứng:** schema version, owner, cấu hình đã kiểm tra, ngày rà soát, đường dẫn tài liệu kỹ thuật được phép truy cập.

## 6. Cách khám phá queue và cache theo từng bước

Khám phá dữ liệu không đồng nghĩa với việc đọc tràn lan toàn bộ thông điệp thực tế. Trước tiên nên tận dụng **cấu hình, schema, code và metadata**, sau đó kiểm chứng bằng mẫu dữ liệu được phép hoặc dữ liệu thử phù hợp.

### Bước 1 — Xác định phạm vi nghiệp vụ

Chọn một hành trình cụ thể, ví dụ: người học cập nhật email; tạo tài khoản; lưu tiến độ; yêu cầu xóa. Ghi rõ mục đích sản phẩm, nhóm dữ liệu cá nhân liên quan và các dịch vụ tham gia.

### Bước 2 — Liệt kê nơi phát sinh và tiêu thụ

Với mỗi hành trình, xác định:

1. API hoặc tác vụ tạo message.
2. Topic, queue, subscription, event bus và key định tuyến.
3. Consumer, retry worker, DLQ và công cụ vận hành/replay.
4. Cache được ghi/đọc/invalidate, kể cả cache cục bộ và CDN.
5. Database, kho phân tích, dịch vụ email và hệ thống bên ngoài nhận dữ liệu sau consumer.

Không dừng ở consumer đầu tiên. Consumer có thể phát thêm message, ghi sang cache khác hoặc sao chép vào data warehouse.

### Bước 3 — Đọc hợp đồng dữ liệu và cấu hình đang dùng

Kiểm tra schema (JSON Schema, Avro, Protobuf hoặc định dạng khác), tài liệu event, cấu hình broker, thiết lập cache, chính sách backup, ACL và triển khai thực tế.

Ví dụ hợp đồng sự kiện tối thiểu:

~~~~json
{
  "event_type": "lesson.completed",
  "event_version": 2,
  "user_ref": "internal-ref-42",
  "lesson_id": "lesson-006",
  "occurred_on": "2026-11-30"
}
~~~~

Đây là ví dụ minh họa **ít dữ liệu hơn**; `user_ref` vẫn có thể là dữ liệu cá nhân vì có khả năng liên kết. Không nên kết luận đã ẩn danh chỉ vì không có email.

### Bước 4 — Kiểm tra các nhánh lỗi và vận hành

Các nhánh thường bị bỏ sót:

- Retry vô hạn hoặc retry nhiều lần với payload gốc.
- DLQ không có thời hạn xử lý hoặc không có người sở hữu.
- Consumer ghi nguyên message ra log khi lỗi schema.
- Giao diện quản trị hiển thị payload cho nhiều vai trò.
- Công cụ replay xuất message ra tệp.
- Snapshot hoặc cơ chế persistence của cache tạo bản sao trên đĩa.
- Pipeline phân tích lấy dữ liệu từ broker mà không được phản ánh trong sơ đồ.

### Bước 5 — Xác minh bằng dữ liệu thử được phép

Tạo một sự kiện thử với **định danh giả** trong môi trường phù hợp, theo dõi đường đi, thử thay đổi và xóa thông tin. Kiểm tra cache key/value, message header, log và DLQ trong phạm vi được phép. Nếu cần quan sát dữ liệu thực, chỉ truy cập mẫu cần thiết theo quy trình và quyền hạn hiện hành, tránh sao chép thông tin nhạy cảm vào ticket hoặc công cụ cá nhân.

### Bước 6 — Đối chiếu sơ đồ với thực tế và xác nhận chủ sở hữu

So sánh danh sách mong đợi với thành phần thực tế, ghi lại chỗ thiếu thông tin, người chịu trách nhiệm xác minh và biện pháp tạm thời. Cập nhật bản đồ khi thêm topic, consumer, SDK, namespace cache hoặc thay đổi thời hạn lưu.

## 7. Retention, TTL, eviction, compaction và xóa: không được dùng lẫn

Nhiều sự cố quyền riêng tư bắt đầu từ câu “dữ liệu này tự hết hạn rồi”, nhưng hệ thống có nhiều cơ chế vòng đời khác nhau.

| Cơ chế | Ý nghĩa kỹ thuật | Điều **không thể suy ra** |
| --- | --- | --- |
| **Message acknowledgment / delete-after-consume** | Consumer xác nhận hoàn tất theo cơ chế của queue; thông điệp có thể rời hàng đợi chính | Không chứng minh dữ liệu đã biến mất khỏi retry, DLQ, log, consumer hoặc bản sao |
| **Broker retention** | Broker giới hạn thời gian/kích thước giữ bản ghi theo cấu hình | Không tự áp dụng cho dữ liệu được consumer sao chép hoặc export |
| **Replay / offset reset** | Đọc lại sự kiện còn trong log | Không đồng nghĩa có thể xóa riêng từng người; có thể tái tạo dữ liệu cũ |
| **Log compaction** | Giữ/cập nhật bản ghi theo key theo cơ chế broker; có thể dùng tombstone trong một số mô hình | Không phải lệnh xóa tức thời ở mọi bản sao hoặc consumer; hành vi tùy cấu hình |
| **Cache TTL** | Giá trị hết hạn hợp lệ sau khoảng thời gian đã định | Không tự xóa dữ liệu tại database nguồn, log, snapshot hoặc mọi cache tầng khác |
| **Eviction** | Cache loại bỏ giá trị do áp lực bộ nhớ/chính sách | Không bảo đảm thời điểm xóa dự đoán được; giá trị có thể tồn tại lâu nếu không bị eviction |
| **Invalidation** | Đánh dấu hoặc loại bỏ cache entry khi dữ liệu đổi | Không mặc nhiên truyền tới mọi tầng cache, replica, browser hoặc bản sao lưu |
| **Backup retention** | Hệ thống giữ bản sao dự phòng theo lịch | Không bảo đảm bản sao đã bị loại ngay sau khi xóa ở hệ thống chính |
| **Purge / deletion workflow** | Quy trình xử lý kết thúc dữ liệu theo mục đích, phạm vi và nghĩa vụ áp dụng | Chỉ hoàn chỉnh nếu nêu được hệ thống được xử lý, ngoại lệ và cách kiểm chứng |

### 7.1. TTL không phải lời giải cho mọi yêu cầu xóa

Giả sử Redis cache thông tin hồ sơ có TTL 24 giờ. Khi người dùng đổi tên hiển thị, bản cache cũ có thể còn được dùng trong khoảng TTL nếu ứng dụng không invalidate. Nếu người dùng yêu cầu xóa tài khoản, chờ 24 giờ **không tự chứng minh** đã đáp ứng đúng yêu cầu và thời hạn pháp lý áp dụng; còn phải xét mức nhạy cảm, cách sử dụng, các bản sao và điều kiện cụ thể.

TTL cũng có thể được **gia hạn** bởi logic ứng dụng, hoặc dữ liệu hết hạn ở một key nhưng được tạo lại từ database/broker cũ. Vì vậy cần kiểm tra điều kiện tạo cache, refresh và invalidation.

### 7.2. Consumer xóa rồi, broker vẫn có thể lưu sự kiện

Trong một hệ thống streaming, consumer đọc sự kiện và ghi kết quả vào database không có nghĩa message đã biến mất khỏi log của broker. Các consumer khác có thể đọc lịch sử còn được lưu; offset thể hiện trạng thái tiêu thụ, không phải chính sách quyền riêng tư.

Mọi chính sách xóa cần xét **thời gian tồn tại tại broker**, khả năng replay, DLQ, export và những nơi consumer đã sao chép dữ liệu. Với hệ thống có chính sách compaction hoặc bản ghi tombstone, phải hiểu rõ hành vi và thời gian tác dụng thực tế của công nghệ/cấu hình đang dùng; không dùng một sự kiện xóa làm bằng chứng duy nhất rằng dữ liệu đã hết ở mọi nơi.

### 7.3. Cache persistence, replica và sao lưu

Cache phân tán có thể có replica và chế độ lưu trạng thái xuống đĩa. Nếu triển khai Redis với snapshot hoặc append-only persistence, dữ liệu có thể xuất hiện ở bản lưu hay replica tùy cấu hình. Nếu triển khai cache bộ nhớ thuần túy, vòng đời lại khác.

Bản đồ dữ liệu phải phân biệt:

- **Dữ liệu đang được ứng dụng đọc**.
- **Dữ liệu còn nằm trong bộ nhớ của cache hoặc node khác**.
- **Dữ liệu tồn tại trong snapshot, backup, log hoặc hệ thống quan sát**.
- **Dữ liệu có thể được tái tạo từ nguồn hoặc luồng sự kiện cũ**.

Chỉ dựa vào một lệnh xóa key hoặc giá trị TTL là không đủ để mô tả tất cả các lớp trên.

## 8. Privacy by Design cho event và cache

### 8.1. Chỉ phát dữ liệu cần cho consumer

Một mẫu phát sự kiện thiếu kiểm soát là gửi **toàn bộ bản ghi tài khoản** cho mọi thay đổi:

~~~~json
{
  "event_type": "profile.updated",
  "user_id": "user-42",
  "full_profile": {
    "email": "learner@example.test",
    "phone": "example-only",
    "birth_date": "2000-01-01",
    "home_address": "demo-address",
    "display_name": "Nguoi hoc mau"
  }
}
~~~~

Nếu consumer chỉ cần biết **tên hiển thị đã thay đổi**, việc gửi ngày sinh, địa chỉ hay số điện thoại là quá mức.

Một biến thể giảm dữ liệu:

~~~~json
{
  "event_type": "profile.display_name_changed",
  "event_version": 1,
  "user_ref": "internal-ref-42",
  "display_name": "Ten hien thi moi",
  "occurred_at": "2026-11-30T09:00:00+07:00"
}
~~~~

Trong một số thiết kế, consumer có thể chỉ cần ID và loại thay đổi rồi lấy thuộc tính tối thiểu qua API được phân quyền. Cách đó giảm dữ liệu trên broker nhưng tạo phụ thuộc giữa các dịch vụ, tải API và rủi ro truy cập mới; phải cân nhắc theo mục đích và yêu cầu vận hành.

### 8.2. Giới hạn người nhận ngay từ kiến trúc

- Tách topic/queue theo mục đích và phạm vi tiêu thụ khi hợp lý.
- Dùng tài khoản dịch vụ và ACL chỉ cho phép consumer đọc đúng nguồn cần thiết.
- Kiểm soát quyền đọc payload, xem header, quản trị DLQ và chạy replay.
- Đánh giá trước khi bổ sung subscriber mới vì đó có thể là **bên nhận dữ liệu mới**.
- Không dùng cùng một luồng dữ liệu cá nhân phong phú cho mọi nhu cầu phân tích chỉ vì thuận tiện.

### 8.3. Thiết kế cache tránh lộ và sai dữ liệu

- Không đưa thông tin nhạy cảm vào key, URL hoặc tên namespace.
- Phân tách cache theo tenant/user/ngữ cảnh quyền khi giá trị không thể dùng chung.
- Không cache phản hồi cá nhân hóa ở tầng dùng chung nếu không có thiết kế bảo đảm phạm vi phù hợp.
- Định nghĩa TTL theo mục đích và độ tươi dữ liệu cần thiết, đồng thời có invalidation trên thay đổi quan trọng.
- Cập nhật hoặc vô hiệu hóa cache khi quyền truy cập, trạng thái tài khoản hoặc sự đồng ý liên quan thay đổi.
- Kiểm tra backup, replica, log và dữ liệu trên thiết bị người dùng khi xây dựng cơ chế xóa.

### 8.4. Bảo vệ thông điệp và cache

Các kiểm soát bảo mật phù hợp có thể gồm mã hóa khi truyền, mã hóa lưu trữ, xác thực broker, quyền read/write tách biệt, bảo vệ secret, tách môi trường, audit log, hạn chế truy cập giao diện quản trị và xử lý sự cố.

**Mã hóa không thay thế giới hạn mục đích.** Một consumer được cấp quyền đọc hợp lệ vẫn có thể dùng thông tin vượt mục đích ban đầu. Quyền riêng tư yêu cầu cả kiểm soát kỹ thuật lẫn quy tắc sử dụng và trách nhiệm giải trình.

## 9. Xóa và chỉnh sửa dữ liệu xuyên queue/cache

Khi có yêu cầu hợp lệ của chủ thể dữ liệu hoặc khi dữ liệu hết mục đích, quy trình cần có khả năng tìm và xử lý dữ liệu liên quan trong toàn bộ các thành phần có thể kiểm soát, với ngoại lệ lưu giữ theo quy định áp dụng.

### 9.1. Một kịch bản xóa cần xử lý

Người học yêu cầu xóa tài khoản. Hệ thống lưu hồ sơ ở DB, phát sự kiện tới broker, cache tên hiển thị trong Redis và có consumer phân tích.

~~~~mermaid
sequenceDiagram
    participant U as Người học
    participant A as Dịch vụ tài khoản
    participant D as Database
    participant B as Broker
    participant C as Consumer
    participant K as Cache
    participant W as Đầu mối quyền riêng tư
    U->>A: Yêu cầu xóa hợp lệ
    A->>W: Xác định phạm vi, căn cứ và ngoại lệ
    W->>A: Cho phép thực hiện theo phạm vi
    A->>D: Xóa / giới hạn dữ liệu phù hợp
    A->>B: Phát tín hiệu xử lý xóa
    B->>C: Consumer nhận tín hiệu
    C->>K: Invalidate / purge bản cache liên quan
    C->>C: Xử lý bản sao hoặc dữ liệu phát sinh thuộc phạm vi
    C-->>A: Ghi nhận kết quả xử lý
    A-->>U: Phản hồi theo quy trình và thời hạn áp dụng
~~~~

**Đây là sơ đồ khái niệm**, không phải cam kết rằng một event xóa đủ để hoàn thành nghĩa vụ. Đối với broker còn lịch sử, consumer đã xuất dữ liệu hoặc DLQ tồn tại, cần kiểm tra các chính sách giữ dữ liệu tương ứng. Cũng phải xét trường hợp xóa thất bại một phần hoặc event xóa đến sau các sự kiện cập nhật đã được xếp hàng trước đó.

### 9.2. Ngăn dữ liệu tái xuất hiện khi replay

Một rủi ro tinh vi là **data resurrection**: hệ thống đã xóa dữ liệu ở kho hiện tại, nhưng consumer chạy lại sự kiện cũ và tái tạo thông tin.

Ví dụ thứ tự:

1. Ngày 1: broker lưu sự kiện `profile.created` chứa tên hiển thị.
2. Ngày 5: người học có yêu cầu xóa được chấp nhận; database và cache đã xóa.
3. Ngày 6: consumer mới chạy replay từ ngày 1 để xây lại bảng tổng hợp.
4. Consumer không nhận biết tài khoản đã bị xóa và ghi lại hồ sơ cũ.

Các chiến lược cần cân nhắc tùy kiến trúc:

- Có **cơ chế thể hiện trạng thái xóa** trong quá trình xử lý/replay để tránh khôi phục dữ liệu đã kết thúc xử lý, nhưng hạn chế dữ liệu phải giữ ở cơ chế này.
- Kiểm tra thứ tự sự kiện, phiên bản và trạng thái hiện hành trước khi cập nhật kho đích.
- Xây dựng quy trình xử lý dữ liệu cá nhân trong event history, DLQ và backup theo khả năng kỹ thuật và yêu cầu áp dụng.
- Kiểm thử xóa sau retry, sau replay và khi consumer hoạt động trở lại sau thời gian dài.
- Ghi nhận kết quả theo từng hệ thống và theo dõi phần chưa xử lý; không báo thành công chỉ vì database chính đã xóa.

Giữ một dấu hiệu nhằm ngăn tái tạo có thể vẫn là xử lý dữ liệu cá nhân. Thiết kế dấu hiệu này cần mục đích, cơ sở, quyền truy cập và thời gian lưu riêng, tránh giữ hồ sơ đầy đủ vô thời hạn dưới tên “tombstone”.

### 9.3. Sửa dữ liệu sai cũng phải đi qua các lớp trung gian

Khi người học cập nhật email hoặc đổi tên, cache cũ có thể hiển thị thông tin sai; message cập nhật có thể đến muộn hoặc bị retry. Cần xác định:

- Bản ghi nào là nguồn có thẩm quyền (source of truth).
- Consumer xử lý sự kiện trùng, đến muộn hoặc sai thứ tự thế nào.
- Cache được invalidate/update theo khóa và phạm vi nào.
- Dữ liệu suy luận hoặc bản sao phân tích dựa vào giá trị cũ có cần cập nhật không.
- Những trường hợp phải giữ lịch sử vì nghĩa vụ có căn cứ và giới hạn sử dụng lịch sử.

## 10. Rủi ro quyền riêng tư điển hình và biện pháp kiểm soát

| Tình huống | Tác động đối với cá nhân | Hướng kiểm soát |
| --- | --- | --- |
| Producer phát toàn bộ hồ sơ cho nhiều consumer | Thông tin bị chia sẻ nhiều hơn nhu cầu, khó kiểm soát bên nhận | Hợp đồng sự kiện tối thiểu, topic theo mục đích, hạn chế consumer |
| Queue lỗi giữ message chứa nội dung nhạy cảm không thời hạn | Dữ liệu còn tồn tại và nhiều người có thể đọc | Owner DLQ, retention rõ, xử lý lỗi và purge theo quy trình |
| Log lỗi chứa toàn bộ payload | Bản sao ngoài mục đích, mở rộng quyền truy cập | Redaction tại nguồn, logging tối thiểu, phân quyền và retention |
| Cache key chứa email hoặc từ khóa nhạy cảm | Định danh lộ trong công cụ quản trị/giám sát | Key ít thông tin, kiểm soát đọc key, tránh nhúng nội dung nhạy cảm |
| Cache kết quả cá nhân hóa dùng chung key | Người khác nhận dữ liệu không thuộc họ | Cache key theo phạm vi; xác thực/ủy quyền; kiểm thử cách ly người dùng |
| TTL dài, không invalidate khi quyền đổi | Tiếp tục hiển thị dữ liệu cũ hoặc trái phép | Event invalidate, TTL phù hợp, kiểm thử cấp lại/thu hồi quyền |
| Consumer replay sau khi xóa | Dữ liệu đã xóa được tái tạo | Kiểm soát replay, dấu hiệu xóa có giới hạn, kiểm thử phục hồi |
| SDK ngoài nhận sự kiện chi tiết | Theo dõi hoặc sử dụng ngoài mục đích | Kiểm tra schema, hợp đồng, dữ liệu tự động, quyền sử dụng tiếp |
| Snapshot cache lưu lâu không kiểm soát | Bản sao dữ liệu tồn tại ngoài kỳ vọng | Kiểm kê persistence và backup, retention, quyền truy cập và quy trình kết thúc |
| Báo cáo tổng hợp từ nhóm quá nhỏ | Có thể suy ngược dữ liệu từng cá nhân | Đánh giá nguy cơ nhận diện lại, ngưỡng tổng hợp và hạn chế lọc |

## 11. Case study: nền tảng học cập nhật email và đề xuất bài học

### 11.1. Kiến trúc ban đầu

Một nền tảng học có các thành phần:

- API tài khoản nhận email, tên hiển thị và lựa chọn nhận thông báo.
- Database hồ sơ là nguồn dữ liệu chính.
- Producer phát `user.updated` chứa toàn bộ hồ sơ vào broker.
- Consumer gửi thông báo qua đối tác email.
- Consumer thứ hai cập nhật cache hồ sơ trong Redis.
- Consumer thứ ba gửi sự kiện cho hệ thống phân tích để gợi ý bài học.
- Message lỗi được đẩy sang DLQ; công cụ giám sát ghi payload khi lỗi.
- TTL Redis là 7 ngày; chưa có cơ chế chủ động invalidation trên lệnh xóa.

**Yêu cầu quyền riêng tư:** người học cần hiểu dữ liệu dùng cho mục đích nào, có thể sửa email, thay đổi lựa chọn thông báo và yêu cầu xử lý/xóa dữ liệu theo quyền áp dụng.

### 11.2. Lập bản đồ dữ liệu theo trường

| Trường | Từ đâu đến? | Nơi xuất hiện | Câu hỏi cần giải quyết |
| --- | --- | --- | --- |
| Email | Người học cung cấp | DB, broker, consumer email, DLQ, log, đối tác gửi email | Có cần gửi cho consumer phân tích/cache không? |
| Tên hiển thị | Người học cung cấp | DB, broker, Redis, API, giao diện | Khi đổi tên/xóa tài khoản, cache được làm mới thế nào? |
| Mã tài khoản | Hệ thống tạo, liên kết cá nhân | DB, message key, consumer, cache key | Có thể giảm phạm vi liên kết và ai tra ngược được? |
| Lựa chọn thông báo | Người học đặt | DB, broker, consumer email | Thay đổi lựa chọn có được áp dụng trước khi gửi thông báo không? |
| Sự kiện học tập | Hệ thống quan sát | Broker, kho phân tích, mô hình đề xuất | Có cần định danh cấp cá nhân và lưu bao lâu? |
| Điểm gợi ý | Hệ thống suy luận | Cache, kho phân tích, trang đề xuất | Có chính xác, giải thích được và có cơ chế xử lý khi dữ liệu gốc đổi? |

### 11.3. Phương án cải tiến

**Đối với event:** tách `profile.display_name_changed`, `notification.preference_changed` và các sự kiện tiến độ theo mục đích; chỉ đưa những trường consumer cần nhận. Tránh phát toàn bộ hồ sơ cho mọi subscriber.

**Đối với thông báo:** consumer phải kiểm tra trạng thái hiện hành hoặc sử dụng cơ chế cập nhật phù hợp để không gửi thông báo trái với lựa chọn mới khi xử lý message cũ. Cần kiểm tra và quản trị dữ liệu chuyển cho nhà cung cấp.

**Đối với cache:** phân tách key theo phạm vi người dùng, đặt TTL tương xứng và invalidate khi tên, quyền hay trạng thái tài khoản thay đổi. Kiểm tra các tầng cache khác ngoài Redis.

**Đối với log và DLQ:** chỉ ghi mã lỗi và metadata cần thiết; bảo vệ payload khi cần lưu để sửa lỗi; xác định owner, quyền truy cập, thời hạn và quy trình xử lý cuối cùng.

**Đối với phân tích:** chỉ thu tiến độ và tín hiệu cần cho gợi ý; phân tích khả năng dùng số liệu tổng hợp cho nhu cầu đo chất lượng nội dung; đánh giá hệ quả nếu mô hình suy luận sai.

**Đối với xóa:** thiết lập quy trình theo dõi database, cache, DLQ, kho phân tích, đối tác và dữ liệu được phát sinh; kiểm thử sau replay để ngăn khôi phục thông tin cũ.

### 11.4. Tiêu chí chấp nhận trước khi phát hành

1. Có sơ đồ đường đi email, tên hiển thị và sự kiện học tập qua tất cả queue/cache liên quan.
2. Owner của từng topic, consumer, DLQ và namespace cache xác nhận mục đích, trường dữ liệu, quyền đọc và retention.
3. Không còn email trong luồng sự kiện gửi cho consumer không cần email.
4. Thay đổi lựa chọn thông báo, sửa tên và xóa hồ sơ tác động đúng tới cache cùng các hệ thống phụ thuộc.
5. Retry và replay không làm phát lại xử lý không phù hợp hoặc phục hồi dữ liệu đã kết thúc xử lý.
6. Log và công cụ giám sát không lưu trường cá nhân ngoài nhu cầu; việc truy cập được kiểm soát.
7. Có cách chứng minh các bước xử lý yêu cầu của chủ thể dữ liệu đã hoàn thành theo phạm vi và điều kiện áp dụng.

## 12. Đánh giá tác động quyền riêng tư (PIA/DPIA) cho queue và cache

Queue và cache thường xuyên thay đổi cấu hình, consumer và bên nhận. Vì vậy, đánh giá tác động quyền riêng tư nên xem xét ít nhất:

| Câu hỏi | Ý nghĩa |
| --- | --- |
| **Ai bị ảnh hưởng?** | Người dùng trực tiếp, người trong dữ liệu tải lên, người dùng chung thiết bị, bên thứ ba được nhắc tới |
| **Dữ liệu cá nhân nào?** | Cung cấp, quan sát, suy luận; trực tiếp/gián tiếp; nhạy cảm theo bối cảnh |
| **Mục đích nào?** | Chuyển việc, đồng bộ, cache, phân tích, thông báo, an ninh, hay mục đích mới |
| **Ai là bên nhận?** | Consumer, đội vận hành, nhà cung cấp, nhà thầu phụ, công cụ giám sát |
| **Dữ liệu tồn tại bao lâu?** | Broker retention, retry, DLQ, cache TTL, snapshot/backup và dữ liệu phía consumer |
| **Điều gì gây hại?** | Phơi lộ, theo dõi ngoài kỳ vọng, sử dụng sai mục đích, dữ liệu sai, tái tạo sau xóa |
| **Mức độ và khả năng?** | Quy mô, độ nhạy cảm, số bên nhận, mức chi tiết và khả năng phục hồi |
| **Kiểm soát nào?** | Giảm dữ liệu, phân quyền, mã hóa, ràng buộc bên nhận, invalidation, xóa, kiểm thử |
| **Rủi ro còn lại?** | Kho nào còn dữ liệu, giới hạn kỹ thuật nào chưa được xử lý, ai chịu trách nhiệm |
| **Khi nào đánh giá lại?** | Thêm consumer, bật log payload, đổi cấu hình retention, thêm cache hoặc mở rộng mục đích |

Việc có phải thực hiện PIA/DPIA chính thức, hình thức hồ sơ và nghĩa vụ thông báo phụ thuộc quy định, loại xử lý và bối cảnh cụ thể. Tư duy đánh giá tác động vẫn hữu ích ngay cả khi chưa phát sinh nghĩa vụ bắt buộc.

## 13. Các lỗi nhận thức thường gặp

**“Queue chỉ chuyển message nên không phải nơi lưu dữ liệu.”**  
Nhiều hệ thống có cơ chế lưu chờ, retry, DLQ hoặc retention/replay. Cần kiểm tra cấu hình và bản sao thực tế.

**“Consumer đã ack thì mọi bản sao đều biến mất.”**  
Ack liên quan đến cơ chế xử lý của queue; log, DLQ, dữ liệu downstream và bản lưu khác có vòng đời riêng.

**“Đặt TTL cho cache là đã xử lý xóa dữ liệu cá nhân.”**  
TTL không thay thế invalidation theo thay đổi, xóa ở nguồn và các bản sao, hoặc quy trình thực hiện quyền phù hợp.

**“Dữ liệu trong Redis chỉ là tạm thời, không cần kiểm kê.”**  
Cache có thể chứa tên, email, session, nội dung riêng; replica, snapshot và key cần được xem xét.

**“Đã thay email bằng user ID nên dữ liệu không còn nhận diện được.”**  
Nếu ID có thể liên kết với tài khoản, dữ liệu vẫn có thể liên quan đến cá nhân; phải đánh giá khả năng nhận diện trong bối cảnh.

**“Có thể luôn phát full object rồi để consumer chọn trường cần dùng.”**  
Toàn bộ object đã được chia sẻ cho broker và consumer; giảm dữ liệu nên thực hiện trước khi phát đi khi có thể.

**“Cấu hình mặc định của broker là đủ.”**  
Thời hạn giữ, replay, DLQ, backup và quyền có thể thay đổi theo triển khai. Cần kiểm tra hệ thống thực và điều kiện áp dụng.

**“Chỉ cơ sở dữ liệu chính cần xử lý khi người dùng yêu cầu xóa.”**  
Queue, cache, log, dữ liệu suy luận, bên nhận và bản sao vẫn có thể chứa thông tin cần quản trị theo phạm vi quyền.

## 14. Bài tập thực hành: khám phá dữ liệu trong queue và cache

Một hệ thống thương mại điện tử có kiến trúc sau:

1. API nhận email, địa chỉ giao hàng và giỏ hàng của khách.
2. Khi đặt hàng, producer phát `order.created` gồm toàn bộ thông tin đơn hàng.
3. Broker lưu sự kiện để hệ thống giao hàng, email và phân tích cùng tiêu thụ.
4. Consumer gửi email thỉnh thoảng gặp lỗi; message được đưa sang DLQ và log in nguyên payload.
5. Dịch vụ web cache đơn hàng gần nhất theo key `last-order:<email>` trong Redis với TTL 30 ngày.
6. CDN cache một số phản hồi API mà đội phát triển chưa xác định có chứa địa chỉ nhận hàng hay không.
7. Khách yêu cầu sửa địa chỉ, sau đó yêu cầu xóa dữ liệu theo quyền áp dụng.

### Nhiệm vụ

1. Vẽ sơ đồ producer → broker → consumer → kho/cache/đối tác, thêm mọi nhánh lỗi và bản sao có thể liên quan.
2. Liệt kê ít nhất sáu vị trí có thể chứa email hoặc địa chỉ, kể cả metadata, key, log và DLQ.
3. Chỉ ra ba quyết định chưa phù hợp với nguyên tắc giảm dữ liệu hoặc phân quyền theo mục đích.
4. Phân biệt TTL Redis, broker retention, xóa bản ghi đơn hàng và xóa dữ liệu tại đối tác.
5. Đề xuất quy trình kiểm tra việc sửa địa chỉ và xóa, bao gồm thử retry/replay và khả năng dữ liệu cũ tái xuất hiện.
6. Nêu hai câu hỏi cần gửi cho đội vận hành và hai câu hỏi cho nhà cung cấp/bên nhận dữ liệu.

<details>
<summary>Gợi ý đối chiếu</summary>

- Các điểm cần tìm gồm API và log request, database đơn hàng, payload và key/header của `order.created`, broker, consumer giao hàng/email/phân tích, DLQ, log lỗi, Redis key/value, CDN, kho dữ liệu downstream và bản sao lưu.
- Event phân tích có thể không cần địa chỉ giao hàng đầy đủ; nên thiết kế sự kiện hoặc bộ dữ liệu riêng cho từng mục đích. Log in payload là nguồn sao chép không cần thiết. Cache key dùng email tạo thêm bề mặt phơi lộ.
- Thời hạn TTL không đảm bảo xóa ngay khi thay đổi địa chỉ hoặc có yêu cầu hợp lệ. Broker retention và bản dữ liệu tại đối tác là những phạm vi khác nhau.
- Cần xem có consumer xử lý sự kiện cũ sau khi địa chỉ đã đổi không; cache có invalidation không; DLQ có hạn lưu và quy trình xóa không; CDN có cache nhầm dữ liệu riêng tư không; nhà cung cấp xử lý yêu cầu nào.
- Hỏi đội vận hành: retention thực tế của topic, DLQ, log và cache là gì? Có replica, backup, replay/export nào? Hỏi bên nhận: dùng dữ liệu cho mục đích nào, có chia sẻ tiếp không? Xóa/giới hạn dữ liệu theo quy trình và thời hạn nào?

</details>

## 15. Checklist dùng khi review queue/cache

Trước khi đưa một luồng bất đồng bộ hoặc cache vào production:

- [ ] Đã biết **mục đích** và người chịu trách nhiệm cho từng queue, topic, consumer và cache namespace.
- [ ] Đã kiểm kê **payload, header, key, routing metadata** và mọi trường có thể nhận diện cá nhân.
- [ ] Đã kiểm tra **retry, DLQ, replay, log, trace, export** và kho downstream.
- [ ] Đã khám phá **local cache, distributed cache, API/CDN/browser cache**, nếu tồn tại trong luồng.
- [ ] Đã giảm dữ liệu **trước khi phát message** và trước khi ghi vào cache khi có thể.
- [ ] Đã kiểm soát **bên nhận, ACL và quyền đọc payload**, kể cả công cụ quản trị.
- [ ] Đã xem xét mã hóa, bảo mật tài khoản dịch vụ, cách ly môi trường và kiểm soát truy cập.
- [ ] Đã xác minh **retention, TTL, eviction, invalidation, compaction, backup** theo hành vi thực tế.
- [ ] Đã thiết kế việc **sửa, giới hạn, xóa** dữ liệu xuyên các thành phần liên quan theo quyền/nghĩa vụ áp dụng.
- [ ] Đã thử **retry, replay, lỗi xử lý và consumer chạy trễ** sau khi dữ liệu thay đổi hoặc bị xóa.
- [ ] Đã kiểm tra nội dung cá nhân hóa không bị cache hoặc trả nhầm sang người khác.
- [ ] Có biện pháp ngăn/giảm **tái tạo dữ liệu đã xóa** và cách xử lý ngoại lệ có căn cứ.
- [ ] Đã đánh giá **rủi ro đối với con người**, không chỉ khả năng hệ thống hoạt động nhanh và ổn định.
- [ ] Có bằng chứng kiểm tra và lịch rà soát khi thêm consumer, SDK, thay đổi lưu giữ hoặc mở rộng mục đích.

## 16. Thuật ngữ và điều cần ghi nhớ

| Thuật ngữ | Giải thích |
| --- | --- |
| **Producer / Consumer** | Thành phần phát / nhận và xử lý thông điệp trong luồng bất đồng bộ |
| **Broker / Topic / Queue** | Thành phần hoặc tài nguyên trung gian quản lý, phân phối, có thể lưu thông điệp tùy thiết kế |
| **Payload / Header / Message key** | Nội dung, thông tin phụ và khóa của message; đều có thể chứa dữ liệu cá nhân |
| **Retry / DLQ** | Cơ chế thử lại / hàng đợi giữ thông điệp xử lý lỗi để xử lý tiếp |
| **Retention** | Chính sách giữ dữ liệu/thông điệp theo thời gian, kích thước hoặc quy tắc của hệ thống |
| **Replay / Offset** | Đọc lại dữ liệu còn lưu / chỉ dấu vị trí đã đọc trong một số hệ thống streaming |
| **Cache TTL / Eviction** | Thời gian hết hạn / loại khỏi cache theo chính sách bộ nhớ; không phải xóa toàn hệ thống |
| **Cache invalidation** | Loại bỏ hoặc đánh dấu cache cũ khi dữ liệu nguồn, quyền hoặc trạng thái thay đổi |
| **Compaction / Tombstone** | Cơ chế tối ưu/đánh dấu xóa theo key ở một số hệ thống; tác dụng và thời gian phụ thuộc triển khai |
| **Data inventory / Data flow map** | Bảng kiểm kê dữ liệu / sơ đồ nguồn, luồng truyền, nơi lưu, bên nhận và điểm kết thúc |
| **Data resurrection** | Dữ liệu đã xử lý xóa bị tái tạo từ sự kiện, backup hoặc bản sao cũ |
| **Privacy by Design** | Đưa giới hạn mục đích, giảm dữ liệu, bảo vệ quyền và quản trị vòng đời vào thiết kế từ đầu |

**Điểm kết luận:** message queue và cache là những điểm có thể xử lý, sao chép, giữ và tái tạo dữ liệu cá nhân. Muốn bảo vệ quyền riêng tư, phải lập bản đồ cả **message, metadata, các tầng cache, đường lỗi, dữ liệu phía consumer và cơ chế phục hồi**, rồi gắn chúng với mục đích, chủ sở hữu, quyền truy cập, thời hạn lưu và quy trình xử lý quyền của chủ thể dữ liệu.

### Tài liệu đọc thêm

- [NIST Privacy Framework](https://www.nist.gov/privacy-framework) — cách quản trị rủi ro quyền riêng tư trong các hoạt động xử lý dữ liệu.
- [Apache Kafka Documentation](https://kafka.apache.org/documentation/) — tham khảo hành vi retention, log compaction và consumer theo phiên bản đang sử dụng.
- [Redis Documentation](https://redis.io/docs/latest/) — tham khảo TTL, eviction, persistence, replication và kiểm soát truy cập theo cấu hình cụ thể.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) — thực hành ghi log hạn chế dữ liệu nhạy cảm và bảo vệ thông tin vận hành.

> **Lưu ý áp dụng:** nội dung này là hướng dẫn kỹ thuật và nhận diện rủi ro. Quyền của chủ thể dữ liệu, cơ sở xử lý, thời hạn và ngoại lệ lưu giữ, nghĩa vụ đánh giá tác động và thông báo phải được xác định theo pháp luật, hợp đồng và chính sách thực sự áp dụng cho hệ thống. Các ví dụ về broker/cache không thay thế tài liệu chính thức của công nghệ và phiên bản đang triển khai.
