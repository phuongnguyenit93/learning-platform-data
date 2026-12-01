# Xử lý sự kiện lặp, đến sai thứ tự và kết quả bị gửi lại

Trong Internal Developer Platform (IDP), các thành phần thường trao đổi với nhau bằng sự kiện bất đồng bộ. Một yêu cầu tạo dịch vụ có thể phát sinh sự kiện tạo repository, cấp môi trường, đăng ký catalog, triển khai và kiểm tra trạng thái. Các sự kiện này đi qua broker, queue, worker, workflow engine và controller. Mạng có thể gián đoạn, worker có thể khởi động lại, acknowledgement có thể bị mất và nhiều consumer có thể xử lý song song. Vì vậy, cùng một sự kiện có thể được giao nhiều lần, hoặc các sự kiện liên quan có thể đến không theo thứ tự mà nghiệp vụ mong đợi.

Hệ thống cần xử lý được ba tình huống: **sự kiện lặp**, **sự kiện đến sai thứ tự** và **kết quả bị gửi lại sau retry hoặc replay**. Đây không phải những trường hợp hiếm có thể giải quyết bằng cách tăng timeout. Chúng là đặc tính bình thường của hệ thống phân tán và cần được đưa vào thiết kế dữ liệu, consumer, workflow và quy trình vận hành.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, xử lý đúng các tình huống này giúp những luồng self-service như tạo dịch vụ, cấp tài nguyên và triển khai không tạo tài nguyên trùng, không ghi đè trạng thái mới bằng sự kiện cũ và vẫn phục hồi được khi một thành phần thất bại giữa chừng.

## Phân biệt sự kiện lặp, redelivery, retry và replay

Những khái niệm này có liên quan nhưng không đồng nghĩa. Nếu không phân biệt chúng, hệ thống dễ bỏ qua một hành động hợp lệ hoặc thực hiện một side effect nhiều lần.

| Tình huống | Điều xảy ra | Ví dụ |
|---|---|---|
| Duplicate event | Cùng một sự kiện logic được phát hành nhiều lần | Producer tạo hai bản ghi thông báo cho cùng một thay đổi |
| Redelivery | Broker giao lại cùng message vì chưa nhận được acknowledgement hợp lệ | Worker đã xử lý nhưng mất kết nối trước khi ACK |
| Retry | Một lần xử lý thất bại được thử lại | Consumer gọi API cloud gặp timeout rồi thực hiện lại |
| Replay | Sự kiện cũ được phát lại có chủ đích để dựng lại projection hoặc khôi phục dữ liệu | Nạp lại event log để xây dựng service catalog projection mới |
| Out-of-order delivery | Các sự kiện liên quan được xử lý theo thứ tự khác với thứ tự nghiệp vụ | EnvironmentReady đến trước RepositoryCreated |
| Repeated command | Người dùng hoặc client gửi lại cùng ý định nghiệp vụ | Pipeline retry yêu cầu tạo preview environment sau timeout |

Redelivery thường giữ nguyên định danh message vì đó vẫn là cùng một sự kiện được giao lại. Retry có thể chỉ là lần thử tiếp theo của cùng consumer đối với message đó. Replay là một hoạt động có chủ đích và có thể diễn ra sau nhiều ngày, nhiều tháng hoặc trong một consumer generation mới.

Repeated command lại xuất phát từ phía caller. Ví dụ, người dùng nhấn nút tạo database hai lần hoặc pipeline gửi lại POST vì không nhận được response. Trong trường hợp này, event deduplication đơn thuần chưa đủ; API cần idempotency key hoặc business uniqueness để nhận diện cùng một ý định tạo tài nguyên.

## Vì sao hệ thống phân tán thường giao sự kiện nhiều lần?

Giả sử consumer nhận một message, cập nhật database thành công rồi gửi acknowledgement cho broker. Nếu kết nối bị đứt sau khi database commit nhưng trước khi broker nhận ACK, broker không biết công việc đã hoàn tất. Khi visibility timeout hoặc lease hết hạn, message có thể được giao lại cho consumer khác.

Một tình huống khác xảy ra ở producer. Ứng dụng ghi dữ liệu vào database rồi publish event. Nếu database commit thành công nhưng publish thất bại, trạng thái đã đổi nhưng event chưa được gửi. Nếu producer publish thành công nhưng không ghi nhận được kết quả, nó có thể publish lại. Hai hệ thống độc lập không tự động có một transaction nguyên tử bao trùm cả database và broker.

Các nguyên nhân thường gặp gồm:

- Worker bị dừng hoặc restart trong lúc xử lý.
- ACK bị mất hoặc đến broker quá muộn.
- Visibility timeout ngắn hơn thời gian xử lý thực tế.
- Producer retry sau timeout mà không giữ nguyên event identity.
- Publisher đọc lại outbox record vì chưa ghi nhận được trạng thái đã gửi.
- Broker redeliver message sau khi consumer mất lease.
- Consumer chạy song song và cùng nhận những message liên quan.
- Operator chủ động redrive message từ dead-letter queue.

Vì vậy, nhiều broker và hệ thống message cung cấp delivery semantics kiểu at-least-once: message được giao ít nhất một lần khi hệ thống phục hồi theo các điều kiện của broker, nhưng consumer phải chấp nhận khả năng nhận nhiều lần.

## Delivery semantics và giới hạn của exactly-once

Có ba cách mô tả phổ biến:

- **At-most-once:** message được giao tối đa một lần; nếu lỗi xảy ra ở thời điểm không thuận lợi, message có thể bị mất.
- **At-least-once:** message có thể được giao nhiều lần; consumer cần xử lý duplicate an toàn.
- **Exactly-once:** hệ thống đảm bảo một hiệu ứng được tính đúng một lần trong một phạm vi transaction và cơ chế cụ thể.

Cần thận trọng với tuyên bố exactly-once. Broker có thể hỗ trợ transaction hoặc exactly-once processing trong phạm vi đọc và ghi của chính broker. Điều đó không tự động bao gồm transaction với database nghiệp vụ, API cloud, hệ thống quản lý mã nguồn hoặc dịch vụ gửi email.

Ví dụ, broker có thể đảm bảo một message được commit đúng một lần trong topic đích, nhưng nếu consumer gọi API tạo database bên ngoài rồi crash trước khi commit offset, lần xử lý tiếp theo vẫn có thể gọi API đó lần nữa.

Một mục tiêu thực tế là **effectively-once business effect** trong một phạm vi được xác định: dùng delivery at-least-once, event identity ổn định, inbox/deduplication nguyên tử với cập nhật dữ liệu, và idempotency ở các hệ thống bên ngoài. Cần ghi rõ phạm vi nào được bảo vệ và phạm vi nào vẫn có thể tạo side effect lặp.

## Phân biệt các loại định danh

Thiết kế định danh rõ ràng là bước đầu tiên để xử lý sự kiện lặp và sự kiện đến muộn.

| Định danh | Đại diện cho điều gì | Có giữ nguyên khi redelivery? |
|---|---|---|
| Request ID | Một lần gọi API hoặc yêu cầu từ client | Có nếu cùng request được theo dõi; request mới có thể có ID mới |
| Idempotency key | Một ý định nghiệp vụ mà client muốn thực hiện đúng một lần | Có khi client retry cùng ý định |
| Operation ID | Một quy trình bất đồng bộ đang được theo dõi | Có trong suốt vòng đời operation |
| Event ID | Một sự kiện logic cụ thể | Phải giữ nguyên khi cùng event được publish lại hoặc redeliver |
| Aggregate ID | Đối tượng nghiệp vụ mà sự kiện nói về | Giữ nguyên giữa các sự kiện của cùng đối tượng |
| Aggregate sequence/version | Vị trí của sự kiện trong luồng thay đổi của aggregate | Tăng theo quy tắc đã định nghĩa |
| Delivery attempt | Số lần broker hoặc consumer giao/thử message | Thay đổi theo mỗi lần giao hoặc thử |
| Correlation ID | Nhóm các thao tác liên quan trong cùng hành trình | Thường giữ nguyên xuyên suốt hành trình |
| Causation ID | Sự kiện hoặc yêu cầu trực tiếp gây ra sự kiện hiện tại | Thay đổi theo quan hệ nguyên nhân |

Không dùng delivery attempt làm event identity. Một event được giao lần đầu và giao lại lần thứ ba vẫn là cùng một event. Nếu mỗi lần retry tạo event ID mới, consumer sẽ không nhận ra đó là cùng một sự kiện.

Cũng không nên dùng aggregate ID làm deduplication key duy nhất. Một dịch vụ có thể phát sinh hàng nghìn sự kiện khác nhau trong vòng đời; loại bỏ tất cả sự kiện sau lần đầu sẽ làm mất thay đổi hợp lệ.

## Thiết kế event envelope có đủ thông tin

Một event envelope nên chứa metadata cần thiết để consumer xác định danh tính, nguồn gốc, thứ tự và ngữ cảnh xử lý.

Ví dụ:

~~~json
{
  "eventId": "evt-01JQ8D7M2A",
  "eventType": "platform.environment.ready",
  "schemaVersion": 2,
  "occurredAt": "2026-12-01T03:10:00Z",
  "publishedAt": "2026-12-01T03:10:02Z",
  "aggregate": {
    "type": "service",
    "id": "svc-orders-api",
    "sequence": 18
  },
  "correlationId": "op-create-orders-api",
  "causationId": "evt-environment-provision-requested",
  "producer": "environment-controller",
  "payload": {
    "environmentId": "env-orders-dev",
    "phase": "Ready"
  }
}
~~~

Đây là cấu trúc minh họa. Contract thực tế cần quy định rõ:

- Event ID duy nhất và không thay đổi khi publish lại cùng event.
- Event type ổn định, có schema version.
- Aggregate ID xác định đối tượng mà event thuộc về.
- Sequence được cấp theo một quy tắc có thể kiểm chứng.
- Occurred-at là thời điểm nghiệp vụ xảy ra; published-at là thời điểm phát hành.
- Correlation ID và causation ID hỗ trợ truy vết.
- Producer xác định nguồn phát sự kiện.
- Payload không chứa secret hoặc dữ liệu nhạy cảm không cần thiết.

Không dùng timestamp làm thứ tự duy nhất. Đồng hồ giữa các máy có thể lệch; một sự kiện xảy ra trước có thể được publish hoặc xử lý sau. Với các thay đổi cần thứ tự theo từng dịch vụ, sequence hoặc version của aggregate thường đáng tin cậy hơn.

## Chống xử lý trùng ở consumer bằng inbox

Một consumer idempotent có thể nhận cùng event nhiều lần nhưng chỉ áp dụng hiệu ứng nghiệp vụ một lần trong phạm vi được kiểm soát.

Một cách triển khai phổ biến là dùng bảng inbox hoặc bảng deduplication. Mỗi consumer lưu event ID đã xử lý. Khóa duy nhất có thể gồm consumer name và event ID, vì hai consumer khác nhau có thể cần xử lý cùng một event cho hai mục đích khác nhau.

Ví dụ schema:

~~~sql
CREATE TABLE processed_events (
    consumer_name   VARCHAR(120) NOT NULL,
    event_id        VARCHAR(160) NOT NULL,
    processed_at    TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Consumer thực hiện việc ghi nhận event và cập nhật dữ liệu nghiệp vụ trong cùng một transaction database:

~~~sql
BEGIN;

WITH inserted AS (
    INSERT INTO processed_events (
        consumer_name,
        event_id,
        processed_at
    )
    VALUES (
        'service-catalog-projector',
        'evt-01JQ8D7M2A',
        CURRENT_TIMESTAMP
    )
    ON CONFLICT DO NOTHING
    RETURNING event_id
)
UPDATE service_catalog
SET environment_status = 'Ready'
WHERE service_id = 'svc-orders-api'
  AND EXISTS (SELECT 1 FROM inserted);

COMMIT;
~~~

Đoạn SQL trên minh họa theo cú pháp PostgreSQL: CTE chỉ trả về dòng khi event ID mới được ghi nhận, vì vậy UPDATE chỉ chạy trong trường hợp đó. Nếu event đã tồn tại, consumer không cập nhật projection lần nữa và có thể ACK sau khi xác định transaction không còn công việc cần thực hiện.

Điểm quan trọng là bản ghi inbox và thay đổi nghiệp vụ phải commit nguyên tử. Nếu chỉ ghi inbox trước rồi cập nhật business data sau, process có thể crash giữa hai thao tác. Lần redelivery tiếp theo thấy event đã có trong inbox và bỏ qua, trong khi business data chưa được cập nhật. Nếu cập nhật business data trước rồi mới ghi inbox trong transaction khác, crash có thể khiến hiệu ứng bị lặp.

Thứ tự xử lý thường là:

1. Nhận message và xác thực schema.
2. Bắt đầu transaction.
3. Thử ghi event ID vào inbox với unique constraint.
4. Nếu event mới, kiểm tra version và áp dụng business update.
5. Ghi các event phát sinh tiếp theo vào outbox nếu cần.
6. Commit transaction.
7. Chỉ sau khi commit bền vững mới ACK message.

Nếu process crash sau bước 6 nhưng trước bước 7, broker có thể giao lại message. Consumer sẽ nhận ra event ID đã xử lý và không lặp business update.

## Idempotency ở các side effect bên ngoài database

Inbox transaction chỉ bảo vệ được hiệu ứng nằm trong cùng database transaction. Nếu consumer gọi một API bên ngoài, ví dụ tạo database trên cloud, gửi email hoặc tạo repository, không thể giả định transaction database sẽ bao trùm side effect đó.

Một tình huống nguy hiểm:

1. Consumer gọi API cloud tạo database.
2. Cloud tạo database thành công.
3. Response bị mất do timeout.
4. Consumer không biết thao tác đã hoàn tất hay chưa.
5. Consumer retry và tạo database thứ hai.

Cách xử lý gồm:

- Gửi idempotency key ổn định tới provider nếu API hỗ trợ.
- Dùng business key và unique constraint ở phía hệ thống sở hữu tài nguyên.
- Dùng resource name ổn định, có thể truy vấn trước khi tạo.
- Lưu operation state và kết quả provider ID để reconcile khi timeout.
- Nếu không thể bảo đảm idempotency ở provider, xây dựng bước kiểm tra và đối soát trước khi retry.

Ví dụ, khi tạo môi trường cho service, có thể dùng khóa nghiệp vụ gồm service ID, environment name và lifecycle generation. Hai request trùng ý định sẽ cùng tham chiếu một resource identity. Tuy nhiên, nếu người dùng thực sự muốn tạo một preview environment mới cho commit khác, generation hoặc source revision cần phân biệt yêu cầu mới đó.

Không nên dùng payload hash đơn giản làm business key cho mọi trường hợp. Hai yêu cầu có payload giống nhau đôi khi vẫn là hai hành động hợp lệ khác nhau. Khóa nghiệp vụ phải phản ánh ý nghĩa và phạm vi duy nhất của domain.

## Ngăn duplicate từ phía producer bằng transactional outbox

Producer thường phải cập nhật dữ liệu nghiệp vụ và phát event tương ứng. Nếu thực hiện hai thao tác độc lập, hệ thống có thể rơi vào hai trạng thái không nhất quán:

- Database đã commit nhưng event không được publish.
- Event đã publish nhưng database transaction bị rollback.

Transactional outbox giải quyết bằng cách ghi thay đổi nghiệp vụ và outbox record trong cùng một transaction:

~~~sql
BEGIN;

UPDATE services
SET status = 'READY',
    version = version + 1
WHERE service_id = 'svc-orders-api';

INSERT INTO outbox_events (
    event_id,
    aggregate_id,
    aggregate_sequence,
    event_type,
    payload,
    created_at
)
VALUES (
    'evt-01JQ8D7M2A',
    'svc-orders-api',
    18,
    'platform.environment.ready',
    '{"environmentId":"env-orders-dev"}',
    CURRENT_TIMESTAMP
);

COMMIT;
~~~

Publisher riêng đọc outbox, gửi event đến broker rồi đánh dấu record đã được gửi. Nếu publisher gửi thành công nhưng crash trước khi cập nhật trạng thái sent, nó có thể gửi lại cùng outbox record. Vì event ID không đổi, consumer có thể deduplicate lần gửi lại.

Outbox không loại bỏ duplicate ở tầng broker; nó giúp producer không mất event giữa database commit và publish, đồng thời giữ được event identity ổn định. Consumer vẫn cần idempotency.

## Xử lý sự kiện đến sai thứ tự

Sự kiện đến sai thứ tự có thể làm trạng thái bị lùi hoặc vi phạm điều kiện nghiệp vụ.

Ví dụ, một service có các sự kiện:

1. ServiceRequested, sequence 15.
2. RepositoryCreated, sequence 16.
3. EnvironmentProvisioned, sequence 17.
4. EnvironmentReady, sequence 18.

Nếu EnvironmentReady đến trước RepositoryCreated, consumer có thể đánh dấu service sẵn sàng khi repository và pipeline chưa được thiết lập. Nếu một sự kiện trạng thái cũ đến sau sự kiện mới, consumer có thể ghi đè Ready bằng Provisioning.

Có một số chiến lược để xử lý.

### Phân vùng theo aggregate key

Nếu broker hỗ trợ partition hoặc routing key, dùng aggregate ID làm key để các sự kiện của cùng một service được đưa vào cùng partition. Broker có thể duy trì thứ tự trong phạm vi partition đó.

Cách này không bảo đảm thứ tự toàn cục giữa các service. Nó cũng không tự giải quyết việc consumer xử lý song song rồi hoàn tất theo thứ tự khác nhau. Nếu một consumer group cho phép nhiều message của cùng aggregate chạy đồng thời, cần serial processing theo key hoặc kiểm tra sequence ở phía database.

### Dùng sequence hoặc version của aggregate

Mỗi event trong một aggregate stream nên có sequence tăng theo quy tắc được công bố. Consumer lưu sequence cuối đã áp dụng.

Một quy tắc đơn giản:

| Sequence nhận được | Sequence hiện tại | Cách xử lý |
|---|---|---|
| Bằng sequence kế tiếp | N + 1 | Áp dụng và tăng sequence |
| Nhỏ hơn hoặc bằng sequence đã áp dụng | ≤ N | Kiểm tra duplicate/stale; không ghi đè trạng thái mới |
| Lớn hơn sequence kế tiếp | > N + 1 | Phát hiện gap; chờ hoặc lấy sự kiện còn thiếu |

Sequence phải phản ánh đúng luồng event mà consumer đang xử lý. Nếu aggregate version tăng cho cả những thay đổi không phát event, consumer có thể thấy gap giả. Trong trường hợp đó, dùng event sequence riêng hoặc quy tắc predecessor rõ ràng.

Nếu cùng một sequence xuất hiện với hai event ID khác nhau, cần coi đây là xung đột dữ liệu hoặc lỗi producer và đưa vào điều tra, thay vì âm thầm chọn một event.

### Buffer sự kiện đến sớm

Khi event sequence 18 đến trước sequence 17, consumer có thể lưu event 18 vào vùng pending hoặc retry queue, rồi chờ event 17. Sau khi sequence 17 được áp dụng, consumer xử lý tiếp sequence 18.

Buffer cần có giới hạn:

- Giới hạn số sự kiện chờ trên mỗi aggregate.
- Giới hạn thời gian chờ một gap.
- Cảnh báo khi gap kéo dài.
- Cơ chế lấy lại sự kiện bị thiếu từ event store hoặc producer.
- Quy trình xử lý khi không thể phục hồi sequence còn thiếu.

Không nên giữ message trong memory vô thời hạn. Pending event cần được lưu bền vững hoặc được broker giữ lại theo cơ chế retry có kiểm soát.

### Bỏ qua sự kiện cũ khi nghiệp vụ cho phép

Với một số projection chỉ cần trạng thái mới nhất, event có sequence nhỏ hơn hoặc bằng version đã áp dụng có thể được bỏ qua sau khi xác minh. Ví dụ, projection trạng thái môi trường đã ở generation 8 thì event cập nhật generation 6 không nên ghi đè.

Tuy nhiên, không phải event cũ nào cũng có thể bỏ qua. Một event cũ có thể chứa side effect độc lập như ghi nhận thanh toán, audit hoặc phát hành thông báo bắt buộc. Quy tắc bỏ qua cần dựa trên ngữ nghĩa nghiệp vụ, không chỉ dựa trên timestamp hoặc việc version hiện tại lớn hơn.

### Thiết kế phép cập nhật có tính giao hoán khi phù hợp

Nếu hai cập nhật có thể áp dụng theo bất kỳ thứ tự nào mà kết quả vẫn như nhau, hệ thống có thể giảm phụ thuộc vào thứ tự. Ví dụ, cộng dồn một tập hợp các nhãn duy nhất có thể được thiết kế bằng set union.

Ngược lại, các chuyển trạng thái như Requested → Provisioning → Ready → Deleted có thứ tự và điều kiện rõ. Không nên giả định chúng giao hoán. Với các trạng thái này, dùng state machine, sequence và validation transition.

## Timestamp, event time và sự kiện đến muộn

Cần phân biệt ít nhất ba thời điểm:

- **Occurred time:** thời điểm sự kiện xảy ra trong nghiệp vụ.
- **Published time:** thời điểm producer gửi sự kiện.
- **Processed time:** thời điểm consumer xử lý.

Chúng có thể khác nhau đáng kể. Một event có occurred time sớm nhưng được publish muộn do outbox publisher bị gián đoạn. Một consumer có thể xử lý event sau nhiều phút vì backlog. Đồng hồ giữa các hệ thống cũng có thể lệch.

Với cập nhật trạng thái aggregate, sequence hoặc version thường là căn cứ thứ tự chính. Với phân tích streaming theo cửa sổ thời gian, event time có thể quan trọng hơn processing time. Khi đó, hệ thống có thể dùng watermark để quyết định đã chờ đủ lâu trước khi đóng một cửa sổ dữ liệu.

Watermark và allowed lateness phù hợp với bài toán phân tích sự kiện đến muộn, như thống kê số lần deploy theo giờ. Chúng không thay thế sequence hoặc state transition validation cho thao tác cấp phát tài nguyên.

Nếu một event đến muộn sau khi projection đã được tổng hợp, hệ thống cần có chính sách: cập nhật bù, tính lại cửa sổ, phát correction event hoặc ghi nhận ngoại lệ. Không nên âm thầm bỏ mọi event cũ chỉ vì thời điểm xử lý đã trễ.

## Retry, acknowledgement và dead-letter queue

Retry là cần thiết khi lỗi tạm thời, nhưng retry không đúng cách có thể làm tăng duplicate, tạo tải đột biến hoặc che giấu lỗi dữ liệu.

Một consumer nên phân loại lỗi:

- Lỗi tạm thời như timeout, rate limit hoặc dịch vụ phụ thuộc tạm thời không sẵn sàng: có thể retry với backoff.
- Lỗi dữ liệu hoặc schema không hợp lệ: không retry liên tục nếu dữ liệu không thay đổi.
- Lỗi quyền hoặc policy: cần sửa quyền hoặc quyết định nghiệp vụ trước khi thử lại.
- Kết quả không xác định: cần truy vấn trạng thái provider trước khi lặp side effect.

Backoff thường dùng exponential delay kết hợp jitter để nhiều worker không retry cùng thời điểm. Cần giới hạn số lần retry hoặc tổng thời gian thử, đồng thời gia hạn visibility timeout/lease nếu xử lý lâu hơn dự kiến.

ACK chỉ nên được gửi sau khi hiệu ứng nghiệp vụ đã được commit bền vững hoặc sau khi công việc được chuyển giao an toàn cho một cơ chế lưu trữ tiếp tục xử lý. ACK trước khi commit có thể làm mất message khi consumer crash.

Sau số lần thử hoặc điều kiện lỗi được định nghĩa, message có thể được chuyển vào dead-letter queue (DLQ). DLQ cần giữ nguyên event ID, aggregate ID, sequence, correlation ID, số lần giao, lỗi cuối và thời điểm. Operator cần phân loại nguyên nhân, sửa dữ liệu hoặc dependency, rồi redrive theo quy trình được kiểm soát.

Redrive nên giữ nguyên event ID của sự kiện gốc. Nếu redrive tạo event ID mới tùy tiện, deduplication sẽ không còn nhận ra lần xử lý trước. Nếu muốn chạy lại với logic consumer mới, hãy xác định rõ consumer generation hoặc projection generation.

## Replay có chủ đích và xây dựng lại projection

Replay thường được dùng để:

- Xây dựng projection mới từ event history.
- Sửa lỗi logic consumer và tính lại dữ liệu.
- Khôi phục sau khi projection bị xóa hoặc hỏng.
- Backfill dữ liệu cho tính năng mới.
- Điều tra sự cố bằng cách tái tạo trạng thái tại một thời điểm.

Replay cần được phân biệt với redelivery thông thường. Một consumer đã xử lý event trước đó có thể deduplicate event khi replay vào cùng projection. Đây thường là hành vi đúng nếu mục tiêu là tránh áp dụng lại side effect.

Nếu cần dựng lại projection, có thể tạo một projection generation mới với inbox namespace riêng, chạy replay vào vùng dữ liệu mới, kiểm tra kết quả rồi chuyển traffic hoặc đổi con trỏ đọc. Cách này tránh phải xóa bừa bảng deduplication đang bảo vệ hệ thống production.

Replay không nên gửi lại email, tạo tài nguyên cloud hoặc triển khai ứng dụng như thể các sự kiện vừa mới xảy ra. Consumer cần phân biệt projection update với side effect. Những side effect không cần chạy lại có thể bị vô hiệu hóa trong replay mode hoặc được chuyển qua một luồng kiểm soát riêng.

Schema event cũng có vòng đời. Consumer replay có thể gặp event schema cũ. Cần dùng schema registry, upcaster hoặc logic tương thích để chuyển event cũ sang dạng mà projection hiện tại hiểu được. Không sửa lịch sử event tùy tiện; mọi chuyển đổi cần có thể truy vết và kiểm thử.

## Ví dụ trong IDP: tạo môi trường cho một dịch vụ

Giả sử developer gửi yêu cầu tạo preview environment cho service orders-api. API tiếp nhận request và tạo operation. Workflow phát sự kiện EnvironmentProvisionRequested. Controller cấp namespace và tài nguyên; sau đó phát EnvironmentReady. Catalog consumer cập nhật trạng thái môi trường và pipeline tiếp tục triển khai.

Một số tình huống có thể xảy ra:

| Tình huống | Rủi ro | Cách xử lý |
|---|---|---|
| EnvironmentProvisionRequested được giao hai lần | Tạo hai namespace hoặc hai database | Dùng event ID dedup, resource key ổn định và provider idempotency |
| EnvironmentReady được phát lại | Catalog cập nhật lặp, workflow chạy bước sau nhiều lần | Inbox transaction và state transition idempotent |
| EnvironmentReady đến trước RepositoryCreated | Workflow cho phép deploy khi repository chưa sẵn sàng | Kiểm tra dependency và sequence; giữ event pending hoặc truy vấn trạng thái chuẩn |
| ProvisioningStarted đến sau EnvironmentReady | Trạng thái bị lùi về Provisioning | So sánh aggregate sequence/generation và từ chối transition cũ |
| Worker timeout sau khi cloud đã tạo tài nguyên | Retry tạo tài nguyên trùng | Tra cứu theo resource identity và idempotency key trước khi tạo lại |
| Operator redrive event từ DLQ | Side effect có thể chạy lần nữa | Giữ event ID, kiểm tra inbox và yêu cầu approval khi redrive có rủi ro |

Một luồng xử lý khái niệm:

~~~mermaid
sequenceDiagram
    participant API as Self-service API
    participant WF as Workflow
    participant Q as Event broker
    participant C as Environment controller
    participant Cloud as Cloud/Kubernetes
    participant Cat as Catalog consumer

    API->>WF: Create environment request
    WF->>Q: EnvironmentProvisionRequested (eventId E1)
    Q->>C: Deliver E1
    C->>Cloud: Create resource with stable key
    Cloud-->>C: Environment created
    C->>Q: EnvironmentReady (eventId E2, sequence 18)
    Q->>Cat: Deliver E2
    Cat->>Cat: Inbox + catalog update in one transaction
    Q-->>Cat: Redeliver E2 after lost ACK
    Cat->>Cat: Detect E2 already processed
    Cat-->>Q: ACK
~~~

Trong luồng này, broker có thể giao E2 nhiều lần. Catalog consumer dùng inbox để không áp dụng lại cùng một event. Controller dùng resource identity ổn định để retry không tạo tài nguyên thứ hai. Workflow chỉ chuyển sang bước tiếp theo khi trạng thái môi trường đạt điều kiện Ready và các dependency cần thiết đã hoàn tất.

## State transition phải kiểm tra điều kiện nghiệp vụ

Không nên để consumer cập nhật trạng thái chỉ bằng cách ghi giá trị mới nhận được. Mỗi transition cần kiểm tra trạng thái hiện tại, sequence và điều kiện hợp lệ.

Ví dụ:

~~~text
Requested -> Provisioning
Provisioning -> Ready
Provisioning -> Failed
Ready -> Updating
Ready -> Deleting
Updating -> Ready
Deleting -> Deleted
~~~

Một event ProvisioningStarted đến sau Ready không được phép đưa service quay lại Provisioning nếu sequence cho thấy nó cũ. Một event Ready đến khi repository chưa tồn tại có thể được lưu lại để xử lý sau hoặc kích hoạt truy vấn trạng thái dependency.

Các transition có thể được thực hiện bằng optimistic concurrency:

~~~sql
UPDATE service_environments
SET phase = 'Ready',
    last_sequence = 18
WHERE environment_id = 'env-orders-dev'
  AND last_sequence = 17
  AND phase = 'Provisioning';
~~~

Nếu số dòng được cập nhật bằng 0, trạng thái có thể đã thay đổi, event đã cũ hoặc có consumer khác đang xử lý. Consumer cần đọc lại trạng thái và phân loại tình huống thay vì ghi đè bất chấp.

Với nhiều event thuộc các aggregate khác nhau, không có một thứ tự toàn cục tự nhiên. Ví dụ RepositoryCreated và EnvironmentReady có thể thuộc hai aggregate riêng. Khi đó, workflow hoặc domain state cần mô hình hóa dependency giữa chúng; không thể giải quyết mọi thứ chỉ bằng partition key.

## Quan sát và đo lường chất lượng xử lý event

Các metric giúp phát hiện duplicate, ordering gap và redelivery trước khi chúng trở thành sự cố nghiệp vụ.

| Chỉ số | Ý nghĩa |
|---|---|
| Delivery count / redelivery rate | Tần suất message được giao lại |
| Duplicate detection rate | Tỷ lệ event bị consumer nhận diện đã xử lý |
| Out-of-order event count | Số event có sequence đến không theo thứ tự |
| Sequence gap age | Thời gian một aggregate bị thiếu event cần thiết |
| Consumer lag | Độ trễ giữa event được publish và xử lý |
| Oldest message age | Tuổi của message cũ nhất còn trong queue |
| Retry count và retry exhaustion | Mức độ lỗi tạm thời và số tác vụ hết lượt thử |
| DLQ size và age | Số lượng và thời gian tồn tại của message bị cách ly |
| Idempotency conflict | Số lần cùng key nhưng payload hoặc ý định không nhất quán |
| Time to converge | Thời gian từ khi yêu cầu phát sinh đến khi trạng thái hệ thống hội tụ |
| Replay duration | Thời gian dựng lại projection hoặc xử lý backfill |

Duplicate detection rate cao không phải lúc nào cũng là lỗi. Nó có thể phản ánh broker đang giao at-least-once đúng như thiết kế. Tuy nhiên, mức tăng đột biến có thể chỉ ra ACK bị mất, visibility timeout quá ngắn, consumer xử lý chậm hoặc publisher phát lặp.

Nên log event ID, aggregate ID, sequence, consumer name, delivery attempt, correlation ID và kết quả xử lý. Không ghi secrets hoặc payload nhạy cảm. Khi có gap hoặc DLQ tăng, dashboard cần cho phép truy vết tới producer, consumer, loại event và tài nguyên bị ảnh hưởng.

## Kiểm thử duplicate, ordering và replay

Kiểm thử luồng thành công một lần không đủ để xác nhận consumer an toàn. Cần chủ động mô phỏng các tình huống phân tán.

| Kịch bản | Điều cần xác minh |
|---|---|
| Gửi cùng event ID nhiều lần | Business effect chỉ được áp dụng một lần |
| Hai worker nhận cùng event gần như đồng thời | Unique constraint hoặc concurrency control ngăn xử lý trùng |
| Commit database rồi crash trước ACK | Redelivery không lặp cập nhật |
| Provider tạo resource nhưng response timeout | Retry tra cứu resource cũ hoặc dùng idempotency key |
| Sequence 12 đến trước sequence 11 | Consumer không áp dụng 12 sai thứ tự hoặc ghi đè trạng thái |
| Event cũ đến sau snapshot mới | Projection không lùi version |
| Cùng sequence nhưng khác event ID | Phát hiện xung đột và đưa vào điều tra |
| Redrive message từ DLQ | Event identity và audit được giữ nguyên |
| Replay toàn bộ lịch sử | Projection mới được dựng đúng, side effect không mong muốn không chạy lại |
| Event schema cũ được replay | Upcaster hoặc compatibility logic xử lý đúng |

Ngoài kiểm thử tự động, có thể dùng fault injection để dừng worker ở các điểm giữa side effect, commit và acknowledgement. Đây là cách phát hiện lỗi mà unit test thông thường khó mô phỏng.

## Những sai lầm cần tránh

- **Giả định broker không bao giờ giao trùng:** redelivery là hành vi bình thường của nhiều hệ thống at-least-once.
- **Tạo event ID mới cho mỗi lần retry:** consumer không nhận ra cùng một sự kiện logic.
- **Dùng timestamp làm thứ tự duy nhất:** đồng hồ lệch và publish delay làm thứ tự timestamp không phản ánh đúng sequence nghiệp vụ.
- **ACK trước khi commit:** crash có thể làm message biến mất trong khi business update chưa bền vững.
- **Ghi inbox và business state ở hai transaction độc lập:** có thể đánh dấu event đã xử lý dù hiệu ứng chưa hoàn tất.
- **Gọi API bên ngoài rồi giả định database rollback sẽ hoàn tác:** side effect bên ngoài cần idempotency hoặc compensation riêng.
- **Deduplicate chỉ bằng aggregate ID:** các event hợp lệ tiếp theo của cùng đối tượng sẽ bị bỏ qua.
- **Xóa deduplication records quá sớm:** message cũ được redrive có thể gây side effect lặp.
- **Giữ deduplication vô thời hạn mà không có chính sách:** bảng inbox tăng không kiểm soát và làm chậm truy vấn.
- **Redrive DLQ bằng event ID mới:** làm mất khả năng nhận diện event đã xử lý trước đó.
- **Replay trực tiếp vào consumer production có side effect:** có thể gửi thông báo, tạo tài nguyên hoặc deploy lại ngoài ý muốn.
- **Bỏ qua gap sequence:** projection có thể thiếu thay đổi nhưng vẫn hiển thị Ready.
- **Dùng một thứ tự toàn cục cho mọi aggregate:** làm giảm khả năng mở rộng mà không giải quyết đúng dependency nghiệp vụ.

## Checklist thiết kế consumer và event pipeline

| Nhóm | Câu hỏi cần xác nhận |
|---|---|
| Identity | Event ID có ổn định qua publish retry và redelivery không? |
| Envelope | Có aggregate ID, sequence, schema version, occurred-at và correlation ID không? |
| Delivery | Hệ thống dùng at-most-once hay at-least-once; client hiểu rõ semantics chưa? |
| Deduplication | Inbox có unique constraint theo consumer và event ID không? |
| Atomicity | Inbox record và business update có commit cùng transaction không? |
| External effect | API bên ngoài có idempotency key hoặc cơ chế tra cứu/reconcile không? |
| Ordering | Có partition key và sequence theo aggregate không? |
| Gap handling | Event đến sớm được buffer, retry hoặc phục hồi từ nguồn nào? |
| Stale event | Quy tắc bỏ qua event cũ có dựa trên nghiệp vụ và version không? |
| Retry | Có backoff, jitter, giới hạn retry, lease và DLQ không? |
| Replay | Replay có tách khỏi side effect và có projection generation riêng không? |
| Retention | Inbox/dedup records được giữ đủ lâu so với retry và replay horizon không? |
| Observability | Có metric duplicate, redelivery, sequence gap, lag và DLQ không? |
| Testing | Đã kiểm thử crash sau commit, concurrent duplicate, out-of-order và provider timeout chưa? |

## Kết luận

Sự kiện lặp, đến sai thứ tự và kết quả bị gửi lại là những tình huống cần được dự kiến trong mọi hệ thống bất đồng bộ. Hệ thống nên dùng event ID ổn định, inbox transaction, idempotency cho side effect bên ngoài, outbox ở producer, sequence theo aggregate và quy tắc state transition rõ ràng. Retry cần có giới hạn; DLQ và replay cần giữ được nguồn gốc cùng định danh sự kiện.

Trong IDP, những cơ chế này bảo vệ các luồng tạo dịch vụ, cấp môi trường, cập nhật catalog và triển khai khỏi việc tạo tài nguyên trùng hoặc làm trạng thái bị lùi. Khi consumer được thiết kế idempotent, sự kiện có thứ tự được kiểm soát theo đúng phạm vi và telemetry cho phép truy vết toàn hành trình, nền tảng có thể phục hồi sau lỗi mà vẫn duy trì trạng thái nghiệp vụ đáng tin cậy.

