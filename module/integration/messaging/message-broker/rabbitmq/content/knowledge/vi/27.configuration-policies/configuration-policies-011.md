# Lưu cấu hình có phiên bản và phát hiện sai lệch giữa các môi trường

> **Chương:** Cấu hình và chính sách  
> **Bối cảnh:** Xây dựng và vận hành hệ thống nhắn tin bất đồng bộ với RabbitMQ trên Java/Spring AMQP. Bài học tập trung vào việc lưu cấu hình RabbitMQ có phiên bản, áp dụng có kiểm soát và phát hiện khác biệt giữa trạng thái mong muốn với trạng thái thực tế tại development, staging và production.

## 1. Vì sao phải quản lý cấu hình RabbitMQ như mã nguồn?

Giả sử một hệ thống đặt hàng có ba môi trường:

- **Development:** queue `orders.created.q` là classic, message TTL 30 giây.
- **Staging:** queue cùng tên là quorum, policy retry 3 lần.
- **Production:** queue quorum, nhưng người vận hành đã sửa trực tiếp dead-letter exchange trong Management UI lúc xử lý sự cố.

Cùng một phiên bản Spring Boot có thể hoạt động khác nhau ở ba môi trường:

- Message hết hạn quá sớm tại development.
- Staging chạy đúng do retry/dead-letter đã cấu hình.
- Production gửi message lỗi tới exchange không có binding, khiến việc xử lý lỗi không đi đúng kế hoạch.

Mã Java của producer/consumer không thay đổi, nhưng **topology và broker policy đã khác nhau**. Nếu những thay đổi chỉ được lưu trong giao diện quản trị, nhóm phát triển không biết ai đổi, đổi khi nào, có được duyệt không và cách khôi phục.

**Lưu cấu hình có phiên bản (version-controlled configuration)** nghĩa là lưu mô tả cấu hình mong muốn trong hệ thống quản lý phiên bản, thường là Git; mỗi thay đổi có diff, tác giả, review, kiểm thử và dấu vết triển khai.

**Phát hiện sai lệch (configuration drift detection)** nghĩa là so sánh cấu hình **đang chạy** với cấu hình **đã được phê duyệt** cho môi trường đó, từ đó phát hiện thay đổi ngoài quy trình, thiếu tài nguyên, khác tham số hoặc khác policy.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân loại các tầng cấu hình RabbitMQ cần đưa vào quản lý phiên bản.
2. Thiết kế repository chứa cấu hình chung, giá trị riêng theo môi trường và các tài liệu migration.
3. Export definitions và quan sát effective broker configuration mà không làm lộ bí mật.
4. Chuẩn hóa JSON, so sánh topology/policies và phân loại drift thực sự.
5. Hiểu thứ tự ưu tiên giữa queue arguments, regular policies và operator policies.
6. Thiết kế quy trình review → validate → stage → apply → verify → audit và rollback có giới hạn.
7. Biết thay đổi nào có thể cập nhật động, thay đổi nào phải migration queue/vhost.
8. Tích hợp GitOps với Java/Spring AMQP, CI/CD, security và theo dõi vận hành.

## 2. Cấu hình RabbitMQ nằm ở nhiều tầng

Một file `definitions.json` **không chứa toàn bộ cấu hình RabbitMQ**. Các phần khác nhau được lưu và áp dụng theo cơ chế khác nhau.

| Tầng | Ví dụ | Nguồn cấu hình hay dùng | Phạm vi |
| --- | --- | --- | --- |
| **Node/server** | listeners, TLS, memory/disk watermark, cluster formation | `rabbitmq.conf`, `advanced.config`, biến môi trường, Helm/operator values | Node/cluster |
| **Plugin** | `rabbitmq_management`, `rabbitmq_prometheus` | `enabled_plugins` hoặc khai báo hạ tầng | Node hoặc cluster tùy plugin |
| **Virtual host, users, permissions** | `/orders`, quyền `configure/write/read` | Definitions, provisioning/API, identity automation | Broker/vhost |
| **Topology** | exchange, queue, binding | Definitions, `RabbitAdmin`, migration scripts | Vhost |
| **Regular policy** | TTL, dead-letter exchange, max-length | Definitions/Management API/`rabbitmqctl set_policy` | Queue/exchange khớp pattern |
| **Operator policy** | Giới hạn bảo vệ do nền tảng đặt | Quản trị broker/operator | Vhost; giới hạn vận hành |
| **Client application** | host, vhost, prefetch, listener concurrency, confirms | Spring Boot `application.yml`, secrets, deployment values | Ứng dụng |

Các file cấu hình ở tầng node có thể cần **restart/reload theo từng loại thiết lập**; còn nhiều policy được cập nhật động. Không được giả định import definitions sẽ thay đổi TLS listener, memory watermark hay plugin đang bật. Ngược lại, chỉ kiểm tra `rabbitmq.conf` sẽ bỏ sót một policy bị sửa trực tiếp trong Management UI.

```mermaid
flowchart TD
    G[(Git desired state)]
    G --> B[Broker settings / deployment manifests]
    G --> D[Definitions: vhosts / topology / policies]
    G --> A[Application config: Spring Boot]
    B --> R[(RabbitMQ cluster)]
    D --> R
    A --> C[Java publisher / consumer]
    C --> R
    R --> O[Observed definitions and runtime state]
    O --> N[Normalize / compare]
    G --> N
    N --> F{Drift?}
    F -->|Không| OK[Compliant]
    F -->|Có| PR[Alert / review / reconcile]
```

**Nguyên tắc quản trị:** mọi tầng cần có **chủ sở hữu rõ ràng**. Chẳng hạn team nền tảng sở hữu `rabbitmq.conf`, operator policies, user provisioning; team ứng dụng sở hữu exchange/queue/binding của vhost; nhóm phát triển sở hữu `RabbitTemplate` và listener settings. Nếu hai bên cùng cập nhật một queue không có quy ước ownership, GitOps sẽ liên tục tạo xung đột.

## 3. Desired state, observed state và effective behavior

Có ba khái niệm dễ nhầm:

- **Desired state:** cấu hình đã được phê duyệt trong Git cho đúng môi trường.
- **Observed state:** cấu hình truy xuất từ broker đang chạy, ví dụ policies, definitions, queue arguments.
- **Effective behavior:** hành vi thực tế sau khi RabbitMQ kết hợp các khai báo, chính sách và trạng thái runtime.

Ví dụ Git quy định queue `orders.created.q` được gắn regular policy `message-ttl=60000`. Nhưng queue đã khai báo với argument `x-message-ttl=10000`. Khi đó **queue argument do client cung cấp thường ưu tiên hơn regular policy**; việc nhìn thấy policy đúng không chứng minh TTL thực sự là 60 giây.

Một số **operator policies** có thể đặt trần/giới hạn và thay đổi kết quả khi kết hợp với các giá trị client/policy; với những tham số dạng số được hỗ trợ, giá trị nghiêm ngặt hơn có thể có hiệu lực. Phải xem **effective configuration** và tài liệu của đúng phiên bản, không suy diễn mọi trường đều tuân theo một công thức ưu tiên chung.

### Bốn loại drift

| Loại | Ví dụ | Mức tác động |
| --- | --- | --- |
| **Thiếu** | Binding `orders.created` không còn | Message không được route |
| **Thừa** | Queue cũ không có trong manifest | Tốn tài nguyên, có thể chứa dữ liệu cần giữ |
| **Khác giá trị** | TTL mong muốn 1 giờ, thực tế 5 phút | Message có thể hết hạn sớm |
| **Khác bản chất/immutable** | Git yêu cầu quorum nhưng queue hiện có là classic | Không thể sửa bằng redeclare thông thường |

Không phải mọi khác biệt đều là lỗi. Số lượng message `ready/unacked` thay đổi theo tải và **không phải configuration drift**; phiên bản RabbitMQ khác nhau có thể sinh thêm metadata runtime hoặc trường JSON mới. Bộ so sánh phải bỏ các trường không thuộc contract, nhưng **không bỏ qua thuộc tính quan trọng** như queue type, durable, binding, policy pattern/priority.

## 4. Thiết kế repository Configuration as Code

Một cấu trúc minh họa:

```text
rabbitmq-config/
  README.md
  base/
    exchanges.json
    queues.json
    bindings.json
    policies.json
  environments/
    dev/
      values.yaml
      desired-definitions.json
    staging/
      values.yaml
      desired-definitions.json
    prod/
      values.yaml
      desired-definitions.json
  broker/
    rabbitmq.conf.template
    enabled_plugins
  schemas/
    definitions-expected.schema.json
  migrations/
    2026-11-15-switch-orders-quorum.md
  checks/
    normalize-definitions.jq
    verify-topology.sh
  approvals/
    change-policy.md
```

Đây là **mẫu tổ chức**, không phải các file cần tạo trong nhiệm vụ hiện tại. Với dự án nhỏ, có thể bắt đầu chỉ từ `environments/<env>/desired-definitions.json` và tài liệu kiểm thử; khi nhu cầu tăng mới tách base/overlay.

Các nguyên tắc:

1. **Git là nguồn sự thật của desired state**, không phải bản export cuối cùng tùy ý lấy từ production.
2. Có baseline chung để giảm trùng lặp; mỗi môi trường có overlay **được khai báo rõ**, không có khác biệt ngầm.
3. Những giá trị có lý do khác nhau giữa dev/staging/prod được ghi nhận như cấu hình hợp lệ, ví dụ retention, replica count hoặc resource limit.
4. Thay đổi kèm PR, người duyệt, issue/migration plan, phiên bản manifest và bằng chứng apply.
5. Không lưu mật khẩu, token, Erlang cookie hoặc private key dưới dạng plaintext trong Git.
6. Các tài nguyên runtime sinh động (temporary/exclusive queue) cần quy tắc exclude rõ ràng khỏi phạm vi drift.
7. Với queue chứa dữ liệu quan trọng, **xóa tài nguyên không phải bước “tự sửa drift” mặc định**.

### Cùng logic nhưng không cần cấu hình giống hệt

Mục tiêu không phải ép production và development có cùng toàn bộ giá trị. Mục tiêu là **mỗi môi trường khớp với cấu hình đã được phê duyệt riêng cho nó**.

Ví dụ:

| Thuộc tính | Development | Staging | Production |
| --- | --- | --- | --- |
| Vhost | `/orders-dev` | `/orders-stg` | `/orders` |
| Queue type | Quorum để kiểm thử đường đi chính | Quorum | Quorum |
| DLX | `orders.dlx` | `orders.dlx` | `orders.dlx` |
| TTL | 10 phút | 1 giờ | 24 giờ theo yêu cầu nghiệp vụ |
| Quorum replicas | Theo tài nguyên lab được duyệt | 3 nếu cluster 3 node | Theo topology production |
| Retention/overflow | Giới hạn nhỏ, cho test | Gần production | Được review theo SLO/capacity |
| Quyền ứng dụng | User test riêng | User staging riêng | Least privilege, secret rotation |

Số replica quorum queue phải kiểm tra trên **queue đang chạy**; node count của cluster không tự bảo đảm replica count cho mọi queue.

## 5. Ví dụ desired definitions cho một vhost

Tập JSON dưới đây minh họa cấu hình tối thiểu của một luồng `orders.created`. Trong hệ thống thực, definitions có thể bao gồm users, permissions, parameters, policies và nhiều vhost khác.

```json
{
  "vhosts": [
    { "name": "/orders" }
  ],
  "exchanges": [
    {
      "name": "orders.events",
      "vhost": "/orders",
      "type": "topic",
      "durable": true,
      "auto_delete": false,
      "internal": false,
      "arguments": {}
    },
    {
      "name": "orders.dlx",
      "vhost": "/orders",
      "type": "direct",
      "durable": true,
      "auto_delete": false,
      "internal": false,
      "arguments": {}
    }
  ],
  "queues": [
    {
      "name": "orders.created.q",
      "vhost": "/orders",
      "durable": true,
      "auto_delete": false,
      "arguments": { "x-queue-type": "quorum" }
    },
    {
      "name": "orders.created.dlq",
      "vhost": "/orders",
      "durable": true,
      "auto_delete": false,
      "arguments": { "x-queue-type": "quorum" }
    }
  ],
  "bindings": [
    {
      "vhost": "/orders",
      "source": "orders.events",
      "destination": "orders.created.q",
      "destination_type": "queue",
      "routing_key": "orders.created",
      "arguments": {}
    },
    {
      "vhost": "/orders",
      "source": "orders.dlx",
      "destination": "orders.created.dlq",
      "destination_type": "queue",
      "routing_key": "orders.failed",
      "arguments": {}
    }
  ],
  "policies": [
    {
      "vhost": "/orders",
      "name": "orders-work-ttl-dlx",
      "pattern": "^orders\\.created\\.q$",
      "apply-to": "queues",
      "definition": {
        "message-ttl": 600000,
        "dead-letter-exchange": "orders.dlx",
        "dead-letter-routing-key": "orders.failed"
      },
      "priority": 20
    }
  ]
}
```

**Lưu ý quan trọng:**

- Đây là **ví dụ phần cấu hình cần quản lý** chứ không phải bản export đầy đủ cho mọi phiên bản RabbitMQ. Công cụ import/definitions API có thể yêu cầu cấu trúc, field bổ sung hoặc metadata tương ứng. Trước khi dùng, validate theo schema/version broker mục tiêu.
- `x-queue-type=quorum` là **queue declaration argument**, không phải policy có thể tự đổi queue classic tồn tại thành quorum.
- TTL policy ở đây chỉ áp dụng đúng `orders.created.q`; DLQ không tự bị đặt TTL bởi pattern đó.
- `message-ttl=600000` là **mili giây** (10 phút). Nếu business cần 24 giờ, giá trị production sẽ khác và phải được duyệt.
- Queue bền vững và policy DLX **không tự bảo đảm xử lý đúng một lần**. Producer vẫn cần confirms/returns, consumer cần ACK và idempotency.
- Thay đổi TTL từ lớn xuống nhỏ có thể làm message tồn đọng nhanh chóng đủ điều kiện hết hạn; đó là thay đổi có tác động dữ liệu, không chỉ “thêm một dòng cấu hình”.

## 6. Phân biệt regular policy với operator policy

RabbitMQ cho phép policy áp dụng tới nhóm queue/exchange theo regex pattern. Đây là cách quan trọng để thay đổi hành vi mà không cần sửa trực tiếp từng producer.

Ví dụ lệnh điều chỉnh regular policy trên **vhost test**:

```bash
rabbitmqctl set_policy -p /orders-dev \
  orders-work-ttl-dlx \
  "^orders\\.created\\.q$" \
  '{"message-ttl":600000,"dead-letter-exchange":"orders.dlx","dead-letter-routing-key":"orders.failed"}' \
  --apply-to queues \
  --priority 20
```

Cú pháp `rabbitmqctl set_policy` và các cờ có thể thay đổi theo phiên bản CLI. Khi triển khai, xác minh `rabbitmqctl help set_policy` và đọc lại policy sau khi apply; không dùng lệnh minh họa trực tiếp trên production nếu chưa duyệt.

**Các yếu tố quyết định policy thực tế:**

- Regex `pattern`: queue/exchange nào match.
- `apply-to`: phạm vi đối tượng phù hợp.
- `priority`: chọn policy nào khi nhiều policy thường cùng match.
- `definition`: các key policy mà broker hỗ trợ.
- **Queue arguments** khi declare: nhiều key có mức ưu tiên hơn regular policies.
- **Operator policies**: giới hạn do nền tảng áp đặt, thường được dùng như guardrail; cách kết hợp với client arguments và regular policies phụ thuộc từng key.

### Vì sao cần review cả policy và queue arguments?

Giả sử desired policy đặt TTL 600000 ms, nhưng queue đã tồn tại với argument:

```json
{
  "x-message-ttl": 30000,
  "x-queue-type": "quorum"
}
```

Dù policy `message-ttl=600000` hoàn toàn giống Git, TTL có hiệu lực có thể vẫn là 30000 ms do queue argument ưu tiên. Một drift detector chỉ so `policies` sẽ báo “compliant” sai. Cần đọc queue arguments cùng những policy đang áp dụng, hoặc kiểm chứng effective behavior trong môi trường test.

**Operator policy không giống regular policy**: nhóm vận hành nền tảng có thể áp đặt giới hạn an toàn, và application team không nên tự sửa operator policy để “khắc phục drift” ngoài quyền sở hữu. Khi chính sách nền tảng và ứng dụng xung đột, báo rõ đội chịu trách nhiệm và đánh giá hệ quả.

## 7. Export definitions: lấy observed state từ broker

RabbitMQ có thể export definitions qua CLI hoặc Management HTTP API. Một ví dụ CLI trên broker test:

```bash
rabbitmqctl export_definitions /tmp/rabbitmq-observed.json
```

Với Management plugin được bật, endpoint thông dụng:

```text
GET /api/definitions
GET /api/definitions/{vhost}
```

Vhost trong URL phải percent-encode, ví dụ vhost `/orders` được encode theo quy tắc HTTP path segment. Quyền truy cập endpoint cần phù hợp; không để tài khoản ứng dụng production có quyền đọc toàn bộ definitions nếu không cần.

**Cảnh báo bảo mật:** bản export definitions có thể chứa user definitions, permission records, parameter có thông tin nhạy cảm hoặc password hashes. Không đẩy raw export lên repository, CI artifact công khai hay log chat. Hạn chế quyền truy cập, thời gian lưu, và tạo **bản chuẩn hóa đã loại phần nhạy cảm** trước khi dùng làm evidence.

### Definitions không phải sao lưu message

Export definitions ghi nhận metadata về vhost, queue, exchange, binding, user/policy... tùy phiên bản và scope. Nó **không chứa message payload đang nằm trong queues**, không thay thế backup database, snapshot disk, quorum replication hay kế hoạch khôi phục thảm họa. Import definitions cũng không “khôi phục hàng nghìn message đã mất”.

### Definitions không cho biết mọi trạng thái runtime

Để kiểm tra những thứ ngoài definitions, có thể cần:

- Thông tin version và plugin của broker.
- Effective node configuration (chỉ xem trong môi trường có quyền và bảo vệ secrets).
- Queue type/arguments/leader/membership hiện tại.
- Chính sách operator, client properties và runtime constraints.
- Permissions thực tế cho service accounts.
- Số consumer, alarms và tính sẵn sàng, vốn là dữ liệu quan sát chứ không phải desired topology.

Lệnh `rabbitmq-diagnostics environment` có thể cho biết effective configuration của node, nhưng **có nguy cơ lộ secret**; không đẩy output thô vào hệ thống log chung.

## 8. Chuẩn hóa observed JSON trước khi so sánh

Một bản definitions export có thể chứa metadata khác nhau theo phiên bản và thứ tự của các arrays thay đổi dù cấu hình logic như nhau. So sánh văn bản thô dễ phát sinh **false positive**.

Ví dụ hai binding tương đương có thứ tự khác nhau trong array:

```json
[
  {"source":"a","destination":"b","routing_key":"x"},
  {"source":"a","destination":"c","routing_key":"y"}
]
```

và

```json
[
  {"source":"a","destination":"c","routing_key":"y"},
  {"source":"a","destination":"b","routing_key":"x"}
]
```

Nếu chỉ dùng `diff` raw, có thể thấy hàng loạt dòng đổi dù không có thay đổi logic. Cần **canonicalization**: chọn field cần quản lý, sắp xếp arrays theo khóa ổn định, sắp xếp keys trong objects, chuẩn hóa kiểu dữ liệu được cho phép.

### Ví dụ jq minh họa chuẩn hóa definitions

```jq
{
  vhosts: (
    [(.vhosts // [])[] | {name}]
    | sort_by(.name)
  ),
  exchanges: (
    [(.exchanges // [])[] |
      {
        vhost, name, type, durable, auto_delete, internal,
        arguments: (.arguments // {})
      }
    ] | sort_by(.vhost, .name)
  ),
  queues: (
    [(.queues // [])[] |
      {
        vhost, name, durable, auto_delete,
        arguments: (.arguments // {})
      }
    ] | sort_by(.vhost, .name)
  ),
  bindings: (
    [(.bindings // [])[] |
      {
        vhost, source, destination, destination_type, routing_key,
        arguments: (.arguments // {})
      }
    ] | sort_by(.vhost, .source, .destination,
                .destination_type, .routing_key)
  ),
  policies: (
    [(.policies // [])[] |
      {
        vhost, name, pattern, priority,
        apply_to: (.["apply-to"] // .apply_to),
        definition: (.definition // {})
      }
    ] | sort_by(.vhost, .name)
  )
}
```

Nếu lưu jq filter thành `normalize-definitions.jq`, có thể sử dụng:

```bash
jq -S -f normalize-definitions.jq desired-definitions.json > desired.normalized.json
jq -S -f normalize-definitions.jq observed-definitions.json > observed.normalized.json
diff -u desired.normalized.json observed.normalized.json
```

Đây là quy trình minh họa; trong CI production nên lưu observed export ở **đường dẫn bảo mật tạm thời**, không phải workspace công khai, và xóa khi không còn cần. Bộ filter trên chỉ so vhosts, exchanges, queues, bindings, regular policies theo ví dụ; nó **không bao phủ** users, permissions, parameters, operator policies hay node config. Nếu các thành phần đó nằm trong phạm vi quản lý, cần bộ filter/validator riêng.

### Chọn khóa định danh đúng

| Tài nguyên | Khóa định danh logic cho diff |
| --- | --- |
| Virtual host | `name` |
| Exchange | `vhost + name` |
| Queue | `vhost + name` |
| Binding | `vhost + source + destination + destination_type + routing_key + arguments` |
| Regular policy | `vhost + name`, sau đó so pattern/apply-to/priority/definition |
| Permission | `vhost + user`, so configure/write/read |
| Operator policy | `vhost + name`, so pattern/apply-to/priority/definition |

Với binding, `arguments` cũng là một phần identity/equivalence. Nếu dùng `sort_by` mà không tính arguments trong khóa sắp xếp, vẫn có thể phát sinh đổi thứ tự cho hai binding giống nhau ở các field còn lại. Bộ so sánh production nên canonicalize `arguments` rồi dùng chuỗi canonical của nó như khóa sắp xếp bổ sung.

### Không chuẩn hóa quá mức

Không được bỏ hoặc gộp một cách mù quáng những field quan trọng:

- `queue arguments`: `x-queue-type`, TTL, DLX, quorum-related settings.
- `durable`, `auto_delete` của queue và exchange.
- `routing_key` và binding arguments.
- Policy `pattern`, `priority` và `definition`.
- Virtual host name và quyền ứng dụng.
- Các key có semantics khác nhau giữa các phiên bản broker.

Nếu loại bỏ một field để giảm “noise”, cần ghi rõ **vì sao field đó không nằm trong contract**. Một report chỉ có giá trị khi người duyệt biết chính xác những gì đã được/không được so sánh.

## 9. Drift trong cùng môi trường và khác biệt giữa môi trường

Có **hai phép so sánh khác nhau**:

1. **Desired-vs-observed trong một môi trường:** kiểm tra production có khớp `environments/prod` trong Git hay không.
2. **Cross-environment comparison:** xem staging và production khác nhau ở các yếu tố nào, và những khác biệt đó đã được cho phép hay chưa.

Không nên so nguyên JSON giữa staging và production rồi báo drift chỉ vì vhost hoặc TTL được thiết kế khác. Phải so **logical resources** sau khi áp dụng mapping môi trường rõ ràng, nhưng vẫn đối chiếu **tên vhost thật** với desired state của môi trường.

Ví dụ phát hiện:

| Thuộc tính | Desired staging | Observed staging | Kết luận |
| --- | --- | --- | --- |
| Queue type | `quorum` | `quorum` | Khớp |
| Policy TTL | `3600000` | `3600000` | Khớp |
| Dead-letter exchange | `orders.dlx` | `orders.legacy.dlx` | **Drift** |
| Queue `orders.old.q` | Không có | Có 7.000 message | Resource thừa; **không tự xóa** |
| Exchange type | `topic` | `direct` | Khác immutable; cần migration |
| Permissions | Read/write theo ứng dụng | User được thêm `configure=.*` | **Drift bảo mật** |

Với cross-env, một TTL staging 1 giờ và production 24 giờ có thể là **khác biệt hợp lệ** nếu được ghi trong overlays. Nếu production đột ngột giảm xuống 10 phút ngoài Git, đó mới là drift cần điều tra.

## 10. Từ diff thành báo cáo có hành động

Một drift detector hữu ích không chỉ trả “hai file khác nhau”. Nó cần chỉ ra **tài nguyên, trường, mức độ và remediation**.

Ví dụ output minh họa:

```text
ENV=production
CONFIG_COMMIT=7c5f9e2
OBSERVED_AT=2026-11-28T08:00:00Z

CRITICAL:
  /orders queues/orders.created.q
  expected.arguments.x-queue-type = quorum
  actual.arguments.x-queue-type   = classic
  ACTION = migration required; do not redeclare in place

HIGH:
  /orders policies/orders-work-ttl-dlx
  expected.definition.dead-letter-exchange = orders.dlx
  actual.definition.dead-letter-exchange   = orders.legacy.dlx
  ACTION = review routing and DLQ before policy change

REVIEW:
  /orders queues/orders.old.q
  desired = absent
  actual  = exists; contains backlog
  ACTION = assess ownership/retention; no auto-delete
```

Mẫu này thể hiện **cách ghi report**, không phải output thực của RabbitMQ CLI.

### Gợi ý mức độ drift

| Loại | Mức độ tham khảo | Hành động |
| --- | --- | --- |
| Queue type không đúng, DLX route sai, permission mở rộng | High/Critical | Chặn deployment rủi ro, điều tra ngay |
| TTL/overflow/delivery limit khác contract | High | Đánh giá mất message và retry trước khi sửa |
| Missing binding/queue | High | Xác minh topology và producer returns |
| Resource thừa nhưng còn message | Review | Xác định owner và migration trước khi xóa |
| Metadata runtime hoặc thứ tự array thay đổi | Ignore | Không đưa vào diff chính |
| Label/naming lệch không ảnh hưởng hành vi | Low/Review | Sửa theo lịch và phạm vi ownership |

Mức độ nên phụ thuộc **nghiệp vụ và SLO**. Một queue chỉ dùng cho cache có TTL lệch có thể ít nghiêm trọng hơn queue giao dịch tiền.

## 11. CI/CD và GitOps: đưa cấu hình qua quy trình review

```mermaid
flowchart LR
    DEV[Change in Git] --> PR[Pull request + review]
    PR --> V[Schema / syntax / security validation]
    V --> S[Apply to isolated test broker]
    S --> T[Smoke tests and invariant checks]
    T --> ST[Deploy staging]
    ST --> GD{Approval gate}
    GD -->|Approve| PROD[Deploy production]
    PROD --> OBS[Export observed + compare]
    OBS --> AUD[Audit commit / result]
    OBS -->|Drift| ALERT[Alert / reconcile PR]
```

Một pipeline có thể gồm:

1. **Pull request:** diff cho từng exchange, queue, binding, policy và node config; nêu chủ sở hữu, tính tương thích và blast radius.
2. **Lint/schema:** JSON/YAML hợp lệ, không chứa secrets, regex policy hợp lệ, resource names tuân convention.
3. **Semantic checks:** bindings dẫn đến đúng queue, DLX tồn tại, DLQ có binding phù hợp, queue type đúng, retention không vượt guardrail.
4. **Integration test:** import/provision vào một broker test cô lập, gửi/nhận qua Java hoặc Spring AMQP.
5. **Staging:** áp dụng thay đổi, đo producer returns, confirms, consumer ACK, retry/DLQ.
6. **Production gate:** review tác động dữ liệu, giờ triển khai, plan rollback và người chịu trách nhiệm.
7. **Apply:** triển khai bằng automation có log, hạn chế quyền và kiểm tra kết quả API.
8. **Post-deploy:** export observed state, normalize/diff, xác minh các invariants đang chạy.
9. **Audit:** ghi Git commit SHA, người duyệt, thời gian apply, môi trường và kết quả.

**Không đồng nghĩa GitOps với chạy `rabbitmqctl import_definitions` rồi coi là đồng bộ hoàn toàn.** Import definitions có thể tạo/cập nhật một số tài nguyên, nhưng **không phải công cụ reconciliation tổng quát có khả năng xóa mọi resource thừa, sửa mọi thuộc tính immutable và phục hồi message**. Phải xác định rõ semantics của version RabbitMQ/công cụ triển khai và có migration plan cho thay đổi đặc biệt.

### Dry-run và ý nghĩa của “plan”

Nếu công cụ hiện tại không có dry-run thật, pipeline có thể:

- So sánh manifest mong muốn với observed state (read-only).
- Tạo **change plan**: create/update/review/delete proposal.
- Validate plan trên broker test tương thích.
- Yêu cầu người duyệt chấp thuận các thay đổi destructive.
- Áp dụng chỉ khi precondition về commit/version và observed state vẫn còn đúng.

Một “dry-run” chỉ in lệnh ra log không chứng minh lệnh sẽ thành công trên broker; cần thêm integration test và post-apply verification.

## 12. Những thay đổi không nên tự động áp dụng

RabbitMQ có cả thuộc tính dễ đổi (ví dụ nhiều policy values) và thuộc tính **không thể sửa in-place một cách an toàn**.

| Thay đổi | Có thể làm trực tiếp? | Cách xử lý đúng |
| --- | --- | --- |
| Thêm binding mới | Thường có, nếu exchange/queue tồn tại | Apply, smoke-test routing, rollback binding nếu an toàn |
| Chỉnh regular policy `message-ttl` | Có thể cập nhật động | Đánh giá tác động lên backlog hiện có |
| Thay pattern/priority policy | Có thể cập nhật | Liệt kê queue bị ảnh hưởng trước và sau |
| Chỉnh queue type classic ↔ quorum | **Không** qua redeclare bình thường | Queue mới, migration/dual routing, cutover |
| Thay một số queue declaration arguments | Nhiều argument **immutable** khi queue đã tồn tại | Tạo tài nguyên mới hoặc procedure chuyên biệt |
| Xóa queue có message | **Destructive** | Drain/backup theo chính sách, explicit approval |
| Xóa exchange còn publisher đang dùng | Dễ gây unroutable/errors | Chuyển producer/bindings trước |
| Thu hẹp permissions | Có thể thay đổi động | Kiểm tra clients/services đang phụ thuộc |
| Thay TLS listeners/cluster settings | Tùy setting cần restart/rolling change | Phối hợp platform/operator và kế hoạch HA |

### Tại sao “tự sửa drift” có thể gây mất dữ liệu?

Giả sử observed queue là classic trong khi Git yêu cầu quorum. Một reconciler non-guarded có thể:

1. Xóa queue classic.
2. Tạo queue quorum cùng tên.
3. Báo “drift fixed”.

Nếu queue cũ còn 100.000 message, bước xóa có thể làm **mất toàn bộ backlog**. Đây là lý do mỗi tài nguyên cần class rủi ro; **không auto-delete, không auto-recreate** chỉ để khớp JSON.

### Migration queue mẫu

1. Tạo `orders.created.v2.q` với queue type/cấu hình mới.
2. Thiết kế routing/dual publish có kiểm soát hoặc kế hoạch chuyển luồng đảm bảo tránh mất và lặp.
3. Cho consumer có idempotency key ổn định; đo cả queue cũ và queue mới.
4. Drain message cũ theo kế hoạch và đối soát event IDs/business effects.
5. Chuyển binding/publisher/consumer sang tài nguyên mới.
6. Chỉ xóa queue cũ sau khi thỏa retention, rollback window và approval.

Đây là một kế hoạch tổng quát; tùy SLA, topology và khả năng downtime mà lựa chọn chiến lược cutover phù hợp. **Không** có một lệnh redeclare nào tự chuyển toàn bộ message giữa hai queue type.

## 13. Rollout policy an toàn trong production

Đối với policy có thể thay đổi động, vẫn cần rollout để giảm blast radius.

**Tình huống:** giảm `message-ttl` từ 24 giờ xuống 1 giờ.

Quy trình khuyến nghị:

1. Đánh giá tuổi các message hiện có, backlog và tác động tới SLA.
2. Xác định queue nào match pattern trước khi áp dụng; kiểm tra cả operator policies và queue arguments.
3. Test policy mới với workload/TTL tương tự trên broker test.
4. Áp dụng staging, đo expired/dead-letter rate và DLQ.
5. Lên lịch production trong change window phù hợp, có người theo dõi.
6. Sau apply, export policy, kiểm tra effective TTL và số message đổi trạng thái.
7. Nếu có sự cố, rollback policy **không có nghĩa khôi phục được message đã hết hạn hoặc đã bị loại**.

```mermaid
flowchart TD
    A[Review policy diff] --> B[Inspect affected queues]
    B --> C[Test in staging]
    C --> D[Approve production rollout]
    D --> E[Apply policy]
    E --> F[Observe effective state and metrics]
    F --> G{Safe?}
    G -->|Có| H[Record deployment]
    G -->|Không| I[Pause / rollback configuration]
    I --> J[Reconcile data consequences separately]
```

### Rollback cấu hình không đồng nghĩa rollback dữ liệu

Một số ví dụ:

- Xóa một binding rồi tạo lại: những message publish trong khoảng binding thiếu **có thể đã bị return/drop**; tạo lại binding không tự phát lại chúng.
- Hạ message TTL rồi rollback: message đã expire không tự trở lại.
- Sửa dead-letter exchange rồi rollback: những message đã đi vào route sai cần tìm/đối soát riêng.
- Thay quyền ứng dụng gây từ chối publish: producer có thể có attempt `IN_DOUBT`, cần confirms/outbox để retry có kiểm soát.
- Xóa queue rồi tạo lại: message cũ **không hồi sinh**.

Cần theo dõi **data correctness** cùng **config correctness**: Git rollback chỉ thay desired state, không tự đảo ngược side effects của broker.

## 14. Spring AMQP và vấn đề “hai nguồn sự thật”

Một ứng dụng Spring Boot thường có thể tự declare topology qua các Spring beans:

```java
@Configuration
public class OrderTopology {

    @Bean
    public TopicExchange orderExchange() {
        return new TopicExchange("orders.events", true, false);
    }

    @Bean
    public Queue orderQueue() {
        return QueueBuilder.durable("orders.created.q")
                .withArgument("x-queue-type", "quorum")
                .build();
    }

    @Bean
    public Binding orderBinding(Queue orderQueue,
                                TopicExchange orderExchange) {
        return BindingBuilder.bind(orderQueue)
                .to(orderExchange)
                .with("orders.created");
    }
}
```

Tương ứng với các import `org.springframework.amqp.core.*`, `org.springframework.context.annotation.*`. Khi `RabbitAdmin` auto-declaration hoạt động, ứng dụng có thể khai báo các tài nguyên này lúc kết nối broker.

Nếu cùng một queue cũng được quản lý bằng definitions/GitOps:

- **Khớp**: có thể hoạt động, nhưng cần quy định owner của giá trị và thứ tự triển khai.
- **Khác durable/type/arguments**: có thể nhận `PRECONDITION_FAILED` khi declare, ảnh hưởng listener startup và recovery.
- **Ứng dụng khai báo arguments cứng** nhưng GitOps thay policy: effective behavior cần kiểm tra precedence; policy có thể không đạt ý định.

### Ba mô hình ownership phổ biến

| Mô hình | Ai sở hữu topology? | Ưu điểm | Rủi ro |
| --- | --- | --- | --- |
| App-owned | Các `@Bean Queue/Exchange/Binding` và `RabbitAdmin` | Dev deploy cùng topology | Dễ khác nhau khi nhiều app cùng declare |
| Platform-owned | Definitions/operator/GitOps apply trước | Review tập trung, triển khai có kiểm soát | App phải phụ thuộc topology đã sẵn sàng |
| Shared contract | App khai báo topology bất biến; platform sở hữu policies/permissions | Tách trách nhiệm | Cần quy ước không ghi đè lẫn nhau |

Một mô hình rõ ràng sẽ quy định:

1. Exchange/queue/binding do ai create/update/delete?
2. Queue arguments nào được đặt trong code, policy nào do platform quản lý?
3. Khi thay đổi có migration, app deploy trước hay broker apply trước?
4. Nếu drift phát hiện từ app tự declare, xử lý bằng code change hay platform change?
5. Ai phê duyệt thay đổi chính sách retention, DLX, quorum, permissions?

**Không tắt auto-declaration một cách tùy tiện** nếu ứng dụng đang dựa vào nó để tạo queue. Khi chuyển sang platform-owned topology, phải có bước provision trước startup và health check xác nhận tài nguyên tồn tại. Cấu hình Spring `spring.rabbitmq.dynamic=false` liên quan đến auto-configuration của `AmqpAdmin`; cách sử dụng cụ thể tùy phiên bản Boot, cần kiểm tra factory và các bean custom trong project.

## 15. Secrets, quyền và audit trail

Cấu hình có phiên bản rất dễ trở thành kênh lộ bí mật nếu xử lý tùy tiện.

**Không commit:**

- Plaintext password của RabbitMQ, tài khoản quản trị hay service account.
- Erlang cookie và secret dùng để kết nối cluster.
- Private keys/TLS certificates chứa private key.
- Credentials của LDAP/OAuth backend, plugin parameters nhạy cảm.
- Raw exported definitions chứa password hashes hoặc credential-bearing parameters mà chưa kiểm soát.

Nên dùng secret manager/CI secrets/Kubernetes Secrets với chính sách truy cập phù hợp. Trong Git chỉ lưu **tham chiếu bí mật**, schema yêu cầu và quyền truy cập mong muốn; secret thực được inject khi deploy. Vẫn cần quản lý rotation và audit khi một secret thay đổi mà Git file không đổi.

### Phân tách quyền

- Credential để **observe drift**: read-only/monitoring tối thiểu đủ xem tài nguyên thuộc phạm vi quản lý.
- Credential để **apply topology/policy**: quyền tạo/cập nhật đúng vhost được cấp, không mặc định là superuser toàn cluster.
- Credential để **tạo vhost/user/operator policy**: admin chuyên biệt, không cấp cho ứng dụng tiêu thụ message.
- Credential của **producer/consumer**: chỉ những configure/write/read quyền cần thiết theo vhost và naming pattern.

Với ứng dụng Spring, không nên dùng `guest/guest` cho production; cần user và vhost riêng, TLS nếu yêu cầu, chính sách rotate. RabbitMQ permissions là chính sách bảo mật, vì vậy drift mở rộng quyền cần được đánh giá như thay đổi security, không chỉ config.

### Audit một lần triển khai

Một deployment record tối thiểu:

```text
environment: production
git_commit: 7c5f9e2
change_request: CHG-2049
approved_by: platform-owner / service-owner
applied_at: 2026-11-28T08:00:00Z
broker_version: recorded-from-cluster
desired_manifest_digest: sha256:...
observed_digest_before: sha256:...
observed_digest_after: sha256:...
validation: passed
data_impact: reviewed
rollback_reference: CHG-2049-rollback
```

Các giá trị trên chỉ để minh họa cấu trúc audit, không phải record thực tế. Nếu lưu snapshot observed, phải bảo đảm đã loại bí mật và metadata không cần thiết.

## 16. Kiểm thử cấu hình như một thành phần sản phẩm

Một cấu hình mới **không được coi hoàn tất chỉ vì import thành công**. Cần kiểm thử semantics thực.

### Unit/static validation

- JSON parse thành công và schema hợp lệ.
- Mỗi queue/exchange có tên duy nhất trong vhost tương ứng.
- Binding tham chiếu exchange và destination đã khai báo.
- DLX tồn tại và có DLQ/binding theo routing key mong muốn.
- Policy regex và apply-to không match ngoài phạm vi dự định.
- Queue type, TTL, retention, delivery-limit phù hợp business contract.
- Không có secret plaintext hoặc account admin ngoài danh sách được phép.

### Integration test trên RabbitMQ thật

Dùng broker test riêng (Testcontainers hoặc cluster lab phù hợp) để provision desired topology:

1. Áp dụng definitions/policies.
2. Tạo producer Java hoặc `RabbitTemplate` publish payload với message ID.
3. Kiểm tra message route tới queue đúng.
4. Cố ý gửi routing key không có binding với `mandatory=true`, xác minh returned message.
5. Cho consumer xử lý thành công, kiểm tra ACK sau business commit.
6. Tạo lỗi dữ liệu và reject không requeue, kiểm tra DLQ.
7. Với TTL/delivery-limit, kiểm tra sau thời gian hợp lý bằng eventually assertions, không dùng sleep cứng.
8. Export trạng thái test, normalize và so desired; không còn drift ngoài danh sách allowed.
9. Với quorum queue/cụm, chỉ tuyên bố HA nếu đã xác minh đủ replicas và fault test trên cluster thật.

### Kiểm thử drift detector

Tạo các lỗi có chủ đích trên broker test:

| Biến đổi | Kỳ vọng detector |
| --- | --- |
| Xóa một binding của test | Báo missing binding |
| Đổi policy TTL 600000 → 30000 | Báo value drift và tác động retention |
| Đổi priority policy | Báo khác priority |
| Tạo queue thừa | Báo extra resource, **không auto-delete** |
| Thêm permission ngoài desired | Báo security drift nếu quyền nằm trong scope |
| Đổi thứ tự các phần tử JSON khi export | **Không** báo drift giả |
| Thêm runtime field không thuộc contract | Bỏ qua có ghi nhận |
| Thay queue argument `x-queue-type` trong desired | Báo migration-required nếu actual không khớp |

Một detector tốt phải có **kiểm thử âm tính**: hai trạng thái logic tương đương không tạo cảnh báo. Ngược lại, không nên “giảm false alarm” bằng cách bỏ hết queue arguments hoặc policies có tác động nghiệp vụ.

## 17. Hệ thống giám sát drift và thông báo

Drift detection chỉ có ích khi có vòng xử lý tiếp theo. Có thể chạy:

- Sau mỗi lần triển khai config.
- Trước hoặc sau triển khai một release ứng dụng quan trọng.
- Định kỳ qua CI/scheduler/platform controller.
- Khi phát hiện hoạt động quản trị ngoài change window.
- Sau recovery/restore broker để chắc chắn topology không quay về trạng thái cũ.

Các metric/report gợi ý:

| Chỉ số | Ý nghĩa |
| --- | --- |
| `rabbitmq_config_drift_resources` | Số tài nguyên lệch desired state |
| `rabbitmq_config_drift_critical` | Drift có nguy cơ làm mất message hoặc sai routing/quyền |
| `rabbitmq_config_last_verified_timestamp` | Lần cuối đối soát thành công |
| `rabbitmq_config_apply_failures_total` | Số lần apply không thành công |
| `rabbitmq_config_policy_change_total` | Thay đổi policies đã được ghi nhận |
| `rabbitmq_config_unmanaged_resources` | Tài nguyên không có owner/desired record |
| `rabbitmq_config_secret_exposure_findings` | Phát hiện secret trong artifacts/configs |

Đây là **tên metric minh họa**, không phải metric RabbitMQ mặc định. Nếu dùng Prometheus/Grafana, instrument từ reconciliation controller và tránh gắn tên queue/vhost vào label theo cách làm cardinality bùng nổ.

### Khi phát hiện drift cần làm gì?

```mermaid
flowchart TD
    D[Drift detected] --> O{Known owner / approved exception?}
    O -->|Có| E[Validate expiry and document]
    O -->|Không| I[Investigate who/when/why]
    E --> R{Change safe to reconcile?}
    I --> R
    R -->|Non-destructive| P[PR / approved automation]
    R -->|Potential data impact| M[Migration / change window]
    P --> V[Post-change verify]
    M --> V
    V --> A[Close alert and audit]
```

Không nên tạo một bot tự động xóa mọi queue không nằm trong Git. Một queue “thừa” có thể là tạm thời hợp lệ, queue do ứng dụng khác sở hữu hoặc queue chứa backlog quan trọng. Phải có policy phân loại scope/owner và **explicit approval** cho thao tác destructive.

## 18. Break-glass: thay đổi khẩn cấp nhưng vẫn giữ dấu vết

Đôi khi production sự cố và operator cần sửa policy ngay trên broker trước khi quy trình PR thông thường hoàn tất. Đây là tình huống **break-glass change**, không phải lý do bỏ versioning.

Một quy trình tối thiểu:

1. Ghi incident ID, người thực hiện, lý do và thời điểm bắt đầu.
2. Chụp/sao lưu **phần cấu hình liên quan** một cách an toàn (không phát tán secrets).
3. Đánh giá rủi ro message loss, đặc biệt TTL, overflow, DLX và policy priority.
4. Apply thay đổi ở vhost/tài nguyên mục tiêu, không sửa rộng hơn cần thiết.
5. Theo dõi confirm/return/ACK, DLQ và backlog; rollback nếu gây tác động xấu.
6. Tạo PR cập nhật desired state hoặc PR hoàn nguyên thay đổi khẩn cấp.
7. Đánh dấu exception có **thời hạn**; khi hết hạn, reconciliation quay về bình thường.
8. Rà soát sau sự cố: vì sao cần sửa tay, có thể đưa vào runbook/automation không?

Điều cần tránh là **silent drift kéo dài**: observed state đã đổi nhưng Git vẫn là cấu hình cũ, lần deploy sau có thể ghi đè trở lại và tái tạo sự cố.

## 19. Tình huống thực hành: từ Git tới phát hiện drift

**Bối cảnh:** dịch vụ `order-service` dùng RabbitMQ exchange `orders.events`, work queue `orders.created.q` và DLQ. Ba môi trường dev, staging, production được khai báo bằng manifest riêng.

### Phần A — Tạo desired state

1. Chọn một vhost thử nghiệm, ví dụ `/orders-dev`.
2. Tạo manifest mô tả topic exchange, quorum queue, DLX, DLQ và các binding.
3. Đặt policy `orders-work-ttl-dlx` chỉ áp dụng cho work queue qua regex neo đầu/cuối.
4. Lưu manifest vào Git với commit SHA và mô tả owner.
5. Định nghĩa overlay staging/prod; ghi rõ khác biệt TTL/replica/capacity hợp lệ.

### Phần B — Provision trong môi trường test

1. Chạy RabbitMQ test broker hoặc cluster lab có quyền riêng.
2. Apply manifest bằng công cụ provisioning phù hợp phiên bản.
3. Xác minh queue type/arguments, binding, policy priority và DLX.
4. Publish event `evt-100` và kiểm tra route tới work queue.
5. Reject một message test với `requeue=false` và xác minh DLQ nhận message nếu đã có DLX hợp lệ.

### Phần C — Cố tình tạo drift

1. Đổi TTL policy trên broker test mà **không đổi Git**.
2. Xóa một binding của test.
3. Tạo một queue tên `orders.unmanaged.q` có vài message test.
4. Export observed definitions và chuẩn hóa.
5. So với desired state cho **cùng vhost/môi trường**.
6. Viết report: resource, field, expected, actual, severity, owner và remediation.

### Phần D — Phân loại và sửa an toàn

1. Với missing binding, đề xuất apply lại sau khi xác minh không ảnh hưởng ngoài scope.
2. Với TTL drift, đánh giá tác động message đã hết hạn trước khi rollback policy.
3. Với queue thừa đang chứa message, **không delete tự động**; xác định owner và retention.
4. Xác minh không còn drift sau thay đổi và ghi audit commit/time.
5. Tái chạy integration test publish/consume/reject/DLQ.

### Phần E — Tương tác Spring AMQP

1. Tạo `@Bean Queue` với type classic trong một ứng dụng test trong khi broker đã có queue quorum cùng tên.
2. Quan sát lỗi declare tương thích và giải thích `PRECONDITION_FAILED`.
3. Điều chỉnh ownership: hoặc thống nhất code và manifest, hoặc để platform quản lý topology và ứng dụng chỉ kết nối.
4. Kiểm tra một policy TTL có bị queue argument `x-message-ttl` override không.
5. Viết lại runbook để release sau không lặp xung đột.

### Tiêu chí hoàn thành

- Mỗi môi trường có desired state có phiên bản và owner.
- Có quy trình export/normalize/diff mà không làm lộ secret.
- Phát hiện đúng missing binding, policy value drift, queue thừa và incompatible queue type.
- Không báo drift giả do thứ tự JSON/runtime fields.
- Không xóa queue đang có message chỉ để khớp manifest.
- Có test và audit sau apply; phân biệt rollback cấu hình với tác động dữ liệu không thể đảo ngược.

## 20. Những lỗi thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Lưu một bản export production làm desired state mà không review | Drift bị hợp thức hóa vô tình | Git PR, review semantic, secret hygiene |
| Chỉ version control `rabbitmq.conf` | Thiếu topology/policy/permissions | Quản lý từng tầng cấu hình |
| Chỉ version control definitions | Bỏ sót node config/plugins/TLS | Quản lý deployment settings riêng |
| So sánh raw JSON như chuỗi | False positive do thứ tự/metadata | Canonicalize keys, arrays và schema |
| Bỏ queue arguments khỏi diff | Không phát hiện khác queue type/TTL/DLX | Chọn field đúng semantic |
| So staging trực tiếp với prod | Báo sai drift do vhost/TTL khác hợp lệ | Diff từng env với desired; cross-env qua mapping được duyệt |
| Thấy policy đúng rồi kết luận TTL đúng | Queue arguments/operator policy có thể tác động | Kiểm tra precedence/effective state |
| Auto-delete queue không có trong Git | Có thể mất backlog | Phân loại extra resource và approval |
| Dùng redeclare để đổi classic → quorum | `PRECONDITION_FAILED` hoặc migration thất bại | Queue mới và cutover plan |
| Import definitions và coi là reconcile hoàn chỉnh | Stale resources và immutable mismatch còn lại | Plan, apply, post-verify, migration |
| Thay TTL mà không đánh giá backlog | Message hết hạn bất ngờ | Impact analysis, stage, canary, monitor |
| Rollback policy và nghĩ message quay lại | Message đã discard không phục hồi | Reconciliation dữ liệu/outbox |
| Commit raw definitions chứa password hash | Lộ dữ liệu nhạy cảm | Sanitize, least privilege, bảo vệ artifacts |
| Spring app và GitOps cùng sửa queue | Xung đột khai báo | Quy ước ownership và thứ tự rollout |
| Chỉ so manifest, không smoke-test routing | Cấu hình đúng hình thức nhưng sai nghiệp vụ | Publish/receive/DLQ integration tests |
| Không ghi nhận break-glass | Git và broker khác mãi về sau | Incident ID, PR follow-up, exception expiry |
| Gọi tất cả drift là critical | Cảnh báo nhiễu, khó ưu tiên | Severity theo tác động nghiệp vụ |

## 21. Câu hỏi tự kiểm tra

1. `rabbitmq.conf` và RabbitMQ definitions khác nhau ở điểm nào?
2. Vì sao export definitions không thể thay thế backup message data?
3. Nêu bốn loại configuration drift thường gặp.
4. Khi so sánh observed state, vì sao phải sort arrays và chọn fields có chủ đích?
5. Tại sao không nên bỏ queue `arguments` khỏi phép diff?
6. Vì sao development và production không cần có TTL giống hệt nhau?
7. Regular policy, operator policy và client-provided queue arguments có quan hệ thế nào?
8. Nếu policy TTL là 1 giờ nhưng queue argument là 30 giây, cần kiểm tra điều gì?
9. Có thể đổi queue type classic sang quorum bằng import definitions hoặc redeclare không?
10. Tại sao queue “thừa” nhưng còn nhiều message không nên bị xóa tự động?
11. Spring `RabbitAdmin` và công cụ GitOps có thể xung đột thế nào?
12. Tại sao rollback TTL policy không khôi phục message đã hết hạn?
13. Publisher confirms và consumer acknowledgements giúp kiểm thử config routing ở những bước nào?
14. Những dữ liệu nhạy cảm nào có thể xuất hiện trong definitions export?
15. Khi nào cần dùng quy trình break-glass và làm gì sau khi sự cố kết thúc?
16. Vì sao phải có integration test và post-apply drift check dù diff trong PR đã hợp lệ?
17. Một Git commit SHA trong audit trail giúp ích gì cho kiểm chứng triển khai?
18. Drift detector nên xử lý thế nào với tài nguyên runtime được tạo hợp lệ?

## 22. Ghi nhớ

**Lưu cấu hình có phiên bản** giúp biến các thay đổi RabbitMQ thành quyết định có thể xem lại, kiểm thử và truy vết. **Drift detection** xác minh broker và ứng dụng đang chạy có khớp trạng thái mong muốn của **chính môi trường đó** hay không; nó không có nghĩa ép mọi môi trường phải giống nhau.

Để làm đúng, hãy quản lý **node config, topology, policies, permissions và client settings theo ownership**, export observed state an toàn, canonicalize JSON và phân loại drift theo tác động. Hiểu thứ tự ưu tiên giữa queue arguments, policies và operator policies; không xem import definitions như công cụ tự sửa mọi thuộc tính. Thay đổi queue type, xóa queue hoặc giảm TTL cần migration/impact review thay vì reconcile mù quáng.

Trong hệ thống RabbitMQ kết hợp Java/Spring AMQP, quy trình tin cậy là **Git PR → validate → integration test → stage → approve → apply → export/verify → audit**. Dù cấu hình đã đúng, vẫn phải dùng publisher confirms, consumer ACK, retry/DLQ và idempotency theo yêu cầu nghiệp vụ để kiểm soát rủi ro dữ liệu trong thời gian thay đổi.

## Tài liệu tham khảo

- [RabbitMQ — Definitions and Schema](https://www.rabbitmq.com/docs/definitions)
- [RabbitMQ — Configuration](https://www.rabbitmq.com/docs/configure)
- [RabbitMQ — Parameters and Policies](https://www.rabbitmq.com/docs/parameters)
- [RabbitMQ — Access Control](https://www.rabbitmq.com/docs/access-control)
- [RabbitMQ — Virtual Hosts](https://www.rabbitmq.com/docs/vhosts)
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Management HTTP API](https://www.rabbitmq.com/docs/management)
- [Spring AMQP — RabbitAdmin and Configuring Broker](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/admin.html)
- [Spring Boot — RabbitMQ](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
