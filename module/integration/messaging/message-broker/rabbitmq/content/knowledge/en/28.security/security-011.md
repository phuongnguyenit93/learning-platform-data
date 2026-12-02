# User tags khác quyền đọc, ghi tài nguyên như thế nào

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **user tags** (`management`, `policymaker`, `monitoring`, `administrator`) với **resource permissions** (`configure`, `write`, `read`) trong RabbitMQ.
2. Giải thích vì sao một user **không có tag** vẫn có thể publish/consume qua AMQP, trong khi user mang tag `administrator` **không tự động** được `basic.publish` vào một exchange chưa được cấp quyền.
3. Hiểu phạm vi của tag trong **Management UI/HTTP API**, phạm vi của các regex trong **virtual host**, và lý do không dùng tag để thay thế quyền resource.
4. Tạo nhóm tài khoản publisher, consumer, monitoring, policymaker và administrator có quyền tối thiểu; xác minh bằng RabbitMQ CLI.
5. Kiểm thử riêng khả năng truy cập UI, thao tác quản trị và thao tác AMQP; nhận diện `ACCESS_REFUSED`, lỗi vhost và các nguy cơ cấp quyền quá rộng.
6. Thiết kế quy trình vận hành an toàn: không dùng administrator cho runtime, quản lý credentials/TLS, audit, thay đổi tags, thu hồi và kiểm thử lại quyền.

Đây là bài thuộc chương **Bảo mật** của module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`. Module đào sâu kiến trúc gửi nhận bất đồng bộ với RabbitMQ, từ exchange, queue, binding và routing đến Java/Spring AMQP, publisher confirm, consumer acknowledgement, retry, dead-letter, quorum queue và vận hành cluster. Bài này tập trung vào một khác biệt dễ gây lỗi cấu hình: **quyền đăng nhập giao diện quản trị không đồng nghĩa quyền đọc/ghi message**.

> **Kết luận trước:** **User tags** quyết định một người dùng được truy cập và thực hiện những nhóm chức năng nào qua **Management UI/HTTP API**. **Resource permissions** quyết định người dùng được **configure, write, read** đối với tên exchange/queue trong **một vhost cụ thể**. Cả hai là các lớp ủy quyền **riêng**, phải kết hợp theo thao tác thực tế.

## 1. Ba câu hỏi độc lập của hệ thống phân quyền

Khi một ứng dụng hoặc người vận hành truy cập RabbitMQ, cần phân biệt:

| Câu hỏi | Cơ chế kiểm soát | Ví dụ |
| --- | --- | --- |
| **Bạn là ai?** | Authentication: username/password, OAuth 2, TLS client certificate tùy backend | `svc-orders` xác thực thành công |
| **Bạn được thao tác message/resource nào?** | Per-vhost permissions `configure`/`write`/`read`, có thể thêm topic permissions | `svc-orders` chỉ được write vào `orders.events.x` |
| **Bạn được làm gì trên Management UI/HTTP API?** | User tags kết hợp với resource permissions và vhost scope | `ops-observer` có tag `monitoring` để xem metrics |

Hai tình huống tương phản:

- Một Java consumer không có bất kỳ tag nào nhưng có `read` trên `inventory.orders.q`: nó **vẫn nhận message** qua AMQP bình thường; nó **không thể đăng nhập Management UI** nếu không có tag phù hợp.
- Một tài khoản có tag `monitoring`, nhưng regex `configure=^$`, `write=^$` và `read=^$`: tài khoản có thể được dùng để quan sát thống kê quản trị, nhưng **không có quyền publish/consume/declare** những queue/exchange thông thường.

~~~mermaid
flowchart TD
    U["RabbitMQ user đã xác thực"] --> P{"Đường truy cập?"}
    P -->|AMQP 0-9-1 Java/Spring| V{"Có quyền vào vhost?"}
    V -->|Không| DENY["Từ chối"]
    V -->|Có| ACL{"configure/write/read<br/>regex match resource?"}
    ACL -->|Có| MSG["Cho phép AMQP operation"]
    ACL -->|Không| DENY
    P -->|Management UI/HTTP API| TAG{"Có user tag phù hợp?"}
    TAG -->|Không| DENY
    TAG -->|Có| SCOPE["Kiểm tra chức năng của tag<br/>và vhost/resource permissions"]
    SCOPE --> API["Cho phép đúng thao tác API/UI"]
~~~

**Không dùng tag để suy ra quyền trên exchange/queue.** Một account có tag `administrator` có quyền **quản trị user và ACL qua Management API**; nó có thể tự cấp thêm resource permissions nếu đủ quyền quản trị, nhưng **chính cái tag** không trực tiếp biến mọi `basic.publish` hay `basic.consume` thành hợp lệ.

## 2. User tags là gì?

User tags là nhãn gắn cho danh tính RabbitMQ, thường dùng bởi **management plugin** để phân quyền UI và HTTP API. Người dùng mới được tạo trong internal backend mặc định **không có tag nào**. Các tag thông dụng là:

| Tag | Khả năng qua Management UI/HTTP API | Cần lưu ý |
| --- | --- | --- |
| *(Không có tag)* | Không truy cập management plugin | Vẫn có thể publish/consume qua AMQP nếu được cấp resource permissions |
| `management` | Đăng nhập UI, xem queue/exchange/binding ở các vhost được cấp quyền; xem thống kê tương ứng và các connection/channel của bản thân | Không mặc nhiên được thao tác trên mọi resource |
| `policymaker` | Quyền của `management` **và** quản lý policies/parameters trong những vhost được truy cập | Sửa policy có thể ảnh hưởng TTL, DLX, max-length; không phải tag chỉ-đọc |
| `monitoring` | Quyền của `management` **và** xem thêm chỉ số cluster/node, danh sách vhost, connection/channel và thống kê tổng thể | Có khả năng **quan sát rộng** hơn, không phải quyền publish/consume |
| `administrator` | Tổng hợp quyền `policymaker` và `monitoring`; thêm quản lý users, vhosts, permissions và có thể đóng connection người khác | Có thể **tự leo quyền tài nguyên bằng cách sửa ACL**; không dùng cho app runtime |

### Hai điều dễ suy luận sai

**Một:** `monitoring` không phải “cao hơn” `policymaker` theo cùng một trục. Monitoring mở rộng khả năng **quan sát**, còn policymaker mở rộng khả năng **sửa policy**. `administrator` kết hợp các khả năng đó. Với một nhu cầu cụ thể, chọn **một tag thấp nhất đáp ứng đúng mục tiêu**, thay vì luôn gắn thêm nhiều tags.

**Hai:** user mang tag `monitoring` có thể nhìn thấy thông tin tổng thể như danh sách vhost và chỉ số node ngoài các vhost mà nó đăng nhập AMQP được; tuy nhiên **thông tin chi tiết đối tượng, thao tác trên queue/exchange** vẫn chịu hạn chế từ phạm vi vhost và resource permissions. Không mặc định “có monitoring ⇒ đọc được payload của mọi queue”.

### Tag không phải permission của giao thức AMQP

Không có AMQP command `basic.publish` hoặc `basic.consume` nào “hỏi user có tag monitoring không” để quyết định quyền gửi/nhận. RabbitMQ kiểm tra operation với vhost/resource authorization; user tags không cấp thêm các permission đó. Quy tắc áp dụng cho Java Client, `RabbitTemplate` và `@RabbitListener` như nhau.

## 3. Resource permissions: configure, write, read

Đây là bộ ba **regular expressions theo từng virtual host**:

~~~text
rabbitmqctl set_permissions -p VHOST USER CONFIGURE_REGEX WRITE_REGEX READ_REGEX
~~~

| Quyền | AMQP operation phổ biến | Resource được kiểm tra |
| --- | --- | --- |
| `configure` | `exchange.declare` / `exchange.delete`, `queue.declare` / `queue.delete` | **Tên exchange** hoặc **tên queue** |
| `write` | `basic.publish` | **Tên exchange** đích |
| `read` | `basic.consume`, `basic.get`, `queue.purge` | **Tên queue** |
| `write` + `read` | `queue.bind` / `queue.unbind` | **Write trên queue đích** + **read trên exchange nguồn** |
| `write` + `read` | `exchange.bind` / `exchange.unbind` | **Write trên exchange đích** + **read trên exchange nguồn** |

Vì vậy:

- **Publisher** thường chỉ cần `write` trên exchange mà nó gửi tới.
- **Consumer** thường chỉ cần `read` trên queue của mình.
- **Provisioner** tạo exchange/queue/binding cần `configure` cùng các quyền bổ sung cho binding.
- User chỉ có tag `administrator` nhưng chưa có permission trên một vhost không mặc nhiên thao tác được các tài nguyên của vhost ấy qua AMQP.

### Regex đúng nghĩa

| Regex | Ý nghĩa |
| --- | --- |
| `^$` | Không khớp tên resource thông thường; dùng khi **không cấp** loại quyền tương ứng |
| `.*` | Khớp mọi tên, **quá rộng** cho service account thông thường |
| `^lab\.orders\.x$` | Chỉ exchange `lab.orders.x` |
| `^lab\.inventory\.q$` | Chỉ queue `lab.inventory.q` |
| `^(lab\.orders\.x|lab\.inventory\.q)$` | Một trong hai tên cụ thể |

Regex được đánh giá trên **tên resource**, không phải routing key. Dấu chấm literal cần `\.`; không escape sẽ match bất kỳ ký tự. Hai ký hiệu `^`, `$` hạn chế đầu/cuối và tránh vô tình match những resource có tiền tố gần giống.

**Mặc định AMQP exchange:** giao thức dùng tên exchange chuỗi rỗng `""` khi gửi qua default exchange; RabbitMQ ánh xạ nó sang `amq.default` khi kiểm tra quyền. Không cấp `amq.default` nếu app không có nhu cầu, vì nó có thể được dùng để publish thẳng vào queue thông qua tên queue làm routing key.

**Topic permissions:** nếu muốn giới hạn routing key trên **topic exchange**, RabbitMQ còn hỗ trợ `set_topic_permissions`. Đây là lớp kiểm tra bổ sung, khác cả user tags và ba regex resource. Không nên hiểu “có write trên exchange” là đã tự giới hạn mọi routing key.

## 4. Đối chiếu bằng ma trận hai chiều

Giả sử vhost `tags-lab` có exchange `lab.orders.x` và queue `lab.inventory.q` đã được kết nối bằng một binding.

| User | User tag | Configure / write / read trong `tags-lab` | Đăng nhập UI? | Publish vào `lab.orders.x`? | Consume `lab.inventory.q`? |
| --- | --- | --- | --- | --- | --- |
| `svc_orders_pub` | Không | `^$` / `^lab\.orders\.x$` / `^$` | **Không** | **Có** | Không |
| `svc_inventory_cons` | Không | `^$` / `^$` / `^lab\.inventory\.q$` | **Không** | Không | **Có** |
| `ops_observer` | `monitoring` | `^$` / `^$` / `^$` | **Có**, xem monitoring | Không | Không |
| `ops_policy_manager` | `policymaker` | `^$` / `^$` / `^$` | **Có**, quản lý policy trong vhost | Không | Không |
| `ops_admin` | `administrator` | `^$` / `^$` / `^$` | **Có**, quản lý users/vhosts/ACL | **Không, nếu giữ nguyên ACL** | **Không, nếu giữ nguyên ACL** |
| `deploy_topology` | Không | `^(lab\.orders\.x\|lab\.inventory\.q)$` / `^lab\.inventory\.q$` / `^lab\.orders\.x$` | Không | Không theo bảng này | **Không trên queue** |

**Giải thích dòng `deploy_topology`:** nó có `read` trên exchange để tạo binding, **không có read trên queue**; nó có `write` trên queue để tạo binding, **không có write trên exchange** để publish. Nó có thể tạo topology nhưng không tự được quyền gửi/nhận message ứng dụng.

**Giải thích dòng `ops_admin`:** “không được phép publish theo ACL hiện tại” là nhận định về **direct AMQP operation** tại thời điểm kiểm tra. Vì user có tag `administrator` có quyền sửa permissions qua Management API, người giữ credential admin có thể **tự cấp quyền write/read** về sau. Do đó đây vẫn là danh tính **đặc quyền cao**, không được xem là an toàn chỉ vì ba regex hiện là `^$`.

~~~mermaid
flowchart LR
    PUB["svc_orders_pub<br/>không tag, WRITE exchange"] -->|AMQP publish OK| X{"lab.orders.x"}
    X -->|order.created| Q[("lab.inventory.q")]
    Q -->|AMQP consume OK| CON["svc_inventory_cons<br/>không tag, READ queue"]
    OPS["ops_observer<br/>monitoring, ACL ^$ ^$ ^$"] -->|HTTP API metrics| MON["Management UI"]
    OPS -. "AMQP publish/consume từ chối" .-> X
    ADM["ops_admin<br/>administrator, ACL ^$ ^$ ^$"] -->|quản lý user/ACL| MON
    ADM -. "AMQP trực tiếp chưa có read/write" .-> Q
~~~

### Vì sao ví dụ quan trọng trong thực tế?

Khi vận hành microservice:

1. **Không cấp tag `management` cho service chỉ cần AMQP.** Runtime vẫn publish/consume bình thường theo ACL, trong khi credential bị lộ không dùng được Management UI.
2. **Không cấp `read=.*` cho account monitoring** chỉ để xem số liệu. Tag `monitoring` và **permission entry rỗng** là cách chính thức để có tài khoản quan sát mà không được consume/purge.
3. **Không cấp `administrator` cho ứng dụng khởi động lỗi `ACCESS_REFUSED`.** Sửa resource ACL hoặc tách provision topology, vì admin có khả năng quản trị user và sửa ACL toàn hệ thống qua HTTP API.
4. **Không cấp `policymaker` chỉ để xem biểu đồ.** Account này có thể thay đổi TTL, DLX và policy khác trên vhost thuộc phạm vi.

## 5. Lab: tạo user tags và resource ACL tách biệt

> **Chỉ dùng RabbitMQ lab hoặc Testcontainers.** Các lệnh `rabbitmqctl` là thao tác quản trị node, không phải AMQP request từ một user bất kỳ. Không thay tags/perms của tài khoản production để làm bài tập.

### 5.1. Điều kiện đầu vào

- Một RabbitMQ node test có Management Plugin và AMQP 0-9-1 listener.
- Có người hoặc automation giữ quyền quản trị để chạy `rabbitmqctl`.
- Đã chuẩn bị nguồn mật khẩu test riêng cho từng account; không ghi password thật vào Git, shell history hay lệnh có thể bị log.
- Phân biệt **đường AMQP** (thường port 5672/5671 TLS) với **Management HTTP API/UI** (thường 15672/15671 TLS); port có thể được cấu hình khác.

Tạo vhost:

~~~bash
rabbitmqctl add_vhost tags-lab
rabbitmqctl list_vhosts
~~~

Một vhost mới thường chưa cấp quyền cho account thông thường; tuy nhiên một số cluster có cấu hình **default user permissions** lúc tạo vhost. Luôn kiểm tra thực tế thay vì giả định mọi môi trường giống nhau.

### 5.2. Tạo sáu users, không truyền password trên command line

~~~bash
# add_user không có password argument sẽ yêu cầu nhập tương tác
# trên các phiên bản RabbitMQ CLI hỗ trợ; hoặc dùng stdin/secret API.
rabbitmqctl add_user svc_orders_pub
rabbitmqctl add_user svc_inventory_cons
rabbitmqctl add_user ops_observer
rabbitmqctl add_user ops_policy_manager
rabbitmqctl add_user ops_admin
rabbitmqctl add_user deploy_topology
~~~

Trong automation không tương tác, sử dụng cơ chế cung cấp password được bảo vệ hoặc salted password hash theo hướng dẫn RabbitMQ; không dùng `rabbitmqctl add_user user 'secret123'` trong lịch sử lệnh.

### 5.3. Gắn tags cho đúng vai trò

~~~bash
# Hai service runtime và provisioner không cần Management UI:
rabbitmqctl set_user_tags svc_orders_pub
rabbitmqctl set_user_tags svc_inventory_cons
rabbitmqctl set_user_tags deploy_topology

# Ba vai trò quản trị tách biệt:
rabbitmqctl set_user_tags ops_observer monitoring
rabbitmqctl set_user_tags ops_policy_manager policymaker
rabbitmqctl set_user_tags ops_admin administrator

# Lệnh này chỉ hiển thị USERNAME và TAGS:
rabbitmqctl list_users
~~~

**Đặc biệt:** `set_user_tags USER TAG...` **thay thế toàn bộ tập tags đang có**, không phải thêm từng tag như một phép cộng. Ví dụ:

~~~bash
# Thay administrator bằng monitoring — KHÔNG giữ administrator.
rabbitmqctl set_user_tags ops_admin monitoring

# Muốn phục hồi vai trò admin trong vhost LAB sau kiểm thử:
rabbitmqctl set_user_tags ops_admin administrator

# Xóa toàn bộ tags:
rabbitmqctl set_user_tags svc_orders_pub
~~~

Đừng thực hành “hạ quyền” trực tiếp trên **tài khoản admin duy nhất** của một cluster đang vận hành: bạn có thể tự làm mất quyền sử dụng Management API/UI. Với bài lab, luôn có một phương thức quản trị node dự phòng.

### 5.4. Cấp quyền vhost/resource cho publisher và consumer

~~~bash
rabbitmqctl set_permissions -p tags-lab svc_orders_pub \
  '^$' '^lab\.orders\.x$' '^$'

rabbitmqctl set_permissions -p tags-lab svc_inventory_cons \
  '^$' '^$' '^lab\.inventory\.q$'
~~~

Các quyền này nằm **trong vhost `tags-lab`** và không thay đổi tag. User `svc_orders_pub` được gửi vào `lab.orders.x` nhưng không được khai báo exchange hoặc đọc queue; user `svc_inventory_cons` chỉ được đọc queue `lab.inventory.q`.

### 5.5. Cấp một permission entry rỗng cho monitoring/policymaker/admin

~~~bash
rabbitmqctl set_permissions -p tags-lab ops_observer \
  '^$' '^$' '^$'

rabbitmqctl set_permissions -p tags-lab ops_policy_manager \
  '^$' '^$' '^$'

rabbitmqctl set_permissions -p tags-lab ops_admin \
  '^$' '^$' '^$'
~~~

Tại sao không bỏ hẳn `set_permissions`? Tài khoản cần một **vhost permission entry** để truy cập tài nguyên/vhost tương ứng qua nhiều đường quản trị, dù các regex không cho phép thao tác đọc/ghi/configure trên resource. RabbitMQ có ví dụ chính thức về tài khoản `monitoring` với bộ ba empty regex.

**Khác biệt về rủi ro:**

- `ops_observer` với `monitoring` có thể xem số liệu nhưng không publish/consume/declare. Monitoring còn có quyền xem thông tin kết nối/node toàn cụm, nên vẫn bảo vệ credential của nó.
- `ops_policy_manager` có thể quản lý policies/parameters trong vhost mà nó có quyền truy cập; thông qua policy có thể thay đổi TTL, giới hạn queue, DLX… Dù không `configure` trực tiếp trên queue, nó **không phải** một account read-only.
- `ops_admin` có thể quản lý users, vhosts và ACL toàn cụm qua management API. Nó có thể **tự đổi** `^$` thành `.*`. Đừng dùng account này để chạy service.

### 5.6. Cấp quyền cho workflow tạo topology

~~~bash
rabbitmqctl set_permissions -p tags-lab deploy_topology \
  '^(lab\.orders\.x|lab\.inventory\.q)$' \
  '^lab\.inventory\.q$' \
  '^lab\.orders\.x$'
~~~

Lý do gồm:

| Operation | Resource permission cần |
| --- | --- |
| `exchange.declare(lab.orders.x)` | Configure trên `lab.orders.x` |
| `queue.declare(lab.inventory.q)` | Configure trên `lab.inventory.q` |
| `queue.bind(queue, exchange)` | Write trên **queue**, read trên **exchange** |

Tài khoản này không có tag, nhưng vẫn có quyền khai báo tài nguyên tương ứng qua AMQP. Nếu ứng dụng dùng dead-letter exchange hoặc alternate exchange, còn có **quyền bổ sung** lúc declare; bài lab giữ topology đơn giản để quan sát độc lập tags và ACL.

### 5.7. Đọc lại trạng thái tags và ACL

~~~bash
# Tag của từng user:
rabbitmqctl list_users

# Mọi resource permissions trong một vhost:
rabbitmqctl list_permissions -p tags-lab

# Các vhost/regex mà từng user được cấp:
rabbitmqctl list_user_permissions svc_orders_pub
rabbitmqctl list_user_permissions svc_inventory_cons
rabbitmqctl list_user_permissions ops_observer
rabbitmqctl list_user_permissions ops_policy_manager
rabbitmqctl list_user_permissions ops_admin
rabbitmqctl list_user_permissions deploy_topology
~~~

**Không được suy quyền AMQP chỉ từ `list_users`.** Nó chỉ trả user và tags. Ngược lại, `list_user_permissions` không thay cho `list_users` khi cần biết user có thể đăng nhập Management UI hay không. Để audit một identity, đọc **cả hai**.

## 6. Ví dụ Java Client: kiểm tra quyền độc lập với tag

Đầu tiên, chạy việc khai báo topology bằng `deploy_topology` trong một bước riêng:

~~~java
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

public class ProvisionLabTopology {
    private static String required(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing secret: " + name);
        }
        return value;
    }

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost(System.getenv()
            .getOrDefault("RABBITMQ_HOST", "localhost"));
        factory.setVirtualHost("tags-lab");
        factory.setUsername("deploy_topology");
        factory.setPassword(required("RMQ_DEPLOY_PASSWORD"));

        try (Connection connection =
                 factory.newConnection("tags-lab-provisioner");
             Channel channel = connection.createChannel()) {
            channel.exchangeDeclare(
                "lab.orders.x", BuiltinExchangeType.DIRECT, true);
            channel.queueDeclare(
                "lab.inventory.q", true, false, false, null);
            channel.queueBind(
                "lab.inventory.q", "lab.orders.x", "order.created");
            System.out.println("Topology provisioned");
        }
    }
}
~~~

Lưu ý: `set_user_tags deploy_topology` đã để tài khoản này **không tag**, nhưng `exchangeDeclare`/`queueDeclare`/`queueBind` vẫn thành công nếu đúng ACL. Đây là bằng chứng thực tế rằng **tag không điều khiển AMQP resource operations**.

### 6.1. Publisher không tag vẫn gửi được message

~~~java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.MessageProperties;
import java.nio.charset.StandardCharsets;

public class LabPublisher {
    public static void main(String[] args) throws Exception {
        String password = System.getenv("RMQ_ORDERS_PASSWORD");
        if (password == null || password.isBlank()) {
            throw new IllegalStateException("Missing publisher secret");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost(System.getenv()
            .getOrDefault("RABBITMQ_HOST", "localhost"));
        factory.setVirtualHost("tags-lab");
        factory.setUsername("svc_orders_pub");
        factory.setPassword(password);

        try (Connection connection =
                 factory.newConnection("tags-lab-publisher");
             Channel channel = connection.createChannel()) {
            channel.confirmSelect();
            channel.basicPublish(
                "lab.orders.x", "order.created",
                MessageProperties.PERSISTENT_TEXT_PLAIN,
                "ORD-1001".getBytes(StandardCharsets.UTF_8));
            channel.waitForConfirmsOrDie(5000);
            System.out.println("Publish confirmed");
        }
    }
}
~~~

Publisher có `write` trên `lab.orders.x` nhưng không có tag `management`. Nó không cần Management API để gửi message. **Publisher ACK** ở ví dụ xác nhận broker xử lý publish, không bảo đảm Inventory đã ghi DB; khi cần phát hiện unroutable message, phải thêm mandatory returns bên cạnh confirms.

### 6.2. Consumer không tag vẫn nhận được message

~~~java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;
import java.nio.charset.StandardCharsets;

public class LabConsumer {
    public static void main(String[] args) throws Exception {
        String password = System.getenv("RMQ_INVENTORY_PASSWORD");
        if (password == null || password.isBlank()) {
            throw new IllegalStateException("Missing consumer secret");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost(System.getenv()
            .getOrDefault("RABBITMQ_HOST", "localhost"));
        factory.setVirtualHost("tags-lab");
        factory.setUsername("svc_inventory_cons");
        factory.setPassword(password);

        try (Connection connection =
                 factory.newConnection("tags-lab-consumer");
             Channel channel = connection.createChannel()) {
            GetResponse received = channel.basicGet(
                "lab.inventory.q", false);

            if (received == null) {
                System.out.println("Queue chưa có message");
                return;
            }

            String payload = new String(
                received.getBody(), StandardCharsets.UTF_8);
            System.out.println("Received: " + payload);

            // Trong hệ thống thật, commit nghiệp vụ idempotent
            // trước khi ACK.
            channel.basicAck(
                received.getEnvelope().getDeliveryTag(), false);
        }
    }
}
~~~

Ở đây `basicGet(queue, false)` lấy delivery mà **chưa ACK**; consumer gọi `basicAck` sau khi xử lý. Account chỉ có `read` queue nên hợp lệ. Không thử `queueDeclare` bằng tài khoản này: nó không có configure.

**Mục tiêu bài tập:** chạy `ProvisionLabTopology`, `LabPublisher` rồi `LabConsumer` bằng ba credentials tương ứng; tất cả đều không có Management UI tag, nhưng quy trình gửi nhận AMQP vẫn hoạt động.

## 7. Spring Boot: RabbitTemplate và @RabbitListener không cần user tag

Với Spring Boot 3.x/4.0–4.1, RabbitMQ AMQP 0-9-1 thường dùng `spring-boot-starter-amqp`; từ Boot 4.2, starter tương ứng là `spring-boot-starter-rabbitmq`. Cấu hình connection vẫn lấy username/password/vhost:

~~~yaml
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    virtual-host: ${RABBITMQ_VHOST:tags-lab}
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    dynamic: false
    listener:
      simple:
        acknowledge-mode: auto
~~~

Khi chạy **Orders**, inject `RABBITMQ_USERNAME=svc_orders_pub` và password của riêng nó; khi chạy **Inventory**, inject `svc_inventory_cons`. Không thêm `management` hay `administrator` để `RabbitTemplate`/`@RabbitListener` hoạt động.

~~~java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
class OrdersService {
    private final RabbitTemplate rabbitTemplate;

    OrdersService(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void send(String orderId) {
        rabbitTemplate.convertAndSend(
            "lab.orders.x", "order.created", orderId);
    }
}
~~~

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class InventoryService {
    @RabbitListener(queues = "lab.inventory.q")
    public void receive(String orderId) {
        // Transaction nghiệp vụ phải hoàn tất trước khi method return.
        System.out.println("Update inventory for " + orderId);
    }
}
~~~

**`spring.rabbitmq.dynamic=false`** giúp tắt bean `AmqpAdmin` mặc định do Boot tự cấu hình, phù hợp với các runtime accounts không có `configure`. Nếu ứng dụng tự tạo `RabbitAdmin`, `Declarables` hoặc code gọi `queueDeclare`, vẫn có thể bị `ACCESS_REFUSED`; tách bước provision topology thay vì cấp admin tag để “chữa” lỗi.

Đừng nhầm `acknowledge-mode=AUTO` của Spring với `autoAck=true` của broker: Spring container ACK sau khi listener thành công. Việc user không có tag Management UI không ảnh hưởng logic ACK đó.

## 8. Kiểm thử các trường hợp bị chặn

Để chứng minh ACL hoạt động, cần test **positive** và **negative** bằng user thật, trên broker/vhost lab:

| Test | User | Thao tác | Kỳ vọng | Điều được chứng minh |
| --- | --- | --- | --- | --- |
| A1 | `svc_orders_pub` | `basic.publish` vào `lab.orders.x` | Thành công | Không tag vẫn có quyền write |
| A2 | `svc_orders_pub` | `basic.consume`/`basic.get` từ `lab.inventory.q` | `ACCESS_REFUSED` | Không có read queue |
| A3 | `svc_orders_pub` | Declare `lab.orders.x` | `ACCESS_REFUSED` | Không có configure exchange |
| B1 | `svc_inventory_cons` | `basic.get` từ `lab.inventory.q` | Thành công | Không tag vẫn có read |
| B2 | `svc_inventory_cons` | Declare `lab.inventory.q` | `ACCESS_REFUSED` | Read không đồng nghĩa configure |
| M1 | `ops_observer` | Đăng nhập Management UI | Thành công nếu plugin/config hợp lệ | Tag monitoring cho UI |
| M2 | `ops_observer` | `basic.publish` / `basic.get` | `ACCESS_REFUSED` | Monitoring không cấp AMQP write/read |
| P1 | `ops_policy_manager` | Quản lý policy trong `tags-lab` qua UI/API | Thành công theo quyền tag/vhost | Policymaker có quyền vận hành policy |
| P2 | `ops_policy_manager` | `basic.publish` / `basic.get` | Bị từ chối | Policymaker không tự cấp AMQP ACL |
| D1 | `deploy_topology` | Declare exchange/queue + bind | Thành công | Không tag vẫn có configure/bind |
| G1 | `ops_admin` | Quản lý user/permissions bằng Management API | Có quyền theo tag administrator | Admin là quyền quản trị cao |
| G2 | `ops_admin` | Publish AMQP trước khi sửa ACL | Bị từ chối theo `^$` | Admin tag không tự cấp write |

**Cảnh báo G2:** sau đó admin **có thể tự cấp thêm write** bằng quyền quản trị. Vì vậy `administrator` vẫn là danh tính rất nhạy cảm, không bao giờ dùng làm “monitoring-only”.

### 8.1. Negative AMQP operations có thể đóng channel

Ví dụ JUnit 5 trên RabbitMQ lab, không chạy với user production:

~~~java
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.io.IOException;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertThrows;

class ResourcePermissionsIT {
    @Test
    void publisherWithoutConfigureCannotDeclareExchange()
            throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setVirtualHost("tags-lab");
        factory.setUsername("svc_orders_pub");
        factory.setPassword(
            System.getenv("RMQ_ORDERS_PASSWORD"));

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {
            assertThrows(IOException.class, () ->
                channel.exchangeDeclare(
                    "lab.forbidden.x",
                    BuiltinExchangeType.DIRECT, true));
        }
    }
}
~~~

Đây là **khung integration test**, cần có RabbitMQ lab và credentials trước khi chạy. Assertion `IOException` mới chứng minh operation thất bại, **chưa đủ** để khẳng định chính xác `ACCESS_REFUSED`: một test hoàn thiện phải kiểm tra `ShutdownSignalException`/`AMQP.Channel.Close`, broker reply code **403**, đồng thời bảo đảm connection đã mở thành công trước khi gửi thao tác. Đừng để test pass vì broker không chạy hoặc secret sai.

Khi operation bị từ chối, broker thường **đóng channel**. Không dùng cùng channel vừa lỗi để test publish hợp lệ tiếp theo. Với `basic.publish`, frame được gửi bất đồng bộ; lỗi permission có thể xuất hiện dưới dạng channel shutdown sau lời gọi, nên không suy luận “method không ném exception tức thì = publish được phép”.

### 8.2. Management UI test không thay thế AMQP test

Với `ops_observer`:

1. Đăng nhập Management UI và quan sát node statistics, vhost listings trong phạm vi tag.
2. Xem queue metadata được phép hiển thị theo vhost permissions.
3. Thử publish/get/declare một resource lab qua UI; chỉ với bộ ba `^$`, không nên thực hiện được các thao tác AMQP resource.
4. Đăng nhập bằng `svc_orders_pub` (không tag) qua UI: không được phép dùng management plugin, dù Java `basic.publish` của user này vẫn hợp lệ.

Khi cùng một API trả `401 Unauthorized` hoặc `403 Forbidden`, phân biệt **authentication fail**, **tag không đủ** và **resource ACL không đủ**. Kiểm tra access logs/broker logs; không mặc định mọi 403 đều do cùng nguyên nhân.

## 9. User tags không thay thế topic permissions

Ba phép kiểm soát độc lập:

| Cơ chế | Đối tượng xét | Ví dụ |
| --- | --- | --- |
| User tag | Nhóm chức năng Management UI/HTTP API | `monitoring` |
| Resource permission | Tên resource exchange/queue trong vhost | `^lab\.orders\.topic\.x$` cho write |
| Topic permission | Routing key liên quan topic exchange | `^order\.created$` |

Ví dụ **nếu ứng dụng dùng một topic exchange riêng** `lab.orders.topic.x` thay vì direct exchange của lab:

~~~bash
# Đầu tiên cấp resource write trên topic exchange mới:
rabbitmqctl set_permissions -p tags-lab svc_orders_pub \
  '^$' '^lab\.orders\.topic\.x$' '^$'

# Sau đó giới hạn publisher chỉ được gửi routing key order.created:
rabbitmqctl set_topic_permissions -p tags-lab \
  svc_orders_pub lab.orders.topic.x \
  '^order\.created$' '^$'

rabbitmqctl list_user_topic_permissions svc_orders_pub
~~~

Lệnh này dành cho topology topic exchange **riêng**; nó **thay thế** resource permissions trước đó của publisher trong vhost `tags-lab`, nên không chạy trong lúc vẫn kiểm thử direct exchange ở phần 6 nếu muốn giữ kết quả cũ. `set_permissions` thay thế cả bộ ba regex trong vhost, không phải chỉ “thêm quyền write”.

Với topic exchange, resource permissions kiểm tra tên exchange, còn topic permissions kiểm tra routing key. Topic exchange binding key `order.*` theo cú pháp AMQP wildcard **khác** regex `^order\.created$`. Không đặt một tag `management` và kỳ vọng broker tự lọc routing keys.

## 10. Một số nhầm lẫn phổ biến

### Nhầm 1 — “Có tag administrator thì publish được mọi exchange”

**Sai về mặt kiểm tra AMQP trực tiếp.** User vẫn cần vhost/resource write permission. Nhưng administrator **có thể thay đổi permissions qua Management API**, nên trong mô hình đe dọa, credential này mang khả năng **leo quyền**. Không cấp administrator cho runtime kể cả khi ba regex hiện đang hạn chế.

### Nhầm 2 — “Không có tag management nên Java client không thể kết nối”

**Sai.** AMQP connection kiểm tra credentials và quyền vhost; AMQP operations kiểm tra resource ACL. User có thể không có tag nhưng vẫn publish/consume được.

### Nhầm 3 — “Monitoring phải có read=.* trên mọi queue”

**Sai.** Tag `monitoring` cho phép xem statistics trong Management UI/HTTP API, và một vhost permission entry `^$ ^$ ^$` là cấu hình **monitoring-only** được RabbitMQ hướng dẫn. Cấp read trên queue có thể cho phép **consume, basic.get và queue.purge**, trái mục tiêu read-only monitoring.

### Nhầm 4 — “Tag policymaker chỉ xem policies”

**Sai.** Nó có quyền **thêm/sửa/xóa** policies và runtime parameters trên những vhost phù hợp. Một thay đổi TTL hoặc DLX có thể gây mất hoặc chuyển hướng message. Cần change control và audit riêng cho account này.

### Nhầm 5 — “User tags là quyền riêng của từng vhost”

**Sai.** Tags gắn với **user** và định nghĩa phạm vi chức năng của management plugin. Resource permissions lại được lưu **theo vhost**. User có tag monitoring vẫn có khả năng quan sát tổng thể ở một mức nhất định; nhưng không vì vậy có quyền AMQP trong mọi vhost.

### Nhầm 6 — “rabbitmqctl chỉ chạy được với user có tag administrator”

**Không chính xác.** `rabbitmqctl` là công cụ vận hành node chạy bằng quyền hệ điều hành/điều khiển RabbitMQ, không phải một AMQP session dùng trực tiếp các user tags nói trên. Management UI/HTTP API lại có authentication và tag-based authorization riêng.

### Nhầm 7 — “Có quyền read queue nghĩa là chỉ xem metadata”

**Sai.** `read` trên queue cho phép consumer đọc message, và `queue.purge` cũng được kiểm tra bằng read. Nếu mục tiêu chỉ xem thống kê/metadata, tránh cấp read và ưu tiên monitoring tag kết hợp resource regex rỗng.

## 11. Bảng xử lý sự cố

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra / xử lý |
| --- | --- | --- |
| Java/Spring app publish được nhưng không đăng nhập Management UI | User không có tag | Nếu app không cần UI thì **không cần sửa**; xác nhận bằng `list_users` |
| User monitoring đăng nhập UI được nhưng `basicGet` bị từ chối | Có tag nhưng `read=^$` | Đúng với mô hình monitoring-only; không cấp read nếu không cần consume |
| User administrator bị `ACCESS_REFUSED` khi basic.publish | Không có resource write trong vhost | Kiểm tra `list_user_permissions`; đừng hiểu tag tự cấp AMQP rights |
| Service có tag management nhưng declare exchange không được | Thiếu `configure` trên tên exchange | Provision topology riêng hoặc cấp configure regex chính xác |
| Policymaker thay TTL/DLX được nhưng không consume queue | Tag cho sửa policy, resource read rỗng | Hai quyền độc lập; kiểm tra theo đúng đường truy cập |
| User mới tạo không truy cập AMQP được | Chưa có vhost permission entry | `set_permissions -p ...` với regex tối thiểu |
| Tài khoản không có tag nhận `401/403` từ UI | Management plugin cần tag cho API/UI | Xem broker/UI logs; không sửa resource read/write vô cớ |
| Topic routing key ngoài phạm vi vẫn được gửi | Resource write và topic permission không tương ứng | Kiểm tra `set_topic_permissions` trên **topic exchange** |
| Đổi tags mà resource rights không đổi | `set_user_tags` và `set_permissions` tách biệt | Đọc cả `list_users` và `list_permissions` |
| Đặt thêm tag làm tag cũ biến mất | `set_user_tags` thay thế toàn bộ tags | Khai báo danh sách tags mong muốn đầy đủ |
| Vừa đổi ACL nhưng connection cũ vẫn chạy khác kỳ vọng | Có cơ chế cache authorization ở connection/channel | Reconnect, kiểm tra broker logs và lại test trên session mới |
| Consumer read queue có thể purge | `queue.purge` dùng read permission | Thiết kế guardrails application/process; không cấp read cho account chỉ monitoring |
| User admin bị lộ credentials dù write/read đang `^$` | Có quyền quản trị ACL/user qua Management API | Xử lý như compromise đặc quyền cao, revoke/rotate/cắt sessions |
| Runtime app thiếu configure và startup lỗi RabbitAdmin | Boot/app tự khai báo topology bằng account ít quyền | Provision trước; kiểm tra `dynamic=false` và các `RabbitAdmin` tự tạo |

## 12. Checklist bảo mật và quản trị

1. **Inventory user:** ghi owner, service, môi trường, tag, vhost, configure/write/read regex và topic permissions.
2. **Service identities:** không tag, chỉ có quyền AMQP cần thiết; mỗi ứng dụng/môi trường một account hoặc identity tương đương.
3. **Monitoring-only:** tag `monitoring`; trong các vhost cần quan sát cấp `^$ ^$ ^$` theo mẫu RabbitMQ; không cấp read queue vì chỉ muốn metrics.
4. **Policy automation:** account `policymaker` riêng, giới hạn vhost được phép, có kiểm soát thay đổi và review nội dung policies.
5. **Administrator:** số lượng tối thiểu, bảo vệ bằng secret manager/TLS/network policies, audit truy cập HTTP API, không tái sử dụng ở workload.
6. **Topology deployment:** account riêng với configure và quyền bind theo resource, không dùng admin mặc định trong Spring application.
7. **Permission tests:** kiểm thử những gì được phép và **bị từ chối** trên broker test, cả AMQP lẫn Management API.
8. **Credentials:** rotate định kỳ, không lưu plaintext trong source/log, đóng connections khi cần thu hồi khẩn cấp.
9. **Version/backends:** nếu dùng LDAP, OAuth 2/JWT, chứng chỉ hoặc plugin tùy chỉnh, kiểm tra cách cung cấp tags và resource authorization của backend.
10. **Audit thay đổi:** giữ snapshot tags/perms trước khi thay; `set_user_tags` thay tags, `set_permissions` thay cả ba regex trong vhost; sau thay đổi phải readback.

### Thu hồi và rollback trong lab

~~~bash
# Chỉ thao tác với user/vhost test; không đụng production.
rabbitmqctl set_user_tags ops_observer
rabbitmqctl clear_permissions -p tags-lab ops_observer
rabbitmqctl list_users
rabbitmqctl list_user_permissions ops_observer

# Nếu cần xóa tài khoản lab sau khi hoàn thành:
# rabbitmqctl delete_user ops_observer
~~~

**Thận trọng:** `clear_permissions` gỡ entry của một vhost, không nhất thiết chấm dứt ngay mọi connection hiện có do authorization cache. Với internal user database, `delete_user` có thể đóng các connection hiện có của user, phù hợp hơn khi cần thu hồi credential đã lộ; với OAuth/LDAP phải xử lý thêm ở identity provider/backend tương ứng.

Thay đổi tags cũng không đồng nghĩa phải tự động restart cluster. Với một hành vi cần xác minh ngay, dùng **connection mới**, kiểm tra kết quả qua UI/AMQP và server logs; không xem một session lâu đời như bằng chứng quyền đã cập nhật.

## 13. Bài thực hành

### Bài A — Hai user có quyền đối lập

1. Tạo `svc_orders_pub` không tag nhưng có `write` exchange; gửi `ORD-1001` thành công bằng `LabPublisher`.
2. Thử đăng nhập Management UI bằng tài khoản ấy: không được phép truy cập plugin dù AMQP publish đã thành công.
3. Tạo `ops_observer` có tag monitoring và `^$ ^$ ^$`; đăng nhập UI, xem node/vhost metrics.
4. Thử publish/consume bằng `ops_observer` trên một **channel lab riêng**: nhận `ACCESS_REFUSED` dù có tag.

**Kết quả mong đợi:** user không tag vẫn làm messaging được; user có tag vẫn không có quyền AMQP trên resource chưa cấp.

### Bài B — Tags không thay thế configure/write/read

1. Dùng `deploy_topology` không tag tạo exchange, queue và binding.
2. Dùng `svc_inventory_cons` đọc một message với `basicGet` và ACK.
3. Dùng `svc_inventory_cons` thử `queueDeclare` hoặc `exchangeDeclare`: bị từ chối do thiếu configure, không phải vì thiếu management tag.
4. Dùng `ops_admin` có administrator tag nhưng `^$ ^$ ^$`, thử một direct AMQP publish trước khi cấp thêm permission: bị từ chối.
5. Giải thích vì sao `ops_admin` vẫn là danh tính đặc quyền nguy hiểm dù thử AMQP trực tiếp bị từ chối.

### Bài C — Policymaker và monitoring

1. Đăng nhập UI bằng `ops_policy_manager` và kiểm tra chức năng quản lý policy trong `tags-lab`.
2. Đăng nhập bằng `ops_observer`: kiểm tra khả năng quan sát khác `policymaker`; không tự suy cả hai là “read-only”.
3. Không thay TTL/DLX của queue đang dùng; nếu thử tạo policy thì dùng **tên/pattern riêng trong vhost lab**, kiểm tra lại rồi rollback.
4. Ghi lại rủi ro: một tag policymaker có thể thay đổi lưu lượng và retention dù không có AMQP write trực tiếp.

### Câu hỏi tự đánh giá

1. User không có tag `management` có kết nối AMQP được không? Cần những điều kiện nào?
2. Vì sao tag `administrator` không trực tiếp đồng nghĩa `write=.*`, nhưng vẫn được xem là đặc quyền cao?
3. Một account chỉ xem metrics có cần `read=.*` không? Tại sao?
4. Khi `queue.bind`, broker kiểm tra những quyền nào trên queue và exchange?
5. `set_user_tags username monitoring` là thêm tag hay thay toàn bộ tags?
6. Tại sao cần xem **cả `list_users` và `list_user_permissions`** khi audit?
7. Topic permissions khác với user tags và resource permissions ở điểm nào?
8. Vì sao một user có `read` queue có thể trở thành nguy cơ dữ liệu, ngay cả khi tag của user chỉ là management hoặc không có tag?

**Tiêu chí hoàn thành:** từ một tổ hợp `user tag + vhost + configure/write/read regex`, bạn dự đoán được kết quả UI/API và AMQP một cách **độc lập**; biết cấu hình monitoring-only không có quyền message và phát hiện nguy cơ của administrator/policymaker trước khi triển khai.

## 14. Tài liệu tham khảo chính thức

- [RabbitMQ — Management Plugin: Access and Permissions](https://www.rabbitmq.com/docs/management): bảng tags `management`, `policymaker`, `monitoring`, `administrator` và ví dụ monitoring-only.
- [RabbitMQ — Authentication, Authorisation, Access Control](https://www.rabbitmq.com/docs/access-control): phân biệt authentication/authorization, vhost, resource regex và user tags.
- [RabbitMQ — rabbitmqctl Manual](https://www.rabbitmq.com/docs/man/rabbitmqctl.8): `set_user_tags`, `list_users`, `set_permissions`, `list_permissions`, `list_user_permissions`.
- [RabbitMQ — Virtual Hosts](https://www.rabbitmq.com/docs/vhosts): user permissions theo vhost, soft isolation, ranh giới cluster.
- [RabbitMQ — HTTP API Reference](https://www.rabbitmq.com/docs/http-api-reference): API quản lý users, permissions, vhosts và policies.
- [RabbitMQ — OAuth 2.0 Authentication Backend](https://www.rabbitmq.com/docs/oauth2): mô hình tags và resource scopes khi dùng JWT/identity provider.
- [RabbitMQ — TLS](https://www.rabbitmq.com/docs/ssl): bảo vệ transport khi dùng AMQP và management endpoint.
- [RabbitMQ Java Client — API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): `ConnectionFactory`, `basicPublish`, `basicGet`, publisher confirms và consumer ACK.
- [Spring Boot — AMQP](https://docs.spring.io/spring-boot/reference/messaging/amqp.html) và [Spring AMQP — Configuring the Broker](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html): `RabbitTemplate`, `@RabbitListener`, `RabbitAdmin` và declare topology.

> **Ghi nhớ:** **Tags trả lời “được làm gì trong Management UI/API?”**, còn **resource ACL trả lời “được làm gì với exchange/queue trong vhost?”**. Một publisher/consumer **không cần tag**, một account `monitoring` **không cần read message**, và tag `administrator` tuy không tự cấp AMQP write/read nhưng có quyền quản trị để **thay đổi ACL**. Đó là lý do phải cấp tối thiểu và kiểm thử **hai lớp quyền riêng biệt**.
