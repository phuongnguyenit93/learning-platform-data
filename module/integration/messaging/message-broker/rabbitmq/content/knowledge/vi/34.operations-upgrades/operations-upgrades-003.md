# Xuất definitions khác sao lưu dữ liệu thông điệp như thế nào trong RabbitMQ

## 1. Mục tiêu: phục hồi cấu hình khác phục hồi công việc đang chờ

Bài thuộc chương **Vận hành và nâng cấp** của module **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ**. Module hướng tới xây dựng hệ thống nhắn tin bất đồng bộ bằng RabbitMQ, hiểu exchange, queue, binding, routing, Java Client hoặc Spring AMQP; đồng thời thực hành publisher confirms, consumer acknowledgements, retry, dead-lettering, quorum queues, giới hạn tải, bảo mật và vận hành cụm.

Giả sử dịch vụ thanh toán dùng RabbitMQ Cluster A:

- Exchange `payment.events` có routing key `payment.authorized`.
- Quorum queue `payment.capture.work` có ba members trên ba node và đang giữ **120.000 messages chưa được tiêu thụ**.
- Consumer Spring Boot xác nhận delivery bằng ACK **sau khi database transaction thành công**.
- DLQ `payment.capture.dlq` có 1.500 messages cần phân tích.
- Một stream `payment.audit.stream` giữ lịch sử events theo retention trong bảy ngày.
- Đội vận hành xuất `definitions.json` rồi thử import trên RabbitMQ Cluster B mới.

Sau khi import:

- Exchange, queue, bindings, policies và các metadata hợp lệ có thể được tạo lại.
- `payment.capture.work` ở Cluster B **không tự có 120.000 messages**.
- `payment.capture.dlq` cũng **không tự có 1.500 messages**.
- `payment.audit.stream` có thể xuất hiện như một stream definition, nhưng **không tự có các log records cũ**.
- Database transactions đã commit và outbox records của ứng dụng **không nằm trong RabbitMQ definitions**.

Điểm cốt lõi:

> **Definitions export là bản sao cấu trúc/quy tắc của broker; message backup là bản sao dữ liệu đang nằm trong queue/stream. Một file definitions JSON không biến thành bản sao toàn bộ RabbitMQ data directory.**

### 1.1. Học xong bạn sẽ

1. Giải thích chính xác **definitions (schema/topology)** là gì và **messages/queue state** được lưu ở đâu.
2. Liệt kê những thành phần được export/import: vhosts, users, permissions, exchanges, queues, bindings, policies, runtime parameters.
3. Phân biệt definitions với **payloads, pending/unacked messages, stream log segments và offset tracking**.
4. Xuất definitions bằng `rabbitmqctl`, `rabbitmqadmin` hoặc HTTP API và kiểm soát nội dung nhạy cảm.
5. Import topology an toàn trên cluster rỗng; hiểu import/merge behavior và hạn chế của boot-time import.
6. Hiểu nơi RabbitMQ lưu message data theo loại **classic**, **quorum**, **stream**.
7. Đánh giá backup ổ đĩa chỉ khi node đã dừng, giới hạn khôi phục theo **cùng RabbitMQ node name**, storage/PVC và cluster identities.
8. Thiết kế kết hợp **definitions-as-code + backup data/DR + transactional outbox/replay + confirms/ACK/idempotency**.
9. Tính RPO/RTO theo business contract thay vì nhầm “có definitions” với “không mất message”.
10. Kiểm thử một recovery drill phân biệt rõ cấu hình phục hồi, message đang chờ, DLQ, stream data và side effects.

> **Phiên bản:** Căn cứ RabbitMQ 4.4 documentation (tại thời điểm biên soạn cuối năm 2026). Từ RabbitMQ **4.3**, **Khepri** là metadata store duy nhất; các bản trước có thể sử dụng Mnesia. Hướng dẫn disk-level restore không được suy từ một ví dụ dành cho release khác: phải đối chiếu **RabbitMQ/Erlang versions**, cluster node names, queue types, storage layout và plugin compatibility.

## 2. Hai loại dữ liệu trong RabbitMQ: định nghĩa và nội dung

### 2.1. Cách hình dung dễ nhớ

```mermaid
flowchart TB
    P["Java / Spring AMQP Publisher"] --> EX["Exchange: payment.events"]
    EX -->|"binding: payment.authorized"| Q["Quorum queue: payment.capture.work"]
    Q --> CON["Spring Consumer + DB"]
    Q -.-> DLQ["Dead-letter queue"]
    EX -.-> ST["Stream: payment.audit.stream"]

    subgraph META["Metadata / definitions (Khepri 4.3+)"]
      V["Vhosts + Users + Permissions"]
      T["Exchange / Queue / Stream Definitions"]
      BP["Bindings / Policies / Runtime Parameters"]
    end

    subgraph DISK["Message data trên node disks"]
      C["Classic message store"]
      QQ["Quorum queue Raft message data"]
      SL["Stream append-only log + retained data"]
    end

    T -.->|"Mô tả đối tượng"| EX
    T -.->|"Mô tả queue"| Q
    BP -.->|"Quy tắc routing và policy"| EX
    Q -.->|"Message records"| QQ
    ST -.->|"Log records"| SL
```

| Nhóm | Ví dụ | Chức năng | Có trong definitions JSON? |
| --- | --- | --- | --- |
| **Metadata – vhost** | `/payments` | Namespace logic | **Có** |
| **Metadata – user/permission** | `capture-worker`, regex `read` | AuthN/AuthZ | **Có** nếu export đủ, có giới hạn backend |
| **Metadata – exchange** | `payment.events`, `topic`, durable | Định tuyến | **Có** |
| **Metadata – queue** | `payment.capture.work`, `quorum` | Kiểu queue, durability, arguments | **Có** |
| **Metadata – binding** | Routing `payment.authorized` | Quy tắc kết nối exchange→queue | **Có** |
| **Metadata – policy** | `dead-letter-exchange`, TTL, delivery limit | Áp quy tắc vận hành | **Có** |
| **Metadata – runtime parameter** | Federation upstream, Shovel config | Liên kết broker/plugin | **Có**, có thể chứa secrets |
| **Message payload** | JSON giao dịch `eventId=E-19` | Nội dung công việc | **Không** |
| **Queue backlog** | 120.000 messages Ready | Pending deliveries | **Không** |
| **Unacked delivery state** | 80 deliveries in-flight | Trạng thái chưa xác nhận | **Không** |
| **DLQ messages** | 1.500 payloads lỗi | Các events cần xử lý | **Không** |
| **Stream log data** | 7 ngày audit events | Event records để replay | **Không** |
| **Offset/consumer progress** | Offset tracking của stream | Vị trí tiêu thụ | **Không** trong definitions JSON |
| **Business DB/outbox** | Order committed, pending outbox | Nguồn sự thật nghiệp vụ | **Không**; thuộc storage ứng dụng |
| **Node configuration** | `rabbitmq.conf`, TLS private key | Cấu hình hệ điều hành/ứng dụng | **Không mặc nhiên** trong definitions |

**Chú ý từ “có”:** Một definitions export có thể được giới hạn theo vhost hoặc chạy transformation để loại bỏ mục như users/permissions/runtime parameters. Vì thế “có” nghĩa là **có thể bao gồm trong full export**, không phải mọi JSON file đều có đủ dữ liệu đó.

### 2.2. Một ví dụ đơn giản

Cùng một RabbitMQ object có hai tầng:

```text
Tên queue:       payment.capture.work
Queue type:      quorum
Durable:         true
DLX policy:      payment.dlx
Binding:         payment.events --payment.authorized--> payment.capture.work
Messages Ready:  120000
Messages Unacked: 80
Consumer Count:  12

Definitions export giữ thông tin cấu trúc:
  name, vhost, durable, arguments/type, bindings, policies...

Definitions export KHÔNG giữ:
  120000 message bodies/properties, 80 in-flight payloads,
  exact delivery/recovery state, queue Raft log...
```

Một **queue declaration rỗng** khác với **queue data được phục hồi**. Điều này quyết định cách trả lời các yêu cầu như:

- “Tôi muốn dựng môi trường staging giống production nhưng không sao chép PII”: **export definitions đã scrub**.
- “Tôi muốn có lại các messages chưa ACK sau sự cố disk”: **definitions không đủ**.
- “Tôi muốn replay 30 phút events sau disaster”: cần **nguồn events bền vững, stream còn retention, outbox hoặc DR strategy**, không chỉ JSON.

## 3. Metadata store ở RabbitMQ 4.3+ không phải message store

### 3.1. Vai trò của Khepri

RabbitMQ 4.3 trở lên dùng **Khepri**, một metadata store dựa trên **Raft**, để quản lý:

- User records/permissions trong internal authentication backend;
- Virtual hosts;
- Exchanges, queues, streams và bindings;
- Policies và runtime parameters;
- Cluster metadata.

Metadata được replicate giữa cluster nodes, nhưng **payloads của queues/streams là phần lưu trữ khác**.

```mermaid
flowchart LR
    subgraph M["Khepri metadata Raft cluster"]
      MA["Node A metadata member"]
      MB["Node B metadata member"]
      MC["Node C metadata member"]
    end

    subgraph Q["Queue payment.capture.work Raft group"]
      QA["A: queue leader/message replica"]
      QB["B: queue follower/message replica"]
      QC["C: queue follower/message replica"]
    end

    MA --- MB
    MB --- MC
    QA --- QB
    QA --- QC
```

Sơ đồ biểu diễn **hai consensus groups logic khác nhau**. Việc có Khepri majority không tự chứng minh quorum queue nhất định có majority. Ví dụ một cluster năm nodes metadata còn ba members online nhưng một quorum queue có ba members ở ba nodes khác đã mất hai members: metadata có thể vẫn phục vụ, queue đó lại unavailable.

### 3.2. Cluster membership và queue messages

Định nghĩa queue nói rằng queue có tên X, loại quorum và arguments nhất định. Nó **không mang toàn bộ log records và replica membership trạng thái thực tế như một gói data có thể import sang bất kỳ cluster nào**.

Hệ quả:

- Import definitions vào một cluster mới **không kết nạp members đã cũ** vào một quorum group chứa dữ liệu cũ.
- Queue mới sẽ có topology theo import + policy/config của target cluster, nhưng **chưa có các messages đã tồn tại bên nguồn**.
- Cấu trúc tên queue/stream giống nhau **không đồng nghĩa** hai objects là cùng thực thể dữ liệu.
- Thêm node vào cluster **không tự clone** mọi message đang nằm ở nodes khác; member management có luật riêng.

### 3.3. Không nhầm Raft replication với backup

Quorum queue có nhiều replicas để tiếp tục hoạt động khi một phần nodes chết. Nhưng nếu:

- Một consumer ack sai rồi ứng dụng xóa DB record;
- User admin `purge` queue;
- Policy TTL/max-length làm message expire/drop;
- Poison message bị DLX hoặc bị drop theo configuration;
- Lỗi ứng dụng publish sai payload;
- Cả cluster/data disks bị mất hoặc cùng region/AZ gặp sự cố;

thì replicas có thể **cùng phản ánh trạng thái đã bị xóa/sai**. Replication giúp HA/data safety trong các failure modes được hỗ trợ, **không thay một bản backup độc lập theo thời điểm**.

## 4. Full definitions export bao gồm những gì?

### 4.1. Phạm vi các đối tượng

| Phần JSON thường gặp | Ví dụ | Lưu ý restore |
| --- | --- | --- |
| `rabbit_version` / metadata phụ | Release export | Giúp kiểm tra tương thích nhưng không phải payload |
| `users` | Internal users, tags, password hashes | Sensitive; external LDAP/OAuth users có thể không là internal user records |
| `vhosts` | `/payments`, `/sales` | Tạo namespace |
| `permissions` | Configure/write/read regex | Cần đúng users/vhosts |
| `topic_permissions` | Routing permission rules | Cần review quyền cross-tenant |
| `parameters` | Federation upstream, Shovel runtime config | Có thể chứa full URI/credentials |
| `global_parameters` | Cluster tags, global settings | Không phải bản sao mọi `rabbitmq.conf` |
| `policies` | DLX, TTL, queue settings | Có thể khác behavior theo release |
| `operator_policies` | Guardrails do operator đặt | Có trong export tương ứng nếu backend hỗ trợ |
| `queues` | Name, durable, auto_delete, arguments | **Không có message bodies** |
| `exchanges` | Name, type, durable, arguments | Chưa có messages |
| `bindings` | Source, destination, routing_key, arguments | Có thể tạo route tới queue vừa import rỗng |

**Plugins:** một số objects được khai báo bởi plugins hoặc chỉ hợp lệ khi plugin có mặt. Ví dụ dynamic Shovel/Federation parameters có thể hiện diện trong definitions, nhưng plugin, TLS key files, CA certificates và remote credentials hợp lệ vẫn phải được provision trên đích.

### 4.2. Mẫu JSON giản lược để đọc hiểu

Đoạn dưới là **minh họa cấu trúc**, **không phải file import production hoàn chỉnh** và cố ý không chứa users/password hashes thật:

```json
{
  "rabbit_version": "4.4.x",
  "users": [],
  "vhosts": [
    {"name": "/payments"}
  ],
  "permissions": [],
  "topic_permissions": [],
  "parameters": [],
  "global_parameters": [],
  "policies": [
    {
      "vhost": "/payments",
      "name": "capture-dlx",
      "pattern": "^payment\\.capture\\.work$",
      "apply-to": "queues",
      "definition": {
        "dead-letter-exchange": "payment.dlx"
      },
      "priority": 0
    }
  ],
  "queues": [
    {
      "name": "payment.capture.work",
      "vhost": "/payments",
      "durable": true,
      "auto_delete": false,
      "arguments": {
        "x-queue-type": "quorum"
      }
    }
  ],
  "exchanges": [
    {
      "name": "payment.events",
      "vhost": "/payments",
      "type": "topic",
      "durable": true,
      "auto_delete": false,
      "internal": false,
      "arguments": {}
    }
  ],
  "bindings": [
    {
      "source": "payment.events",
      "vhost": "/payments",
      "destination": "payment.capture.work",
      "destination_type": "queue",
      "routing_key": "payment.authorized",
      "arguments": {}
    }
  ]
}
```

Trong thực tế, mỗi trường có thể khác theo exporter/version và objects; dùng **file export thật từ cùng version** làm nguồn schema. Mẫu này chỉ minh họa cái gì tồn tại trong topology và cái gì **không có**.

### 4.3. Những thứ thường không có trong definitions

- Message bodies/payload bytes, AMQP basic properties của các messages đang nằm trong queue;
- Ready, Unacked, redelivery/in-flight delivery state và consumer channel runtime state;
- Sequence/transaction state của publisher confirms ở producer;
- Stream records, segment files, retention data và consumer offsets được lưu theo stream storage;
- Exact Raft log/state của từng quorum queue, lịch sử elections và replica catch-up progress;
- RabbitMQ node runtime flags/`rabbitmq.conf`/`advanced.config`/enabled plugin files;
- Erlang cookie, private TLS keys, keystore passwords, K8s Secrets, PVC/PV contents;
- App business DB, Kafka/HTTP dependencies, outbox, idempotency inbox và DLQ triage decisions;
- Monitoring histories, logs và traces từ Prometheus/Tempo/ELK.

**Có tên queue không nghĩa là đã backup message trong queue.**

## 5. Xuất definitions: ba cách chính thức

### 5.1. `rabbitmqctl export_definitions` – không cần Management plugin

Trên một RabbitMQ node đang chạy, có quyền CLI phù hợp:

```bash
# Chỉ đọc broker metadata và ghi file JSON ở nơi có quyền thích hợp.
rabbitmqctl export_definitions \
  /var/backups/rabbitmq/definitions-2026-11-28.json

# Kiểm tra file là JSON hợp lệ (nếu có jq):
jq empty /var/backups/rabbitmq/definitions-2026-11-28.json

# In tên keys; KHÔNG in toàn nội dung chứa user hashes/URIs:
jq -r 'keys[]' /var/backups/rabbitmq/definitions-2026-11-28.json
```

Ưu điểm: **không cần enable Management plugin hoặc HTTP API**, phù hợp môi trường chặn traffic quản trị HTTP.

Giới hạn:

- Node/broker phải đủ healthy để export metadata; đây không phải cold disk snapshot.
- File có thể chứa thông tin nhạy cảm, không đưa trực tiếp vào Git/chat.
- Nếu export **theo một vhost** sẽ không có mọi users/objects/vhosts như full cluster export.
- Export không đứng yên traffic publishing: **messages không được đưa vào file**.

### 5.2. `rabbitmqadmin` v2 – sử dụng Management HTTP API

```bash
# Command trên là ví dụ; rabbitmqadmin phải được cấu hình
# HTTPS, endpoint, user và credentials qua quy trình an toàn.
rabbitmqadmin definitions export \
  --file /var/backups/rabbitmq/definitions-2026-11-28.json

# Để tạo bản topology có thể chia sẻ sau khi review:
rabbitmqadmin definitions export \
  --file /var/backups/rabbitmq/topology-scrubbed.json \
  --transformations exclude_users,exclude_permissions,exclude_runtime_parameters
```

Các transformation names bên trên là chức năng của **rabbitmqadmin v2** theo tài liệu. Lệnh không tự làm toàn bộ file trở nên “public-safe”: patterns, vhost names, hostnames trong policies, topology names và other plugin params cũng có thể tiết lộ cấu trúc hạ tầng.

### 5.3. Management API `GET /api/definitions`

```text
GET /api/definitions
Content-Type / Accept: application/json

Đây là export cluster-wide definitions.
Cần Management plugin và auth.
HTTPS và quyền truy cập API phải được kiểm soát.
Không gồm messages trong queue/stream.
```

Nếu cần export đúng một vhost, RabbitMQ hỗ trợ endpoint phù hợp theo vhost, nhưng **cluster-wide và per-vhost definitions có format khác nhau**; khi import cũng phải dùng đúng endpoint.

Không đặt Basic Auth credentials trong sample terminal command được log. Trong pipeline, dùng credential provider/service account, TLS verify, masked logs, tránh lộ token trong argv/history.

### 5.4. Điểm lưu ý về thời điểm export

Definitions có thể thay đổi trong lúc export:

- Ops tạo policy mới hoặc thay đổi permissions;
- App tạo xóa auto-delete/exclusive queues;
- Dynamic Shovel hoặc Federation parameter bị đổi;
- Một hệ thống IaC và một Job import definitions chạy đồng thời.

Dù metadata được replicate/transactional, để dùng backup như **source of truth**, cần freeze hoặc quản lý change window, version control, compare/hash và ghi lại timestamp cùng RabbitMQ release.

Definitions backup **không có RPO theo message payload**. Một file mới export cách đây 5 giây vẫn không giúp lấy lại messages chưa tiêu thụ cách đó 5 giây.

## 6. Bảo mật definitions JSON: có thể chứa thông tin nhạy cảm

### 6.1. Hai nhóm secret dễ bị bỏ sót

1. `users` trong definitions chứa **password hashes** và thông tin hashing algorithm của internal authentication backend. Hashes không phải password plaintext nhưng **vẫn là tài sản nhạy cảm** có rủi ro offline attacks.
2. `parameters` có thể lưu **runtime parameters** của **Dynamic Shovel/Federation upstream URIs**, trong đó chứa username/password hoặc remote endpoints.

```text
definitions.json:
  users[] -> name, tags, password_hash, hashing_algorithm
  parameters[]:
    component = federation-upstream
    value.uri = amqps://bridge:REDACTED@broker.remote/...
  parameters[]:
    component = shovel
    value.src-uri = amqps://...
    value.dest-uri = amqps://...
```

`REDACTED` là placeholder, không phải credential thật. Dùng `amqps` bảo vệ **network hop**, không làm mã hóa mọi giá trị có trong export JSON.

### 6.2. Khi nào giữ bản đầy đủ, khi nào scrub?

| Mục đích | Bản definitions | Tại sao |
| --- | --- | --- |
| Disaster recovery cùng security domain | Full encrypted export, RBAC + audit | Cần khôi phục đúng users/permissions/policies/parameters |
| Staging/CI test topology | Loại user hashes, credentials, runtime parameters | Không đưa secrets production vào test |
| Share công khai ví dụ học tập | Tự tạo file tối giản, dùng fake resource names | Tránh leak hostnames/policies/infrastructure |
| Migration cluster sang môi trường mới | Review/transform có chủ đích | Old credentials, vhosts và policies có thể không phù hợp |
| GitOps quản lý topology | Declassified definitions-as-code, secrets ngoài repo | Tách schema và secrets |

### 6.3. Các transformations hữu ích trong rabbitmqadmin v2

| Transformation | Công dụng |
| --- | --- |
| `exclude_users` | Bỏ users |
| `exclude_permissions` | Bỏ permissions (thường kết hợp exclude_users) |
| `exclude_runtime_parameters` | Bỏ dynamic Shovel/Federation và các runtime params |
| `obfuscate_usernames` | Thay usernames/password hash-like fields bằng giá trị giả theo tool |
| `exclude_policies` | Loại policies khi cần import topology độc lập |
| `strip_cmq_keys_from_policies` | Bỏ keys classic mirroring cũ |
| `drop_empty_policies` | Bỏ policies rỗng sau transformation |

Ví dụ cleanup dữ liệu từ 3.x trước khi review nâng cấp 4.x:

```bash
rabbitmqadmin definitions export \
  --file /secure/reviews/defs-for-upgrade.json \
  --transformations strip_cmq_keys_from_policies,drop_empty_policies,exclude_runtime_parameters
```

**Không dùng transformation này trực tiếp như một bước sửa topology production.** Trước import, review legacy queue types, deprecated parameters, plugin availability, operator policies và authentication setup.

### 6.4. Quy định lưu trữ

- Cần mã hóa at rest, giới hạn nhóm có quyền đọc definitions backup.
- Không đăng JSON thật vào ticket/CI artifacts không kiểm soát.
- Backup phải có retention, immutability/versioning, audit và phương án revoke/rotate nếu leak.
- Bản đầy đủ phục hồi user/password hash không thay bản sao **keystore/private key** hoặc external Identity Provider setup.
- Khi import lên test, **không** sử dụng remote URI/credentials của production từ Federation/Shovel; phải disable/remap.
- Phải kiểm thử quy trình secret redaction trên **toàn file** chứ không chỉ trường `users`.

## 7. Import definitions: dựng lại topology, không phục hồi messages

### 7.1. Import bằng CLI hoặc Management API

Với file definitions đã review, trên broker/cluster test:

```bash
# Không cần rabbitmq_management plugin:
rabbitmqctl import_definitions /secure/backup/definitions.json

# Dùng rabbitmqadmin v2 + Management HTTP API:
rabbitmqadmin definitions import /secure/backup/definitions.json
```

Nếu `payment.capture.work` là một quorum queue chứa 120.000 messages ở cluster nguồn nhưng target cluster rỗng, sau import:

- Exchange, queues, bindings và policies có thể được tạo lại;
- Queue `payment.capture.work` được tạo ở target nhưng **Ready=0, Unacked=0** trước khi producer gửi message;
- DLQ có tên cũ nhưng không mang payload lỗi cũ;
- Stream có definition tương ứng nhưng không mang historical records cũ;
- Runtime values/permissions phải được kiểm tra trước khi mở traffic.

**Đây là bước phục hồi cấu trúc, không phải message restore.**

### 7.2. Import có semantics merge, không phải full sync xóa tất cả

RabbitMQ HTTP API `POST /api/definitions` hoạt động theo cơ chế **merge**: các object đã có trên server nhưng không nằm trong file upload vẫn tồn tại. Khi định nghĩa mutable xung đột, một số phần có thể được ghi đè; với immutable objects (như queue type hoặc exchange type), định nghĩa hiện có thường được bảo toàn. Nếu import lỗi, có thể còn một tập object đã được áp dụng.

| Tình huống | Không được giả định | Cần kiểm chứng |
| --- | --- | --- |
| File không có queue X | X bị xóa | X có thể vẫn còn trên target |
| File khai báo quorum nhưng queue X đang classic | Queue tự đổi thành quorum | Queue type không đổi; cần migration riêng |
| Policy TTL/priority thay đổi | Không tác động tới dữ liệu | Review precedence và retention |
| File chứa bindings nhưng queue nguồn có pending messages | Messages được copy sang queue đích | Binding chỉ route các messages được publish theo đường đi tương ứng |
| Một object import lỗi giữa quá trình | Tất cả thao tác rollback | Kiểm tra import có partial apply |
| Per-vhost JSON dùng endpoint cluster-wide | API tự đoán format | Dùng endpoint import đúng scope |
| Federation/Shovel param được import | Link remote tự an toàn | Provision plugin, TLS, secrets, network, authz |

Bởi vậy phải so sánh **diff trước/sau import** theo vhost, queue type, exchange type, bindings, policies, users và resource permissions. Không kết luận success chỉ từ HTTP 2xx.

### 7.3. Import tại boot bằng `rabbitmq.conf`

RabbitMQ hỗ trợ import definitions ngay khi node khởi động:

```ini
# Đường dẫn thật phải do IaC/ConfigMap/PV provisioning cung cấp:
definitions.import_backend = local_filesystem
definitions.local.path = /etc/rabbitmq/definitions.json

# Tránh import lặp khi file không đổi:
definitions.skip_if_unchanged = true
```

- Thích hợp để tạo schema mặc định, blue-green deployment hoặc test cluster;
- Import sau plugin activation, nên custom exchange type/plugin objects cần plugin có sẵn;
- Không yêu cầu Management plugin;
- Với cluster lớn, nhiều nodes cùng import file có thể tốn thời gian; cân nhắc import một lần sau khi cluster boot;
- **Không chứa message bodies**, dù file boot import đến từ production.

**Chú ý bảo mật:** nếu import file đã scrub users/permissions, một cluster mới có thể chưa có service users để apps kết nối. Không bật `guest` truy cập từ mọi host chỉ để test production.

### 7.4. Xác nhận topology và số message sau import

```bash
# Chỉ đọc trên cluster test:
rabbitmqctl list_vhosts
rabbitmqctl list_queues -p /payments \
  name type durable messages_ready messages_unacknowledged consumers
rabbitmqctl list_exchanges -p /payments name type durable
rabbitmqctl list_bindings -p /payments \
  source_name destination_name destination_kind routing_key
rabbitmqctl list_policies -p /payments
```

Hãy ghi giá trị **trước import ở source**, **sau import ở target**, rồi chứng minh rằng số lượng messages không được sao chép, dù số queue/exchange/binding có thể giống nhau.

## 8. Nơi message data nằm trên các node RabbitMQ

### 8.1. Các khu vực lưu trữ

Theo RabbitMQ backup guide, node data directory có những vùng:

| Thư mục theo queue type | Chứa | Điều cần nhớ |
| --- | --- | --- |
| `msg_stores` | Nội dung message data cho classic queues | Classic queue 4.x không có replicated payload copy ở peers |
| `quorum` | Raft log/message data của quorum queue members | Replication group riêng theo queue |
| `stream` | Append-only stream log records | Retention và stream offsets gắn với log data |
| Metadata store / Khepri | Users/vhosts/definitions/policies | Khác message stores; có thể export thành JSON |
| Config files ngoài data dir | `rabbitmq.conf`, TLS keys, enabled plugins | Không tự nằm trong JSON export |

Có thể đọc đường dẫn data directory từ:

```bash
rabbitmq-diagnostics status
# Trong output tìm "Node data directory".
```

Ví dụ đường dẫn trên nhiều hệ thống Linux package là `/var/lib/rabbitmq/mnesia`; deployment có thể cấu hình nơi lưu khác. Trong Kubernetes, phải kiểm tra PVC/PV mount, node name và volume permissions **thực tế**, không hardcode từ ví dụ của distro khác.

### 8.2. Copy một node không bằng backup toàn cluster

```text
Cluster A: Nodes A/B/C

Classic queue classic.mail:
  Data chỉ nằm ở Node B.

Quorum queue quorum.payment:
  Raft members và replicated messages nằm trên A/B/C.

Stream audit.events:
  Các stream members/logs nằm theo stream topology.

Sao chép Node A data directory:
  Không mang theo classic.mail messages trên B.
  Không tự đồng bộ một trạng thái point-in-time của toàn cluster.
  Không bảo đảm có thể chuyển A data sang một node tên khác.
```

Metadata được replicated giữa cluster nodes, nhưng **message payload placement phụ thuộc queue type**. Không nhầm metadata consistency với khả năng restore đồng thời tất cả queue/stream members của cluster.

### 8.3. Vì sao PVC/cloud snapshot không tự an toàn?

Một snapshot disk/PVC có thể hoàn tất kỹ thuật nhưng không nhất thiết là **application-consistent snapshot**:

- RabbitMQ vẫn đang append/quorum commit messages trong lúc chụp;
- A, B, C snapshots có thể có timestamps khác nhau;
- Queue Raft logs, Khepri metadata và stream segments có thể không khớp cùng checkpoint;
- Có thể có messages đã publisher-confirm nhưng chưa xuất hiện trong snapshot cần thiết;
- Khi restore sang pod khác tên, queue Raft/nodename identities không tương thích;
- Một kết quả filesystem `snapshot succeeded` không chứng minh message replay hay DB reconciliation đạt yêu cầu.

Vì vậy **không coi VolumeSnapshot/rsync của một broker đang chạy là bản backup message có thể phục hồi theo tài liệu RabbitMQ**. Cần quy trình được thẩm định theo RabbitMQ release và storage backend.

## 9. Cold backup dữ liệu message: điều kiện và giới hạn

### 9.1. Nguyên tắc chính thức

RabbitMQ hướng dẫn:

1. **Để sao lưu messages của một node, dừng node trước.**
2. Với cluster có replicated queues, **nên dừng toàn cluster có kiểm soát** để có bản backup phối hợp và giảm nguy cơ inconsistent state.
3. Backup lần lượt từng node trong khi các nodes khác vẫn publish/ack có thể gây **duplicates hoặc state lệch** khi restore.
4. Raw disk restore chỉ hỗ trợ vào node có **đúng nodename** lúc backup; quorum/stream data không hỗ trợ node renaming.
5. Message data muốn load thì definitions của vhost/queue tương ứng phải hiện diện; data của queue/vhost không biết có thể bị bỏ qua/xóa.
6. Thao tác sao chép file chỉ có ý nghĩa khi đã có kế hoạch backup **ứng dụng-consistent**, không phải tùy ý copy dữ liệu live.

### 9.2. Sao lưu từng node tại thời điểm khác nhau nguy hiểm thế nào?

```mermaid
sequenceDiagram
    participant P as Publisher
    participant Q as Quorum queue A/B/C
    participant C as Consumer DB
    participant BK as Backups
    P->>Q: Publish E-47
    Q-->>P: Publisher confirm
    BK->>Q: Snapshot node A tại T1
    Q->>C: Deliver E-47
    C-->>Q: ACK sau DB commit
    BK->>Q: Snapshot node B tại T2
    BK->>Q: Snapshot node C tại T3
    Note over BK,Q: Các replicas có thể không cùng checkpoint
```

Sau restore, message E-47 có thể cần replay, bị trùng với DB commit hoặc trạng thái queue có thể không tương ứng với một mốc thời gian thống nhất. **Không suy exactly-once restoration từ một tập snapshot chụp lệch giờ.**

### 9.3. Runbook cold backup có các gates

**Trước backup**

1. Đặt RPO/RTO và phân loại queues/streams theo SLA;
2. Kiểm kê các RabbitMQ/Erlang releases, plugins, nodenames, PVC/data paths, queue membership;
3. Chọn change window, thông báo publisher/consumer owners;
4. Đảm bảo producer có confirms/outbox, consumer ACK sau commit và idempotency;
5. Freeze thay đổi topology/permissions/policies và export definitions;
6. Hạn chế/điều phối incoming messages, bảo vệ nguồn events có thể replay;
7. Chuẩn bị encrypted backup destination, đủ storage, checksums và access controls;
8. Kiểm tra quorum/cluster health và kế hoạch dừng/khởi động nodes.

**Trong backup**

9. Dừng luồng publish/consume theo business contract;
10. Dừng RabbitMQ nodes có phối hợp; xác minh processes đã ngừng ghi data directories;
11. Sao chép **đúng toàn bộ dữ liệu cần thiết của từng node**, giữ ownership/permissions và mapping nodename;
12. Lưu file manifest mô tả release, node names, paths, timestamps, backup contents;
13. Ghi checksums và bảo vệ backup at rest; không lộ TLS private keys hoặc credential exports;
14. Không trộn data directories giữa các nodes, không rename members.

**Sau backup**

15. Khởi động lại theo hướng dẫn cluster/Khepri của release;
16. Đợi cluster majority, queue/stream members healthy và followers catch up;
17. Cho publishers/consumers resume dần, xác minh confirm/ack/retry;
18. Đối soát Ready/Unacked/DLQ/stream retention, business DB/outbox/eventIds;
19. Lập lịch restore drill riêng, không dùng backup success log làm bằng chứng đủ.

### 9.4. Những cách không được coi là message backup đúng chuẩn

```bash
# CẢNH BÁO: không chạy khi RabbitMQ còn ghi dữ liệu.
# tar -C /var/lib/rabbitmq -cpf rabbitmq-live.tar mnesia
# rsync -a /var/lib/rabbitmq/mnesia/ /backup/live/
```

Ngay cả khi process trên trả exit code 0, đó chỉ là **file copy thành công**, không chứng minh data set gồm Khepri, queue Raft logs và stream segments có tính nhất quán.

### 9.5. Mẫu cấu trúc backup set minh họa

```text
rabbitmq-cold-backup-2026-11-28/
  manifest.json                # version, node names, timestamps
  definitions-full.json        # nhạy cảm, mã hóa/bảo vệ truy cập
  config-inventory.txt         # không chứa private secrets
  rabbit-node-a/              # data dir của rabbit@node-a
  rabbit-node-b/              # data dir của rabbit@node-b
  rabbit-node-c/              # data dir của rabbit@node-c
  checksums.sha256
  restore-runbook.md
```

Đây là **sơ đồ minh họa**, không phải RabbitMQ prescribed folder schema. Nếu chỉ lưu JSON thì cần ghi rõ **definitions-only** trong backup inventory.

## 10. Khôi phục message data: đúng identity và metadata

### 10.1. Chỉ hỗ trợ raw disk restore cùng nodename

```text
Source node names:
  rabbit@node-a -> backed-up data A
  rabbit@node-b -> backed-up data B
  rabbit@node-c -> backed-up data C

Restore target names phải giữ nguyên:
  rabbit@node-a <- data A
  rabbit@node-b <- data B
  rabbit@node-c <- data C

KHÔNG tự đổi thành:
  rabbit@new-pod-a <- data A
  rabbit@new-pod-b <- data B
  rabbit@new-pod-c <- data C
```

RabbitMQ docs yêu cầu **exact node name** đối với disk restore hiện đại; đặc biệt quorum queues/streams không cho rename trong cách này. Cluster DNS/hostname/PVC mapping phải được chuẩn bị để node thực sự nhìn thấy identity và data directory tương ứng.

**Definitions JSON là ngoại lệ theo nghĩa khác:** nó chỉ khôi phục schema nên có thể import vào một cluster mới có node names khác; không vì vậy mà message Raft logs cũng portable.

### 10.2. Full node backup khác message-folders-only

- **Full node data-directory backup:** đã chứa metadata + messages của node đó. Khi restore đúng data dir/nodename, RabbitMQ có thể boot với metadata/messages tương ứng; thường không cần import definitions riêng trước.
- **Chỉ message directories:** definitions của vhost/queue phải tồn tại trước khi RabbitMQ load các data files ấy.
- **Chỉ definitions JSON:** không có dữ liệu message/stream để restore.

**Không diễn giải** lời khuyên “import definitions trước khi restore message folders” thành lệnh phổ quát để tạo một cluster mới rồi chép các thư mục `quorum` và `stream` từ cluster cũ vào bất kỳ vị trí nào. Raft membership, cluster identity, release và restore order vẫn phải đúng.

### 10.3. Decision tree chọn đường restore

```mermaid
flowchart TD
    S["Có incident cần phục hồi"] --> Q{"Backup set gồm những gì?"}
    Q -- "Chỉ definitions JSON" --> A["Tạo cluster mới với đúng plugins/config"]
    A --> B["Import definitions -> kiểm tra topology/permissions"]
    B --> C["Queues/streams rỗng, replay từ source events/outbox"]
    Q -- "Cold full node data dirs" --> D["Dựng đúng release/nodename/PVC mapping"]
    D --> E["Restore từng node data dir cùng identity"]
    E --> F["Boot cluster, Khepri/queue majority và data verification"]
    Q -- "Chỉ message folders" --> G["Escalate: metadata+Raft-aware restore procedure"]
    G --> F
    F --> H["Reconcile events với app DB/outbox/inbox"]
    C --> H
```

### 10.4. Tại sao restore thành công vẫn cần idempotency?

Một snapshot tại T0 có thể chứa event E-99; consumer xử lý và ACK E-99 tại T1, business DB đã commit. Nếu DR đưa RabbitMQ message data về T0 nhưng database giữ trạng thái T1:

- E-99 có thể được consumer nhìn thấy lại;
- RabbitMQ không biết business DB đã commit E-99 tại T1;
- Consumer phải kiểm tra idempotency key và tránh double charge;
- Nếu E-100 được publish **sau T0** nhưng source không còn, cold backup không tự phục hồi được E-100.

**Đối soát theo eventId/business transaction** mới cho biết kết quả DR đúng, không phải queue count = 0 hay Pod Ready.

### 10.5. Disk restore qua các release phải theo upgrade path

- Metadata Khepri 4.3+ khác Mnesia thời 3.x/4.2.
- Internal queue/stream storage formats, Raft logs và enabled feature flags có tương thích theo upgrade path cụ thể.
- Không copy raw disks của một RabbitMQ 4.2 cluster vào một 4.4 cluster trắng rồi bỏ qua documented upgrade/migration.
- Không chạy `reset`/`force_reset`, xóa PVC hoặc thay đổi nodename trong quá trình “thử” restore.
- Diễn tập trên **cô lập**, bảo tồn backup gốc immutable để có thể thử lại.

## 11. Replication, high availability và backup không thay thế nhau

### 11.1. Bảng lựa chọn theo failure model

| Cơ chế | Bảo vệ chính | Không bảo vệ |
| --- | --- | --- |
| Durable queue + persistent message | Tồn tại qua restart/crash theo queue semantics | Xóa nhầm, toàn bộ storage failure |
| Publisher confirms | Broker nhận trách nhiệm message | Consumer DB commit hay independent backup |
| Consumer ACK sau DB commit | Giảm mất messages do ack sớm | Redelivery khi ACK bị mất |
| Quorum queue/stream replicas | Chịu mất một số members khi còn majority | Purge/delete, logical corruption, disaster cả cluster |
| Definitions export | Khôi phục topology/users/policies | Message bodies/stream logs |
| Cold full data backup | Phục hồi điểm dữ liệu đã được chụp nhất quán | Zero RPO tự nhiên, portability sang nodename khác |
| Transactional outbox | Giữ business event được ghi cùng DB transaction | Tự động giữ mọi event sau khi retention hết |
| Stream retention/replay | Đọc lại events còn trong log retention | Dữ liệu đã bị retention xóa hoặc cả log mất |
| Shovel/Federation | Di chuyển/phân phối data giữa brokers | Immutable point-in-time backup và exactly-once |
| Warm standby DR | Rút ngắn RTO/RPO nếu thiết kế phù hợp | Cần kiểm chứng lag, split-brain, access control |
| Business event journal độc lập | Replay lịch sử theo event IDs | Không tự tái tạo broker topology hoặc runtime config |

**Replication đồng bộ trạng thái hiện tại; backup giữ một checkpoint riêng để có thể quay lại quá khứ.**

### 11.2. Quorum queues không phải “backup ba bản độc lập”

Quorum queue ba members có thể chịu một member failure khi còn 2/3 majority. Nhưng nếu:

- Application ACK trước DB commit rồi crash;
- User có quyền `purge` hoặc xóa queue;
- Policy TTL/maximum length xóa/dlq messages;
- Một producer gửi payload sai nhưng vẫn được confirm;
- Một ransomware/admin action làm thay đổi logical content;
- Cả availability zone/region và các members bị mất đồng thời;

thì việc có ba replicas không tự tạo một **restore point độc lập**. Logical operations và policies ảnh hưởng tới data được replicated, và cluster failure domain có thể chung.

### 11.3. Shovel/Federation không phải full message backup

Dynamic Shovel thường consume source queue rồi republish tại destination. Với `ack-mode=on-confirm`, nó ack nguồn sau khi destination broker confirm.

```text
Cluster A: source.queue -> Shovel -> Cluster B: dest.queue

Khi destination confirm:
  Source có thể ACK và message được xóa khỏi source queue.
  Destination hiện giữ message để consumer dùng.
  Không có snapshot bất biến độc lập của source tại một mốc T0.
```

Federation áp dụng nhiều semantics theo queue/exchange federation và không đồng nghĩa replay mọi message quá khứ. Sử dụng bridge cho DR đòi hỏi:

1. Hai clusters/vhosts/users/TLS credentials riêng;
2. Destination confirmations, routing/mandatory-return checks;
3. Monitoring link lag, backlog, dead-lettering và consistency;
4. EventId ổn định và consumer idempotency;
5. Cutover/failback tránh xử lý một event ở hai clusters;
6. RPO/RTO được đo khi mạng phân vùng đúng thời điểm publish/ack.

Đừng ghi trong thiết kế “Shovel = sao lưu messages” nếu không có nguồn immutable/retained events và runbook DR rõ ràng.

### 11.4. Streams có replay nhưng retention là giới hạn

RabbitMQ Stream là append-only persistent log có thể đọc lại trong cửa sổ retention.

```text
Stream audit.events
  - max-age = 7D (ví dụ)
  - Consumer A đã đọc E-1 và offset tiến lên
  - Consumer B có thể replay E-1 nếu segment chứa E-1 còn retention
  - Sau khi retention dọn segment: không còn E-1 để replay

Definitions export vẫn có tên audit.events và retention arguments,
nhưng KHÔNG có E-1 log data hay offset-tracking state.
```

Broker-side stream offset tracking có thể lưu trong **chính stream** dưới dạng dữ liệu ngoài message records. Export/import definitions **không thay thế** khôi phục stream data lẫn offsets.

### 11.5. Blue-green deployment không phải disk-level restore

Nếu mục tiêu là chuyển RabbitMQ từ old cluster sang new cluster:

- Import definitions giúp dựng đúng exchanges/queues/bindings/policies;
- Cần kế hoạch chuyển messages đang còn nằm trong old queues hoặc tạm giữ producers/consumers;
- Có thể dùng outbox/replay hoặc bridge (Shovel/Federation) theo semantics thích hợp;
- Cần tránh cùng lúc hai cụm xử lý cùng event gây double side effect;
- Queue type/version/topology compatibility phải được kiểm tra;
- Khi đã cutover, vẫn cần old cluster data retention/rollback window có kiểm soát.

```mermaid
flowchart LR
  P["Producer + transaction outbox"] --> OLD["Old Cluster A"]
  P -.->|"Cutover có kiểm soát"| NEW["New Cluster B"]
  OLD -->|"Move/drain/replay theo contract"| NEW
  NEW --> C["Idempotent consumer + inbox"]
  DEF["Scrubbed/IaC definitions"] -.-> NEW
  RET["Backup/retained event log"] -.->|"Replay missing event IDs"| NEW
```

Không suy rằng import JSON đã chuyển cả in-flight deliveries. Publisher confirms có thể bị mất khi endpoint chuyển, kết quả là **UNKNOWN**; retry có thể tạo duplicate, consumer phải idempotent.

## 12. Transactional outbox/inbox là nguồn khôi phục hợp đồng nghiệp vụ

### 12.1. Tại sao outbox cần được thiết kế từ đầu?

Một ứng dụng lưu trạng thái đơn hàng trong database nhưng publish RabbitMQ bằng call riêng. Nếu DB commit xong mà producer chết trước publish, message có thể chưa từng vào RabbitMQ. Nếu publish đã được confirm nhưng outbox row lại đánh dấu không đúng vì crash, sẽ có duplicate khi retry.

Mô hình:

```mermaid
sequenceDiagram
    participant API as Payment API
    participant DB as Payment DB + Outbox
    participant PUB as Outbox Publisher
    participant MQ as RabbitMQ
    participant CON as Consumer + Inbox
    API->>DB: Transaction: payment + event E-102
    DB-->>API: Commit
    PUB->>MQ: Publish E-102 durable message
    MQ-->>PUB: Publisher confirm (hoặc UNKNOWN)
    PUB->>DB: Mark confirmed / record attempt
    MQ->>CON: Deliver E-102
    CON->>CON: Dedupe by eventId trong DB transaction
    CON-->>MQ: ACK after business commit
```

Lưu ý:

- Trạng thái `CONFIRMED` trong outbox không có nghĩa downstream business đã commit.
- Nếu outbox row được xóa ngay sau confirm và RabbitMQ message data mất trước consumer commit, **không có gì để replay** nếu không giữ business journal khác.
- RPO cần xác định giữ outbox/events lâu đến khi nào, có nguồn gốc event nào khác.
- Nếu mất broker, publisher có thể gửi lại từ outbox/journal vào queues vừa tạo lại từ definitions; consumer dedupe theo event ID.

### 12.2. Pseudocode chiến lược replay

```text
For each business event E in durable journal:
  if E requires delivery after recovery checkpoint:
    publish E to exchange with original eventId
    wait for publisher confirm and check mandatory return
    if outcome UNKNOWN:
      keep E eligible for retry
    if publish confirmed and routed:
      record publish evidence
      do not assume consumer business processing done

Consumer:
  begin DB transaction
  if inbox already contains E.eventId:
    skip duplicate business side effect
  else:
    apply business update
    insert inbox record E.eventId
  commit DB
  ACK RabbitMQ delivery
```

**Đây là thuật toán khái niệm**, cần xử lý outbox row locking, dedupe unique constraints, transaction boundaries, poison-message policies, retry backoff và secure data retention đúng implementation.

### 12.3. Đo RPO bằng event IDs chứ không bằng queue counts

Queue Q có 10.000 messages trước disaster và sau restore còn 10.000 messages **không đủ** chứng minh 10.000 events giống nhau:

- Có thể thiếu E-100 và trùng E-101;
- Có thể replay events đã commit vào DB;
- Có thể mất những events đã confirm nhưng chưa consumer ACK;
- Có thể có TTL/DLX differences;
- Stream retention có thể dọn một số segments.

Cần so sánh tập event IDs/sequence numbers từ source journal, broker delivery logs có kiểm soát và consumer inbox/DB. Không đưa raw PII payloads ra monitoring không được phê duyệt.

## 13. RPO/RTO: tính theo dữ liệu và thời gian thật

### 13.1. Định nghĩa

- **RPO (Recovery Point Objective):** mức sai lệch/mất dữ liệu theo thời gian tối đa tổ chức chấp nhận, hoặc điểm dữ liệu cần tái tạo bằng replay.
- **RTO (Recovery Time Objective):** thời gian tối đa để dịch vụ phục hồi mức functionality theo SLO.
- **RPA/RTA:** recovery point/time thực đạt được trong một lần diễn tập.

RPO topology và RPO message **khác nhau**. Export definitions mỗi 15 phút có thể giới hạn mức mất **schema changes**, nhưng không làm message RPO = 15 phút vì file không mang payloads.

### 13.2. Ví dụ capacity khi broker outage 30 phút

Giả sử:

- Input `500 events/giây`;
- Payload trung bình `2.000 bytes`;
- Broker outage `30 phút`;
- Events còn ở outbox/event journal để replay.

Số events cần buffer:

\[
N = 500 \times 30 \times 60 = 900{,}000
\]

Dung lượng payload tối thiểu:

\[
B = N \times 2{,}000 = 1.8\ \text{GB}
\]

Nếu replay toàn bộ vào quorum queues ba members, tổng payload writes lý tưởng trên các replicas khoảng **5,4 GB**, chưa tính Raft logs, metadata, indexes, compaction, DLQ và network. Đây chỉ là **ước lượng ban đầu**, không phải benchmark.

Cần tính thêm:

- App database/outbox storage để giữ events trong lúc outage;
- Normal traffic và replay traffic chạy cùng lúc khi cluster trở lại;
- Retention window đủ dài để replay không phụ thuộc thời gian xử lý ngay lập tức;
- Target queue/stream disks còn headroom;
- Producer confirms, retry backoff và consumer throughput hạn chế replay burst.

### 13.3. Ma trận chiến lược

| Kịch bản | Metadata RPO | Message RPO | RTO trade-off |
| --- | --- | --- | --- |
| Definitions export mỗi giờ | Tối đa gần một giờ nếu không có IaC | **Không bảo vệ messages** | Cluster dựng nhanh nhưng queues rỗng |
| GitOps topology + secret store | Theo versioned config/audit | Không bảo vệ messages | Triển khai topology tự động được |
| Cold full data backup mỗi ngày | Theo backup phối hợp | Theo snapshot + khả năng replay sau đó | Có downtime/lượng data lớn |
| Quorum replication 3 members | Metadata độc lập | Bảo vệ node failure theo majority; không point-in-time backup | Failover nhanh khi còn quorum |
| Stream log retention 7 ngày | Definitions độc lập | Replay trong retention **nếu log còn** | Phục hồi phụ thuộc lượng log cần đọc |
| Transactional outbox/retained journal | Không mang topology | Có thể tái phát các events chưa xử lý nếu đủ retention | Nạp lại event có chi phí và dedupe |
| Warm standby cluster | Theo topology sync/IaC | Theo replication lag/cutover contract | Hạ RTO với chi phí và orchestration |

### 13.4. Sơ đồ RTO theo giai đoạn

```text
T0 Incident detected
T1 Compute/network/storage available
T2 RabbitMQ cluster boots and metadata/Khepri healthy
T3 Definitions, plugins, users, permissions, TLS tested
T4 Message data restored OR replay source validated
T5 Publisher clients reconnect and confirms pass
T6 Consumer DB commits and ACKs pass
T7 Backlog/DLQ/stream retention state acceptable
T8 Business SLO back to target
```

Một dashboard Pod Ready tại T2 hoặc queues visible ở T3 **không phải DR completed** nếu events vẫn chưa được phục hồi/replayed.

## 14. Runbook chọn đường khôi phục theo tình huống

### 14.1. Các câu hỏi trước khi bắt đầu

1. Cluster chỉ mất topology hay message data cũng mất?
2. Nodes còn PersistentVolume/data directories và node identity gốc không?
3. Metadata Khepri có majority, từng quorum queue/stream có majority không?
4. File definitions mới nhất có checksum và từ đúng RabbitMQ version không?
5. Có **cold coordinated backup** của mỗi node, hay chỉ JSON export?
6. Có event source bền vững: business DB, outbox, stream còn retention hoặc journal không?
7. Những event IDs nào đã publisher-confirm, consumer-ACK và DB-commit?
8. External users/IdP, secrets, CA, plugins, policies, Shovel/Federation endpoints có cần cấp mới không?
9. Business RPO/RTO là bao nhiêu và ai phê duyệt loss/replay window?
10. Có thể ngừng producer/consumer, đóng traffic, hoặc dùng blue-green fencing để ngăn double side effects không?

### 14.2. Runbook A — Chỉ cần topology, không cần messages cũ

1. Tạo target cluster cùng supported RabbitMQ version và plugins.
2. Provision TLS, credentials, vhosts, permissions/secret manager riêng.
3. Review definitions; loại production-specific URIs hoặc secrets.
4. Import definitions qua `rabbitmqctl`/`rabbitmqadmin`.
5. Verify exchanges, queues, bindings, queue types, policies và DLX.
6. Kiểm tra queues **rỗng** trước khi có messages mới.
7. Publish test event có `eventId` ổn định và chờ publisher confirm.
8. Consume/commit DB/ACK trong test; kiểm tra idempotency.
9. Report `TOPOLOGY_RESTORED`, **không** report `MESSAGES_RESTORED`.

### 14.3. Runbook B — Có full cold data backup

1. Đọc manifests, integrity checksums, snapshot timestamp, owners và node names.
2. Xác nhận bản backup được lấy khi RabbitMQ **stopped/quiesced**, có trạng thái cluster phối hợp.
3. Bảo vệ bản backup gốc, thực hiện thử restore ở môi trường cô lập.
4. Provision **đúng nodenames, versions và volume mapping**, không copy data sang node renamed.
5. Restore full data directories theo mapping đã ghi, giữ permissions/ownership.
6. Khởi động cluster có phối hợp; đợi Khepri majority và quorum/stream member recovery.
7. Kiểm tra classic queues trên node data owners, quorum queues và stream logs/offsets.
8. Đối chiếu message/event IDs với application DB/outbox checkpoint.
9. Replay events missing từ source journal, chống trùng với inbox/unique constraints.
10. Xác nhận Ready/Unacked/DLQ, publisher confirms, consumer ACKs, business SLO.
11. Không chạy `force_reset`/xóa PVC/chỉnh nodename khi chưa được phê duyệt.

### 14.4. Runbook C — Không có message backup, có business event source

1. Xác định journal/outbox còn giữ **đủ thời gian** để replay events.
2. Chọn checkpoint theo event sequence/timestamp/consumer inbox, không đoán bằng queue depth.
3. Import definitions vào new cluster rỗng.
4. Test route với `mandatory`/returns và publisher confirms.
5. Replay event IDs theo batches có giới hạn tốc độ/đường quay lại nếu publisher nhận UNKNOWN.
6. Consumer dedupe trong transaction DB rồi ACK sau commit.
7. Đối chiếu source count, unique IDs committed, DLQ và retries.
8. Report RPO/RTO thực đạt và những events không thể replay do nguồn đã hết retention.

### 14.5. Runbook D — Blue-green migration giữa hai clusters

1. Tạo Cluster B bằng definitions được review/transform, dùng users/TLS riêng.
2. Bật xác minh topology, consumer inbox và khả năng xử lý duplicate.
3. Dùng Shovel `on-confirm` hoặc outbox replay theo contract; đo lag/confirm/returns.
4. Chặn race: không để A/B cùng cập nhật business DB không có fencing.
5. Drain A theo Ready **và** Unacked, cùng DLQ/orphan messages.
6. Chuyển producers/consumers theo cutover window; theo dõi in-flight confirms UNKNOWN.
7. Đối chiếu IDs/side effects rồi mới retire A sau rollback window.
8. Không dùng việc B đã import definitions làm bằng chứng “A không còn messages”.

## 15. Lab A — Export/import: queue có tên nhưng messages biến mất ở target

### 15.1. Môi trường

Dùng hai RabbitMQ test instances/clusters riêng `source` và `target`, cùng release. Tạo vhost `/lab`, exchange `lab.events` kiểu direct, queue durable `lab.orders` và binding `orders.created`.

```text
Source:
  lab.events --orders.created--> lab.orders
  E-01, E-02, E-03, E-04, E-05 đang Ready.

Export definitions.json -> import trên Target.

Target:
  lab.events --orders.created--> lab.orders
  Queue tồn tại nhưng Ready = 0.
```

### 15.2. Thực hiện

1. Tạo topology trên source bằng Management UI/IaC hoặc CLI đã được phê duyệt.
2. Publish năm messages với persistent delivery mode và chờ publisher confirms.
3. Không start consumers; kiểm tra queue Ready=5 tại source.
4. Export definitions từ source bằng `rabbitmqctl export_definitions`.
5. Import JSON vào target rỗng bằng `rabbitmqctl import_definitions`.
6. Kiểm tra tên exchange/queue/binding tại target giống source.
7. Kiểm tra target Ready=0/Unacked=0; source vẫn Ready=5.
8. Publish E-06 **chỉ ở target**; consumer target nhận E-06, không nhận E-01…E-05.
9. Kết luận: topology import không chuyển messages.

**Đạt:** nêu chính xác cần thêm cold data backup, transfer hay replay để khôi phục E-01…E-05.

## 16. Lab B — DLQ policy được import, DLQ message không được import

1. Tạo source queue và DLX/DLQ trên source.
2. Publish `eventId=E-BAD`, consumer reject `requeue=false`.
3. Xác nhận DLQ chứa E-BAD (không ack/xóa bằng Management Get).
4. Export/import definitions sang target.
5. Đọc target DLX/queue/binding/policy: vẫn có cấu trúc.
6. Kiểm tra target DLQ không có E-BAD.
7. Giải thích dữ liệu DLQ cũng là **message payload** cần message backup hoặc nguồn replay.
8. Đo DLQ age/owner, không auto-replay poison message vô hạn.

**Đạt:** hiểu “đã backup DLQ definition” khác “đã backup failed messages”.

## 17. Lab C — Scrub definitions chứa thông tin nhạy cảm

1. Tạo test service user có permissions giới hạn.
2. Khai báo test Shovel/Federation runtime parameter với fake URI, không đưa mật khẩu thật vào bài.
3. Export full definitions; kiểm tra sections `users`/`parameters` có data nhạy cảm.
4. Export bản scrub:

```bash
rabbitmqadmin definitions export \
  --file ./topology-scrubbed.json \
  --transformations exclude_users,exclude_permissions,exclude_runtime_parameters
```

5. Kiểm tra user hashes và dynamic link URIs đã bị loại.
6. Review toàn JSON xem còn hostnames, policies hoặc plugin-specific metadata cần bảo vệ không.
7. Import bản scrub vào target; provision users/secrets riêng cho target.
8. Kiểm tra quyền truy cập backup/retention/audit.

**Đạt:** sử dụng transformations như thao tác lọc có kiểm chứng, không nghĩ `definitions.json` tự an toàn để đưa lên Git.

## 18. Lab D — Import khi boot và ứng xử với drift

1. Tạo broker test mới, chuẩn bị definitions JSON có topology `/lab`.
2. Thêm `definitions.import_backend=local_filesystem` và `definitions.local.path`.
3. Bật `definitions.skip_if_unchanged=true` nếu release hỗ trợ.
4. Boot RabbitMQ; xác minh plugin activation rồi import hoàn tất.
5. Kiểm tra queues rỗng trước khi publish test.
6. Restart broker; kiểm tra không có dữ liệu queue tự xuất hiện chỉ vì import.
7. Thử thay policy/topology theo hướng dẫn test, so sánh behavior với merge semantics.
8. Nếu file loại users/permissions, provision service account bằng IaC/secret manager.
9. Ghi lại khác biệt `schema-as-code` với message backup.

**Đạt:** không dùng boot-time import như một cơ chế restore pending deliveries.

## 19. Lab E — Cold backup khác JSON export

**Chỉ làm trên RabbitMQ test node với dữ liệu có thể xóa; không tiến hành destructive restore production.**

1. Ghi chính xác `rabbit@nodename`, data directory, RabbitMQ/Erlang versions.
2. Tạo durable classic queue test; publish 5 persistent messages và chờ confirms.
3. Dừng broker hoàn toàn theo service manager; xác minh data directory không còn bị ghi.
4. Copy **full node data directory** sang nơi backup an toàn, giữ ownership/permissions.
5. Dựng môi trường restore cô lập với **cùng nodename** và version hỗ trợ.
6. Restore full data directory, start broker và kiểm tra E-01…E-05 theo event IDs.
7. Dựng **một target khác** chỉ import definitions JSON.
8. So sánh: cold data restore có thể phục hồi message store; definitions-only target có queue rỗng.
9. Ghi rõ business limitations: snapshot point, idempotency và dữ liệu sau snapshot cần replay.
10. Không tự đổi nodename hoặc copy Raft data sang target tên khác.

**Đạt:** phân biệt ba kết quả: cấu hình khôi phục, messages khôi phục, business side effects khôi phục.

## 20. Lab F — Quorum/stream replication khác full backup

1. Tạo cluster test ba node, quorum queue ba members và một stream retention ngắn.
2. Ghi publisher-confirmed event IDs vào test journal độc lập.
3. Kiểm tra `rabbitmq-queues quorum_status` và `rabbitmq-streams stream_status`.
4. Dừng một node trong lab, xác minh queue/stream còn majority khi phù hợp.
5. Khôi phục node cũ; đợi replicated member catch-up.
6. Thực hiện **coordinated cold backup** cả cluster test vào một backup set.
7. Restore trên hosts/pods có cùng node names trong isolated lab.
8. Kiểm tra Khepri majority, queue/stream members, records và offsets.
9. So event IDs với source journal để nhận diện replay/duplicate.
10. Không gọi một replica data dir là full cluster backup.

**Đạt:** chỉ ra sự khác nhau giữa failure tolerance (replication) và recoverable checkpoint (backup).

## 21. Lab G — Replay bằng outbox khi chỉ có definitions

1. Tạo 20 events trong transactional outbox, có sequence/eventId duy nhất.
2. Publisher gửi messages có confirms, consumer dùng inbox dedupe và ACK sau DB commit.
3. Giữ database/journal, nhưng tạo **broker target rỗng trong lab** để mô phỏng broker loss.
4. Import definitions, quan sát queues tồn tại nhưng không có messages cũ.
5. Dùng journal/inbox chọn các events cần replay.
6. Replay với event IDs không đổi và publisher confirms, xử lý `NO_ROUTE` và UNKNOWN.
7. Gây một tình huống consumer ACK thất lạc, quan sát duplicate delivery nhưng chỉ một DB side effect.
8. Đối soát 20 event IDs cuối cùng, xác định events đã/đang chờ commit.
9. Đo thời gian phục hồi và lượng data tạm giữ.
10. Kết luận outbox/journal + dedupe mới giúp business recovery, không phải bản thân JSON.

**Đạt:** chứng minh topology restore + replay + idempotency đạt contract dù RabbitMQ message store cũ mất.

## 22. Lab H — Cutover sang cluster mới và tránh double consume

1. Cluster A có 100 pending events; Cluster B có definitions đã import nhưng queue rỗng.
2. Thiết lập Shovel `on-confirm` hoặc mô hình replay được thiết kế riêng.
3. Đo source/destination queue states và confirmed IDs.
4. Ngắt WAN trong lab đúng lúc publish/confirm; ghi retry, UNKNOWN/duplicate.
5. Dùng consumer inbox/unique DB constraint ngăn double apply.
6. Khi target đã nhận đủ, cutover producers rồi consumers theo fencing plan.
7. Đối soát both Ready + Unacked, DLQ và event IDs.
8. Không retire A khi còn orphan messages chưa reconcile.
9. Ghi những việc JSON làm (topology) và những việc bridge làm (message transfer).
10. Báo RPO/RTO đo được, không mặc định zero-loss.

**Đạt:** không nhầm live message movement với immutable backup.

## 23. Ma trận kiểm thử backup và recovery

| ID | Đầu vào / lỗi giả lập | Kết quả cần kiểm chứng |
| --- | --- | --- |
| DEF-01 | Export full definitions từ cluster đang chạy | JSON có vhost/exchanges/queues/bindings/policies theo source |
| DEF-02 | Source queue chứa 5 Ready messages, target import JSON | Target queue có tên nhưng **0 messages** |
| DEF-03 | Source DLQ có 3 poison messages, target import JSON | DLQ definition tồn tại nhưng payload không được copy |
| DEF-04 | Source stream có 10.000 records, target import JSON | Target stream definition không có historical records |
| DEF-05 | Metadata được export từ một cluster node healthy | Dữ liệu schema là view cluster metadata, không phải node-local queue contents |
| DEF-06 | Export theo vhost thay vì cluster-wide | Các users/other vhosts có thể không có trong JSON |
| DEF-07 | JSON có users/password hashes | Security scanner/RBAC coi file là sensitive |
| DEF-08 | JSON có Shovel/Federation URI | Phát hiện credentials trong runtime parameters |
| DEF-09 | rabbitmqadmin export với `exclude_users` | Target phải provision users riêng |
| DEF-10 | Export với `exclude_runtime_parameters` | Shovel/Federation links không tự xuất hiện trên target |
| DEF-11 | Definitions có binding cũ | Route metadata được import; không tự replay messages |
| DEF-12 | Target có queue immutable type mâu thuẫn | Import không chuyển classic sang quorum |
| DEF-13 | Target có object không có trong JSON | Import không xóa mọi object ngoài file |
| DEF-14 | Import bị lỗi giữa các sections | Phát hiện partial-applied state và reconcile |
| DEF-15 | Boot-time definitions import | Schema được tạo, messages cũ không xuất hiện |
| DEF-16 | Boot-time import trên cluster nhiều nodes | Không gây import storms; dùng skip-if-unchanged khi phù hợp |
| DATA-01 | Copy live data directory bằng tar/rsync | Quy trình bị đánh dấu **không phải consistent backup** |
| DATA-02 | Cold backup node A nhưng classic queue nằm trên B | Backup A không chứa payload của classic queue trên B |
| DATA-03 | Raw restore với nodename khác | Nhận diện unsupported restore path |
| DATA-04 | Full node data dir backed up với same nodename | Restore drill kiểm tra metadata lẫn messages |
| DATA-05 | Chỉ backup `msg_stores` nhưng target thiếu queue definition | Có nguy cơ message data không load |
| DATA-06 | Chỉ backup quorum/stream folder sang fresh cluster | Không coi đây là portable import; dùng version-specific DR |
| DATA-07 | Metadata và messages snapshots lệch nhau | Test reconciliation, xác định duplicates/missing |
| DATA-08 | Rolling backups trong lúc publishers vẫn gửi | Nhận diện inconsistency/replay risk |
| DATA-09 | Backup checksum mismatch | Không dùng set dữ liệu chưa toàn vẹn để restore |
| DATA-10 | PVC bị map sai sang Pod mới | Dừng thay đổi; bảo toàn data dir/node identity |
| DATA-11 | Full cluster backup phải restore thành 3 pods đúng identity | Khepri/queue majority và stream members healthy |
| DATA-12 | Cross-version raw disk import bỏ qua upgrade path | Test fail/blocked trước khi ảnh hưởng production |
| MSG-01 | Persistent publish + confirm | Ghi bằng chứng broker nhận message theo semantics |
| MSG-02 | Publish outcome UNKNOWN trước crash | Outbox giữ lại để retry với stable eventId |
| MSG-03 | Consumer DB commit rồi ACK thất lạc | Redelivery có thể xảy ra, inbox không double-apply |
| MSG-04 | Consumer ACK trước DB transaction | Test phát hiện nguy cơ mất side effect nghiệp vụ |
| MSG-05 | Producer route không có binding | Mandatory returns phát hiện `NO_ROUTE` |
| MSG-06 | TTL/max-length policy xóa messages | Replication không bảo vệ logical expiration |
| MSG-07 | Quorum 3 members mất 1 | Còn majority, không có nghĩa đã có cold backup |
| MSG-08 | Quorum 3 members mất 2 | Queue thiếu majority; không dùng definitions để phục hồi messages |
| MSG-09 | Retention stream loại segment cũ | Event ngoài retention không thể replay từ stream |
| MSG-10 | Outbox retention quá ngắn | Source không còn event cần replay, RPO không đạt |
| MSG-11 | Replay 1.000 events vào target | Business DB unique event count đúng, không double commit |
| MSG-12 | Destination confirm nhưng source Shovel ACK chưa tới | Có thể duplicate; idempotent consumer pass |
| DR-01 | Target cluster chỉ import definitions | Chỉ đánh dấu `TOPOLOGY_RESTORED` |
| DR-02 | Target restored data but business DB khác checkpoint | Reconciliation eventId/commit timestamps bắt buộc |
| DR-03 | RTO measurement dừng tại Pod Ready | Test fail vì chưa chứng minh business SLO |
| DR-04 | Cutover A→B có hai consumer groups tác động DB | Fencing/inbox ngăn double side effect |
| DR-05 | Backup set còn nguyên nhưng restore drill chưa từng pass | Không tuyên bố `RECOVERY_VERIFIED` |
| DR-06 | Full DR drill trên test data không chứa PII | Bằng chứng RPA/RTA và RPO/RTO rõ ràng |

**Tiêu chí của kiểm thử:** không dựa chỉ vào tên queue hoặc số lượng queue; phải kiểm tra event IDs, AMQP payloads khi cần, queue state, consumer processing và business database results.

## 24. Troubleshooting: triệu chứng và quyết định xử lý

| Triệu chứng | Khả năng | Hành động ưu tiên |
| --- | --- | --- |
| Import báo thành công nhưng queue vẫn rỗng | Đúng semantics definitions-only | Tìm cold backup, outbox hoặc retained journal |
| Import có queues nhưng không có users | JSON đã scrub hoặc per-vhost export | Provision authn/authz bằng IaC/secret manager |
| Permission `ACCESS_REFUSED` sau import | Users/vhost regex khác target | So users/permissions/topic permissions |
| Quorum queue ở target có group size khác source | Target nodes/policy/config khác | Review queue arguments và target topology |
| Queue tên giống nhưng type không đổi | Immutable queue declaration | Thực hiện migration queue type riêng |
| Shovel links tự chạy sang production | Import runtime params có prod URIs | Cắt link, rotate leaked credentials, remap params |
| Import một phần rồi lỗi | Partial application/invalid object | Diff, fix incompatible schema, import lại có review |
| Old classic mirroring policy không hợp release mới | `ha-mode` bị loại ở RabbitMQ 4.x | Apply supported transformation và migration plan |
| Definition file không có recent queue changes | Export cũ/IaC drift | Reconcile changes và thiết kế metadata RPO |
| Sau restart vẫn không có queue data | Chỉ import JSON; không restore disks | Chọn đúng recovery mode |
| Cold disk backup không boot do nodename | Restore khác identity | Khôi phục same nodename/PVC, không rename files mù quáng |
| Backed-up node A thiếu classic payload | Classic leader nằm node B | Inventory queue owners và backup tất cả nodes liên quan |
| Quorum queue thiếu leader sau restore | Membership/quorum/state mismatch | Kiểm tra Khepri vs per-queue majority, giữ data gốc |
| Stream có tên nhưng replay không thấy records | Chỉ có definitions hoặc retention đã hết | Restore stream logs hoặc source journal |
| Replayed messages trùng trong DB | Snapshot cũ hơn DB commit; ACK bị mất | Inbox/unique constraint theo eventId |
| Một phần messages sau T0 không tồn tại | Backup RPO gap và thiếu journal | Ghi loss impact và khôi phục nguồn sự thật khác |
| Target bắt đầu nhận old credentials | Full definitions chứa user hashes | Rotate/re-provision auth nếu security domain thay đổi |
| Backend không còn TLS trust | TLS key/CA không thuộc definitions | Provision secrets/certs và verify hostname |
| Consumer thấy queue nhưng không nhận messages | Routing key/binding/permissions hoặc queue rỗng | Test canary và trace route |
| Disk full sau replay nhanh | Data size/replica multiplication | Throttle replay, expand storage, monitor alarms |
| Quorum replicas healthy nhưng thiếu event | Publish chưa confirmed/expired/ACKed | Reconcile publisher outbox/returns và app DB |
| Backups pass checksum nhưng restore fail | Identity/version/application inconsistency | DR drill, backup protocol review |
| RTO vượt SLA | Data copy/replay quá chậm, target thiếu headroom | Incremental source events, warm standby, recovery rehearsals |
| Pod Ready nhưng business pipeline chưa chạy | Chỉ đo broker TCP/cluster health | End-to-end canary confirms/consumer DB ACK |

## 25. Checklist backup và khôi phục trong production

- [ ] Phân biệt rõ `definitions export`, `message data backup`, `HA replication` và `DR replay` trong tài liệu vận hành.
- [ ] Mỗi business queue có owner, queue type, durability và RPO/RTO theo nghiệp vụ.
- [ ] Full definitions được export từ running broker qua phương án chính thức.
- [ ] Export có version, timestamp, checksum, retention và encryption/access controls.
- [ ] Có IaC source of truth cho topology và review drift.
- [ ] `users` password hashes và `parameters` Shovel/Federation URIs được coi là dữ liệu nhạy cảm.
- [ ] Có bản topology scrubbed để dùng test/staging, không copy production credentials.
- [ ] Import được test trên target mới, kiểm tra policy/queue type/binding/permission.
- [ ] Không coi import JSON đã khôi phục Ready/Unacked/DLQ hoặc stream records.
- [ ] Nếu cần message backup, có documented stop/backup/restore protocol theo release.
- [ ] Không chạy live `tar`/`rsync` và tự nhận là RabbitMQ application-consistent backup.
- [ ] Với cluster, có full backup set của tất cả nodes liên quan, không chỉ node được snapshot gần nhất.
- [ ] Nodenames/hostname/PVC mapping, RabbitMQ/Erlang versions và plugin list được lưu trong manifest.
- [ ] Backup data dirs khôi phục với cùng nodename, không rename quorum/stream members.
- [ ] Đã test Khepri majority và từng quorum queue/stream group majority sau restore.
- [ ] Có kế hoạch restore definitions trước message dirs khi chỉ backup một phần, nhưng không tự ghép Raft logs sai identity.
- [ ] Classic queue data placement được biết rõ; không giả định replication qua cluster metadata.
- [ ] Stream retention/offset replay và boundary thời gian đã được kiểm tra.
- [ ] Quorum replication và publisher confirms được triển khai đúng nhưng không coi là backup lịch sử.
- [ ] Consumer ACK sau DB commit, có idempotent inbox hoặc unique event ID constraints.
- [ ] Transactional outbox/event journal có retention đủ dài cho RPO yêu cầu.
- [ ] Replay có rate limit/backoff và monitor publisher confirm/return/UNKNOWN.
- [ ] Có quy trình migrate/cutover Shovel/Federation/blue-green và tránh double consume.
- [ ] Có backup integrity checks, immutable copy và access audit.
- [ ] Restore drill độc lập, không ghi đè nguồn backup hoặc ảnh hưởng production.
- [ ] Đã đo RPA/RTA và có evidence đáp ứng RPO/RTO mục tiêu.
- [ ] Business acceptance dựa trên confirmed/committed event IDs, không chỉ Pods Ready hoặc queue count.
- [ ] Incident owner biết khi nào cần công bố data gap thay vì báo “không mất message” thiếu căn cứ.
- [ ] Đã có runbook khẩn cấp cho việc lộ definitions backup chứa credentials.
- [ ] Sau upgrade RabbitMQ/Erlang, quy trình backup/restore được kiểm thử lại trên exact release.

## 26. Câu hỏi tự kiểm tra

1. **Definitions JSON là gì?** — Bản mô tả metadata/topology như vhosts, queues, exchanges, bindings, users/permissions, policies và runtime parameters.
2. **Definitions có chứa pending messages không?** — Không.
3. **DLQ definition có chứa các failed message bodies không?** — Không.
4. **Stream definition có chứa log records và offset tracking không?** — Không.
5. **Metadata store duy nhất từ RabbitMQ 4.3 là gì?** — Khepri.
6. **Khepri majority có bảo đảm mọi quorum queue có majority không?** — Không, mỗi queue có group riêng.
7. **RabbitMQ message data có thư mục gì?** — `msg_stores`, `quorum`, `stream` theo queue type.
8. **Classic queue 4.x có message copy trên mọi node không?** — Không.
9. **Quorum queue replicas có thay cold backup không?** — Không, là replication/availability chứ không immutable point-in-time snapshot.
10. **Một full definitions file có thể chứa password hashes không?** — Có, nên bảo vệ như dữ liệu nhạy cảm.
11. **Shovel/Federation secrets có thể nằm ở đâu?** — Runtime parameters và definitions export.
12. **Cách export không cần Management plugin?** — `rabbitmqctl export_definitions`.
13. **Cách import không cần Management plugin?** — `rabbitmqctl import_definitions`.
14. **Cách boot-time import?** — `definitions.import_backend=local_filesystem` và `definitions.local.path`.
15. **`definitions.skip_if_unchanged` để làm gì?** — Tránh import lặp không cần thiết khi file không đổi.
16. **Import definitions có xóa mọi object target không nằm trong file không?** — Không; có merge semantics.
17. **Import có tự chuyển classic thành quorum khi queue trùng tên không?** — Không, queue type bất biến, cần migration.
18. **Lệnh transformation bỏ runtime parameters?** — `exclude_runtime_parameters` của rabbitmqadmin v2.
19. **Tại sao phải kiểm tra schema sau import?** — Có thể partial apply, conflicts/permissions/plugin khác.
20. **Chụp live PVC snapshot có mặc nhiên thành RabbitMQ consistent backup không?** — Không.
21. **Muốn backup node message data phải làm gì trước?** — Dừng node; cluster replicated nên coordinated backup.
22. **Có được restore raw disk vào node tên khác không?** — Không theo supported method, nhất là quorum/stream.
23. **Nếu backup chỉ có message folders, cần điều gì?** — Definitions tương ứng và identity/restore procedure đúng.
24. **Nếu restore full node data dir, có nhất thiết import definitions trước không?** — Không, metadata đã nằm trong full backup.
25. **Một snapshot T0 và DB commit T1 có thể gây điều gì?** — Duplicate replay hoặc mismatch; cần idempotency.
26. **Publisher confirm có chứng minh business DB consumer commit không?** — Không.
27. **Confirm UNKNOWN có nghĩa message chắc chưa đến broker không?** — Không; có thể đã commit và confirm bị mất.
28. **Consumer ACK sau DB commit giúp gì?** — Giảm mất business side effect; vẫn có thể redelivery.
29. **Outbox giữ event tới lúc nào?** — Theo business DR/replay retention contract, không mặc định xóa ngay sau confirm.
30. **Shovel `on-confirm` là immutable backup không?** — Không, đó là message movement.
31. **Stream còn retention có thể replay không?** — Có nếu records/log segments vẫn tồn tại.
32. **Stream retention đã xóa segment, definitions giúp replay không?** — Không.
33. **Metadata RPO và message RPO có giống nhau không?** — Không.
34. **Khi nào tuyên bố DR đã hoàn thành?** — Khi topology, messages/replay và business SLO/DB commits được xác nhận.
35. **Backup copy thành công có chứng minh restore thành công không?** — Không, phải diễn tập restore.

## 27. Tóm tắt

Cần phân biệt **ba cấp độ phục hồi**:

1. **Khôi phục definitions:** dựng lại vhosts, users, permissions, policies, exchanges, queues, bindings và runtime parameters. Đây là phần metadata; messages và stream records **không nằm trong JSON export**.
2. **Khôi phục RabbitMQ message storage:** xử lý `msg_stores`/`quorum`/`stream` trong node data directories bằng quy trình cold backup/restore đúng identity, đồng bộ các cluster members và đúng RabbitMQ release. Nó không đơn giản là import JSON, và việc sao chép file từ broker đang chạy có thể không nhất quán.
3. **Khôi phục nghiệp vụ:** xác minh confirmed events, consumer DB commits, outbox/inbox, DLQ và replay khi cần. Quorum replication, streams và Shovel/Federation giúp availability/data transfer nhưng không thay RPO/RTO plan và idempotency.

Với một deployment quan trọng, nên kết hợp **definitions-as-code, encrypted backup, documented DR protocol, publisher confirms/returns, consumer acknowledgements, transactional outbox/event journal và idempotent replay**. Đo mức độ phục hồi bằng **event IDs và business SLO**, không chỉ bằng sự hiện diện của queue names sau import.

## Tài liệu tham khảo

- [RabbitMQ — Backup and Restore](https://www.rabbitmq.com/docs/backup): hai loại node data; disk paths; cold message backup, same nodename và restore metadata order.
- [RabbitMQ — Schema Definition Export and Import](https://www.rabbitmq.com/docs/definitions): CLI/API export/import, transformations, boot-time import và schema semantics.
- [RabbitMQ — HTTP API Reference](https://www.rabbitmq.com/docs/http-api-reference): `GET/POST /api/definitions`, merge behavior, per-vhost formats và partial apply.
- [RabbitMQ — Metadata Store/Khepri](https://www.rabbitmq.com/docs/metadata-store): schema vs payloads, Raft metadata, Khepri 4.3+.
- [RabbitMQ — Clustering with Khepri](https://www.rabbitmq.com/docs/metadata-store/clustering): metadata majority và cluster recovery.
- [RabbitMQ — Clustering](https://www.rabbitmq.com/docs/clustering): node identity, peer discovery, cluster membership.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): Raft members, publisher confirms và data safety assumptions.
- [RabbitMQ — Streams](https://www.rabbitmq.com/docs/streams): append-only data, replay, offsets và retention.
- [RabbitMQ — Shovel Plugin](https://www.rabbitmq.com/docs/shovel): source/destination message movement và AMQP safety.
- [RabbitMQ — Configuring Dynamic Shovels](https://www.rabbitmq.com/docs/shovel-dynamic): `ack-mode=on-confirm`, runtime parameter storage.
- [RabbitMQ — Federation](https://www.rabbitmq.com/docs/federation): liên kết nhiều clusters và data flow semantics.
- [RabbitMQ — Runtime Parameters](https://www.rabbitmq.com/docs/parameters): tham số động trong metadata/definitions.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): nhận trách nhiệm message và redelivery.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): confirms, retransmit, duplicate và idempotency.
- [RabbitMQ — Upgrading RabbitMQ](https://www.rabbitmq.com/docs/upgrade): version compatibility/rolling upgrade guidelines.
- [RabbitMQ — Production Checklist](https://www.rabbitmq.com/docs/production-checklist): capacity, storage, availability và vận hành.
- [Spring AMQP — Reference](https://docs.spring.io/spring-amqp/reference/): RabbitTemplate confirms/returns, consumer acknowledgements, listener recovery.
- [Spring Boot — RabbitMQ AMQP Integration](https://docs.spring.io/spring-boot/reference/messaging/amqp.html): AMQP 0-9-1 configuration, reliable publishers and consumers.









