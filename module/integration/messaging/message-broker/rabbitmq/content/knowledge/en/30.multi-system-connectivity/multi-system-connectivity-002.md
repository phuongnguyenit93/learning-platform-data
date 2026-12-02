# Federation và mô hình trao đổi giữa các broker độc lập

> **Chương:** Kết nối nhiều hệ thống  
> **Phạm vi:** RabbitMQ AMQP 0-9-1, Federation plugin, exchange/queue federation, Java/Spring AMQP và vận hành giao tiếp giữa các RabbitMQ broker hoặc cluster độc lập.

## 1. Vì sao cần trao đổi thông điệp giữa các broker độc lập?

Một doanh nghiệp có hai khu vực hoạt động:

- **East:** nhận sự kiện đơn hàng từ hệ thống bán hàng, xử lý thanh toán.
- **West:** nhận một phần sự kiện đó để xây dựng báo cáo và gửi thông báo.

Mỗi khu vực có **RabbitMQ riêng**, vận hành độc lập, có người dùng, virtual host, queue và chính sách lưu trữ riêng. Hai khu vực được nối bằng WAN, đôi lúc chậm hoặc gián đoạn.

Nếu cho tất cả ứng dụng truy cập một broker duy nhất qua WAN, độ trễ và mất mạng sẽ ảnh hưởng trực tiếp hoạt động của các dịch vụ. Nếu gộp các broker xa nhau thành **một cluster RabbitMQ**, giao tiếp nội bộ cluster cũng phải phụ thuộc vào mạng WAN và làm tăng rủi ro khi phân vùng.

**RabbitMQ Federation plugin** cho phép kết nối những broker/cluster **không cùng cluster** để trao đổi thông điệp qua các liên kết AMQP bất đồng bộ. Hai hệ thống tiếp tục vận hành topology và connection của mình, còn liên kết Federation sẽ đồng bộ **luồng thông điệp hoặc nhu cầu công việc** theo quy tắc đã khai báo.

Mục tiêu của bài:

1. Hiểu Federation khác RabbitMQ cluster, Shovel và bridge tự viết ở đâu.
2. Phân biệt chính xác **exchange federation** và **queue federation**.
3. Thiết kế upstream, downstream, federation link, policy và upstream set.
4. Thiết lập luồng East → West trên **hai broker thật sự độc lập**.
5. Kết hợp producer/consumer Spring AMQP với Federation mà không sửa code gửi message để biết từng broker bên kia.
6. Hiểu giới hạn nhất quán cuối cùng, độ bền, duplicate, acknowledgement và các trường hợp WAN bị cắt.
7. Vận hành TLS, quyền tối thiểu, monitoring, multi-hop và migration an toàn.

## 2. Federation không tạo một RabbitMQ cluster mới

Đầu tiên phải tách **ba kiểu topology**:

| Tiêu chí | RabbitMQ cluster | Federation | Shovel |
| --- | --- | --- | --- |
| Phạm vi | Các node thuộc **một cluster** | Hai hoặc nhiều broker/cluster độc lập | Các AMQP endpoint độc lập hoặc cùng broker |
| Metadata/vhost/queue | Metadata cluster được chia sẻ theo cơ chế RabbitMQ | Mỗi bên giữ tài nguyên và metadata riêng | Mỗi bên vẫn độc lập |
| Luồng mạng | Erlang distribution giữa node | Kết nối AMQP qua Federation link | Kết nối AMQP từ shovel tới nguồn/đích |
| Cách chuyển message | Theo queue type, leader/replica, routing trong cluster | Sao chép luồng exchange hoặc di chuyển queue theo nhu cầu | Consume từ queue nguồn, republish theo cấu hình |
| Phạm vi WAN | Thường ưu tiên mạng tin cậy, độ trễ thấp | Hỗ trợ liên kết WAN không ổn định | Hỗ trợ chuyển tiếp WAN |
| Mục đích | Cụm thống nhất với HA nội cụm | Phân phối event / workload giữa hệ thống độc lập | Chuyển tiếp có chủ đích, migration, tích hợp |
| Failure domain | Sự cố cluster có thể ảnh hưởng nhiều node | Hai broker/cluster có thể hoạt động độc lập khi link down | Hai đầu cũng có thể hoạt động độc lập |
| Tính nhất quán | Tùy queue type/replication | **Bất đồng bộ**, không có transaction xuyên broker | Chuyển tiếp bất đồng bộ |

**Không có chuyện Federation biến queue ở East và queue cùng tên ở West thành một queue quorum được replicate đồng nhất.** Quorum queue replication là cơ chế **nội một cluster**; federation giải quyết phân phối message **giữa** các cụm/địa điểm.

```mermaid
flowchart LR
    subgraph EAST["Broker/cluster East — độc lập"]
       A["Publisher East"] --> EX{{"events.topic"}}
       EX --> EQ[("Queue nghiệp vụ East")]
    end
    subgraph WEST["Broker/cluster West — độc lập"]
       WX{{"events.topic"}} --> WQ[("Queue báo cáo West")]
       WQ --> R["Consumer West"]
    end
    EX -. "AMQP Federation link, bất đồng bộ" .-> WX
```

Một connection AMQP của ứng dụng vẫn **thuộc một broker/vhost cụ thể**. Nếu Spring Boot producer kết nối East thì `RabbitTemplate` gửi tới East; plugin chịu trách nhiệm truyền dữ liệu sang West khi được cấu hình, chứ `RabbitTemplate` không tự phát bản sao tới West.

## 3. Thuật ngữ: upstream, downstream, link, policy

| Thuật ngữ | Ý nghĩa | Ví dụ East → West |
| --- | --- | --- |
| **Upstream** | Nguồn dữ liệu mà một link tìm đến | Broker East, vhost và exchange/queue trên East |
| **Downstream** | Nơi cấu hình Federation để nhận từ upstream | Broker West |
| **Federation link** | Tiến trình/kết nối AMQP nhận và chuyển message | Link từ West tới East |
| **Federation upstream parameter** | Định nghĩa endpoint, credentials, prefetch, ack-mode, v.v. | `east-origin` trên West |
| **Upstream set** | Nhóm một hoặc nhiều upstream | `all` hoặc tập đặt tên |
| **Federation policy** | Chọn exchange/queue cần federation bằng pattern và nguồn tương ứng | Áp cho `lab.fed.events` |
| **Internal upstream queue** | Queue phụ do exchange federation dùng để đệm message tại nguồn | Queue nội bộ được tạo ở East |
| **max-hops** | Giới hạn các hop giữa federated exchanges | Mặc định 1 |

**Hướng đặt cấu hình:** Đối với luồng **East → West**, thông thường bạn cấu hình `federation-upstream` và `policy` trên **West (downstream)**, chỉ đường sang **East (upstream)**. Upstream không bắt buộc cấu hình federation riêng chỉ để trở thành nguồn, nhưng phải có exchange/queue phù hợp và cấp quyền cho link.

Federation liên kết những thực thể độc lập qua **giao thức AMQP**, thường TCP `5672` hoặc TLS `5671`; **không** cần mở cổng Erlang distribution `25672` giữa các cluster độc lập như khi tạo một RabbitMQ cluster.

## 4. Hai kiểu Federation giải quyết hai bài toán khác nhau

### 4.1. Exchange federation: sao chép luồng event theo nhu cầu binding

**Exchange federation** kết nối một exchange ở downstream với exchange tương ứng hoặc được chỉ định ở upstream. Các message từ upstream có thể được **sao chép** sang downstream và được route như thể được publish vào downstream exchange.

- Phù hợp **event distribution**, nhiều region cần bản sao cùng sự kiện.
- Upstream publisher **không** cần sửa code để publish trực tiếp tới broker West.
- Downstream exchange có queue/binding riêng, có thể thay đổi theo nhu cầu.
- Binding của downstream được **truyền ngược** tới upstream một cách bất đồng bộ; plugin tạo một **internal upstream queue** nhận những message phù hợp, sau đó vận chuyển về downstream.
- Không phải toàn bộ quá khứ của một exchange được phát lại: exchange không phải event log bền vững. Những message đã đi qua khi chưa có binding/buffer phù hợp **không tự được backfill**.

```mermaid
flowchart LR
    P["Producer East"] --> E{{"East: lab.fed.events"}}
    E --> Q1[("East: local orders queue")]
    E --> U[("East: internal upstream queue")]
    U -->|"Federation AMQP link"| W{{"West: lab.fed.events"}}
    W --> Q2[("West: lab.fed.created")]
    Q2 --> C["Consumer West"]
    Q2 -. "binding orders.created được phản ánh bất đồng bộ về upstream" .-> U
```

**Đặc biệt:** Exchange federation sử dụng binding để chọn message cần chuyển, vì vậy publish tại East **không bảo đảm** West nhận chỉ vì exchange cùng tên. Phải có downstream exchange, queue/binding khớp, policy chọn đúng exchange, link hoạt động và thời gian để binding được propagate.

### 4.2. Queue federation: chuyển công việc tới nơi đang có consumer

**Queue federation** hỗ trợ một “logical queue” phân tán cho các địa điểm. Nó khác exchange federation ở cơ chế **di chuyển** message, không sao chép một event tới mọi site.

- Mỗi broker có queue riêng, thường cùng tên, và có thể tham gia quan hệ federated queues.
- Khi downstream có consumer cần message, liên kết có thể lấy từ queue upstream **khi upstream không có consumer tại chỗ**, ưu tiên xử lý gần nơi publish.
- Message được **chuyển** để phục vụ consumer, không được nhân bản tới mọi queue như pub/sub.
- Queue federation **không propagate binding** từ downstream lên upstream.
- `basic.get`/polling một lần **không** kích hoạt việc tìm message ở queue upstream khi queue local trống; cần **consumer dài hạn** (ví dụ `basic.consume` / `@RabbitListener`) cho hành vi phân phối công việc.

```mermaid
flowchart LR
    PX["Publisher East"] --> EQ[("East: lab.shared.jobs")]
    EQ --> EC["Consumer East (nếu có)"]
    EQ -. "khi East không có consumer local và West đang cần" .-> WQ[("West: lab.shared.jobs")]
    WQ --> WC["Consumer West"]
```

**Không dùng queue federation để tạo hai bản sao audit độc lập.** Nếu cần cả East và West **mỗi bên lưu một bản sự kiện**, hãy chọn **exchange federation** với hai queue riêng hoặc một thiết kế pub/sub tương đương.

## 5. Chọn Exchange Federation hay Queue Federation?

| Yêu cầu | Nên cân nhắc | Lý do |
| --- | --- | --- |
| East phát `order.created`, West phải có bản riêng cho reporting | Exchange federation | Nhân bản luồng sự kiện được chọn |
| Nhiều hệ thống cùng đăng ký sự kiện theo topic binding | Exchange federation | Binding downstream biểu đạt nhu cầu |
| East và West là hai nhóm worker thay thế nhau | Queue federation | Di chuyển công việc theo consumer demand |
| Muốn mọi site nhận **một bản cho từng site** | **Không chọn** queue federation | Queue federation ưu tiên một nơi xử lý |
| Muốn chuyển hết queue cũ sang queue mới không cần consumer demand | Shovel hoặc migration được thiết kế | Queue federation không chuyển vô điều kiện |
| Muốn transform payload, thêm schema mapping, gọi API khác | Application bridge / Spring Integration | Federation không phải ETL engine |
| Các cluster xa nhau, mạng WAN mất định kỳ | Federation hoặc Shovel | Kết nối AMQP bất đồng bộ, retry/reconnect |
| Cần độ bền chính xác xuyên hệ thống DB và broker | Outbox + idempotency, bên cạnh liên kết | Federation một mình không tạo transaction phân tán |

## 6. Các điều kiện trước khi bật Federation

Federation plugin được phát hành cùng RabbitMQ; enable trên node cần chạy link:

```bash
rabbitmq-plugins enable rabbitmq_federation

# Tùy chọn: thêm màn hình quản lý Federation trong Management UI
rabbitmq-plugins enable rabbitmq_federation_management
```

Trong một downstream cluster nhiều node, nên bật plugin Federation trên **mọi node** để link có thể hoạt động và failover đúng khi node giữ link dừng. Plugin `rabbitmq_federation_management` bổ sung giao diện/HTTP API hỗ trợ vận hành; plugin Federation cơ bản đã có cơ chế liên kết và CLI.

Các điều kiện khác:

1. **Đúng nguồn/đích:** exchange/queue phải tồn tại, đúng tên và **đúng type**.
2. **Vhost độc lập:** upstream URI trỏ vào vhost nguồn, policy ở vhost downstream; không suy đoán cùng tên vhost nghĩa là cùng tài nguyên.
3. **Network:** downstream cần kết nối AMQP đến upstream, DNS và firewall/route hoạt động.
4. **Credentials:** account upstream được cấp đủ `read/write/configure` cho hoạt động link và internal queue/binding khi cần; không dùng tài khoản admin chung nếu có thể tạo account chuyên dụng.
5. **TLS:** trên WAN/đường mạng không tin cậy, dùng `amqps://`, xác minh certificate/hostname và cấp phép nguồn.
6. **Policy:** regex match đúng tài nguyên, `apply-to exchanges` hoặc `queues` phù hợp, priority không bị policy khác lấn.
7. **Giới hạn tài nguyên:** buffer, message TTL, queue type, prefetch, queue length và disk/memory alarms cần được hoạch định.
8. **Observability:** federation link status, backlog, publisher confirm, consumer ACK và độ trễ xuyên site phải được theo dõi.

**Không** bật policy regex `.*` trên toàn vhost production chỉ để thử; điều đó có thể federate ngoài ý muốn hàng trăm exchange/queue, tạo network traffic, internal queue và chi phí vận hành rất lớn.

## 7. Cấu hình exchange federation: East → West

Giả sử hai broker **độc lập**, mỗi broker dùng vhost `/` **chỉ trong lab**:

- East: `lab-fed-east` (hostname Docker nội bộ).
- West: `lab-fed-west`.
- Exchange trên **cả hai**: `lab.fed.events` kiểu `topic`.
- Queue West: `lab.fed.created`, bind vào West exchange với key `orders.created`.

**Bước 1 — Kích hoạt plugin trên West:**

```bash
rabbitmq-plugins enable rabbitmq_federation
rabbitmq-plugins enable rabbitmq_federation_management
```

Các lệnh `rabbitmq-plugins` phải chạy trên broker/container được chỉ định, không chạy trên máy Java client.

**Bước 2 — Khai báo upstream parameter tại West:**

Ví dụ này dành cho broker lab không TLS. Đưa định nghĩa JSON lên **một dòng** để shell truyền đúng vào `rabbitmqctl`:

```bash
rabbitmqctl set_parameter federation-upstream east-origin \
  '{"uri":"amqp://fed_lab:LAB_ONLY_PASSWORD@lab-fed-east:5672/%2F","exchange":"lab.fed.events","ack-mode":"on-confirm","reconnect-delay":5,"max-hops":1}'
```

Lưu ý về `uri`:

- Tên host `lab-fed-east` phải giải được **từ West**, không phải chỉ từ laptop của developer.
- `%2F` là URL encoding của vhost `/` khi đi trong path URI.
- Tham số và credentials trong URI có thể được lưu trong RabbitMQ runtime parameters; **không dùng mật khẩu production trong câu lệnh shell hoặc log/CI**, tránh để chúng trong history, definitions export và API response.
- Trên môi trường thật, provisioning cần dùng secret manager, quản lý runtime parameter an toàn, certificate và luồng quản trị được audit.
- Nếu cả East và West là **cluster nhiều node**, mỗi upstream có thể chứa **danh sách URI thuộc cùng upstream cluster**; không gộp URI của các **cluster độc lập** thành một upstream.

**Bước 3 — Chỉ định exchange bằng policy trên West:**

```bash
rabbitmqctl set_policy lab-federate-events \
  '^lab\.fed\.events$' \
  '{"federation-upstream":"east-origin"}' \
  --apply-to exchanges --priority 10
```

Policy match exchange tên `lab.fed.events` ở **vhost đang được quản trị** (mặc định `/` nếu không có `-p`). Nếu dùng vhost khác, thêm `-p my-vhost` vào `rabbitmqctl`, đồng thời dùng URI upstream có path vhost chính xác.

**Bước 4 — Quan sát link trên West:**

```bash
rabbitmqctl list_parameters --formatter=pretty_table
rabbitmqctl list_policies
rabbitmqctl federation_status
```

Nếu policy không match một exchange đã tồn tại, link sẽ không được tạo chỉ vì upstream parameter đã có. Khi link sẵn sàng, binding West sẽ được phản ánh lên upstream **bất đồng bộ**.

## 8. Lab hai broker độc lập có thể chạy với Docker

**Mục đích:** Xác minh trên thực tế East publisher → East exchange → internal upstream queue → West exchange → West queue, không tạo RabbitMQ cluster.

> **Ràng buộc an toàn:** Chỉ chạy trên laptop/máy CI thử nghiệm, không sử dụng queue/dữ liệu thật. Các mật khẩu mẫu trong phần lab là **giả, chỉ dùng với Docker local**; giá trị đó được lưu trong lịch sử lệnh và Docker metadata, không được dùng cho production.

### 8.1. Khởi tạo network và hai broker riêng

Trong Bash/WSL/Linux/macOS:

```bash
docker network create rabbit-federation-lab

docker run -d --name lab-fed-east --hostname lab-fed-east \
  --network rabbit-federation-lab \
  -e RABBITMQ_DEFAULT_USER=fed_lab \
  -e RABBITMQ_DEFAULT_PASS=LAB_ONLY_PASSWORD \
  -p 127.0.0.1:5672:5672 \
  -p 127.0.0.1:15672:15672 \
  rabbitmq:4-management

docker run -d --name lab-fed-west --hostname lab-fed-west \
  --network rabbit-federation-lab \
  -e RABBITMQ_DEFAULT_USER=fed_lab \
  -e RABBITMQ_DEFAULT_PASS=LAB_ONLY_PASSWORD \
  -p 127.0.0.1:5673:5672 \
  -p 127.0.0.1:15673:15672 \
  rabbitmq:4-management
```

- East AMQP từ host: `127.0.0.1:5672`, Management: `15672`.
- West AMQP từ host: `127.0.0.1:5673`, Management: `15673`.
- **Giữa các container**, West kết nối tới `lab-fed-east:5672` trên Docker network.
- Không chạy lệnh `join_cluster`; hai broker này **không thuộc cùng cluster**.
- Trong CI production-grade, pin image tag hoặc digest được kiểm chứng thay vì dựa vào tag thay đổi theo thời gian.

### 8.2. Tạo exchange ở cả hai đầu và queue chỉ ở West

Có thể khai báo qua Java/Spring AMQP như mục sau. Để bài lab chạy độc lập với project Java, dùng Management HTTP API trên localhost.

**Tạo topic exchange ở East và West:**

```bash
# Với -u fed_lab, curl sẽ hỏi password tương tác;
# nhập mật khẩu LAB_ONLY_PASSWORD của Docker lab.
curl -u fed_lab -X PUT -H "content-type: application/json" \
  http://127.0.0.1:15672/api/exchanges/%2F/lab.fed.events \
  -d '{"type":"topic","durable":true,"auto_delete":false,"arguments":{}}'

curl -u fed_lab -X PUT -H "content-type: application/json" \
  http://127.0.0.1:15673/api/exchanges/%2F/lab.fed.events \
  -d '{"type":"topic","durable":true,"auto_delete":false,"arguments":{}}'
```

**Tạo queue và binding ở West:**

```bash
curl -u fed_lab -X PUT -H "content-type: application/json" \
  http://127.0.0.1:15673/api/queues/%2F/lab.fed.created \
  -d '{"durable":true,"auto_delete":false,"arguments":{}}'

curl -u fed_lab -X POST -H "content-type: application/json" \
  http://127.0.0.1:15673/api/bindings/%2F/e/lab.fed.events/q/lab.fed.created \
  -d '{"routing_key":"orders.created","arguments":{}}'
```

Địa chỉ `%2F` trong URL đại diện cho vhost mặc định `/`. Nếu proxy HTTP decode URL nhiều lần có thể cần cấu hình/URL escaping tương ứng. Trong Windows PowerShell, `curl` đôi khi là alias: dùng `curl.exe` hoặc chuyển qua Bash/WSL; cú pháp multiline của `rabbitmqctl` bên dưới được viết cho **Bash**, không dành cho PowerShell.

### 8.3. Bật Federation và tạo link trên West

```bash
docker exec lab-fed-west rabbitmq-plugins enable rabbitmq_federation
docker exec lab-fed-west rabbitmq-plugins enable rabbitmq_federation_management

docker exec lab-fed-west rabbitmqctl set_parameter federation-upstream east-origin \
  '{"uri":"amqp://fed_lab:LAB_ONLY_PASSWORD@lab-fed-east:5672/%2F","exchange":"lab.fed.events","ack-mode":"on-confirm","reconnect-delay":5,"max-hops":1}'

docker exec lab-fed-west rabbitmqctl set_policy lab-federate-events \
  '^lab\.fed\.events$' \
  '{"federation-upstream":"east-origin"}' \
  --apply-to exchanges --priority 10

docker exec lab-fed-west rabbitmqctl federation_status
```

Chờ link ở trạng thái hoạt động và binding đã được phản ánh từ West về East **trước khi gửi sự kiện để assert**. Đừng dùng `Thread.sleep(100)` rồi kết luận link chắc chắn sẵn sàng: đó là tiến trình bất đồng bộ, cần polling status/metrics với timeout giới hạn.

### 8.4. Gửi một sự kiện bằng HTTP API để thử

**Chỉ dùng Management API publish trong lab**, không phải khuyến nghị dùng HTTP API thay AMQP cho producer production:

```bash
curl -u fed_lab -X POST -H "content-type: application/json" \
  http://127.0.0.1:15672/api/exchanges/%2F/lab.fed.events/publish \
  -d '{"properties":{"delivery_mode":2,"message_id":"evt-lab-001","content_type":"text/plain"},"routing_key":"orders.created","payload":"order-42","payload_encoding":"string"}'
```

Nếu request trả JSON `{"routed":true}`, điều đó nói exchange East có đường route cho lần publish (có thể vào internal upstream queue); **không chứng minh** message đã được consume ở West.

Quan sát queue West:

```bash
curl -u fed_lab \
  http://127.0.0.1:15673/api/queues/%2F/lab.fed.created
```

Kỳ vọng `messages_ready` của `lab.fed.created` tăng nếu chưa có consumer. Khi dùng consumer thực, kiểm tra log nhận `eventId=evt-lab-001`, ACK và số lần xử lý nghiệp vụ; nếu consumer đã lấy message, `messages_ready` có thể bằng 0 dù Federation hoạt động đúng.

### 8.5. Dọn lab, không đụng môi trường khác

```bash
docker rm -f lab-fed-east lab-fed-west
docker network rm rabbit-federation-lab
```

Lệnh trên **chỉ** được dùng nếu bạn đã tạo đúng hai container và network lab này. Chúng không xóa broker khác. Nếu dùng volume riêng và còn dữ liệu test, kiểm tra owner trước khi thu hồi volume; không dùng `docker system prune` trên máy chia sẻ.

## 9. Spring AMQP tham gia Federation thế nào?

Spring AMQP **không cần thư viện federation client riêng**. Ứng dụng chỉ publish/consume bằng `RabbitTemplate` và `@RabbitListener` trên broker/vhost của chính nó; Federation nằm ở tầng RabbitMQ broker.

Cấu hình hai Spring Boot deployment để diễn giải:

**Producer East — `application-east.yml`:**

```yaml
spring:
  config:
    activate:
      on-profile: east
  rabbitmq:
    host: localhost
    port: 5672
    username: fed_lab
    password: ${RABBITMQ_PASSWORD}
    virtual-host: /
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

**Consumer West — `application-west.yml`:**

```yaml
spring:
  config:
    activate:
      on-profile: west
  rabbitmq:
    host: localhost
    port: 5673
    username: fed_lab
    password: ${RABBITMQ_PASSWORD}
    virtual-host: /
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 20
```

Các file YAML là ví dụ **ứng dụng chạy trực tiếp trên host Docker lab**; nếu chạy app trong container cùng network, dùng `lab-fed-east:5672` và `lab-fed-west:5672` thay cho cổng host map. Không đưa account lab này vào môi trường thật; dùng TLS, vhost và secret riêng.

**Khai báo exchange ở cả hai deployment, queue/binding chỉ ở West:**

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;

@Configuration(proxyBeanMethods = false)
public class FederationDemoTopology {
    public static final String EXCHANGE = "lab.fed.events";
    public static final String QUEUE_WEST = "lab.fed.created";
    public static final String KEY = "orders.created";

    @Bean
    TopicExchange federatedOrdersExchange() {
        return new TopicExchange(EXCHANGE, true, false);
    }

    @Bean
    @Profile("west")
    Queue westOrdersQueue() {
        return QueueBuilder.durable(QUEUE_WEST).build();
    }

    @Bean
    @Profile("west")
    Binding westOrdersBinding(
            Queue westOrdersQueue,
            TopicExchange federatedOrdersExchange) {
        return BindingBuilder.bind(westOrdersQueue)
                .to(federatedOrdersExchange).with(KEY);
    }
}
```

Với Spring Boot starter AMQP thông thường, `RabbitAdmin` có thể khai báo các bean `Declarable` lúc mở connection. Không tự bật Federation chỉ vì có bean exchange: phải cấu hình upstream/policy **ở broker West** như mục 7–8.

**Producer East:**

```java
import java.util.UUID;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Service;

@Service
@Profile("east")
public class EastOrderPublisher {
    private final RabbitTemplate template;

    public EastOrderPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public String publishCreated(String orderId) {
        String eventId = UUID.randomUUID().toString();
        template.convertAndSend(
                FederationDemoTopology.EXCHANGE,
                FederationDemoTopology.KEY,
                "eventId=" + eventId + ";orderId=" + orderId);
        return eventId;
    }
}
```

**Consumer West:**

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Component;

@Component
@Profile("west")
public class WestOrderListener {
    @RabbitListener(queues = FederationDemoTopology.QUEUE_WEST)
    public void onCreated(String payload) {
        // Demo: in payload. Production: parse schema, kiểm tra tenant/eventId,
        // xử lý idempotent trong transaction và lưu dấu vết đã xử lý.
        System.out.println("West received: " + payload);
    }
}
```

**Lưu ý về ví dụ:**

- `convertAndSend` thành công đồng bộ chưa bảo đảm publisher confirm đã được nhận; code production cần xử lý confirms/returns và outbox khi có yêu cầu độ bền dữ liệu.
- Không phụ thuộc thứ tự nhận tuyệt đối xuyên hai broker/WAN hoặc giữa nhiều consumer đồng thời.
- Với bean `@RabbitListener`, cần starter AMQP và auto-configuration listener phù hợp; Spring Boot thông thường sẽ xử lý.
- Trong lab CLI đã tạo exchange/queue trước, `RabbitAdmin` khai báo lại cùng tên và thuộc tính tương đương sẽ không tạo đối tượng thứ hai; mismatch durable/type/arguments có thể gây `PRECONDITION_FAILED`.

## 10. Exchange federation: binding propagation và “không tự phát lại quá khứ”

Dòng thời gian:

```text
T0  East có exchange lab.fed.events nhưng West chưa có binding.
T1  West tạo queue và binding orders.created.
T2  Federation link tiếp nhận thay đổi binding từ West.
T3  East có internal upstream queue đã bind tương ứng.
T4  Producer East publish event E1.
T5  Internal upstream queue nhận E1, link chuyển E1 tới West.
T6  West exchange route E1 vào lab.fed.created.
```

Nếu producer gửi `E0` **trước T2–T3**, message đó có thể không nằm trong upstream buffer và sẽ **không được Federation phát lại** chỉ vì sau này có binding. Thời điểm routing được áp dụng theo trạng thái binding đã có ở nguồn.

Vì thế:

- Trong **khởi tạo dịch vụ**, bật downstream topology và federation link trước khi bắt đầu publisher cần đảm bảo mọi sự kiện được chuyển.
- Trong **blue/green deployment**, lập kế hoạch cutover và buffering; không giả định Federation tự “backfill” những sự kiện đã qua mà không có queue nào giữ.
- Khi **tháo binding**, thay đổi truyền bất đồng bộ; có cửa sổ để message tiếp tục được chuyển trước khi upstream nhận cập nhật.
- Internal upstream queue là tài nguyên do plugin quản lý; không xem nó như queue nghiệp vụ để consumer ứng dụng tự ý consume/purge.

Exchange federation hoạt động với các exchange types built-in như direct/topic/fanout, nhưng **default exchange** (tên rỗng) và **internal exchange** không được federate theo cách này. Khi federate nhiều exchange với nhau, nên dùng **cùng exchange type** để tránh định tuyến khó dự đoán.

## 11. Queue federation: kịch bản “đưa công việc tới nơi có người xử lý”

Một hệ thống có hàng đợi `lab.shared.jobs` tại hai broker, cần cho West hỗ trợ khi East hết consumer.

**Điều kiện tối thiểu:**

1. East có queue `lab.shared.jobs`, producer publish task vào queue đó qua exchange/binding phù hợp.
2. West có **queue local cùng tên**, một `@RabbitListener` đang consume từ queue West.
3. West có upstream parameter chỉ tới East và policy `--apply-to queues` khớp `lab.shared.jobs`.
4. East **không có local consumer** cho queue đó khi cần chuyển công việc.
5. Link đã kết nối và có đủ quyền để consume upstream và chuyển message downstream.

Trên **West broker lab**, giả sử đã tạo queue `lab.shared.jobs` ở cả East và West, hãy tạo một upstream **riêng cho queue federation**. Không sử dụng upstream `east-origin` vốn được thiết kế cho exchange federation:

```bash
docker exec lab-fed-west rabbitmqctl set_parameter federation-upstream east-jobs \
  '{"uri":"amqp://fed_lab:LAB_ONLY_PASSWORD@lab-fed-east:5672/%2F","queue":"lab.shared.jobs","ack-mode":"on-confirm","reconnect-delay":5}'

docker exec lab-fed-west rabbitmqctl set_policy lab-federate-jobs \
  '^lab\.shared\.jobs$' \
  '{"federation-upstream":"east-jobs"}' \
  --apply-to queues --priority 20
```

**Điểm phải hiểu khi thử nghiệm:**

- Không dùng `RabbitTemplate.receiveAndConvert("lab.shared.jobs")` trên West như cách tạo remote demand. Nó là polling/`basic.get`, không kích hoạt tìm message ở upstream khi queue local đang rỗng.
- Phải tạo **consumer đăng ký dài hạn** (ví dụ `@RabbitListener`) trên West để link có cơ sở chuyển việc.
- Khi East còn local consumer, RabbitMQ ưu tiên phục vụ consumer ở East, nên West có thể **chưa** lấy được message đó.
- Queue federation không tự propagate binding; upstream queue cần tồn tại và có đường route của nó.
- Muốn phân phối công việc hai chiều, cần thiết kế federated queue peers và link ở cả hai phía; không bật ngẫu nhiên trước khi kiểm tra tác động duplicate/loop và ownership.

**Không coi hai queue cùng tên là cùng một hàng đợi về mặt dữ liệu.** Message vẫn thuộc một broker tại từng thời điểm, được di chuyển khi điều kiện federation thỏa; không có shared metadata/quorum xuyên hai broker.

## 12. Federation có bảo đảm delivery chính xác một lần không?

**Không.** Federation dùng giao thức AMQP bất đồng bộ và có các chế độ ACK để quản lý rủi ro mất message giữa hai broker, nhưng không thể tạo exactly-once end-to-end chỉ từ một plugin.

### 12.1. `ack-mode` của Federation link

| Chế độ | Khi nào xác nhận upstream? | Đánh đổi |
| --- | --- | --- |
| `on-confirm` (**mặc định**) | Sau khi phía downstream xác nhận publish | An toàn hơn khi sự cố mạng/broker, nhưng có thể redeliver/duplicate khi xác nhận bị mất |
| `on-publish` | Sau khi message đã được publish tới downstream, chưa cần đợi confirm | Nhanh hơn nhưng có nguy cơ mất dữ liệu khi sự cố sau publish trước khi lưu chắc chắn |
| `no-ack` | Không dùng acknowledgements cho delivery trên link | Có nguy cơ mất message cao hơn khi đứt kết nối |

Chọn `on-confirm` cho luồng kinh doanh cần độ tin cậy; tuy nhiên nó vẫn phụ thuộc độ bền nguồn/đích, queue type, trạng thái broker, expiry và publisher/consumer bên ứng dụng.

### 12.2. Một sự cố tạo duplicate như thế nào?

```mermaid
sequenceDiagram
    participant U as East upstream queue
    participant L as Federation link
    participant D as West broker
    participant C as West consumer
    U->>L: deliver E (chưa ACK)
    L->>D: republish E
    D--xL: confirm ACK bị mất vì WAN đứt
    Note over L: Không chắc downstream đã giữ E
    L--xU: Không gửi được ACK upstream
    Note over U: E có thể còn để chuyển lại
    L->>D: reconnect, republish E
    D->>C: có thể nhận hai delivery E
```

Điểm đúng là **at-least-once trong điều kiện cấu hình/độ bền phù hợp**, không phải exactly-once. Khi downstream nhận duplicate, ứng dụng nên dùng:

- `eventId` ổn định từ producer gốc, không tạo ID mới ở từng hop.
- Inbox/deduplication table có unique constraint theo `eventId` và tenant.
- Business transaction xử lý idempotent, commit trước consumer ACK.
- Correlation/trace ID để liên kết event gốc với các lần forwarding.
- DLQ/poison message handling và retry có giới hạn.

Publisher confirms từ producer East chỉ xác nhận East broker đã xử lý publish, **không đồng nghĩa** West đã có message hoặc đã xử lý nghiệp vụ. Nếu cần xác nhận end-to-end, phải có receipt/business acknowledgement riêng do West phát về theo hợp đồng.

## 13. WAN outage: message được đệm ở đâu và giới hạn bao lâu?

Khi mạng East ↔ West bị ngắt:

- **Exchange federation:** internal upstream queue trên **East** có thể tiếp tục đệm những message vẫn được route vào nó. Khả năng giữ lại phụ thuộc queue type, độ bền, quota, TTL, liên kết/binding và lifecycle của tài nguyên.
- **Queue federation:** message tại queue East có thể chờ consumer East hoặc chờ West đủ điều kiện lấy; không tự có bản sao ở cả hai nơi.
- **Ứng dụng West:** các queue West và consumer địa phương vẫn xử lý message **đã đến West**.
- **Producer East:** có thể tiếp tục gửi tới broker East nếu local broker còn sẵn sàng, nhưng sự kiện chưa chắc đã tới West ngay.
- **Liên kết:** thường cố nối lại, nhưng nếu failure rate quá cao, nguồn queue/exchange biến mất hoặc policy bị xóa thì link có thể dừng; phải giám sát và điều tra, không giả định retry mãi mãi.

### 13.1. Các tham số cần hiểu

| Tham số Federation upstream | Phạm vi | Ý nghĩa |
| --- | --- | --- |
| `uri` | Cả exchange/queue | Endpoint(s) AMQP của upstream |
| `reconnect-delay` | Cả hai | Khoảng chờ giữa các lần reconnect, mặc định 1 giây |
| `prefetch-count` | Cả hai | Số delivery chưa ACK tối đa trên link, mặc định 1000 |
| `ack-mode` | Cả hai | `on-confirm`, `on-publish`, `no-ack` |
| `max-hops` | Chỉ exchange | Số hop Federation tối đa, mặc định 1 |
| `queue-type` | Exchange | Kiểu internal upstream queue, mặc định classic |
| `resource-cleanup-mode` | Exchange | Có xóa internal upstream queue khi link ngừng hay giữ lại |
| `expires` | Exchange | Thời gian internal queue có thể bị xóa khi link disconnected |
| `message-ttl` | Exchange | TTL của message trong internal upstream queue |
| `exchange` | Exchange | Tên upstream exchange nếu khác downstream |
| `queue` | Queue | Tên upstream queue nếu khác downstream |

**Cần đặc biệt thận trọng khi chỉnh `queue-type` của internal upstream queue:** theo RabbitMQ, thay từ classic sang quorum có thể xóa và tạo lại internal queue, gây mất message hoặc làm một số message không có route trong thời gian chuyển. Không áp dụng trực tiếp trên production mà không có migration/runbook và kiểm tra `resource-cleanup-mode`.

**`expires` không phải retry timeout.** Nó liên quan vòng đời internal upstream queue khi link disconnected. Nếu queue hết hạn và bị xóa trong lúc WAN vẫn mất, những message đệm có thể mất. Tương tự, `message-ttl` có thể làm message expire. Đừng hứa “Federation sẽ lưu mọi message vô hạn” chỉ vì `reconnect-delay` được cấu hình.

### 13.2. RPO/RTO và khả năng chịu lỗi

Khi đặt yêu cầu vận hành, định nghĩa:

- **RPO:** Có chấp nhận mất message nào khi WAN/cluster hỏng? Nếu không, source/outbox và broker durability cần được thiết kế riêng.
- **RTO:** Sau khi link phục hồi, backlog được chuyển hết trong bao lâu? Phụ thuộc WAN throughput, prefetch và tài nguyên.
- **Lag:** Tuổi message lâu nhất đang chờ chuyển, không chỉ queue length.
- **Backpressure:** Khi West chậm, East buffer tăng đến giới hạn nào? Có chính sách ưu tiên, TTL hoặc chặn upstream không?
- **SLO:** Độ trễ từ event publish ở East đến business commit ở West khác thời gian tạo connection.

## 14. Multi-hop, vòng lặp và duplicate khi có nhiều đường đi

Với ba region East, West, Central:

```mermaid
flowchart LR
    E{{"Exchange East"}} -->|"link 1"| W{{"Exchange West"}}
    E -->|"link 2"| C{{"Exchange Central"}}
    C -->|"đường thứ hai tới West"| W
```

Nếu Federation cấu hình nhiều đường đến cùng exchange đích, `max-hops > 1` có thể cho phép event từ East tới West theo cả tuyến trực tiếp và tuyến qua Central. Plugin dùng cơ chế chống vòng lặp quay lại cùng node, nhưng **không bảo đảm loại trùng trong mọi đồ thị nhiều đường**.

- Mặc định `max-hops=1` giúp giới hạn lan truyền một bước, thường phù hợp cho topology sao một chiều.
- Chỉ tăng `max-hops` khi thực sự cần multi-hop, đã vẽ sơ đồ các đường và kiểm chứng duplicate.
- Không tạo vòng liên kết hai chiều chỉ để “có dự phòng” nếu không định nghĩa đúng event ownership/route.
- Dù plugin ngăn vòng lặp vô hạn, ứng dụng vẫn nên **idempotent**.
- Mỗi link dùng tài nguyên connection, upstream buffer, policy, credentials và metric; nhiều đường đi làm vận hành khó hơn.

Queue federation có tính chất luân chuyển workload khác exchange federation; không dùng khái niệm `max-hops` dành riêng cho exchange để suy ra queue federation luôn chỉ chuyển một lần.

## 15. Bảo mật liên kết broker độc lập

Federation link là một **AMQP client** do downstream tạo để kết nối upstream. Vì thế áp dụng các nguyên tắc bảo mật như cho một ứng dụng dịch vụ:

### 15.1. Tách môi trường và vhost

- **Mỗi site** có broker/cluster và vhost riêng; tên queue/exchange có thể trùng nhưng dữ liệu không tự chia sẻ.
- Định nghĩa account chuyên dụng trên **upstream vhost**, chỉ cấp đúng quyền cần để đọc/khai báo internal queue/binding và publish/consume theo cơ chế Federation.
- Không dùng `guest/guest` cho kết nối WAN: mặc định `guest` bị hạn chế kết nối từ loopback.
- Không mở Management UI/HTTP API công khai chỉ để hỗ trợ Federation; link trao đổi bằng AMQP.
- Dùng firewall allowlist nguồn West → upstream AMQP TLS, không mở Erlang EPMD/distribution giữa các broker độc lập.

### 15.2. TLS và chứng chỉ

Trong môi trường thật, sử dụng URI `amqps://hostname:5671/vhost` và cấu hình CA, certificate/key khi yêu cầu mTLS, hostname verification theo hướng dẫn RabbitMQ. Những file certificate là bí mật cần phân quyền chặt; không tắt `verify_peer` như một “cách sửa nhanh” trong production.

Với một upstream cluster có nhiều node, URI có thể là **mảng URI** trong cùng upstream parameter:

```json
{
  "uri": [
    "amqps://east-a.internal.example:5671/%2F",
    "amqps://east-b.internal.example:5671/%2F",
    "amqps://east-c.internal.example:5671/%2F"
  ],
  "ack-mode": "on-confirm",
  "reconnect-delay": 5
}
```

Đây là **mô tả cấu trúc**: thực tế phải bổ sung credentials/TLS trust và các tham số xác thực theo giải pháp secrets của doanh nghiệp. Các URI trong **một upstream** phải cùng trỏ tới **một upstream cluster**, vì link chọn **một** URI khi kết nối. Muốn federate từ **hai cluster East và Central độc lập đồng thời**, tạo **hai upstream parameter riêng** hoặc upstream set gồm hai upstream đó.

### 15.3. Cảnh báo về metadata và quyền

- Upstream URI/username/password có thể xuất hiện trong runtime parameter và definitions export nếu không được bảo vệ. Kiểm soát API/CLI, logging và backup.
- Federation chuyển **payload thật**, có thể chứa thông tin khách hàng và tenant. Cần data classification và chính sách cho phép dữ liệu qua region.
- Tùy cấu hình, thuộc tính `user-id` đã xác thực của message có thể được xử lý đặc biệt khi đi qua link. Không bật `trust-user-id=true` trừ khi thật sự tin upstream và toàn bộ upstream của nó.
- Không cho bên downstream quyền cấu hình Federation từ người dùng ứng dụng thông thường: thay policy có thể tạo luồng dữ liệu đi qua biên tin cậy.

## 16. Theo dõi, chẩn đoán và khôi phục Federation

### 16.1. Quan sát link và policy

Trên **downstream node/cluster** có plugin:

```bash
rabbitmqctl federation_status
rabbitmqctl list_parameters --formatter=pretty_table
rabbitmqctl list_policies
rabbitmq-diagnostics -s listeners
```

`federation_status` trả về link trên **node đang được truy vấn**, không nhất thiết toàn bộ link của một cluster nhiều node. Management plugin Federation có thể hiển thị/thu thập trạng thái theo cách khác. Khi downstream cluster có nhiều node, exchange federation link có thể chuyển sang node khác khi node giữ link chết; queue federation link thường chạy trên node chứa downstream queue hoặc leader tương ứng.

### 16.2. Ma trận sự cố

| Triệu chứng | Nguyên nhân khả dĩ | Điều cần kiểm tra |
| --- | --- | --- |
| Không thấy link nào | Chưa enable plugin, không có upstream, policy không match | `rabbitmq-plugins`, parameters, regex, `apply-to` |
| Link lỗi authentication | URI sai, thiếu user/vhost permission, `guest` bị loopback-only | Account upstream, vhost, ACL |
| Link lỗi TLS | CA/cert/SAN mismatch, node không nghe 5671 | TLS verification, broker listener, firewall |
| East publish có, West queue luôn rỗng | Binding West thiếu, propagate chưa xong, upstream exchange khác tên | Exchange type, routing key, binding, link status |
| West nhận chậm sau WAN outage | Backlog internal upstream queue lớn | Link throughput, prefetch, bandwidth, disk alarm |
| Message duplicate sau reconnect | Confirm/ACK của link mất, đường federation chồng | `ack-mode`, topology, idempotency |
| Queue federation West không lấy message | East còn local consumer, West không có consumer lâu dài | Consumer count hai phía, không dùng `basic.get` |
| Policy mới không có tác dụng | Policy khác priority cao hơn đang match | `list_policies`, priority, pattern |
| Link dừng sau sửa upstream | Source exchange/queue mất, đổi policy, lỗi lặp quá dày | Logs, `reconnect-delay`, quyền |
| Message biến mất trong thời gian outage | `expires`, `message-ttl`, resource cleanup, queue durability/overflow | Effective policy, internal buffer, DLX, disk |
| Broker West được kết nối nhưng không có business result | App chưa xử lý/ACK, queue hoặc consumer lỗi | End-to-end eventId, ACK, DB, DLQ |

**Một policy trùng ưu tiên:** RabbitMQ chỉ áp dụng **một user policy hiệu lực** cho đối tượng. Nếu nhiều policy cùng match và priority bằng nhau, kết quả chọn có thể không xác định. Vì thế cần dùng pattern hẹp và priority rõ ràng; không giả định hai policy Federation và TTL sẽ tự hợp nhất. Có thể cần đưa các key policy cần thiết vào cùng definition khi cùng scope.

### 16.3. Những metric cần có

- Số link đang chạy/lỗi và thời gian ở trạng thái lỗi.
- Connection/reconnect failures, thời gian khôi phục sau outage.
- Queue depth của internal upstream queue (exchange federation), trong phạm vi quan sát được.
- Tốc độ publish vào nguồn, tốc độ chuyển qua link, tốc độ downstream consume.
- Tuổi message/backlog và tỷ lệ message hết hạn hoặc dead-letter.
- Publisher confirm latency/nacks, consumer ACK, redelivery/duplicate.
- Số sự kiện có ở East nhưng chưa có business receipt ở West (nếu nghiệp vụ yêu cầu).
- CPU/RAM/disk alarms và network bandwidth trên **cả hai** site.

Mục tiêu là theo dõi **luồng end-to-end**, không chỉ có một đèn xanh “link connected”.

## 17. Kịch bản kiểm thử thực tế

### A. Sao chép sự kiện bằng exchange federation

1. Dùng lab hai broker ở mục 8.
2. Tạo downstream binding `orders.created`, bật link và chờ trạng thái running.
3. Gửi event có `eventId` cố định tại East.
4. Xác minh West queue nhận đúng payload và routing key.
5. Gửi key `payments.captured` chưa có binding và so sánh kết quả.

**Đạt:** Chỉ message đúng nhu cầu binding được chuyển; một publish không tự gửi vào mọi queue remote.

### B. Binding được thêm **sau** khi publish

1. Chưa tạo West binding, gửi event E0.
2. Thêm West binding, đợi link propagate.
3. Gửi event E1.
4. Kiểm tra E1 đến West, nhưng không mặc định E0 sẽ được replay.

**Đạt:** Hiểu exchange không phải log và thay đổi binding mang tính bất đồng bộ.

### C. Cắt WAN trong lúc link đang chuyển

1. Trên **network lab**, chặn riêng đường West → East; không thay firewall production.
2. Publish N event có `eventId` vào East sau khi upstream buffer/binding đã ổn định.
3. Quan sát link down, internal queue/backlog ở East theo cấu hình.
4. Cho mạng hồi phục, theo dõi lag và số event xử lý tại West.
5. Chấp nhận duplicate delivery và kiểm tra side effect idempotent.

**Đạt:** Phân biệt reconnect với bảo toàn dữ liệu, xác định giới hạn buffer/TTL.

### D. Thử `on-confirm` so với `on-publish`

1. Trên hai broker test, so sánh cấu hình link `ack-mode`.
2. Mô phỏng mất kết nối gần thời điểm downstream confirm.
3. Quan sát duplicate/loss có thể xảy ra và độ trễ.
4. Kết luận mode nào phù hợp luồng nghiệp vụ cần bảo đảm.

**Đạt:** Giải thích được khi nào upstream ACK và vì sao `on-confirm` không tạo exactly-once.

### E. Queue federation và consumer locality

1. Tạo `lab.shared.jobs` trên East/West.
2. Bật queue federation West → East.
3. Khi East có local consumer, publish một job rồi quan sát việc xử lý tại East.
4. Dừng East consumer, giữ West consumer **lâu dài**.
5. Publish job mới và chờ West lấy việc qua federation.
6. Dùng `basic.get` trên West khi queue local rỗng để chứng minh polling không yêu cầu fetch remote.

**Đạt:** Queue federation là **move when needed**, không phải broadcast.

### F. Hai downstream từ một upstream

1. Thêm Central downstream nhận cùng exchange nguồn East.
2. Mỗi downstream khai báo queue và binding riêng.
3. Gửi event có ID duy nhất vào East.
4. Xác minh West và Central mỗi bên có bản sao vào queue cục bộ theo binding.
5. Đo WAN traffic và internal upstream queue count.

**Đạt:** Exchange federation hỗ trợ fanout giữa site và có chi phí nhân bản tài nguyên/dữ liệu.

### G. Multi-hop và đường trùng

1. Tạo topology lab East → West và East → Central → West.
2. Kiểm thử với `max-hops=1` và `max-hops=2`.
3. Quan sát message có thể đến West theo nhiều tuyến khi cho phép multi-hop.
4. Áp dụng dedup ở consumer và thu hẹp topology để tránh chuyển dư thừa.

**Đạt:** Không đồng nhất chống vòng lặp của plugin với exactly-once delivery.

### H. Sai policy hoặc sai upstream URI

1. Sửa pattern policy để **không khớp** tên exchange và quan sát link không được tạo.
2. Khôi phục pattern; thử thông tin xác thực hoặc vhost sai **chỉ trên lab**.
3. Phân biệt lỗi auth với lỗi WAN và lỗi binding.
4. Theo dõi `federation_status`/node logs và sửa đúng nguyên nhân.

**Đạt:** Điều tra theo upstream → policy → resource → binding → link → consumer thay vì tăng retry vô hạn.

## 18. Vận hành và chiến lược triển khai an toàn

Một kế hoạch đưa Federation vào môi trường thật nên đi theo thứ tự:

1. **Xác định semantic:** event replication hay queue workload sharing? Nếu cần sao chép mỗi sự kiện tới mọi site, không chọn queue federation.
2. **Chọn failure domains:** site/cluster độc lập; tránh gộp cluster qua WAN chỉ vì có nhiều RabbitMQ node.
3. **Định nghĩa ownership:** ai quản lý upstream exchange, downstream exchange/queue, policy, TLS secrets, schema và ACL?
4. **Provision topology trước:** exchange/queue/binding ở mỗi site; chọn đúng queue type, TTL/DLX và độ bền.
5. **Cấu hình liên kết hẹp:** một upstream và một policy match chính xác tài nguyên cần chuyển. Tránh regex rộng và nhiều upstream ngoài ý muốn.
6. **Bảo mật:** AMQPS, xác minh cert, service account vhost-specific, firewall egress/ingress, data residency.
7. **Chọn reliability:** `ack-mode=on-confirm` nếu cần, publisher confirms tại nguồn, message persistence, queue durability, idempotent consumers/outbox.
8. **Kiểm tra WAN outages:** thời gian đệm, tài nguyên internal queue, `expires`, `message-ttl`, backlog và khả năng bắt kịp sau khi hồi phục.
9. **Giám sát:** link status, backlog/lag, throughput, consumer ACK, DLQ, business receipts.
10. **Rollout theo giai đoạn:** test → canary một exchange/binding → mở rộng; có rollback policy/link nhưng **không** tự xóa internal buffer chứa dữ liệu cần giữ.
11. **Rà soát topology đa site:** tránh vòng lặp, duplicate route, upstream set có URI trỏ nhầm cluster, policy conflict.
12. **Diễn tập khôi phục:** node failure tại upstream/downstream, TLS rotation, reconfiguration và replay từ source nếu cần.

### 18.1. Không tháo Federation policy tùy tiện khi còn backlog

Federation policy và upstream configuration là runtime parameters và có thể thay đổi khi broker đang chạy. Tuy nhiên, xóa/đổi link có thể làm internal upstream queue bị cleanup theo chính sách, hoặc dừng nhận những message đang chờ. Trước khi `clear_policy` hoặc sửa `queue-type`/`resource-cleanup-mode`:

- Kiểm tra backlog, số message in-flight, ACK/confirm và mục tiêu RPO.
- Xem tài liệu phiên bản RabbitMQ về vòng đời internal upstream queue.
- Lên lịch thời điểm cutover, ghi lại cách khôi phục nếu muốn giữ message.
- Không kết luận “clear policy chỉ tắt mạng” mà không ảnh hưởng queue nội bộ.

Khi thử nghiệm trên vhost test với queue rỗng, có thể gỡ policy:

```bash
rabbitmqctl clear_policy lab-federate-events
rabbitmqctl clear_parameter federation-upstream east-origin
```

Cú pháp thao tác quản trị có thể thay đổi chi tiết theo phiên bản/tool; cần kiểm tra `rabbitmqctl help` và chỉ sử dụng trên môi trường do bạn sở hữu.

## 19. Câu hỏi tự kiểm tra

1. Vì sao Federation không giống việc join hai broker thành một RabbitMQ cluster?
2. Broker nào được gọi là **upstream**, broker nào là **downstream** trong luồng East → West?
3. Vì sao upstream parameter và federation policy thường được cấu hình trên downstream?
4. Exchange federation có sao chép **tất cả** message của upstream exchange trong mọi trường hợp không?
5. Binding West được propagate về East theo hướng nào và với đặc tính nhất quán gì?
6. Vì sao message gửi **trước khi binding/link sẵn sàng** có thể không được Federation chuyển về sau?
7. Queue federation khác exchange federation ở nguyên tắc **copy** và **move** như thế nào?
8. East còn local consumer thì một federated queue ở West chắc chắn lấy được job đó không?
9. Vì sao `basic.get` ở queue West không tạo nhu cầu kéo job từ East?
10. Khi nào nên dùng Shovel thay vì queue federation?
11. `ack-mode=on-confirm` xác nhận upstream ở thời điểm nào?
12. Vì sao chế độ `on-confirm` vẫn có thể sinh duplicate sau WAN outage?
13. Publisher confirm ACK tại East có bảo đảm consumer West xử lý thành công không?
14. `expires` và `message-ttl` liên quan internal upstream queue như thế nào?
15. Vì sao thay `queue-type` internal buffer cần phương án dữ liệu?
16. Một upstream chứa nhiều URI nên trỏ tới nhiều node của **một cluster** hay nhiều cluster độc lập?
17. Vì sao không mở Erlang distribution ports giữa hai broker chỉ để dùng Federation?
18. Mặc định `max-hops` bằng bao nhiêu và có thay thế dedup ở consumer không?
19. Làm sao phân biệt lỗi policy không match với lỗi TLS/credentials?
20. Vì sao mỗi site có thể cần vhost/ACL và dữ liệu retention khác nhau?
21. Làm sao đo end-to-end lag East → West thay vì chỉ xem link “running”?
22. Điều kiện nào khiến `clear_policy` không phải thao tác an toàn nếu internal upstream queue còn backlog?
23. Nếu West cần xử lý event cũ từ trước khi bật Federation, cần bổ sung cơ chế gì?
24. Khi nào federation across WAN là lựa chọn phù hợp hơn một RabbitMQ cluster duy nhất?

## Tài liệu tham khảo

- [RabbitMQ — Federation Plugin](https://www.rabbitmq.com/docs/federation)
- [RabbitMQ — Federated Exchanges](https://www.rabbitmq.com/docs/federated-exchanges)
- [RabbitMQ — Federated Queues](https://www.rabbitmq.com/docs/federated-queues)
- [RabbitMQ — Federation Reference: Upstream Parameters and Policies](https://www.rabbitmq.com/docs/federation-reference)
- [RabbitMQ — Distributed RabbitMQ: Federation, Clustering and Shovels](https://www.rabbitmq.com/docs/distributed)
- [RabbitMQ — Shovel Plugin](https://www.rabbitmq.com/docs/shovel)
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Publisher Confirms and Consumer Acknowledgements](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Policies and Operator Policies](https://www.rabbitmq.com/docs/policies)
- [RabbitMQ — Access Control](https://www.rabbitmq.com/docs/access-control)
- [Spring AMQP — Sending Messages with RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/sending-messages.html)
- [Spring AMQP — Consuming Messages with @RabbitListener](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven.html)
