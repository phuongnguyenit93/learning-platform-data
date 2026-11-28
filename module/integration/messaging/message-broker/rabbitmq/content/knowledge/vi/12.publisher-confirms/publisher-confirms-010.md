# Gửi lại sau lỗi và nguy cơ tạo thông điệp trùng

Một ứng dụng đặt hàng phát sự kiện `order.created` lên RabbitMQ. Broker đã nhận message, ghi vào queue và gửi **publisher confirm ACK**. Đúng lúc ấy connection đứt, ACK không đến publisher. Ứng dụng kết luận “chưa biết gửi thành công hay chưa” và **gửi lại cùng sự kiện**. RabbitMQ có thể nhận cả lần đầu lẫn lần thứ hai, khiến consumer nhìn thấy **hai message cho một đơn hàng**. Nếu consumer gửi email, cập nhật tồn kho hoặc gọi API thanh toán mà không chống trùng, tác dụng nghiệp vụ có thể xảy ra **hai lần**.

Đây là nghịch lý cốt lõi của hệ thống nhắn tin đáng tin cậy: **retry giúp tránh thất lạc message khi gặp lỗi, nhưng retry cũng có thể sinh duplicate**. Không thể sửa vấn đề chỉ bằng việc bật publisher confirms, durable queue hoặc quorum queue.

Bài học thuộc chương **Xác nhận xuất bản** của module **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ**. Trong bối cảnh xây dựng hệ thống bất đồng bộ với exchange, queue, binding, routing, Java và Spring AMQP, bài tập trung vào **gửi lại sau lỗi và nguy cơ tạo thông điệp trùng**: phân loại kết quả publish, theo dõi trạng thái không chắc chắn, retry có giới hạn, transactional outbox, consumer idempotency, publisher returns, dead-letter, giới hạn tải, bảo mật và vận hành cụm.

## 1. Mục tiêu học tập

Sau khi học xong, bạn có thể:

1. Giải thích vì sao **mất publisher confirm** có thể khiến publisher gửi lại một message broker đã lưu.
2. Phân biệt `BROKER_CONFIRMED`, `UNROUTABLE`, `NACK`, `UNKNOWN` và lỗi cấu hình không nên retry mù quáng.
3. Nhận diện **publisher duplicate** khác **consumer redelivery** và **application republish**.
4. Thiết kế retry giữ nguyên **`eventId` nghiệp vụ**, nhưng có **`publishAttemptId` riêng** cho mỗi lần thử.
5. Dùng **transactional outbox** để không làm mất sự kiện giữa commit database và publish RabbitMQ.
6. Xây dựng consumer **idempotent** với unique constraint và transaction để tránh side effect trùng.
7. Triển khai ví dụ Java Client, Spring AMQP và lab kiểm chứng tình huống mất xác nhận/nhận trùng.
8. Kiểm soát retry storm, backoff, DLQ, monitoring và giới hạn queue khi vận hành production.

## 2. “Publish xong” khác “broker xác nhận” và “consumer xử lý”

Một message đi qua các mốc độc lập:

~~~mermaid
sequenceDiagram
    participant P as Order Publisher
    participant B as RabbitMQ
    participant Q as Queue
    participant C as Consumer
    P->>B: basic.publish(exchange, routingKey, body)
    Note over P: basicPublish() có thể trả về<br/>trước khi nhận confirm
    B->>Q: Route + tiếp nhận message
    B-->>P: Publisher confirm basic.ack
    Q->>C: basic.deliver
    C->>C: Ghi dữ liệu nghiệp vụ
    C->>B: Consumer basic.ack
~~~

Sơ đồ thể hiện **các ranh giới trách nhiệm**, không áp đặt thứ tự tuyệt đối giữa publisher confirm và thời điểm consumer bắt đầu xử lý.

| Mốc | Điều biết được | Điều **chưa** được chứng minh |
| --- | --- | --- |
| `basicPublish` trả về | Thư viện client hoàn thành lời gọi mà không báo lỗi đồng bộ | Broker đã chấp nhận hoặc lưu message |
| Publisher confirm **ACK** | Broker xác nhận lần publish theo ngữ nghĩa RabbitMQ | Consumer đã xử lý; queue nghiệp vụ bắt buộc đã nhận |
| Publisher confirm **NACK** | Broker không xác nhận thành công lần publish | Không có cách nào ở downstream đã tạo side effect; cần retry an toàn |
| Publisher **return** | Message `mandatory` không có đường định tuyến cuối phù hợp | Broker bị lỗi lưu trữ; return khác confirm |
| Consumer ACK | Broker nhận xác nhận delivery từ consumer | Database/outbound API thật sự được thực hiện đúng một lần |

**Lưu ý:** Publisher confirms là **broker → publisher**. Consumer acknowledgements là **consumer → broker**. Hai loại ACK thuộc hai channel và hai phạm vi khác nhau, không thể dùng thay thế.

## 3. Cửa sổ lỗi kinh điển: broker đã nhận nhưng ACK bị mất

Xét `eventId=E-1001`:

~~~mermaid
sequenceDiagram
    participant P as Outbox Relay / Publisher
    participant B as RabbitMQ Broker
    participant Q as orders.created.q
    P->>B: basic.publish(eventId=E-1001), attempt A
    B->>Q: Chấp nhận message E-1001
    B--xP: Confirm ACK không đến được publisher
    Note over P: Confirm timeout → UNKNOWN
    P->>B: basic.publish(eventId=E-1001), attempt B
    B->>Q: Chấp nhận thêm một message E-1001
    B-->>P: Confirm ACK của attempt B
    Note over Q: Có thể có hai message cùng eventId
~~~

Publisher **không thể phân biệt** chỉ bằng timeout rằng broker đã nhận message hay chưa:

- Nếu broker **chưa nhận**, retry giúp tránh mất sự kiện.
- Nếu broker **đã nhận nhưng confirm bị mất**, retry có thể tạo bản sao.

Khi mất connection, API tự động recovery hoặc timeout không mang lại một **phép kiểm tra exactly-once** miễn phí. Cần **nguồn sự kiện bền vững** để retry và **consumer idempotency** để xử lý bản sao.

### Vì sao không “cứ chờ confirm lâu hơn”?

Tăng timeout có thể giảm một số retry không cần thiết, nhưng **không loại bỏ** khả năng connection đứt đúng thời điểm confirm quay về. Trong hệ thống phân tán, có một khoảng thời gian mà publisher **không biết kết quả cuối**. Timeout nên được xem là **deadline vận hành**, không phải bằng chứng “message chắc chắn không tới broker”.

## 4. Bốn nhóm thời điểm lỗi và quyết định gửi lại

| Thời điểm | Ví dụ | Có biết broker đã nhận chưa? | Hành động đúng hướng |
| --- | --- | --- | --- |
| **Trước khi bắt đầu publish** | Validation payload không đạt; chưa hề gọi API publish | Chắc chắn chưa gửi attempt này | Sửa dữ liệu; chưa cần retry network |
| **Trong hoặc ngay sau `basicPublish`** | Socket báo lỗi/connection đóng | **Có thể UNKNOWN** nếu dữ liệu đã đi một phần | Giữ event, xác minh và retry an toàn |
| **Đã publish, chưa nhận publisher confirm** | Timeout, broker hoặc đường mạng bị gián đoạn | **UNKNOWN** | Không đánh dấu chắc chắn thất bại; dùng backoff/idempotency |
| **Nhận confirm ACK** | Broker xác nhận lần publish | Broker đã xác nhận theo semantics của queue/topology | Kiểm tra return/routing nếu nghiệp vụ cần; không retry vì “chưa thấy consumer” |
| **Nhận confirm NACK** | Broker không thể xác nhận publish | Attempt không được xác nhận thành công | Phân loại nguyên nhân, retry có kiểm soát |
| **Nhận `basic.return`** | Routing key không khớp binding cuối | Message không route được vào queue cuối | **Sửa topology/key**, không retry nóng cùng đầu vào |
| **Exchange không tồn tại** | `NOT_FOUND` và channel bị đóng | Lỗi topology; không phải return thông thường | Sửa tên exchange/vhost, triển khai topology |
| **Declare không tương đương** | `PRECONDITION_FAILED` | Lỗi cấu hình/thuộc tính tài nguyên | Điều tra migration, không xóa queue để “sửa nhanh” |

**Điểm quan trọng:** Trạng thái `UNKNOWN` chỉ nghĩa là **publisher thiếu bằng chứng confirm**. Không được gộp nó với `NACK` hoặc `UNROUTABLE`.

## 5. Một bảng trạng thái retry nên có trong ứng dụng

RabbitMQ không tự tạo bảng trạng thái nghiệp vụ cho publisher. Ứng dụng nên mô hình hóa rõ:

| Trạng thái ứng dụng | Ý nghĩa | Có được retry ngay không? |
| --- | --- | --- |
| `PENDING` | Sự kiện đã lưu bền, chưa bắt đầu attempt | Có, theo lịch |
| `IN_FLIGHT` | Đã giao cho publisher worker, đang chờ confirm/return | **Không phát thêm attempt song song** trừ khi có chiến lược rõ |
| `BROKER_CONFIRMED` | Confirm ACK nhận được cho attempt | Không retry chỉ vì consumer chưa xử lý |
| `UNROUTABLE` | Đã xác nhận không có queue đích cuối | Chặn và sửa topology/key trước |
| `PUBLISH_NACK` | Broker NACK attempt | Có thể retry có backoff sau phân loại |
| `UNKNOWN` | Mất kết nối/timeout, không rõ broker đã nhận chưa | Có thể retry an toàn, **chấp nhận nguy cơ duplicate** |
| `EXHAUSTED` | Vượt retry budget hoặc thời hạn | Chuyển xử lý vận hành, cảnh báo |

Các trạng thái trên là **thiết kế ứng dụng**, không phải properties của AMQP. Không đủ chỉ lưu một boolean `sent=true/false`: `false` không diễn tả được “có thể đã gửi thành công nhưng chưa nhận confirm”.

~~~mermaid
flowchart TD
    P["PENDING"] --> S["IN_FLIGHT<br/>basic.publish"]
    S -->|"confirm ACK, routing hợp lệ"| A["BROKER_CONFIRMED"]
    S -->|"basic.return / no-route"| U["UNROUTABLE"]
    S -->|"confirm NACK"| N["PUBLISH_NACK"]
    S -->|"timeout / connection lost"| X["UNKNOWN"]
    N --> R{"Retry budget và lỗi tạm thời?"}
    X --> R
    R -->|"Còn lượt, sau backoff"| P
    R -->|"Hết budget"| E["EXHAUSTED + alert"]
    U --> T["Sửa key / exchange / binding<br/>rồi replay có kiểm soát"]
~~~

**Không chuyển `UNKNOWN` thẳng thành `FAILED_PERMANENT`**. Nếu lần publish đầu đã được broker nhận, cách đánh dấu đó làm sai audit và có thể kích hoạt publish thêm một sự kiện mới với ID khác.

## 6. Ba kiểu “trùng thông điệp” phải phân biệt

| Cơ chế | Điều gì xảy ra? | Dấu hiệu thường thấy | Cách phòng vệ |
| --- | --- | --- | --- |
| **Publisher retry duplicate** | Publisher phát **hai message riêng** cho cùng sự kiện vì không chắc lần đầu thành công | Cùng `eventId`, có thể khác `publishAttemptId` | Idempotency theo eventId |
| **Consumer redelivery** | **Một message đã vào queue** được giao lại vì chưa được ack, channel đóng hoặc requeue | Flag `redelivered` có thể `true` | Xử lý idempotent rồi ack |
| **Application republish/replay** | Retry worker, replay DLQ hoặc vận hành tạo một lần publish mới | Event vẫn giống nhưng có attempt mới | Retry budget, idempotency, audit |

### `redelivered=false` vẫn có thể là duplicate

~~~text
Publisher:
  Attempt A: publish eventId=E1
  Attempt B: publish eventId=E1  (retry sau timeout)

Queue nhận hai message riêng.
Consumer nhận message A lần đầu: redelivered=false
Consumer nhận message B lần đầu: redelivered=false

Cùng nghiệp vụ E1 vẫn có thể bị xử lý hai lần!
~~~

`redelivered` là thông tin về **lịch sử giao lại của một message theo broker**, không phải công cụ nhận diện mọi sự kiện nghiệp vụ trùng. Ngược lại, `redelivered=true` không chứng minh transaction của lần trước đã commit.

### Một message có thể có nhiều queue đích

Exchange có thể route cùng sự kiện đến `notification.q` và `analytics.q`. **Mỗi queue là một luồng xử lý hợp lệ riêng**; không được coi analytics xử lý `eventId=E1` là lý do notification tự bỏ qua E1. Bảng idempotency thường cần khóa **`(consumer_name, event_id)`** hoặc một khóa nghiệp vụ phù hợp, không chỉ một tập ID dùng chung cho mọi consumer.

## 7. Định danh nào phải giữ nguyên khi retry?

| Trường | Ví dụ | Khi retry cùng sự kiện | Lưu ý |
| --- | --- | --- | --- |
| **`eventId`** | `evt-order-1001` | **Giữ nguyên** | Khóa idempotency nghiệp vụ |
| **`messageId`** (AMQP property) | `evt-order-1001` | Có thể giữ nguyên theo hợp đồng | RabbitMQ **không tự deduplicate** theo trường này |
| **`publishAttemptId`** | `attempt-3` | **Tạo mới** cho từng lần thử | Giúp điều tra từng network attempt |
| **Publish sequence number** | `42` | Do publishing channel cấp | Không ổn định qua channel/reconnect |
| **Spring `CorrelationData.id`** | `attempt-3` | Nên mới cho từng attempt | Đối chiếu confirm/return của lần gửi |
| **Consumer delivery tag** | `7` | Không liên quan publisher retry | Chỉ dùng ACK/NACK trên consuming channel |
| **Trace/span ID** | Tùy instrumentation | Giữ quan hệ trace cha, tạo span riêng | Không dùng để thay eventId |

Ví dụ message:

~~~json
{
  "eventId": "evt-order-1001",
  "eventType": "order.created",
  "schemaVersion": 1,
  "orderId": "ORD-1001",
  "occurredAt": "2026-11-28T04:00:00Z"
}
~~~

Trong các lần publish lại **cùng sự kiện**, không tự đổi `eventId` chỉ để “vượt” kiểm tra trùng. Thay vào đó, cập nhật metadata như `publishAttemptId` và ghi lịch sử retry **ngoài payload nghiệp vụ bất biến** khi thích hợp.

## 8. Publisher confirms: cần nhưng không đủ để loại duplicate

Với RabbitMQ Java Client, một publisher có thể bật confirms:

~~~java
channel.confirmSelect();
long sequence = channel.getNextPublishSeqNo();
channel.basicPublish(exchange, routingKey, true, properties, body);
channel.waitForConfirmsOrDie(5_000);
~~~

**`confirmSelect()` áp dụng theo channel**. Sequence number do client/channel quản lý; khi broker confirm, callback ACK/NACK dùng `deliveryTag` trỏ tới sequence tương ứng. Nếu `multiple=true`, confirm áp dụng cho **mọi publish outstanding có sequence nhỏ hơn hoặc bằng tag** trên channel.

Điểm cần nhớ khi retry:

- **Confirm ACK đã nhận**: broker xác nhận attempt theo semantics của nó. Không cần retry attempt ấy chỉ vì consumer xử lý chậm.
- **Confirm NACK**: attempt không được broker xác nhận thành công; cần xử lý nguyên nhân và có thể retry theo budget.
- **Timeout hoặc connection closed**: thiếu confirm, kết quả **UNKNOWN**; retry có thể tạo bản sao.
- **Auto connection recovery** không tự bảo đảm replay chính xác mọi publish dang dở.
- Sequence number trên channel mới **không** đại diện cho sequence của channel trước. Gắn cả `channel generation` hoặc dùng tracker riêng cho từng channel.

### Publisher return xử lý một câu hỏi khác

Khi `mandatory=true`, broker có thể gửi `basic.return` nếu exchange không route được message đến queue cuối. Một message **unroutable vẫn có thể nhận publisher confirm ACK**. Bởi vậy:

~~~text
Confirm ACK  ≠  chắc chắn vào queue nghiệp vụ
Basic return ≠  broker chưa nhận lần publish
No return    ≠  chắc chắn mọi queue mong muốn đều nhận
~~~

Nếu **alternate exchange (AE)** route message tới queue dự phòng, publisher thường **không có return do unroutable**, dù message không vào queue nghiệp vụ ban đầu. Phải quan sát fallback queue và hợp đồng routing.

## 9. Phân loại lỗi: retry ngay có thể làm mọi thứ tệ hơn

| Nhóm lỗi | Ví dụ | Chiến lược gợi ý |
| --- | --- | --- |
| **Tạm thời** | Mất mạng, broker flow control, timeout, node restart | Retry có backoff/jitter; giữ eventId; giới hạn in-flight |
| **Kết quả không chắc chắn** | Confirm ACK có thể đã bị mất | Giữ trạng thái `UNKNOWN`, retry idempotent |
| **Broker NACK** | Broker không thể confirm attempt | Ghi nhận, retry có giới hạn sau kiểm tra nguyên nhân |
| **Routing sai** | Key không khớp binding, `basic.return` | Chặn retry nóng; sửa exchange/key/binding |
| **Lỗi quyền** | User không có quyền write/đúng vhost | Sửa ACL, không gửi lại cùng cấu hình liên tục |
| **Topology không hợp lệ** | Exchange không tồn tại, queue declare xung đột `PRECONDITION_FAILED` | Migration/triển khai topology đúng, không xóa dữ liệu bừa |
| **Payload không hợp lệ** | Schema lỗi, thiếu trường bắt buộc | Sửa producer/data; có thể cách ly và kiểm tra |
| **Retry budget cạn** | Nhiều attempts vẫn không confirm | Alert, dead-letter/park ở hệ thống giữ sự kiện phù hợp, vận hành quyết định |

Không nên áp dụng một chính sách “cứ exception thì gửi lại ngay” cho mọi lỗi. Retry sai routing key **không tạo ra binding mới**; retry khi broker quá tải còn có thể gây **retry storm** và tăng độ trễ confirm.

## 10. Thiết kế backoff, jitter và retry budget

Một lịch retry đơn giản theo exponential backoff:

\[
\text{delay}_{n}=\min(D_{\max},\,D_0\times 2^{n-1})
\]

Ví dụ `D0=1 giây`, `Dmax=30 giây`:

| Lần thử lại | Delay cơ sở trước lần thử | Nhận xét |
| --- | ---: | --- |
| 1 | 1 giây | Không retry tức thì |
| 2 | 2 giây | Giảm áp lực broker |
| 3 | 4 giây | Cho broker có thời gian hồi phục |
| 4 | 8 giây | Tăng khoảng cách |
| 5 | 16 giây | Tăng khoảng cách |
| 6 trở đi | Tối đa 30 giây | Cần giới hạn tổng số lần hoặc thời gian |

**Jitter** thêm biến thiên ngẫu nhiên để tránh hàng nghìn publisher đồng loạt retry cùng một lúc sau khi broker phục hồi. Ví dụ có thể lấy delay ngẫu nhiên trong khoảng từ **50% tới 100% delay cơ sở**, tùy hợp đồng vận hành; đây là lựa chọn thiết kế, không phải tham số RabbitMQ tự động áp dụng.

Ngoài thời gian chờ, cần có:

- **`maxAttempts`** và/hoặc tổng thời hạn retry.
- **Giới hạn outstanding/in-flight** để publisher không tích lũy message chưa confirm vô hạn.
- **Circuit breaker** hoặc tạm dừng khi broker không sẵn sàng, tránh mở kết nối/lệnh publish liên tục.
- **Phân loại terminal errors** như schema sai, quyền sai, exchange sai.
- **Lưu bền lịch retry** trong outbox hoặc hệ thống công việc; không chỉ đặt timer trong RAM.
- **Cảnh báo khi EXHAUSTED**, để sự kiện không biến mất âm thầm.

### Vì sao không retry vô hạn trên cùng callback?

Confirm/return callbacks chạy trong ngữ cảnh xử lý callback của client. Nếu callback tự publish lại ngay trên cùng channel, bạn có thể tạo tranh chấp thứ tự, chồng lấn tracker và tải lớn. Tốt hơn là cập nhật **trạng thái bền** hoặc gửi tín hiệu sang một **outbox relay/worker khác** chịu trách nhiệm retry.

## 11. Transactional outbox: giữ sự kiện bền trước khi thử gửi

Nếu ứng dụng commit đơn hàng trong database rồi mới publish RabbitMQ, có thể crash giữa hai bước:

~~~text
DB COMMIT order=ORD-1001 thành công
Ứng dụng crash trước khi gọi basicPublish
=> Đơn hàng tồn tại nhưng không có sự kiện order.created.
~~~

**Transactional outbox** ghi thay đổi nghiệp vụ và bản ghi sự kiện **trong cùng transaction database**:

~~~mermaid
flowchart LR
    API["Order API"] --> DB[("Orders + Outbox<br/>cùng DB transaction")]
    DB --> RELAY["Outbox relay<br/>retry có kiểm soát"]
    RELAY -->|"publish eventId=E1"| E{"orders.events"}
    E --> Q[("orders.created.q")]
    E -.->|"confirm ACK/NACK"| RELAY
    Q --> C["Idempotent consumer"]
~~~

Một schema mẫu theo **PostgreSQL** (chỉ minh họa, cần điều chỉnh theo cơ sở dữ liệu thực tế):

~~~sql
CREATE TABLE outbox_event (
    event_id            VARCHAR(128) PRIMARY KEY,
    event_type          VARCHAR(128) NOT NULL,
    exchange_name       VARCHAR(128) NOT NULL,
    routing_key         VARCHAR(255) NOT NULL,
    payload             JSONB NOT NULL,
    state               VARCHAR(32) NOT NULL DEFAULT 'PENDING',
    attempts            INTEGER NOT NULL DEFAULT 0,
    next_attempt_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    lease_until         TIMESTAMPTZ,
    last_error          TEXT,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_outbox_due
    ON outbox_event (state, next_attempt_at);
~~~

Khi tạo đơn hàng:

~~~sql
BEGIN;
INSERT INTO orders (order_id, status)
VALUES ('ORD-1001', 'CREATED');
INSERT INTO outbox_event (
    event_id, event_type, exchange_name, routing_key, payload
) VALUES (
    'evt-order-1001', 'order.created', 'orders.events',
    'order.created',
    '{"eventId":"evt-order-1001","orderId":"ORD-1001"}'::jsonb
);
COMMIT;
~~~

Sau commit, **relay** đọc outbox và publish. Nếu confirm ACK bị mất, bản ghi vẫn còn để đánh giá lại và retry. Nếu relay crash sau broker confirm nhưng **trước khi cập nhật outbox**, cùng eventId có thể được publish lại. Vì vậy **outbox bảo vệ nguồn sự kiện nhưng không tự ngăn duplicate ở consumer**.

### Một relay production phải xử lý concurrency

Khi nhiều relay chạy song song:

1. **Claim** bản ghi đang đến hạn trong transaction (ví dụ dùng locking/lease đúng theo DB).
2. Ghi worker owner/lease hoặc cơ chế ownership tương đương để tránh **hai relay chủ động publish cùng bản ghi** trong khi lease còn hiệu lực.
3. Publish và ghép kết quả confirm/return với **publish attempt ID**, không chỉ một boolean.
4. Cập nhật trạng thái `CONFIRMED`, `UNROUTABLE`, `UNKNOWN` hoặc lịch retry trong transaction DB.
5. Khi worker chết, **lease hết hạn** cho phép relay khác xử lý tiếp. Lần publish cũ có thể đã tới broker, nên vẫn có nguy cơ duplicate.

**Không cần khóa database mở suốt thời gian chờ publisher confirm**. Thiết kế lease và optimistic/concurrent-state update theo yêu cầu hệ thống, giám sát các bản ghi `IN_FLIGHT` quá hạn.

## 12. Một thuật toán retry an toàn về mặt trách nhiệm

~~~text
Đầu vào: eventId ổn định, payload và routing contract đã lưu.

1. Claim outbox event đến hạn; tăng attempts; tạo publishAttemptId.
2. Nếu lỗi terminal đã biết (schema, quyền, missing topology):
       đánh dấu BLOCKED, cảnh báo, không retry nóng.
3. Tạo channel hoặc lấy publish owner hợp lệ, bật confirms.
4. Publish message với eventId bất biến; mandatory/return nếu cần.
5. Nếu publisher confirm ACK và không bị return theo hợp đồng:
       đánh dấu BROKER_CONFIRMED.
6. Nếu nhận basic.return:
       đánh dấu UNROUTABLE; điều tra binding/key/AE.
7. Nếu confirm NACK:
       ghi attempt NACK, lên lịch retry có backoff nếu phù hợp.
8. Nếu timeout, mất connection hoặc kết quả không xác định:
       ghi UNKNOWN; lên lịch retry CÓ CHẤP NHẬN duplicate.
9. Nếu quá retry budget:
       đánh dấu EXHAUSTED, phát cảnh báo, giữ hồ sơ sự kiện.
10. Consumer dùng eventId để kiểm tra duplicate trước side effect.
~~~

Đây là **pseudocode trách nhiệm**, không phải API tự động của RabbitMQ. Một sự kiện có thể chuyển qua nhiều trạng thái attempt, còn **eventId nghiệp vụ vẫn là một**.

### Tách kết quả của attempt khỏi trạng thái sự kiện

Nên lưu lịch sử:

~~~json
{
  "eventId": "evt-order-1001",
  "attempts": [
    {"attemptId": "a1", "result": "UNKNOWN"},
    {"attemptId": "a2", "result": "BROKER_CONFIRMED"}
  ],
  "deliveryGuarantee": "AT_LEAST_ONCE_WITH_IDEMPOTENT_CONSUMER"
}
~~~

JSON này là **dữ liệu ứng dụng minh họa**, không phải một field RabbitMQ cung cấp. Kể cả khi attempt thứ hai confirm ACK, **attempt đầu có thể cũng đã được broker chấp nhận**.

## 13. Java Client: tự gửi hai attempt của một event để thấy duplicate

Ví dụ dùng **RabbitMQ Java Client** (`com.rabbitmq:amqp-client`) và Java 11+. Giả định RabbitMQ tại `localhost:5672`, vhost `retry-lab` đã được tạo, user có quyền khai báo queue và publish.

Để thực nghiệm đơn giản, chương trình dùng **default exchange** `""` và một **durable queue** `lab.orders.retry.q`. Trong AMQP 0-9-1, publish qua default exchange với routing key là tên queue. Hai lần publish có **cùng eventId** nhưng **khác publishAttemptId**.

~~~java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;
import java.util.Map;

public final class DuplicatePublishDemo {
    private static final String QUEUE = "lab.orders.retry.q";

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setVirtualHost("retry-lab");
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {
            channel.queueDeclare(QUEUE, true, false, false, null);
            channel.confirmSelect();

            // Lab: chỉ một publisher, chỉ queue này, tránh message cũ.
            channel.addReturnListener(returned ->
                System.err.printf(
                    "RETURN key=%s messageId=%s reason=%s%n",
                    returned.getRoutingKey(),
                    returned.getProperties().getMessageId(),
                    returned.getReplyText())
            );

            String eventId = "evt-order-1001";

            publishAttempt(channel, eventId, "attempt-A");
            // Giả lập relay không biết/không tin kết quả lần đầu:
            publishAttempt(channel, eventId, "attempt-B");

            System.out.println(
                "Two publish attempts finished; inspect queue.");
        }
    }

    private static void publishAttempt(
            Channel channel, String eventId, String attemptId)
            throws Exception {
        String json = "{\"eventId\":\"" + eventId + "\","
            + "\"orderId\":\"ORD-1001\"}";

        AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
            .messageId(eventId)
            .contentType("application/json")
            .deliveryMode(2)
            .headers(Map.of(
                "eventId", eventId,
                "publishAttemptId", attemptId
            ))
            .build();

        // mandatory=true: phát hiện nếu không có queue đích.
        channel.basicPublish(
            "", QUEUE, true, props,
            json.getBytes(StandardCharsets.UTF_8)
        );
        channel.waitForConfirmsOrDie(5_000);
        System.out.println(
            "BROKER CONFIRMED " + attemptId + ", eventId=" + eventId);
    }
}
~~~

### Dự đoán kết quả

- Nếu queue ban đầu trống, không có consumer và broker xác nhận cả hai publish, **`messages_ready` dự kiến bằng 2**.
- Hai message có cùng `messageId=evt-order-1001` và cùng `eventId`, nhưng `publishAttemptId` khác nhau.
- **RabbitMQ không tự loại một bản** chỉ vì `messageId` giống nhau.
- Ví dụ chủ động phát hai attempts để thấy duplicate. Trong sự cố thật, attempt đầu có thể có kết quả `UNKNOWN`; **không cần cố làm đứt mạng để chứng minh rằng duplicate có thể xảy ra**.
- `waitForConfirmsOrDie` chỉ nói về publisher confirm, không cho biết consumer đã xử lý hoặc idempotency đã phát huy tác dụng.

Nếu `waitForConfirmsOrDie` timeout hoặc ném lỗi, ví dụ dừng với exception. **Production không được diễn giải mọi exception là “broker chắc chắn chưa nhận”**; cần lưu trạng thái attempt và xử lý lại từ outbox.

### Tại sao không tạo eventId mới cho attempt B?

Nếu attempt B mang eventId mới, consumer không thể biết hai message cùng đại diện cho **một đơn hàng vừa tạo**. Giữ eventId cũ cho phép consumer nhận ra bản sao. **Publish attempt ID** mới giúp tracing mà không phá khóa idempotency.

## 14. Spring AMQP: retry cùng eventId, CorrelationData theo attempt

Với **Spring Boot** và `spring-boot-starter-amqp`, có thể bật correlated publisher confirms và publisher returns:

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: retry-lab
    username: ${RABBITMQ_USER}
    password: ${RABBITMQ_PASSWORD}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
~~~

Giữ credentials trong biến môi trường hoặc secret store. Với `RabbitTemplate`, lớp `CorrelationData` giúp ghép confirm/return của **lần publish cụ thể** mà không cần ứng dụng tự quản `getNextPublishSeqNo()`.

### Code một lần thử publish (không tự retry vô hạn)

~~~java
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import org.springframework.amqp.AmqpException;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class ConfirmedOrderPublisher {
    public enum PublishOutcome {
        BROKER_CONFIRMED, UNROUTABLE, NACK, UNKNOWN
    }

    private final RabbitTemplate template;

    public ConfirmedOrderPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public PublishOutcome publishOnce(String eventId, String json) {
        String attemptId = UUID.randomUUID().toString();
        CorrelationData correlation = new CorrelationData(attemptId);

        try {
            template.convertAndSend(
                "",                       // default exchange
                "lab.orders.retry.q",
                json,
                message -> {
                    var p = message.getMessageProperties();
                    p.setMessageId(eventId);
                    p.setContentType("application/json");
                    p.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
                    p.setHeader("eventId", eventId);
                    p.setHeader("publishAttemptId", attemptId);
                    return message;
                },
                correlation
            );

            CorrelationData.Confirm confirm =
                correlation.getFuture().get(5, TimeUnit.SECONDS);

            if (correlation.getReturned() != null) {
                return PublishOutcome.UNROUTABLE;
            }
            return confirm.isAck()
                ? PublishOutcome.BROKER_CONFIRMED
                : PublishOutcome.NACK;
        } catch (TimeoutException timeout) {
            // Không rõ broker đã nhận hay ACK bị thất lạc.
            return PublishOutcome.UNKNOWN;
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            return PublishOutcome.UNKNOWN;
        } catch (AmqpException | java.util.concurrent.ExecutionException e) {
            // Phân loại tiếp lỗi cấu hình/connection trong workflow thực.
            return PublishOutcome.UNKNOWN;
        }
    }
}
~~~

Trong các phiên bản Spring AMQP hỗ trợ `CorrelationData.getFuture()` và `getReturned()`, ứng dụng có thể kiểm tra ACK và returned message theo correlation. Với ví dụ default exchange, queue phải tồn tại trước để có đường đi. Nếu bật AE, **không nhận return không đảm bảo queue nghiệp vụ đã nhận**; cần thêm quan sát topology/fallback queue.

**Không gọi `publishOnce` trong vòng lặp retry vô hạn ngay ở HTTP request.** Hãy để outbox relay lập lịch attempt, thực thi backoff/giới hạn, lưu kết quả và bảo toàn `eventId` khi gửi lại. Dù method trên trả `BROKER_CONFIRMED`, nó **không** chứng minh consumer đã xử lý.

### Cần bổ sung gì để production-ready?

- Timeout và NACK/return phải được **ghi bền theo attempt**; code chỉ trả một enum.
- Khi broker report NACK, kiểm tra nguyên nhân trước khi retry.
- Phân biệt `AmqpException` do **topology/quyền không hợp lệ** với lỗi transport; mẫu trả `UNKNOWN` bảo thủ, chưa phải policy cuối.
- Với throughput lớn, tránh block `Future.get` cho mỗi message; dùng callback/future và giới hạn in-flight.
- Không đặt toàn bộ retry logic trong `ConfirmCallback` hoặc làm callback bị block bởi DB/HTTP lâu.

## 15. Consumer idempotent: chặn tác dụng nghiệp vụ trùng

Giả sử `evt-order-1001` được publish hai lần. **Broker có thể giao cả hai**; tiêu chí thành công không phải “consumer chỉ nhận đúng một delivery”, mà là **side effect có thể lặp an toàn**.

Một consumer idempotent có thể kiểm tra một bảng đã xử lý:

~~~sql
CREATE TABLE processed_message (
    consumer_name VARCHAR(100) NOT NULL,
    event_id VARCHAR(128) NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);

CREATE TABLE order_projection (
    order_id VARCHAR(100) PRIMARY KEY,
    status VARCHAR(32) NOT NULL
);
~~~

### Transaction để trạng thái chống trùng không đi trước nghiệp vụ

~~~text
BEGIN TRANSACTION
  INSERT processed_message(consumer_name, event_id)
      ON CONFLICT DO NOTHING
  IF đã insert mới:
      APPLY side effects trong CÙNG transaction
  ELSE:
      Đây là event đã commit; bỏ qua tác dụng lặp
COMMIT

Sau khi transaction commit thành công:
  CONSUMER ACK delivery
~~~

**Đừng ghi `processed_message` rồi commit, sau đó mới cập nhật dữ liệu trong transaction khác.** Nếu ứng dụng crash giữa hai giao dịch, message bị xem là duplicate **dù nghiệp vụ chưa thực hiện**.

### Ví dụ Spring: idempotent service với `JdbcTemplate`

Đoạn code dưới đây dùng **PostgreSQL** (`ON CONFLICT DO NOTHING`) và giả định hai bảng trên đã tồn tại. Ví dụ Spring Boot 3/Java 17+ sử dụng **Spring JDBC**, **Spring AMQP** và **Jackson Databind**; hai lớp Java được đặt ở **hai file** trong ứng dụng:

~~~java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderProjectionService {
    private final JdbcTemplate jdbc;

    public OrderProjectionService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void applyOnce(String eventId, String orderId) {
        int inserted = jdbc.update(
            "INSERT INTO processed_message(consumer_name, event_id) "
            + "VALUES (?, ?) ON CONFLICT DO NOTHING",
            "order-projection", eventId);
        if (inserted == 0) {
            // Bản E1 đã được transaction trước commit thành công.
            return;
        }

        jdbc.update(
            "INSERT INTO order_projection(order_id, status) "
            + "VALUES (?, 'CREATED') "
            + "ON CONFLICT (order_id) DO UPDATE "
            + "SET status = EXCLUDED.status",
            orderId);
    }
}
~~~

Listener ở chế độ **Spring `AUTO` acknowledgement** nhận trực tiếp `Message` để đọc JSON từ body, không phụ thuộc vào cách `SimpleMessageConverter` diễn giải `contentType=application/json`:

~~~java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderProjectionListener {
    private static final ObjectMapper JSON = new ObjectMapper();
    private final OrderProjectionService service;

    public OrderProjectionListener(OrderProjectionService service) {
        this.service = service;
    }

    @RabbitListener(queues = "lab.orders.retry.q")
    public void onEvent(Message message) {
        String jsonText = new String(
            message.getBody(), StandardCharsets.UTF_8);
        var fields = parseAndValidate(jsonText);
        service.applyOnce(fields.eventId(), fields.orderId());
        // Container AUTO ACK sau khi listener trả về thành công.
        // @Transactional trên service đã commit trước khi trả về.
    }

    private static EventFields parseAndValidate(String jsonText) {
        try {
            JsonNode root = JSON.readTree(jsonText);
            if (root == null || !root.isObject()) {
                throw new AmqpRejectAndDontRequeueException(
                    "Event body must be a JSON object");
            }
            return new EventFields(
                requiredText(root, "eventId"),
                requiredText(root, "orderId"));
        } catch (JsonProcessingException invalidJson) {
            throw new AmqpRejectAndDontRequeueException(
                "Invalid event JSON", invalidJson);
        }
    }

    private static String requiredText(JsonNode root, String name) {
        JsonNode value = root.path(name);
        if (!value.isTextual() || value.asText().isBlank()) {
            throw new AmqpRejectAndDontRequeueException(
                "Invalid event field: " + name);
        }
        return value.asText();
    }

    public record EventFields(String eventId, String orderId) {}
}
~~~

Ví dụ kiểm tra `eventId`/`orderId` bắt buộc, nhưng **chưa thay thế kiểm thử schemaVersion, quyền nguồn phát hoặc tính hợp lệ nghiệp vụ** của hệ thống thật. Khi JSON không hợp lệ, `AmqpRejectAndDontRequeueException` yêu cầu container từ chối không requeue theo cơ chế Spring AMQP; muốn giữ message lỗi phải cấu hình **DLX/DLQ** phù hợp. Không để payload sai tạo vòng requeue nóng vô hạn.

Spring `AUTO` nghĩa là **container tự ACK sau khi listener hoàn tất thành công**; nó **không đồng nghĩa** AMQP `autoAck=true` của Java Client. Nếu dùng Spring `MANUAL`, consumer phải gọi `basicAck` đúng `deliveryTag` và channel sau khi commit. Nếu client ACK sớm trước commit, duplicate processing không phải rủi ro duy nhất — còn có thể **mất nghiệp vụ**.

### Lưu ý về side effect bên ngoài database

Khi consumer gửi email, gọi cổng thanh toán hoặc một HTTP API khác, không thể đơn giản đặt side effect đó trong transaction PostgreSQL rồi kỳ vọng atomic trên cả hai hệ thống. Dùng:

- Idempotency key ở downstream nếu có hỗ trợ.
- Một **outbox cho công việc tiếp theo** hoặc hệ thống job durable.
- Reconciliation/compensation nếu side effect không thể được thực hiện atomically.
- Audit trạng thái `PENDING`/`COMPLETED`/`UNKNOWN` ở cấp nghiệp vụ.

## 16. Retry tại publisher khác retry tại consumer và dead-letter

~~~mermaid
flowchart LR
    O[("Outbox: event E1")] --> P["Publisher retry<br/>khi NACK/UNKNOWN"]
    P --> E{"orders.events"}
    E --> Q[("orders.created.q")]
    Q --> C["Consumer idempotent"]
    Q -->|"reject, TTL, delivery limit"| D{"Dead-letter exchange"}
    D --> DLQ[("orders.failed.q")]
~~~

| Cơ chế | Khi nào kích hoạt? | Nên giữ ID nào? | Cạm bẫy |
| --- | --- | --- | --- |
| **Publisher retry** | Chưa xác nhận được lần publish hoặc broker NACK | **Giữ `eventId`** | Tạo message mới bị trùng nghiệp vụ |
| **Consumer redelivery** | Delivery chưa ack, requeue hoặc channel đóng | Cùng eventId của message | `redelivered` không nói DB đã commit |
| **Consumer retry qua exchange/queue** | Xử lý nghiệp vụ lỗi, cần delay/backoff | EventId gốc, thêm retry metadata | Republish loop, định tuyến sai |
| **DLX/DLQ** | Message đã vào queue nhưng bị dead-letter theo điều kiện | EventId gốc và lịch sử xử lý | Không có DLX/binding thì message có thể bị loại |
| **Alternate exchange** | Exchange không route message vào queue | EventId gốc | Queue fallback không phải queue nghiệp vụ |

**DLQ không phải nơi mặc định để lưu publisher attempt có kết quả UNKNOWN**: khi publisher chưa biết broker đã nhận, nguồn tin cậy để retry thường là **outbox/sự kiện được lưu bền** ở phía publisher. DLQ chủ yếu lưu message đã đi vào queue nhưng gặp điều kiện dead-letter.

### Requeue nóng là một lỗi vận hành

Nếu consumer liên tục `basicNack(tag,false,true)` khi database đang lỗi, broker có thể giao lại tức thì, tạo vòng lặp CPU/network và chiếm prefetch. Cần retry budget, backoff và phân biệt lỗi tạm thời với poison message.

## 17. Lab 1: nhìn thấy hai message có cùng eventId

**Môi trường:** vhost `retry-lab`, queue `lab.orders.retry.q`, không có consumer khác và queue trống ban đầu. Chỉ dùng dữ liệu thử nghiệm.

1. Chạy **`DuplicatePublishDemo`** ở mục 13.
2. Quan sát log `BROKER CONFIRMED attempt-A` và `BROKER CONFIRMED attempt-B`.
3. Dùng RabbitMQ Management UI hoặc CLI kiểm tra queue:

~~~bash
rabbitmqctl list_queues -p retry-lab name messages_ready messages_unacknowledged consumers
~~~

4. Kỳ vọng `messages_ready=2` nếu queue bắt đầu trống, cả hai publish được confirm, không có consumer và không có TTL/limit làm message biến mất.
5. Dùng consumer lab hoặc **Get messages** với phương án không tự làm mất dữ liệu thử nghiệm một cách ngoài ý muốn, đọc metadata `messageId`, `eventId`, `publishAttemptId`.

| Delivery | eventId | publishAttemptId | Diễn giải |
| --- | --- | --- | --- |
| A | `evt-order-1001` | `attempt-A` | Lần gửi thứ nhất |
| B | `evt-order-1001` | `attempt-B` | Lần gửi thứ hai cho **cùng sự kiện** |

**Kết luận:** `messageId` trùng **không làm RabbitMQ tự khử trùng**. Mỗi message trong queue có thể được giao lần đầu với `redelivered=false`.

## 18. Lab 2: nhận trùng nhưng nghiệp vụ chỉ xử lý một lần

Dùng queue trên và một consumer idempotent kết nối cơ sở dữ liệu lab. Nếu triển khai đoạn Spring ở mục 15, cần cài dependency **Jackson Databind**, cấu hình `DataSource`/`JdbcTemplate`, chạy schema PostgreSQL tương ứng và bổ sung validation nghiệp vụ trước khi bật listener.

### Kịch bản

1. Consumer nhận message attempt A.
2. Transaction chèn `processed_message('order-projection','evt-order-1001')`, cập nhật `order_projection`, rồi commit.
3. Listener trả về thành công, container ACK delivery A.
4. Consumer nhận message attempt B có cùng eventId.
5. Unique constraint cho biết eventId đã xử lý, consumer **không cập nhật nghiệp vụ lần nữa**.
6. Listener trả về thành công và ACK delivery B.

### Kết quả cần xác minh

| Chỉ số/đối tượng | Kết quả mong đợi |
| --- | --- |
| Message được consumer nhận | **2** deliveries |
| Bản ghi `processed_message` cho cùng consumer + eventId | **1** |
| Trạng thái `order_projection` cho `ORD-1001` | **1 trạng thái cuối đúng** |
| Cờ `redelivered` của hai message | Có thể đều `false` |
| Delivery được ACK | **2** ACK độc lập (hoặc container quản lý phù hợp) |

Nếu consumer crash **sau DB commit nhưng trước ACK**, broker có thể redeliver attempt A. Kiểm tra idempotency vẫn phải bảo vệ được side effect. Đây là một dạng duplicate khác với việc publisher phát attempt B.

## 19. Lab 3: mất confirm và trạng thái UNKNOWN

Thử trên **broker lab** và network mô phỏng lỗi có kiểm soát, không fault-inject lên production.

1. Publisher lưu sẵn `eventId=E2` trong một outbox record lab.
2. Bật confirms, publish lần đầu và đánh dấu `IN_FLIGHT`.
3. Mô phỏng mất kết nối hoặc dừng client trước khi quan sát đủ publisher confirm. **Không giả định chính xác ACK/message nào bị mất chỉ dựa trên timing**.
4. Đánh dấu `UNKNOWN` cho attempt chưa có kết quả.
5. Tạo channel mới và retry **cùng eventId=E2**, khác `publishAttemptId`.
6. Quan sát queue và log: có thể chỉ có bản retry, hoặc **có cả hai**.
7. Consumer dùng idempotency để xử lý an toàn bất kể số bản broker thực sự có.

**Cần báo cáo đúng:** Nếu không nhận confirm thì bạn **không biết chắc** broker đã nhận message hay chưa. Không thể viết assertion rằng mỗi lần cắt mạng sẽ luôn tạo đúng hai message.

### Đối chiếu khi kết nối phục hồi

~~~text
Channel A:
  publishSequence=12, eventId=E2, attempt=A
  connection lost -> state=UNKNOWN

Channel B:
  publishSequence=1,  eventId=E2, attempt=B
  confirm ACK -> state=BROKER_CONFIRMED

=> Attempt A có thể đã tới broker.
=> Consumer vẫn phải idempotent theo E2.
~~~

## 20. Lab 4: publisher return không phải retry timeout

Thử trong một vhost lab với **named direct exchange** có một binding `order.created`. Gửi routing key `order.unknown` với `mandatory=true`, bật returns callback và publisher confirms.

| Quan sát | Giải thích |
| --- | --- |
| `basic.return` với `NO_ROUTE` | Không có đường đến queue cuối theo topology |
| Có thể nhận publisher confirm ACK | Broker xử lý publish, nhưng không route tới queue |
| Retry cùng key ngay lập tức | Thường không thay đổi kết quả |
| Tạo binding phù hợp rồi republish có kiểm soát | Có thể đưa **message mới** đến queue đích |

Nếu main exchange dùng **alternate exchange** và AE route được tới fallback queue, **không có return** không đồng nghĩa sự kiện đã đến queue nghiệp vụ cần thiết.

## 21. Logging, metrics và alerting khi retry

Một sự kiện cần **hai lớp thông tin**: ID ổn định theo nghiệp vụ và ID theo mỗi lần publish.

~~~json
{
  "service": "order-service",
  "eventId": "evt-order-1001",
  "publishAttemptId": "attempt-B",
  "channelGeneration": "conn-7/channel-2",
  "publishSequence": 1,
  "exchange": "orders.events",
  "routingKey": "order.created",
  "confirm": "ACK",
  "return": "NOT_RETURNED",
  "retryReason": "PREVIOUS_ATTEMPT_UNKNOWN",
  "attemptCount": 2,
  "consumerOutcome": "NOT_OBSERVED"
}
~~~

Đây là **log ứng dụng minh họa**, không phải bản ghi RabbitMQ tự phát. `confirm=ACK` không thể thay `consumerOutcome`, và `return=NOT_RETURNED` không tự chứng minh tất cả queue mong muốn đã nhận.

| Metric / cảnh báo | Vì sao hữu ích? |
| --- | --- |
| Publish attempts và ACK/NACK rate | Tỷ lệ broker xác nhận, tỷ lệ lỗi |
| `UNKNOWN` hoặc confirm timeout | Connection/broker chậm, nguy cơ retry duplicate |
| Publisher returns | Routing/key/topology sai |
| Outbox pending/in-flight quá hạn | Worker lỗi, lease kẹt, backlog tăng |
| Retry attempts và `EXHAUSTED` | Retry storm hoặc sự kiện chưa được phát |
| Số duplicate **được consumer phát hiện** | Đo mức retry/redelivery phải chặn |
| Queue ready/unacknowledged, deliver/ack rate | Phân biệt backlog với consumer xử lý chậm |
| DLQ, fallback queue và message age | Phát hiện poison message, unroutable |
| Memory/disk alarms, flow control, quorum health | Broker chịu áp lực hoặc mất khả năng xác nhận |

**Không dùng `eventId`/`publishAttemptId` làm nhãn Prometheus** cho từng event vì cardinality cao; giữ ID trong log/tracing, metric nên tổng hợp theo service, exchange, queue, vhost và loại kết quả.

## 22. Quorum queue, lưu bền, giới hạn tải và bảo mật

**Quorum queue** có replication dựa trên quorum và semantics xác nhận publish gắn với trạng thái commit/lưu trữ tương ứng. Đây là lựa chọn cho bài toán chịu lỗi node, nhưng vẫn có các giới hạn:

- Quorum queue **không khử trùng theo `messageId`** trong workflow RabbitMQ AMQP thông thường.
- Khi publisher không nhận confirm vì mất mạng, **retry vẫn có thể tạo duplicate** dù queue là quorum.
- Dù message persistent và queue durable, việc xóa volume/cluster hoặc policy không phù hợp vẫn có thể gây mất dữ liệu.
- Confirm ACK không thay consumer acknowledgement, idempotency hoặc transaction của database.
- Quorum queue và dead-lettering có chi phí lưu trữ/replication; cần theo dõi throughput, disk, memory, delivery limit và khả năng phục hồi.

### Bảo vệ broker trước retry storm

- Đặt **max in-flight / confirm window** ở publisher.
- Dùng exponential backoff + jitter và circuit breaker.
- Không bật worker retry vô hạn song song trên cùng outbox record.
- Giám sát queue length/age, publisher confirm latency, memory/disk alarms và broker flow control.
- Tách nguồn phát lưu bền khỏi callback xử lý network để sự cố không làm “quên” event pending.

### Bảo mật và quyền

- Publisher cần quyền **write** trên exchange đúng vhost; consumer cần quyền **read** trên queue của nó. Tài khoản deploy topology có thể có `configure` riêng.
- Dùng **TLS** trên kết nối cần mã hóa, giữ credentials trong secret manager/biến môi trường được bảo vệ.
- Không log toàn payload nếu có thông tin cá nhân, token hoặc dữ liệu thanh toán. Đủ `eventId`, attempt ID và metadata có kiểm soát để truy vết.
- Hạn chế quyền replay dữ liệu nhạy cảm; lưu audit người yêu cầu replay, lý do, số lần và kết quả.

## 23. Các anti-pattern thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| `basicPublish` không exception ⇒ `sent=true` | Không biết broker đã xác nhận chưa | Publisher confirms |
| Timeout ⇒ “chắc chắn chưa gửi” | Có thể tạo duplicate khi retry | Trạng thái `UNKNOWN` và idempotency |
| Retry cùng event nhưng **eventId mới** | Consumer không nhận diện được trùng | Giữ eventId ổn định |
| Chỉ dựa vào `redelivered` | Không phát hiện publisher duplicate | Unique key nghiệp vụ |
| Tin `messageId` làm broker dedupe | RabbitMQ vẫn lưu hai publish | Consumer idempotency |
| Retry liên tục `NO_ROUTE` | Không tạo binding mới; tăng tải | Sửa routing/topology |
| Chỉ nhìn publisher confirm ACK | Unroutable vẫn có thể được ACK | `mandatory`/returns, AE, smoke test |
| Auto recovery được coi là publish recovery hoàn chỉnh | Outstanding attempts mất trạng thái | Outbox và recovery có kiểm soát |
| Xóa outbox sau lời gọi publish | Crash có thể làm mất sự kiện | Cập nhật sau confirm/return theo hợp đồng |
| Không có lease khi nhiều relay | Hai relay có thể cùng publish một event | Claim/lease/locking đúng DB |
| Ghi idempotency trước rồi commit DB nghiệp vụ sau | Lỗi giữa hai transaction làm mất xử lý | Gộp trong cùng transaction |
| Consumer ACK trước commit | Mất nghiệp vụ khi xử lý lỗi | Commit trước ACK |
| Consumer nack requeue vô hạn | Hot loop, quá tải RabbitMQ | Retry budget, backoff, DLQ |
| Không giới hạn outstanding retries | Tăng RAM, disk, latency khi broker chậm | Backpressure và alert |
| Dùng publisher sequence làm eventId | Sequence đổi theo channel | EventId ở cấp nghiệp vụ |

## 24. Checklist review trước production

- [ ] Lời gọi publish **không** được coi là broker-confirmed chỉ vì không exception.
- [ ] Publisher confirms được bật và ACK/NACK/timeout đều được ghi nhận.
- [ ] Có `mandatory`/returns và/hoặc AE phù hợp nếu cần bảo đảm đường routing cuối.
- [ ] Có trạng thái `UNKNOWN` cho mất confirm; retry không giả định attempt cũ chắc chắn thất bại.
- [ ] `eventId` **giữ nguyên** qua retry; `publishAttemptId` phân biệt từng attempt.
- [ ] Không dựa vào AMQP `messageId` hoặc `redelivered` để broker tự dedupe.
- [ ] Có nguồn sự kiện bền (transactional outbox hoặc tương đương) và lease khi có nhiều relay.
- [ ] Retry theo loại lỗi, có backoff/jitter, maxAttempts và trạng thái EXHAUSTED.
- [ ] Không retry nóng các lỗi quyền, topology, schema hoặc unroutable.
- [ ] Consumer kiểm tra `(consumer_name,event_id)` hoặc khóa nghiệp vụ trong transaction.
- [ ] Consumer ACK chỉ sau khi commit hoặc xác minh duplicate đã xử lý.
- [ ] Nếu có side effect ngoài DB, dùng idempotency key hoặc reconciliation/compensation.
- [ ] Có test publisher duplicate **và** consumer redelivery; không chỉ test đường thành công.
- [ ] DLX/DLQ, alternate exchange, retry queue được cấu hình và kiểm chứng riêng.
- [ ] Kiểm tra durability/quorum queue và giới hạn tài nguyên phù hợp yêu cầu chịu lỗi.
- [ ] Có alerts cho outbox backlog, unknown, retry exhausted, publisher returns, DLQ và consumer duplicate.
- [ ] Có TLS/ACL/vhost ít quyền, secret an toàn, tránh logging payload nhạy cảm.

## 25. Câu hỏi tự đánh giá

1. Vì sao một publisher **đã gửi thành công tới broker** vẫn có thể quyết định retry?
2. Với confirm timeout, tại sao không được kết luận message chắc chắn chưa được broker lưu?
3. Hãy phân biệt `NACK`, `UNROUTABLE` và `UNKNOWN`. Trường hợp nào nên sửa routing thay vì retry ngay?
4. Hai message có cùng `messageId` trong RabbitMQ có bị broker tự loại một bản không?
5. Vì sao hai bản publish cho cùng `eventId` có thể đều có `redelivered=false` khi consumer nhận?
6. `publishAttemptId` nên thay đổi hay giữ nguyên qua hai retries? `eventId` thì sao?
7. Một relay crash sau broker confirm nhưng trước khi cập nhật outbox. Điều gì có thể xảy ra khi relay khởi động lại?
8. Unique constraint `(consumer_name,event_id)` giải quyết vấn đề gì? Vì sao không chỉ dùng một bảng chung keyed duy nhất theo eventId cho mọi consumer?
9. Vì sao idempotency row và update nghiệp vụ cần ở **cùng transaction**?
10. Publisher confirm ACK có chứng minh queue nghiệp vụ đã nhận hoặc consumer đã cập nhật DB không?
11. Khi AE route sang fallback queue, vì sao có thể không nhận publisher return?
12. Quorum queue có bảo đảm không còn duplicate sau confirm timeout không?
13. Hãy đề xuất lịch retry có exponential backoff, jitter, maxAttempts và hành vi khi EXHAUSTED.
14. Nếu consumer gặp lỗi tạm thời và liên tục `nack(requeue=true)`, hậu quả vận hành là gì?
15. Thiết kế một bài smoke test chạy publisher hai lần cùng eventId và xác minh consumer chỉ ghi một bản ghi nghiệp vụ.

## 26. Tài liệu tham khảo

- [RabbitMQ — Publisher Confirms and Consumer Acknowledgements](https://www.rabbitmq.com/docs/confirms): broker confirm, consumer ACK, lost confirms và semantics.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): lỗi connection, publisher recovery và nguy cơ duplicate.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): publish, mandatory, publisher returns và unroutable messages.
- [RabbitMQ — Exchanges](https://www.rabbitmq.com/docs/exchanges): routing, binding và queue đích.
- [RabbitMQ — Alternate Exchanges](https://www.rabbitmq.com/docs/ae): routing fallback.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): dead-lettering sau khi vào queue.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): durability, replication và giới hạn.
- [RabbitMQ Java Client API](https://rabbitmq.github.io/rabbitmq-java-client/api/current/): `Channel.confirmSelect`, `basicPublish`, `waitForConfirmsOrDie`.
- [Spring AMQP — Reference](https://docs.spring.io/spring-amqp/reference/): `RabbitTemplate`, `CorrelationData`, publisher confirms/returns và listener acknowledgements.

### Ghi nhớ

**Retry sau lỗi có thể làm một sự kiện được publish nhiều lần.** Nguyên nhân điển hình là broker đã tiếp nhận message, nhưng publisher **không nhận được confirm** và chỉ biết trạng thái **UNKNOWN**. Không thể loại bỏ cửa sổ lỗi đó bằng cách tăng timeout, bật durable/quorum queue hay dựa vào `messageId`. Thiết kế đáng tin cậy phải kết hợp **publisher confirms**, **`mandatory`/returns** cho routing, **transactional outbox** để giữ sự kiện trước khi publish, **retry có giới hạn/backoff** với `eventId` ổn định và **consumer idempotent trong transaction**. Publisher chịu trách nhiệm phát ít nhất một lần theo hợp đồng; consumer phải chịu được trùng lặp và chỉ ACK sau khi hoàn tất nghiệp vụ.
