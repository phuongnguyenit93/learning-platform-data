# Đưa cấu hình, definitions và secrets qua quy trình triển khai

> **Chương:** Triển khai  
> **Phạm vi:** RabbitMQ triển khai trên VM/container/Kubernetes, phục vụ hệ thống messaging bất đồng bộ bằng Java hoặc Spring AMQP. Tài liệu hướng dẫn vận hành ba nhóm artifact **cấu hình broker**, **definitions/topology** và **secrets** thông qua CI/CD hoặc GitOps có kiểm soát, với trọng tâm là thứ tự khởi tạo, phân quyền, thay đổi có thể kiểm toán, tránh mất message và khả năng phục hồi.

## 1. Bài toán: cùng một repository nhưng ba loại dữ liệu khác nhau

Nhóm phát triển chuẩn bị đưa hệ thống đơn hàng từ staging lên production. Mọi thứ đều đã được khai báo thành tệp:

- `rabbitmq.conf` chỉ định AMQP listener, TLS, memory/disk watermark và đường dẫn definitions.
- `orders-definitions.json` chứa vhost, exchange, quorum queue, binding và policy.
- Một tệp YAML chứa mật khẩu ứng dụng, Erlang cookie và private key TLS.
- Pipeline CI/CD chạy lệnh import definitions ở mỗi lần deploy và restart đồng loạt các pod để “đồng bộ config”.

Cách làm này có nhiều lỗi tiềm ẩn. Nếu đặt secrets trong Git, ai đọc source có thể đọc credentials. Nếu import definitions với queue name trùng nhưng queue type khác, import không thể thay đổi một thuộc tính bất biến một cách an toàn. Nếu nhiều node cùng khởi động/import một definitions file lớn, cả cluster có thể thực hiện công việc trùng lặp. Nếu restart broker hàng loạt, quorum queue có thể mất majority. Nếu GitOps xóa một Queue CR, Topology Operator có thể **xóa queue thật** và những messages bên trong.

Vì vậy, “đưa cấu hình vào pipeline” không chỉ là thêm một lệnh `kubectl apply` hoặc `rabbitmqctl import_definitions`. Cần biết **artifact nào là nguồn sự thật**, **ai sở hữu đối tượng**, **cái gì được phép thay đổi tại runtime**, **thứ tự áp dụng**, và **làm sao rollback khi có dữ liệu thật**.

```mermaid
flowchart LR
    G[Git: reviewed non-secret config] --> CI[CI validate + policy gates]
    S[Secret manager] --> SR[Secret sync / injection]
    CI --> CD[CD / GitOps reconciliation]
    SR --> RB[Broker identity + TLS files]
    SR --> APP[App connection credentials]
    CD --> RB
    RB --> CL[Healthy RabbitMQ cluster]
    CD --> TOPO[Definitions / Topology Operator]
    CL --> TOPO
    TOPO --> Q[(Queues + exchanges + bindings)]
    APP --> P[Spring producer / consumer]
    P --> Q
    CL --> OBS[Metrics + checks]
    Q --> OBS
```

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Tách `rabbitmq.conf`/node configuration, RabbitMQ definitions và bí mật xác thực thành ba luồng triển khai khác nhau.
2. Chọn nguồn sự thật, owner và format thích hợp cho topology: definitions import, provisioner hoặc Messaging Topology Operator.
3. Giải thích boot-time import, post-boot import, merge semantics, đối tượng bất biến và rủi ro partial apply.
4. Thiết kế pipeline có bước validate, review, diff, deploy theo thứ tự, post-deploy verification và rollback.
5. Phân biệt identity của RabbitMQ nodes/Erlang cookie, AMQP users, management credentials và TLS certificates.
6. Triển khai/rotate secrets mà không đưa plaintext lên Git, logs, command line hoặc artifacts.
7. Nhận biết và phòng ngừa tình huống GitOps xóa queue đang chứa message.
8. Vận hành Java/Spring AMQP clients khi broker endpoints, credentials hoặc certificates được thay đổi.
9. Đo drift, quyền truy cập, queue semantics, producer confirms, consumer ACK và business outcomes sau rollout.
10. Xây dựng thử nghiệm negative/positive và checklist go-live cho pipeline RabbitMQ.

## 2. Ba nhóm artifact: config, definitions và secret

| Nhóm | Ví dụ | Chủ yếu kiểm soát | Thay đổi áp dụng bằng cách nào? |
| --- | --- | --- | --- |
| **Broker/node configuration** | `rabbitmq.conf`, `advanced.config`, plugin list, node naming | Listener, TLS paths, memory/disk alarms, clustering, logging | Nhiều thay đổi cần **restart từng node** |
| **Definitions/topology** | Vhosts, users, queues, exchanges, bindings, policies, runtime parameters | Cấu trúc messaging và một số hành vi runtime | Import, RabbitMQ HTTP/CLI hoặc Topology Operator; tùy resource |
| **Secrets/identities** | AMQP password, Erlang cookie, TLS private key, OAuth client secret | Xác thực và trust boundaries | Secret manager, injection, rotation có thứ tự |
| **Application configuration** | Spring `addresses`, `virtual-host`, confirms, listener concurrency | Cách producer/consumer làm việc với broker | Thường rollout ứng dụng hoặc dynamic config tùy thiết kế |
| **Operational artifacts** | Alert rules, Grafana dashboard, runbook, backup policy | Phát hiện, khôi phục và bảo vệ SLO | CI/CD riêng nhưng cùng versioned change |

Một thay đổi có thể chạm nhiều nhóm. Ví dụ bật AMQPS đòi cập nhật broker listener/certificate, certificate trust ở Spring Boot, network policy, health checks và có thể đổi endpoint. Không được coi đó là thay đổi **chỉ một tệp `rabbitmq.conf`**.

### Quy tắc về nguồn sự thật

- **Git:** chứa các định nghĩa phi bí mật đã review, phiên bản phần mềm, policies, cấu trúc topology, manifest tham chiếu secrets.
- **Secret manager:** giữ giá trị bí mật thật; Git chỉ chứa tên key/secret reference và policy truy cập.
- **RabbitMQ runtime:** nguồn quan sát **trạng thái thực tế** cần đối chiếu với desired state.
- **Business event ledger/outbox:** nguồn để xác nhận **dữ liệu đã được xử lý**, không nằm trong definitions.
- **CMDB/IaC inventory:** owner cluster/vhost/queue, failure domains, lifecycle và quyền phê duyệt.

Đừng đồng nhất “Git đang ghi như vậy” với “cluster đã áp dụng đúng”. Phải xác minh drift và trạng thái sau deploy.

## 3. Sơ đồ trách nhiệm giữa các nhóm

| Loại thay đổi | Người sở hữu | Người duyệt bổ sung | Bằng chứng |
| --- | --- | --- | --- |
| RabbitMQ image/Erlang version | Platform/SRE | Security/operations | Compatibility matrix và staging test |
| Node configs/cluster formation | Platform/SRE | Team vận hành cluster | Config review, quorum/failover proof |
| Vhost, queue/exchange/binding | Team tích hợp + platform | Consumer/producer owners | Contract + topology diff |
| TTL/DLX/overflow/quorum policies | Data owner + platform | SRE | Data-retention/replication impact |
| AMQP service-account permissions | App/platform | Security | Least-privilege review |
| TLS cert/server key | Platform/security | Security | Trust-chain + rotation test |
| Erlang cookie | Platform/security | Incident/change owner | Coordinated rotation runbook |
| Spring app credentials | App owner | IAM/security | Secret sync and reconnect test |
| Queue deletion/migration | Data owner | Platform + change approver | Backlog drain, reconciliation, rollback |
| Emergency manual action | On-call | Incident commander theo policy | Audit trail + drift reconciliation |

**Nguyên tắc một owner:** một queue hoặc policy không nên đồng thời chịu sự “sở hữu” từ Spring `RabbitAdmin`, definitions import tự động, một Terraform provider và Messaging Topology Operator. Nhiều controllers có thể liên tục sửa qua lại hoặc gây xung đột những thuộc tính bất biến.

## 4. Cấu trúc source đề xuất, không đưa secrets vào repository

Một layout **để minh họa cách tổ chức**, không phải yêu cầu tạo các file này trong nhiệm vụ hiện tại:

```text
infrastructure/
  rabbitmq/
    versions.lock                 # Broker/Erlang/operator versions
    clusters/
      dev/
        broker.conf               # Non-secret node settings
        topology.json             # Sanitized definitions
      staging/
        broker.conf
        topology.json
      production/
        broker.conf
        topology.json
    operator/
      cluster.yaml                # RabbitmqCluster desired state
      topology/                   # Queue/Exchange/Binding/Policy CRs
    policies/
      validation-rules.yml        # CI rules and safety gates
    monitoring/
      alerts.yml
      dashboard.json
    runbooks/
      topology-mismatch.md
      secret-rotation.md
      queue-migration.md

secret-manager/                     # Separate protected service, not Git files
  rabbitmq/prod/erlang-cookie
  rabbitmq/prod/tls/server-private-key
  rabbitmq/prod/users/orders-publisher
  rabbitmq/prod/users/orders-consumer
```

Không commit secret thật, kể cả đã base64. **Kubernetes Secret `data:` là encoding base64, không phải encryption.** Một file definitions export có `password_hash` cũng chứa dữ liệu nhạy cảm; chỉ lưu trong kho bảo vệ hoặc loại trường users khi không cần.

### Artifact manifest

Mỗi release nên ghi:

```yaml
release:
  id: orders-messaging-2026-11
  rabbitmq_version: "PINNED_AND_VERIFIED_VERSION"
  topology_revision: "git-commit-sha"
  secret_references:
    - "secret://rabbitmq/prod/orders-publisher"
    - "secret://rabbitmq/prod/tls"
  change_ticket: "CHG-EXAMPLE"
  owner: "platform-messaging"
```

Các giá trị trong ví dụ chỉ là nhãn minh họa; pipeline thật cần resolved versions, commit SHA và quyền truy cập được kiểm soát. Không ghi bản secret value vào release manifest.

## 5. Thứ tự phụ thuộc của một deployment an toàn

```mermaid
flowchart TD
    A[Review SLO, compatibility, ownership] --> B[Provision storage/DNS/network and secret references]
    B --> C[Deliver Erlang cookie + TLS material]
    C --> D[Deploy broker configuration and nodes]
    D --> E[Verify cluster membership and quorum]
    E --> F[Provision vhosts, users and permissions]
    F --> G[Provision exchanges, queues, bindings, policies]
    G --> H[Verify topology and routing]
    H --> I[Deploy Spring producer / consumer credentials]
    I --> J[Canary publish, confirm, consume, business commit]
    J --> K{SLO + data checks pass?}
    K -->|No| X[Stop rollout, recover safely]
    X --> H
    K -->|Yes| L[Progressive traffic promotion]
```

Các phần có thể được tự động reconcile khi điều kiện sẵn sàng, nhưng logic phụ thuộc phải được giữ. Một pipeline có thể tạo queue trước user tùy tool và quyền bootstrap, nhưng **consumer không nên được đưa traffic thật trước khi queue/binding/permissions tồn tại đúng contract**.

### Đừng ép mọi thay đổi vào một transaction giả

Không có transaction bao phủ đồng thời:

- Thay đổi files/volumes của từng RabbitMQ node.
- Import metadata ở cluster.
- Thay mật khẩu trong secret manager.
- Restart/rollout Spring Boot clients.
- COMMIT business database và ACK message.

Vì thế pipeline phải có **phân kỳ, checkpoint và cơ chế khôi phục/idempotency**, không hứa `atomic deploy` chỉ vì một workflow CI có màu xanh.

## 6. `rabbitmq.conf`: node config cần đọc đúng vòng đời

`rabbitmq.conf` là định dạng cấu hình “modern style” của RabbitMQ. Các tham số ví dụ:

```ini
# /etc/rabbitmq/rabbitmq.conf — phi bí mật, có review.
# Ví dụ minh họa; chọn thresholds theo CPU/RAM/disk thực.
listeners.tcp = none
listeners.ssl.default = 5671

ssl_options.cacertfile = /etc/rabbitmq/tls/ca.pem
ssl_options.certfile = /etc/rabbitmq/tls/server.pem
ssl_options.keyfile = /etc/rabbitmq/tls/server-key.pem
ssl_options.verify = verify_peer
ssl_options.fail_if_no_peer_cert = false

vm_memory_high_watermark.relative = 0.6
disk_free_limit.absolute = 4GB
```

Tệp này **không chứa private key**; nó chỉ chứa đường dẫn tới secret-backed files. `fail_if_no_peer_cert=false` mô tả **server-only TLS** nếu client không cung cấp cert; không phải xác thực mTLS bắt buộc. Nếu tổ chức yêu cầu mTLS, cần cấu hình và kiểm thử client certificates/identity theo contract riêng.

### Restart hay runtime apply?

- Thay đổi `rabbitmq.conf` và `advanced.config` thường **có hiệu lực khi node restart**.
- Thay policies, queue/exchange/bindings, user permissions và nhiều runtime parameters thường qua control plane và **không cần restart tất cả nodes**.
- Một số thay đổi queue arguments có tính **bất biến**, không thể thay bằng policy/import/restart.
- Chứng chỉ hoặc file secret được thay trên đĩa **không tự bảo đảm** mọi listener hiện tại đã reload chúng. Xác minh release-specific reload behavior hoặc rollout được hỗ trợ.
- Thay `rabbitmq-env.conf`, node naming hay storage location có thể tác động rất lớn đến startup; coi là thay đổi hạ tầng.

**Tránh quy trình “mọi lần thay binding đều restart broker”.** Reconciliation topology và node configuration có life cycle khác nhau.

## 7. Tách `rabbitmq-env.conf`, environment và cấu hình bổ sung

RabbitMQ dùng cả environment variables để xác định vị trí file, nodename và các thiết lập phải có **trước** khi đọc config.

Ví dụ:

```bash
# Chỉ là ví dụ biến môi trường; không chứa mật khẩu.
RABBITMQ_CONFIG_FILE=/etc/rabbitmq/rabbitmq.conf
RABBITMQ_NODENAME=rabbit@rmq-0.rabbitmq.svc
```

Modern `rabbitmq.conf` còn hỗ trợ biến môi trường interpolation, ví dụ:

```ini
# String interpolation xảy ra trước parsing.
cluster_name = orders-$(DEPLOYMENT_ENV)
```

**Không coi environment variables là “kho bí mật mặc định an toàn”.** Trên nhiều nền tảng, environment có thể bị lộ qua process introspection, debugging, crash dumps hoặc quyền đọc Kubernetes Pod specs. Ưu tiên secret-backed file/mount hoặc cơ chế provider được hỗ trợ; nếu bắt buộc dùng env, giới hạn quyền và log redaction.

### Nhiều config files

Các bản RabbitMQ hiện đại hỗ trợ `RABBITMQ_CONFIG_FILES` trỏ đến một thư mục cấu hình `.conf`; files được đọc theo thứ tự chữ cái. Cách này giúp phân chia `10-network.conf`, `20-limits.conf` và `30-monitoring.conf`, nhưng phải xác minh **effective precedence** và tránh hai file đặt cùng key trái nhau.

Không vừa để một node nhận `rabbitmq.conf` từ container image, vừa mount ConfigMap lên một đường khác rồi giả định file nào cũng được đọc. Pipeline nên xác minh **effective config path** và checksum sau startup.

## 8. Plugins: cần bật trước khi topology dùng plugin đó

RabbitMQ plugins như `rabbitmq_management`, `rabbitmq_prometheus`, `rabbitmq_shovel`, `rabbitmq_federation` và exchange plugins được triển khai/enable theo phiên bản được pin.

Thứ tự phụ thuộc:

```text
Install compatible RabbitMQ release + plugins
  -> Activate needed plugins
  -> Start/verify RabbitMQ nodes
  -> Import topology using plugin-defined types/runtime parameters
  -> Validate actual exchanges, shovels, federation links
```

**Boot-time definitions import của RabbitMQ xảy ra sau khi plugins được kích hoạt**, nên topology gắn với dynamic Shovel hoặc custom exchange type có thể được import khi plugin tương ứng sẵn sàng.

Đừng import definitions chứa `x-delayed-message` exchange vào một cluster chưa có plugin tương thích rồi coi lỗi là “RabbitMQ không đọc JSON”. Plugin compatibility và queue feature support là **release gate**, không phải sửa trực tiếp trên production.

### Không đồng nhất plugins với enabled ports

Bật Management/Prometheus không có nghĩa endpoints nên public. Management API và metrics listeners phải có NetworkPolicy/firewall/TLS/access controls phù hợp. Secrets pipeline không được phát tán management admin credentials cho application pods chỉ vì cần lấy metrics.

## 9. Definitions thực sự chứa gì?

RabbitMQ **definitions** là tập metadata/topology trong cluster, thường bao gồm:

| Resource | Ví dụ | Rủi ro khi thay đổi |
| --- | --- | --- |
| Virtual host | `orders` | Xóa vhost đồng nghĩa mất queues và messages trong vhost đó |
| Exchange | `orders.events`, type `topic` | Type/internal/durability là contract |
| Queue | `orders.created.q`, type `quorum` | Type/arguments bất biến, có data state |
| Binding | `orders.created` → queue | Sai routing gây unroutable hoặc fanout không dự kiến |
| Regular policy | DLX, TTL, max-length | Có thể thay đổi message retention/overflow |
| Operator policy | Guardrail TTL/length/overflow | Có precedence riêng; ảnh hưởng toàn tập queues match |
| User + permissions | AMQP identities, regex permissions | Có thể khóa applications ngoài ý muốn |
| Runtime parameters | Dynamic Shovel, Federation upstreams | Có thể chứa endpoint URIs/credentials |
| Topic permissions | Topic exchange publish/read scopes | Sai regex có thể mở rộng quyền |

**Definitions không bao gồm message store đang nằm trong queues.** Export metadata có thể giúp tái tạo topology; nó **không** phải backup của các messages chưa ACK.

### Definitions file tối thiểu minh họa

```json
{
  "vhosts": [
    {"name": "orders"}
  ],
  "exchanges": [
    {
      "name": "orders.events",
      "vhost": "orders",
      "type": "topic",
      "durable": true,
      "auto_delete": false,
      "internal": false,
      "arguments": {}
    }
  ],
  "queues": [
    {
      "name": "orders.created.q",
      "vhost": "orders",
      "durable": true,
      "auto_delete": false,
      "arguments": {"x-queue-type": "quorum"}
    }
  ],
  "bindings": [
    {
      "source": "orders.events",
      "vhost": "orders",
      "destination": "orders.created.q",
      "destination_type": "queue",
      "routing_key": "orders.created",
      "arguments": {}
    }
  ],
  "policies": [
    {
      "name": "orders-dead-letter",
      "vhost": "orders",
      "pattern": "^orders[.]created[.]q$",
      "apply-to": "queues",
      "definition": {"dead-letter-exchange": "orders.dlx"},
      "priority": 10
    }
  ]
}
```

**Lưu ý:** đoạn JSON chỉ trình bày cấu trúc; nó chưa khai báo `orders.dlx`, DLQ và bindings cho DLX. Import JSON thành công **không có nghĩa retry/DLQ đã hoạt động**. Để sử dụng thực, cần thêm định nghĩa đầy đủ, permissions và test routing.

Trong ví dụ intentionally **không có `users` và `permissions`** vì chúng được provision qua luồng secret/identity riêng. Điều này tránh mang password hashes từ staging lên production qua một file definitions chung.

## 10. Cách đưa definitions vào RabbitMQ

Các đường phổ biến:

| Phương pháp | Cần gì? | Khi nào dùng |
| --- | --- | --- |
| `rabbitmqctl import_definitions` | CLI/Erlang distribution, cookie và quyền node | Bootstrapping hoặc vận hành có kiểm soát |
| `rabbitmqadmin` v2 import | Management HTTP API có auth | CI/CD sau khi cluster sẵn sàng |
| `POST /api/definitions` | Management plugin/HTTPS và quyền | Automation qua HTTP |
| Import at node boot | File local/HTTPS + RabbitMQ config | Fresh environment, definitions nhỏ/vừa |
| Messaging Topology Operator | Kubernetes CRDs, operator, API connectivity | GitOps Kubernetes có continuous reconciliation |
| Provisioner API/IaC | Controller/terraform/provider/automation | Khi tổ chức có ownership và validation rõ |

### Post-boot CLI import

```bash
# Chỉ trong môi trường có quyền, sau review và backup.
rabbitmqctl await_startup --timeout 300
rabbitmqctl import_definitions /secure/artifacts/orders-definitions.json
```

`rabbitmqctl import_definitions` **không yêu cầu Management plugin**. Nó cần CLI kết nối đúng node và cookie; đây không phải AMQP user/password login.

### Rabbitmqadmin v2 import

```bash
# rabbitmqadmin v2 cần credentials/config file phù hợp.
# Không đưa password vào argv, command history hoặc CI logs.
rabbitmqadmin definitions import --file /secure/artifacts/orders-definitions.json
```

Cú pháp CLI phụ thuộc **phiên bản tool**, nhất là rabbitmqadmin v1/v2; xác minh `rabbitmqadmin --help` trong runner đã pin. Nếu dùng HTTP API trực tiếp, truyền JSON tới `POST /api/definitions` qua HTTPS với admin/provisioner identity được cấp quyền.

## 11. Import lúc broker khởi động: cấu hình và trade-off

RabbitMQ phiên bản hiện đại hỗ trợ import definitions bằng core, **không nhất thiết phải bật Management plugin**:

```ini
# rabbitmq.conf — file JSON đã được cấp trước khi node start.
definitions.import_backend = local_filesystem
definitions.local.path = /etc/rabbitmq/definitions/orders.json
definitions.skip_if_unchanged = true
```

`definitions.skip_if_unchanged=true` giúp bỏ qua import lặp khi file không đổi. Nếu dùng boot-time import, phải cung cấp JSON tại đường dẫn mount **trước khi RabbitMQ process khởi động**.

### Import qua HTTPS

RabbitMQ cũng hỗ trợ import từ HTTPS endpoint, có cấu hình TLS trust riêng:

```ini
definitions.import_backend = https
definitions.https.url = https://config.internal.example.net/rabbitmq/orders.json

# Chỉ là CA path minh họa, có thể cần thêm TLS options theo release.
definitions.tls.verify = verify_peer
definitions.tls.cacertfile = /etc/rabbitmq/definitions-ca/ca.pem
```

Endpoint nội bộ phải có authentication, authorization, certificate verification, artifact integrity và availability. **Không dùng HTTP plaintext** hoặc public URL không kiểm soát cho topology production, đặc biệt nếu JSON có user hashes/runtime parameters.

### Bootstrap đã có dữ liệu khác bootstrap node sạch

Nếu **node chưa khởi tạo** và import definitions từ đầu, RabbitMQ **không tự tạo default `/` vhost và `guest` user** như bootstrap mặc định. Phải có cách tạo vhost/users thích hợp và account quản trị/provisioner để tiếp tục.

Với cluster nhiều nodes, boot-time imports có thể bị thực hiện lặp ở từng node, nhất là definitions file lớn. Trong môi trường nhiều queues/policies, **post-boot import một lần** sau khi cluster thành lập thường dễ đo, dễ kiểm soát và tránh startup contention hơn.

**Không dùng boot-time import như giải pháp sửa mọi drift.** RabbitMQ import không phải công cụ tự động xóa đối tượng không có trong file, và đối tượng bất biến không thể được chuyển đổi in-place.

## 12. Semantics của import: merge, không phải replace toàn bộ cluster

Đây là điểm an toàn dữ liệu rất quan trọng.

### Điều chắc chắn cần nhớ

- Import definitions **không phải** hành động “reset cluster về đúng JSON”.
- Đối tượng đã có nhưng **không xuất hiện trong file** thường **không tự bị xóa**.
- Với boot-time import, RabbitMQ không coi file là chỉ thị ghi đè những resource đã tồn tại.
- Khi import qua **Management HTTP API**, RabbitMQ **merge** definitions: đối tượng immutable bị xung đột có thể bị giữ nguyên/ignored; đối tượng mutable có thể được cập nhật.
- Một lỗi giữa quá trình import HTTP **có thể để lại trạng thái áp dụng một phần**, không có rollback transaction bao trùm toàn file.

Vì vậy đừng dùng câu “import idempotent hoàn toàn nên cứ chạy lại” nếu không biết resource nào mutable và target đang có drift. Cần **preflight diff, conflict detection và postcondition validation**.

### Ví dụ xung đột queue type

```text
Production actual:
  orders.created.q = durable classic queue, 50,000 messages pending

Desired definitions:
  orders.created.q = durable quorum queue

What NOT to assume:
  "Import JSON sẽ biến classic thành quorum, giữ 50,000 messages"

Required approach:
  Plan a new queue + route/consumer migration + reconciliation
  or another documented supported migration path for selected version.
```

RabbitMQ queue type là thuộc tính của declaration. Đổi `x-queue-type` không tự di chuyển message và không thể sửa chỉ bằng policy hay restart.

## 13. Chính sách và optional arguments: điều gì đổi runtime được?

RabbitMQ regular policies cho phép áp dụng một tập tham số cho nhiều queues/exchanges:

- Dead-letter exchange/routing behavior.
- Message TTL và giới hạn độ dài/bytes khi queue type hỗ trợ.
- Một số overflow/retention và federation settings.
- Các cài đặt khác tùy phiên bản và resource type.

**Không phải mọi optional arguments đều thay đổi bằng policy.** Ví dụ queue type và số priority levels của classic priority queue cố định khi declare.

### Precedence cần được xem xét

Trong nhiều trường hợp, `x-arguments` được application khai báo trực tiếp có **ưu tiên cao hơn regular policy**. Operator policy có cơ chế precedence/giới hạn riêng để áp guardrails; với numeric TTL/length limits thường áp giá trị chặt hơn. Có ngoại lệ theo queue type/argument, vì vậy phải đọc docs của đúng release.

Không giả định một policy production sẽ luôn ép được TTL nếu code Spring đã hard-code `x-message-ttl`. Cần kiểm tra **effective policy/arguments** trên queue.

### Ví dụ policy có điều kiện

```bash
# Chạy trên vhost orders, trong lab hoặc pipeline đã duyệt.
rabbitmqctl set_policy -p orders orders-dlx \
  '^orders[.]created[.]q$' \
  '{"dead-letter-exchange":"orders.dlx"}' \
  --priority 10 \
  --apply-to queues
```

Đây là thay đổi runtime, **không** tự tạo `orders.dlx`, DLQ/bindings, và không chứng minh DLX chuyển message at-least-once. Cần định nghĩa toàn bộ topology và thử message reject/retry. Đặt policy name/pattern sao cho không vô tình match queues khác.

## 14. Config change và topology change có mức độ nguy hiểm khác nhau

Bảng phân loại deployment:

| Thay đổi | Mức độ | Hướng triển khai |
| --- | --- | --- |
| Bổ sung binding cho consumer mới | Thường additive | Apply, test routing, kiểm tra fanout |
| Bổ sung queue mới | Thường additive | Provision trước consumer, kiểm tra type |
| Chỉnh consumer prefetch | App-level | Canary, benchmark và business SLO |
| Chỉnh TTL/DLX policy | Có thể tác động dữ liệu | Data-owner review, test expiration/dead-letter |
| Đổi binding key của queue đang chạy | Có thể làm mất luồng event | Dual-route/cutover, rollback, mandatory returns |
| Đổi queue type classic → quorum | **Breaking data migration** | New queue hoặc migration hỗ trợ, đối soát IDs |
| Xóa queue hoặc vhost | **Destructive** | Approval, drain/backup, explicit delete |
| Đổi AMQP password | Security-sensitive | Coordinated rotation/reconnect |
| Đổi Erlang cookie | Cluster-critical | Runbook riêng, không xoay tùy ý từng node |
| Đổi listener/TLS config | Restart/connection impact | Rolling node update và client compatibility |
| Đổi RabbitMQ/Erlang version | Platform-critical | Compatibility matrix, upgrades docs, DR plan |

Một git diff chỉ cho biết text thay đổi. Pipeline cần **semantic diff** cho RabbitMQ: thêm queue khác hoàn toàn với xóa queue hoặc đổi `x-queue-type`.

## 15. Migration queue: không dùng delete-and-recreate để thay declaration

Tình huống: muốn đổi `orders.created.q` classic sang quorum.

Các bước có thể áp dụng:

1. Ghi rõ contract message ID, schema và retention.
2. Khai báo **queue mới** `orders.created.v2.q` có type quorum.
3. Khai báo bindings/route mới trong topology đã review.
4. Thử producer/consumer theo đường mới bằng synthetic event ID.
5. Quyết định migration: producer cutover, drain queue cũ, bridge có ACK/confirm hoặc dual-read có dedup.
6. Consumer có **idempotency key** để chịu duplicates trong cutover.
7. Đối soát producer confirmed IDs, old queue ready/unacked, new queue ready/unacked, retry/DLQ và business commits.
8. Chỉ sau khi điều kiện data-safe đạt, xóa binding/queue cũ theo change approval.
9. Giữ rollback window nếu business SLO yêu cầu.
10. Ghi lại topology revision và dữ liệu đã đối soát.

```mermaid
sequenceDiagram
    participant P as Producer
    participant X as Exchange
    participant Old as orders.created.q (old)
    participant New as orders.created.v2.q (quorum)
    participant C as Idempotent consumer
    P->>X: Publish eventId=evt-42
    X->>Old: Route before cutover
    Note over X: Update routing with controlled overlap/cutover
    P->>X: Publish eventId=evt-43
    X->>New: Route after cutover
    Old->>C: Drain old data
    New->>C: Process new data
    Note over C: Dedup on stable event ID
```

Không tự động bật **hai bindings cùng một queue** để “tăng an toàn”; cần phân biệt consumer groups, duplicate event paths và ordering. Nếu route một event vào cả queue cũ và queue mới, đó là hai physical queue copies; cần xử lý đúng nghiệp vụ.

## 16. Secret taxonomy: bốn loại bí mật không được đánh đồng

| Secret | Ai sử dụng? | Tác động nếu lộ |
| --- | --- | --- |
| **Erlang cookie** | RabbitMQ nodes và CLI qua distribution | Có thể xâm phạm trust boundary giữa cluster nodes/CLI |
| **AMQP user password** | Producers/consumers | Đọc/ghi message trong vhost theo permissions |
| **Management/provisioner credential** | CI/CD, Topology Operator, monitoring admin | Thay đổi users, queues, policies hoặc metadata |
| **TLS server private key** | RabbitMQ listener | Có thể giả mạo endpoint nếu kết hợp điều kiện khác |
| **TLS client private key** | mTLS client hoặc management automation | Mạo danh client được chứng thực |
| **OAuth/client secret** | Authentication flow hoặc secret provider | Lấy token truy cập trong phạm vi đã cấp |
| **Shovel/Federation URI secret** | Cross-cluster links | Quyền truy cập cả nguồn/đích |

Đây là các loại bí mật có **chủ sở hữu, vòng đời, scope và cách rotate khác nhau**. Không gom tất cả vào một ConfigMap hoặc một biến môi trường `RABBITMQ_PASSWORD` có quyền cao cho mọi thành phần.

### Các lỗi thường thấy

- Commit Secret YAML có `stringData.password` hoặc base64 credential.
- Ghi AMQP URI có `user:pass@host` vào Terraform plan, CI logs hoặc ticket.
- Để RabbitMQ definitions export có password hashes trên public artifact server.
- Truyền private key TLS qua command arguments.
- Dùng tài khoản `administrator` cho cả publisher, consumer và topology provisioner.
- Dùng cùng Erlang cookie cho staging và production.
- Cho application pods đọc Kubernetes Secrets của cluster broker.
- Mở Management API ra Internet chỉ vì GitOps runner không truy cập internal network.

## 17. Secret manager là nguồn sự thật; Git chỉ chứa tham chiếu

Một luồng đề xuất:

```mermaid
flowchart LR
    VAULT[Vault / Cloud Secret Manager] --> SYNC[External Secrets / CSI / approved agent]
    SYNC --> KS[(Kubernetes Secret or mounted files)]
    KS --> B[RabbitMQ TLS + cookie]
    KS --> A[Application AMQP credentials]
    G[Git manifests: secret references only] --> OP[Operator / Deployment]
    OP --> B
    OP --> A
    B --> R[(RabbitMQ cluster)]
    A --> R
```

Các pattern thực tế:

1. **Kubernetes Secret đồng bộ bằng external controller:** ứng dụng tham chiếu secret name/key; controller đồng bộ giá trị từ vault.
2. **Secrets Store CSI hoặc agent volume:** mount file bí mật ở runtime.
3. **VM secret agent:** render config/secret files với `0600`, service user đúng và rotation.
4. **Short-lived identities/tokens:** nơi auth plugin, client và IdP hỗ trợ, giảm vòng đời mật khẩu lâu dài.

**Không có pattern nào tự bảo đảm hot reload.** Controller có thể cập nhật secret nhưng client/broker vẫn giữ credential cũ trong bộ nhớ hoặc connection đang mở. Phải thiết kế re-auth/reconnect, rollout và quan sát.

### Quyền của secret

- Least privilege theo cluster/environment/service.
- Chỉ người/automation được phê duyệt mới có quyền create/update.
- Bảo vệ encryption at rest và transport.
- Giới hạn service account của pod đọc đúng secret.
- Audit access và phát hiện thay đổi bất thường.
- Không đưa raw secret vào metrics labels/logs/exception text.
- Xóa/truncate secret khỏi temp artifacts và cache CI phù hợp quy trình.
- Rotate khi nhân sự rời nhóm, lộ khóa hoặc định kỳ theo policy.

## 18. Erlang cookie: bí mật cluster, không phải AMQP user

Erlang distribution dùng cookie để xác thực giữa các RabbitMQ nodes và các CLI operations. Nó khác hoàn toàn với AMQP user/password.

**Các quy tắc:**

- Nodes trong **cùng cluster** phải có cookie tương thích.
- Các môi trường độc lập nên có cookie riêng.
- Cookie phải tồn tại đúng lúc cluster start và có file permissions chặt (thường `0600` trên Linux).
- Nếu một node nhận sai cookie, nó có thể không join cluster hoặc CLI không kết nối đúng.
- Không sửa cookie tùy ý trên một node rồi restart với hy vọng cluster tự đồng bộ.
- Rotation là một **planned cluster-wide maintenance operation** có kiểm tra quorum, readiness và rollback.
- Không mount cookie vào Spring Boot clients — chúng xác thực bằng AMQP.
- Không expose Erlang distribution/EPMD ports ra mạng không đáng tin.

**Vận hành an toàn:** secret manager provision cookie trước startup, operator/automation quản lý đúng cluster lifecycle, hệ thống kiểm tra file access và node readiness. Với cluster đang chạy, dùng hướng dẫn rotation chính thức của phiên bản triển khai.

## 19. TLS certificates và trust bundles đi qua pipeline

Các file liên quan:

- Server certificate chain và private key của AMQP TLS listener.
- CA trust bundle của broker khi cần verify client/mTLS.
- CA/truststore của Java/Spring ứng dụng để verify RabbitMQ server.
- Management HTTPS certificate/CA nếu API dùng TLS endpoint riêng.
- Erlang distribution TLS nếu tổ chức bật mã hóa giữa nodes.

### Phải kiểm tra gì trước rollout chứng chỉ?

1. SAN phù hợp DNS endpoint thực sự (service name/LB/node).
2. Certificate chain được client trust, còn hiệu lực khi overlap.
3. Key file chỉ service user đọc được.
4. Không bật `trust-all` hoặc tắt hostname verification trong Java.
5. Rotation có thời gian overlap/rollback để tránh đồng thời cả hai phía mất trust.
6. Có test handshake, reconnect và xác minh consumer subscriptions.
7. Có alert expiry trước hạn với ownership.
8. Kiểm tra reload behavior của **RabbitMQ version đang triển khai**; thay file trên disk không đủ bằng chứng certificate listener đã đổi.

### Phân kỳ certificate rotation

```text
T0  Distribute new CA to clients (trust old + new during transition)
T1  Verify clients can connect to old server certificate
T2  Rotate server cert/key in controlled node rollout or supported reload
T3  Verify AMQPS connections, publisher confirms, consumer ACK and quorum
T4  Remove old CA trust only after all endpoints have migrated
T5  Audit secret version and close change ticket
```

**Không** đổi CA trust và server certificate đồng thời mà không có overlap, vì có thể khiến mọi Java clients bị `SSLHandshakeException` trong cửa sổ chuyển đổi.

## 20. AMQP credentials: rotate mà không gây mất luồng xử lý

Một RabbitMQ user nội bộ thường có một credential hiện hành. Nếu đổi password quá sớm, những clients mới hoặc các connection cần reconnect có thể bị `ACCESS_REFUSED`, đặc biệt trong lúc rolling deployment.

### Chiến lược an toàn: phiên bản identity A/B

Khi phù hợp với chính sách IAM, có thể dùng hai service identities với quyền tương đương trong thời gian chuyển:

```text
Current:
  orders-publisher-v1  -> secret old -> deployed apps

Prepare:
  orders-publisher-v2  -> secret new -> verify permissions

Canary:
  New apps use v2, old apps still use v1
  Both identities can publish to same approved exchange.

Promote:
  Roll all apps to v2 and verify confirms/returns.

Revoke:
  Disable/delete v1 only after connections have drained
  and outbox/ledger has no unresolved attempts.
```

Đây không phải bắt buộc tạo user mới mỗi lần xoay password; nếu hệ thống quản lý **một user** với rotation tự động, cần phối hợp thời điểm broker cập nhật credential, application nhận secret mới và reconnect. Phải đo được **application login failures** và có rollback.

### Bảo vệ việc phân quyền

RabbitMQ permissions thường dùng ba regex `configure`, `write`, `read`, áp dụng theo vhost:

```bash
# Ví dụ đã provision user/vhost trước; regex: configure write read.
rabbitmqctl set_permissions -p orders orders-publisher-v2 \
  '^$' '^orders[.]events$' '^$'

rabbitmqctl set_permissions -p orders orders-consumer-v2 \
  '^$' '^$' '^orders[.]created[.]q$'
```

Nếu consumer cần publish reply/retry, quyền phải được mở **đúng exchange** và audited. Không cấp `.*` cho mọi field để “tránh lỗi permission” rồi coi là production-ready.

## 21. Secrets trong definitions: password hashes vẫn nhạy cảm

RabbitMQ definitions có thể chứa:

- Users và `password_hash`.
- Hashing algorithm metadata.
- Runtime parameters (ví dụ URIs cho Shovel/Federation).
- Vhosts và permissions.

**Hash không đồng nghĩa an toàn để commit public.** Hashes là credential-related material, có thể bị brute-force offline nếu mật khẩu yếu; runtime parameter URIs thậm chí có thể chứa credentials dạng URL.

Khi export:

```bash
# Xuất metadata phục vụ backup có quyền kiểm soát; file phải được bảo vệ.
rabbitmqctl export_definitions /secure/backups/rabbitmq-definitions.json

# Cú pháp rabbitmqadmin v2 để xuất vhost riêng trong lab:
rabbitmqadmin --vhost orders definitions export_from_vhost \
  --file /secure/backups/orders-vhost.json
```

Để GitOps, nên dùng **sanitized topology-only definitions** và phân tách users/credentials vào secret/provisioner. Rabbitmqadmin v2 hỗ trợ transformations để loại hoặc che các phần nhạy cảm; luôn kiểm tra bản export sau transform **trước khi upload artifacts**.

Definitions export **không sao lưu body/messages** trong queues. Backup/DR phải bao gồm chiến lược riêng cho data store và event reconciliation.

## 22. Kubernetes: Cluster Operator sở hữu broker, Topology Operator sở hữu topology

Hai operator RabbitMQ có phạm vi khác nhau:

| Operator | Quản lý | Không nên giao cho nó |
| --- | --- | --- |
| **RabbitMQ Cluster Operator** | RabbitmqCluster, pods, volumes, cluster config, services, secret/bootstrap integration | Business queue lifecycle của từng ứng dụng nếu không có topology process |
| **Messaging Topology Operator** | Queue, Exchange, Binding, Policy, User, Permission, Vhost, Shovel/Federation CRs | Data migration của existing queues hoặc business event reconciliation |
| **External Secret controller/CSI** | Đồng bộ/đưa secret tới workload | Bảo đảm app/broker đã reload credential |
| **GitOps controller** | So sánh/apply manifests | Tự phân biệt destructive data change nếu không có policy gate |

**Đặc biệt:** Topology Operator quản lý resources thông qua Kubernetes CRDs. Nó có thể **xóa RabbitMQ resource khi Kubernetes CR bị xóa**. Không cho phép generic GitOps prune một queue critical mà không xét `deletionPolicy`, owner và data drain.

### Ví dụ Queue CR

```yaml
# Ví dụ một Queue CR; cần RabbitMQ Topology Operator tương thích.
apiVersion: rabbitmq.com/v1beta1
kind: Queue
metadata:
  name: orders-created-queue
  namespace: messaging
spec:
  name: orders.created.q
  vhost: orders
  durable: true
  autoDelete: false
  arguments:
    x-queue-type: quorum
  rabbitmqClusterReference:
    name: orders-rmq
  deletionPolicy: retain
```

`deletionPolicy: retain` được hỗ trợ từ **Messaging Topology Operator v1.17** cho một số CR kinds (bao gồm Queue, Vhost, Federation, Shovel). Với version cũ cần kiểm tra API support trước khi apply; không tin rằng YAML được chấp nhận nếu CRD không có trường đó.

`retain` giữ RabbitMQ resource khi **CR bị xóa**, nhưng cũng có thể để lại resource orphan không còn GitOps quản lý. Cần quy trình decommission rõ; đây không phải “không bao giờ xóa queue”.

### Binding CR ví dụ

```yaml
apiVersion: rabbitmq.com/v1beta1
kind: Binding
metadata:
  name: orders-created-binding
  namespace: messaging
spec:
  vhost: orders
  source: orders.events
  destination: orders.created.q
  destinationType: queue
  routingKey: orders.created
  rabbitmqClusterReference:
    name: orders-rmq
```

CR có dependencies vào Vhost, Exchange, Queue; khi apply tất cả bằng GitOps cần chờ reconciliation và kiểm tra conditions, không chỉ nhìn `kubectl apply` báo “configured”. Một lỗi typo ở `rabbitmqClusterReference` có thể khiến object không được tạo trên broker.

## 23. Messaging Topology Operator và secret references

Với Topology Operator hiện hành:

- User CR có thể dùng `importCredentialsSecret` để đọc username/password từ Kubernetes Secret.
- Kể từ **v1.20.0**, secrets được Topology Operator tham chiếu cần label `rabbitmq.com/topology-operator: "true"`; admission webhook có thể reject secret chưa có label.
- Với `importCredentialsSecret`, các phiên bản v1.20.0 trở đi hỗ trợ tự phát hiện password/passwordHash changes và reconcile RabbitMQ user.
- Với User CR do operator tự tạo credential, cập nhật trực tiếp Secret được sinh **không đồng nghĩa** thay credential ở RabbitMQ; hướng dẫn operator yêu cầu cập nhật ở nguồn sở hữu đúng.
- Cross-namespace secret references có thêm yêu cầu namespace/annotations và RBAC; không bật rộng nếu không cần.

### User CR chỉ tham chiếu secret đã provision

```yaml
apiVersion: rabbitmq.com/v1beta1
kind: User
metadata:
  name: orders-publisher-user
  namespace: messaging
spec:
  rabbitmqClusterReference:
    name: orders-rmq
  importCredentialsSecret:
    name: orders-publisher-credentials
```

**Đây là fragment:** secret `orders-publisher-credentials` phải được tạo bởi provider có thẩm quyền, trong namespace tương ứng, chứa `username`/`password` hoặc hash được hỗ trợ, và có **label bắt buộc** trên version cần thiết. Không chèn `stringData.password: my-secret` trong file Git.

### Cấu hình label cho Secret được external controller tạo

```yaml
# Trích đoạn metadata mong muốn của Kubernetes Secret do controller tạo.
# Không chứa actual data hoặc stringData của secret.
metadata:
  name: orders-publisher-credentials
  namespace: messaging
  labels:
    rabbitmq.com/topology-operator: "true"
```

Nếu dùng Topology Operator thấp hơn v1.20 hoặc môi trường khác, kiểm tra tài liệu release; không áp dụng máy móc điều kiện label/rotation của version mới lên mọi cluster.

## 24. Không trộn boot-time definitions import với Topology Operator vô kiểm soát

Một bẫy có thật: Cluster Operator và Topology Operator sử dụng credential/bootstrap state để kết nối Management API. Nếu một cluster được cấu hình import definitions thay đổi user mặc định hoặc overwrite bootstrap credentials, Topology Operator có thể **không còn đăng nhập được** và không reconcile topology.

Theo tài liệu chính thức, Messaging Topology Operator có hạn chế khi RabbitmqCluster deploy với definitions import làm thay đổi default user secret mà operator đang dựa vào. Vì vậy cần:

1. Quyết định rõ **một authority** cho topology.
2. Nếu dùng Topology Operator: ưu tiên để nó quản lý queue/exchange/policy/users qua CRs, không song song import một definitions file có mâu thuẫn credentials.
3. Nếu bắt buộc import definitions để seed: dùng cluster bootstrap plan riêng, xác minh operator auth và hạn chế các sections xung đột.
4. Không sửa manually Topology Operator-generated secrets để “xoay mật khẩu” mà không xem nguồn điều khiển.
5. Kiểm tra event/status/error logs của operator sau rollout, không chỉ RabbitMQ pods `Running`.

**Tách control-plane là điều kiện kỹ thuật**, không phải vấn đề thẩm mỹ của Git repository.

## 25. Xóa CR có thể xóa queue thật: chính sách deletion phải rõ

Mỗi GitOps diff có thao tác `delete` hoặc `prune` cần đi qua safety gate.

| Thao tác | Rủi ro |
| --- | --- |
| Xóa Queue CR với default delete policy | RabbitMQ queue có thể bị xóa cùng messages |
| Xóa Vhost CR | Toàn bộ topology/data của vhost có thể bị ảnh hưởng |
| Đổi tên queue trong CR rồi prune queue cũ | Không tự migrate pending messages |
| Xóa Binding CR | Publishers có thể không route event |
| Xóa User/Permission CR | Ứng dụng có thể bị từ chối login hoặc operation |
| Xóa Shovel/Federation CR | Dòng chuyển message liên cụm dừng, backlog và reconciliation ảnh hưởng |

Nếu cluster dùng Topology Operator phiên bản hỗ trợ, `deletionPolicy: retain` cho Queue CR giúp tránh xóa queue khi CR bị xóa, nhưng không thay thế manual decommission.

### Policy gate cho destructive diff

```text
if resource_kind in [Queue, Vhost, Binding, User, Permission]:
    if diff.kind in [DELETE, REPLACE, IMMUTABLE_CHANGE]:
        require change_ticket and approvals

if Queue.delete:
    require data_owner_approval
    require queue_ready == 0 and queue_unacked == 0
    require DLQ/retry and business_ledger reconciliation
    require rollback/recovery plan

Never let automatic GitOps prune bypass this review.
```

Đây là **pseudocode chính sách**, không phải script thi hành. `ready=0` và `unacked=0` vẫn không đủ nếu event chưa business COMMIT hoặc messages nằm trong DLQ/shovel source; dùng ledger cùng điều kiện.

## 26. Quy trình CI: kiểm tra tĩnh trước khi đụng cluster

```mermaid
flowchart TD
    PR[Pull request] --> SYNTAX[Validate JSON/YAML/INI syntax]
    SYNTAX --> CONTRACT[Validate resource contracts]
    CONTRACT --> SECURITY[Secret scanning + policy-as-code]
    SECURITY --> DIFF[Semantic topology diff]
    DIFF --> DANGER{Destructive / immutable change?}
    DANGER -->|Yes| APPROVE[Data-owner + platform approval]
    DANGER -->|No| TEST[Deploy disposable integration cluster]
    APPROVE --> TEST
    TEST --> FAULT[Routing, ACK/confirm and negative tests]
    FAULT --> ART[Produce signed versioned release artifact]
```

### CI validation checks

1. JSON syntax và schema (definitions sections, fields, types).
2. YAML manifest schema đối chiếu Operator/CRD version chính xác.
3. `rabbitmq.conf` keys được hỗ trợ bởi RabbitMQ release được pin.
4. Cross-resource references: vhost/exchange/queue/binding/DLX tồn tại.
5. Queue type, durable flags, priority arguments nhất quán.
6. Policy pattern và priority không vô tình match queues ngoài scope.
7. User/vhost permissions là least privilege; không có admin rights không cần thiết.
8. Secrets scanner kiểm tra AMQP URIs/password/token/private keys và hash exports.
9. Không đặt `guest` remote access, không bật plaintext/TLS bypass khi policy cấm.
10. Không xóa/migrate queue không có change ticket và reconciliation plan.
11. Không trộn nhiều ownership controllers cho cùng resource.
12. Không dùng wildcard `.*` trong permissions ngoài exception được duyệt.
13. Không thay Erlang cookie hoặc node naming không có coordinated maintenance plan.
14. Không nâng RabbitMQ/Erlang/Operator version vượt compatibility matrix.
15. Có post-deploy validation và rollback strategy cho mọi thay đổi critical.

### CI không được kiểm tra secret bằng cách in nó ra log

Để kiểm tra secret tồn tại, pipeline có thể kiểm tra **metadata, reference readiness và quyền truy cập** mà không xuất giá trị. Không dùng lệnh `echo $RABBITMQ_PASSWORD`, `kubectl get secret -o yaml` hoặc `terraform show` không redacted trong public build logs.

## 27. Post-boot CD: thay đổi topology trên cluster đang hoạt động

Một pipeline CD **sau khi cluster sẵn sàng**:

```text
1. Verify image/plugin versions and target cluster identity.
2. Verify node membership, majority of critical quorum queues.
3. Verify secret references and Management API identity/permissions.
4. Export protected pre-change definitions for audit.
5. Compare desired topology against actual resources.
6. Block immutable changes and destructive deletes.
7. Apply additive/existing mutable resources with chosen owner.
8. Validate each resource, routes and effective policies.
9. Canary publish (mandatory + confirm) and consume (ACK after commit).
10. Watch queue ready/unacked, DLQ, errors and business latency.
11. Promote traffic progressively; retain incident/rollback plan.
```

### Vì sao export trước khi apply?

Nếu import HTTP API bị lỗi giữa chừng, rollback không phải “chạy lại import cũ là xong”. Nhưng pre-change export vẫn có giá trị:

- Audit đã thay đổi gì.
- So sánh desired vs actual sau deploy lỗi.
- Khôi phục các **mutable** settings nếu hỗ trợ.
- Xác định queues/policies/bindings cần thao tác đảo ngược.
- Chuẩn bị migration mới nếu immutable object đã tạo theo tên khác.

**Export không phải undo transaction**, và không khôi phục messages đã bị xóa. Đừng quảng cáo “restore definitions” như backup/recovery toàn bộ broker.

## 28. Broker config rollout: rolling restart nhưng phải tôn trọng quorum

Khi `rabbitmq.conf` thay đổi cần restart, quy trình khác topology update:

1. Xác nhận version, restart impact và SLO.
2. Kiểm tra RabbitMQ cluster healthy, không có partitions/alarms kéo dài.
3. Đối chiếu quorum queue membership/online replicas theo từng queue critical.
4. Không restart node đang là **quorum-critical** khi sẽ làm mất majority.
5. Chọn một node, giữ dữ liệu/PVC và node identity nguyên vẹn.
6. Apply config/restart node theo workflow được hỗ trợ.
7. Chờ node rejoin, queue replicas bắt kịp, certificates/listeners hoạt động.
8. Kiểm tra publisher confirms, consumer ACK, reconnect behavior và backlog.
9. Chỉ khi checkpoint PASS mới tiếp tục node sau.
10. Rollback theo compatibility/path được hỗ trợ; không tự downgrade data store.

```bash
# Read-only diagnostic steps trước và sau mỗi rollout.
rabbitmqctl cluster_status
rabbitmq-diagnostics -q alarms
rabbitmq-diagnostics -q listeners

# Thực thi trên đúng node/vhost:
rabbitmq-queues quorum_status -p orders orders.created.q

# Chỉ để đánh giá maintenance; KHÔNG dùng làm liveness restart:
rabbitmq-diagnostics check_if_node_is_quorum_critical
```

**Không restart đồng thời cả ba nodes của một quorum queue ba replica** để load mới một config nhỏ. Với hai nodes đã offline, hành động “restart nốt node còn lại” có thể làm outage tồi hơn.

## 29. Spring Boot nhận secrets: kết nối và reconnect phải được thử

Mẫu cấu hình application **không chứa secret thật**:

```yaml
spring:
  rabbitmq:
    addresses: rmq-0.internal:5671,rmq-1.internal:5671,rmq-2.internal:5671
    virtual-host: orders
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    ssl:
      enabled: true
      verify-hostname: true
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        concurrency: 3
        max-concurrency: 9
        prefetch: 20
        acknowledge-mode: auto
```

Các biến `RABBITMQ_USERNAME`/`RABBITMQ_PASSWORD` do runtime inject từ secret store. Dùng Spring configuration property placeholders như mẫu, nhưng **không in resolved value vào actuator/env, logs hoặc error messages**.

### Rotation và connection pool

Một service Spring có thể giữ AMQP connection sống trong `CachingConnectionFactory`. Khi secret thay đổi, connection cũ **không tự gửi lại mật khẩu mới**; khi reconnect, nó có thể dùng cấu hình đã được load lúc process start nếu app chưa refresh.

Vì vậy cần:

- Chọn có **rolling restart application** hay cơ chế client credential refresh đã được kiểm thử.
- Giữ overlap user/password hợp lệ đủ lâu cho pods cũ và mới.
- Xác minh login errors, consumer registrations, confirms và listener restart.
- Kiểm tra SSL truststore/CA update cùng hostname verification.
- Tránh thao tác `kill all connections` đột ngột nếu pipeline có nhiều unacked messages.
- Đảm bảo event IDs/idempotency chống duplicate sau reconnect.

### Nhiều broker addresses không đồng nghĩa có quorum

Client có thể reconnect tới node khác nhưng quorum queue vẫn không có majority. Producer confirms có thể timeout; consumer ACK/redelivery có thể tạm dừng. Monitoring phải quan sát **queue members/leader** thay vì chỉ login success.

## 30. Ứng dụng phải giữ data safety qua topology rollout

```mermaid
sequenceDiagram
    participant DB as Orders DB + Outbox
    participant P as Spring Publisher
    participant R as RabbitMQ
    participant C as Consumer
    participant I as Idempotency Store
    DB->>P: Pending logical eventId
    P->>R: basic.publish + mandatory flag
    alt Routed and confirmed
        R-->>P: Publisher confirm ACK
        P->>DB: Mark outbox dispatched
    else Unroutable
        R-->>P: basic.return + confirm
        P->>DB: Keep pending / alert topology
    else Timeout or disconnect
        Note over P: IN_DOUBT; retry same eventId
    end
    R->>C: Deliver eventId
    C->>I: Transactional applyOnce
    I-->>C: Commit or duplicate already processed
    C-->>R: Consumer ACK
```

Khi đổi binding/routing key, publisher confirm **ACK không chứng minh message đã vào queue mong muốn** nếu routing không kiểm soát. Dùng `mandatory=true`/returns và test topology thực tế.

Thay đổi queue hoặc credential có thể gây redelivery. Consumer ACK sau business commit và idempotency phải là **hợp đồng không thay đổi** trong lúc migration; không bật AMQP auto-ack để “queue rỗng nhanh”.

### Business versioned event contract

Pipeline nên kiểm tra song song:

- Event schema version và tương thích producer/consumer.
- Vhost, exchange, routing key, queue binding.
- TTL, DLQ/retention và schema-poison handling.
- Một message có thể duplicate; consumer dedup theo stable event ID.
- Có cần ordering per aggregate không và cutover giữ ordering thế nào?
- Event ID đã confirm có được business commit hoặc còn trong luồng retry hợp lệ?

## 31. Dùng Java để xác minh routing/confirm sau deploy

Một **smoke test Java dạng minh họa**, chạy trên **test exchange/queue chuyên dụng**, không đưa message test vào hệ thống đơn hàng thật:

```java
package com.example.rabbitmq.smoketest;

import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicBoolean;

public final class PublishRouteSmokeTest {

    public static void main(String[] args) throws Exception {
        String uri = System.getenv("SMOKE_AMQPS_URI");
        if (uri == null || !uri.startsWith("amqps://")) {
            throw new IllegalStateException("Use a secret-backed AMQPS URI");
        }

        ConnectionFactory cf = new ConnectionFactory();
        cf.setUri(uri);
        cf.enableHostnameVerification();

        try (Connection conn = cf.newConnection("go-live-smoke");
             Channel ch = conn.createChannel()) {
            ch.confirmSelect();
            AtomicBoolean returned = new AtomicBoolean(false);
            ch.addReturnListener(ret -> returned.set(true));

            String eventId = "smoke-" + UUID.randomUUID();
            AMQP.BasicProperties props =
                    new AMQP.BasicProperties.Builder()
                            .messageId(eventId)
                            .deliveryMode(2)
                            .contentType("text/plain")
                            .build();

            ch.basicPublish(
                    "smoke.events", "smoke.ready",
                    true, props,
                    eventId.getBytes(StandardCharsets.UTF_8));

            ch.waitForConfirmsOrDie(10_000L);
            if (returned.get()) {
                throw new IllegalStateException("Unroutable smoke message");
            }

            // Điều này chỉ kiểm tra publish + routing ở broker.
            // End-to-end test cần consumer nhận, commit và ACK theo contract.
        }
    }

    private PublishRouteSmokeTest() {}
}
```

**Giới hạn:** Exchange, binding, queue smoke phải được provision trước. Code không cung cấp đầy đủ CA/truststore (phụ thuộc runtime), secret manager, outbox hay consumer verification. Nó không chứng minh exactly-once, không kiểm tra event business và không phù hợp làm liveness trên toàn cluster.

## 32. Quy tắc drift detection và reconciliation

Drift là sự khác biệt giữa **desired state có review** và **RabbitMQ runtime thực tế**.

| Dạng drift | Ví dụ | Phản ứng |
| --- | --- | --- |
| Resource missing | Queue không tồn tại dù Git định nghĩa | Alert, tìm lỗi reconcile/permission |
| Immutable mismatch | Actual classic, desired quorum | **Chặn apply**, lập migration |
| Mutable policy drift | TTL bị đổi thủ công | Đối chiếu impact, reconcile theo owner |
| Binding drift | Routing key khác, thiếu queue destination | Kiểm tra mandatory returns, rollback route |
| Permission drift | User được `.*` ngoài whitelist | Security incident/revoke theo process |
| Secret drift | Broker password mới, pods còn password cũ | Phối hợp rotation/restart, kiểm tra logins |
| Node config drift | Node A dùng TLS CA khác B | Stage rollout/restart kiểm tra |
| Version drift | Một node có plugin không tương thích | Chặn upgrade, verify support matrix |
| Owner drift | Spring `RabbitAdmin` và Topology Operator cùng tạo queue | Chọn một reconciler, sửa quyền/contract |

### Reconciliation phải có ranh giới

Một GitOps controller không nên xóa mọi RabbitMQ object không thuộc Git: các queue tạm dùng RPC, plugin-generated resources, hoặc topology thuộc một controller khác có thể cần tồn tại.

Định nghĩa **scope theo vhost/resource labels/naming owner**; chỉ tự động reconcile những resources mà controller đó thực sự được quyền quản lý. Các đối tượng ngoài scope được phát hiện/drift report nhưng không tự xóa.

## 33. Những gì pipeline phải quan sát sau apply

| Tầng | Tín hiệu | Câu hỏi |
| --- | --- | --- |
| Broker process | Node running, listeners, memory/disk alarms | Config có load đúng không? |
| Cluster | Membership, partitions, per-queue quorum | Restarts có làm mất majority không? |
| Topology | Vhost/queue type/exchange/bindings/policies | Desired resources có tồn tại và đúng semantics? |
| Security | Login failures, denied permissions, cert expiry | Clients/Operator có quyền đúng không? |
| Publisher | Confirm ACK/NACK, returns, IN_DOUBT | Có publish và route được không? |
| Consumer | Registrations, ready/unacked, ACK, redelivery | Message có được nhận/xử lý đúng không? |
| Business | Committed IDs, age p95/p99, idempotency hits | Người dùng có bị ảnh hưởng không? |
| GitOps | Reconcile errors, CR status, drift | Có apply partial/stale không? |
| Secret sync | Desired vs observed secret versions, refresh age | Credential mới đã đến đúng pod? |

Không lấy `kubectl apply --success` hoặc `RabbitmqCluster READY=true` thay cho tất cả các phép đo. Một broker có thể running nhưng binding sai; queue có thể rỗng vì message bị trả lại; consumer có thể ACK sớm rồi thất bại business transaction.

### Truy vấn CLI read-only

```bash
rabbitmqctl cluster_status
rabbitmq-diagnostics -q status
rabbitmq-diagnostics -q listeners
rabbitmq-diagnostics -q alarms

rabbitmqctl list_queues -p orders \
  name type durable messages_ready messages_unacknowledged consumers

rabbitmqctl list_exchanges -p orders name type durable
rabbitmqctl list_bindings -p orders \
  source_name destination_name destination_kind routing_key
rabbitmqctl list_policies -p orders
rabbitmqctl list_permissions -p orders
```

Một số field tùy version. CLI sử dụng Erlang cookie, không phải AMQP user password; nếu CLI lỗi chưa đủ chứng minh data plane bị lỗi. Dùng đúng node/vhost và bảo vệ output chứa topology/identity details.

## 34. Cảnh báo quan trọng cho deployment pipeline

Không gửi alert “queue size > 0” mỗi khi có traffic bình thường. Alert production phải kết hợp impact và thời gian duy trì.

| Alert | Điều kiện minh họa | Hành động |
| --- | --- | --- |
| Topology resource absent | Queue/exchange critical missing sau reconcile | Kiểm tra CR/operator/definitions |
| Immutable declaration mismatch | Actual queue type khác desired | Dừng rollout, lập migration |
| Operator reconcile errors | CR trạng thái fail nhiều phút | Kiểm tra secret/RBAC/API |
| AMQP login failures | Rate tăng sau secret rotation | Kiểm tra secret propagation/identity |
| TLS certificate near expiry | Remaining validity dưới policy | Rotate theo overlap plan |
| No consumers with backlog | `consumers=0 && ready>0` kéo dài | Kiểm tra app rollout |
| Publisher returns | Event critical không route | Kiểm tra bindings và queue |
| Publisher IN_DOUBT | Confirm timeout/connection failures tăng | Outbox replay + quorum/network |
| Quorum queue reduced redundancy | Online members giảm dưới target | Hoãn node restart |
| Critical queue missing majority | Không đủ members commit | Phục hồi replica/network, không reset |
| DLQ age quá SLA | Poison/failed events không xử lý | Review retry, schema, replay có giới hạn |
| Secret sync stale | Secret phiên bản mới chưa tới workload | Kiểm tra controller/version và restart policy |

### Alert thiếu metrics

Một Prometheus scrape target `up=0` có thể do exporter/network; không đồng nghĩa RabbitMQ không nhận AMQP. Monitor **telemetry availability** riêng, dùng synthetic publish/consume khi cần bằng chứng data plane.

## 35. Rollback có ba tầng khác nhau

| Tầng | Phương án rollback | Rủi ro |
| --- | --- | --- |
| Node config | Trở lại `rabbitmq.conf` version trước, restart tuần tự | Phải kiểm tra release/plugin compatibility |
| Topology mutable | Restore policy/binding/permission theo state đã lưu | Có thể ảnh hưởng messages in-flight/routing |
| Secrets | Quay về credential/CA cũ khi còn hợp lệ, hoặc dùng alternate identity | Có thể bị lockout nếu rollback đã revoke |
| Queue immutable/migration | Không thể chỉ import lại file cũ; phải có migration/dual-read/cutover plan | Dữ liệu đã ghi vào queue mới và queues cũ |
| Application | Rollback Spring release/config | Event schema và consumer compatibility cần kiểm soát |
| RabbitMQ version | Theo upgrade/downgrade support matrix | Data store/feature flags có thể không hỗ trợ downgrade |

**Rollback không phải xóa queue mới rồi tạo queue cũ**. Nếu queue mới đã có message được confirm, xóa nó có thể gây mất dữ liệu. Cần giữ cả hai trong cửa sổ chuyển đổi và đối soát logical event IDs.

### Điểm dừng trước khi rollback

1. Xác định có thể quay lại configuration cũ mà không phá data/schema không.
2. Xác minh current queue ready/unacked/DLQ và active consumer/producer states.
3. Ghi event IDs đã confirm và committed.
4. Chọn rollback **config**, **traffic**, hoặc **app**, tránh đồng thời nhiều thay đổi khó truy vết.
5. Nếu thiếu quorum, **phục hồi majority trước** khi thao tác data migration.
6. Giữ incident timeline và test lại data safety sau rollback.

## 36. Incident runbook A — Đã apply definitions nhưng queue sai type

**Triệu chứng:** PR yêu cầu quorum queue, nhưng `rabbitmqctl list_queues -p orders name type` vẫn thấy classic hoặc application gặp `PRECONDITION_FAILED`.

**Nguyên nhân thường gặp:**

- Queue đã tồn tại classic từ trước; import merge không tự chuyển đổi.
- Spring `RabbitAdmin` đang declare queue theo x-arguments khác.
- Target cluster/vhost khác với pipeline đã chọn.
- Topology Operator CR bị reject immutable update.
- Một staging definitions file cũ được áp vào production.
- Gateway/API import báo success nhưng resource bất biến bị ignored.

### Xử lý

1. **Dừng rollout**, không tiếp tục tăng producers/consumers vào topology chưa đúng.
2. Xác minh target, actual type và queue depth (ready/unacked).
3. Thu thập logs/reconcile conditions và định nghĩa desired.
4. Xác định owner hiện tại (Definitions/Operator/Spring) và chặn controller xung đột.
5. Lập kế hoạch queue migration có data reconciliation.
6. Không `rabbitmqctl delete_queue` hoặc purge để “cho declare lại”.
7. Triển khai queue mới/migration khi đã có approval và backup/rollback.
8. Xác minh publisher confirms, routing, DLQ và business commits.
9. Cập nhật contract và policy gate để chặn lần sau.

**Điều kiện đóng:** queue type, bindings và policies đúng, không còn event IDs chưa được giải thích, business SLO đạt.

## 37. Incident runbook B — Secret xoay nhưng consumers không reconnect

**Triệu chứng:** sau secret rotation, Spring listener còn connection cũ hoặc reconnect lỗi `ACCESS_REFUSED`/`SSLHandshakeException`, queue `ready` tăng.

### Điều tra

1. Kiểm tra secret version trong manager và observed version của pod/controller **không xuất plaintext**.
2. Xác định lỗi authentication user/password hay TLS CA/cert/hostname.
3. Kiểm tra namespace/name/keys và RBAC của secret references.
4. Xác minh Topology Operator v1.20.0+ label/rotation requirements nếu đang sử dụng.
5. Kiểm tra management permissions/vhost và broker user status.
6. Kiểm tra app đã reload config hay vẫn dùng `CachingConnectionFactory` cũ.
7. Xác minh pods mới có thể login bằng AMQPS, không tắt TLS verification.
8. Theo dõi consumer registrations, ACK rate, publisher confirms và DLQ.

### Khôi phục

- Nếu mất overlap do revoke credential quá sớm: có thể khôi phục temporary legacy identity theo incident process, không mở quyền admin đại trà.
- Sửa secret references/controller propagation, rollout pods theo nấc và theo dõi unacked redelivery.
- Không xóa queued messages, không đổi sang AMQP autoAck.
- Xác minh idempotency khi consumers nhận lại messages sau reconnect.
- Chỉ revoke old identity sau khi mọi clients đã chuyển và ledger được đối soát.

## 38. Incident runbook C — GitOps prune làm biến mất queue

**Triệu chứng:** Queue CR bị xóa khi merge PR; queue trên RabbitMQ cũng biến mất, producer nhận mandatory returns hoặc publish vào topology khác.

### Ưu tiên

1. **Dừng GitOps pruning/automation trong phạm vi bị ảnh hưởng** theo incident policy; không tắt toàn bộ hệ thống vô điều kiện.
2. Kiểm tra CR deletion event, finalizer, `deletionPolicy` và operator version.
3. Xác định queue còn dữ liệu ở replica/storage hay đã bị xóa thực sự; **không giả định có thể undelete**.
4. Ngừng/điều chỉnh producer routing để tránh publish mất đường; dùng outbox giữ logical events.
5. Khôi phục queue/bindings theo định nghĩa đã review, không claim recovered messages nếu chỉ import definitions.
6. Phục hồi messages theo DR/outbox/ledger nếu có thể, giữ same event IDs.
7. Reconcile consumer business commits và duplicates.
8. Chặn lặp lại bằng approval gate, `retain` khi phù hợp và scoped prune controls.
9. Lưu evidence và root cause analysis.

**Không** tuyên bố restore thành công chỉ vì queue name đã xuất hiện lại. Một queue mới cùng tên **không chứa messages cũ** tự động.

## 39. Rollout secrets/definitions trong multi-cluster và disaster recovery

Nếu production có cluster A và cluster B độc lập:

- Hai clusters cần **Erlang cookies riêng**, topology ownership/permissions riêng.
- Secrets cho producer/consumer hai site có thể khác, không hard-code URI credentials vào Shovel/Federation definitions.
- Definitions import chỉ tái tạo metadata; không biến cluster B thành mirror chứa messages A.
- Shovel `on-confirm` có khả năng duplicate khi B confirm nhưng A source ACK mất.
- Federation exchange/queue có semantics riêng và reconnect; không phải replication đồng bộ tất cả queues.
- Dual-publish A/B có partial success; producer phải giữ **same event ID** và reconcile outcomes.
- DR credentials và CA trust cần phục vụ **khôi phục site**, không chỉ happy-path credential rotation.
- Khi restore từ definitions ở site khác, phải verify queue types, policies, vhosts và client endpoints.
- Ownership, deletion policies và IAM phải độc lập giữa sites để một GitOps mistake không xóa cả hai cùng lúc.

### DR exercise

```text
Assume Cluster A unavailable.
Bring up Cluster B with pinned software + storage + secrets.
Provision B topology from protected desired definitions.
Point canary producer/consumer to B.
Publish/confirm a new logical event.
Process and ACK idempotently.
Reconcile event IDs already committed on A/B with outbox/ledger.
Measure RPO and RTO.
```

Không tuyên bố RPO=0 chỉ vì definitions được copy. Data retention, broker message stores và business state cần có cơ chế riêng.

## 40. Ma trận kiểm thử pipeline trước production

| Test | Fault/đầu vào | Kỳ vọng |
| --- | --- | --- |
| JSON syntax | Definitions bị cắt hoặc sai type | CI fail, không apply |
| Unsupported broker key | `rabbitmq.conf` chứa key không hỗ trợ | Staging config validation fail |
| Unresolved secret reference | Secret name/key thiếu | Rollout dừng có nguyên nhân rõ |
| Secret exposed in PR | Password hash/URI/private key bị commit | Secret scanner fail, rotate nếu đã lộ |
| Wrong environment | Target production nhưng artifact staging | Identity/namespace/cluster guard chặn |
| Missing exchange binding | Queue tồn tại, routing không match | Canary mandatory return; không phát traffic |
| Duplicate binding rule | Hai paths tới cùng queue | Không giả định hai deliveries cho một publish |
| Immutable queue type change | Classic → quorum cùng tên | Semantic diff gate chặn, lập migration |
| Policy mismatch | TTL hoặc DLX ngoài contract | Reject/update theo review |
| Import partial apply | HTTP API lỗi giữa import | Postcondition fail, recover từ diff |
| Concurrent reconcilers | Spring và Operator cùng declare queue | Ownership check fail |
| Queue CR deleted | GitOps prune test trên lab | `deletionPolicy` đúng, alert và recovery |
| Invalid rotated password | New pods bị ACCESS_REFUSED | Canary fail, rollback secret/identity |
| TLS CA migration | Client chỉ trust CA cũ | Staged overlap/handshake test |
| Erlang cookie mismatch | Node không join cluster | Deployment dừng, không reset node |
| One node restart | Quorum queue 3 replicas | Majority giữ được, no unplanned data loss |
| Two replicas down | Quorum unavailable | Pipeline dừng, không restart tiếp |
| Consumer crash before ACK | Redelivery | Idempotent business effect |
| Consumer crash after DB commit | Duplicate delivery | Một business commit |
| Publisher confirm timeout | Network fault | Outbox `IN_DOUBT`, retry same ID |
| DLQ route missing | Poison message | Post-deploy retry/DLX test fail |
| Monitoring target missing | Prometheus scrape down | Alert telemetry, không kết luận data plane |
| Restore definitions only | Data not restored | DR test phân biệt metadata/messages |
| Successful release | Traffic canary, metrics normal | Promotion có evidence và ownership |

**Chỉ thử phá hoại trong lab/staging được cấp phép.** Không kill brokers hoặc xóa queue production để “kiểm tra pipeline”.

## 41. Bài thực hành: đưa ứng dụng orders từ lab lên staging có GitOps

**Bối cảnh:** RabbitMQ dùng topic exchange `orders.events`, quorum queue `orders.created.q` và consumer Spring Boot. Bạn cần chuẩn bị pipeline triển khai **không chứa plaintext secret**.

### Phần A — Phân loại artifact

1. Liệt kê `rabbitmq.conf`, `advanced.config`, `enabled_plugins`.
2. Liệt kê vhost, exchanges, queues, bindings, policies và runtime parameters.
3. Liệt kê Erlang cookie, AMQP credentials, TLS keys, Management API identity.
4. Chọn owner và change review cho từng artifact.
5. Xác định queue type/retention và consumer ACK contract.
6. Ghi rõ secrets nào cần rotation và nguồn sự thật.

### Phần B — Thiết kế repository và controls

1. Tạo cấu trúc Git minh họa ở mục 4 trong **bài tập riêng**, không lưu secret thật.
2. Viết non-secret topology definitions hoặc Queue/Exchange/Binding CRDs.
3. Viết CI rules chặn queue type change, destructive deletion, weak permissions.
4. Kiểm tra syntax, schema và ref consistency.
5. Viết checklist secret scan và chỉ lưu secret references.
6. Áp dụng version pinning RabbitMQ/Erlang/Operator/clients.

### Phần C — Bootstrap staging

1. Provision storage/DNS/network/secret references.
2. Tạo three-node cluster trong lab/staging có failure domains giả lập/phù hợp.
3. Kiểm tra Erlang cookie và TLS listener, không tiết lộ secret.
4. Kiểm tra node membership và quorum replicas.
5. Apply topology bằng **một owner**; nếu dùng definitions import, không trộn với Operator control plane xung đột.
6. Tạo service-account permissions và AMQP connection test.
7. Xác minh toàn bộ bindings, policy và DLQ bằng message test.

### Phần D — CI/CD change scenarios

1. Add một queue mới: post-deploy tạo đúng type, consumer test pass.
2. Đổi routing key: canary test có mandatory returns nếu route sai.
3. Đổi TTL/DLX policy: test expiration/DLQ theo contract.
4. Đổi queue type cùng tên: pipeline **block**, không delete queue.
5. Xóa Queue CR: kiểm tra deletionPolicy và destructive approval gate.
6. Rotate password: secret controller update, app reconnect, xác minh ACK/confirm.
7. Rotate TLS CA theo overlap; đo connection errors.
8. Mô phỏng partial import và kiểm tra rollback plan.

### Phần E — Data safety và hồi phục

1. Producer publish event ID ổn định và dùng confirms/returns.
2. Consumer dùng ACK sau transaction và idempotency.
3. Kill consumer sau DB COMMIT trước ACK, assert một business effect.
4. Dừng một quorum node, xác minh majority và không restart thêm node critical.
5. Xuất definitions, xác nhận **không có message data**, test phục hồi theo DR plan riêng.
6. Đối soát logical event IDs sau mỗi lỗi.
7. Theo dõi metrics, alerts, runbooks, ghi thời gian phục hồi.

### Phần F — Báo cáo nghiệm thu

Bảng báo cáo gợi ý:

| Hạng mục | Cần nộp |
| --- | --- |
| Source of truth | Repo revision + secret manager refs, không có secrets |
| Artifact inventory | Config, definitions, identities, operator CRs |
| Validation | CI results, syntax/semantics/security policy |
| Deploy order | Dependency graph, checkpoints và target cluster identity |
| Data safety | Confirms/returns/ACK/idempotency tests |
| Secret lifecycle | Rotation drill, failed-login detection, rollback |
| Destructive protection | Queue prune/migration gate, deletionPolicy |
| Drift | Actual vs desired topology/permissions |
| HA | Quorum membership before/after node restart |
| Recovery | Rollback/DR evidence, event ID reconciliation |
| Owner | Người duyệt, người trực, escalation và runbook |

### Tiêu chí đạt

Bài thực hành đạt khi người học chứng minh được **cấu hình broker, definitions và secrets có ownership/lifecycle riêng**, deploy lặp lại được, bảo vệ queue chứa dữ liệu, không lộ credentials, xử lý đúng xung đột/partial import và có bằng chứng producer/consumer hoàn tất nghiệp vụ sau rollout.

## 42. Checklist go-live ngắn gọn

### Trước deploy

- [ ] RabbitMQ/Erlang/Operator versions được pin và kiểm tra tương thích.
- [ ] SLO/RPO/RTO, failure model, queue type, retention và owner được phê duyệt.
- [ ] Non-secret configs có code review và syntax validation.
- [ ] Definitions/CRDs có semantic diff, vhost/queue/exchange/binding references đúng.
- [ ] Destructive/immutable changes có data owner approval; mặc định block.
- [ ] Không có mật khẩu, certificate private key, Erlang cookie hoặc exported user hashes trong Git/artifacts công khai.
- [ ] Secret manager references, permissions và TLS trust đã được kiểm tra.
- [ ] Một reconciler sở hữu mỗi resource.
- [ ] Broker startup dependencies và default user/bootstrap plan rõ.
- [ ] Storage/PVC, node name, Erlang cookie, quorum placement được xác minh.

### Trong deploy

- [ ] Cluster/quorum healthy trước topology change hoặc rolling node restart.
- [ ] Secrets provisioned trước khi service tương ứng cần dùng.
- [ ] Definitions apply có checkpoint và postcondition check.
- [ ] Không restart đồng thời các node giữ quorum.
- [ ] Operator CRs không bị prune ngoài scope.
- [ ] Không paste plaintext secrets vào logs/terminal.
- [ ] Canary publish/confirm/mandatory return và consume/ACK test pass.
- [ ] Giám sát connection errors, consumer registrations, DLQ và backlog.

### Sau deploy

- [ ] Actual topology, policies, queue type/replicas/permissions khớp desired.
- [ ] Rollout của Spring apps có credentials/CA trust đúng.
- [ ] Không có event IDs confirmed nhưng không thể đối soát.
- [ ] Business p95/p99 và DLQ/retry đạt SLO.
- [ ] Secret version/expiry và config revision được ghi audit mà không lộ value.
- [ ] Runbook/quorum alert/backup/DR ownership có người trực.
- [ ] Rollback/migration instructions được cập nhật và có evidence.
- [ ] Có change summary về drift, approvals và các vấn đề còn tồn đọng.

## 43. Những sai lầm phổ biến

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Đưa mọi thứ vào một `rabbitmq.conf` | Lẫn node config, topology và secrets | Tách ba luồng artifact |
| Commit Secret base64 lên Git | Lộ password/token | Secret manager + refs, scan và rotate |
| Đưa Erlang cookie vào Spring config | Lẫn trust boundary | Cookie chỉ cho nodes/CLI |
| Gộp app user và admin user | Quyền quá rộng | Least-privilege identities |
| Ghi AMQP URI có password vào Shovel definitions public | Lộ hai cụm | Protected runtime secret config |
| Tin `rabbitmqctl import_definitions` là restore messages | Không có message data | DR/outbox/ledger riêng |
| Nghĩ import sẽ xóa resources không có trong JSON | Drift tồn tại | Scope reconciliation rõ |
| Nghĩ import sẽ đổi queue type | Classic không thành quorum | Migration mới với đối soát |
| Import file lớn trên mọi node khi boot | Startup/reconcile work lặp | Post-boot import một lần |
| Không kiểm tra lỗi HTTP partial apply | Cluster ở trạng thái nửa áp dụng | Preflight diff + postconditions |
| Spring `RabbitAdmin` và Topology Operator cùng declare | Conflict/loop/permission errors | Một owner |
| Tự động prune Queue CR | Mất queue và messages | Deletion policy + approval gate |
| Coi `retain` là solution toàn diện | Queue orphan/drift vẫn tồn tại | Decommission process |
| Bỏ qua label Topology Operator secret v1.20+ | Admission/reconciliation fail | Labeled secret đúng version |
| Sửa generated secret để rotate user | Có thể không cập nhật RabbitMQ user | Rotate ở source operator quản lý |
| Secret mới đến pod = broker/client đã reload | Login thất bại khi reconnect | Rotation+rollout test |
| Xoay CA/cert đồng thời không overlap | TLS outage | Staged trust overlap |
| Restart toàn cụm khi đổi config | Mất quorum và availability | Rolling safe checkpoints |
| Tăng quyền configure để né lỗi binding | Security exposure | Provisioner identity |
| Dùng cùng password giữa dev/prod | Phạm vi compromise lớn | Per-env secrets/identities |
| Chỉ kiểm tra HTTP API status code | Có thể ignored immutable/partial import | Readback actual topology |
| Chỉ kiểm tra queue ready=0 | Bỏ qua unacked, DLQ, business state | Event ledger reconciliation |
| Dùng `autoAck=true` trong migration để drain nhanh | Có thể mất message | ACK after commit |
| Retry timeout bằng event ID mới | Duplicate business effects | Stable event ID + idempotency |
| Không có policy gate cho TTL/overflow | Message hết hạn/bị loại bất ngờ | Data contract review |
| Logs toàn bộ definitions export | Expose password hashes | Secure artifacts/sanitization |
| Đổi RabbitMQ version mà không test config/CRDs | Settings/plugins không tương thích | Pinned matrix + staging |
| Coi Cluster Operator và Topology Operator là một | Ownership sai | Phân định broker vs topology |

## 44. Câu hỏi tự kiểm tra

1. Vì sao `rabbitmq.conf`, definitions và secrets phải được deploy như ba nhóm artifact khác nhau?
2. Node configuration nào thường cần restart mới có hiệu lực?
3. Một policy có thể đổi queue type hay không? Vì sao?
4. Definitions JSON lưu message body trong queue hay chỉ metadata?
5. Khi import boot-time definitions vào node chưa khởi tạo, `guest`/`/` vhost tự tạo không?
6. Vì sao import definitions trên mọi node khi boot có thể gây công việc lặp?
7. `definitions.skip_if_unchanged` giúp gì và không giúp gì?
8. Khác nhau giữa boot-time import và HTTP API import về overwrite/mutation?
9. Điều gì xảy ra khi HTTP API import lỗi giữa chừng?
10. Vì sao “import success” không chứng minh queue có type đúng?
11. Thay `x-queue-type` trong definitions có chuyển classic queue thành quorum không?
12. Policy regular có precedence thế nào khi client hard-code `x-arguments`?
13. Operator policy giải quyết vấn đề gì và có giới hạn nào?
14. Vì sao user records `password_hash` trong definitions vẫn nhạy cảm?
15. Erlang cookie được dùng bởi Java AMQP clients không?
16. Vì sao không nên dùng cùng cookie cho nhiều clusters độc lập?
17. Secret manager đã xoay password thì Spring `CachingConnectionFactory` có tự cập nhật connection cũ không?
18. Cách dual identity A/B giúp rotate password thế nào?
19. Vì sao CA trust cần overlap khi thay server certificate?
20. Vì sao AMQPS không đồng nghĩa đã bật TLS cho Erlang distribution?
21. RabbitMQ Cluster Operator và Messaging Topology Operator khác vai trò thế nào?
22. Với Topology Operator v1.20+, secret reference cần label nào?
23. Khi User CR importCredentialsSecret dùng secret mới, operator version ảnh hưởng auto rotation thế nào?
24. Vì sao sửa generated password secret chưa chắc cập nhật user?
25. `deletionPolicy: retain` trên Queue CR giúp gì, còn rủi ro gì?
26. Vì sao không nên bật GitOps pruning toàn bộ RabbitMQ resources không thuộc Git?
27. Thế nào là “một owner cho một resource”?
28. CI semantic diff khác JSON syntax validation thế nào?
29. Khi nào cần data owner approval trước deploy?
30. Thứ tự secrets → broker → topology → clients có ý nghĩa gì?
31. Khi đổi config phải restart một node, cần xác minh những yếu tố quorum nào?
32. Publisher confirm ACK có chứng minh route đến queue đúng không?
33. Vì sao cần mandatory returns sau thay binding?
34. Timeout publisher confirm có phải chắc chắn event đã mất không?
35. Vì sao consumer phải idempotent trong quá trình rotation/rollback?
36. “Rollback definitions” có thể khôi phục message đã bị xóa không?
37. Tại sao report `kubectl apply configured` chưa đủ làm go-live gate?
38. Drift ở queue type cần xử lý bằng import lại hay migration?
39. Nếu AMQP user bị revoke quá sớm trong rolling deploy, bước khôi phục nào an toàn hơn?
40. Khi GitOps xóa queue, làm sao chứng minh business events đã được phục hồi?
41. Nếu DR site được tạo bằng definitions, còn thiếu những loại dữ liệu nào?
42. Runbook nào cần có trước khi bắt đầu tự động hóa secret rotation?

## 45. Ghi nhớ

**Triển khai RabbitMQ đúng cách phải phân biệt ba luồng:** `rabbitmq.conf` quản lý **node runtime**; definitions/Topology Operator quản lý **metadata và topology**; secret manager quản lý **credentials và private key**. Chúng có owner, restart/reconcile semantics, permission và rollback khác nhau. Không dùng Git như kho plaintext secrets hoặc dùng import definitions như một nút “reset cluster”.

Definitions import thường **merge**, không xóa mọi object dư và không tự sửa thuộc tính queue bất biến. HTTP import có thể **partial apply**, còn nhiều node cùng boot-time import có thể tạo công việc lặp. Trong Kubernetes, **Cluster Operator** sở hữu broker, **Topology Operator** sở hữu topology, và xóa CR có thể xóa RabbitMQ resource: phải hiểu `deletionPolicy`, version requirements và ownership trước GitOps pruning.

Một pipeline an toàn gồm **preflight schema/semantic/security checks → secret injection → cluster/quorum verification → topology provisioning → Java/Spring canary confirms/returns/ACK → business reconciliation → progressive rollout**. Secrets rotation cần overlap và kiểm tra reconnect; node config changes cần rolling update bảo vệ quorum; queue type changes cần migration và không thể rollback bằng một import JSON.

**Tiêu chí cuối cùng không phải “CI xanh” hoặc “queue hiện diện”, mà là trạng thái broker/topology đúng, credentials không lộ, producer có confirms, consumer ACK sau business commit, không có logical event ID không giải thích được, và business SLO thực tế phục hồi.**

## Tài liệu tham khảo chính thức

- [RabbitMQ — Configuration](https://www.rabbitmq.com/docs/configure)
- [RabbitMQ — Schema Definition Export and Import](https://www.rabbitmq.com/docs/definitions)
- [RabbitMQ — HTTP API Reference: Definitions](https://www.rabbitmq.com/docs/http-api-reference)
- [RabbitMQ — rabbitmqadmin v2](https://www.rabbitmq.com/docs/management-cli)
- [RabbitMQ — Policies and Operator Policies](https://www.rabbitmq.com/docs/policies)
- [RabbitMQ — Queues and Optional Arguments](https://www.rabbitmq.com/docs/queues)
- [RabbitMQ — Authentication and Authorization](https://www.rabbitmq.com/docs/access-control)
- [RabbitMQ — Credentials and Passwords](https://www.rabbitmq.com/docs/passwords)
- [RabbitMQ — TLS Support](https://www.rabbitmq.com/docs/ssl)
- [RabbitMQ — Clustering](https://www.rabbitmq.com/docs/clustering)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Production Deployment Guidelines](https://www.rabbitmq.com/docs/production-checklist)
- [RabbitMQ — RabbitMQ Cluster Operator](https://www.rabbitmq.com/kubernetes/operator/using-operator)
- [RabbitMQ — Messaging Topology Operator](https://www.rabbitmq.com/kubernetes/operator/using-topology-operator)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Reliability](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring)
- [RabbitMQ — Backup and Restore](https://www.rabbitmq.com/docs/backup)
- [RabbitMQ — Upgrading](https://www.rabbitmq.com/docs/upgrade)
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/)
- [Spring Boot — AMQP RabbitMQ](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
