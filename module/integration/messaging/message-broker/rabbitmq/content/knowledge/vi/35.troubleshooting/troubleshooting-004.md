# NOT_FOUND, exchange sai tên và channel bị đóng trong RabbitMQ

## Mục tiêu bài học

Một publisher Java hoặc Spring AMQP gọi `basicPublish("orders.eventz", "orders.created", ...)` và không thấy exception ngay. Chỉ một lát sau, ứng dụng ghi log `404 NOT_FOUND - no exchange 'orders.eventz' in vhost 'orders-prod'`, rồi những lần publish tiếp theo trên cùng channel thất bại với thông báo channel đã đóng. Tình huống này dễ bị chẩn đoán nhầm thành lỗi mạng, mất queue, lỗi consumer hoặc một vấn đề do RabbitMQ không thể tự reconnect.

Thực tế, trong **AMQP 0-9-1**, RabbitMQ yêu cầu publisher gửi message tới **một exchange có thật trong vhost của connection**. Publish tới exchange không tồn tại là lỗi giao thức: broker trả `channel.close` với reply code **`404 NOT_FOUND`**, và **channel đó không thể dùng tiếp**. Kết nối TCP/AMQP cha có thể vẫn sống và có thể mở channel mới sau khi sửa đúng nguyên nhân. Vì server thông báo lỗi bất đồng bộ, lệnh publish ban đầu đôi khi đã trả về mà ứng dụng vẫn chưa nhận được thông báo đóng channel.

Bài thuộc chương **Chẩn đoán sự cố** của module RabbitMQ. Phạm vi là hệ thống nhắn tin bất đồng bộ dùng exchange, queue, binding, routing key, Java Client/Spring AMQP, publisher confirms, consumer acknowledgements, retry/DLX, quorum queues và cluster.

Sau bài này, bạn có thể:

1. Đọc đúng `404 NOT_FOUND` trong log AMQP, hiểu vì sao chỉ **channel** bị đóng và khi nào nó ảnh hưởng tới **connection**.
2. Phân biệt **exchange không tồn tại** với **exchange tồn tại nhưng routing key không khớp binding**, lỗi thiếu queue, thiếu quyền và declare sai thuộc tính.
3. Kiểm tra đúng **vhost, exchange name, type, bindings, permissions và lifecycle triển khai** trước khi sửa ứng dụng.
4. Bắt nguyên nhân đóng channel trong RabbitMQ Java Client và theo dõi confirm/return ở Spring AMQP.
5. Sửa lỗi mà không tự tạo exchange sai tên, không retry vô hạn, không xóa queue hoặc đánh mất pending events.
6. Xây dựng quy trình giám sát và bài kiểm thử staging có thể tái lập.

> **Phạm vi phiên bản:** Nội dung dựa trên RabbitMQ 4.x, RabbitMQ Java Client 5.x và Spring AMQP hiện hành. Các method/signature trong ví dụ cần đối chiếu dependency version thực tế. Các lệnh và đoạn mã gây lỗi chỉ dùng trên **staging/lab**, không phát message thử vào production khi chưa có kế hoạch và quyền phù hợp.

## 1. Nhận diện triệu chứng: publish bị 404 rồi channel đóng

### 1.1. Một chuỗi sự kiện điển hình

```text
Java Publisher                         RabbitMQ node
      |                                     |
      | AMQP connection mở, vhost orders-prod|
      |---- channel.open ------------------>|
      |<--- channel.open-ok ----------------|
      |                                     |
      |---- basic.publish ----------------->|
      |     exchange=orders.eventz          |
      |     routing_key=orders.created      |
      |                                     |
      |                           Tìm exchange trong vhost
      |                           -> KHÔNG TỒN TẠI
      |                                     |
      |<--- channel.close ------------------|
      |     404 NOT_FOUND                   |
      |     no exchange orders.eventz       |
      |---- channel.close-ok -------------->|
      |                                     |
      | channel CLOSED; connection có thể vẫn OPEN
      |                                     |
      | new Channel trên connection hợp lệ vẫn có thể mở
```

Ví dụ log **minh họa**, không phải output cố định từ một phiên bản RabbitMQ:

```text
Channel shutdown: reply-code=404
reply-text=NOT_FOUND - no exchange 'orders.eventz' in vhost 'orders-prod'
class-id=60, method-id=40
Channel is already closed due to channel-level exception
```

Với `class-id=60` và `method-id=40` trong AMQP 0-9-1, method gây lỗi là `basic.publish`. Broker có thể biểu diễn tên class/method hoặc thông báo bằng cách khác tùy client/logging. **Đọc reply code, reply text, exchange và vhost**, đừng chỉ tìm cụm "connection lost".

### 1.2. Vì sao lần publish đầu tiên chưa chắc ném exception ngay?

`basic.publish` là thao tác gửi bất đồng bộ: client gửi frames, không chờ một response `basic.publish-ok`. Broker xử lý sau đó và nếu exchange không tồn tại thì gửi `channel.close`.

Do đó:

- `channel.basicPublish(...)` có thể trả về bình thường trước khi client nhận `404`.
- `addShutdownListener` hoặc logging của Java Client có thể ghi lỗi **sau** lời gọi publish.
- Lần gửi tiếp theo, `waitForConfirmsOrDie` hoặc một RPC method trên channel đã đóng có thể ném exception.
- Không được kết luận "message đã vào queue" chỉ vì hàm `basicPublish` không ném lỗi.
- Nếu có nhiều message in-flight trên cùng channel, cần đối chiếu publisher confirms để xác định message nào chưa có kết quả.

**Lỗi không phải thông báo business consumer xử lý thất bại.** Exchange lookup diễn ra ở bước publish, trước khi consumer có cơ hội nhận message.

### 1.3. "Channel closed" khác "connection closed"

| Thứ bị đóng | Phạm vi | Khả năng phục hồi |
| --- | --- | --- |
| **AMQP Channel** | Một logical channel thuộc connection | Không dùng lại object channel đã đóng; sửa nguyên nhân và mở channel mới/để framework quản lý |
| **AMQP Connection** | TCP/TLS connection cùng mọi channels trên nó | Cần reconnect hoặc để client/framework recovery sau lỗi kết nối |
| **Consumer subscription** | Đăng ký nhận message trên một channel | Khi channel chết, consumer đăng ký trên channel đó ngừng; message chưa ACK có thể được requeue |
| **Queue/exchange** | Broker topology, thuộc vhost | Không được tạo hoặc xóa tùy tiện chỉ để xóa lỗi channel |

Một connection có thể có 20 channels; một channel bị broker đóng vì `404` không nhất thiết làm 19 channels khác chết. Nhưng nếu ứng dụng dùng **một channel duy nhất** cho cả publisher và consumer, lỗi publish có thể làm mất luôn consumer subscription trên channel đó.

## 2. Exchange, queue, binding, routing key: xác định chính xác lỗi ở đâu

### 2.1. Luồng AMQP cơ bản

```mermaid
flowchart LR
    P["Java / Spring publisher"] -->|"basic.publish(exchange, routingKey)"| E["Exchange orders.events"]
    E -->|"binding key orders.created"| Q["Queue orders.created.q"]
    Q --> C["Consumer: process + basic.ack"]
    E -.->|"không match binding, mandatory=true"| R["basic.return NO_ROUTE"]
    P -.->|"exchange không tồn tại"| F["channel.close 404 NOT_FOUND"]
```

Ba tham số thường bị nhầm:

| Tham số | Ví dụ | Vai trò |
| --- | --- | --- |
| **Exchange name** | `orders.events` | Tên resource nhận publication; phải tồn tại trong vhost |
| **Routing key** | `orders.created` | Chuỗi exchange dùng để quyết định routing theo type/bindings |
| **Queue name** | `orders.created.q` | Destination thực sự lưu message nếu routing thành công |

Ví dụ đúng khi exchange `orders.events` đã tồn tại, queue đã bind:

```java
channel.basicPublish(
    "orders.events",     // EXCHANGE tồn tại
    "orders.created",    // ROUTING KEY match binding
    null,
    payload);
```

Ví dụ thường sai:

```java
// Sai nếu "orders.created.q" chỉ là QUEUE NAME,
// không có exchange nào có đúng tên đó:
channel.basicPublish("orders.created.q", "orders.created", null, payload);
```

Đổi tên queue sang vị trí exchange làm RabbitMQ tìm một exchange `orders.created.q`, không tìm queue theo tên đó. Nếu exchange ấy không tồn tại, lỗi có thể là `404 NOT_FOUND`.

### 2.2. Default exchange là trường hợp đặc biệt

Default exchange luôn tồn tại và có tên **chuỗi rỗng `""`** trong AMQP 0-9-1. Khi queue được tạo, RabbitMQ tự gắn một implicit binding vào default exchange bằng routing key bằng **tên queue**.

```java
// Gửi trực tiếp tới queue đã tồn tại qua DEFAULT EXCHANGE:
channel.basicPublish(
    "",                 // tên exchange mặc định
    "orders.created.q", // routing key = tên QUEUE
    null,
    payload);
```

Điều này **không** có nghĩa `queueDeclare` tự tạo exchange có cùng tên queue. Cũng không phải đổi exchange thành `"amq.default"`: tên mặc định dùng trong `basic.publish` là **`""`**, không phải chuỗi `"amq.default"`.

Nếu queue `orders.created.q` chưa tồn tại, publish qua default exchange **không gây "no exchange" 404** vì default exchange vẫn tồn tại; message có thể trở thành **unroutable** và cần `mandatory/basic.return` để phát hiện.

### 2.3. Exchange có tính phân biệt hoa/thường và thuộc vhost

- `orders.events` và `Orders.Events` là **hai tên khác nhau**.
- `orders.events` trong vhost `/` và trong `orders-prod` là **hai resources khác nhau**.
- Khoảng trắng cuối chuỗi, lỗi copy config, prefix/suffix `.v1`/`.v2` có thể tạo tên không khớp.
- Exchange type `direct`, `topic`, `fanout`, `headers` chi phối routing; **sai routing key** thường không dẫn đến "no exchange".
- Các exchange hệ thống như `amq.direct`, `amq.topic` được broker tạo sẵn khi vhost được tạo; custom exchange phải do ứng dụng/IaC owner khai báo.

Một exchange có cùng tên tồn tại ở **node khác cùng cluster/vhost** không phải cách giải thích thường gặp: exchange definitions thuộc namespace vhost của cluster. Nếu một node không thấy resource còn node khác thấy, phải kiểm tra cluster membership, partition, stale endpoints hoặc thực sự đang kết nối tới **hai cluster khác nhau**.

## 3. Phân biệt các loại lỗi trước khi sửa

| Tình huống | Phản ứng thường gặp | Channel có bị đóng? | Hướng xử lý |
| --- | --- | --- | --- |
| Publish tới **exchange không tồn tại** | **`404 NOT_FOUND`**, `channel.close` | **Có** | Sửa exchange/vhost hoặc khai báo đúng resource qua owner |
| `exchangeDeclarePassive` cho exchange vắng mặt | **`404 NOT_FOUND`** | **Có** | Kiểm tra bằng CLI/API hoặc probe channel dùng một lần |
| Consume từ queue không tồn tại | **`404 NOT_FOUND`** | **Có** | Sửa queue name, vhost, startup order |
| Bind vào exchange/queue không tồn tại | **`404 NOT_FOUND`** | **Có** | Kiểm tra cả source/destination trong binding |
| Exchange tồn tại, không có matching queue, `mandatory=false` | Message có thể bị drop hoặc alternate-exchange xử lý | **Không do lỗi này** | Bật returns, kiểm tra binding/routing |
| Exchange tồn tại, không route, `mandatory=true` | `basic.return`, thường **`312 NO_ROUTE`** | **Không do lỗi này** | Return callback, routing matrix, binding |
| Thiếu quyền `write`/`configure`/`read` | **`403 ACCESS_REFUSED`** | Thường **có** với lỗi protocol liên quan | Sửa permission bằng đúng owner, không tạo resource tùy tiện |
| Redeclare queue/exchange với thuộc tính không tương đương | **`406 PRECONDITION_FAILED`** | **Có** | So sánh type/durable/arguments, versioned topology |
| Dùng exclusive queue của connection khác | **`405 RESOURCE_LOCKED`** | **Có** | Xem queue ownership và lifecycle |
| Node memory/disk alarm | Publishing connections bị back-pressure/blocked | **Không phải 404** | Xem `rabbitmq-diagnostics alarms` và resource metrics |
| TCP/TLS/DNS bị lỗi | Connection timeout, reset, handshake error | Có thể mất **connection** | Kiểm tra network/TLS/heartbeat, không gán nhầm 404 |
| Consumer handler ném exception | NACK/requeue/DLQ tùy framework | Không mặc nhiên 404 | Xử lý consumer retry/poison message |

**Quy tắc chẩn đoán nhanh:** Có `404` + `no exchange '...'` → truy tìm đúng **exchange**. Có `312 NO_ROUTE` → exchange thường đã tồn tại; kiểm tra **binding/routing key**. Có `406` → kiểm tra **declaration equivalence**, không tự xóa queue để sửa.

### 3.1. Hai trường hợp "message không vào queue" nhưng khác nguyên nhân

**A — Exchange không tồn tại:**

```text
basic.publish(exchange="orders.eventz", routingKey="orders.created")
      -> exchange lookup thất bại
      -> channel.close(404 NOT_FOUND)
      -> Không có basic.return cho lỗi missing exchange
      -> Channel không thể publish tiếp
```

**B — Exchange có, không có matching binding:**

```text
basic.publish(exchange="orders.events", routingKey="orders.create")
      -> exchange tồn tại
      -> không match queue nào
      -> mandatory=true: basic.return(312 NO_ROUTE)
      -> publisher confirm có thể vẫn ACK publication unroutable
      -> Channel vẫn hoạt động
```

Khi có **alternate exchange**, RabbitMQ có thể route message qua alternate exchange; hành vi returns phải được kiểm tra theo topology thực tế. Không mặc định message bị drop nếu đã cấu hình alternate exchange.

### 3.2. Publisher confirm ACK không đồng nghĩa consumer nhận message

Với exchange tồn tại nhưng message **unroutable**, broker có thể gửi publisher confirm ACK sau khi đã xác nhận không route được tới queue nào. Nếu `mandatory=true`, `basic.return` được gửi **trước confirm** cho publication đó. Vì vậy cần **cả confirms và returns** để phân biệt message đã được broker xử lý với message thực sự route tới ít nhất một queue.

Với exchange **không tồn tại**, không có tuyến để thực hiện; broker đóng channel thay vì gửi `basic.return`. Spring AMQP có thể báo confirm negative với closure reason nếu bật correlated confirms, nhưng ứng dụng không được phụ thuộc vào một callback cụ thể luôn đến sau mọi kiểu lỗi.

## 4. Các nguyên nhân phổ biến của `404 no exchange`

| Nguyên nhân | Ví dụ | Bằng chứng cần thu thập |
| --- | --- | --- |
| **Sai chính tả** | `orders.eventz` thay vì `orders.events` | Tên trong log vs config/CLI/API |
| **Đảo tên exchange với queue** | Exchange arg = `orders.created.q` | Đối chiếu Java `basicPublish` hoặc `RabbitTemplate.convertAndSend` overload |
| **Sai vhost** | Client dùng `/`, exchange tạo ở `orders-prod` | Effective connection vhost, `list_exchanges -p` |
| **Deploy publisher trước topology** | Service start trước RabbitAdmin/IaC bootstrap | Deployment events, RabbitAdmin logs, startup timestamps |
| **Resource bị xóa/retire** | Admin xóa `orders.events` hoặc old version v1 | Audit, definitions/IaC diff, recent change tickets |
| **Sai version sau cutover** | Publisher gửi `orders.events.v2` nhưng resource mới chưa tạo | Release config, feature flags, versioned routing |
| **Auto-delete exchange** | Exchange có `auto_delete=true` và binding cuối bị xóa | Exchange properties, consumer/binding lifecycle |
| **Kết nối nhầm cluster** | `rmq-staging` vs `rmq-prod` qua DNS/Service/LB | Server node/cluster name, endpoint, certificates |
| **Provisioning thất bại** | App thiếu `configure`, `RabbitAdmin` declaration failed | Broker logs, Spring startup logs, permission errors |
| **Topology recovery không thành công** | Exchange/binding không được redeclare sau reconnect | Recovery logs, app ownership, queues/exchanges hiện tại |
| **Publisher dùng tên từ dữ liệu không tin cậy** | Exchange name thay theo request/customer input | Code path, config validation, allowlist |

Đôi khi **exchange thực sự tồn tại** nhưng publisher vẫn ghi `404`: hãy đối chiếu chính **vhost và cluster mà connection có lỗi đang sử dụng**, không chỉ mở Management UI ở một endpoint khác rồi cho rằng đã chứng minh resource tồn tại.

### 4.1. Không tự tạo exchange dựa trên lỗi nếu chưa biết owner

Một phương án chữa cháy nguy hiểm:

```java
// KHÔNG NÊN LÀM mỗi khi gặp NOT_FOUND:
// channel.exchangeDeclare("orders.eventz", "topic", true);
// Bây giờ đã tạo một exchange SAI TÊN, vẫn có thể không có bindings.
```

Cách này có thể làm biến mất `404` nhưng khiến message bị **unroutable** và thất lạc nếu không bật returns; ngoài ra còn tạo configuration drift và bypass topology ownership.

Đúng hơn: kiểm tra danh sách exchange **mong đợi** trong IaC/Spring beans, xác minh tên chính tả/vhost và deploy topology đúng một lần theo owner. Nếu exchange đã bị xóa nhầm, phục hồi **đúng type, durable, bindings, permissions và DLX liên quan** trước khi mở publisher.

## 5. Runbook 5 phút đầu: khoanh vùng thay vì retry liên tục

**Giả định:** Một publisher Java log `NOT_FOUND - no exchange 'orders.eventz' in vhost 'orders-prod'`, message rate giảm, có publisher confirms chưa rõ kết quả.

### Bước 1 — Giữ bằng chứng và giảm tác động

1. Ghi timestamp, service/instance, connection name, broker endpoint, vhost, exchange/routing key, `reply-code=404` và channel ID.
2. Đánh dấu các event **chưa nhận publisher confirm** là `PENDING/UNKNOWN` trong outbox; **không** đánh dấu thành công chỉ vì `basicPublish` trả về.
3. Dùng circuit breaker/rate limit để **ngừng retry vô hạn** vào exchange sai; bảo toàn event ở outbox hoặc upstream durable storage.
4. Kiểm tra khách hàng bị ảnh hưởng, số event tạo mới, event pending và backpressure để xác định mức độ incident.

Không restart toàn cluster, không purge queue và không tự đổi permissions trước khi xác định nguyên nhân.

### Bước 2 — Đọc log đúng chỗ

- **Application log:** `ShutdownSignalException`/`AlreadyClosedException`/Spring AMQP callback, bao gồm nguyên nhân gốc.
- **RabbitMQ server log:** channel exception `not_found`, exchange name và vhost; xem node mà connection thực sự đi tới.
- **Spring RabbitAdmin log:** việc tự khai báo exchange/queue/binding đã chạy chưa, có lỗi 403/406 ở startup không?
- **Deployment events:** vừa thay release/feature flag/vhost/topology hay có người xóa resource không?

Một exception thứ hai như `AlreadyClosedException` thường là **hậu quả** của 404 đầu tiên, không phải nguyên nhân gốc. Tìm **lỗi xuất hiện đầu tiên** theo timeline.

### Bước 3 — Kiểm tra đúng vhost/cluster

```bash
# Chỉ đọc: thông tin cluster/node, alarms và vhost
rabbitmqctl cluster_status
rabbitmq-diagnostics status
rabbitmq-diagnostics alarms
rabbitmqctl list_vhosts

# Tìm exchange trong vhost từ log (KHÔNG mặc định /)
rabbitmqctl -p orders-prod list_exchanges \
  name type durable auto_delete internal

# Tìm routing/binding sau khi xác minh exchange tồn tại
rabbitmqctl -p orders-prod list_bindings

# Tìm queue đích và backlog
rabbitmqctl -p orders-prod list_queues \
  name type state messages_ready messages_unacknowledged consumers

# Kiểm tra quyền của user publisher trong vhost
rabbitmqctl -p orders-prod list_permissions
```

Nếu broker không chạy ngay trên máy shell, thêm `-n rabbit@<node>` theo node đã xác minh. Không dùng `-p /` hoặc một cluster khác vì dễ tạo **kết quả "có exchange" nhưng không liên quan tới sự cố**.

### Bước 4 — Chốt root cause trước khi thay đổi

| Kết quả | Chẩn đoán ưu tiên |
| --- | --- |
| Chỉ có `orders.events`, không có `orders.eventz` | Typo/app config |
| Exchange có trong `/`, không có trong `orders-prod` | Client vhost sai hoặc topology provision sai vhost |
| Exchange v2 không có, v1 còn | Thiếu bước provision trước khi bật feature flag |
| Exchange không có ở cluster đúng, change ticket vừa delete | Topology bị xóa, cần restore resource **đúng** |
| Exchange có, nhưng `basic.return NO_ROUTE` | Không phải 404 missing exchange; sai binding/routing |
| Exchange có, lỗi là `403` | Permission vấn đề; không phải lookup missing exchange |
| Exchange có, lỗi `406` khi app khởi động | Declaration mismatch; migration/versioning |

### Bước 5 — Phục hồi có kiểm chứng

1. Áp dụng bản sửa **ở đúng nơi sở hữu**: app config, Spring bean, IaC/Operator definitions hoặc provisioning pipeline.
2. Xác minh exchange đã có **đúng type/flags và bindings**, queue đích healthy và permissions chính xác.
3. Tạo **channel mới** hoặc để Spring/Java Client quản lý recovery; object channel đã đóng không dùng lại được.
4. Kiểm thử **một** publication với event ID thử nghiệm trên staging/đường an toàn, bật `mandatory` + confirms + returns; xác nhận queue nhận đúng.
5. Mở publisher có rate limit; replay các events `PENDING/UNKNOWN` theo event ID ổn định với idempotent consumers.
6. Kiểm tra published/confirmed/returned rates, queue backlog, consumer ACK/DLQ và độ trễ nghiệp vụ.

## 6. Kiểm tra qua Management HTTP API mà không gây thay đổi

Plugin `rabbitmq_management` có endpoint kiểm tra exchange/queue/binding; đây là cách tốt để lấy bằng chứng nếu bạn không có shell CLI trên node.

### 6.1. Endpoints read-only

```http
GET /api/exchanges/orders-prod
GET /api/exchanges/orders-prod/orders.events
GET /api/exchanges/orders-prod/orders.events/bindings/source
GET /api/queues/orders-prod/orders.created.q
GET /api/overview
```

HTTP API cần xác thực và thường nằm ở port 15672 (HTTP) hoặc cổng TLS do hệ thống cấu hình, không liên quan trực tiếp tới AMQP port 5672/5671. Với default vhost `/` phải encode thành `%2F` trong URL:

```http
GET /api/exchanges/%2F
GET /api/exchanges/%2F/orders.events
```

Trong URL thực còn phải percent-encode tên exchange có ký tự đặc biệt. **HTTP status 404** từ API chứng minh endpoint/resource không tìm thấy theo path/ngữ cảnh của request; nó **không phải cùng một thông báo protocol** với `channel.close 404`, dù hai dấu hiệu có thể củng cố nhau khi kiểm tra đúng cluster/vhost.

### 6.2. Ví dụ curl an toàn bằng file credentials

```bash
# Đọc trong môi trường được phép; không đưa password vào URL/terminal history.
API="https://rmq-mgmt.internal:15671"
NETRC="/secure/path/rabbitmq-monitor.netrc"

curl --fail --silent --show-error \
  --netrc-file "$NETRC" \
  "$API/api/exchanges/orders-prod/orders.events"

curl --fail --silent --show-error \
  --netrc-file "$NETRC" \
  "$API/api/exchanges/orders-prod/orders.events/bindings/source"

curl --fail --silent --show-error \
  --netrc-file "$NETRC" \
  "$API/api/queues/orders-prod/orders.created.q"
```

Đây là các request **GET**, không tạo hoặc sửa resource. Đảm bảo tài khoản chỉ có quyền cần thiết, certificate của HTTPS hợp lệ và không log thông tin nhạy cảm.

**Lưu ý:** Management plugin có thể đang unreachable trong lúc network incident; "không gọi được API" không đồng nghĩa exchange bị xóa. Đối chiếu CLI trên node và connection error để phân biệt.

## 7. Java Client: tái hiện lỗi 404 và quan sát channel shutdown

### 7.1. Demo staging: publish vào exchange không tồn tại

Ví dụ Java Client 5.x dưới đây chỉ nên chạy trong **vhost lab** có quyền hợp lệ và cố ý **không tạo** exchange `orders.events.missing`. Nó cho thấy `basicPublish` có thể trả về rồi channel mới bị đóng **bất đồng bộ**.

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.MessageProperties;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public final class MissingExchangeDemo {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("127.0.0.1");
        factory.setVirtualHost("lab");
        factory.setUsername("lab_user");
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        Connection connection = factory.newConnection("lab-404-demo");
        Channel channel = connection.createChannel();
        CountDownLatch channelClosed = new CountDownLatch(1);

        channel.addShutdownListener(signal -> {
            System.err.println("channel shutdown: " + signal.getReason());
            System.err.println("hard error? " + signal.isHardError());
            channelClosed.countDown();
        });

        try {
            // Exchange này được chủ ý để KHÔNG tồn tại trên vhost lab.
            channel.basicPublish(
                "orders.events.missing",
                "orders.created",
                true,
                MessageProperties.PERSISTENT_BASIC,
                "demo".getBytes(StandardCharsets.UTF_8));

            if (!channelClosed.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                    "Chưa nhận channel.close, xem lại broker connection/logs");
            }

            System.out.println("channel open = " + channel.isOpen());
            System.out.println("connection open = " + connection.isOpen());

            // Connection có thể vẫn mở; dùng channel KHÁC kiểm tra
            // một exchange hệ thống tồn tại trong vhost.
            try (Channel healthy = connection.createChannel()) {
                healthy.exchangeDeclarePassive("amq.topic");
                System.out.println("new channel works");
            }
        } finally {
            if (channel.isOpen()) {
                channel.close();
            }
            if (connection.isOpen()) {
                connection.close();
            }
        }
    }
}
```

**Điều mong đợi:** callback thông báo `404 NOT_FOUND`, `channel.isOpen()` trở thành `false`, còn `connection.isOpen()` có thể là `true`; tạo channel mới trên connection vẫn được nếu không có lỗi khác. Không dùng kết quả demo làm cam kết về thời gian 5 giây trong mọi tải mạng/cluster — đó là timeout lab.

**Nếu demo nhận `403` thay vì `404`:** kiểm tra user/permissions của vhost lab; thứ tự kiểm tra quyền và exchange có thể khiến lỗi hiển thị khác. Tài khoản cần quyền phù hợp để thử trường hợp exchange lookup.

### 7.2. Chỉ bắt `AlreadyClosedException` là chưa đủ

Ví dụ chống mẫu:

```java
// Anti-pattern: bắt lỗi "channel closed", mở channel mới,
// nhưng vẫn publish vào cùng exchange sai => lặp 404 liên tục.
while (true) {
    try {
        channel.basicPublish("orders.events.missing", "orders.created",
                             null, payload);
    } catch (Exception ignored) {
        channel = connection.createChannel();
    }
}
```

Vòng lặp trên còn có thể gây channel churn, log storm, tăng CPU và làm mất quan sát về event chưa được confirm. Một số lần gọi `basicPublish` đầu có thể **không** throw ngay nên việc catch ở đó không đủ để xác nhận thành công.

**Đúng:** gặp lỗi channel shutdown → phân loại `replyCode + replyText` → **dừng retry cấu hình sai** → sửa/restore exchange và topology → tạo channel mới **sau khi đã xác minh** → tiếp tục với pending events có idempotency.

### 7.3. Shutdown listener và broker close reason

Java Client có:

```java
channel.addShutdownListener(cause -> {
    String reason = String.valueOf(cause.getReason());
    boolean connectionLevel = cause.isHardError();

    // Ghi vào metrics/log: app, eventId đang pending, exchange,
    // routingKey, vhost, channel number, reply code nếu có.
    // Không ghi body, password hoặc token vào log.
    System.err.println("reason=" + reason
        + ", hardError=" + connectionLevel);
});
```

`cause.isHardError()` giúp phân biệt **hard error cấp connection** với **soft error cấp channel** theo semantics AMQP; đây là gợi ý, không thay thế đọc `replyText` và nguyên nhân đầy đủ. Java Client có `getCloseReason()`/`ShutdownSignalException#getReason()` để xem protocol method.

Không gọi các AMQP RPC blocking ngay trong callback trên network I/O thread mà không có cơ chế executor an toàn. Nên chuyển sự kiện sang thread/queue giám sát hoặc log một cách nhẹ.

### 7.4. Passive declare chỉ dùng trên channel dò riêng

Khi cần bảo đảm exchange có mặt lúc startup, có thể dùng:

```java
try (Channel probe = connection.createChannel()) {
    probe.exchangeDeclarePassive("orders.events");
    // Nếu return thành công, exchange tồn tại trong vhost của connection.
}
```

Nếu exchange không có, `exchangeDeclarePassive` cũng trả **`404 NOT_FOUND` và đóng chính probe channel**. Đừng dùng **publisher channel đang có pending confirms** cho passive check, bởi lookup thất bại có thể làm mất kết quả các publish khác.

Nếu đã có CLI/Management API read-only, dùng chúng trước để xác định exchange/type/vhost; passive declaration là lựa chọn trong startup readiness, không phải công cụ "thử từng tên" trong production.

## 8. Demo đối chứng: exchange tồn tại nhưng routing key không khớp

Để không nhầm `404` với `NO_ROUTE`, hãy thử trên lab có exchange `lab.events` type direct đã tồn tại, nhưng không có queue binding cho routing key `does.not.match`.

```java
// Fragment Java Client; channel là channel lab đang mở.
// Đăng ký callback trước khi publish.
channel.addReturnListener((replyCode, replyText, exchange, routingKey,
                           properties, body) -> {
    System.out.println("RETURN " + replyCode + " " + replyText
        + ", exchange=" + exchange + ", routingKey=" + routingKey);
});

channel.confirmSelect();

channel.basicPublish(
    "lab.events",
    "does.not.match",
    true, // mandatory: yêu cầu trả message nếu unroutable
    MessageProperties.PERSISTENT_BASIC,
    "routing-test".getBytes(StandardCharsets.UTF_8));

channel.waitForConfirmsOrDie(5000);

// Nếu "lab.events" tồn tại, việc không route không đóng channel;
// phải kiểm tra callback basic.return để biết publication bị trả.
```

Có thể nhận `basic.return` với code **`312 NO_ROUTE`**, rồi publisher confirm **ACK** vì broker đã xử lý publication dù không đưa vào queue nào. Thứ tự protocol đảm bảo return được gửi trước ACK confirm tương ứng, nhưng xử lý callback ở framework phải tuân theo API/version đang chạy.

**Đừng bỏ `mandatory` hoặc return listener** rồi kết luận publish thành công chỉ dựa trên publisher confirm ACK. Nếu exchange không tồn tại, test ở trên sẽ chuyển thành `404`, callback return **không thay thế** shutdown handling.

### 8.1. Tại sao publisher confirms và returns cần đi cùng nhau?

| Tín hiệu | Ý nghĩa | Điều không chứng minh |
| --- | --- | --- |
| `basic.publish` trả về Java bình thường | Client đã thực hiện thao tác gửi/đẩy frames | Broker/queue đã nhận message |
| `basic.return(312 NO_ROUTE)` | Publication được broker trả vì không route và mandatory | Exchange đã bị đóng / connection hỏng |
| `publisher confirm ACK` | Broker xử lý publication theo confirm semantics | Consumer đã ACK hoặc có matching queue nếu publication unroutable |
| `publisher confirm NACK` | Broker không nhận trách nhiệm publication | Luôn biết chắc vì sao nếu không có logs |
| `channel.close(404)` | Protocol error ở channel, ví dụ exchange vắng mặt | Mọi connections trong cluster đều down |
| Không nhận confirm trước timeout | Kết quả **UNKNOWN** cho publisher | Message chắc chắn chưa vào queue |
| Consumer `basic.ack` | Broker nhận xác nhận delivery từ consumer | Thay thế được DB commit ở nghiệp vụ |

## 9. Spring AMQP: nhận diện lỗi qua `RabbitTemplate` và callback

Spring Boot thường cấu hình `CachingConnectionFactory` và `RabbitTemplate`. Khi app dùng exchange chưa có, RabbitMQ đóng **channel vật lý**; Spring có thể ghi log một exception bất đồng bộ và tạo channel khác cho thao tác sau. Nếu exchange vẫn sai, lỗi sẽ tái diễn.

### 9.1. Cấu hình xác nhận publisher và unroutable returns

```yaml
spring:
  rabbitmq:
    addresses: rmq-a.internal:5672,rmq-b.internal:5672,rmq-c.internal:5672
    virtual-host: orders-prod
    username: orders_app
    password: ${RABBITMQ_PASSWORD}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    requested-heartbeat: 20s
    connection-timeout: 10s

messaging:
  orders:
    exchange: orders.events
    routing-key: orders.created
```

`messaging.orders.*` là **application properties tự định nghĩa**, không phải khóa RabbitMQ server. Ví dụ dùng AMQP 5672 trong mạng riêng; production nên dùng AMQPS/TLS và xác minh CA/hostname, không hardcode secrets.

- `publisher-confirm-type: correlated` bật correlated publisher confirms.
- `publisher-returns: true` và `template.mandatory: true` cho phép nhận `basic.return` khi exchange **có** nhưng message **không route**.
- Các tùy chọn trên **không làm exchange sai tên tự được tạo** và không bảo đảm confirm/return callbacks luôn phản ánh một publish đã thành công nếu connection/channel bị đóng.
- Quản lý pending `CorrelationData`/outbox, giám sát cả negative confirms và channel shutdown logs.

### 9.2. Gắn callback trên một `RabbitTemplate` do Spring quản lý

```java
import org.springframework.amqp.rabbit.connection.CachingConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class PublisherCallbacksConfig {
    @Bean
    RabbitTemplate publisherTemplate(CachingConnectionFactory cf) {
        RabbitTemplate template = new RabbitTemplate(cf);
        template.setMandatory(true);

        template.setReturnsCallback(returned -> {
            // Exchange tồn tại nhưng message KHÔNG route.
            // NOT_FOUND missing exchange thường KHÔNG vào callback này.
            System.err.printf("RETURN code=%d, reason=%s, exchange=%s, key=%s%n",
                returned.getReplyCode(),
                returned.getReplyText(),
                returned.getExchange(),
                returned.getRoutingKey());
        });

        template.setConfirmCallback((correlation, ack, cause) -> {
            String id = correlation == null ? "unknown" : correlation.getId();
            if (!ack) {
                // Với missing exchange, cause có thể chứa 404 channel closure.
                System.err.printf("PUBLISH NOT CONFIRMED id=%s cause=%s%n",
                    id, cause);
            }
        });

        return template;
    }
}
```

**Giả định:** connection factory được cấu hình `publisherConfirmType=CORRELATED` và `publisherReturns=true` qua Spring Boot properties. Ví dụ minh họa callbacks, **không phải triển khai xử lý outbox hoàn chỉnh**. `RabbitTemplate` hỗ trợ **một** confirm callback và **một** returns callback trên mỗi instance, vì vậy phải tập trung đăng ký thay vì nhiều component ghi đè callbacks của nhau.

Một lý do `cause` không rỗng trong negative confirm có thể là **channel bị đóng khi publish vào exchange không tồn tại**; cần log nguyên nhân chi tiết. Callback có thể bất đồng bộ; nếu không có callback do lỗi mạng/protocol, outbox vẫn phải giữ pending theo timeout phù hợp.

### 9.3. Publish với exchange được cấu hình rõ

```java
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;

@Service
public class OrderEventPublisher {
    private final RabbitTemplate template;
    private final String exchange;
    private final String routingKey;

    public OrderEventPublisher(
            RabbitTemplate template,
            @Value("${messaging.orders.exchange}") String exchange,
            @Value("${messaging.orders.routing-key}") String routingKey) {
        this.template = template;
        this.exchange = exchange;
        this.routingKey = routingKey;
    }

    public void publish(String eventId, byte[] body) {
        // eventId phải cố định qua retries, do outbox tạo.
        CorrelationData correlation = new CorrelationData(eventId);
        template.convertAndSend(exchange, routingKey, body, correlation);

        // Hàm return bình thường KHÔNG đồng nghĩa đã có confirm.
        // Outbox chỉ được cập nhật qua callback/future đã xử lý đúng.
    }
}
```

**Không sử dụng** `convertAndSend("orders.created.q", event)` rồi tưởng tham số đầu là exchange: overload hai đối số của `RabbitTemplate` coi đối số thứ nhất là **routing key**, dùng **default exchange**. Overload ba đối số mới nhận `exchange, routingKey, message`. Cần review đúng overload đang được gọi khi điều tra lỗi routing.

### 9.4. Spring auto-declare và startup race

Spring có thể tự khai báo `Exchange`, `Queue` và `Binding` beans qua `RabbitAdmin`. Nếu publisher và provisioner chạy không đúng thứ tự, vẫn có thể publish trước khi topology sẵn sàng. Ví dụ cấu hình hợp lệ:

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class OrdersTopology {
    @Bean
    TopicExchange ordersEvents() {
        return new TopicExchange("orders.events", true, false);
    }

    @Bean
    Queue ordersCreatedQueue() {
        return QueueBuilder.durable("orders.created.q")
            .quorum()
            .build();
    }

    @Bean
    Binding ordersBinding(Queue ordersCreatedQueue,
                          TopicExchange ordersEvents) {
        return BindingBuilder.bind(ordersCreatedQueue)
            .to(ordersEvents)
            .with("orders.created");
    }
}
```

Nếu topology là trách nhiệm của **IaC/Operator**, không cần mọi publisher tự khai báo. Nhưng khi bật auto-declare, phải xác nhận các bean được quét, `RabbitAdmin` có quyền `configure`, resource name/type không mâu thuẫn, và topology đã sẵn sàng **trước khi phát sự kiện đầu tiên**.

**Không tự làm "sửa lỗi" bằng cách khai báo exchange trong mỗi lần publish**. Nó làm tăng RPC metadata overhead, có thể 406 với thuộc tính sai và che khuất root cause.

## 10. Sửa lỗi thực tế: khôi phục tên, vhost và thứ tự deploy

### 10.1. Case A — Exchange sai một ký tự

```text
APP CONFIG:     orders.eventz
RABBITMQ:       orders.events
VHOST:          orders-prod
REPLY CODE:     404 NOT_FOUND - no exchange orders.eventz
```

Cách xử lý:

1. So sánh chính xác tên exchange config, logging và `list_exchanges`.
2. Sửa config từ `orders.eventz` thành `orders.events`, không tạo exchange `orders.eventz` chỉ để hết 404.
3. Triển khai config theo release pipeline; kiểm tra trong JVM effective properties.
4. Bật publisher trở lại có kiểm soát, quan sát confirm/return và outbox.
5. Rà soát event nào trước đó chưa được confirm; phát lại với event ID ổn định.

### 10.2. Case B — Đúng tên, sai vhost

```text
Producer connection virtualHost = "/"
Exchange orders.events          = tồn tại trong "orders-prod"
Broker 404: no exchange orders.events in vhost '/'
```

Khắc phục:

- Sửa `spring.rabbitmq.virtual-host` hoặc `ConnectionFactory#setVirtualHost`, **không** chỉ sửa UI connection hoặc Management API host.
- Đảm bảo user có đúng permissions trong vhost mới.
- Kiểm tra source node/cluster là production đúng, không phải staging endpoint.
- Thử passive declare trên **channel mới** thuộc vhost chính xác hoặc dùng HTTP API với path đúng.

### 10.3. Case C — Exchange chưa được deploy trước producer

Triệu chứng: startup log `404` trong 10–30 giây đầu sau rolling deploy; sau một lúc resource xuất hiện.

Thực hành:

1. Chạy provisioning/exchange+queue+binding **trước** bật publishers, và kiểm tra readiness/preflight cho topology.
2. Đặt trách nhiệm topology rõ ràng: IaC, RabbitAdmin hoặc một bootstrap job có owner.
3. Bật publisher sau khi check `exchange + bindings + queue/quorum readiness` PASS.
4. Nếu topology provisioning lỗi 403/406, dừng deploy thay vì âm thầm bắt exception và tiếp tục publish.
5. Kiểm tra startup race trong nhiều pods: pod A gửi khi pod B chưa kịp auto-declare không được coi là thiết kế HA hợp lệ.

### 10.4. Case D — Exchange bị xóa hoặc đổi version v1/v2

Trong blue-green/cutover có thể:

```text
Publisher version cũ vẫn gửi exchange orders.events.v1
Operator/IaC đã retire exchange orders.events.v1
=> channel.close 404
```

Khắc phục:

- So sánh active publisher versions/feature flags/outbox `target_exchange` với topology còn tồn tại.
- Không xóa v1 exchange khi còn outstanding events/old client connections.
- Hoàn thành migration bằng **versioned resources**, có cửa sổ quan sát và rollback.
- Nếu đã xóa nhầm, provision lại đúng exchange type/flags/bindings với owner approval, không chỉ tạo exchange rỗng.
- Sau khi khôi phục, đối chiếu event IDs và retry idempotent từ outbox; đừng chỉ nhìn queue depth.

### 10.5. Case E — Broker đã có exchange nhưng message không tới queue

Nếu không có `404` mà chỉ có return `312 NO_ROUTE`:

1. Kiểm tra exchange type và routing key.
2. Với **direct**, binding key phải match chính xác; với **topic**, `*` match một word và `#` match 0+ words.
3. Kiểm tra queue và binding trong **cùng vhost**.
4. Kiểm tra alternate exchange hoặc internal exchange (không dùng trực tiếp từ publisher).
5. Bật `mandatory + returns` và gắn event ID để log những publication bị trả lại.
6. Không sửa bằng cách tạo thêm queue/binding rộng `#` vào production nếu routing sẽ làm lộ dữ liệu hoặc tạo duplicate consumers.

## 11. Khôi phục channel đúng cách và bảo vệ pending messages

### 11.1. Mở channel mới không thay thế việc sửa nguyên nhân

Sau `404`:

- **Channel cũ đã đóng vĩnh viễn**; không có method `reopen()` trên cùng object.
- **Connection cha có thể vẫn mở** và cho phép `createChannel()` mới.
- Nếu exchange sai, channel mới publish cùng tên sai **sẽ lại bị đóng**.
- Automatic recovery của Java Client giúp phục hồi connection/channels sau **network interruption**, không tự sửa tên exchange sai và không làm application logic trở nên đúng.
- Spring CachingConnectionFactory có thể trả physical channel đã hỏng và tạo channel mới cho lượt sau; nhưng việc tự thay channel **không sửa missing topology**.

Mở lại channel chỉ nên làm khi đã biết topology chính xác và có chiến lược recover publisher confirms/returns. Nếu connection cũng chết vì network/TLS, cần quy trình reconnect khác và kiểm tra health.

### 11.2. Ba nhóm event sau sự cố

| Nhóm | Trạng thái | Hành động |
| --- | --- | --- |
| **CONFIRMED và đã route đúng** | Broker nhận trách nhiệm publication | Không republish chỉ vì một channel khác bị 404 |
| **RETURNED (NO_ROUTE)** | Exchange có nhưng không có queue route; message được trả lại | Sửa routing và gửi lại từ nguồn dữ liệu bền |
| **PENDING/UNKNOWN** | Chưa có confirm đáng tin; channel/connection bị đóng hoặc timeout | Giữ outbox, xác minh nguyên nhân, retry **có idempotency** |

Đối với publication **được biết chắc đã nhắm tới exchange không tồn tại**, broker **không route/persist** message đó. Tuy nhiên, khi có nhiều publications in-flight, ứng dụng vẫn cần phân loại theo **event ID và confirm sequence**; đừng gộp cả batch thành "chắc chắn chưa gửi" chỉ vì channel sau đó 404.

### 11.3. Mẫu outbox chống mất dữ liệu

```text
DB transaction:
  SAVE business_state
  INSERT outbox(eventId, payload, exchange, routingKey, status=PENDING)
COMMIT

Publisher worker:
  READ outbox PENDING
  basic.publish(exchange, routingKey, persistentProperties, body)
  TRACK correlationId / publish seq
  ON confirm ACK and no basic.return:
       mark CONFIRMED
  ON return / NACK / channel.close / timeout:
       mark FAILED or UNKNOWN, keep record for retry
  RETRY only after topology fixed, with backoff and SAME eventId

Consumer:
  BEGIN TX
  INSERT processed_event_id(eventId) with unique constraint
  APPLY business change if not processed
  COMMIT
  basic.ack only after successful commit
```

Không coi đây là một distributed transaction tự động giữa DB và RabbitMQ. Outbox có thể replay event đã được broker nhận nếu confirm thất lạc; consumer cần idempotency.

### 11.4. Giới hạn retry với lỗi cấu hình

`404 no exchange` là một lỗi **cấu hình/topology**, không phải lỗi transient như packet loss. Cách retry:

1. Ngắt publish vào exchange chưa được xác minh (circuit breaker hoặc route validation).
2. Gửi alert cho owner topology/deployment.
3. Giữ events ở outbox/buffer bền; không tăng memory queue vô hạn tại publisher.
4. Chỉ mở lại khi exchange/binding/quorum được xác minh và test publish đạt yêu cầu.
5. Replay theo rate limit để tránh bão tải, bảo đảm eventId không đổi.

**Không bật retry "forever with no delay"** trên 404; nó có thể tạo hàng nghìn channel shutdowns/giây, làm nhiễu logs và gây áp lực CPU/FD.

## 12. Broker và client monitoring: tìm lỗi trước khi khách hàng báo

### 12.1. Các nguồn quan sát

| Nguồn | Dữ liệu tìm | Tác dụng |
| --- | --- | --- |
| **Application logs** | Event ID, exchange, routing key, vhost, channel shutdown reason | Gắn business event với lỗi |
| **RabbitMQ server logs** | `channel exception not_found`, node, peer connection, class/method | Xác minh broker đóng channel do protocol |
| **Management API** | Exchange/binding/queue tồn tại, channel count, connection state | So sánh topology mong đợi/thực tế |
| **Prometheus** | Publisher confirms/returns, unroutable, connection/channel churn, queue publish/ack | Đo tốc độ/tác động và thời điểm lỗi |
| **Outbox DB** | Pending/unknown/failed events, oldest pending age | Đo event nghiệp vụ chưa đưa tới broker thành công |
| **Spring AMQP callbacks** | Confirm `ack=false + cause`, `ReturnsCallback`, channel-related logs | Phân biệt publish exception với unroutable |
| **Deployment/IaC** | Exchange/version flags, provisioning, changes | Tìm race hoặc config drift |

Không dựa vào số **connections open** để xác định broker khỏe: một connection có thể vẫn sống sau khi nhiều channels bị đóng vì protocol errors.

### 12.2. Metric/alert gợi ý

- Số lần `channel.close` với reply code `404` theo app/vhost/exchange (từ logs/traces).
- Publisher confirm negative/timeout rate và pending outbox age.
- Returned/unroutable message rate; nhiều return `312` là lỗi routing **khác** với `404`.
- Channel opened/closed rate tăng mạnh cùng deploy mới; nếu cứ mở channel mới để publish vào exchange sai, **channel churn** tăng dù active channels thấp.
- Số queue/exchange/binding thiếu so với topology source of truth (kiểm tra ít thường xuyên, không quét toàn bộ mỗi vài giây).
- Broker resource alarms, cluster unavailable, queue leader quorum status để không bỏ sót sự cố đồng thời.
- "First failure" của mỗi event để tránh ghi hàng nghìn lỗi `AlreadyClosedException` làm che nguyên nhân gốc.

**Không suy tên metric Prometheus theo reply code một cách tùy ý.** Cần xác minh metric thật ở exporter/version; một số dữ liệu như `404 no exchange` có thể phải được đếm từ **structured logs** thay vì Prometheus metric RabbitMQ sẵn có.

### 12.3. Log có cấu trúc nên ghi gì?

```json
{
  "eventId": "evt-8f2",
  "service": "orders-publisher",
  "vhost": "orders-prod",
  "exchange": "orders.eventz",
  "routingKey": "orders.created",
  "amqpReplyCode": 404,
  "amqpReplyText": "NOT_FOUND - no exchange",
  "scope": "channel",
  "result": "PUBLISH_NOT_CONFIRMED",
  "incidentTag": "topology-mismatch"
}
```

Ví dụ trên đã **rút gọn replyText** và dùng eventId giả; không log credentials, message body, thẻ thanh toán, PII hoặc dữ liệu tenant nhạy cảm. Cũng tránh đưa tên connection do client đặt chứa thông tin nhạy cảm vào ticket công khai.

## 13. Kiểm thử tái lập trong staging

Các bài test nên thực hiện trên **vhost/cluster staging riêng**, dùng publisher có confirms, returns và consumer idempotent.

### 13.1. Kịch bản A — Missing exchange

**Chuẩn bị:** chưa tạo `lab.events.missing`.

1. Mở connection tới đúng vhost lab.
2. Đăng ký shutdown listener cho channel.
3. `basicPublish("lab.events.missing", ...)`.
4. Chờ channel shutdown; kiểm tra log `404 NOT_FOUND` và `no exchange`.
5. Kiểm tra connection vẫn còn open (nếu không có sự cố khác).
6. Dùng **channel mới** kiểm tra một exchange có thật.

**Kỳ vọng:** chỉ channel gây lỗi bị đóng, không có `basic.return NO_ROUTE` cho missing exchange; publishing vào exchange sai không được broker route.

### 13.2. Kịch bản B — Exchange có nhưng routing key không match

1. Tạo `lab.events` đúng type và một queue lab nhưng **không bind** key `does.not.match`.
2. Đăng ký return listener; bật confirms; publish `mandatory=true`.
3. Quan sát `basic.return(312 NO_ROUTE)`.
4. Quan sát channel còn sống; confirm ACK có thể xuất hiện dù message không vào queue.
5. Thêm binding đúng bằng provisioning, publish lại và kiểm tra queue nhận message.

**Kỳ vọng:** phân biệt chính xác channel close 404 với return 312.

### 13.3. Kịch bản C — Sai vhost

1. Tạo exchange `lab.events` trong `lab-a`.
2. Kết nối publisher vào `lab-b` (vhost có sẵn, user có quyền phù hợp), không tạo exchange tương ứng.
3. Publish cùng tên exchange.
4. Quan sát `404 no exchange ... vhost lab-b`.
5. Sửa virtual host, mở channel/connection phù hợp, test lại.

**Kỳ vọng:** exchange name trùng không giúp resource xuất hiện ở vhost khác.

### 13.4. Kịch bản D — Passive check và declaration mismatch

1. `exchangeDeclarePassive("lab.events.missing")` trên **probe channel** → 404 và probe channel đóng.
2. Tạo exchange `lab.events` type direct qua provisioning.
3. Cố redeclare **cùng tên** với type topic trong một channel lab riêng → `406 PRECONDITION_FAILED`.
4. Không xóa exchange để "làm sạch"; khôi phục/staging rollback theo owner.

**Kỳ vọng:** thấy ba tình trạng khác nhau: exchange missing, existing with wrong type, và routing không match.

### 13.5. Kịch bản E — Spring callback sau deploy sai exchange

1. Deploy Spring app với `messaging.orders.exchange=lab.events.missing` và publisher confirms correlated.
2. Gửi message có eventId.
3. Quan sát Spring logs/callback có channel shutdown; returns callback **không** thay thế việc bắt 404.
4. Kiểm tra outbox record chưa được đánh dấu confirmed.
5. Sửa exchange config, đảm bảo topology provision xong, replay có giới hạn.
6. Dùng cùng eventId để xác minh consumer idempotency nếu xảy ra duplicate.

### 13.6. Bảng tiêu chí nghiệm thu

| Case | Kết quả kỹ thuật | Kết quả nghiệp vụ |
| --- | --- | --- |
| Missing exchange | `404 + channel closed` được ghi đúng | Event pending được giữ; không mất im lặng |
| Unroutable | `312 NO_ROUTE` được nhận qua return | Không đánh dấu thành công chỉ vì confirm ACK |
| Wrong vhost | Log/error và CLI chỉ đúng vhost | Không provision resource trùng ở nhầm vhost |
| Wrong declaration | `406` được phân biệt với `404` | Không xóa queue có backlog để né lỗi |
| Recovery | Channel mới hoạt động sau sửa root cause | Replay outbox với idempotency, không side effect trùng |
| Observability | Có alert cho 404/churn/return | Pending age và business lag phục hồi |

## 14. Các sai lầm thường gặp và cách tránh

| Phản xạ sai | Vì sao nguy hiểm | Cách đúng |
| --- | --- | --- |
| "Tăng thời gian retry là được" | Sai exchange không tự xuất hiện, tăng channel churn | Kiểm tra topology, circuit break và sửa config |
| "Không có exception ngay tức là publish OK" | `basic.publish` bất đồng bộ | Confirms + returns + shutdown listener |
| "Channel bị đóng nên RabbitMQ cluster down" | Lỗi protocol có thể chỉ đóng một channel | Kiểm tra `connection.isOpen()` và broker logs |
| "Có queue tên đó nghĩa là exchange cũng có" | Queue ≠ exchange | Dùng `exchange=""` cho default exchange hoặc tạo custom exchange đúng |
| "Exchange ở vhost khác cũng dùng được" | Namespace vhost tách biệt | Sửa effective vhost/permissions |
| "Bật mandatory sẽ biến 404 thành basic.return" | Missing exchange gây `channel.close 404` | Phân biệt 404 với unroutable 312 |
| "Publisher confirm ACK bảo đảm consumer đã xử lý" | Confirm chỉ giữa publisher/broker | Consumer manual ACK sau DB commit |
| "Tạo exchange sai tên để khỏi NOT_FOUND" | Có thể tạo exchange không binding và gây mất route | Sửa đúng source of truth và provisioning |
| "Đóng channel không ảnh hưởng pending messages" | Confirm có thể chưa rõ, consumer unacked có thể requeue | Track pending + idempotency |
| "Java automatic recovery sửa mọi lỗi" | Không sửa semantic/config errors | Fix root cause rồi reconnect/channel recovery |
| "RabbitTemplate retry vô hạn là an toàn" | Có thể lặp 404/channel recreation storm | Backoff, circuit breaker, giữ outbox |
| "Dùng passiveDeclare trên channel publisher để kiểm tra" | Passive check thất bại cũng đóng channel | Dùng channel thăm dò riêng hoặc Management API |
| "Thấy 404 thì sửa quyền trước" | Thiếu quyền thường là 403 | Đọc replyText/user/vhost, xác minh đúng nguyên nhân |
| "Spring có Queue bean nghĩa là exchange chắc chắn tồn tại" | Missing Exchange bean/IaC hoặc RabbitAdmin không chạy | Provision + verify exchange/binding trước publish |

## 15. Câu hỏi tự kiểm tra và đáp án

**Câu 1.** Publisher gửi vào `orders.eventz`, broker có `orders.events`. Phản ứng AMQP 0-9-1 dự kiến là gì?

> `404 NOT_FOUND` kèm `channel.close` vì tên exchange không tồn tại trong vhost. Channel đã đóng không dùng lại được.

**Câu 2.** Vì sao `basicPublish(...)` có thể return bình thường dù exchange sai?

> `basic.publish` gửi bất đồng bộ; broker gửi lỗi `channel.close` sau đó. Phải theo dõi shutdown listener/confirms chứ không suy thành công từ return của method.

**Câu 3.** Lỗi 404 missing exchange có đóng cả TCP connection không?

> **Không mặc nhiên.** Đây thường là **soft protocol error cấp channel**; connection vẫn có thể sống và mở channel mới.

**Câu 4.** `basic.return(312 NO_ROUTE)` khác `404 NOT_FOUND` thế nào?

> `312` xảy ra khi exchange tồn tại nhưng publication không route được và `mandatory=true`; channel thường vẫn open. `404` missing exchange đóng channel và không gửi basic.return cho publication lỗi đó.

**Câu 5.** `basicPublish("orders.created.q", "orders.created", ...)` có đúng nếu chỉ có queue tên `orders.created.q` không?

> **Không.** Tham số đầu là tên exchange. Muốn gửi trực tiếp tới queue, dùng default exchange `""` và routing key bằng tên queue; hoặc publish vào một custom exchange đã tồn tại và có binding.

**Câu 6.** Exchange có trong Management UI nhưng app vẫn nhận 404, kiểm tra đầu tiên?

> So sánh **cluster endpoint, vhost và tên exchange của connection đang lỗi**. Một exchange cùng tên ở vhost/cluster khác không giúp được.

**Câu 7.** `exchangeDeclarePassive` để check exchange thiếu có an toàn trên publisher channel không?

> **Không nên**: nếu exchange vắng mặt, broker gửi 404 và đóng channel, có thể làm các confirms đang chờ trên channel đó không rõ kết quả. Dùng CLI/HTTP API hoặc probe channel riêng.

**Câu 8.** Publisher confirm ACK của message unroutable có đủ nói message vào queue không?

> **Không.** Nếu `mandatory=true`, phải xét thêm `basic.return`; broker có thể confirm ACK sau khi xác định publication không route được.

**Câu 9.** Spring `RabbitTemplate` có tự tạo exchange tùy ý khi gọi `convertAndSend` không?

> **Không.** Topology phải được provision/IaC hoặc `RabbitAdmin` khai báo hợp lệ. `convertAndSend` không biến một exchange sai tên thành resource có thật.

**Câu 10.** Gặp `404` liên tục sau mỗi lần app tự mở channel mới, xử lý như thế nào?

> Dừng retry storm, giữ pending events bền, xác minh exchange/vhost/binding/permissions, sửa source of truth rồi mới replay có rate limit.

**Câu 11.** Đã sửa exchange nhưng events phát trước đó chưa có confirm; có cần replay không?

> Phải phân loại confirmed, returned và unknown từ outbox. Với unknown, replay theo eventId ổn định **có thể tạo duplicate**, nên consumer phải idempotent.

**Câu 12.** Channel consumer bị đóng trong lúc còn 100 unacked deliveries; điều gì có thể xảy ra?

> Những message chưa ACK có thể được requeue và giao lại. Xử lý nghiệp vụ phải đảm bảo commit idempotent; không ack bằng delivery tag cũ trên channel mới.

### Bài tập thực hành nhỏ

Bạn có hai configuration:

```yaml
# app A
spring:
  rabbitmq:
    virtual-host: orders-prod
messaging:
  orders:
    exchange: orders.events

# app B
spring:
  rabbitmq:
    virtual-host: /
messaging:
  orders:
    exchange: orders.events
```

Exchange `orders.events` **chỉ** được khai báo trong vhost `orders-prod`. Ứng dụng nào có thể publish mà không gặp lỗi missing exchange?

> **Đáp án:** App A (nếu user có `write` permission và exchange có thật). App B có thể nhận `404 NOT_FOUND` trong vhost `/` dù tên exchange giống hệt. Cần sửa đúng effective vhost hoặc provision resource có chủ đích, không được suy từ app A rằng app B sẽ chạy.

## Tài liệu tham khảo

- [RabbitMQ — Channels](https://www.rabbitmq.com/docs/channels): `404 NOT_FOUND`, `403 ACCESS_REFUSED`, `406 PRECONDITION_FAILED`, xử lý channel-level exceptions và đóng channel bất đồng bộ.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): publish vào exchange vắng mặt, unroutable messages, `mandatory`, returns và confirms.
- [RabbitMQ — Exchanges](https://www.rabbitmq.com/docs/exchanges): exchange names, vhost, default exchange và binding semantics.
- [RabbitMQ — AMQP 0-9-1 Model Explained](https://www.rabbitmq.com/tutorials/amqp-concepts): exchange, queues, bindings, routing keys, `""` default exchange.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): `basicPublish`, `ShutdownListener`, `getCloseReason()`, automatic recovery và channel ownership.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): publisher confirm ACK/NACK, returns before confirm, consumer manual ACK và duplicate risk.
- [RabbitMQ — HTTP API Reference](https://www.rabbitmq.com/docs/http-api-reference): endpoints đọc exchanges, bindings, queues và vhost URL encoding.
- [RabbitMQ — rabbitmqctl](https://www.rabbitmq.com/docs/man/rabbitmqctl.8): `list_exchanges`, `list_bindings`, `list_queues`, `list_permissions` và cluster status.
- [Spring AMQP — RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): correlated confirms, `ReturnsCallback`, missing exchange vs unroutable và publisher callbacks.
- [Spring AMQP — Configuring the Broker](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html): `Exchange`/`Queue`/`Binding` beans và `RabbitAdmin` declarations.
- [Spring AMQP — Connection Recovery](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html): recovery và automatic declarations sau sự cố.
- [RabbitMQ — Resource Alarms](https://www.rabbitmq.com/docs/alarms): memory/disk alarms gây publisher blocking, phân biệt với channel 404.

**Ghi nhớ:** **`404 NOT_FOUND - no exchange`** là lỗi **exchange lookup trong đúng vhost**, không phải lỗi routing key không match. Broker đóng **channel** gây lỗi, connection có thể vẫn hoạt động. Khắc phục đúng là đối chiếu **tên exchange, effective vhost, topology owner và thứ tự deploy**, rồi tạo channel mới **sau khi** topology đúng; kết hợp **publisher confirms + mandatory returns + shutdown logging + outbox/idempotency** để không đánh mất event khi lỗi bất đồng bộ xảy ra.
