# MQTT, STOMP và ranh giới sử dụng plugin giao thức trong RabbitMQ

## Mục tiêu bài học

RabbitMQ nổi tiếng với AMQP 0-9-1, nơi Java Client và Spring AMQP gửi message vào **exchange**, dùng **routing key/binding** để đưa message vào **queue**, rồi consumer xử lý cùng publisher confirm và acknowledgement. Trong thực tế, hệ thống còn kết nối với thiết bị IoT, ứng dụng trình duyệt, công cụ đơn giản hoặc dịch vụ chỉ có thư viện MQTT/STOMP. RabbitMQ có plugin giao thức giúp những client này sử dụng cùng broker và cùng mô hình định tuyến bên dưới.

Bài thuộc chương **Kết nối nhiều hệ thống**. Trọng tâm là **khi nào nên dùng MQTT/STOMP, các plugin ánh xạ vào RabbitMQ ra sao, và ở đâu ranh giới tương thích khiến ứng dụng cần thiết kế thêm**.

Học xong, bạn cần:

1. Phân biệt giao thức **MQTT**, **STOMP**, **AMQP 0-9-1**, **WebSocket transport** và plugin tương ứng.
2. Cài đặt, cấu hình listener, vhost, TLS và kiểm tra plugin trên các node RabbitMQ.
3. Giải thích cách MQTT topic/STOMP destination ánh xạ sang **exchange, queue, binding, routing key** của AMQP.
4. Nhận diện những giới hạn: **MQTT QoS 2 không được hỗ trợ**, không có MQTT shared subscriptions, retained messages bị giới hạn; STOMP có semantics queue/topic và ACK khác AMQP.
5. Thiết kế thử nghiệm giao tiếp **MQTT ↔ Java/Spring AMQP** và **STOMP ↔ Java/Spring AMQP**, bảo vệ credentials và theo dõi độ tin cậy.

> **Phạm vi phiên bản:** Nội dung tham chiếu tài liệu RabbitMQ **4.4** tại thời điểm soạn. Một số giới hạn, defaults và trường cấu hình đã thay đổi giữa RabbitMQ 3.x/4.x; đối chiếu với phiên bản thực tế trước khi đưa vào production. Các tên miền, vhost, tài khoản và địa chỉ đều là ví dụ.

## 1. Plugin giao thức thay đổi điều gì trong kiến trúc?

Một plugin giao thức cung cấp listener và cách xử lý wire protocol, nhưng **không tự tạo cluster độc lập, không tự nhân bản toàn bộ dữ liệu và không tự đảm bảo exactly-once**.

```text
Thiết bị IoT MQTT ─── MQTT TCP/TLS ─── rabbitmq_mqtt (1883/8883) ──┐
                                                                     │
Ứng dụng STOMP ───── STOMP TCP/TLS ── rabbitmq_stomp (61613/61614) ───┤
                                                                     v
Trình duyệt MQTT ── WebSocket ────── rabbitmq_web_mqtt (15675) ───> RabbitMQ
                                                                     |
Trình duyệt STOMP ── WebSocket ───── rabbitmq_web_stomp (15674) ──>  Exchange
                                                                     |
Java/Spring AMQP ── AMQP 0-9-1 ──────────────── (5672/5671) ───────> Queue
                                                                     |
                                                               Java Consumer
```

Đường mũi tên trong sơ đồ thể hiện khả năng đưa message vào hệ thống chung; **thực tế cần cùng vhost, exchange, binding, quyền truy cập và chuẩn payload** thì message mới đi đúng nơi.

| Thành phần | Vai trò chính | Nơi thường dùng | Điều không được ngầm định |
| --- | --- | --- | --- |
| **`rabbitmq_mqtt`** | MQTT 3.1/3.1.1/5.0 publish/subscribe | Device, gateway IoT, hệ thống telemetry | Không hỗ trợ QoS 2; không trở thành MQTT broker đầy đủ mọi tính năng MQTT |
| **`rabbitmq_stomp`** | STOMP 1.0–1.2 theo mô hình text frame | Client STOMP đơn giản hoặc hệ thống cần chuẩn STOMP | STOMP destination không mặc nhiên tương đương tên queue AMQP |
| **`rabbitmq_web_mqtt`** | MQTT đi qua WebSocket | MQTT browser client | Không thay thế MQTT protocol hoặc tự tạo broker mới |
| **`rabbitmq_web_stomp`** | STOMP đi qua WebSocket | Web app dùng STOMP client | Không mở raw TCP 61613 cho browser; dùng endpoint `/ws` |
| **AMQP 0-9-1** | API định tuyến/queue/confirm/ack đầy đủ | Backend Java/Spring AMQP | Không phải giao thức MQTT hay STOMP |
| **RabbitMQ Stream Protocol** | Ghi/đọc log bằng offset/retention của stream | Throughput lớn, replay và stream-oriented use case | Không có semantics tương đương MQTT QoS hay STOMP destinations |

**Không nhầm plugin giao thức với Federation hoặc Shovel.** MQTT/STOMP plugin giúp **client dùng giao thức khác kết nối cùng broker**. Federation/Shovel là cơ chế **chuyển message giữa các broker/cluster** và cần cấu hình, độ tin cậy, monitoring riêng.

## 2. Khi nào chọn MQTT, STOMP hay AMQP?

| Bài toán | Chọn ưu tiên | Lý do | Khi cần xem lại lựa chọn |
| --- | --- | --- | --- |
| Cảm biến gửi telemetry, thiết bị có thư viện MQTT | **MQTT QoS 0/1** | Topic dạng phân cấp, client gọn, session/Will của MQTT | Cần QoS 2, shared subscription theo chuẩn MQTT hoặc retained HA tuyệt đối |
| Thiết bị cần nhận lệnh điều khiển theo topic | **MQTT** | Topic filters và subscriber riêng theo client ID | Cần đảm bảo transaction nghiệp vụ hoặc thứ tự đặc biệt giữa nhiều stream |
| STOMP client sẵn có cần gửi/nhận qua text frames | **STOMP** | Đơn giản, hỗ trợ `SEND`/`SUBSCRIBE`/`ACK` | Dự án backend Java đã dùng AMQP đầy đủ hoặc cần publisher confirm tùy chỉnh |
| Backend Java/Spring xử lý đơn hàng, retry, DLX, quorum queue | **AMQP 0-9-1** | Quản lý rõ exchange, binding, queue, confirm, ack, điều tiết | Nếu client bị giới hạn giao thức hoặc workload thực chất là stream |
| Web app yêu cầu nhận notification trực tiếp | **Web STOMP/Web MQTT** hoặc backend gateway | Có thể vận chuyển giao thức qua WebSocket | Đưa credentials dài hạn, quyền quản trị hoặc broker listener ra công khai |
| Nhiều cluster RabbitMQ trao đổi event qua WAN | **Federation/Shovel**, có thể kết hợp protocol plugins | Cần cầu nối broker-to-broker | Chỉ bật MQTT/STOMP plugin không giải quyết liên kết nhiều cluster |

**Quyết định nên dựa trên semantics, không chỉ cổng mạng:** một hệ thống có thể chạy đồng thời MQTT cho edge devices, STOMP cho một client cũ và AMQP cho xử lý nghiệp vụ; tất cả cùng chia sẻ RabbitMQ broker **nhưng mỗi client phải chấp nhận semantics của giao thức nó đang dùng**.

## 3. Cài đặt plugin và mở đúng listener

Plugin MQTT/STOMP và WebSocket tương ứng được phân phối cùng RabbitMQ. Cần **enable**, kiểm tra listener hiệu lực và cấu hình mạng trên **mọi node mà client/load balancer có thể kết nối**.

### 3.1. Bật plugin

```bash
# Trên node RabbitMQ có quản trị plugin
rabbitmq-plugins enable rabbitmq_mqtt
rabbitmq-plugins enable rabbitmq_stomp

# Chỉ bật các plugin WebSocket nếu cần browser clients
rabbitmq-plugins enable rabbitmq_web_mqtt
rabbitmq-plugins enable rabbitmq_web_stomp

# Kiểm tra plugin, listener và port thực tế
rabbitmq-plugins list -e
rabbitmq-diagnostics listeners
```

Trong cluster ba node, việc enable một plugin trên node A **không đủ** nếu load balancer có thể đưa MQTT client sang node B/C. Quản lý `enabled_plugins` và cấu hình listener bằng automation/manifest trên từng node phù hợp.

### 3.2. Cổng mặc định

| Giao thức/listener | Không TLS | Với TLS/WSS | Ghi chú |
| --- | --- | --- | --- |
| AMQP 0-9-1 | 5672 | 5671 | Backend Java/Spring |
| MQTT native | 1883 | 8883 | Do `rabbitmq_mqtt` cung cấp; SSL listener cần cấu hình |
| STOMP native | 61613 | 61614 | Do `rabbitmq_stomp` cung cấp; SSL listener cần cấu hình |
| MQTT over WebSocket | 15675 qua `ws://` | WSS cấu hình riêng; cổng ví dụ 15676 | Endpoint thường là `/ws` |
| STOMP over WebSocket | 15674 qua `ws://` | WSS cấu hình riêng; cổng ví dụ 15673 | Endpoint thường là `/ws` |
| RabbitMQ Management | 15672 | 15671 | Chỉ có khi Management plugin bật; không phải cổng MQTT/STOMP |
| Erlang distribution | 25672 thường gặp | Cấu hình inter-node TLS riêng | Dành cho cluster, không phải client protocol |

Các cổng WSS được liệt kê dưới dạng **ví dụ cấu hình**; plugin WebSocket không nhất thiết mở cổng WSS cho đến khi khai báo TLS listener. Luôn lấy giá trị thực từ `rabbitmq-diagnostics listeners` và cấu hình triển khai.

### 3.3. Ví dụ `rabbitmq.conf` trong lab

Giả sử thiết bị/ứng dụng dùng vhost `iot` với quyền được cấp sẵn:

```ini
# Chỉ chạy ở lab/private subnet nếu còn mở plaintext
mqtt.listeners.tcp.default = 1883
mqtt.allow_anonymous = false
mqtt.vhost = iot
mqtt.exchange = amq.topic
mqtt.prefetch = 10
mqtt.max_session_expiry_interval_seconds = 3600

stomp.listeners.tcp.1 = 61613
stomp.default_vhost = iot
stomp.default_topic_exchange = amq.topic
```

Ý nghĩa:

- `mqtt.exchange = amq.topic` dùng exchange kiểu **topic** đã có sẵn trong vhost, giúp MQTT tương tác với AMQP/STOMP.
- `mqtt.vhost` xác định vhost mặc định cho MQTT, vì MQTT không có vhost header chuẩn như STOMP.
- `mqtt.max_session_expiry_interval_seconds` giới hạn thời gian session có thể còn sống sau khi client ngắt kết nối, giảm queue tồn đọng.
- `stomp.default_vhost` được dùng khi client không cung cấp `host` trong STOMP `CONNECT`; nếu cung cấp thì hostname/vhost header được xem xét theo quy tắc của STOMP adapter.

**Không mang cấu hình plaintext vào môi trường mạng không tin cậy.** Môi trường production nên dùng TLS và bắt buộc client xác minh certificate/hostname; thiết lập listener phù hợp rồi giới hạn hoặc tắt cổng plaintext.

### 3.4. Ví dụ bật TLS listener cho MQTT/STOMP

```ini
# Các file certificate/key của RabbitMQ node
ssl_options.cacertfile = /etc/rabbitmq/tls/ca.pem
ssl_options.certfile   = /etc/rabbitmq/tls/server-fullchain.pem
ssl_options.keyfile    = /etc/rabbitmq/tls/server-key.pem

# Ví dụ server-authenticated TLS, không yêu cầu client certificate.
# Nếu dùng mTLS, cần chuyển sang verify_peer và cấu hình client cert.
ssl_options.verify = verify_none
ssl_options.fail_if_no_peer_cert = false

mqtt.listeners.ssl.default = 8883
stomp.listeners.ssl.1 = 61614
```

Đây là **đoạn cấu hình minh họa bổ sung**, không bảo đảm những listener plaintext đã tự tắt. Kiểm tra lại và cấu hình TLS-only hoặc firewall/network policy theo chính sách bảo mật. `verify_none` là lựa chọn phía RabbitMQ **không kiểm tra chứng chỉ của client**; client MQTT/STOMP vẫn phải kiểm tra chain CA và hostname của server. Khi dùng mTLS, cả hai phía cần trust store và certificate phù hợp.

## 4. MQTT: topic và QoS được ánh xạ vào mô hình RabbitMQ ra sao?

### 4.1. Từ MQTT topic đến AMQP exchange

MQTT client không tự biết RabbitMQ exchange và queue. Client chỉ:

- `PUBLISH` message tới một **topic** như `devices/rack7/temperature`.
- `SUBSCRIBE` một **topic filter** như `devices/+/temperature` hoặc `devices/#`.
- Yêu cầu mức chất lượng chuyển tin (`QoS 0` hoặc `QoS 1`) và session.

Phía RabbitMQ, plugin MQTT dùng **topic exchange** (mặc định `amq.topic`), tạo binding và queue phục vụ subscription.

```mermaid
flowchart LR
    D["Device MQTT PUBLISH<br/>devices/rack7/temperature"] --> MP["rabbitmq_mqtt"]
    MP --> E["Topic exchange amq.topic"]
    E -->|"routing key devices.rack7.temperature"| Q["AMQP queue iot.telemetry.q"]
    Q --> J["Spring AMQP @RabbitListener"]
    E -->|"MQTT subscription queue"| M["MQTT subscriber"]
```

Do MQTT dùng dấu `/` để chia cấp và AMQP topic exchange dùng dấu `.`, plugin có phép ánh xạ:

| MQTT | AMQP topic exchange | Ý nghĩa |
| --- | --- | --- |
| `devices/rack7/temperature` | `devices.rack7.temperature` | Topic/routing key cụ thể |
| `devices/+/temperature` | `devices.*.temperature` | Một cấp bất kỳ |
| `devices/#` | `devices.#` | Không hoặc nhiều cấp |
| `+` | `*` | Wildcard một cấp |
| `#` | `#` | Wildcard nhiều cấp |

**Ranh giới quan trọng:** nên tránh dùng **dấu chấm trong literal MQTT topics** hoặc **dấu slash trong literal AMQP routing keys** cho những luồng cần liên thông, vì phép chuyển `/` ↔ `.` có thể tạo kết quả không như mong đợi. Hãy quy định schema topic ngay từ đầu.

### 4.2. QoS 0, QoS 1 và giới hạn QoS 2

| QoS yêu cầu | Semantics MQTT | RabbitMQ MQTT plugin | Hệ quả ứng dụng |
| --- | --- | --- | --- |
| **QoS 0** | At most once ở một chặng truyền, không PUBACK | **Hỗ trợ** | Có thể mất message nếu socket chập chờn hoặc subscriber chậm; không dùng cho dữ liệu đòi hỏi chắc chắn |
| **QoS 1** | At least once ở một chặng, có `PUBACK` | **Hỗ trợ** | Có thể duplicate khi retry/reconnect; dùng `eventId` + idempotency |
| **QoS 2** | Exactly once delivery theo giao thức MQTT | **Không hỗ trợ** | Không chọn plugin này nếu contract bắt buộc MQTT QoS 2 |

Trong RabbitMQ MQTT plugin:
- MQTT 3.1/3.1.1 client **publish QoS 2** được **hạ xuống QoS 1**.
- MQTT 5.0 client **publish QoS 2** bị **ngắt kết nối**, reason code **155 — QoS not supported**.

Do đó không thể nói “RabbitMQ hỗ trợ MQTT 5.0 nên hỗ trợ đủ QoS 0/1/2”. Và **QoS 1 không phải exactly-once business processing**: thiết bị có thể gửi lại event, consumer AMQP có thể nhận message trùng sau reconnect, và business handler phải idempotent.

### 4.3. Session và queue phía dưới

Plugin tạo queue theo các subscription của mỗi MQTT client. Trong một session có thể có:

- **0 queue** nếu chỉ publish, không subscribe.
- **1 queue** nếu chỉ subscribe một mức QoS.
- **2 queue** nếu cùng session có subscriptions QoS 0 và QoS 1.

Với plugin RabbitMQ, queue thường có tên dạng:

```text
mqtt-subscription-<client-id>qos0
mqtt-subscription-<client-id>qos1
```

MQTT client **không được truy cập/điều khiển các queue này bằng các lệnh AMQP**. Chúng là chi tiết triển khai do plugin tự quản lý.

**Session expiry** quyết định session có thể tồn tại qua ngắt TCP không:

- Với MQTT 3.1.1, `CleanSession = true` thường kết thúc session cùng connection; `CleanSession = false` yêu cầu trạng thái lâu hơn.
- Với MQTT 5.0, `Session Expiry Interval > 0` cho phép session tồn tại sau khi network connection kết thúc, tùy giới hạn server.
- Queue/session kéo dài có thể giữ message và chiếm RAM/đĩa; mặc định giới hạn `mqtt.max_session_expiry_interval_seconds` là **86400 giây (một ngày)** ở phiên bản tài liệu đang xét.

Đừng đặt thời gian vô hạn cho lượng thiết bị kết nối/ngắt liên tục nếu chưa thiết kế lifecycle/cleanup.

### 4.4. Khi nào plugin dùng quorum queue cho MQTT session?

Mặc định plugin dùng **classic queue** cho nhiều MQTT subscribers. Có thể chọn:

```ini
# CHỈ cân nhắc cho cluster mới, trước khi có durable MQTT subscriptions
mqtt.durable_queue_type = quorum
```

Thiết lập này được áp dụng cho subscription **QoS 1** có session sống lâu hơn kết nối mạng (MQTT 5.0 có Session Expiry Interval > 0 hoặc MQTT 3.1.1 `CleanSession = false`).

**Không bật tùy tiện trên hệ thống đã có durable subscriptions**: kiểu queue là thuộc tính cố định khi khai báo, thay đổi cấu hình có thể tạo lỗi `queue type mismatch` khi client reconnect. Quorum queue có overhead khai báo/replication, không phù hợp mọi hệ thống có hàng trăm nghìn subscriber churn cao.

Với **QoS 0 session chỉ sống trong lúc connection**, plugin có kiểu **MQTT QoS 0 queue** dạng ảo (không có queue process/disk storage riêng). Cơ chế này tối ưu fan-out nhưng có thể bỏ bớt QoS 0 messages khi connection mailbox quá tải; ngưỡng quản lý qua `mqtt.mailbox_soft_limit`, mặc định **200**. Đây là lý do những message cần bảo toàn cao không nên đi theo đường QoS 0.

### 4.5. Retained messages: hỗ trợ có giới hạn

MQTT retained message giúp subscriber mới nhận giá trị được giữ gần nhất của một topic trong nhiều MQTT broker. RabbitMQ plugin **hỗ trợ retained** nhưng cần biết:

1. Retained store mặc định dùng **DETS**, có thể đổi sang ETS bằng cấu hình, cả hai lưu ở **phạm vi từng node**.
2. Retained messages **không được tự nhân bản sang các node khác trong cluster**; publish retained trên A rồi subscribe trên B có thể không nhận được retained như mong đợi.
3. Trong bản triển khai nêu ở tài liệu, subscriber dùng **wildcard filter** như `devices/#` hoặc `devices/+/temperature` **không nhận lại retained messages**.
4. Mặc định không nên xem retained như cơ chế “trạng thái thiết bị bền vững toàn cluster”; nếu cần snapshot/state HA, thiết kế kho trạng thái hoặc dịch vụ tương ứng.

Các khả năng MQTT 5.0 khác (Message Expiry Interval, Will/Will Delay, Topic Alias, Subscription Options) có hỗ trợ nhưng vẫn cần xác minh điều kiện và giới hạn tương ứng. **MQTT shared subscriptions** và gói `AUTH` dùng cho re-authentication **không được hỗ trợ** ở plugin này.

## 5. STOMP: text frame, destination và RabbitMQ queue semantics

STOMP là giao thức nhắn tin dạng **text frame**, phổ biến với những client muốn mô hình `CONNECT`, `SEND`, `SUBSCRIBE`, `MESSAGE`, `ACK`, `NACK` đơn giản. RabbitMQ adapter hỗ trợ STOMP **1.0–1.2** và ánh xạ các lệnh sang thao tác AMQP bên trong.

### 5.1. Một frame STOMP trông như thế nào?

```text
CONNECT
accept-version:1.2
host:iot
login:stomp_worker
passcode:<lab-password>

<NUL>
```

`<NUL>` trong ví dụ là **ký hiệu đại diện cho byte 0x00** kết thúc frame, không phải chuỗi năm ký tự `<NUL>` để gửi nguyên văn. Dòng trống giữa headers và body cũng là thành phần quan trọng; production nên dùng thư viện STOMP thay vì tự ghép frame ở socket.

Sau `CONNECT` thành công, server trả `CONNECTED`. STOMP 1.1/1.2 dùng header `host` để chọn vhost; RabbitMQ STOMP plugin cho phép bỏ qua và khi đó dùng `stomp.default_vhost` (mặc định `/`).

### 5.2. STOMP destination không phải tên queue tự do

RabbitMQ STOMP adapter hỗ trợ nhiều tiền tố đích với semantics khác nhau:

| Destination | `SEND` làm gì? | `SUBSCRIBE` làm gì? | Phù hợp |
| --- | --- | --- | --- |
| `/queue/orders.jobs` | Publish tới **default exchange** với routing key là tên queue; có thể tạo queue do STOMP quản lý | Subscribe shared queue, queue có thể được khai báo bởi adapter | Hàng đợi công việc STOMP đơn giản |
| `/amq/queue/orders.jobs` | Publish trực tiếp tới queue **đã tồn tại**, qua default exchange | Subscribe **queue có sẵn**; nếu không tồn tại thì lỗi | Liên thông với queue do Java/Spring AMQP khai báo |
| `/exchange/orders.events/orders.created` | Publish tới exchange `orders.events`, routing key `orders.created` | Nếu subscribe exchange, adapter tạo **queue exclusive, auto-delete** rồi bind | Event theo exchange/routing key |
| `/topic/sensors.rack7.temperature` | Publish tới exchange `amq.topic` với routing key tương ứng | Tạo queue subscription tạm và bind topic pattern | Fan-out dạng topic |
| `/temp-queue/<alias>` | Sử dụng trong **`reply-to`** để tạo hàng đợi trả lời tạm | Adapter quản lý theo session; không SEND/SUBSCRIBE trực tiếp bằng alias đó | Request/reply trong một session |

**Điểm quyết định:** `/exchange/...` khi SUBSCRIBE thường **tạo queue mới**; nó **không đọc từ một queue nghiệp vụ đã tồn tại**. Khi muốn STOMP worker đọc queue do Spring AMQP tạo (có DLX/retry/quorum), hãy dùng **`/amq/queue/<name>`**.

### 5.3. STOMP topic có thể không bền qua disconnect

`/topic/<name>` mặc định tạo subscription queue **non-durable, auto-delete**. Nếu lúc publish không có active subscriber, message có thể bị bỏ vì không có queue nhận.

RabbitMQ STOMP cũng hỗ trợ **durable topic subscription** bằng header:

```text
SUBSCRIBE
id:orders-dashboard
destination:/topic/orders.created
durable:true
auto-delete:false
ack:client-individual

<NUL>
```

Subscription bền có yêu cầu riêng về **ID, destination và các thuộc tính khi subscribe lại/unsubscribe**. Một durable topic subscription không tự biến toàn bộ thông điệp thành transaction exactly-once; vẫn cần publisher/consumer reliability và vòng đời subscription rõ ràng.

### 5.4. STOMP ACK/NACK và back-pressure

`SUBSCRIBE` có các chế độ:

| Header | Ý nghĩa | Khi dùng |
| --- | --- | --- |
| `ack:auto` | Broker coi delivery được acknowledge tự động | Notification không cần quản lý xử lý thất bại |
| `ack:client` | Client ack theo **cumulative** (có thể xác nhận nhiều delivery) | Batch processing chủ động |
| `ack:client-individual` | Ack **từng message** | Nghiệp vụ yêu cầu kiểm soát chính xác từng message |

Ví dụ client subscribe queue nghiệp vụ đã có:

```text
SUBSCRIBE
id:reading-worker
destination:/amq/queue/iot.readings.worker
ack:client-individual
prefetch-count:10

<NUL>
```

Khi RabbitMQ gửi `MESSAGE`, client STOMP 1.2 dùng **giá trị `ack` header của MESSAGE** làm `id` cho `ACK`:

```text
ACK
id:<ack-token-from-MESSAGE>

<NUL>
```

Nếu xử lý thất bại, STOMP hỗ trợ `NACK` với header tùy chọn `requeue`; mặc định `true`, nghĩa là message có thể được đưa lại vào queue. Nếu muốn DLX/retry, cần kết hợp **policy queue, dead-letter exchange và idempotency** ở tầng ứng dụng.

Trong RabbitMQ STOMP plugin, **prefetch mặc định không giới hạn**; với worker chạy nghiệp vụ, đặt `prefetch-count` để tránh giữ quá nhiều unacked messages hoặc tạo bão redelivery.

### 5.5. SEND, receipt và persistence không phải business acknowledgement

STOMP client có thể SEND tới `/exchange/orders.events/orders.created`:

```text
SEND
destination:/exchange/orders.events/orders.created
content-type:application/json
persistent:true
receipt:send-1001

{"eventId":"evt-1001","orderId":"order-1001"}
<NUL>
```

Một số lưu ý:

- `persistent:true` đánh dấu message persistent; **không** tự biến non-durable queue thành durable.
- Với `SEND` persistent có yêu cầu `receipt`, RabbitMQ chờ publisher confirm trước khi trả receipt. Receipt xác nhận **thao tác được broker xử lý theo semantics hỗ trợ**, không khẳng định consumer đã commit nghiệp vụ.
- Nếu socket mất trước receipt, kết quả có thể chưa rõ; client cần retry có idempotency.
- Header `destination` là quy ước của **RabbitMQ STOMP adapter**, không phải đường dẫn REST hoặc endpoint URL.

## 6. WebSocket plugins: khi browser cần MQTT/STOMP

Trình duyệt web thông thường **không được phép mở raw TCP socket** tới 1883 hoặc 61613. Khi dùng client JavaScript trực tiếp, RabbitMQ có:

- `rabbitmq_web_mqtt`: MQTT được đóng gói qua WebSocket; endpoint mặc định `ws://<host>:15675/ws`.
- `rabbitmq_web_stomp`: STOMP được đóng gói qua WebSocket; endpoint mặc định `ws://<host>:15674/ws`.

```text
Browser JavaScript
    | MQTT.js / Paho hoặc STOMP JS
    v
wss://gateway.example.internal/mqtt/ws
    | HTTPS reverse proxy / TLS termination
    v
RabbitMQ Web MQTT 15675/ws
    |
rabbitmq_mqtt -> topic exchange -> queue -> Spring service
```

Với `wss://`, cần xác minh certificate/hostname ở browser, cấu hình TLS listener trực tiếp hoặc HTTPS reverse proxy được kiểm soát, và cân nhắc **mọi hop** từ proxy tới RabbitMQ. **Bật `rabbitmq_web_mqtt` chưa có nghĩa listener `wss://` tự được bật**.

Nếu browser có thể kết nối trực tiếp broker, cần cấp quyền **rất hẹp** cho tài khoản/credential của từng session. Tránh nhúng RabbitMQ user có quyền rộng hoặc mật khẩu dài hạn trong bundle JavaScript công khai; cân nhắc backend gateway, token ngắn hạn, topic permissions, network controls và chính sách CORS/Origin của reverse proxy.

Không nhầm `rabbitmq_web_stomp` với giao thức STOMP có hỗ trợ native WebSocket tự phát: Web STOMP plugin là lớp bridge cần được bật riêng, không dùng chung cổng STOMP TCP `61613`.

## 7. Thực hành: MQTT device → AMQP consumer Java/Spring

Mục tiêu: device MQTT gửi `devices/rack7/temperature` QoS 1; một Java/Spring consumer nhận dữ liệu từ queue RabbitMQ `iot.telemetry.q`.

### 7.1. Topology dự kiến

```text
Device MQTT PUBLISH "devices/rack7/temperature" (QoS 1)
                         |
                 rabbitmq_mqtt
                         |
            exchange amq.topic (vhost iot)
                         |
 routing key "devices.rack7.temperature"
                         |
                 binding cùng tên
                         |
             queue iot.telemetry.q
                         |
              Spring AMQP consumer
              manual ack + idempotency
```

Cần đảm bảo **cùng vhost** và quyền publish/subscribe/declare phù hợp. MQTT `mqtt.vhost = iot` là cấu hình mặc định; Java phải kết nối `virtual-host: iot`. Nếu ứng dụng Java kết nối nhầm vhost `/`, sẽ không thấy exchange/binding/queue trong vhost `iot`.

### 7.2. Khai báo topology Java/Spring AMQP

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class IoTTopology {
    // "amq.topic" là exchange đã được RabbitMQ tạo sẵn.
    @Bean
    Queue telemetryQueue() {
        return QueueBuilder.durable("iot.telemetry.q").build();
    }

    @Bean
    Binding telemetryBinding(Queue telemetryQueue) {
        // Chỉ tạo Binding; không khai báo lại exchange hệ thống amq.topic.
        return new Binding(
            telemetryQueue.getName(), Binding.DestinationType.QUEUE,
            "amq.topic", "devices.rack7.temperature", null);
    }
}
```

**Điểm kỹ thuật:** `amq.topic` là exchange hệ thống có sẵn. Ví dụ Spring khai báo **queue và binding** bằng tên exchange sẵn có; không tạo bean exchange để khai báo lại exchange hệ thống. Một cách tương đương khi dùng Java Client là:

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

ConnectionFactory cf = new ConnectionFactory();
cf.setHost("rmq.internal");
cf.setVirtualHost("iot");
cf.setUsername("iot_worker");
cf.setPassword(System.getenv("RABBITMQ_PASSWORD"));

try (Connection connection = cf.newConnection();
     Channel channel = connection.createChannel()) {
    channel.queueDeclare("iot.telemetry.q", true, false, false, null);
    channel.queueBind(
        "iot.telemetry.q",
        "amq.topic",
        "devices.rack7.temperature"
    );
}
```

Hai ví dụ minh họa **cùng một topology**, chọn **một** phương thức khai báo khi triển khai để tránh conflict với queue arguments/policies. Trong production cấu hình TLS và verify hostname; đừng dùng plaintext như một cấu hình mặc định.

### 7.3. MQTT publish từ thiết bị giả lập

Nếu máy thử nghiệm cài `mosquitto-clients`, sử dụng terminal lab có quyền vào RabbitMQ. Mẫu lệnh:

```bash
# Chỉ môi trường lab trên localhost, thay <password> bằng secret lab.
mosquitto_pub -h 127.0.0.1 -p 1883 \
  -u iot_device -P '<lab-password>' \
  -t 'devices/rack7/temperature' -q 1 \
  -m '{"eventId":"temp-1001","celsius":27.5}'
```

Khi dùng TLS, chuyển sang port `8883`, cấu hình CA/hostname verification của MQTT client và không để secret trong command line/history/process list. `mosquitto_pub` chỉ là công cụ test, không phải chương trình thiết bị production.

### 7.4. Java/Spring consumer quan sát

Ứng dụng Spring AMQP có listener nhận JSON:

```java
@RabbitListener(queues = "iot.telemetry.q")
public void onTelemetry(Message message, Channel channel)
        throws java.io.IOException {

    // Hàm này phải parse JSON body, lấy eventId từ payload và commit
    // nghiệp vụ + dấu idempotency trong cùng transaction.
    // Không giả định MQTT payload luôn có AMQP property messageId.
    telemetryService.processOnceFromJsonPayload(message.getBody());

    channel.basicAck(
        message.getMessageProperties().getDeliveryTag(), false);
}
```

Đây là **đoạn minh họa handler**, giả định `Message`, `Channel`, `@RabbitListener`, `telemetryService` đã được cấu hình; phương thức `processOnceFromJsonPayload` là hàm nghiệp vụ giả định, phải parse `eventId` từ JSON, kiểm tra schema và thực hiện transaction/idempotency. Với payload MQTT ở ví dụ, `eventId` nằm trong **JSON body**; không dựa vào `messageId` trong AMQP properties. Ack chỉ sau khi commit nghiệp vụ thành công.

**Bài học liên thông:** MQTT QoS 1 chỉ xác nhận MQTT client đã publish theo MQTT handshake; **Spring consumer có thể vẫn thất bại sau đó**, nên cần retry/DLQ hoặc idempotency ở tầng xử lý.

## 8. Thực hành: STOMP ↔ AMQP queue đã tồn tại

### 8.1. Dùng `/amq/queue` để đọc queue Spring quản lý

Giả sử Java/Spring AMQP đã tạo queue durable `orders.status.q` trong vhost `orders-prod`. STOMP subscriber muốn nhận message từ chính queue ấy:

```text
CONNECT
accept-version:1.2
host:orders-prod
login:stomp_worker
passcode:<lab-password>

<NUL>

SUBSCRIBE
id:status-worker-1
destination:/amq/queue/orders.status.q
ack:client-individual
prefetch-count:20

<NUL>
```

Đây là **hai STOMP frames riêng**, gửi tuần tự và chờ `CONNECTED` trước khi `SUBSCRIBE`. `/amq/queue` không khai báo queue mới. Nếu queue chưa tồn tại, SUBSCRIBE thất bại; cần khai báo topology trước từ Java/Spring hoặc công cụ quản trị.

### 8.2. AMQP publisher gửi tới cùng queue

Nếu muốn gửi trực tiếp đến queue `orders.status.q`, Java có thể publish tới default exchange (`""`) với routing key là tên queue:

```java
channel.confirmSelect();

channel.basicPublish(
    "",                        // RabbitMQ default exchange
    "orders.status.q",         // routing key = tên queue
    com.rabbitmq.client.MessageProperties.PERSISTENT_TEXT_PLAIN,
    "{\"eventId\":\"evt-1002\",\"status\":\"READY\"}".getBytes(
        java.nio.charset.StandardCharsets.UTF_8)
);

channel.waitForConfirmsOrDie(10_000);
```

Khi STOMP consumer nhận `MESSAGE`, ứng dụng xử lý nghiệp vụ rồi gửi `ACK` tương ứng. **Không coi việc nhận publisher confirm là consumer đã xử lý xong**.

### 8.3. Nếu gửi tới `/topic` hoặc `/exchange`

STOMP `SEND`:

```text
SEND
destination:/topic/devices.rack7.temperature
persistent:true

{"eventId":"temp-1002","celsius":28.1}
<NUL>
```

Message đi qua `amq.topic` và routing key `devices.rack7.temperature`. Một MQTT subscriber đăng ký `devices/rack7/temperature` có thể nhận message này vì plugin thực hiện ánh xạ `/` ↔ `.`.

Nhưng nếu STOMP client `SUBSCRIBE` `/topic/devices.rack7.temperature`, adapter thường tạo queue tạm; **không tự động đọc từ queue durable `iot.telemetry.q`** của Java. Đây là lý do việc lựa chọn destination quyết định semantics routing/retention.

## 9. Bảo mật: plugin mở thêm bề mặt truy cập

### 9.1. Xác thực và phân quyền theo vhost

Một MQTT/STOMP connection vẫn được kiểm tra RabbitMQ **user và permissions** như những client khác. Tài khoản có thể được cấp quyền `configure`, `write`, `read` trên exchange/queue theo regex.

- **MQTT** không có khái niệm vhost trong chuẩn; RabbitMQ dùng `mqtt.vhost` mặc định và các cơ chế mapping (ví dụ port-to-vhost, chứng chỉ) khi cần multi-tenancy.
- **STOMP** dùng header `host` trong `CONNECT` để chọn vhost, hoặc `stomp.default_vhost` nếu không có header.
- Các vhost là namespace tách biệt. MQTT topic `devices/rack7/temperature` ở vhost `iot` không tự đưa message sang queue cùng tên ở `orders-prod`.
- **Topic permissions không thay thế queue permissions.** MQTT plugin còn tạo queue phục vụ từng client subscription; cần quyền với các queue đó và giới hạn topic phù hợp.

Ví dụ đưa yêu cầu phân quyền vào thiết kế thay vì cấp `.*` mọi nơi:

```text
iot_device_17:
    publish (write) tới topic "devices/rack7/temperature"
    subscribe (read) chỉ những topic được phép
    quyền truy cập queue MQTT session đúng client_id/username

iot_worker:
    consume từ queue "iot.telemetry.q"
    không cần quản trị vhost hoặc tất cả exchanges

stomp_worker:
    read từ queue "orders.status.q"
    không tự ý tạo/xóa queue quan trọng
```

Một số trường hợp cần `configure` khi plugin phải tự tạo subscription queue. Cần kiểm tra quyền tương ứng với **tài nguyên thực sự được tạo** và phiên bản RabbitMQ đang dùng. Tránh dùng tài khoản `guest` từ xa; RabbitMQ thường giới hạn guest tới localhost.

### 9.2. TLS, token và browser

- MQTT TLS trên **8883** và STOMP TLS trên **61614** giúp mã hóa đường truyền nếu listener/certificate và client verification được cấu hình đúng.
- Client phải xác minh **CA chain và hostname/SAN**; chỉ đổi port sang TLS không đủ chống giả mạo broker.
- MQTT 5.0 trong RabbitMQ **không hỗ trợ gói AUTH cho re-authentication**; nếu token OAuth2 hết hạn, kết nối MQTT có thể bị ngắt. Thiết kế refresh token/reconnect chủ động.
- Với browser client kết nối trực tiếp `wss://`, không embed credential lâu dài hoặc user có quyền rộng trong front-end bundle; cân nhắc backend gateway.
- Plugin mới mở port/listener mới; kiểm tra firewall, network policy, reverse proxy, max connections và log truy cập.

## 10. Vận hành: giới hạn, giám sát và xử lý lỗi

### 10.1. Phạm vi tác động của plugin

Khi MQTT/STOMP plugin chạy trên RabbitMQ, lưu lượng message, queue, connection và disk đều dùng tài nguyên của broker chung với AMQP application. Nếu hàng nghìn IoT clients kết nối và tạo nhiều subscription queues, hệ thống xử lý đơn hàng Spring AMQP trong cùng cluster có thể bị ảnh hưởng bởi CPU/RAM/đĩa và alarms.

**Vhost tách metadata/quyền, không tự chia CPU/RAM.** Cần thiết kế capacity và giới hạn theo cả node, vhost, user, queue và plugin.

Một số công cụ quan sát:

```bash
rabbitmq-plugins list -e
rabbitmq-diagnostics listeners
rabbitmq-diagnostics status
rabbitmq-diagnostics alarms

# Trong vhost iot
rabbitmqctl -p iot list_exchanges name type
rabbitmqctl -p iot list_queues name type durable consumers messages_ready
rabbitmqctl -p iot list_bindings
rabbitmqctl -p iot list_permissions
```

Management UI, HTTP API và Prometheus metrics có thể hỗ trợ phân loại connection theo giao thức, quan sát message rates, queue count, disconnected clients, publish/deliver rates và resource alarms. Với MQTT QoS 0, giám sát số message bị drop khi mailbox đạt ngưỡng là đặc biệt quan trọng.

### 10.2. Bảng lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách chẩn đoán |
| --- | --- | --- |
| Không kết nối được port 1883/61613 | Plugin chưa enable, listener chưa mở, firewall hoặc LB sai port | `rabbitmq-plugins list -e`, `rabbitmq-diagnostics listeners`, kiểm tra TCP |
| Kết nối được MQTT nhưng AMQP consumer không nhận | Sai vhost, exchange, binding hoặc topic chuyển `/` ↔ `.` | Xem `mqtt.vhost`, `mqtt.exchange`, queue binding trong cùng vhost |
| MQTT QoS 2 không hoạt động | Plugin chỉ hỗ trợ QoS 0/1 | Hạ yêu cầu ứng dụng xuống QoS 1 hoặc chọn broker khác nếu cần QoS 2 |
| MQTT retained chỉ nhận khi kết nối node A | Retained store **node-local** | Kiểm tra node nhận PUBLISH và node xử lý SUBSCRIBE |
| MQTT wildcard subscribe không có retained replay | Giới hạn retained với wildcard filters | Đăng ký topic cụ thể hoặc thiết kế snapshot/state store riêng |
| MQTT shared subscriptions không hoạt động | Không được hỗ trợ | Cân nhắc AMQP consumer group/queue phù hợp hoặc giải pháp MQTT khác |
| MQTT QoS 0 bị drop khi subscriber chậm | QoS 0 virtual queue, mailbox overload | Kiểm tra `mqtt.mailbox_soft_limit`, tốc độ client, chọn QoS 1 cho dữ liệu cần giữ |
| STOMP `SUBSCRIBE /amq/queue/x` lỗi | Queue `x` chưa có hoặc không đủ quyền | Khai báo queue trước, kiểm tra permissions |
| STOMP `SUBSCRIBE /topic/x` mất message khi client offline | Subscription mặc định tạm, auto-delete | Dùng durable subscription khi phù hợp hoặc queue AMQP bền |
| STOMP `ACK` báo lỗi hoặc message bị giao lại | Dùng sai token `ack`, sai mode, connection mất hoặc nack/requeue | Kiểm tra `ack:client-individual`, delivery và idempotency |
| Web browser không kết nối `ws://.../ws` | Chưa enable Web plugin, proxy sai path/port hoặc trang HTTPS chặn mixed content | Kiểm tra listener WebSocket, WSS và reverse proxy |
| TLS handshake thất bại | Chứng chỉ/hostname không hợp lệ hoặc cấu hình mTLS thiếu | Kiểm tra CA, SAN, TLS versions và certificate client |
| Plugin chạy tốt nhưng broker chậm | Kết nối/queues tăng, resource alarm hoặc prefetch/backlog lớn | Kiểm tra metrics, quota, node RAM/disk và routing |

### 10.3. Quy trình kiểm tra đa giao thức

```mermaid
flowchart TD
    A["Client MQTT/STOMP không gửi hoặc nhận được"] --> B{"Listener plugin đúng protocol/port?"}
    B -- "Không" --> B1["Enable plugin, kiểm tra listeners/firewall"]
    B -- "Có" --> C{"TLS + authentication + vhost đúng?"}
    C -- "Không" --> C1["Xác minh CA, user, permissions, host/vhost"]
    C -- "Có" --> D{"Exchange và binding phù hợp?"}
    D -- "Không" --> D1["Đối chiếu MQTT / thành AMQP ., STOMP destination"]
    D -- "Có" --> E{"Queue/subscription tồn tại và consumer hoạt động?"}
    E -- "Không" --> E1["Kiểm tra queue semantics, session expiry, STOMP durable"]
    E -- "Có" --> F["Kiểm tra QoS, ACK, retained, retry, resource alarms"]
```

Đừng chỉnh một tham số ngẫu nhiên khi chưa xác định lỗi thuộc lớp nào. Ví dụ, port mở nhưng Java consumer không nhận được vì binding dùng `devices/rack7/temperature` thay vì `devices.rack7.temperature` thì tăng retry không giải quyết được routing.

## 11. Kịch bản kiểm thử liên thông có thể lặp lại

Trong môi trường staging có RabbitMQ, `rabbitmq_mqtt` và `rabbitmq_stomp` đã enable, vhost, users và quyền phù hợp:

| Test | Bước thực hiện | Kết quả mong đợi |
| --- | --- | --- |
| **MQTT → AMQP** | MQTT PUBLISH `devices/rack7/temperature` QoS 1; Java queue bind `devices.rack7.temperature` | Java nhận payload trong queue vhost `iot` |
| **AMQP → MQTT** | Java publish `amq.topic` với routing key `devices.rack7.temperature`; MQTT SUBSCRIBE `devices/rack7/temperature` | MQTT client nhận payload theo QoS subscription |
| **STOMP → AMQP** | STOMP SEND tới `/topic/devices.rack7.temperature`; AMQP queue bind đúng routing key | AMQP consumer nhận message |
| **AMQP → STOMP** | AMQP publish vào queue `orders.status.q`; STOMP SUBSCRIBE `/amq/queue/orders.status.q` | STOMP nhận `MESSAGE`, xử lý rồi `ACK` đúng token |
| **MQTT QoS 2 âm tính** | Thử PUBLISH QoS 2 với MQTT 5.0 | Plugin từ chối QoS 2 theo reason code 155; không giả định exactly once |
| **Retained đa node** | Retained publish ở A, subscribe từ B | Không giả định B thấy retained của A do store node-local |
| **STOMP transient topic** | Subscriber disconnect trước publish vào `/topic/x` | Message có thể bị mất khi không có subscription queue |
| **Connection recovery** | Tạm ngắt client sau PUBLISH/ACK chưa rõ kết quả | Retry idempotent, không tăng số business side effects trùng |

Khi so sánh hai giao thức, giữ **cùng vhost, cùng payload JSON, cùng event ID** để tách lỗi routing khỏi lỗi schema. Kiểm tra kết quả bằng message ID/business record và logs, không chỉ nhìn client hiển thị “connected”.

## 12. Câu hỏi tự kiểm tra

1. **Plugin MQTT giúp RabbitMQ hỗ trợ MQTT 5.0 có đồng nghĩa QoS 2 được hỗ trợ không?** Không. RabbitMQ MQTT plugin hỗ trợ QoS 0/1; QoS 2 không được hỗ trợ.
2. **MQTT PUBLISH tới `sensors/r1/humidity` thì AMQP queue binding cần key nào?** `sensors.r1.humidity` với exchange MQTT mặc định `amq.topic`.
3. **Client MQTT mặc định dùng vhost nào nếu cấu hình `mqtt.vhost = iot`?** `iot`, trừ khi có cơ chế mapping/override được cấu hình cụ thể.
4. **STOMP client phải dùng destination nào để đọc queue `orders.jobs` đã tạo trước bởi Spring?** `/amq/queue/orders.jobs`.
5. **`/topic/news` trên STOMP có đảm bảo lưu message khi subscriber offline?** Không mặc định; subscription thông thường là transient. Cần durable subscription hoặc dùng queue phù hợp.
6. **Browser có thể dùng raw TCP port 1883 để nói MQTT với RabbitMQ không?** Browser thông thường dùng WebSocket API; cần `rabbitmq_web_mqtt` và endpoint WS/WSS hoặc backend gateway.
7. **Có nên kỳ vọng retained PUBLISH trên node A được subscriber node B nhận lại?** Không; retained store mặc định node-local trong RabbitMQ.
8. **STOMP `ack:auto` có giống manual `basicAck` của AMQP không?** Không; `ack:auto` không chờ ứng dụng xác nhận đã hoàn tất business processing.
9. **Nếu cần shared subscriptions theo chuẩn MQTT hoặc MQTT QoS 2 bắt buộc, có nên mặc định dùng RabbitMQ MQTT plugin không?** Không; cần đánh giá broker/gateway khác hỗ trợ đầy đủ contract.
10. **Cùng một RabbitMQ cluster, mở MQTT/STOMP plugin có tự chuyển message giữa các RabbitMQ cluster khác nhau không?** Không. Cần Federation, Shovel hoặc integration bridge độc lập.

## Tài liệu tham khảo

- [RabbitMQ — MQTT Plugin](https://www.rabbitmq.com/docs/mqtt): các phiên bản, QoS, mapping topic, sessions, retained messages, permissions, TLS và giới hạn.
- [RabbitMQ — STOMP Plugin](https://www.rabbitmq.com/docs/stomp): STOMP destinations, ACK/NACK, durable subscriptions, policies, TLS và mapping AMQP.
- [RabbitMQ — Protocols](https://www.rabbitmq.com/docs/protocols): vị trí của AMQP, MQTT, STOMP, WebSocket và HTTP API.
- [RabbitMQ — Networking](https://www.rabbitmq.com/docs/networking): cổng TCP/TLS và phạm vi listener.
- [RabbitMQ — Web MQTT Plugin](https://www.rabbitmq.com/docs/web-mqtt): MQTT over WebSocket, endpoint `/ws`, WSS.
- [RabbitMQ — Web STOMP Plugin](https://www.rabbitmq.com/docs/web-stomp): STOMP over WebSocket, endpoint `/ws`, WSS.
- [RabbitMQ — Limits and Timeouts](https://www.rabbitmq.com/docs/limits): giới hạn MQTT QoS, STOMP, connections và resource.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): ranh giới bảo đảm giữa publisher, broker và consumer.
- [RabbitMQ — Policies](https://www.rabbitmq.com/docs/policies): TTL, dead-letter, queue length và cơ chế áp dụng policy.

**Ghi nhớ:** MQTT/STOMP plugin làm RabbitMQ **mở thêm cách kết nối client**, còn **exchange, queue, binding, vhost và giới hạn của RabbitMQ** vẫn quyết định message đi đâu và được giữ như thế nào. Hãy chọn theo semantics thực cần: MQTT phù hợp thiết bị và topic QoS 0/1; STOMP phù hợp client text-based đơn giản; AMQP 0-9-1 phù hợp backend cần kiểm soát queue, confirm, ack và retry. Khi đi qua ranh giới giao thức, phải kiểm thử thực tế routing, độ bền và xử lý trùng lặp.
