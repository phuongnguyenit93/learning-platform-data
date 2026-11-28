# Phân biệt cấu hình node, cấu hình virtual host và cấu hình tài nguyên trong RabbitMQ

## Mục tiêu bài học

Trong RabbitMQ, cùng một yêu cầu vận hành có thể được xử lý bằng nhiều cơ chế cấu hình: chỉnh tham số của tiến trình broker, thiết lập phạm vi của **virtual host (vhost)**, hoặc gán thuộc tính cho một **queue/exchange** cụ thể. Chọn sai phạm vi có thể khiến một thay đổi ảnh hưởng đến nhiều ứng dụng ngoài dự kiến, hoặc không có tác dụng vì một giá trị đã được ấn định khi khai báo tài nguyên.

Sau bài này, bạn có thể:

1. Phân loại một yêu cầu cấu hình theo **node**, **vhost** hoặc **tài nguyên**; xác định thành phần nào chịu ảnh hưởng.
2. Chọn đúng cơ chế thực thi: `rabbitmq.conf`, lệnh quản trị vhost, khai báo queue/exchange, **policy** hoặc **operator policy**.
3. Giải thích điểm khác nhau giữa phạm vi lưu trữ cấu hình, phạm vi áp dụng và nơi thực sự tiêu thụ CPU/RAM/đĩa.
4. Thực hành thiết lập một ứng dụng nhắn tin bất đồng bộ sử dụng RabbitMQ với các giới hạn và quy tắc hợp lý, sau đó kiểm tra kết quả.

> **Bối cảnh:** Các ví dụ dùng ứng dụng xử lý đơn hàng qua exchange, queue và consumer. Kiến thức áp dụng khi kết nối bằng RabbitMQ Java client hoặc Spring AMQP, cũng như khi vận hành cluster, quorum queue, retry và dead-letter. Cú pháp CLI bên dưới dành cho shell Bash; cách trích dẫn JSON trên PowerShell/CMD có thể khác.

## 1. Ba lớp cấu hình giải quyết ba loại câu hỏi

| Lớp | Câu hỏi cần trả lời | Đối tượng và phạm vi | Cơ chế điển hình | Ví dụ |
| --- | --- | --- | --- | --- |
| **Node** | *Broker này chạy và sử dụng tài nguyên máy chủ như thế nào?* | Một tiến trình RabbitMQ node; một số khóa có ý nghĩa ở cấp cluster | `rabbitmq.conf`, biến môi trường, `advanced.config`, cấu hình Erlang VM, plugin | Cổng AMQP, TLS listener, ngưỡng cảnh báo bộ nhớ/đĩa |
| **Virtual host** | *Ứng dụng/nhóm nào được truy cập namespace nào, với hạn mức nào?* | Một vhost trong cluster, gồm metadata, quyền truy cập và giới hạn theo vhost | `rabbitmqctl`, HTTP API, Management UI, definitions | Vhost `orders-prod`, quyền của `orders_app`, `max-connections`, `max-queues`, default queue type |
| **Tài nguyên** | *Queue hoặc exchange này hoạt động ra sao?* | Queue, stream, exchange, binding hoặc nhóm tài nguyên khớp policy trong một vhost | Khai báo AMQP, `x-arguments`, policy/operator policy, Management UI/API | Queue durable/quorum, message TTL, dead-letter exchange, queue length limit |

Sơ đồ sau minh họa sự khác nhau giữa **tổ chức logic** và **hạ tầng thực thi**:

```text
RabbitMQ cluster
│
├── Các node vật lý/tiến trình
│   ├── rabbit@node-a  ← listener, cảnh báo RAM/đĩa, TLS ...
│   ├── rabbit@node-b  ← listener, cảnh báo RAM/đĩa, TLS ...
│   └── rabbit@node-c  ← listener, cảnh báo RAM/đĩa, TLS ...
│
└── Metadata logic được chia sẻ trong cluster
    ├── vhost: orders-prod
    │   ├── Quyền truy cập, hạn mức, default queue type
    │   ├── exchange: orders.events
    │   ├── queue: orders.created
    │   ├── binding: orders.events → orders.created
    │   └── policy: áp dụng theo tên và loại tài nguyên
    └── vhost: billing-prod
        ├── Quyền và hạn mức riêng
        └── queue: orders.created  ← cùng tên vẫn là tài nguyên khác
```

Đừng hiểu sơ đồ trên là queue “chạy bên trong” vhost theo nghĩa có RAM/CPU riêng. **Vhost tạo sự tách biệt logic và phân quyền; các queue vẫn sử dụng tài nguyên của những node thực tế.** Một queue quorum có các replica nằm trên các node; vhost không tự cung cấp hạ tầng cô lập về tài nguyên.

## 2. Cấu hình node: tiến trình broker và môi trường chạy

Node là một phiên bản RabbitMQ đang chạy, thường được định danh bằng tên như `rabbit@node-a`. Cấu hình node bao gồm cách broker khởi động, lắng nghe mạng, thiết lập TLS, giám sát giới hạn tài nguyên và kết nối với môi trường vận hành.

### 2.1. Cấu hình thường đặt ở đâu?

- **`rabbitmq.conf`:** file cấu hình chính cho server và plugin, dùng cú pháp `key = value`.
- **Biến môi trường / `rabbitmq-env.conf`:** tên node, đường dẫn, cờ khởi động và các thiết lập môi trường.
- **`advanced.config`:** một số thiết lập đặc biệt cần cấu trúc Erlang term, chỉ dùng khi cơ chế cấu hình thông thường không đủ.
- **`enabled_plugins` / công cụ plugin:** kích hoạt các plugin như Management; cấu hình plugin tiếp tục được đặt qua cơ chế tương ứng.

Ví dụ minh họa `rabbitmq.conf` trên một node:

```ini
# TCP listener của node
listeners.tcp.default = 5672

# Ngưỡng cảnh báo tài nguyên của node; giá trị minh họa,
# cần hiệu chỉnh theo RAM, đĩa và tải thực tế
vm_memory_high_watermark.relative = 0.4
disk_free_limit.absolute = 2GB

# Chỉ có tác dụng khi plugin rabbitmq_management được bật
management.tcp.port = 15672
```

`listeners.tcp.default` quyết định cổng kết nối AMQP mà node lắng nghe. `vm_memory_high_watermark` và `disk_free_limit` là các **ngưỡng cảnh báo/điều tiết lưu lượng**, không phải hạn mức RAM hoặc dung lượng đĩa cấp riêng cho mỗi queue. Khi một node gặp cảnh báo tài nguyên, các ứng dụng ở nhiều vhost có thể cùng bị ảnh hưởng.

Trong cluster, không nên suy luận rằng mọi thiết lập trong `rabbitmq.conf` đều chỉ có ảnh hưởng cục bộ. Một số giới hạn, ví dụ số lượng vhost/queue/exchange cấp cluster, **được khai báo ở mỗi node nhưng mang ý nghĩa cluster-wide**; cần đặt nhất quán giữa các node. Ngược lại, listener và ngưỡng đĩa/bộ nhớ là ví dụ gần với từng node. Việc sửa một file cấu hình cũng không tự động đồng bộ file đó sang các máy còn lại.

### 2.2. Khi nào chọn lớp node?

Chọn cấu hình node khi yêu cầu nói đến **đặc tính vận hành của broker**: mở cổng TLS, cấu hình xác thực backend, thay đổi ngưỡng cảnh báo bộ nhớ, nhật ký, hoặc tham số mạng. Nhiều thay đổi file cần khởi động lại node theo phương án triển khai được kiểm soát; kiểm tra tài liệu của từng khóa vì không phải mọi thiết lập đều có cùng cơ chế cập nhật.

Hai lệnh thường dùng để kiểm tra trước và sau khi thay đổi:

```bash
rabbitmq-diagnostics status       # Tình trạng node và các file cấu hình đang dùng
rabbitmq-diagnostics environment  # Cấu hình hiệu lực của node
```

**Sai lầm thường gặp:** muốn TTL riêng cho `orders.created` nhưng lại tìm một khóa TTL toàn node trong `rabbitmq.conf`. Nếu hành vi chỉ áp dụng cho một queue hoặc một nhóm queue, cần chuyển sang lớp cấu hình tài nguyên.

## 3. Cấu hình virtual host: namespace, quyền và hạn mức

Một **vhost** là miền logic chứa exchange, queue, binding, consumer connection, quyền truy cập và policy. Khi tạo vhost mới, RabbitMQ tạo namespace riêng với những exchange mặc định, nhưng **chưa cấp quyền sử dụng cho application user**. Vhost thường được tạo bằng lệnh quản trị, Management UI hoặc API; không phải bằng cách thêm mục tương ứng vào file `rabbitmq.conf`.

### 3.1. Tạo vhost và gán quyền

Ví dụ dành cho môi trường đơn hàng; giả sử tài khoản `orders_app` đã được cấp phát an toàn trước đó:

```bash
# Tạo miền logic và đặt kiểu queue mặc định cho khai báo mới
rabbitmqctl add_vhost orders-prod \
  --description "Order processing in production" \
  --default-queue-type quorum

# Cấp quyền configure / write / read cho tên bắt đầu bằng orders.
rabbitmqctl set_permissions -p orders-prod orders_app \
  '^orders\.' '^orders\.' '^orders\.'

# Xem thông tin và quyền của vhost
rabbitmqctl list_vhosts name description default_queue_type
rabbitmqctl list_permissions -p orders-prod
```

Ba biểu thức chính quy trong `set_permissions` tương ứng với quyền `configure`, `write`, `read` đối với tài nguyên ở **đúng vhost được chỉ định**. Đây chỉ là ví dụ; thực tế cần kiểm tra tên exchange/queue và cấp đúng các quyền cần thiết. Không cấp quyền cho toàn bộ vhost chỉ vì một consumer cần đọc từ một queue.

Ứng dụng Java kết nối trực tiếp vào vhost bằng cấu hình connection:

```java
ConnectionFactory factory = new ConnectionFactory();
factory.setHost("rabbitmq.internal");
factory.setPort(5672);
factory.setVirtualHost("orders-prod");
factory.setUsername("orders_app");
factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

// Dùng factory.newConnection() để tạo connection.
// Đối với production, cấu hình TLS, timeout và recovery phù hợp.
```

Với Spring Boot/Spring AMQP, ý tưởng tương đương:

```yaml
spring:
  rabbitmq:
    host: rabbitmq.internal
    port: 5672
    virtual-host: orders-prod
    username: orders_app
    password: ${RABBITMQ_PASSWORD}
```

Ứng dụng chỉ có thể thao tác với các queue/exchange trong vhost đã kết nối. Queue `orders.created` trong `orders-prod` và queue cùng tên trong `billing-prod` là hai đối tượng khác nhau. Nếu cần chuyển message giữa hai vhost, phải dùng một thành phần cầu nối có quyền truy cập phù hợp, ví dụ application hoặc Shovel.

### 3.2. Giới hạn theo vhost

RabbitMQ hỗ trợ giới hạn số **connection đồng thời** và số **queue/stream** trong từng vhost:

```bash
rabbitmqctl set_vhost_limits -p orders-prod \
  '{"max-connections":200,"max-queues":500}'

# Xem hạn mức hiện tại
rabbitmqctl list_vhost_limits -p orders-prod
```

Giới hạn này hữu ích khi nhiều ứng dụng chia sẻ cluster. Có thể định nghĩa **hạn mức mặc định cho những vhost khớp mẫu tên** qua `rabbitmq.conf`, nhưng giá trị hạn mức được áp cho từng vhost. Tuy nhiên, nó không bảo đảm mỗi vhost chỉ dùng một lượng CPU, RAM hay I/O cố định. `max-queues` cũng không thay thế các hạn mức **độ dài/dung lượng từng queue**; đó là trách nhiệm của cấu hình tài nguyên và operator policy.

### 3.3. Default queue type thuộc vhost, kiểu queue thuộc tài nguyên

Tham số `--default-queue-type quorum` được đặt trong metadata của vhost. Nó chỉ quyết định **kiểu mặc định khi client khai báo queue mới mà không truyền `x-queue-type`**. Một client có thể khai báo queue với kiểu cụ thể nếu được RabbitMQ hỗ trợ; default queue type không tự cưỡng chế mọi queue phải là quorum.

Nếu thay đổi default queue type sau này, queue đã tồn tại **không đổi kiểu**. Kiểu queue là thuộc tính tại thời điểm khai báo và không thể chuyển trực tiếp bằng policy.

## 4. Cấu hình tài nguyên: queue, exchange, binding và policy

Đây là lớp quyết định hành vi của đối tượng nhắn tin: exchange định tuyến ra sao, queue có bền vững không, message sống bao lâu, khi nào dead-letter, giới hạn số message, và loại queue nào được sử dụng.

### 4.1. Khai báo tài nguyên bằng client

Ví dụ Java client tạo exchange, queue và binding trong vhost đã kết nối:

```java
try (Connection connection = factory.newConnection();
     Channel channel = connection.createChannel()) {

    // Exchange loại direct, durable
    channel.exchangeDeclare("orders.events", "direct", true);

    // Queue durable; kiểu queue lấy từ default của vhost
    // khi không khai báo x-queue-type.
    channel.queueDeclare("orders.created", true, false, false, null);

    // Chỉ message có routing key phù hợp mới được định tuyến tới queue.
    channel.queueBind("orders.created", "orders.events", "orders.created");
}
```

Ở đây, `durable`, `exclusive`, `autoDelete`, kiểu exchange và binding đều là đặc tính **của tài nguyên**. Chúng không trở thành giá trị mặc định cho tất cả vhost hay tất cả node. Với `queueDeclare`, khai báo lại một queue đang tồn tại bằng thuộc tính không tương thích có thể gây lỗi `PRECONDITION_FAILED`; không nên dùng khai báo lại như một cơ chế đổi loại queue.

Một số thuộc tính queue có thể truyền qua `x-arguments` khi khai báo:

```java
Map<String, Object> arguments = new HashMap<>();
arguments.put("x-message-ttl", 60_000); // TTL từng message, đơn vị ms

channel.queueDeclare("orders.temporary.inbox", true, false, false, arguments);
```

Phần mã trên minh họa cơ chế, nhưng trong vận hành thực tế, các giá trị có khả năng thay đổi (như TTL hoặc giới hạn độ dài queue) thường nên được đặt qua **policy**. Như vậy người vận hành có thể chỉnh mà không phải sửa, triển khai lại application chỉ để thay đổi một tham số.

### 4.2. Policy: lưu theo vhost, tác động lên nhóm tài nguyên

Một policy là quy tắc thuộc **một vhost**, khớp tài nguyên theo biểu thức chính quy và áp dụng một tập tham số hỗ trợ cập nhật tại runtime. Policy cho phép chỉnh đồng thời nhiều queue/exchange phù hợp.

```bash
# Chỉ áp dụng lên các queue bắt đầu bằng orders.temporary.
# message-ttl: 60.000 ms = 60 giây
rabbitmqctl set_policy -p orders-prod temporary_ttl \
  '^orders\.temporary\.' '{"message-ttl":60000}' \
  --priority 10 --apply-to queues

# Kiểm tra policy và tài nguyên thuộc đúng vhost
rabbitmqctl list_policies -p orders-prod
rabbitmqctl list_queues -p orders-prod name durable arguments
```

Điểm cần nhớ: policy **được quản lý trong phạm vi vhost** nhưng **điều chỉnh hành vi tài nguyên**. Policy `temporary_ttl` ở `orders-prod` không ảnh hưởng queue trùng tên trong `billing-prod`. Trong RabbitMQ, các policy được lưu trong metadata/runtime parameters, không có nghĩa người dùng phải tự chỉnh file `rabbitmq.conf` trên từng node.

Policy thường phù hợp với message TTL, dead-letter routing, queue length limit hoặc alternate exchange (tùy loại tài nguyên và phiên bản RabbitMQ). Một số thuộc tính cố định tại lúc khai báo, chẳng hạn **`x-queue-type`** và **`x-max-priority`**, không thể cấu hình bằng policy để đổi kiểu/cấu trúc queue đã tạo.

### 4.3. Operator policy: rào chắn vận hành

**Operator policy** cũng có phạm vi vhost, nhưng do người vận hành đặt ra để giới hạn tham số do ứng dụng hoặc user policy yêu cầu. Ví dụ, có thể giới hạn `max-length` đối với các queue nhạy cảm về tài nguyên, nhằm tránh một publisher tạo backlog không kiểm soát.

Khi có nhiều nguồn đặt cùng một thuộc tính, cần xét **cơ chế ưu tiên theo loại thuộc tính**, không cộng tất cả giá trị lại:

| Nguồn | Phạm vi/ý nghĩa | Quy tắc cần nhớ |
| --- | --- | --- |
| `x-arguments` trong queue declaration | Queue cụ thể | Thường ưu tiên so với **user policy** khi cùng khóa; ngoại lệ có thể áp dụng với stream hoặc thuộc tính đặc biệt |
| **User policy** (`set_policy`) | Nhóm tài nguyên khớp regex trong một vhost | Nếu nhiều user policy cùng khớp thì policy **priority cao nhất** được chọn; tránh trùng priority |
| **Operator policy** (`set_operator_policy`) | Rào chắn do operator đặt cho tài nguyên khớp regex | Có thể giới hạn/ghi đè cả giá trị client và user policy; với nhiều giới hạn số như TTL hoặc max-length, giá trị hiệu lực thường là **giá trị thấp hơn** |

Ví dụ: user policy yêu cầu `max-length = 10.000`, trong khi operator policy giới hạn `max-length = 5.000`, thì giới hạn hiệu lực là `5.000`. Nếu application tự khai báo `x-max-length = 2.000`, mức `2.000` vẫn phù hợp với rào chắn của operator policy. Quy tắc cụ thể có thể khác theo loại tham số; kiểm tra bảng precedence trong tài liệu chính thức khi cấu hình các thuộc tính đặc biệt.

## 5. Tình huống thực hành: hai ứng dụng dùng chung cluster

Giả sử một cluster RabbitMQ có ba node `rabbit@node-a`, `rabbit@node-b` và `rabbit@node-c`. Hai hệ thống `orders` và `billing` cần exchange/queue có thể trùng tên, nhưng tách quyền truy cập; các message tạm của đơn hàng tự hết hạn sau 60 giây.

**Bước 1 — Node:** thiết lập listener/TLS và ngưỡng cảnh báo tài nguyên phù hợp trên từng node. Kiểm tra cấu hình hiệu lực của mỗi node bằng `rabbitmq-diagnostics`. Việc này bảo vệ và vận hành broker trên hạ tầng chung.

**Bước 2 — Vhost:** tạo `orders-prod` và `billing-prod`, gán quyền tối thiểu cho từng tài khoản ứng dụng và giới hạn connection/queue theo nhu cầu. Điều này cô lập namespace và giảm khả năng ứng dụng tạo quá nhiều đối tượng.

**Bước 3 — Tài nguyên:** trong `orders-prod`, khai báo `orders.events`, `orders.created` và các binding; gắn policy TTL cho những queue `orders.temporary.*`. Trong `billing-prod`, có thể khai báo `orders.created` khác hoàn toàn mà không bị policy của `orders-prod` tác động.

**Bước 4 — Kiểm chứng:**

```bash
# Kiểm tra trạng thái và cấu hình broker
rabbitmq-diagnostics status
rabbitmq-diagnostics environment

# Kiểm tra các vhost, quyền và hạn mức
rabbitmqctl list_vhosts name default_queue_type
rabbitmqctl list_permissions -p orders-prod
rabbitmqctl list_vhost_limits -p orders-prod

# Kiểm tra đối tượng và policy trong vhost đã chọn
rabbitmqctl list_exchanges -p orders-prod name type durable
rabbitmqctl list_queues -p orders-prod name durable arguments
rabbitmqctl list_bindings -p orders-prod
rabbitmqctl list_policies -p orders-prod
```

Trong Management UI, luôn chọn/kiểm tra đúng vhost trước khi kết luận rằng một queue, exchange hoặc policy không tồn tại. Khi quan sát policy, cần phân biệt **giá trị truyền trực tiếp trong `arguments`** với **policy hiệu lực**; chúng có thể hiển thị ở những trường hoặc màn hình riêng.

### Bảng chọn nhanh khi nhận yêu cầu thay đổi

| Yêu cầu | Lớp ưu tiên | Lý do |
| --- | --- | --- |
| Đổi cổng AMQP hoặc cấu hình TLS listener | Node | Listener được tiến trình RabbitMQ node mở |
| Điều chỉnh cảnh báo RAM/đĩa của broker | Node | Điều tiết việc sử dụng tài nguyên máy chủ |
| Chỉ cho phép `orders_app` thao tác với exchange/queue của đơn hàng | Vhost + quyền | User permission có phạm vi theo vhost và regex tài nguyên |
| Giới hạn ứng dụng đơn hàng tối đa 200 connection | Vhost | `max-connections` gắn với vhost |
| Đặt kiểu queue mặc định của `orders-prod` là quorum | Metadata của vhost | Chỉ dùng khi queue mới không chỉ định `x-queue-type` |
| Bắt một queue cụ thể có kiểu quorum | Tài nguyên lúc khai báo | Kiểu queue là thuộc tính cố định của queue |
| Áp TTL 60 giây cho nhiều queue có tên `orders.temporary.*` | Policy trong vhost | Runtime policy chọn nhóm queue bằng regex |
| Giới hạn backlog để các ứng dụng không vượt mức cho phép | Operator policy / cấu hình queue | Điều chỉnh trực tiếp hành vi và giới hạn của queue |

## 6. Lỗi thường gặp và cách phân tích

**Lỗi 1 — “Đã tạo queue rồi nhưng application không nhìn thấy.”** Kiểm tra `virtual-host` trong connection string, quyền của username và vhost đang chọn trong Management UI. Cùng tên queue ở hai vhost không phải cùng đối tượng.

**Lỗi 2 — “Tạo vhost mới nhưng application vẫn bị access refused.”** Tạo vhost không tự động cấp quyền cho application user. Cần kiểm tra quyền `configure`, `write`, `read` theo đúng tên exchange/queue mà client sử dụng.

**Lỗi 3 — “Đổi default queue type sang quorum nhưng queue cũ vẫn là classic.”** Default queue type chỉ áp dụng cho queue được khai báo mới và không chỉ định kiểu. Muốn chuyển loại queue đã tồn tại cần thiết kế quy trình migration dữ liệu/consumer/publisher, không thể chỉ đổi metadata vhost.

**Lỗi 4 — “Đổi policy TTL nhưng queue vẫn dùng giá trị khác.”** Kiểm tra vhost, regex và priority; xem có `x-message-ttl` ở declaration hoặc operator policy can thiệp không. Ngoài ra, các đặc tính không hỗ trợ policy sẽ không đổi qua policy.

**Lỗi 5 — “Đã chia vhost, sao ứng dụng khác vẫn chậm khi đĩa đầy?”** Vhost chỉ cô lập logic. Các node vẫn chia sẻ CPU/RAM/đĩa cho workload của nhiều vhost; cần theo dõi cảnh báo tài nguyên node, back-pressure, queue growth và áp dụng giới hạn phù hợp.

**Lỗi 6 — “Đổi rabbitmq.conf trên một node nhưng kết quả giữa các node khác nhau.”** Xác minh file được nạp, trạng thái khởi động lại và cấu hình hiệu lực từng node. Đối với những khóa có ý nghĩa cấp cluster nhưng khai báo theo node, cần kiểm tra tính nhất quán trên toàn cluster.

## 7. Tự kiểm tra

1. Bạn cần đổi cổng AMQP từ `5672` sang một cổng khác cho node `rabbit@node-a`. Chọn lớp nào? **Node**, vì listener thuộc tiến trình broker.
2. Bạn cần ngăn `billing_app` đọc queue trong `orders-prod`. Chọn lớp nào? **Quyền trong vhost**, vì authorization gắn với vhost và tên tài nguyên.
3. Bạn cần TTL 5 phút cho mọi queue có tiền tố `audit.temp.` trong vhost `audit`. Chọn lớp nào? **Policy của vhost `audit`**, tác động lên các queue khớp biểu thức; giá trị `message-ttl` là `300000` ms.
4. Bạn muốn mọi queue **đã tồn tại** trở thành quorum chỉ bằng cách đổi `default_queue_type`. Có được không? **Không**; kiểu queue là thuộc tính cố định khi khai báo.
5. Hai vhost có cùng queue tên `events`. Hai queue có cùng dữ liệu và tài nguyên xử lý không? **Không**; chúng là hai tài nguyên logic độc lập, dù có thể chia sẻ tài nguyên máy chủ ở cấp node.

## Tài liệu tham khảo

- [RabbitMQ — Configuration](https://www.rabbitmq.com/docs/configure): các file, biến môi trường và cách kiểm tra cấu hình hiệu lực của node.
- [RabbitMQ — Virtual Hosts](https://www.rabbitmq.com/docs/vhosts): cô lập logic, cấp quyền, metadata, default queue type và giới hạn theo vhost.
- [RabbitMQ — Policies](https://www.rabbitmq.com/docs/policies): user policy, operator policy, priority, các tham số hỗ trợ và quy tắc ưu tiên.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): khai báo queue, optional arguments và ràng buộc về loại queue.
- [RabbitMQ — Limits and Timeouts](https://www.rabbitmq.com/docs/limits): giới hạn theo node, vhost, user và cluster.

**Ghi nhớ:** xác định *đối tượng cần kiểm soát* trước, rồi chọn cấu hình. Node giải quyết cách broker chạy; vhost giải quyết namespace, quyền và hạn mức logic; queue/exchange cùng các policy giải quyết hành vi message. Một policy có thể được **lưu trong phạm vi vhost** nhưng **áp dụng vào tài nguyên** — hai khái niệm này bổ sung cho nhau.
