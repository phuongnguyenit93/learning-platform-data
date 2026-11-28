# Upstream, policy và quản lý liên kết Federation trong RabbitMQ

## Mục tiêu bài học

Khi hai hệ thống dùng những RabbitMQ broker hoặc cluster độc lập, chúng có thể cần trao đổi luồng sự kiện mà không hợp nhất thành một cluster. Chẳng hạn, cụm xử lý đơn hàng tại vùng **East** phát sự kiện, còn cụm **West** cần nhận một phần sự kiện để cập nhật hệ thống báo cáo. RabbitMQ **Federation** cung cấp các liên kết AMQP bất đồng bộ giữa những broker/cluster như vậy và có khả năng kết nối lại khi mạng gián đoạn.

Trong chương **Kết nối nhiều hệ thống** của module RabbitMQ, bài học này tập trung vào **khai báo upstream, chọn tài nguyên bằng policy và quản lý federation links**. Sau khi học, bạn có thể:

1. Giải thích đúng vai trò **upstream**, **downstream**, **upstream set**, **policy** và **federation link**.
2. Phân biệt **exchange federation** với **queue federation**, tránh nhầm “sao chép luồng sự kiện” với “di chuyển message theo nơi có consumer”.
3. Cấu hình upstream và policy theo **virtual host** bằng CLI, kiểm tra link bằng Management UI, CLI và HTTP API.
4. Tùy chỉnh `ack-mode`, `prefetch-count`, `reconnect-delay`, các tham số dành riêng cho exchange; lựa chọn chính sách kết nối an toàn qua TLS.
5. Xử lý tình huống link không tạo, link bị shutdown, định tuyến sai, duplicate message và thay đổi upstream mà không làm mất backlog ngoài dự kiến.

> **Bối cảnh:** Hệ thống dùng exchange, queue, binding và routing; publisher/consumer được xây dựng bằng Java Client hoặc Spring AMQP. Ví dụ sử dụng RabbitMQ 4.x và Bash trên môi trường thử nghiệm có hai cluster. Cấu hình, quyền truy cập và chi tiết TLS phải được kiểm tra theo phiên bản RabbitMQ/Erlang thực tế.

## 1. Mô hình Federation: kết nối các hệ thống RabbitMQ độc lập

Federation dùng **AMQP 0-9-1 links** để đưa message từ một điểm nguồn sang broker khác. Các broker không cần thuộc cùng cluster, không cần cùng cấu hình người dùng/vhost, và có thể ở những vùng mạng hoặc môi trường quản trị khác nhau.

```text
                    VÙNG EAST                               VÙNG WEST
                RabbitMQ cluster A                      RabbitMQ cluster B
                 (UPSTREAM)                              (DOWNSTREAM)

Publisher Java/Spring -----> exchange                      exchange
                              federated.orders.events      federated.orders.events
                                   |                             |
                                   |     Federation link         |  binding: orders.created
                                   +============================>+------> queue
                              (upstream buffer)                           west.orders.projector.q
                                                                                 |
                                                                         West consumer

                                     Chiều message: EAST → WEST
                         Upstream + policy + link được cấu hình tại WEST
```

**Downstream** là phía chủ động cấu hình federation: nó khai báo upstream kết nối tới đâu, tài nguyên nào sẽ liên kết và khởi động link. **Upstream** là phía được link truy cập để lấy message. Một broker có thể vừa là upstream trong một luồng, vừa là downstream trong luồng khác; thuật ngữ mô tả **quan hệ của từng link**, không phải vai trò cố định của máy chủ.

Federation khác với RabbitMQ clustering:

| Đặc điểm | RabbitMQ cluster | RabbitMQ Federation |
| --- | --- | --- |
| Quan hệ giữa broker | Các node thuộc cùng cluster | Broker/cluster **độc lập** kết nối qua AMQP |
| Metadata vhost/exchange/queue/user | Quản lý trong cùng cluster | Không tự đồng bộ toàn bộ metadata giữa hai hệ thống |
| Mục đích | Chia sẻ topology, quản trị và hỗ trợ replica trong cluster | Sao chép luồng exchange hoặc di chuyển message queue giữa các hệ thống |
| Khi mất kết nối mạng | Có thể xảy ra network partition, ảnh hưởng quorum/cluster | Link có thể tạm ngắt và thử kết nối lại; các broker tiếp tục hoạt động độc lập |
| Khả năng chịu lỗi | Theo loại queue/stream và số replica | Theo semantics của từng federation link và tài nguyên nguồn/đích |
| Tránh dữ liệu trùng | Vẫn phải xử lý ở ứng dụng khi redelivery | Cần idempotency, đặc biệt khi link reconnect hoặc topology có nhiều đường |

Federation **không** mặc định làm disaster recovery tức thì cho toàn bộ cluster và **không** bảo đảm message được chuyển theo mô hình exactly once. Exchange federation chỉ truyền những message phù hợp với binding/routing quan tâm; queue federation hướng tới chuyển message phục vụ consumer tại nơi cần.

## 2. Bốn thành phần cốt lõi: upstream → upstream set → policy → link

| Thành phần | Định nghĩa | Ví dụ | Khi nào có tác dụng? |
| --- | --- | --- | --- |
| **Upstream** | Runtime parameter mô tả endpoint AMQP nguồn và các tham số link | `east-orders`: URI, `ack-mode`, `reconnect-delay` | Khi được một policy/upstream set tham chiếu |
| **Upstream set** | Nhóm gồm một hoặc nhiều upstream, cũng được lưu dưới dạng runtime parameter | `regional-sources` chứa `east-orders`, `central-orders` | Khi policy chọn `federation-upstream-set` tương ứng |
| **Policy** | Quy tắc trong vhost, chọn exchange hoặc queue theo regex và nối chúng với upstream/upstream set | `federate-orders` khớp `^federated\.orders\.events$` | Khi tài nguyên thật tồn tại, regex khớp và policy đang có hiệu lực |
| **Federation link** | Tiến trình/kết nối thực tế dùng AMQP để trao đổi message với upstream | Link của exchange `federated.orders.events` tới `east-orders` | Khi đủ upstream + policy + tài nguyên + khả năng kết nối và quyền truy cập |

Vì **upstream** và **policy** là metadata theo **virtual host**, nếu cấu hình upstream trong vhost `orders-prod` thì policy trong vhost `billing-prod` không tự nhìn thấy nó. Đối với một downstream cluster, runtime parameters/policies được chia sẻ trong phạm vi cluster qua metadata, nhưng plugin Federation phải được kích hoạt trên các node phù hợp.

Một sai lầm rất phổ biến là chỉ tạo upstream và kỳ vọng message chảy ngay. **Chỉ khai báo upstream không khởi động federation link**: phải có policy hiệu lực trên một exchange/queue thực sự tồn tại.

### 2.1. Upstream set ngầm định `all`

RabbitMQ có sẵn upstream set tên `all` trong mỗi vhost. Nó bao gồm **tất cả upstream được khai báo trong vhost ấy**:

```json
{"federation-upstream-set":"all"}
```

Cách này thuận tiện cho lab và hệ thống đơn giản. Với production, khi bổ sung một upstream mới, policy dùng `all` sẽ có thể tạo thêm links cho mọi resource khớp policy. Nếu muốn kiểm soát nguồn nào tham gia từng luồng, nên tham chiếu upstream cụ thể hoặc **upstream set có tên rõ ràng**.

### 2.2. Không trộn hai khóa trong cùng policy

Hai cách chọn nguồn là **loại trừ nhau**:

```json
{"federation-upstream":"east-orders"}
```

hoặc:

```json
{"federation-upstream-set":"regional-sources"}
```

Không đặt đồng thời `federation-upstream` và `federation-upstream-set` trong cùng một policy. Việc nhiều policy cùng khớp tài nguyên cũng không khiến RabbitMQ hợp nhất các định nghĩa: **policy có priority cao nhất thắng**; nếu priority bằng nhau, kết quả chọn không xác định.

## 3. Chọn exchange federation hay queue federation

### 3.1. Exchange federation: sao chép một luồng message theo binding

Exchange federation đưa những message đi qua **upstream exchange** đến một **downstream exchange**. Downstream exchange định tuyến message tới các queue cục bộ theo binding của chính downstream. Federation cố gắng truyền thông tin binding phù hợp từ downstream lên upstream để chỉ lấy message đang được downstream quan tâm.

```text
East publisher ---> East exchange: federated.orders.events
                            |
                   [internal upstream queue]
                            |
                    Federation AMQP link
                            |
                            v
                   West exchange: federated.orders.events
                            |
                   binding "orders.created"
                            |
                            v
                    West queue / consumer
```

**Điều cần nhớ:**

- Exchange cùng tên và loại phù hợp phải được khai báo trên các cluster theo topology dự kiến. Có thể cấu hình `exchange` trong upstream để chỉ rõ tên exchange nguồn khác tên downstream.
- Link xử lý message theo định tuyến/binding; **không nhất thiết copy mọi message** đã publish vào exchange nguồn.
- Binding được đồng bộ **bất đồng bộ**. Ngay sau khi thêm binding mới có thể có độ trễ trước khi upstream bắt đầu gửi đúng tập message.
- Exchange federation dùng **internal upstream queue** để đệm message trong nguồn; có các tham số riêng như `expires`, `message-ttl`, `queue-type` và `resource-cleanup-mode`.
- `max-hops` giới hạn số federation links một message có thể đi qua (mặc định `1`). Có kiểm soát vòng lặp, nhưng **nhiều đường độc lập vẫn có thể tạo bản sao**.
- Default exchange (tên rỗng) và internal exchange không phải đối tượng để federation theo cơ chế này.

**Dùng exchange federation** khi East phát các domain events (`orders.created`, `orders.paid`) và West cần một bản luồng sự kiện để cập nhật reporting, cache hoặc hệ thống tích hợp độc lập.

### 3.2. Queue federation: di chuyển message về nơi có consumer

Queue federation kết nối các **queue tương ứng** ở các broker/cluster. Các queue là những peer logic; link kéo message từ queue upstream khi phía upstream **không có consumer cục bộ** và downstream cần phục vụ consumer của mình. Nó ưu tiên **consumer tại nơi message đang được lưu**, thay vì phát bản sao sự kiện cho mọi vùng.

Khác biệt quan trọng:

| Vấn đề | Exchange federation | Queue federation |
| --- | --- | --- |
| Đối tượng chính | Exchange và downstream bindings | Queue và nhu cầu consumer |
| Message | **Sao chép dòng message phù hợp** sang hệ thống khác | **Di chuyển** message để phục vụ consumer ở broker khác |
| Dữ liệu có thể được xử lý ở cả hai vùng? | Có thể, nếu các vùng có queue nhận bản sao riêng | Một message từ queue nguồn được di chuyển, không phải broadcast cho mọi consumer |
| Propagate bindings upstream | Có, có thể có độ trễ | **Không** |
| `basic.get` ở downstream khi queue local trống | Theo queue cục bộ đã có message | **Không** kéo message từ upstream qua federation chỉ vì `basic.get` |
| Phù hợp với | Luồng sự kiện đa hệ thống, reporting | Consumer phân tán, cân bằng công việc theo nơi có nhu cầu |
| Giới hạn hop | Có `max-hops` cho exchange links | Không áp dụng `max-hops` theo cùng cơ chế |

**Dùng queue federation** khi các worker ở nhiều nơi phục vụ một hàng đợi logic và muốn ưu tiên tiêu thụ message tại chỗ. Nếu yêu cầu là copy một event tới nhiều hệ thống độc lập, chọn exchange federation thay vì cho rằng queue federation sẽ fan-out.

## 4. Chuẩn bị cho ví dụ liên kết hai vùng

Ví dụ dưới đây cấu hình **downstream West** nhận sự kiện từ **upstream East** qua exchange federation. Giả sử:

| Thành phần | East (upstream) | West (downstream) |
| --- | --- | --- |
| Broker/cluster | `rmq-east.internal` | `rmq-west.internal` |
| Virtual host | `orders-prod` | `orders-prod` (hai vhost độc lập) |
| Exchange loại `topic` | `federated.orders.events` | `federated.orders.events` |
| Queue | Do ứng dụng East tự quản lý | `west.orders.projector.q` |
| Routing key minh họa | `orders.created` | Binding `orders.created` |
| Tài khoản Federation | `fed_link_west` có quyền cần thiết ở East | Runtime parameter ở West chứa URI tới East |

### 4.1. Bật plugin trên downstream

Trên **các node RabbitMQ của cluster West**:

```bash
# Kích hoạt federation core
rabbitmq-plugins enable rabbitmq_federation

# Nếu dùng Management UI, bật phần mở rộng để xem cấu hình/link
rabbitmq-plugins enable rabbitmq_federation_management

# Xem plugin đã bật
rabbitmq-plugins list -e
```

Khi chạy một RabbitMQ cluster, nên bật Federation plugin **trên tất cả node của downstream cluster** để link có thể chạy và failover đúng. Upstream East phải cho phép kết nối AMQP tới vhost và tài nguyên cần lấy; upstream không cần khai báo policy federation chỉ để đóng vai trò nguồn.

### 4.2. Điều kiện truy cập và topology

Trước khi cấu hình, bảo đảm:

1. DNS `rmq-east.internal` phân giải từ West; TCP 5671 thông nếu dùng `amqps://`. Đây là **AMQP port** của source, không phải Erlang distribution của một RabbitMQ cluster.
2. Vhost `orders-prod` tồn tại trên East/West; **hai vhost độc lập** dù trùng tên. Trong URI, path sau host xác định **vhost ở East**.
3. User `fed_link_west` ở East có quyền tối thiểu cần thiết trên exchange và tài nguyên phụ trợ do federation link tạo. Với exchange federation, link có thể cần khai báo/bind/consume một **internal queue** ở upstream.
4. `federated.orders.events` đã được khai báo ở cả hai bên với exchange type phù hợp. West có queue và binding nhận `orders.created`; nếu chưa có binding downstream, liên kết có thể chạy nhưng chưa chuyển message theo kỳ vọng.
5. Đối với production, sử dụng TLS với CA hợp lệ và xác minh danh tính server; bảo vệ credential/secret của upstream URI.

Ví dụ phía West dùng Spring AMQP để khai báo exchange, queue và binding cục bộ:

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class WestOrdersTopology {
    @Bean
    TopicExchange federatedOrdersExchange() {
        return new TopicExchange("federated.orders.events", true, false);
    }

    @Bean
    Queue westOrdersProjectorQueue() {
        return QueueBuilder.durable("west.orders.projector.q")
                .quorum()
                .build();
    }

    @Bean
    Binding westOrdersProjectorBinding(
            Queue westOrdersProjectorQueue,
            TopicExchange federatedOrdersExchange) {
        return BindingBuilder.bind(westOrdersProjectorQueue)
                .to(federatedOrdersExchange)
                .with("orders.created");
    }
}
```

Ở phía East, ứng dụng producer tự khai báo exchange tương ứng và gửi event tới đó. Cấu hình Spring trên chỉ tạo topology **trong vhost mà West Spring app đang kết nối**, không tự cấp quyền hoặc khai báo exchange trên East.

## 5. Khai báo upstream trên downstream

### 5.1. Tạo upstream với `rabbitmqctl set_parameter`

Upstream phải được khai báo **trên West**, trong đúng vhost `orders-prod`. Bản chất là runtime parameter có component `federation-upstream` và giá trị JSON.

Ví dụ trình bày cấu trúc JSON mà RabbitMQ mong đợi:

```json
{
  "uri": "amqps://fed_link_west:<password>@rmq-east.internal:5671/orders-prod",
  "ack-mode": "on-confirm",
  "prefetch-count": 200,
  "reconnect-delay": 5,
  "max-hops": 1
}
```

**Không đưa mật khẩu thật vào file Markdown, repository hoặc shell history.** Trong môi trường thật, chuỗi URI được cấp qua secrets manager; cần percent-encode username/password/vhost nếu chứa ký tự đặc biệt theo quy tắc AMQP URI. Cấu hình TLS của Erlang AMQP client được sử dụng bởi Federation (CA, peer verification, và keypair khi phiên bản runtime yêu cầu) phải được thiết lập theo tài liệu RabbitMQ; chỉ đổi `amqp` thành `amqps` chưa đủ để xác minh server.

Ví dụ Bash dùng `jq` để tạo JSON hợp lệ từ biến URI đã được nạp an toàn vào môi trường của thao tác quản trị:

```bash
# Chạy trên DOWNSTREAM West.
# FEDERATION_UPSTREAM_URI được cung cấp từ nguồn secret tin cậy;
# giá trị chứa thông tin truy cập East, không in ra terminal/log.
test -n "${FEDERATION_UPSTREAM_URI:-}" || {
  echo "Missing FEDERATION_UPSTREAM_URI"
  exit 1
}

UPSTREAM_DEF=$(jq -n --arg uri "$FEDERATION_UPSTREAM_URI" '{
  "uri": $uri,
  "ack-mode": "on-confirm",
  "prefetch-count": 200,
  "reconnect-delay": 5,
  "max-hops": 1
}')

rabbitmqctl -p orders-prod set_parameter \
  federation-upstream east-orders "$UPSTREAM_DEF"
```

`jq` được dùng để JSON-escape giá trị URI, tránh lỗi cú pháp khi URI có dấu `&`, `?` hay ký tự đặc biệt. Các lệnh trên minh họa cơ chế: **argument dòng lệnh và runtime parameters có thể chứa thông tin nhạy cảm**; vận hành thật cần công cụ quản lý secrets, quyền admin hạn chế và chính sách không lưu payload vào log/shell tracing.

Giải thích các khóa:

- `uri`: AMQP URI tới **upstream**. Có thể là một chuỗi hoặc mảng URI của **những node trong cùng một upstream cluster** để tăng khả năng reconnect.
- `ack-mode = on-confirm`: link chỉ xác nhận message với upstream sau khi downstream đã gửi confirm; đây là mặc định ưu tiên an toàn dữ liệu.
- `prefetch-count = 200`: giới hạn message đang trên link chưa được ack; giảm áp lực RAM so với mức mặc định `1000` nhưng có thể giảm throughput.
- `reconnect-delay = 5`: thời gian chờ 5 giây giữa các lần reconnect; mặc định là `1` giây.
- `max-hops = 1`: dành cho **exchange federation**, ngăn truyền message qua quá một link; mặc định là `1`.

Một upstream tên `east-orders` chỉ được định nghĩa trong vhost West hiện tại. Tên đó không phải hostname, cũng không tự tạo federation link khi policy chưa tồn tại.

### 5.2. Một upstream có nhiều URI và nhiều upstream độc lập

Hai trường hợp khác nhau:

```json
{
  "uri": [
    "amqps://<credentials>@rmq-east-a.internal:5671/orders-prod",
    "amqps://<credentials>@rmq-east-b.internal:5671/orders-prod"
  ],
  "ack-mode": "on-confirm"
}
```

Các URI trong **một upstream** ở trên chỉ đến những node **cùng cluster East**. Khi thử kết nối lại, link chọn một URI trong danh sách; đây là các endpoint thay thế của một nguồn, **không** phải yêu cầu lấy message đồng thời hai lần.

Nếu East và Central là **hai cluster độc lập** cùng phát sự kiện, phải tạo **hai upstream khác nhau** (`east-orders` và `central-orders`), rồi chọn hai upstream đó bằng upstream set. Không gộp URI của hai cluster độc lập vào một danh sách trong một upstream.

### 5.3. Xem upstream đã khai báo

```bash
# Chạy trên West; có thể thấy URI nhạy cảm trong output!
rabbitmqctl -p orders-prod list_parameters

# Có thể xem runtime parameters từ công cụ diagnostics
rabbitmq-diagnostics list_parameters --formatter=pretty_table
```

Khi chụp log/screenshot hoặc gửi kết quả đi hỗ trợ, **che username, password và secret trong upstream URI**. Việc parameter xuất hiện trong danh sách chỉ chứng minh **cấu hình đã được lưu**, chưa chứng minh link đang chạy.

## 6. Tạo federation policy để khởi động link

### 6.1. Chọn chính xác exchange và upstream

Trong vhost `orders-prod` của **West**, tạo policy áp dụng cho đúng exchange:

```bash
rabbitmqctl -p orders-prod set_policy \
  federate-orders '^federated\.orders\.events$' \
  '{"federation-upstream":"east-orders"}' \
  --priority 10 --apply-to exchanges
```

Ý nghĩa từng phần:

| Thành phần | Giá trị | Ý nghĩa |
| --- | --- | --- |
| Policy name | `federate-orders` | Nhận diện policy để sửa/xóa |
| Regex | `^federated\.orders\.events$` | Chỉ khớp một exchange có tên chính xác `federated.orders.events` |
| Definition | `{"federation-upstream":"east-orders"}` | Sử dụng upstream cụ thể đã khai báo |
| Priority | `10` | Nếu nhiều policy khớp, policy có priority **cao nhất** thắng |
| Apply to | `exchanges` | Chỉ áp dụng cho exchange, tránh vô tình federation queue |

Policy sẽ có hiệu lực trên exchange phù hợp, khiến Federation tạo link giữa downstream resource và upstream. Nếu **không có exchange matching**, danh sách link có thể trống dù policy và upstream đều hợp lệ.

Kiểm tra:

```bash
rabbitmqctl -p orders-prod list_policies
rabbitmqctl -p orders-prod list_exchanges name type durable policy

# Link trên node mà CLI đang hướng tới; không phải tất cả node cluster
rabbitmqctl federation_status
```

### 6.2. Dùng upstream set có tên

Khi West cần nhận từ **hai cluster độc lập**, sau khi đã định nghĩa hai upstream `east-orders` và `central-orders`:

```bash
# Định nghĩa nhóm các upstream trong vhost West
rabbitmqctl -p orders-prod set_parameter federation-upstream-set \
  regional-sources '[{"upstream":"east-orders"},{"upstream":"central-orders"}]'

# Cập nhật policy đã tồn tại: thay bằng upstream set có tên
rabbitmqctl -p orders-prod set_policy \
  federate-orders '^federated\.orders\.events$' \
  '{"federation-upstream-set":"regional-sources"}' \
  --priority 10 --apply-to exchanges
```

Nếu muốn dùng **mọi** upstream trong vhost thay vì nhóm có tên:

```bash
rabbitmqctl -p orders-prod set_policy \
  federate-orders '^federated\.orders\.events$' \
  '{"federation-upstream-set":"all"}' \
  --priority 10 --apply-to exchanges
```

**Không chạy cả ba biến thể để sử dụng đồng thời**: chúng là những lần cập nhật **cùng một policy**. Lựa chọn `all` cần xét khả năng bổ sung upstream sau này làm xuất hiện liên kết và message từ một nguồn ngoài dự kiến.

### 6.3. Policy cho queue federation

Nếu bài toán là **chuyển message phục vụ consumer phân tán** qua queue federation, chọn đúng loại tài nguyên và queue thực tế tồn tại:

```bash
rabbitmqctl -p orders-prod set_policy \
  federate-worker-queues '^federated\.worker\.' \
  '{"federation-upstream":"east-orders"}' \
  --priority 10 --apply-to queues
```

Điểm khác so với exchange example: `--apply-to queues` thay cho `exchanges`, và link sẽ chọn upstream queue (mặc định cùng tên với downstream queue) để tiêu thụ khi đáp ứng điều kiện của queue federation. Queue federation **không truyền binding upstream** như exchange federation và **không tạo thêm bản broadcast** cho mỗi downstream.

### 6.4. Khi queue đã có policy TTL hoặc dead-letter

RabbitMQ thường chọn **một user policy có hiệu lực** cho mỗi tài nguyên. Nếu queue `federated.worker.jobs` đang có TTL policy với priority cao hơn, một federation policy priority thấp hơn có thể không bao giờ được áp dụng.

Với các thuộc tính hỗ trợ được cấu hình bằng policy, hãy **kết hợp trong một policy phù hợp** khi thực sự cần:

```bash
rabbitmqctl -p orders-prod set_policy \
  federate-worker-queues '^federated\.worker\.' \
  '{"federation-upstream":"east-orders","message-ttl":60000}' \
  --priority 10 --apply-to queues
```

`message-ttl = 60000` ở đây là **TTL của message trong downstream queue**, khác với khóa upstream `message-ttl` trong **exchange federation** dùng điều chỉnh message ở internal upstream queue. Đừng nhầm hai tầng cấu hình.

Không nên tạo các policy `--apply-to all` trên regex quá rộng để “bảo đảm federation hoạt động”: hành động đó có thể ảnh hưởng exchange và queue không dự kiến.

## 7. Điều chỉnh liên kết: throughput, bảo toàn dữ liệu và vòng lặp

Các giá trị trong upstream definition quyết định liên kết chịu tải như thế nào.

### 7.1. `ack-mode` quyết định điểm upstream được ack

| Chế độ | Khi link ack message trên upstream | Ưu điểm | Rủi ro |
| --- | --- | --- | --- |
| **`on-confirm`** (mặc định) | Sau khi downstream xác nhận đã nhận publish | Giảm nguy cơ mất message khi link/broker lỗi | Có thể xảy ra **duplicate** nếu downstream đã confirm nhưng ack upstream thất lạc; throughput có thể thấp hơn |
| **`on-publish`** | Sau khi gửi publish xuống downstream, trước khi có confirm | Giảm thời gian chờ | Có thể mất message nếu downstream không lưu được nhưng upstream đã ack |
| **`no-ack`** | Không sử dụng consumer acknowledgements cho luồng lấy message | Tốc độ cao nhất trong một số tình huống | Có thể mất message khi network/link/broker lỗi |

**Khuyến nghị cho luồng sự kiện nghiệp vụ quan trọng:** bắt đầu bằng `on-confirm`, kết hợp consumer idempotent và đo throughput/latency trước khi thay đổi. `on-confirm` chỉ thiết lập ranh giới xác nhận **giữa các broker**; ứng dụng producer ở East và consumer ở West vẫn cần publisher confirms, consumer acknowledgements và xử lý retry riêng.

Ví dụ một message `eventId=order-1001` đã được West xác nhận, nhưng link mất mạng trước khi ack cho East. East vẫn giữ message trong upstream buffer và có thể gửi lại sau reconnect. **West có thể nhận bản trùng**, nên hệ thống báo cáo cần unique event ID/khử trùng lặp.

### 7.2. `prefetch-count` và `reconnect-delay`

`prefetch-count` là giới hạn số delivery chưa ack trên link. Tăng prefetch có thể tăng thông lượng nhưng cũng tăng RAM và số message in-flight, đặc biệt khi West xử lý chậm. Cần đo publish rate, CPU/RAM, confirm latency và backlog trước khi đổi.

`reconnect-delay` điều chỉnh khoảng chờ reconnect. Không đặt quá thấp trên nhiều trăm links vì có thể tạo vòng retry liên tục khi upstream bị mất. Tài liệu RabbitMQ cũng lưu ý link có thể **ngừng thử** trong một số tình huống như lỗi lặp quá nhanh, nguồn không tồn tại hoặc policy không còn cần link. Vì vậy, không coi dòng `reconnect-delay` là cam kết “tự hồi phục vô hạn trong mọi lỗi”.

### 7.3. Các tham số riêng cho exchange federation

| Tham số upstream | Tác dụng | Điểm cần cẩn trọng |
| --- | --- | --- |
| `exchange` | Tên exchange trên upstream; mặc định cùng tên downstream | Source exchange phải tồn tại và có kiểu tương thích |
| `max-hops` | Số federation links tối đa message được phép đi qua; mặc định `1` | Không loại bỏ duplicate khi đồ thị có nhiều đường tới cùng một đích |
| `queue-type` | Loại internal upstream queue, mặc định `classic`; có thể `quorum` theo phiên bản | Đổi loại internal queue có thể làm xóa/tạo lại và mất backlog nếu không có kế hoạch |
| `resource-cleanup-mode` | Quy định xử lý internal upstream queue khi link dừng; mặc định có thể dọn ngay | Đặt `never` giữ queue có thể tránh mất buffer trong một số thay đổi nhưng cần dọn tài nguyên có kiểm soát |
| `expires` | Thời gian tính bằng **ms** trước khi internal upstream queue đủ điều kiện bị xóa khi không còn kết nối; mặc định không hết hạn | Giá trị nhỏ có thể khiến backlog đệm biến mất khi WAN mất lâu |
| `message-ttl` | TTL (ms) của message trong internal upstream queue của **exchange federation** | Có thể làm message hết hạn trước khi link phục hồi; không áp dụng cho queue federation |

Việc thay đổi `queue-type`, `resource-cleanup-mode`, `expires` hoặc `message-ttl` của exchange link có thể ảnh hưởng trực tiếp đến internal queue và backlog ở East. Nếu hệ thống yêu cầu không mất sự kiện, hãy đánh giá tài nguyên nội bộ đang có trước khi chỉnh hoặc xóa policy/upstream.

## 8. Quan sát và quản lý lifecycle federation link

### 8.1. Tại sao cần xem trạng thái link riêng?

Tài nguyên `upstream` và `policy` là cấu hình. **Link** mới là tiến trình kết nối thực tế. Để có link hoạt động, cần đồng thời:

1. Upstream/upstream set tồn tại trong **đúng vhost**.
2. Policy có hiệu lực khớp **exchange/queue thật**.
3. Plugin Federation hoạt động và downstream node có thể kết nối tới upstream URI.
4. Tài khoản trên upstream có quyền đúng, TLS/network đủ điều kiện và topology nguồn hợp lệ.

Khi một trong các điều kiện này không đạt, `list_parameters` hoặc `list_policies` vẫn có thể hiển thị cấu hình nhưng **không có link chạy thành công**.

### 8.2. CLI: xem link trên từng node

```bash
# Trên một node West, không tự tổng hợp tất cả node trong cluster
rabbitmqctl federation_status

# Có thể chỉ đích từng node khi chạy CLI từ máy quản trị được phép
rabbitmqctl -n rabbit@rmq-west-a federation_status
rabbitmqctl -n rabbit@rmq-west-b federation_status

# Cấu hình runtime và policy trong vhost West
rabbitmqctl -p orders-prod list_parameters
rabbitmqctl -p orders-prod list_policies
```

Output từ `federation_status` thường có trường:

- `type`: `exchange` hoặc `queue`.
- `name`, `vhost`: tài nguyên downstream liên kết.
- `upstream_name`: upstream đang dùng.
- `status`: `starting`, `{running, ConnectionName}`, `{shutdown, Error}`.
- `timestamp` và `connection`: dấu vết thời điểm/truy cập liên kết.

**Lưu ý đặc biệt:** `rabbitmqctl federation_status` là trạng thái **link của node đích**, không phải toàn cluster. Exchange links có thể nằm trên node khác và chuyển nơi khi node dừng; queue links gắn với node chứa downstream queue/leader. Không kết luận “không có Federation” chỉ vì chạy lệnh trên một node và nhận danh sách trống.

### 8.3. Management UI và HTTP API

Sau khi bật `rabbitmq_management` và `rabbitmq_federation_management`, giao diện thường có:

- **Admin → Federation Upstreams**: xem/định nghĩa upstream và URI của vhost được chọn.
- **Admin → Policies**: xem regex, priority, `apply-to` và definition của policy.
- **Admin → Federation Status**: xem **Running Links** và lỗi/điều kiện khởi tạo link trong cluster.

HTTP API hỗ trợ kiểm tra và cập nhật runtime parameters/policies, cùng endpoint đọc link status:

```http
GET /api/parameters
GET /api/parameters/federation-upstream
GET /api/policies/orders-prod
GET /api/federation-links
```

Đường dẫn có vhost cần **percent-encode** đúng nếu vhost chứa ký tự đặc biệt (ví dụ `/` thành `%2F`). Chỉ truy cập API qua HTTPS và tài khoản quản trị có quyền phù hợp. Theo tài liệu Federation, **HTTP API có hạn chế đối với quản lý upstream sets**; dùng CLI hoặc công cụ hỗ trợ phù hợp cho phần đó.

### 8.4. Khi link bị ngắt hoặc thay đổi nơi chạy

Federation được thiết kế để chịu WAN/network interruption, nhưng không có nghĩa message luôn tới đích đúng thời điểm.

```mermaid
sequenceDiagram
    participant E as East upstream
    participant L as Federation link tại West
    participant W as West exchange/queue
    E->>L: Message M
    L->>W: Republish M
    W-->>L: Publisher confirm
    Note over L: WAN đứt trước khi ack East
    L-xE: Upstream ack không đến
    Note over E: M vẫn có thể đang chờ ack
    Note over L: Reconnect theo reconnect-delay
    E->>L: Có thể redeliver M
    L->>W: M có thể được publish lại
    Note over W: Consumer cần idempotency theo eventId
```

Với **exchange federation**, link có thể được khởi chạy trên các node khác nhau của downstream cluster và chuyển node khi host cũ chết. Với **queue federation**, link thường chạy cùng node chứa downstream queue, hoặc leader nếu queue replicated. Theo dõi link ở nơi đang hoạt động và cả cluster khi failover.

Khi link mất kết nối kéo dài, theo dõi **internal upstream queue buffer**, độ tăng backlog, `expires`/`message-ttl` và quota của nguồn. Nếu nguồn tiếp tục publish, backlog có thể dồn trên East cho đến khi West trở lại; nếu hết hạn/dọn internal queue thì dữ liệu có thể không còn để phát lại.

## 9. Thay đổi, vô hiệu hóa và xóa link đúng quy trình

Các thao tác dưới đây **có tác động tới luồng message**, chỉ thực hiện theo kế hoạch có quan sát và kiểm soát trong môi trường thật.

### 9.1. Sửa upstream endpoint hoặc thông số

Để đổi URI, `reconnect-delay` hoặc `ack-mode`, cập nhật **runtime parameter hiện tại bằng `set_parameter`** với JSON mới. Đây là thay đổi cấu hình sẽ tác động link đang chạy; theo dõi downtime, hoạt động reconnect và backlog.

Lựa chọn an toàn hơn khi đổi sang cluster nguồn khác là **khai báo upstream mới với tên riêng**, kiểm chứng kết nối/quyền, rồi cập nhật policy sang nguồn mới trong một cửa sổ bảo trì có quản lý message. Đánh giá khả năng **duplicate** và các message còn tồn trong internal queue của nguồn cũ.

### 9.2. Vô hiệu hóa federation cho resource

Nếu cần dừng federation cho resource đang khớp policy `federate-orders`:

```bash
# Thực thi ở downstream West, sau khi đánh giá backlog và routing
rabbitmqctl -p orders-prod clear_policy federate-orders
```

Khi policy bị xóa, link không còn cần thiết và sẽ dừng. Với exchange federation, **internal upstream queue có thể bị dọn theo `resource-cleanup-mode`**; xóa policy không có nghĩa đã di chuyển hết message. Đừng gỡ policy trong khi WAN mất và source còn buffer quan trọng nếu chưa có phương án giữ/dẫn xuất dữ liệu.

### 9.3. Xóa định nghĩa upstream

Nếu không có policy nào còn tham chiếu đến upstream và đã xử lý trạng thái link/buffer:

```bash
rabbitmqctl -p orders-prod clear_parameter \
  federation-upstream east-orders
```

Đối với upstream set có tên:

```bash
rabbitmqctl -p orders-prod clear_parameter \
  federation-upstream-set regional-sources
```

**Thứ tự đề xuất:** kiểm kê policy và upstream set đang dùng → kiểm tra link và backlog → chuyển traffic an toàn → clear/update policy → kiểm tra link đã dừng → clear upstream/upstream set không còn sử dụng. Đừng xóa hàng loạt parameter theo tên khi vẫn có policy tham chiếu.

### 9.4. Rollback khi cấu hình mới gây lỗi

Giữ phiên bản cấu hình upstream/policy trước thay đổi trong hệ thống cấu hình nội bộ **sau khi đã xử lý credential như secret**. Khi cần rollback:

1. Xác minh cluster East/West đang sống và tên vhost/exchange đúng.
2. Khôi phục upstream URI/thông số trước đó hoặc tham chiếu lại upstream cũ.
3. Khôi phục policy với regex, priority, `apply-to` đúng.
4. Theo dõi `federation_status` và Management UI đến khi link `running`.
5. Đối soát message/event ID giữa các hệ thống; xử lý duplicate hoặc gap theo phương án nghiệp vụ.

Rollback metadata **không thể tự tái tạo message đã hết TTL hoặc internal queue đã bị xóa**.

## 10. Troubleshooting: link không chạy hoặc message không đến

| Hiện tượng | Nguyên nhân có thể | Kiểm tra theo thứ tự |
| --- | --- | --- |
| Có upstream nhưng `federation_status` trống | Chưa có policy, policy không khớp tài nguyên, hoặc link ở node khác | `list_policies`, `list_exchanges`/`list_queues`, Management Federation Status trên cluster |
| Policy đúng tên nhưng không có link | Exchange/queue downstream chưa khai báo; policy khác priority cao hơn được chọn | Xem tài nguyên thật và trường `policy` hiệu lực |
| Link hiện `shutdown` hoặc reconnect liên tục | DNS/TCP lỗi, CA/TLS, URI, user/vhost hoặc thiếu permission | Log node downstream; test DNS/port, TLS; quyền upstream user |
| `ACCESS_REFUSED` khi tạo/bind internal queue | User Federation thiếu `configure`/`read`/`write` cần thiết | Kiểm tra quyền user trên vhost upstream và tên internal resource |
| Link `running` nhưng West không có event | Sai exchange type/name, không có binding local, routing key không khớp, binding propagation chưa cập nhật | Xem exchange/binding cả hai bên, phát test event và đợi propagation |
| Link `running` nhưng không thấy copy mọi message | Exchange federation có **binding-aware routing** | Chỉ mong đợi các message match binding, không dùng số tổng publish làm số bắt buộc ở đích |
| Queue federation không kéo message khi client gọi `basic.get` | `basic.get` không tạo cơ chế kéo message liên cụm như consumer | Dùng consumer `basic.consume`, kiểm tra nhu cầu local/remote và queue |
| Link đã reconnect nhưng có message trùng | `on-confirm` và upstream ack thất lạc; hai đường federation tới cùng đích | Dùng message ID + dedup, kiểm tra multi-path và policy set |
| Đổi `queue-type`/policy rồi mất backlog | Internal upstream queue bị xóa và tạo lại khi đổi cấu hình | Kiểm tra `resource-cleanup-mode`, backups và quy trình migration |
| Link chạy nhưng tốc độ thấp | Prefetch thấp, độ trễ WAN cao, confirm chậm, disk hoặc queue backlog | Đo throughput, in-flight, confirm latency, buffer backlog và tài nguyên |
| Một node CLI không thấy link nhưng UI có link | CLI xem **trạng thái node-local** | Dùng Management API/UI hoặc xem từng node downstream |
| Link TLS lỗi sau nâng Erlang/OTP | Thay đổi mặc định peer verification/cert requirements | Kiểm tra CA trust, client cert/key nếu cần, TLS URI và log |

### 10.1. Quy trình chẩn đoán rút gọn

```mermaid
flowchart TD
    A["West không nhận message từ East"] --> B{"Upstream trong đúng vhost?"}
    B -- "Không" --> B1["Khai báo federation-upstream đúng nơi"]
    B -- "Có" --> C{"Policy hiệu lực khớp exchange/queue?"}
    C -- "Không" --> C1["Kiểm tra regex, apply-to, priority, resource tồn tại"]
    C -- "Có" --> D{"Link đang chạy ở node/cluster West?"}
    D -- "Không" --> D1["Xem federation_status các node, logs, TLS, auth, DNS"]
    D -- "Có" --> E{"Đúng topology và semantics?"}
    E -- "Không" --> E1["Kiểm tra binding / routing / điều kiện queue federation"]
    E -- "Có" --> F["Đo backlog, throughput, retries, message IDs và expiry"]
```

**Không xem lỗi link là lỗi publisher Java/Spring AMQP ngay lập tức.** Ở upstream, publisher có thể đã nhận publisher confirm khi message đến exchange/queue tại East; việc West nhận bản sao là một **giai đoạn bất đồng bộ khác** cần link monitoring và kiểm tra downstream consumer riêng.

## 11. Vận hành an toàn và quan sát liên tục

### 11.1. Bảo mật

- Dùng tài khoản Federation riêng, quyền tối thiểu theo đúng vhost/resource ở upstream. Tùy loại federation, link có thể cần quyền tạo internal queue và binding, không chỉ quyền đọc.
- Ưu tiên `amqps://` với CA tin cậy và xác minh danh tính server; trong một số môi trường Erlang/OTP, TLS federation link cần thêm client certificate/key tùy cấu hình peer verification.
- Bảo vệ upstream URI vì có thể chứa credential. Quyền xem runtime parameters/Management API cần được giới hạn và output dùng để hỗ trợ phải che secret.
- Không coi Federation là đường truyền mặc định “an toàn” chỉ vì broker ở private network. Thiết lập network ACL, TLS và kiểm tra quyền truy cập như các AMQP client khác.
- Khi nối nhiều tổ chức/vùng, thống nhất schema event, mức độ tin cậy của dữ liệu và xử lý `user-id` được chuyển tiếp (tham số `trust-user-id` chỉ bật khi thực sự tin upstream).

### 11.2. Chỉ báo nên theo dõi

| Chỉ báo | Vì sao cần theo dõi |
| --- | --- |
| Số link và `starting/running/shutdown` theo vhost/upstream | Phát hiện link mất hoặc policy chưa có hiệu lực |
| Lỗi TLS/auth, số lần reconnect, thời gian link down | Tìm nguyên nhân hạ tầng/network, credential hoặc chứng chỉ |
| Message/s và bytes/s qua link | Phát hiện link chậm, thay đổi lưu lượng |
| Backlog/bytes của internal upstream queue hoặc upstream queue | Ước lượng độ trễ dữ liệu và nguy cơ đầy đĩa/TTL |
| Publisher confirm latency tại nguồn và link; message nack/timeout | Phân biệt chậm phát vào East với chậm chuyển sang West |
| Message lag theo `eventId`/timestamp nghiệp vụ | Đo mức dữ liệu mới thực sự được West nhận |
| Duplicate IDs và tỷ lệ consumer retry/DLQ | Phát hiện redelivery hoặc lỗi xử lý nghiệp vụ sau reconnect |
| CPU/RAM/disk alarms của cả East và West | Resource alarm có thể chặn publisher và gây backlog liên hệ thống |

Có thể đặt cảnh báo khi **link dự kiến không running trong một khoảng thời gian ngắn** hoặc **độ trễ event vượt SLO**, thay vì chỉ cảnh báo theo tổng số message. Số link mong đợi phụ thuộc số resource phù hợp và số upstream đã gắn; ví dụ 3 exchange × 2 upstream = **6 links** trong topology đơn giản.

### 11.3. Nguyên tắc an toàn dữ liệu

**Federation có thể tạo hành vi at-least-once khi dùng `on-confirm`, vì vậy consumer phải idempotent**. Khóa nghiệp vụ thường là `eventId` ổn định trong message properties/payload; lưu dấu đã xử lý và tác dụng phụ trong transaction hoặc mô hình outbox/inbox thích hợp.

```text
East publisher (confirm)  ---> East exchange
                                   |
                              federation link
                         ack-mode = on-confirm
                                   |
                            West exchange/queue
                                   |
                             West consumer
                         manual ack + idempotency

Publisher confirm ở East ≠ Federation transfer hoàn tất
Federation downstream confirm ≠ West business transaction hoàn tất
```

Với luồng payment, đơn hàng, kho hay dữ liệu kiểm toán, kiểm soát tính đầy đủ phải kết hợp **đối soát business event IDs**, không chỉ dựa vào việc link ở trạng thái `running`.

## 12. Bài tập thực hành và câu hỏi tự kiểm tra

### Bài tập 1 — Tạo policy đúng loại

Vhost West `orders-prod` có exchange `federated.orders.events`, upstream `east-orders` đã tạo. Hãy khai báo policy chỉ ảnh hưởng exchange này.

```bash
rabbitmqctl -p orders-prod set_policy \
  federate-orders '^federated\.orders\.events$' \
  '{"federation-upstream":"east-orders"}' \
  --priority 10 --apply-to exchanges
```

**Kiểm tra:** `list_policies`, `list_exchanges name policy` và `federation_status` (ở node chạy link). Xác nhận link ở `running` rồi thử publish `orders.created` từ East, kiểm tra West queue.

### Bài tập 2 — Vì sao upstream được khai báo nhưng không có link?

Bạn đã thấy `east-orders` trong `list_parameters`, nhưng downstream chưa tạo exchange `federated.orders.events`. Kết quả dự kiến?

> **Chưa có link cho exchange đó.** Upstream parameter không tự kích hoạt; cần resource thật khớp policy và các điều kiện kết nối.

### Bài tập 3 — Tính số link

Có 4 downstream exchanges khớp policy và một upstream set gồm 3 upstream độc lập. Trong topology đơn giản, sẽ có bao nhiêu cặp resource/upstream?

> **12 links** theo 4 × 3. Vị trí chạy có thể phân tán trên các node của downstream cluster.

### Bài tập 4 — Chọn `ack-mode`

Hệ thống cần đảm bảo không chủ động bỏ message khi West tạm mất. Nên bắt đầu bằng chế độ nào, phải xử lý điều gì ở client?

> **`on-confirm`**. Khi link disconnect trước upstream ack, message có thể được chuyển lại nên West consumer cần **idempotency**; East và West vẫn cần confirms/acks riêng.

### Bài tập 5 — Chọn upstream URI

Một cluster East có hai node `east-a` và `east-b`; một cluster Central độc lập có `central-a`. Có nên đưa cả ba URI vào mảng `uri` của một upstream?

> **Không.** Mảng URI của một upstream dùng các node thay thế thuộc cùng một cluster. Cần tạo upstream `east-orders` với hai URI và `central-orders` với một URI, sau đó gom chúng trong upstream set nếu cần nhận từ cả hai.

### Bài tập 6 — Phân tích policy conflict

Queue `federated.worker.jobs` có policy TTL priority 20 và federation policy priority 10, cả hai cùng khớp. Link không được tạo. Vì sao và sửa thế nào?

> Vì RabbitMQ chỉ áp dụng **policy có priority cao nhất**. Nếu cần đồng thời TTL và federation trên queue, gộp các khóa vào một policy hiệu lực hoặc điều chỉnh cấu trúc policy rõ ràng, tránh hai policy trùng phạm vi với cùng priority.

### Bài tập 7 — Dừng Federation

Muốn dừng nhận event từ East và bỏ upstream `east-orders`. Thao tác nào làm dừng link và điều gì phải kiểm tra trước?

> Thay/clear policy liên quan để link không còn cần thiết, kiểm tra **backlog trên internal upstream queue** và `resource-cleanup-mode`, rồi chỉ clear upstream parameter khi không còn tham chiếu. Việc xóa policy có thể xóa internal queue và làm mất backlog.

## Tài liệu tham khảo

- [RabbitMQ — Exchange and Queue Federation](https://www.rabbitmq.com/docs/federation): mô hình upstream/downstream, cấu hình, trạng thái link, TLS và troubleshooting.
- [RabbitMQ — Federation Reference](https://www.rabbitmq.com/docs/federation-reference): upstream, upstream set, `ack-mode`, `prefetch-count`, `reconnect-delay`, `max-hops`, internal queue options.
- [RabbitMQ — Federated Exchanges](https://www.rabbitmq.com/docs/federated-exchanges): binding-aware routing, buffer trên upstream, vòng lặp và ngữ nghĩa exchange federation.
- [RabbitMQ — Federated Queues](https://www.rabbitmq.com/docs/federated-queues): điều kiện chuyển message, queue local consumers và hạn chế của `basic.get`.
- [RabbitMQ — Policies](https://www.rabbitmq.com/docs/policies): priority, `apply-to` và cách kết hợp nhiều khóa cấu hình.
- [RabbitMQ — rabbitmqctl](https://www.rabbitmq.com/docs/man/rabbitmqctl.8): `set_parameter`, `list_parameters`, `set_policy`, `clear_policy` và `clear_parameter`.
- [RabbitMQ — TLS Support](https://www.rabbitmq.com/docs/ssl): kết nối AMQPS và xác minh chứng chỉ phía client.

**Ghi nhớ:** **upstream định nghĩa nơi lấy message, policy quyết định tài nguyên nào được federate, và link là kết nối thực tế cần được quan sát.** Với hai hệ thống RabbitMQ độc lập, hãy xác định đúng exchange hoặc queue federation, quản lý policy theo từng vhost, ưu tiên `on-confirm` cho luồng quan trọng, giám sát link cùng backlog và xử lý duplicate bằng idempotency.
