# Definitions và phạm vi dữ liệu được xuất, nhập trong RabbitMQ

## 1. Mục tiêu bài học và bối cảnh

Trong chương **Cấu hình và chính sách** thuộc module **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ**, chúng ta xây dựng hệ thống nhắn tin bất đồng bộ dựa trên exchange, queue, binding và routing; sử dụng Java/Spring AMQP để gửi nhận; đồng thời cần bảo đảm publisher confirm, consumer acknowledgement, retry, dead-letter, quorum queue, giới hạn tải, bảo mật và vận hành cụm.

Khi di chuyển từ môi trường **development → staging → production**, hoặc khi triển khai một RabbitMQ cluster mới, nhóm vận hành cần khôi phục nhanh **cấu trúc logic** đã được cấu hình. RabbitMQ cung cấp cơ chế **Definitions Export/Import** để xuất và nhập các định nghĩa dưới dạng JSON.

Điểm cần nhớ ngay từ đầu:

> **Definitions là metadata về RabbitMQ, không phải bản sao toàn bộ dữ liệu đang nằm trong queue hoặc stream.** Import definitions có thể tái tạo tên queue, exchange, binding, policy và quyền, nhưng **không đưa các message cũ trở lại**.

Sau bài học, bạn có thể:

1. Giải thích thành phần nào được lưu trong definitions và thành phần nào **không** được lưu.
2. Phân biệt **export/import toàn cluster** với **export/import theo virtual host (vhost)**.
3. Sử dụng `rabbitmqctl`, `rabbitmqadmin v2`, Management UI và HTTP API để thao tác với definitions.
4. Đọc được cấu trúc JSON chứa `vhosts`, `users`, `permissions`, `queues`, `exchanges`, `bindings`, `policies` và runtime parameters.
5. Hiểu import thường **merge** vào cấu hình có sẵn, không tương đương với xóa mọi thứ rồi phục hồi một snapshot.
6. Biết những hạn chế về xung đột queue/exchange immutable, import một phần, khai báo các loại classic/quorum/stream và tương thích phiên bản.
7. Bảo vệ password hashes, quyền truy cập, tham số có thể chứa secret và tránh đẩy bản export production lên Git công khai.
8. Thiết kế bài kiểm tra phục hồi **topology**, kiểm tra riêng phương án backup **message data**, và phân chia trách nhiệm cho IaC/Spring Boot.

### 1.1. Tình huống thực tế

Một dịch vụ đơn hàng sử dụng:

- Vhost `/shop` để cô lập tài nguyên và quyền truy cập.
- Exchange `shop.events` loại `topic`.
- Quorum queue `shop.orders.work` để xử lý nghiệp vụ quan trọng.
- Binding `orders.created` từ exchange tới queue.
- Policy giới hạn TTL/dead-letter theo SLA.
- Tài khoản dịch vụ `order-worker` với quyền tối thiểu.

Giả sử queue đang chứa **12.000 messages chưa xử lý**. Nếu export definitions rồi import vào cluster trống:

- Có thể khôi phục **tên và thuộc tính** của queue, exchange, binding, vhost và quyền được đưa vào bản export.
- **Không** khôi phục 12.000 message nói trên.
- **Không** khôi phục trạng thái xử lý in-flight/ack của consumer từ cluster cũ.
- Muốn bảo toàn message đang tồn tại phải có **chiến lược dữ liệu/DR riêng**, không chỉ import JSON.

## 2. Definitions là gì?

RabbitMQ lưu metadata/schema trong cơ sở dữ liệu nội bộ của broker. Những metadata này mô tả **những đối tượng hệ thống phải có** và **cách chúng liên kết**, khác với message payload hoặc nội dung được ghi trong queue.

```text
RabbitMQ cluster
├── Metadata / Definitions
│   ├── Virtual hosts
│   ├── Users, tags, permissions, topic permissions
│   ├── Queues / Streams (định nghĩa, thuộc tính và arguments)
│   ├── Exchanges (type, durable, arguments)
│   ├── Bindings (source, destination, routing key, arguments)
│   ├── Policies, operator policies
│   └── Runtime parameters / global parameters
│
├── Message data
│   ├── Classic queue messages
│   ├── Quorum queue messages / log
│   └── Stream segment data
│
└── Node / runtime configuration
    ├── rabbitmq.conf, advanced.config, enabled_plugins
    ├── TLS files, Erlang cookie, node identity
    ├── Cluster membership / runtime connections
    └── Metrics, consumers, unacked deliveries
```

**Definitions export chỉ tập trung vào phần metadata.** Node configuration và message data cần cách quản lý/backup khác.

Trong cluster, RabbitMQ sao chép definitions giữa các node theo cơ chế metadata của broker. Về nguyên tắc, export từ một node có thể nhận được topology của **toàn cluster**, không chỉ những queue leader đang chạy tại node đó.

### 2.1. Bảng phạm vi dữ liệu

| Thành phần | Definitions JSON? | Ghi chú |
| --- | --- | --- |
| Vhosts | **Có** trong bản export toàn cluster | Tên vhost, metadata liên quan theo định dạng phiên bản |
| RabbitMQ users và tags | **Có** | Có thể chứa **password hash**, không phải bản export công khai |
| Permissions | **Có** | Configure/write/read theo user và vhost |
| Topic permissions | **Có** | Quyền theo routing topic nếu được cấu hình |
| Exchanges | **Có** | Tên, loại, durability, arguments; không chứa message |
| Queues/quorum/streams | **Có, phần định nghĩa** | Tên, durable, auto-delete, arguments như `x-queue-type` |
| Bindings | **Có** | Source/destination/routing key/binding arguments |
| Policies / operator policies | **Có** khi nằm trong phạm vi export | Quy tắc cấu hình queue/exchange và guardrail |
| Runtime/global parameters | **Có** theo phạm vi/định dạng | Có thể chứa Shovel/Federation connection details và secret |
| Message body/properties trong queue | **Không** | Không thể khôi phục backlog bằng import definitions |
| Message đang `Unacked` | **Không** | Không có trạng thái delivery đang xử lý |
| Consumer registrations / connections / channels | **Không** | Đây là trạng thái runtime, client phải kết nối/subscribe lại |
| Publisher confirm đang chờ | **Không** | Producer cần outbox/retry/idempotency |
| Stream message segments / dữ liệu lịch sử | **Không** | Cần chiến lược backup/replication dữ liệu riêng |
| Consumer offset/checkpoint của ứng dụng | **Không được coi là được bảo đảm phục hồi** | Quản lý bằng ứng dụng/stream tracking và quy trình DR chuyên biệt |
| `rabbitmq.conf` / `advanced.config` | **Không** | Đây là cấu hình node, nằm ngoài definitions JSON |
| TLS certificates / private keys | **Không mặc nhiên** | Nếu đã nhúng secret trong runtime parameter, bản export vẫn có thể chứa secret |
| Erlang cookie, node name, enabled plugins | **Không** | Phải provision riêng trên cluster đích |
| Metrics, DLQ depth, queue Ready/Unacked | **Không** | Không phải snapshot vận hành |

**Phân biệt thêm:** Một dead-letter queue (DLQ) là **queue bình thường** về mặt topology. Definitions có thể giữ định nghĩa DLQ và bindings, **không** giữ số message đã dead-letter nằm trong DLQ ấy.

### 2.2. Vì sao definitions không phải bản backup đầy đủ?

Hai nguồn dữ liệu thay đổi ở nhịp khác nhau:

- **Topology:** thường thay đổi khi deploy, cập nhật policy, tạo vhost hoặc cấp quyền.
- **Message data:** liên tục được publish, deliver, ack, requeue, dead-letter, expire hoặc ghi thêm vào stream.

Bản JSON definitions có thể giúp dựng lại một cluster với **cấu trúc logic tương tự**, nhưng không bảo đảm:

- Có những event đã được publish trước khi cluster cũ hỏng.
- Worker tiếp tục từ cùng delivery tag, offset hay trạng thái processing.
- Các side effect DB được đồng bộ với thời điểm khôi phục queue.
- Broker node mới dùng đúng cấu hình memory alarm, disk alarm, TLS hoặc plugin.

Với workload quan trọng, cần phối hợp **durable queues/streams, replication, publisher confirms, consumer ack, idempotent consumer, transactional outbox** và kế hoạch disaster recovery riêng.

## 3. Nội dung của file definitions JSON

### 3.1. Ví dụ dạng toàn cluster

Một bản definitions toàn cluster có các mảng định nghĩa cho từng loại resource. Ví dụ **giản lược**, có chủ đích bỏ user/password và những trường metadata phụ:

```json
{
  "vhosts": [
    {
      "name": "/shop"
    }
  ],
  "users": [],
  "permissions": [],
  "topic_permissions": [],
  "parameters": [],
  "global_parameters": [],
  "policies": [
    {
      "vhost": "/shop",
      "name": "orders-ttl",
      "pattern": "^shop\\.orders\\.",
      "apply-to": "queues",
      "definition": {
        "message-ttl": 600000
      },
      "priority": 0
    }
  ],
  "operator_policies": [],
  "exchanges": [
    {
      "name": "shop.events",
      "vhost": "/shop",
      "type": "topic",
      "durable": true,
      "auto_delete": false,
      "internal": false,
      "arguments": {}
    }
  ],
  "queues": [
    {
      "name": "shop.orders.work",
      "vhost": "/shop",
      "durable": true,
      "auto_delete": false,
      "arguments": {
        "x-queue-type": "quorum"
      }
    }
  ],
  "bindings": [
    {
      "vhost": "/shop",
      "source": "shop.events",
      "destination": "shop.orders.work",
      "destination_type": "queue",
      "routing_key": "orders.created",
      "arguments": {}
    }
  ]
}
```

**Chú ý:**

- Đây là mẫu học thuật thể hiện **định nghĩa topology**, không phải bản export nguyên vẹn từ một phiên bản cụ thể. Bản xuất thực tế có thể có thêm `rabbit_version`, `rabbitmq_version`, metadata vhost và các section khác.
- `"x-queue-type": "quorum"` là queue argument dùng để tạo loại queue thích hợp; import không đổi một classic queue có sẵn thành quorum tại chỗ.
- `message-ttl` trong `policies[].definition` dùng khóa policy, khác với queue argument `x-message-ttl` nằm trong `queues[].arguments`.
- `vhost` trong các section cluster-wide là **phạm vi tên**, không phải thay cho tên exchange/queue.
- Với queue quorum, môi trường đích phải có broker/cluster đáp ứng điều kiện queue type/replica; một node có thể tạo queue nhưng không mang lại HA thực sự.
- Không nên đặt một “mẫu JSON” đã được cắt tay vào production mà **không thử import trước**, vì quy tắc xác thực fields, plugin và phiên bản có thể khác nhau.

### 3.2. Các section có liên quan đến bảo mật

```json
{
  "users": [
    {
      "name": "order-worker",
      "password_hash": "<HASH_REDACTED>",
      "hashing_algorithm": "rabbit_password_hashing_sha256",
      "tags": []
    }
  ],
  "permissions": [
    {
      "user": "order-worker",
      "vhost": "/shop",
      "configure": "^$",
      "write": "^shop\\.events$",
      "read": "^shop\\.orders\\.work$"
    }
  ]
}
```

Ví dụ **cố ý che hash** và không được dùng làm file import thật. Giá trị hash và thuật toán thực tế do bản export trả về; không gán thủ công một hash giả rồi cố import.

Trong RabbitMQ:

- User record có thể chứa **password hash** và thuật toán hash; hash **vẫn là dữ liệu nhạy cảm**, cần bảo vệ như credential material.
- Permission regex có thể cấp quyền rất rộng, ví dụ `".*"`; không import tràn lan quyền administrator từ production sang dev.
- Runtime parameters của dynamic Shovel/Federation hoặc plugin khác có thể chứa URI/credential hay endpoint nội bộ; phải kiểm tra trước khi đưa ra khỏi môi trường.
- **Không cần in mật khẩu rõ ra file definitions** để thực hiện export.

### 3.3. Mối liên hệ với Spring AMQP

Spring Boot có thể khai báo `Exchange`, `Queue` và `Binding` bằng Spring Beans rồi để `RabbitAdmin` khai báo khi kết nối:

```java
@Bean
public TopicExchange events() {
    return new TopicExchange("shop.events", true, false);
}

@Bean
public Queue orders() {
    return QueueBuilder.durable("shop.orders.work")
        .quorum()
        .build();
}

@Bean
public Binding orderBinding(Queue orders, TopicExchange events) {
    return BindingBuilder.bind(orders)
        .to(events)
        .with("orders.created");
}
```

**Definitions import** và **RabbitAdmin declaration** đều có thể ảnh hưởng topology, nhưng chúng không phải hai nguồn tự động đồng bộ. Nếu hai bên khai báo cùng queue khác type/arguments, AMQP `queue.declare` có thể báo `PRECONDITION_FAILED - inequivalent arg` hoặc import giữ lại object cũ tùy đường import.

Hệ thống nên quy định **ai sở hữu topology**: broker provisioning/IaC, definitions versioned, hay Spring application. Không để các nguồn liên tục ghi đè nhau mà không có quy trình thay đổi.

## 4. Export definitions toàn cluster

Các cách xuất definitions được RabbitMQ hỗ trợ:

| Cách | Phụ thuộc Management plugin? | Phạm vi thường dùng |
| --- | --- | --- |
| `rabbitmqctl export_definitions` | **Không** | Snapshot schema của cluster qua CLI Erlang |
| `rabbitmqadmin v2 definitions export` | **Có**, dùng HTTP API | Automation và export có transformations |
| `GET /api/definitions` | **Có** | HTTP API export toàn cluster |
| Management UI → Overview / Definitions | **Có** | Thao tác thủ công cho lab và backup nhỏ |

### 4.1. `rabbitmqctl`

Trên broker node hoặc nơi có CLI đủ quyền truy cập node:

```bash
# Đường dẫn sau là trên máy thực thi rabbitmqctl.
rabbitmqctl export_definitions /secure/backups/rabbitmq-defs.json

# Khôi phục topology khi đã kiểm tra file/cluster đích:
rabbitmqctl import_definitions /secure/backups/rabbitmq-defs.json
```

`rabbitmqctl` làm việc với broker qua cơ chế CLI nội bộ, **không cần bật management plugin**. Nó vẫn yêu cầu đủ quyền truy cập node/RabbitMQ CLI, môi trường và xác thực tương ứng (ví dụ Erlang cookie), không phải ai cũng có thể chạy từ laptop tùy ý.

PowerShell trên máy có RabbitMQ CLI:

```powershell
rabbitmqctl.bat export_definitions C:\backups\rabbitmq-defs.json

# Chỉ chạy import sau khi đã review file và kiểm tra môi trường đích:
rabbitmqctl.bat import_definitions C:\backups\rabbitmq-defs.json
```

Bản export là JSON metadata **tại thời điểm đọc**. Không xem thao tác export trên một node đang hoạt động là transaction bao trùm tất cả message/data hoặc một cơ chế khóa publishers/consumers.

### 4.2. `rabbitmqadmin v2`

`rabbitmqadmin v2` là CLI dùng **RabbitMQ Management HTTP API**:

```bash
# Export toàn cluster vào file.
rabbitmqadmin definitions export --file ./rabbitmq.cluster.definitions.json

# Hoặc in ra stdout; chỉ dùng nếu đã kiểm soát rò rỉ dữ liệu log/terminal.
rabbitmqadmin definitions export --stdout

# Import definitions từ file (chỉ trên môi trường đã được duyệt).
rabbitmqadmin definitions import --file ./rabbitmq.cluster.definitions.json
```

Lệnh yêu cầu management plugin/API hoạt động và một tài khoản có quyền phù hợp. Cách cung cấp host, vhost và credentials có thể qua cấu hình CLI hoặc environment theo phiên bản; dùng `rabbitmqadmin help` để xác minh flags. **Đừng hardcode password** vào lệnh được lưu trong shell history hoặc pipeline log.

**Đừng nhầm cú pháp:** `rabbitmqadmin v2 definitions export --file ...` khác một số cú pháp của `rabbitmqadmin` đời cũ (v1). Pin CLI version trong automation hoặc kiểm tra `rabbitmqadmin definitions export --help` trên môi trường thực tế.

### 4.3. HTTP API toàn cluster

Với Management HTTP API, dùng:

```bash
# Ví dụ cho môi trường lab: thay BASE_URL và dùng credential được quản lý an toàn.
# /api/definitions: cluster-wide export
curl --fail --silent --show-error \
  --user "$RABBIT_USER:$RABBIT_PASSWORD" \
  -H 'Accept: application/json' \
  "$BASE_URL/api/definitions" \
  -o rabbitmq.cluster.definitions.json

# /api/definitions: cluster-wide import; nguy cơ thay đổi metadata thật.
curl --fail --silent --show-error \
  --user "$RABBIT_USER:$RABBIT_PASSWORD" \
  -H 'Content-Type: application/json' \
  -X POST \
  --data-binary @rabbitmq.cluster.definitions.json \
  "$BASE_URL/api/definitions"
```

Trong production, `BASE_URL` nên là **HTTPS endpoint** của RabbitMQ Management API; tránh truyền password qua HTTP plaintext. Biến môi trường giúp ví dụ dễ đọc nhưng vẫn cần quản lý secret an toàn và tránh in lệnh đã expand trong CI logs. Đặt quyền file export hạn chế, không gửi nội dung file ra log.

`GET /api/definitions` lấy metadata **toàn cluster** theo quyền của người thực hiện. Phạm vi export này không chỉ là các queue của một ứng dụng; nó có thể kèm users, permissions và nhiều vhosts.

## 5. Export/import theo virtual host: khác với toàn cluster

Một cluster thường phục vụ nhiều ứng dụng/tenant thông qua các vhost:

```text
RabbitMQ cluster
├── /shop
│   ├── shop.events
│   ├── shop.orders.work
│   └── shop.payment.work
├── /analytics
│   └── analytics.audit.stream
└── /sandbox
    └── sandbox.testing.queue
```

Khi chỉ muốn seed topology cho `/shop`, không cần đưa toàn bộ dữ liệu vhost khác và mọi user của cluster vào file đích.

### 5.1. Endpoint vhost-specific

```bash
# / trong URL phải percent-encode thành %2F.
# Export vhost /shop: tên slash đầu tiên được encode thành %2F.
curl --fail --silent --show-error \
  --user "$RABBIT_USER:$RABBIT_PASSWORD" \
  "$BASE_URL/api/definitions/%2Fshop" \
  -o shop.vhost.definitions.json

# Import vào vhost /staging-shop (PHẢI tồn tại sẵn):
curl --fail --silent --show-error \
  --user "$RABBIT_USER:$RABBIT_PASSWORD" \
  -H 'Content-Type: application/json' \
  -X POST \
  --data-binary @shop.vhost.definitions.json \
  "$BASE_URL/api/definitions/%2Fstaging-shop"
```

**Các điểm quan trọng:**

1. `/api/definitions/{vhost}` là format **vhost-specific**, không giống `/api/definitions` toàn cluster.
2. Bản export vhost-specific không gắn cố định tên vhost nguồn theo cách của cluster-wide definitions; nó có thể import vào **vhost đích khác**.
3. Tài khoản/vhost đích, plugin và quyền cần được provision/kiểm tra theo hướng dẫn phiên bản trước khi import.
4. Không POST file **cluster-wide** lên endpoint **vhost-specific** và ngược lại; RabbitMQ yêu cầu đúng format.
5. Nếu vhost tên là dấu gạch chéo `/`, path segment phải encode thành `%2F`; với `/shop` là `%2Fshop`. Kiểm tra proxy/gateway có giữ đúng encoded path hay không.

Ví dụ `rabbitmqadmin v2`:

```bash
# Export chỉ /shop:
rabbitmqadmin --vhost "/shop" definitions export_from_vhost \
  --file ./shop.vhost.definitions.json

# Import bản vhost-specific vào /staging-shop đã tạo:
rabbitmqadmin --vhost "/staging-shop" definitions import_into_vhost \
  --file ./shop.vhost.definitions.json
```

Lệnh chỉ xử lý đối tượng trong phạm vi vhost được chọn theo semantics của CLI/API, **không chuyển message backlog từ source sang target**.

### 5.2. Export vhost cụ thể có xuất toàn bộ users không?

Không. RabbitMQ sẽ loại bỏ thông tin không thuộc phạm vi hoặc không liên quan, bao gồm dữ liệu các vhost khác và users không có quyền với vhost đích theo cách export hiện hành. Dù vậy, file vẫn có thể chứa **user records/password hashes** hoặc phần quyền có liên quan.

Khi mục tiêu chỉ là topology, nên **lọc bỏ section nhạy cảm** và để một hệ thống quản lý danh tính/secret tạo user, permissions cho môi trường đích. Không dùng giả định “vhost-only thì file chắc chắn không có secret”.

### 5.3. Khi nào dùng cluster-wide, khi nào dùng vhost-only?

| Bài toán | Lựa chọn | Lý do |
| --- | --- | --- |
| Dựng lại toàn bộ schema của một cluster mới | Export/import toàn cluster | Cần vhost, users, permissions, policies, objects nhiều vhost |
| Chuyển riêng ứng dụng `order-service` sang vhost staging | Vhost-specific | Tránh kéo theo topology tenant khác |
| Di chuyển 500.000 messages đang tồn tại | **Không đủ với cả hai** | Definitions không có message data |
| Backup user/permissions toàn cluster | Cluster-wide với kiểm soát secret | Vhost-specific có thể bỏ sót users ngoài phạm vi |
| Chia sẻ topology demo cho đội phát triển | Vhost-only và scrub secret, hoặc JSON tối thiểu | Giảm phạm vi/phơi lộ |
| Tạo một QA cluster chạy cùng cấu hình plugin/TLS | Definitions **cộng** node provisioning | JSON không tái tạo plugin, TLS, cookie hoặc listener config |

## 6. Import là **merge**, không phải restore ảnh chụp nguyên trạng

Một nhầm lẫn rất phổ biến: import file `definitions.json` sẽ “trả broker về đúng trạng thái cũ và xóa những gì không có trong file”. **Không đúng** với hành vi import thông thường.

RabbitMQ Management HTTP API quy định:

- Các object đã tồn tại nhưng **không nằm trong file** **không bị xóa tự động**.
- Các object dạng **immutable** đã có mà định nghĩa xung đột (ví dụ queue/exchange/binding theo quy tắc API) có thể được giữ nguyên, không sửa tại chỗ.
- Các object dạng **mutable** có thể được cập nhật/ghi đè bằng giá trị từ file.
- Nếu import gặp lỗi, hệ thống có thể ở trạng thái **đã áp dụng một phần** chứ không rollback toàn bộ.

### 6.1. Ví dụ dễ hiểu

```text
Cluster đích trước import:
  queue A (classic)
  queue B (quorum)
  policy ttl-60s

File definitions:
  queue A (quorum)       <-- xung đột type: immutable
  queue C (classic)      <-- chưa có
  policy ttl-120s        <-- mutable policy

Cluster đích sau import (phải kiểm chứng thực tế):
  queue A vẫn classic    <-- import không biến classic thành quorum
  queue B vẫn tồn tại    <-- không có trong file nhưng không bị xóa
  queue C có thể được tạo
  policy có thể được cập nhật
```

**Không dùng import để migration loại queue** hoặc để “dọn sạch queue thừa”. Nếu cần chuyển classic → quorum → stream, tạo **queue mới**, cập nhật binding/routing, drain/backfill message theo kế hoạch và kiểm thử idempotency.

**Lưu ý phân biệt kênh thay đổi:** RabbitMQ `queue.declare` từ Java/Spring AMQP có thể trả `PRECONDITION_FAILED` khi tham số của queue tồn tại không tương đương. HTTP definitions import có semantics xử lý xung đột riêng; không suy rằng hai cơ chế phản ứng giống nhau.

### 6.2. Import lúc node khởi động

RabbitMQ hiện đại cho phép nạp definitions trực tiếp từ file cục bộ hoặc HTTPS ngay trong quá trình khởi động node. Tài liệu chính thức cho biết **boot-time import không ghi đè các đối tượng đã có**; dùng cách này chủ yếu để **seed schema**.

Trong cluster có nhiều node, nếu mỗi node cùng import file lớn lúc boot, sẽ phát sinh công việc lặp; có thể chọn import **sau khi cluster đã hình thành** cho topology lớn.

**Vì có nhiều cơ chế import** (`rabbitmqctl`, HTTP API, boot-time), **hãy kiểm tra tài liệu đúng phiên bản và test thực tế** trước khi dựa vào tính idempotent, overwrite hoặc conflict behavior. Không thiết kế “schema sync” bằng cách chạy import lặp vô hạn và hy vọng nó luôn sửa mọi khác biệt.

## 7. Nạp definitions tự động khi RabbitMQ khởi động

### 7.1. Từ file cục bộ

Ví dụ trong `rabbitmq.conf` của broker (đây là **cấu hình node**, không phải nội dung definitions JSON):

```ini
# RabbitMQ hiện đại: import definitions không yêu cầu management plugin.
definitions.import_backend = local_filesystem
definitions.local.path = /etc/rabbitmq/definitions.json

# Có thể giảm import lặp nếu file không đổi.
definitions.skip_if_unchanged = true
```

Cần đảm bảo:

- File được mount vào **đúng container/node** trước khi RabbitMQ khởi động.
- User chạy RabbitMQ có quyền đọc file.
- JSON hợp lệ, plugin cần dùng đã được bật.
- Vhost, queue type và policy được phiên bản RabbitMQ hỗ trợ.
- File được versioned/kiểm soát cập nhật; dữ liệu nhạy cảm được quản lý an toàn.

Khi dùng Docker/Kubernetes, `ConfigMap` chỉ phù hợp cho JSON **đã loại bỏ secret**. Nếu definitions còn users/password hashes, URI có credential hoặc dữ liệu nhạy cảm, dùng kênh secret/volume phù hợp và RBAC chặt.

### 7.2. Từ HTTPS

```ini
definitions.import_backend = https
definitions.https.url = https://config.example.internal/rabbitmq/definitions.json

# Dùng TLS verification và CA nội bộ phù hợp.
definitions.tls.verify = verify_peer
definitions.tls.cacertfile = /etc/rabbitmq/ca.pem
```

Cấu hình cần điều chỉnh theo RabbitMQ release và chính sách TLS. **Không tắt kiểm tra certificate** chỉ để khởi động nhanh; definitions có thể chứa mật khẩu hash, quyền và thông tin định tuyến nhạy cảm, nên phải bảo vệ cả đường truyền lẫn endpoint cung cấp file.

### 7.3. Khi dùng definitions để seed node mới

Đặc biệt lưu ý: nếu node **chưa được khởi tạo** và import definitions lúc boot, RabbitMQ có thể **không tự tạo default vhost và default guest user**. Nếu không có người dùng/permission được seed phù hợp, ứng dụng sẽ không thể kết nối.

Trong production, nên tạo **user riêng có credential duy nhất và quyền tối thiểu** qua quy trình provisioning/secret manager; không dựa vào account `guest` mặc định. Tránh đưa bản export prod chứa user admin thật sang staging.

## 8. Export và transformation: chuẩn hóa file trước khi chia sẻ

`rabbitmqadmin v2` hỗ trợ các phép biến đổi (`--transformations`) khi export. Đây là bước hữu ích để tách một bản snapshot vận hành thành **bản topology an toàn hơn để commit/version**.

### 8.1. Loại bỏ users và permissions

```bash
rabbitmqadmin definitions export --stdout \
  --transformations exclude_users,exclude_permissions \
  > definitions.topology-only.json
```

Bản file này vẫn có thể chứa runtime parameters hoặc thông tin môi trường khác. Nếu mục tiêu là chia sẻ công khai, hãy tiếp tục rà soát mọi section và các giá trị arguments.

### 8.2. Ẩn danh user

```bash
rabbitmqadmin definitions export \
  --file ./definitions.obfuscated.json \
  --transformations obfuscate_usernames
```

Transformation làm mờ username và password, đồng thời chỉnh references trong permissions nhất quán. Tuy nhiên:

- Đây là **giảm rủi ro rò rỉ**, không phải chứng nhận rằng toàn file không có secret.
- Runtime parameters, endpoint, tên hệ thống nội bộ và policy names vẫn có thể lộ thông tin.
- Đừng import bản obfuscated vào production như một bản phục hồi user thực.

### 8.3. Loại runtime parameters và legacy policy

```bash
# Loại bỏ runtime parameters, ví dụ Shovel/Federation connection details.
rabbitmqadmin definitions export --file ./defs-no-parameters.json \
  --transformations exclude_runtime_parameters

# Migration từ classic mirrored queues đời cũ: strip keys và xóa policy rỗng.
rabbitmqadmin definitions export --file ./defs-migrated.json \
  --transformations strip_cmq_keys_from_policies,drop_empty_policies
```

Legacy classic queue mirroring `ha-mode`/`ha-sync-mode` không còn là hướng cấu hình hợp lệ trên các bản RabbitMQ 4.x. Nếu khôi phục bản export từ RabbitMQ 3.13, không nên import mù quáng các policy cũ; đối chiếu release notes, feature flags, queue types và xác minh topology sau import.

### 8.4. Review file an toàn

Trước khi commit definitions vào repository:

1. Kiểm tra section `users`, `permissions`, `parameters` và `global_parameters`.
2. Tìm các khóa `password`, `password_hash`, `uri`, `token`, `secret`, `username`, `certificate`, `private_key` (có thể nằm sâu trong JSON).
3. Loại bỏ những vhosts, exchanges, queues hoặc policy của tenant không liên quan.
4. Loại thông tin môi trường đặc thù (hostname nội bộ, federation upstream, shovel endpoint).
5. Đặt quyền file và secret scanning trong CI; không in toàn JSON ra stdout của pipeline.
6. Review diff của queue types, durability, bindings, DLX, TTL, retention, priorities, permissions.
7. Lưu cùng **broker version/CLI version và provenance** trong tài liệu vận hành, không cần nhúng metadata riêng trái schema vào file dùng import.

Nếu lỡ công khai một bản chứa credential hoặc hash, không chỉ xóa Git commit. Cần đánh giá mức độ phơi lộ, **xoay vòng credential**, rà soát log/access và xử lý theo quy trình bảo mật.

## 9. Definitions, policies và queue arguments

### 9.1. Đừng nhầm queue arguments với policy

Trong definitions:

```json
{
  "queues": [
    {
      "name": "orders.work",
      "vhost": "/shop",
      "durable": true,
      "auto_delete": false,
      "arguments": {
        "x-queue-type": "quorum"
      }
    }
  ],
  "policies": [
    {
      "name": "orders-limits",
      "vhost": "/shop",
      "pattern": "^orders\\.",
      "apply-to": "queues",
      "definition": {
        "message-ttl": 300000,
        "max-length": 50000
      },
      "priority": 5
    }
  ]
}
```

Queue arguments gắn với lúc khai báo đối tượng, còn policy là lớp quy tắc có thể áp dụng động cho những queue/exchange khớp pattern theo tính năng được hỗ trợ.

| Thuộc tính | Đặt ở đâu? | Cần lưu ý khi import |
| --- | --- | --- |
| `x-queue-type` | Queue argument hoặc Default Queue Type của vhost khi khai báo | Loại queue là **immutable**, không đổi classic ↔ quorum ↔ stream bằng import |
| `x-message-ttl` | Queue argument | Có thể xung đột/ưu tiên hơn user policy |
| `message-ttl` | Policy definition | Dễ thay đổi qua policy, tuân thủ precedence |
| `x-dead-letter-exchange` | Queue argument | Muốn thay động nên cân nhắc policy |
| `dead-letter-exchange` | Policy definition | Cần exchange đích, bindings và quyền |
| `x-delivery-limit` | Quorum queue argument | Xem phiên bản broker và khả năng cấu hình |
| `x-max-age` | Stream queue argument | Không có nghĩa là message TTL kiểu classic |
| `max-age` | Stream policy nếu broker hỗ trợ | Retention khác với ack của consumer |
| `x-max-priority` | Classic queue lúc khai báo | Không áp dụng cho quorum/stream theo kiểu classic |

Khi user policy và queue declaration cùng nêu một giới hạn, **client-provided x-argument thường được ưu tiên hơn user policy**. Operator policy là guardrail cấp quản trị và có quy tắc precedence riêng; với nhiều giới hạn số, ngưỡng nhỏ hơn được áp dụng. Hãy kiểm chứng “effective policy” sau import, không chỉ đọc mỗi JSON.

### 9.2. Thứ tự dependencies khi dựng topology

Khi import một tập definitions có dependency:

```mermaid
flowchart LR
    V["Vhost"] --> P["Users / permissions"]
    V --> E["Exchanges"]
    V --> Q["Queues / streams"]
    E --> B["Bindings"]
    Q --> B
    E --> DLX["Dead-letter exchange"]
    DLX --> DLQ["DLQ binding và DLQ"]
    Q --> POL["Policies / queue arguments"]
```

RabbitMQ import toàn file có cơ chế xử lý các loại object, nhưng **người vận hành vẫn phải xác nhận mọi dependency tồn tại** sau import. Những queue có `x-dead-letter-exchange` trỏ tới exchange không được import, hoặc `binding` trỏ tới queue thiếu do plugin/type failure, có thể để lại topology không hoàn chỉnh.

Với Spring Boot, nếu app tự declare topology cùng lúc startup, có thể gặp race giữa `RabbitAdmin` và import. Nên hoàn tất provisioning trước khi khởi động publisher/consumer cần topology hoặc có readiness gate kiểm tra trạng thái thật.

## 10. Những khác biệt theo phiên bản RabbitMQ

### 10.1. Queue types và migration

Trên RabbitMQ 4.x:

- Classic queue vẫn tồn tại nhưng không có classic queue mirroring cũ.
- Quorum queue cần các điều kiện về replica/cluster; có delivery-limit behavior phụ thuộc version.
- Stream là loại queue có retention và replay, không thể biến classic queue hiện hữu thành stream bằng JSON import.
- Các plugin và exchange types tùy biến phải sẵn sàng trước khi nhập definitions chứa chúng.
- Những argument/policy bị bỏ hoặc đổi semantics giữa các release phải được kiểm tra trước migration.

Nếu mục tiêu chuyển từ RabbitMQ 3.13 sang 4.x, nên dùng transformations phù hợp, review queue types và chạy thử trên cluster staging có cùng release đích.

### 10.2. Không bảo đảm compatible hai chiều tuyệt đối

Một file export từ RabbitMQ mới không nhất thiết import được vào broker cũ: object types, fields, feature flags hoặc plugin-specific parameters có thể khác. Ngược lại, file đời cũ có policy không còn hỗ trợ.

Quy trình an toàn:

1. Ghi nhận version của broker nguồn, đích và CLI.
2. Export file cần thiết; lưu bản gốc trong kho backup an toàn.
3. Tạo bản **đã chuẩn hóa** cho môi trường đích.
4. Test import trên staging **trống** có cùng version/plugin với đích.
5. Xác minh topology, permissions và các phép publish/consume thật.
6. Đọc diff và xử lý từng xung đột trước khi nhập production.
7. Có rollback/runbook; không mặc định import thất bại sẽ rollback toàn bộ thay đổi.

## 11. Quy trình backup và restore topology có kiểm soát

### 11.1. Runbook đề xuất

```mermaid
flowchart TD
    A["Kiểm kê broker, version, vhosts, plugins, queue types"] --> B["Export cluster-wide/vhost-specific definitions"]
    B --> C["Lưu bản gốc có quyền hạn chế"]
    C --> D["Tạo bản đã scrub secret và chuẩn hóa version"]
    D --> E["Review diff / policy / queue arguments"]
    E --> F["Import thử vào cluster staging trống"]
    F --> G{"Topology và behavior pass?"}
    G -- "Không" --> H["Sửa schema/plugin/migration plan rồi test lại"]
    H --> F
    G -- "Có" --> I["Backup cấu hình/dữ liệu và lập change window"]
    I --> J["Import vào cluster đích"]
    J --> K["Kiểm tra object counts, bindings, permissions và publish/consume"]
    K --> L["Bật app traffic; monitor confirms, unacked, DLQ, errors"]
```

**Trước import production:**

- Có snapshot definitions hiện tại của cluster đích để đối chiếu, nhưng không giả định có thể đảo ngược mọi thay đổi chỉ bằng import file cũ.
- Có danh sách queue/streams đang tồn tại và backlog, vì import không di chuyển hay bảo tồn payload.
- Có plan nếu import cập nhật mutable policy hoặc permission gây thay đổi xử lý message.
- Có kế hoạch bảo mật cho tài khoản admin/CI chạy lệnh import.

### 11.2. Mẫu kiểm tra JSON bằng công cụ chỉ đọc

```bash
# Validate JSON syntax, KHÔNG thực hiện import:
jq empty ./definitions.json

# Thống kê object counts, KHÔNG in secrets:
jq '{
  vhosts: (.vhosts // [] | length),
  users: (.users // [] | length),
  queues: (.queues // [] | length),
  exchanges: (.exchanges // [] | length),
  bindings: (.bindings // [] | length),
  policies: (.policies // [] | length),
  parameters: (.parameters // [] | length)
}' ./definitions.json

# Kiểm tra queue types và vhost (không bao gồm message):
jq -r '.queues[]? | [.vhost, .name, (.arguments["x-queue-type"] // "DQT")] | @tsv' \
  ./definitions.json
```

Chú ý `"DQT"` ở trên chỉ là **nhãn cảnh báo chưa khai báo `x-queue-type`**, không phải khẳng định broker hiện đang dùng loại queue nào. Muốn biết loại queue thực tế phải kiểm tra broker/vhost Default Queue Type và object hiện có.

PowerShell có thể dùng `ConvertFrom-Json` để đọc file mà không chạy import, nhưng với file lớn và các field phức tạp hãy kiểm soát memory và không dump toàn bộ dữ liệu nhạy cảm.

### 11.3. So sánh topology sau import

Đề xuất kiểm tra:

- Vhost names, users và permission scope.
- Queue names, `durable`, queue type classic/quorum/stream, arguments.
- Exchange names, types, durability, internal flag.
- Bindings: source, destination, destination type, routing key và arguments.
- Policies/operator policies và effective policy; runtime parameters được phép tồn tại.
- Import logs, warnings/errors và objects không tạo được.
- Test publish với `mandatory=true` + publisher confirms; có route tới queue dự kiến.
- Test consumer ack/nack/DLX trong vhost đích nếu có tác động.
- Kiểm tra topology không bị trùng giữa app `RabbitAdmin` và provisioning.

**So sánh JSON dạng string trực tiếp** có thể báo diff giả do thứ tự arrays/fields; nên canonicalize/sort theo tên object, vhost và category, kiểm tra semantics. Đồng thời có một phép integration test gửi **message thử mới** để xác nhận exchange-binding-queue hoạt động; không có cách test “khôi phục các message cũ” chỉ từ definitions.

## 12. Test lab: khôi phục topology vào cluster trống

### 12.1. Mục tiêu

Chứng minh rằng import definitions khôi phục **metadata**, nhưng **không khôi phục message backlog**.

**Môi trường:** hai RabbitMQ instance/cluster dùng cho test (SOURCE và TARGET), cùng phiên bản và plugin. Không làm bài lab này trên production.

### 12.2. Các bước

1. Tại SOURCE, tạo vhost `/lab`, exchange `lab.events` kiểu topic, queue `lab.orders` durable, binding `orders.#`.
2. Tạo policy `lab-ttl` trong vhost `/lab` để áp dụng TTL cho queue phù hợp, hoặc giữ policy riêng biệt để dễ quan sát.
3. Tạo user test với quyền vừa đủ, tránh account admin thật.
4. Publish 3 messages có ID `LAB-1`, `LAB-2`, `LAB-3` vào `lab.orders`, **không start consumer**.
5. Xác minh tại SOURCE có 3 messages ở trạng thái Ready.
6. Export definitions toàn cluster hoặc của vhost `/lab`, lưu file ở nơi có quyền hạn chế.
7. Đọc JSON: xác nhận `queues`, `exchanges`, `bindings`, policy và `vhost` thuộc format phù hợp; tìm xem có `LAB-1`/body không.
8. Tạo TARGET trống cùng version, cung cấp plugin và tạo vhost đích nếu import vhost-specific.
9. Import definitions vào TARGET; kiểm tra queue/exchange/binding/policy tồn tại.
10. Kiểm tra **Ready=0, Unacked=0** trên queue mới nếu không có producer nào gửi dữ liệu tới TARGET. Các message LAB-1..3 vẫn chỉ nằm ở SOURCE.
11. Publish `LAB-4` vào exchange trên TARGET, xác minh queue trên TARGET nhận message theo binding.
12. Xác nhận người dùng/permission được import đúng phạm vi (hoặc được provision riêng nếu file đã scrub).

**Kết luận test:** Metadata có thể tái tạo; message payload không nằm trong definitions. Nếu cần di chuyển message, phải xây hoặc chọn **phương án dữ liệu riêng** (backup/restore offline theo ràng buộc node identity, shovel/bridge/re-publish với confirms và deduplication, stream replication/DR nếu phù hợp).

### 12.3. Thử merge và xung đột

Trong môi trường TARGET test:

1. Thêm queue `lab.extra` không nằm trong file definitions.
2. Import lại cùng file.
3. Kiểm tra `lab.extra` **vẫn tồn tại**; import không phải lệnh prune tất cả object thừa.
4. Tạo một queue cùng tên nhưng type/arguments khác trong một thử nghiệm **cô lập**.
5. Import file và quan sát behavior, log errors/warnings.
6. Xác nhận import không tự chuyển queue type; đối chiếu với `PRECONDITION_FAILED` nếu Spring app redeclare qua AMQP.
7. Cố tình tạo file chứa một định nghĩa invalid trong test để xem import có thể **partial apply** và tìm phương án cleanup/reconcile.

Không xóa queue có dữ liệu thực để cố cho file import “pass”. Mọi thao tác destructive chỉ làm trong lab đã cô lập.

## 13. Phân biệt Definitions Export với các cơ chế khác

| Công cụ / cơ chế | Giải quyết vấn đề gì? | Có khôi phục message cũ? | Điều cần lưu ý |
| --- | --- | --- | --- |
| Definitions JSON export/import | Backup/seed schema: vhosts, topology, users, policies... | **Không** | Import merge, không phải full state restore |
| `rabbitmq.conf` / IaC provisioning | Cấu hình node, plugin, TLS, cluster policy, vận hành | **Không** | Cần kết hợp với definitions hoặc app declarations |
| Spring `RabbitAdmin` / `Declarables` | App tự declare exchange/queue/binding | **Không** | Có thể xung đột queue type/arguments |
| Node data directory backup | Dữ liệu disk của node (definitions và message stores) | **Có thể**, theo runbook và ràng buộc phục hồi | Không sao chép tùy tiện từ node đang chạy; node identity/version quan trọng |
| Quorum/stream replication | Chịu lỗi node theo quorum/replica | Bảo vệ dữ liệu theo replica/majority, **không phải backup độc lập** | Không cứu mọi sự cố logic/xóa nhầm |
| Shovel/Federation/re-publish | Chuyển/nhân dòng message giữa broker | Có thể di chuyển message với điều kiện cụ thể | Thận trọng duplicate, acknowledgements, ordering |
| Transactional outbox/inbox | Phục hồi sự kiện nghiệp vụ và chống xử lý trùng | Phục hồi từ nguồn DB nếu còn dữ liệu | Cần vận hành dispatcher, retry và dedupe |
| Backup ứng dụng/DB | Lưu dữ liệu nghiệp vụ ở hệ thống sở hữu | Không trực tiếp backup RabbitMQ queue | Cần đối soát ranh giới broker ↔ DB |

### 13.1. Message backup không đơn giản là copy thư mục khi node chạy

RabbitMQ lưu message data ở những vùng dữ liệu riêng tùy classic/quorum/stream, gắn với node và topology. Backup disk ở thời điểm broker đang ghi có thể tạo snapshot không nhất quán.

Hướng dẫn backup/restore chính thức có ràng buộc chặt về **node name**, cluster membership, trạng thái node khi backup và đặc biệt quorum/streams. Nên ưu tiên thiết kế DR phù hợp thay vì sao chép thủ công một thư mục từ node A sang node B và coi đó là restore hợp lệ.

Trong bất kỳ trường hợp nào, **đừng hiểu import definitions là restore của message store**.

## 14. Bảo mật và quản trị quyền

### 14.1. Vòng đời của file export

- Lưu file dưới quyền đọc của người/quy trình thực sự cần; dùng storage encryption at rest.
- Không đưa bản export production chứa hashes hoặc runtime secret lên repository, ticket công khai hoặc kênh chat không kiểm soát.
- Tránh giữ bản dump lâu hơn retention policy; xóa an toàn các bản tạm sau khi test.
- Bảo vệ Management API bằng HTTPS và firewall/network policy; hạn chế RBAC của tài khoản export/import.
- Tách tài khoản **chỉ đọc/backup** và tài khoản **có quyền import/update** nếu hệ thống phân quyền cho phép.
- Log ai đã export/import, từ môi trường nào, checksum của artifact và kết quả verification, không log toàn nội dung file.
- Có secret scanner và review cho file chuẩn bị chia sẻ.

### 14.2. Những điều “không xuất password rõ” vẫn chưa đủ an toàn

Việc export password hash **không biến file thành dữ liệu công khai**. Hash có thể là đối tượng của tấn công offline; user names, tags và permission regex cũng để lộ cấu trúc quyền. Ngoài ra runtime parameters có thể mang endpoint hoặc secret được khai báo từ trước.

Với mục tiêu backup để phục hồi **user authentication**, cần lưu bản export gốc được mã hóa/quản lý bí mật. Với mục tiêu seed **topology**, nên dùng bản đã loại bỏ credentials và provision user bằng secret manager.

### 14.3. Import là thay đổi có quyền cao

Import cluster-wide có thể tạo/sửa metadata trên **nhiều vhost**, thay đổi users/permissions/policies. Phải coi nó là **change management operation** có review, approval, audit và rollback plan. Một lỗi policy hoặc permission có thể gây thay đổi hành vi consumer dù message payload không bị import.

## 15. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Import thành công nhưng queue trống | Definitions không chứa messages | Dùng DR/message migration riêng; không mặc định dữ liệu phải có |
| Import xong queue cũ “thừa” vẫn còn | Import merge, không prune | Quản lý xóa theo quy trình riêng, kiểm tra backlog trước khi xóa |
| Queue classic không biến thành quorum | Queue type immutable | Tạo queue mới và chuyển lưu lượng/dữ liệu có kiểm soát |
| Spring Boot `RabbitAdmin` báo `PRECONDITION_FAILED` | Queue/exchange hiện có khác arguments/type | Đối chiếu definitions và Bean declarations, không xóa bừa queue |
| Export vhost-only rồi POST vào `/api/definitions` | Sai định dạng cluster-wide vs vhost-specific | Dùng endpoint `/api/definitions/{vhost}` phù hợp |
| API trả 401/403 | Sai quyền/credential hoặc vhost | Kiểm tra account, tags/permissions, RBAC |
| API 404 với vhost `/` | Sai encode dấu slash | Dùng `%2F` trong path |
| Boot import không tạo default guest/vhost | Node trống nhập definitions không gồm chúng | Seed user/vhost theo mô hình bảo mật phù hợp |
| Import chỉ áp dụng một phần | File có object invalid hoặc plugin thiếu | Kiểm tra log/import result, reconcile từng object |
| Plugin-specific exchange/parameter không tạo được | Plugin/tính năng đích không có | Bật/cấu hình plugin trước import, kiểm tra version |
| Legacy `ha-mode` gây lỗi trên RabbitMQ 4.x | Policy mirror cũ không được hỗ trợ | Transform `strip_cmq_keys_from_policies,drop_empty_policies` |
| Giao diện Spring nói đã gửi nhưng queue không có message | Import topology không bảo đảm runtime routing | Kiểm tra exchange/bindings, publisher confirms và mandatory returns |
| Thấy hash/URI nhạy cảm trong JSON | Definitions có user hashes/runtime params | Secret-scrub, rotate nếu đã lộ, bảo vệ file |
| Policy cập nhật không hiệu lực | Hardcoded x-arguments thắng user policy hoặc không match pattern | Xem effective policy, pattern/priority và operator policy |
| Node mới không kết nối được với cluster | Definitions không gồm Erlang cookie/cluster configs | Provision node config/cookie/TLS riêng |
| Message tồn tại ở SOURCE nhưng không tới TARGET | Không có message migration | Dùng message transfer/DR đã kiểm thử, xác nhận không mất/không trùng |
| CLI `rabbitmqadmin` báo subcommand không tồn tại | Dùng v1/v2 sai cú pháp | Pin version, dùng `help` cho release đang cài |
| Thay đổi file nhưng boot import không chạy | `definitions.skip_if_unchanged` hoặc path/mount sai | Xem file checksum, config và import logs |
| HTTP import dùng một vhost khác nguồn | Format vhost-specific có thể map sang vhost khác | Xác nhận target vhost, quyền, resource names và routing |

## 16. Câu hỏi tự kiểm tra

1. **Definitions là gì?** — Schema/topology metadata của RabbitMQ, gồm vhost, users, queues, exchanges, bindings, permissions, policies và parameters.
2. **Definitions có chứa message payload đang trong quorum queue không?** — Không.
3. **Export toàn cluster từ một node có chỉ gồm topology của node ấy không?** — Không; definitions là cluster-wide metadata được sao chép giữa các node.
4. **`rabbitmqctl export_definitions` có cần Management plugin?** — Không.
5. **`rabbitmqadmin definitions export` có cần Management plugin?** — Có, vì dùng Management HTTP API.
6. **Sự khác biệt chính giữa `GET /api/definitions` và `GET /api/definitions/%2Fshop`?** — Một cái là toàn cluster; cái còn lại theo vhost đã chọn, khác phạm vi/định dạng.
7. **File vhost-only có được import vào vhost tên khác không?** — Có, theo endpoint vhost-specific và điều kiện phù hợp.
8. **Import toàn cluster có tự xóa queue không có trong file không?** — Không, import thông thường là merge.
9. **Import có đổi classic queue hiện có thành quorum bằng cách sửa `x-queue-type` không?** — Không.
10. **HTTP import gặp lỗi ở cuối có luôn rollback toàn bộ object đã tạo trước đó không?** — Không; tài liệu cảnh báo có thể partial apply.
11. **Password hashes trong bản export có phải dữ liệu công khai không?** — Không, cần bảo mật.
12. **Nếu export chỉ một vhost thì users có thể xuất hiện không?** — Có thể có user records liên quan; cần rà soát, không giả định an toàn.
13. **`rabbitmq.conf`, TLS key và Erlang cookie có nằm trong definitions JSON không?** — Không mặc nhiên; phải provision node riêng.
14. **Vì sao import topology thành công vẫn cần publish/consume thử?** — Để xác nhận bindings, permissions, queue types, policies và plugin thực sự vận hành.
15. **Có thể dùng definitions thay node data backup cho toàn bộ message stores không?** — Không.
16. **Khi RabbitMQ 3.13 export có classic mirror policy, cần chú ý gì nếu import 4.x?** — Các key như `ha-mode` không còn hợp lệ; cần transform/migration.
17. **Tại sao nên có hai bản export gốc và đã scrub?** — Bản gốc cho backup bảo mật; bản scrub để chia sẻ/version topology mà giảm rủi ro lộ secret.
18. **Trong cluster mới, replica count/quorum safety có được bảo đảm chỉ bằng khai báo queue?** — Không; cần cluster/replica/majority phù hợp.
19. **Import vhost-only có khôi phục users không thuộc vhost đó?** — Không; phạm vi xuất nhập có thể loại bỏ users không liên quan.
20. **Quy trình rollback an toàn sau import lỗi là gì?** — Xác minh phần đã áp dụng, reconcile/migrate từng object, dùng runbook/backup; không mặc định import file cũ sẽ tự xóa mọi thay đổi mới.

## 17. Checklist vận hành

- [ ] Xác định rõ mục tiêu: seed topology, backup schema, migrate một vhost hay cần DR cả message.
- [ ] Ghi nhận phiên bản RabbitMQ, plugin và CLI của nguồn/đích.
- [ ] Chọn đúng phạm vi **cluster-wide** hoặc **vhost-specific** và format import tương ứng.
- [ ] Chạy export bằng tài khoản đủ quyền và bảo vệ credentials/HTTPS.
- [ ] Lưu bản gốc trong kho backup được mã hóa và hạn chế truy cập.
- [ ] Rà soát `users`, `password_hash`, `permissions`, runtime/global parameters.
- [ ] Có bản đã scrub/transform khi cần chia sẻ giữa môi trường.
- [ ] Review queue types, DLX, TTL, retention, policies/operator policies và bindings.
- [ ] Không dùng definitions để phục hồi message backlog.
- [ ] Test import trên broker trống cùng release/plugin của đích.
- [ ] Test lại trên broker có objects tồn tại để hiểu merge/conflict/partial import.
- [ ] Kiểm tra node config (TLS, plugins, Erlang cookie, alarms) qua quy trình khác.
- [ ] Đảm bảo publisher/consumer không chạy trước khi topology sẵn sàng.
- [ ] Sau import, kiểm tra thực tế metadata và thử publish/consume/ack/return.
- [ ] Có kế hoạch idempotency/outbox/message DR riêng nếu yêu cầu phục hồi event.
- [ ] Ghi log thay đổi, checksum file và người thực hiện; theo dõi sau deploy.
- [ ] Chỉ xóa các queue/stream cũ sau khi xác minh backlog và phê duyệt.

## 18. Kết luận

RabbitMQ **Definitions Export/Import** là công cụ quan trọng để version hóa và khôi phục **cấu trúc logic** của broker: virtual hosts, người dùng/quyền, queue, exchanges, bindings, policies và runtime parameters. Nó hữu ích trong CI/CD, môi trường test, seed cluster mới và backup schema.

Tuy nhiên, definitions **không chứa message payload, queue backlog, consumer in-flight state hay cấu hình node**. Import thông thường là **merge**, có thể có xung đột immutable/mutable và không bảo đảm rollback toàn bộ nếu lỗi. Bởi vậy, không dùng JSON definitions thay thế kế hoạch backup message, replication, outbox và kiểm thử phục hồi end-to-end.

Một quy trình đáng tin cậy cần kết hợp **export đúng phạm vi → bảo vệ dữ liệu nhạy cảm → chuẩn hóa phiên bản → import thử → xác minh topology và thử publish/consume → triển khai có giám sát**, đồng thời quản lý message data/DR như một bài toán độc lập.

## Tài liệu tham khảo

- [RabbitMQ — Schema Definition Export and Import](https://www.rabbitmq.com/docs/definitions): phạm vi definitions, export/import, transformations và boot-time import.
- [RabbitMQ — HTTP API Reference](https://www.rabbitmq.com/docs/http-api-reference): `GET/POST /api/definitions` và `/api/definitions/{vhost}`, merge/conflict/partial import.
- [RabbitMQ — rabbitmqadmin v2](https://www.rabbitmq.com/docs/management-cli): CLI export/import, vhost-specific và transformations.
- [RabbitMQ — Backup and Restore](https://www.rabbitmq.com/docs/backup): phân biệt schema và message stores, ràng buộc restore.
- [RabbitMQ — Configuration](https://www.rabbitmq.com/docs/configure): `rabbitmq.conf` và node configuration ngoài definitions.
- [RabbitMQ — Policies](https://www.rabbitmq.com/docs/policies): user/operator policy, precedence và key semantics.
- [RabbitMQ — Virtual Hosts](https://www.rabbitmq.com/docs/vhosts): namespace, default queue type và phạm vi quản trị.
- [RabbitMQ — Access Control](https://www.rabbitmq.com/docs/access-control): user permissions và credential security.
- [Spring AMQP — RabbitAdmin / Declarables](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html): khai báo topology tại ứng dụng và rủi ro khi redeclare.

