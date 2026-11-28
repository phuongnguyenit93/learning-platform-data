# Thương lượng `frame_max`, `channel_max` và giới hạn tài nguyên trong RabbitMQ

## Mục tiêu bài học

Khi ứng dụng Java hoặc Spring AMQP kết nối RabbitMQ, hai phía phải thống nhất một số giới hạn của giao thức **AMQP 0-9-1** trước khi bắt đầu publish hoặc consume. Hai tham số đáng chú ý là:

- **`frame_max`**: kích thước tối đa của **một AMQP frame** đi qua connection.
- **`channel_max`**: số hiệu channel lớn nhất được phép sử dụng, tương ứng giới hạn số channel đồng thời trên **một connection**.

Chúng được thương lượng trong giai đoạn thiết lập connection. Chọn giá trị không phù hợp có thể gây lỗi handshake, tăng áp lực bộ nhớ, tạo quá nhiều channel, hoặc làm hệ thống xử lý chậm. Các giới hạn này cũng không thay thế giới hạn số connection, số channel toàn node, quota theo user, `max_message_size` hay prefetch.

Bài thuộc chương **Kết nối và channel** của module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`. Kiến thức sẽ được dùng khi xây dựng luồng bất đồng bộ qua exchange, queue, binding và routing với Java/Spring AMQP, rồi mở rộng đến publisher confirm, consumer acknowledgement, retry, dead-letter, quorum queue, bảo mật, kiểm soát tải và vận hành cụm.

Sau bài này, bạn có thể:

1. Vẽ lại trình tự `Connection.Tune` → `Connection.Tune-Ok` và tính giá trị giới hạn hiệu lực.
2. Giải thích vì sao thông điệp 300 KiB có thể gửi qua connection với `frame_max = 64 KiB`.
3. Phân biệt channel limit **mỗi connection** và quota channel **tổng cộng của user/node**.
4. Cấu hình và đọc lại các giá trị đã thương lượng bằng RabbitMQ Java client.
5. Phát hiện, phân loại và khắc phục các lỗi do frame, channel và giới hạn tài nguyên.

> **Phạm vi giao thức:** `channel_max` và cấu trúc channel trong bài này là của **AMQP 0-9-1**. AMQP 1.0 sử dụng session/link với các giới hạn riêng; không suy diễn nguyên xi cấu hình AMQP 0-9-1 sang MQTT, STOMP hay RabbitMQ Stream Protocol.

## 1. Đặt các giới hạn đúng vị trí trong kiến trúc

Một TCP connection có thể chứa nhiều AMQP channel. Mỗi channel thực hiện các thao tác như khai báo queue, publish, consume, ack; mọi channel trong cùng connection chia sẻ một socket tới broker.

```mermaid
flowchart LR
    subgraph APP["Ứng dụng Java / Spring AMQP"]
      A["Publisher<br/>channel 1"]
      B["Consumer A<br/>channel 2"]
      C["Consumer B<br/>channel 3"]
    end
    subgraph CONN["Một TCP/TLS connection"]
      F["Các AMQP frame<br/>frame_max áp dụng từng frame"]
      N["Channel ID<br/>channel_max giới hạn số kênh"]
    end
    R["RabbitMQ node<br/>quota user / node / vhost<br/>RAM, sockets, disk"]
    A --> F
    B <--> F
    C <--> F
    F <--> N
    N <--> R
```

| Cấu hình | Phạm vi | Câu hỏi mà nó trả lời |
| --- | --- | --- |
| `frame_max` | Mỗi **AMQP frame** trên connection | Một frame có thể lớn đến bao nhiêu byte? |
| `channel_max` (giá trị đã thương lượng) | Mỗi **AMQP 0-9-1 connection** | Có thể mở tối đa bao nhiêu channel có số hiệu hợp lệ? |
| `max_channels_per_connection` (server) | Mỗi connection mới | Broker cho phép thương lượng tối đa bao nhiêu channel? |
| `channel_max_per_node` | Một RabbitMQ node | Tổng số channel trên node được phép là bao nhiêu? |
| User `max-channels` | Tất cả connection của **một user** | User này có thể giữ tối đa bao nhiêu channel trên toàn bộ connection? |
| `max_connections`, giới hạn theo user/vhost | Node, user hoặc vhost tùy cấu hình | Có thể tạo bao nhiêu connection? |
| `max_message_size` | Kích thước thông điệp được broker chấp nhận | Toàn bộ message có thể lớn đến bao nhiêu byte? |
| `basic.qos` / prefetch | Delivery của consumer theo ngữ nghĩa AMQP và cấu hình broker | Broker được để bao nhiêu delivery chưa ack ở phía consumer? |

**Không có quan hệ một channel = một queue hoặc một frame = một message.** Một channel có thể thao tác với nhiều queue và một message có thể đi qua nhiều frame. Vì vậy tăng `channel_max` không đồng nghĩa tăng tốc độ xử lý message; tăng `frame_max` cũng không có nghĩa broker nhận message lớn hơn `max_message_size`.

## 2. RabbitMQ thương lượng tham số ở bước nào?

`frame_max`, `channel_max` và `heartbeat` được thương lượng **khi mở connection**, sau phần khai báo giao thức và xác thực AMQP, trước khi client bắt đầu mở channel để làm việc.

```mermaid
sequenceDiagram
    participant C as RabbitMQ Java client
    participant S as RabbitMQ broker
    C->>S: TCP/TLS, AMQP protocol header
    S-->>C: Connection.Start
    C->>S: Connection.Start-Ok (xác thực)
    S-->>C: Connection.Tune (channel_max, frame_max, heartbeat)
    Note over C,S: Client tính giới hạn chấp nhận được
    C->>S: Connection.Tune-Ok (giá trị đã chọn)
    C->>S: Connection.Open (vhost)
    S-->>C: Connection.Open-Ok
    C->>S: Channel.Open (channel 1)
    S-->>C: Channel.Open-Ok
    C->>S: Basic.Publish / Basic.Consume / Basic.Ack
```

### Ai quyết định giá trị cuối cùng?

- **Broker** đưa ra giới hạn nó hỗ trợ trên connection khi gửi `Connection.Tune`.
- **Client** chọn giá trị phù hợp với giới hạn broker và các mức đã yêu cầu trong `ConnectionFactory`, gửi lại qua `Connection.Tune-Ok`.
- **Broker và client** dùng các giá trị đó khi xử lý frame, quản lý channel và heartbeat trên connection đã mở.
- **Client không được tự nâng** giới hạn vượt mức broker đề nghị; trường hợp thông điệp Tune-Ok không hợp lệ có thể khiến thiết lập connection thất bại.

Với `frame_max` và `channel_max`, quy tắc khái quát cho hai giá trị **dương** là **lấy giới hạn nhỏ hơn**. Giá trị `0` ở mức giao thức có nghĩa phía đó **không đưa ra giới hạn cụ thể**; nó không cho phép bỏ qua giới hạn dương của bên còn lại. Trong triển khai thực tế còn có các giới hạn an toàn và tài nguyên của RabbitMQ.

Giới hạn đã thương lượng là thuộc tính của **connection hiện tại**. Nếu bạn đổi `rabbitmq.conf` hoặc yêu cầu của client, cần tạo connection mới để thấy giá trị mới; không có thao tác `setFrameMax` điều chỉnh trực tiếp một connection đang chạy.

### Ví dụ tính `Tune-Ok`

Giả sử broker đề nghị:

```text
Server Connection.Tune:
    channel_max = 64
    frame_max   = 131072 bytes
    heartbeat   = 60 seconds
```

Java client yêu cầu `channel_max = 16`, `frame_max = 65536`, `heartbeat = 30`. Khi hai giới hạn đầu đều dương, giá trị phản hồi dự kiến là:

```text
Client Connection.Tune-Ok:
    channel_max = 16
    frame_max   = 65536 bytes
    heartbeat   = 30 seconds
```

Heartbeat có quy tắc thương lượng riêng; mục tiêu của ví dụ là minh họa hai giới hạn `frame_max` và `channel_max`.

## 3. Hiểu chính xác `frame_max`

### 3.1. Frame là gì?

AMQP 0-9-1 truyền dữ liệu dưới dạng **frame**. Một frame chứa phần header, phần payload (có thể rỗng) và byte đánh dấu kết thúc.

```text
┌─────────── 7 byte header ────────────┬──── payload ────┬─ 1 byte ─┐
│ type (1) │ channel (2) │ size (4)   │ 0..N byte       │ frame-end │
└───────────────────────────────────────┴─────────────────┴───────────┘
            Tổng kích thước frame = 7 + payload_size + 1
```

Ba loại frame thường gặp:

- **Method frame**: `basic.publish`, `basic.deliver`, `basic.ack`, `channel.open`, v.v.
- **Content-header frame**: metadata của nội dung thông điệp, bao gồm các thuộc tính và kích thước body.
- **Content-body frame**: các byte nội dung message; body lớn có thể được chia thành nhiều body frame.

**`frame_max` tính cả 7 byte header và 1 byte frame-end**, không chỉ phần payload. Ví dụ, nếu `frame_max = 65536`, payload tối đa của một body frame theo cấu trúc trên là:

```text
65536 - 7 - 1 = 65528 bytes
```

Với message có **body 300 KiB = 307200 byte**, số **body frame tối thiểu** khi chỉ xét tải trọng:

```text
ceil(307200 / 65528) = 5 body frames
```

Một lần publish vẫn có thêm method frame và content-header frame. Phép chia chỉ mô tả kích thước fragment, không phải con số frame cố định cho mọi giao dịch.

> **Điểm cốt lõi:** `frame_max = 64 KiB` **không có nghĩa** mỗi message chỉ được 64 KiB. Client chia body thành nhiều frame; hạn chế kích thước **toàn message** là một cơ chế khác (`max_message_size`).

### 3.2. Giá trị mặc định và mức tối thiểu

Theo tài liệu giới hạn RabbitMQ hiện hành:

| Tham số broker | Giá trị mặc định tham khảo | Ghi chú |
| --- | --- | --- |
| `frame_max` | `131072` byte (**128 KiB**) | Tài liệu RabbitMQ khuyên giữ mặc định trừ khi có lý do đã đo đạc |
| `initial_frame_max` | `8192` byte | Giới hạn áp dụng trước khi hoàn tất thương lượng |
| `frame_max` tối thiểu client có thể thương lượng với RabbitMQ | `8192` byte | Yêu cầu thấp hơn có thể làm handshake thất bại |
| `max_message_size` | `16777216` byte (**16 MiB**) trong tài liệu hiện hành | Giới hạn kích thước message riêng, có thể thay đổi theo phiên bản/cấu hình |

Giá trị mặc định phụ thuộc **phiên bản RabbitMQ và cấu hình triển khai**. Vì vậy hãy đọc **giá trị đã thương lượng trên connection**, đừng chỉ nhìn client đang yêu cầu gì.

### 3.3. Khi nào nên đổi `frame_max`?

Trong phần lớn ứng dụng, **để mặc định**. Mức frame quá nhỏ có thể làm nhiều frame hơn, tăng chi phí xử lý giao thức, I/O và CPU. Mức quá lớn có thể làm tăng kích thước bộ đệm hoặc chi phí cấp phát và rủi ro khi nhận dữ liệu sai quy cách. Không nên đặt frame lớn chỉ để vận chuyển message rất lớn; thay vào đó, hãy xét kích thước message, `max_message_size`, chi phí lưu queue, và mô hình gửi tham chiếu tới object storage nếu dữ liệu quá lớn.

Nếu cần điều chỉnh cho mục đích đo đạc, hãy bảo đảm giá trị hợp lệ với broker, mở **connection mới** và kiểm tra `getFrameMax()` ở phía client. Những số như `65536` trong bài lab là **ví dụ**, không phải khuyến nghị cấu hình production.

### 3.4. Hiểu giá trị `0`

Trong AMQP 0-9-1, `frame_max = 0` mô tả **không đặt một trần frame cụ thể ở phía khai báo**. Chẳng hạn Java client mặc định yêu cầu frame-max bằng `0`; khi broker đề nghị `131072`, connection vẫn thường thương lượng **131072**. Không hiểu `0` thành “vô hạn ở cả hai phía” hoặc “bỏ kiểm tra kích thước message”. Hãy tránh ép cả hai phía không giới hạn frame; giữ mặc định an toàn thường hợp lý hơn.

## 4. Hiểu chính xác `channel_max`

### 4.1. Channel number và channel 0

Mọi channel AMQP 0-9-1 được định danh bằng một **số hiệu trên một connection**, dùng trong header của frame để broker tách các luồng giao thức logic.

- **Channel 0** dành cho các phương thức thuộc **connection**, không phải channel dùng để publish/consume.
- Với `channel_max = 16`, client được dùng các số hiệu **1 đến 16** trên connection đó.
- Channel number chỉ duy nhất **trong cùng một connection**. Hai connection khác nhau có thể đều có channel 1.
- Khi đóng một channel, số hiệu tương ứng có thể được tái sử dụng trên connection đó sau khi vòng đời cũ kết thúc.
- `channel_max` nói về **giới hạn đồng thời**, không phải tổng số channel đã từng tạo từ lúc ứng dụng khởi động.

RabbitMQ dùng cấu hình broker `max_channels_per_connection` để đề nghị trần channel trên từng connection (`channel_max` là tên alias tương thích). Giá trị mặc định được tài liệu RabbitMQ nêu là **2047**, trong khi các mức **16–128** thường phù hợp để bắt đầu đặt guardrail cho nhiều ứng dụng; con số thực tế phải dựa vào concurrency và framework.

### 4.2. Tính giá trị channel đã thương lượng

| Broker đề nghị | Client yêu cầu | `channel_max` hiệu lực | Diễn giải |
| ---: | ---: | ---: | --- |
| 2047 | 16 | **16** | Client tự chọn mức thấp để kiểm soát tài nguyên |
| 32 | 128 | **32** | Client không thể nâng vượt trần broker |
| 64 | 64 | **64** | Hai phía thống nhất |
| 64 | 0 | **64** | `0` ở client là không áp thêm trần, vẫn chịu trần broker |
| 0 | 16 | **16** | Broker không đề nghị trần giao thức, client vẫn giới hạn |
| 0 | 0 | Không có trần được khai báo bằng hai trường này | Vẫn có giới hạn giao thức, bộ nhớ, hệ điều hành và quota khác |

Mã channel number của AMQP 0-9-1 là số 16 bit không dấu; dù một phía dùng `0` để chỉ không giới hạn, điều đó **không có nghĩa có thể mở vô hạn channel thực tế**.

**Quá giới hạn thì sao?** Nếu client cố mở quá số lượng channel đã thương lượng bằng frame giao thức không hợp lệ, broker có thể đóng **connection** với lỗi nghiêm trọng. RabbitMQ Java client thông thường tự quản lý số hiệu channel và `createChannel()` có thể trả về `null` nếu không còn channel khả dụng; ứng dụng cần xử lý trường hợp này thay vì giả định luôn mở được.

### 4.3. Vì sao không tăng lên hàng nghìn tùy ý?

Mỗi channel tuy nhẹ hơn TCP connection nhưng vẫn dùng **RAM và trạng thái trên client/broker**, cũng như một số tiến trình Erlang trên broker. Mở channel liên tục cho từng message có thể làm tăng số lần round trip và tạo **channel churn**. Không đóng channel, hoặc channel bị đóng do lỗi nhưng ứng dụng tạo thêm vô hạn, có thể gây **channel leak**.

Một thiết kế đơn giản thường giữ vài channel lâu dài hoặc dùng cache/pool; ứng dụng có nhiều thread/consumer nên có cách cấp channel độc lập, được giới hạn và đo đạc. Với Java client, **không chia sẻ tùy ý một `Channel` cho nhiều thread publish đồng thời** vì có thể làm frame bị xen kẽ không an toàn và ảnh hưởng publisher confirms.

## 5. Thương lượng không thay thế các giới hạn tài nguyên

Hãy hình dung toàn bộ hệ thống có nhiều lớp kiểm soát:

```mermaid
flowchart TD
    L["Ứng dụng yêu cầu<br/>requestedChannelMax / requestedFrameMax"]
    T["Connection.Tune-Ok<br/>giới hạn trên mỗi connection"]
    U["User quotas<br/>max-connections, max-channels"]
    V["Vhost / node quotas<br/>max_connections, channel_max_per_node"]
    R["Tài nguyên thực<br/>RAM, file descriptors, CPU, disk"]
    M["Khả năng tải của consumer và queue<br/>prefetch, TTL, max-length, max_message_size"]
    L --> T --> U --> V --> R --> M
```

### 5.1. Giới hạn theo connection, user và node

| Cơ chế | Công dụng | Ví dụ |
| --- | --- | --- |
| `max_channels_per_connection` | Trần channel trên **một connection** trước khi thương lượng với client | 32 channel/connection |
| `channel_max_per_node` | Trần **tổng channel trên một node** | 2000 channel/node |
| User `max-channels` | Trần **tổng channel của user qua mọi connection** | `app_user`: 100 channel |
| User `max-connections` | Trần connection của user | `app_user`: 20 connection |
| Vhost `max-connections` | Trần connection trong một vhost | `/orders`: 80 connection |
| `max_connections` | Trần connection AMQP tại node | 300 connection/node |
| `consumer_max_per_channel` | Trần consumer đăng ký trên mỗi channel | 10 consumer/channel |

**Ví dụ tính quota:** Broker đặt `max_channels_per_connection = 16`. User `app_user` có quota `max-channels = 40`, đang sở hữu 32 channel qua hai connection khác. Khi user mở connection thứ ba với giới hạn thương lượng 16, kết nối đó **không mặc nhiên được mở đủ 16 channel**: chỉ còn **8 slot** theo quota user, ngay cả khi `getChannelMax()` trả về 16. Nếu có thêm quota toàn node, tài nguyên còn khả dụng có thể thấp hơn nữa.

`channel_max` được báo trên một connection là **trần giao thức đã thương lượng**, không phải số slot channel hiện còn theo mọi quota. Số lượng thực dùng được còn phụ thuộc các connection khác, giới hạn broker và trạng thái hệ thống.

### 5.2. RAM, socket và áp lực tài nguyên

- **Connection** tiêu thụ socket/file descriptor, TCP buffers và trạng thái broker. Tạo connection cho từng message làm tăng chi phí handshake và connection churn.
- **Channel** tiêu thụ RAM/trạng thái xử lý; số channel tăng có thể khiến broker tốn thêm tiến trình và bộ nhớ.
- **Queue và message backlog** tiêu thụ bộ nhớ/đĩa; `frame_max` nhỏ không ngăn ứng dụng đẩy hàng triệu message vào queue.
- **Memory alarm hoặc disk alarm** có thể làm RabbitMQ chặn các connection đang publish và áp dụng backpressure. Hệ thống phải xử lý block, timeout, publisher confirms và khả năng reconnect; không coi đây là lỗi do `frame_max`.
- **Prefetch** giới hạn lượng delivery chưa ack được chuyển tới consumer; nó kiểm soát tải xử lý chứ không tăng số channel hoặc kích thước frame.

Một số triển khai tách **publisher connection** và **consumer connection** để hoạt động publish bị block bởi resource alarm ít ảnh hưởng tới luồng consume. Đây là quyết định dựa trên kiến trúc và mức độ cách ly cần thiết.

### 5.3. Tài nguyên cho hệ thống tin cậy

Dù frame/channel đã cấu hình đúng, một hệ thống bất đồng bộ vẫn cần:

- **Publisher confirms** để biết broker đã xử lý publish theo ngữ nghĩa xác nhận; không đồng nghĩa consumer đã hoàn tất nghiệp vụ.
- **Consumer acknowledgements** sau khi nghiệp vụ được lưu an toàn; consumer cần chịu được redelivery/trùng lặp.
- **Retry có giới hạn và dead-letter** để cách ly message lỗi, tránh requeue vô hạn.
- **Quorum queues** khi cần cơ chế nhân bản theo quorum; giới hạn channel không thay thế nhân bản, backup hoặc vận hành cụm.
- **Xác thực, TLS, quyền vhost, quota theo user** để phân tách workload và ngăn một ứng dụng dùng quá nhiều tài nguyên.

## 6. Cấu hình phía broker: `rabbitmq.conf`

Ví dụ cấu hình minh họa trên một node RabbitMQ:

```ini
# Số channel đồng thời tối đa được broker cho phép trên mỗi AMQP 0-9-1 connection.
max_channels_per_connection = 32

# Mặc định RabbitMQ: 128 KiB/frame. Thông thường không cần chỉnh.
frame_max = 131072

# Tùy chọn: bảo vệ tổng tài nguyên node.
channel_max_per_node = 2000
max_connections = 300

# Tùy chọn: tránh một channel tạo quá nhiều consumer.
consumer_max_per_channel = 10
```

Đây là **cấu hình ví dụ**, không phải bộ số áp dụng cho mọi máy. Node có ít RAM hoặc nhiều consumer cần ngân sách khác; framework có thể sử dụng nhiều channel ẩn cho listener, declaration, publisher và confirms. Hãy thử trên môi trường kiểm soát trước khi đưa ra production.

Khi nâng hoặc hạ `max_channels_per_connection`, **connection hiện có vẫn sử dụng giới hạn đã thương lượng của nó**; các connection được thiết lập lại mới nhìn thấy thiết lập khác. Với cụm RabbitMQ, mỗi node có cấu hình riêng; triển khai nhất quán trên các node mà client có thể kết nối.

### Quota của user và vhost

Quản trị viên có thể áp thêm quota theo user, độc lập với tham số trong `Connection.Tune`:

```bash
# Ví dụ giới hạn tài nguyên của một user ứng dụng.
rabbitmqctl set_user_limits app_user '{"max-connections":20,"max-channels":100}'

# Xem giới hạn user đã cấu hình.
rabbitmqctl list_user_limits app_user
```

`max-channels` ở đây là **tổng channel trên tất cả connection của user**, không phải 100 channel **cho mỗi connection**. Các lệnh `set_user_limits` làm thay đổi quyền sử dụng tài nguyên của user, vì vậy chỉ thực hiện khi có quyền và đã tính ngân sách cho các ứng dụng dùng chung tài khoản.

Đối với vhost có nhiều ứng dụng, có thể đặt giới hạn connection theo vhost bằng `set_vhost_limits`; nhưng vhost limit **không tự biến thành channel_max trên từng connection**.

## 7. Java client: cấu hình yêu cầu và đọc giá trị thực tế

Ví dụ sử dụng thư viện **RabbitMQ Java client** (artifact Maven `com.rabbitmq:amqp-client`). Giả định đã có broker ở `localhost:5672` và tài khoản được phép kết nối. Các biến môi trường `RABBITMQ_USER` và `RABBITMQ_PASSWORD` được dùng nếu đã thiết lập; `guest/guest` chỉ dành cho lab chạy loopback với cấu hình broker cho phép.

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.MessageProperties;

import java.io.IOException;
import java.util.Arrays;
import java.util.concurrent.TimeoutException;

public class TuningDemo {
    public static void main(String[] args) throws IOException, TimeoutException {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setUsername(System.getenv().getOrDefault("RABBITMQ_USER", "guest"));
        factory.setPassword(System.getenv().getOrDefault("RABBITMQ_PASSWORD", "guest"));

        // YÊU CẦU từ client; broker có thể đề nghị giới hạn thấp hơn.
        factory.setRequestedChannelMax(8);
        factory.setRequestedFrameMax(65_536);
        factory.setRequestedHeartbeat(30);

        // Giữ connection lâu dài trong ứng dụng thật.
        try (Connection connection = factory.newConnection("tuning-demo")) {
            System.out.println("Requested channel_max = "
                    + factory.getRequestedChannelMax());
            System.out.println("Negotiated channel_max = "
                    + connection.getChannelMax());
            System.out.println("Requested frame_max = "
                    + factory.getRequestedFrameMax());
            System.out.println("Negotiated frame_max = "
                    + connection.getFrameMax());
            System.out.println("Negotiated heartbeat = "
                    + connection.getHeartbeat());

            // Hai channel trên cùng một connection TCP.
            try (Channel declaration = connection.createChannel();
                 Channel publisher = connection.createChannel()) {
                if (declaration == null || publisher == null) {
                    throw new IllegalStateException("No channel is available");
                }

                declaration.queueDeclare(
                        "tuning.demo.q", true, false, false, null);

                // Body 300 KiB lớn hơn frame_max 64 KiB.
                // Java client tự chia body thành nhiều AMQP content-body frames.
                byte[] payload = new byte[300 * 1024];
                Arrays.fill(payload, (byte) 'A');

                publisher.confirmSelect();
                publisher.basicPublish(
                        "", "tuning.demo.q",
                        MessageProperties.PERSISTENT_BASIC, payload);
                publisher.waitForConfirmsOrDie(5_000);
                System.out.println("Publish confirmed, bytes=" + payload.length);
            }
        }
    }
}
```

**Kết quả mong đợi nếu broker cho phép mức yêu cầu của client:**

```text
Requested channel_max = 8
Negotiated channel_max = 8
Requested frame_max = 65536
Negotiated frame_max = 65536
Negotiated heartbeat = 30
Publish confirmed, bytes=307200
```

Nếu broker đặt `max_channels_per_connection = 4`, giá trị `getChannelMax()` sẽ không vượt 4. Nếu broker giới hạn frame nhỏ hơn 65536 nhưng vẫn hợp lệ, `getFrameMax()` phản ánh giá trị nhỏ hơn. **Không hard-code** kết quả ở trên thành kỳ vọng tuyệt đối cho mọi môi trường.

Ví dụ xác thực được rằng body 300 KiB có thể được publish qua connection với `frame_max` nhỏ hơn kích thước body. Nó **không** chứng minh message đã được consumer xử lý: publisher confirm chỉ xác nhận phía broker; consumer phải ack sau xử lý nghiệp vụ.

**Một lưu ý khi mở channel:** `Connection#createChannel()` có thể trả về `null` nếu Java client không cấp được số hiệu channel (ví dụ hết slot theo giới hạn đã thương lượng). Không được dùng giá trị trả về chưa kiểm tra trong code có khả năng mở số lượng lớn channel. Trong ứng dụng thật, hãy dùng pool/cache hoặc cơ chế cấp phát giới hạn theo tải.

### 7.1. Quan sát trực tiếp trên RabbitMQ

Trong lúc chương trình đang giữ connection, quản trị viên có thể chạy:

```bash
rabbitmqctl list_connections name user vhost channels channel_max frame_max state
rabbitmqctl list_channels connection number user consumer_count messages_unacknowledged
```

Nếu dùng Docker Compose với service `rabbitmq`, đặt trước bằng `docker compose exec rabbitmq`:

```bash
docker compose exec rabbitmq rabbitmqctl list_connections name user vhost channels channel_max frame_max state
```

Bảng `list_connections` hiển thị **giới hạn đã thương lượng cho từng connection** và số channel đang mở. `list_channels` giúp truy nguyên channel theo connection và kiểm tra số consumer/unacked. Management UI cũng cung cấp các mục **Connections**, **Channels** và thống kê tốc độ mở/đóng channel.

> Demo rất ngắn có thể kết thúc trước khi bạn mở công cụ quan sát: dùng ứng dụng listener chạy lâu hoặc dừng ở điểm breakpoint trong môi trường lab. Không sửa code để mở hàng nghìn channel rồi để quên trong production.

### 7.2. Thử nghiệm so sánh có kiểm soát

Bạn có thể thay giá trị `factory.setRequestedChannelMax(8)` thành `4` hoặc `16`, mở **connection mới** và so sánh `getChannelMax()`. Làm tương tự với `factory.setRequestedFrameMax(65536)` thành `131072`.

Bảng ghi nhận mẫu (dữ liệu minh họa, giả định broker dùng `max_channels_per_connection=32` và `frame_max=131072`):

| Thử nghiệm | Client yêu cầu channel | Client yêu cầu frame (byte) | Giá trị dự kiến sau thương lượng |
| --- | ---: | ---: | --- |
| A | 8 | 65536 | channel=8, frame=65536 |
| B | 64 | 65536 | channel=32, frame=65536 |
| C | 8 | 0 | channel=8, frame=131072 |
| D | 8 | 131072 | channel=8, frame=131072 |

Các con số trên **không chứng minh tài nguyên đủ** để mở hết channel hay giữ queue/backlog lớn; chúng chỉ mô tả giới hạn giao thức sau thương lượng. Kiểm tra quota user/node và tài nguyên thực tế khi đánh giá tải.

## 8. Spring AMQP: phân biệt giới hạn broker với cache channel

Spring AMQP thường sử dụng `CachingConnectionFactory` để quản lý connection và tái sử dụng channel cho `RabbitTemplate` và listener container. Tùy phiên bản Spring Boot, cấu hình có thể gồm:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    cache:
      channel:
        size: 8
        checkout-timeout: 2s
    listener:
      simple:
        prefetch: 10
        concurrency: 2
        max-concurrency: 4
```

**Phân biệt ba lớp:**

1. **`channel_max` đã thương lượng**: broker/client quyết định trần channel trong một connection AMQP; xem bằng `getChannelMax()` hoặc `rabbitmqctl list_connections`.
2. **Spring `channel cache size`**: số channel được giữ lại trong cache sau khi dùng xong; nếu **checkout timeout bằng 0**, bản thân giá trị này **không phải trần channel tuyệt đối**. Khi **checkout timeout dương**, kích thước cache còn trở thành giới hạn số channel có thể được mượn/tạo cho mỗi connection theo cơ chế của `CachingConnectionFactory`.
3. **Consumer concurrency và prefetch**: số listener làm việc song song và số delivery chưa ack; các giá trị này không chỉnh trực tiếp `frame_max` hay giới hạn channel đã thương lượng.

Ví dụ: broker cho phép 32 channel trên connection, Spring giới hạn tối đa 8 channel được checkout với timeout dương. Ứng dụng có thể gặp **`AmqpTimeoutException` khi không mượn được channel trong thời gian chờ**, dù giới hạn AMQP bên dưới vẫn là 32. Ngược lại, nếu channel cache không có giới hạn checkout, ứng dụng có thể mở nhiều channel tới gần trần broker nếu tải tăng.

Hãy theo dõi số channel thực tế, cache high-water mark, publisher confirms và listener concurrency trước khi thay đổi cấu hình. Với ứng dụng có nhiều publish đồng thời, phân bổ channel đúng cách giúp tránh lỗi khi chia sẻ một `Channel` Java giữa nhiều thread.

## 9. Chẩn đoán sự cố theo triệu chứng

| Triệu chứng | Nguyên nhân khả dĩ | Cách kiểm tra và xử lý |
| --- | --- | --- |
| Handshake thất bại sau khi hạ `frame_max` quá thấp | Client yêu cầu giá trị dưới mức RabbitMQ hỗ trợ hoặc cấu hình giữa hai phía không hợp lệ | Kiểm tra log kết nối, yêu cầu frame và giới hạn tối thiểu; giữ mặc định nếu không có nhu cầu rõ ràng |
| Connection mở được nhưng `getFrameMax()` khác client yêu cầu | Broker có giới hạn thấp hơn, hoặc client `0` và nhận mức broker đề nghị | Đối chiếu `Connection.Tune`, `rabbitmq.conf` và `list_connections` |
| Không mở thêm được channel trên một connection | Hết số hiệu theo `channel_max`, hoặc quota/tài nguyên broker bị giới hạn | Xem `getChannelMax()`, số channel đang mở, user/node quotas; đóng/trả channel đúng cách |
| Broker đóng connection vì quá nhiều channel | Client vượt giới hạn đã thương lượng ở mức giao thức | Xem log broker về `not_allowed`/channel limit; sửa logic tạo channel và guardrail |
| Số channel tăng liên tục mà không giảm | Channel leak hoặc consumer/channel không được giải phóng | Quan sát `list_channels`, số channel theo connection và code close/cache |
| Số channel mở/đóng mỗi giây rất lớn | Channel churn do tạo channel cho từng message hoặc lỗi lặp | Dùng channel sống lâu, cache/pool và sửa nguyên nhân channel exception |
| Spring báo `AmqpTimeoutException` khi lấy channel | Cache checkout timeout dương và hết slot được phép mượn | So sánh cache size với concurrency, thời gian giữ channel và giới hạn AMQP |
| Message lớn bị từ chối dù `frame_max` đã tăng | Message vượt `max_message_size` hoặc giới hạn/phân quyền khác | Kiểm tra toàn bộ body, broker `max_message_size`, payload và log |
| Publish bị chậm/block khi backlog lớn | Memory/disk alarms, flow control, consumer xử lý chậm | Xem state của connection, RAM/disk, queue ready/unacked, confirm latency; xử lý backpressure |
| Lỗi frame sau khi dùng chung channel nhiều thread | Java client publish đồng thời trên cùng channel gây xen kẽ frame không an toàn | Cấp channel riêng/đồng bộ hóa phù hợp, kiểm tra client log và broker log |
| Đã sửa `rabbitmq.conf` nhưng connection vẫn báo giá trị cũ | Connection đã thương lượng từ trước khi đổi cấu hình | Kiểm tra cấu hình mới đã nạp; kết nối lại client có kiểm soát và đo lại |

### Quy trình xử lý ngắn

1. **Xác định phạm vi:** lỗi lúc handshake, lúc mở channel, lúc publish body lớn hay lúc consumer chịu tải.
2. **Đọc giá trị đã thương lượng:** `Connection#getFrameMax()`, `Connection#getChannelMax()` hoặc `rabbitmqctl list_connections`.
3. **Kiểm tra quota:** `max_channels_per_connection`, `channel_max_per_node`, user limits và hạn mức connection/vhost.
4. **Kiểm tra dấu hiệu tải:** channel count/churn, RAM, file descriptors, memory/disk alarms, queue backlog, unacked và confirm latency.
5. **Sửa ở đúng lớp:** chỉnh kích thước frame khi thực sự cần; quản lý vòng đời channel, cache và concurrency; giảm backlog, tối ưu consumer hoặc phân tách connection nếu cần.
6. **Mở connection mới và đo lại:** thay đổi handshake parameter không tự cập nhật trên connection đang chạy.

Không áp dụng biện pháp “tăng mọi limit” để chữa mọi lỗi. Tăng quota khi ứng dụng đang leak channel chỉ đẩy thời điểm cạn tài nguyên ra xa hơn.

## 10. Bài tập tình huống

### Tình huống A: yêu cầu vượt trần broker

Broker đặt `max_channels_per_connection = 32`, Java client `setRequestedChannelMax(128)`.

**Câu hỏi:** Giá trị `getChannelMax()` dự kiến là bao nhiêu? Client có thể đòi 128 channel bằng cách tiếp tục gọi `createChannel()` không?

**Giải đáp:** Trần đã thương lượng là **32**. Client không được vượt trần broker. Java client không thể hợp lệ mở số hiệu channel ngoài giới hạn; ứng dụng cần quản lý số channel hoặc tạo thêm connection nếu kiến trúc/tài nguyên cho phép.

### Tình huống B: thông điệp 300 KiB qua frame 64 KiB

Client `getFrameMax() = 65536`, publish body 300 KiB.

**Câu hỏi:** Message chắc chắn bị từ chối vì `300 > 64` không?

**Giải đáp:** **Không.** Body được chia thành nhiều content-body frame; tối thiểu năm body frame với tính toán payload của ví dụ. Message vẫn phải đáp ứng `max_message_size` và các giới hạn khác.

### Tình huống C: user còn ít channel toàn cục

Một user có `max-channels = 40`, đang dùng 37 channel trên nhiều connection. Connection mới có `getChannelMax() = 16`.

**Câu hỏi:** Connection mới có thể chắc chắn mở thêm 16 channel không?

**Giải đáp:** **Không.** Quota user chỉ còn ba channel tổng cộng trước khi chạm mức 40 (nếu không có channel nào được đóng); `channel_max = 16` chỉ là trần của riêng connection.

### Tình huống D: thay cấu hình khi ứng dụng đang chạy

Bạn nâng `max_channels_per_connection` từ 16 lên 64 trên broker nhưng Java service lâu dài vẫn in `getChannelMax() = 16`.

**Câu hỏi:** Điều gì đang xảy ra?

**Giải đáp:** Connection đó đã thương lượng 16 khi được mở (hoặc client chủ động yêu cầu 16). Kiểm tra cả giới hạn client, xác nhận broker đã nạp cấu hình và **mở connection mới** để thương lượng lại.

### Tình huống E: Spring cache bị đầy

Spring `cache.channel.size=8`, `checkout-timeout=2s`; broker cho phép 64 channel/connection. Khi có nhiều tác vụ, một lệnh publish bị `AmqpTimeoutException`.

**Câu hỏi:** Vì sao vẫn hết channel trong Spring?

**Giải đáp:** Khi checkout timeout dương, Spring đặt giới hạn mượn/tạo channel theo cache size; hiện có tám slot đang được giữ. Cần xem thời gian giữ channel, concurrency và cấu hình cache; nâng broker `channel_max` không tự giải quyết giới hạn Spring.

## 11. Những nguyên tắc cần nhớ

- **`frame_max` áp dụng cho frame, không phải message**; message body có thể được chia thành nhiều frame.
- **`channel_max` áp dụng cho từng connection**, channel 0 dành cho connection, không dùng publish/consume.
- **Giá trị client yêu cầu chưa chắc là giá trị hiệu lực**; kiểm tra kết quả thương lượng trên connection.
- **Giới hạn mỗi connection khác quota theo user/node/vhost**; còn phải xét bộ nhớ, socket, file descriptors và nhu cầu concurrency.
- **Mức mặc định của RabbitMQ thường đủ tốt**, nhất là với `frame_max`. Với channel, đặt guardrail vừa đủ và quan sát channel leak/churn.
- **Java/Spring AMQP cần tái sử dụng channel an toàn**, phân biệt cache và limit, quản lý publisher confirms/consumer acks độc lập với giới hạn kết nối.
- **Thay đổi broker configuration cần đánh giá tác động**, rồi thử lại trên connection mới và theo dõi metrics.

### Tài liệu tham khảo

- [RabbitMQ — Channels](https://www.rabbitmq.com/docs/channels)
- [RabbitMQ — Connections](https://www.rabbitmq.com/docs/connections)
- [RabbitMQ — Limits and Timeouts](https://www.rabbitmq.com/docs/limits)
- [RabbitMQ — Per-user Resource Limits](https://www.rabbitmq.com/docs/user-limits)
- [RabbitMQ — Memory and Disk Alarms](https://www.rabbitmq.com/docs/alarms)
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [RabbitMQ Java client — ConnectionFactory API](https://rabbitmq.github.io/rabbitmq-java-client/api/current/com/rabbitmq/client/ConnectionFactory.html)
- [RabbitMQ Java client — Connection API](https://rabbitmq.github.io/rabbitmq-java-client/api/current/com/rabbitmq/client/Connection.html)
- [Spring AMQP — Connection and Resource Management](https://docs.spring.io/spring-amqp/reference/amqp/connections.html)
