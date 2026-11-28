# Diễn tập phục hồi, luân phiên secret và rà soát quyền định kỳ trong RabbitMQ

## 1. Tình huống mở đầu: một thay đổi nhỏ có thể trở thành sự cố lớn

Bài thuộc chương **Vận hành và nâng cấp** của module **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ**. Mục tiêu chung của module là xây dựng hệ thống nhắn tin bất đồng bộ với RabbitMQ, nắm exchange, queue, binding, routing và cơ chế gửi/nhận qua Java hoặc Spring AMQP; thực hành publisher confirms, consumer acknowledgements, retry, dead-letter, quorum queue, giới hạn tải, bảo mật và vận hành cluster.

Giả sử hệ thống đơn hàng chạy trên ba RabbitMQ nodes:

- Producer `orders-api` gửi sự kiện vào exchange `shop.orders.events`.
- Quorum queue `shop.orders.work` có ba members A/B/C; consumer Spring Boot ack sau DB commit.
- Một DLQ `shop.orders.dlq` giữ các events cần phân tích.
- Một ứng dụng ngoài cụm dùng Dynamic Shovel để gửi audit events đến broker ở khu vực khác.
- Cluster dùng AMQPS/TLS, service users riêng, passwords lưu trong secret manager/Kubernetes Secrets.
- Ngày diễn tập DR, đội vận hành phát hiện bản `definitions.json` đã lưu nhưng không có dữ liệu messages.
- Cùng ngày, chứng chỉ broker sắp hết hạn; một tài khoản cũ có `configure=.*` trên toàn vhost và client vẫn còn kết nối lâu dài.

Ba việc tưởng tách biệt — **diễn tập phục hồi**, **luân phiên secret** và **rà soát quyền** — thực chất nằm trên cùng đường kiểm soát rủi ro:

1. Quy trình phục hồi cần quyền admin/backup và credentials đủ để tái dựng service.
2. Luân phiên credentials có thể đóng connections, làm publish confirms trở thành `UNKNOWN` và gây consumer redelivery.
3. Thu hồi quyền có thể làm producer/consumer không hoạt động ngay khi failover nếu ứng dụng chưa được cấp đúng ACL.
4. Nếu chỉ xác minh Pod Ready hoặc import definitions thành công, có thể bỏ sót event chưa được phục hồi, DLQ tồn đọng và quyền quá rộng.

**Mục tiêu vận hành** là chứng minh được **khả năng phục hồi nghiệp vụ**, có thể **thay bí mật không gây mất dữ liệu**, và biết **ai có quyền làm gì trên từng vhost** tại mọi thời điểm.

### 1.1. Kết quả học tập

Sau bài học, bạn có thể:

1. Phân biệt HA/failover, definitions-only restore, cold data backup, outbox replay và DR toàn cluster.
2. Thiết kế diễn tập có giả thuyết, phạm vi, điểm dừng, bằng chứng, owner, RPO/RTO và postmortem.
3. Xác minh metadata Khepri, quorum queue/stream majority, classic queue data placement và bản backup đúng node identity.
4. Lập quy trình luân phiên **RabbitMQ internal user password**, service-account blue-green, token OAuth/LDAP, TLS server/client certificate và CA.
5. Hiểu vì sao thay password hoặc permission chưa chắc ngắt được AMQP connection đã tồn tại; biết cách chủ động đóng/revoke theo runbook.
6. Biết `ssl:clear_pem_cache()` và điểm khác nhau giữa certificate reload, CA trust rollover và Erlang cookie.
7. Xác định quyền `configure/write/read` là regex theo **vhost**, phân biệt topic permissions và management tags.
8. Lập baseline/diff bằng CLI/definitions export không phơi credential hashes hoặc Shovel/Federation connection URIs.
9. Bảo vệ Spring Boot/Java publisher confirms và consumer ACK/idempotency trong suốt rotation và DR.
10. Viết ma trận kiểm thử, dashboard và checklist audit theo chu kỳ.

> **Phạm vi phiên bản:** Căn cứ các hướng dẫn RabbitMQ **4.3+/4.4** và Spring AMQP/Boot cho **AMQP 0-9-1**. Từ RabbitMQ 4.3, Khepri là metadata store duy nhất; nội dung Erlang cookie, Operator/Kubernetes và OAuth/LDAP phải được áp dụng theo đúng release và phương án triển khai. Không dùng lệnh reset/xóa PVC để “diễn tập” trên production.

## 2. Ba vòng lặp vận hành và điểm giao nhau

```mermaid
flowchart LR
    A["DR & recovery drill"] --> D["Evidence: RPO/RTO, confirms, business IDs"]
    B["Secret/cert rotation"] --> E["Evidence: new auth works, old sessions revoked"]
    C["Least-privilege review"] --> F["Evidence: expected access, denied unwanted access"]
    D --> G["Release / incident readiness"]
    E --> G
    F --> G
    G --> H["Tạo action items, audit logs, cải tiến runbook"]
    H --> A
    H --> B
    H --> C
```

Ba vòng lặp có **cùng tiêu chí dữ liệu**: không mất event đã cần giữ, không double-apply side effect, không mở rộng quyền hơn mức cần thiết, và có thể truy vết chính xác hành động thay đổi.

| Vòng lặp | Thời điểm thường dùng | Hành động | Bằng chứng đầu ra |
| --- | --- | --- | --- |
| Recovery drill | Theo lịch + sau topology/upgrade lớn | Khôi phục node/cluster, replay | RPA/RTA, event IDs, queue health |
| Routine secret rotation | Theo policy và trước expiry | Chuyển credential/cert mới, ngắt cũ | New connections success, old identities revoked |
| Emergency rotation | Ngay sau nghi lộ secret | Cô lập, revoke, rotate, điều tra | Incident timeline, no unauthorized access |
| Access review | Định kỳ và khi owner/job thay đổi | Inventory, approval, giảm/thu hồi quyền | ACL diff, approvals, negative tests |
| Restore-after-change | Sau rotate/ACL updates | Test backup restore với secrets mới | Restore vẫn thành công, không dùng bí mật đã thu hồi |

**Tần suất:** Ví dụ công ty chọn DR canary hằng tháng, full restore drill mỗi quý và audit quyền mỗi quý; đó là **chính sách nội bộ minh họa**, không phải RabbitMQ quy định mọi tổ chức phải theo chu kỳ này. Emergency rotations kích hoạt khi có dấu hiệu compromise, không chờ lịch.

## 3. Bốn loại sự cố phải phân biệt trước khi “khôi phục”

### 3.1. Không phải cứ broker không nhận traffic là mất dữ liệu

| Failure | Điều còn có thể đúng | Hướng phục hồi |
| --- | --- | --- |
| Một RabbitMQ node crash, quorum còn 2/3 | Quorum queue vẫn có majority; publishers reconnect | Failover/rejoin node; giữ PVC/nodename |
| Quorum queue mất 2/3 members | Khepri cluster có thể còn healthy nhưng queue unavailable | Phục hồi đúng queue members |
| Classic queue owner mất ổ đĩa | Cluster biết queue definition, message copy có thể mất | DR/backup/event replay |
| Sai TLS/AMQP credential | Queue/cluster vẫn tồn tại | Sửa client trust/identity, không restart broker |
| Disk/memory alarms | Broker chủ động backpressure | Sửa capacity, backlog, ingress |
| Đã xóa queue hoặc purge nhầm | Replicas có thể cùng phản ánh logical deletion | Backup độc lập + journal/replay |
| Toàn cluster/storage site mất | Chỉ còn offsite backup/standby/journal | Full DR, RPO/RTO thật |
| Consumer DB down | Ready/Unacked tăng, broker còn chạy | Sửa DB/backoff/prefetch, không khôi phục broker vô ích |
| Secret cũ bị lộ | App vẫn chạy nhưng truy cập trái phép có thể tiếp tục | Revoke identity/close sessions + điều tra |

Không lấy `readinessProbe` hoặc `rabbitmq-diagnostics ping` làm bằng chứng mọi queue/event có thể xử lý: các health checks chỉ bao phủ một lớp.

### 3.2. RabbitMQ có metadata và message data riêng

- **Definitions JSON** chứa vhosts, users (nếu internal auth), permissions, exchanges, queues, bindings, policies, runtime parameters; **không chứa payload/backlog/stream records**.
- RabbitMQ data directories có `msg_stores` cho classic queue messages, `quorum` cho quorum queues và `stream` cho stream log records.
- RabbitMQ **4.3+ Khepri** lưu cluster metadata với Raft, **không** mang toàn bộ queue messages.
- Quorum queues/streams có replication và leader riêng; mỗi queue/stream group có majority riêng, **không đồng nhất** với cluster metadata majority.
- Sao lưu RabbitMQ message storage theo hướng dẫn chính thức cần dừng node; trong cluster replicated, nên phối hợp dừng toàn cụm để có checkpoint phù hợp; raw disk restore yêu cầu **đúng node name** cũ.
- Import definitions vào cluster rỗng tạo queues/exchanges/policies, **không phục hồi messages cũ**.

### 3.3. Các chỉ tiêu phải đưa vào diễn tập

- **RPO:** lượng business events tối đa có thể mất hoặc cần tái tạo theo thời gian/sequence.
- **RTO:** thời gian chấp nhận từ incident đến khi messaging nghiệp vụ đạt mức phục vụ đã cam kết.
- **RPA/RTA:** recovery point/time thực đạt trong lần diễn tập.
- **Publish outcome:** confirmed, nacked, returned/unroutable hay UNKNOWN sau disconnect.
- **Consumer outcome:** delivered, ACKed, redelivered, idempotently skipped, dead-lettered.
- **Data reconciliation:** sự khác nhau giữa source event journal, RabbitMQ message state, consumer inbox và business DB commit.

Đừng chấp nhận báo cáo “khôi phục xong vì tất cả pods Ready”: chưa có bằng chứng các events đã được xử lý hoặc replay.

## 4. Asset inventory: phải biết mình đang bảo vệ gì

### 4.1. Bảng kiểm kê tham khảo

| Asset | Ví dụ | Owner / nơi quản lý | Khi DR/rotation cần biết |
| --- | --- | --- | --- |
| RabbitMQ cluster | `rabbitmq-orders-prod` | Platform SRE | Nodes, versions, AZs, disk/PVC mapping |
| Metadata | Khepri, vhosts, policies | Platform/IaC | Import/export, majority |
| Quorum queue | `orders.work` | Order team | Members, majority, delivery-limit/DLX |
| Classic queue | `emails.fast` | Notification team | Node data owner, HA tradeoff |
| Stream | `audit.events` | Audit team | Retention, offsets, replica topology |
| Producer identity | `orders-publisher-v1` | Order API | Write permission, secret location |
| Consumer identity | `orders-consumer-v1` | Order worker | Read permission, ACK/idempotency |
| Admin identity | `platform-rabbit-admin` | SRE IAM | Approval, MFA where backed by IdP |
| Monitoring identity | `rabbit-observer` | Observability | Monitoring UI/API tag, read-only needs |
| Shovel/Federation link | `region-b-mirror` | Integration | Source/destination URI secrets, TLS trust |
| Broker TLS certificate | SANs cho broker hosts | PKI/Operator | Expiry, CA trust, reload |
| Client mTLS certificate | CN/SAN mapping | App owner/PKI | `EXTERNAL` auth, validity, trust |
| Erlang cookie | Cluster distribution secret | Platform | Same cookie on all nodes, access to disk |
| Kubernetes Secret | `orders-amqp-credentials` | Secret Manager/Operator | Key mapping, projected volume vs env var |
| Backup set | Definitions + cold data/journal | Backup team | Encryption, checksum, same nodenames |
| App DB/outbox/inbox | Order SQL DB | Application team | Event IDs, transaction state, replay |

**Tài sản không nằm trong RabbitMQ** như secrets ở external IdP, database backup, DNS, CAs và clients phải có owner riêng. Nếu chúng mất, khôi phục broker thành công vẫn chưa khôi phục nghiệp vụ.

### 4.2. Phân nhóm secrets và độ nguy hiểm

| Secret | Mục đích | Có thể đổi một mình? | Hậu quả nếu xử lý sai |
| --- | --- | --- | --- |
| RabbitMQ internal user password | AMQP/Management login | Có, nhưng clients phải chuyển đồng bộ | Connection failures, confirm UNKNOWN |
| OAuth access token | Login qua OAuth 2 / backend | Theo IdP/token issuer | Token invalid, 401/403 |
| LDAP password/bind credentials | External auth service | Theo IAM backend | Authentication mất |
| Broker server cert/key | TLS server identity | Có thể reload PEM cache | New TLS handshakes fail |
| Client certificate/key | mTLS / `EXTERNAL` identity | Phải phối hợp broker trust + client | Auth fail hoặc sai username mapping |
| CA trust bundle | Chứng minh chain/issuer | Cần overlap trong chuyển CA | Toàn bộ TLS peers có thể mất trust |
| Erlang cookie | Erlang distribution/CLI inter-node authentication | **Không** như app password | Cluster/CLI mất kết nối nếu cookie lệch |
| Shovel/Federation URI credentials | Cross-system AMQP | Có source và destination | Integration link mất, duplicate/missing |
| TLS private key password | Giải mã key file | Phụ thuộc deploy/reload | Broker không mở TLS listener |
| Definitions JSON backup | Có thể chứa user password hashes, URI secrets | Rotation không tự scrub file cũ | Backup leak vẫn chứa dữ liệu nhạy cảm |

**Phân biệt:** Thay một user password không liên quan trực tiếp đến Erlang cookie. Không được dùng một “rotate all” script thiếu phân loại làm thay đổi cả hai.

## 5. Lập lịch GameDay có kiểm soát

### 5.1. Một kế hoạch diễn tập có thể kiểm toán

Một ticket GameDay tối thiểu cần:

1. **Mục tiêu có thể kiểm chứng:** ví dụ khôi phục một quorum queue sau mất một node mà không mất event đã confirm.
2. **Giả thuyết:** cluster 3-node có majority 2/3 và consumer idempotent tiếp tục xử lý được.
3. **Mức độ phá vỡ:** node/pod, disk/PVC, full cluster, credentials, TLS hay routing.
4. **Environment:** cluster test tách biệt production; không dùng message chứa PII.
5. **Owner:** incident commander, RabbitMQ operator, application owner, security/IAM, observer.
6. **Change window & approvals:** rõ ai được dừng node, thay ACL/secret hoặc import definitions.
7. **Baseline:** phiên bản, nodes, replica members, queues, connections, Ready/Unacked, confirm/ACK rates, DLQ, disk alarms.
8. **Preconditions:** majority healthy, backups hợp lệ, app outbox/inbox được bật, eventId tracking.
9. **Fault injection và stop conditions:** không vượt blast radius; có cách dừng test.
10. **Recovery procedure:** runbook gắn version, không tự ứng biến reset cluster state.
11. **Evidence:** log timestamps, metrics, tập event IDs, kết quả positive/negative auth tests.
12. **Pass/Fail:** RPA/RTA, business SLO, duplicate prevention, secret revoke evidence.
13. **Cleanup:** thu hồi identities/permissions test, xóa only lab resources theo owner.
14. **Postmortem/action items:** owner, deadline, regression test và ngày diễn tập lại.

### 5.2. Các tầng cần đo trong một GameDay

```mermaid
flowchart LR
   A["Ingress: API/DB/outbox"] --> B["Publisher: confirms/returns"]
   B --> C["RabbitMQ: exchange/routing"]
   C --> D["Queue: quorum members/Ready/Unacked"]
   D --> E["Consumer: delivery/ACK/retry"]
   E --> F["Business DB/inbox"]
   G["Secrets + TLS + ACL"] -.-> B
   G -.-> E
   H["Backup/Restore + Journal"] -.-> C
   H -.-> F
```

Nếu bạn chỉ thấy một publish confirm được trả về, vẫn chưa chứng minh consumer DB commit. Nếu chỉ có consumer ACK, vẫn chưa biết outbox có event pending hay publisher `NO_ROUTE`. Nếu chỉ xem TLS handshake success, chưa biết user có write/read permissions đúng.

### 5.3. Stop conditions không được vi phạm

- Có nguy cơ làm mất majority của quorum queue hoặc Khepri metadata.
- Lab bắt đầu tác động shared production endpoint/production credentials.
- Disk pressure, memory alarms, connection storms vượt ngân sách đã duyệt.
- Publisher nacks/confirm UNKNOWN tăng và không còn nguồn event replay.
- Test tạo side effects thật như charge tiền/gửi email/ghi DB production.
- Không thể đối soát event IDs hoặc mất logs/traces cần cho evidence.
- Không có owner có quyền khôi phục nếu environment không trở lại bình thường.

**Cấm diễn tập bằng `rabbitmqctl reset`, xóa PVC, purge queue production hoặc kill hai members của quorum group 3 node đồng thời** chỉ vì muốn tái hiện lỗi.

## 6. Bốn mức diễn tập phục hồi: cần làm từ nhẹ đến khó

| Mức | Bài test | Bài học | Dữ liệu bắt buộc |
| --- | --- | --- | --- |
| 1 — Client reconnect | Chặn mạng AMQP, rotate identity trên test | Recovery, confirms UNKNOWN, redelivery | Publisher/consumer evidence |
| 2 — Node failover | Dừng một node trong quorum 3 members | Majority/leader re-election, N-1 capacity | Raft status, event IDs |
| 3 — Topology rebuild | Restore definitions lên cluster rỗng | Schema backup khác message backup | Queue counts=0, replay source |
| 4 — Full DR | Mất cả cụm test, cold data restore hoặc journal replay | RPO/RTO và true business recovery | Point-in-time, outbox/inbox reconciliation |

**Cần kiểm tra cả con đường “không thể phục hồi”:** nếu source journal hết retention hoặc backup là JSON-only, nêu rõ data gap thay vì giả vờ zero RPO.

## 7. Runbook GameDay A — Mất một RabbitMQ node khi đang có traffic

### 7.1. Baseline và preflight

```bash
# Chỉ đọc: CLI chạy với quyền platform và đúng cluster test.
rabbitmq-diagnostics cluster_status
rabbitmq-diagnostics check_if_node_is_quorum_critical

# Kiểm tra đúng queue/stream trong scope:
rabbitmq-queues quorum_status -p /shop orders.work
rabbitmq-streams stream_status -p /shop audit.events

# Đếm Ready/Unacked theo queue:
rabbitmqctl list_queues -p /shop \
  name type messages_ready messages_unacknowledged consumers
```

Ghi số node members đang hoạt động, queue leader location, publisher confirm p95 và queue backlog. Với cluster 3 members, nếu đã mất một node thì **không dừng node thứ hai**.

### 7.2. Thực hiện tại cluster test

1. Dùng producer có persistent messages và publisher confirms, phát một tập eventId không trùng.
2. Bắt consumer ACK **sau DB transaction**, inbox dedupe với unique eventId.
3. Dừng có kiểm soát một node test (không phải production) đã vượt qua quorum preflight.
4. Quan sát quorum queue bầu leader mới, client reconnect và timeouts.
5. Ghi publisher confirm outcomes: ACK, NACK, returned hay UNKNOWN.
6. Ghi consumer redeliveries/duplicates; xác minh DB side effect không bị nhân đôi.
7. Khởi động lại node với **đúng data volume/nodename**, đợi follower catch-up.
8. Xác minh tất cả critical queues/streams, Khepri metadata, alarms và N-1 headroom.
9. Tính RTA/RPA theo event journal, không chỉ theo Pod Ready.
10. Dừng kịch bản nếu thiếu majority; dùng recovery runbook thay vì tiếp tục inject faults.

### 7.3. Sự khác biệt giữa queue types

- **Quorum queue:** replication giúp tiếp tục khi còn majority; ack/reconfirm/duplicate handling vẫn là trách nhiệm ứng dụng.
- **Classic queue:** message data thường nằm trên một node; mất node owner có thể làm queue unavailable, không tự có copy ở peers.
- **Stream:** các stream/partition groups có replica/leader riêng, offset tracking và retention; cần kiểm tra clients topology-aware và replay trong retention.

## 8. Runbook GameDay B — Chỉ còn definitions và event journal

### 8.1. Điều muốn chứng minh

Một file definitions có thể giúp **dựng lại topology**, không có hàng nghìn messages Ready, Unacked, DLQ hay stream records. Nếu không có cold data backup, phải có nguồn event IDs để replay.

### 8.2. Trình tự lab

```bash
# Source cluster TEST:
rabbitmqctl export_definitions /secure/lab/source-definitions.json

# Target cluster TEST mới, không có message data:
rabbitmqctl import_definitions /secure/lab/source-definitions.json

# Chỉ đọc state target:
rabbitmqctl list_queues -p /shop \
  name type messages_ready messages_unacknowledged consumers
```

1. Publish E-01…E-100 và giữ source event journal.
2. Export definitions, lấy checksum, review users/URI parameters và redact khi sang target.
3. Tạo target cluster độc lập có plugins/CA/service identities thích hợp.
4. Import definitions, xác minh queue/exchange/binding/policy.
5. Kiểm tra target queue **không có E-01…E-100** dù queue names giống nhau.
6. Replay chọn lọc theo eventId/journal và consumer inbox checkpoint.
7. Đảm bảo producer có publisher confirms + mandatory returns, không đánh dấu delivered khi kết quả UNKNOWN.
8. Dedupe ở consumer/DB; ACK sau commit.
9. Báo cáo RPA/RTA, số events replay, DLQ, duplicates skipped và data gaps.
10. Không gọi `definitions.json` là “complete RabbitMQ message backup”.

## 9. Runbook GameDay C — Cold data restore và giới hạn node identity

### 9.1. Khi nào cần?

Khi muốn khôi phục raw RabbitMQ messages/stream data từ filesystem thay vì replay từ business journal. RabbitMQ yêu cầu node được **dừng trước khi backup messages**, và đối với replicated queues nên có coordinated cluster stop để có điểm chụp nhất quán.

### 9.2. Kế hoạch

1. Dùng cluster test độc lập, xác nhận RabbitMQ/Erlang versions.
2. Ghi **đúng nodenames** và node data directory/PVC mapping của từng node.
3. Tạm dừng producer/consumer traffic, ghi event IDs + DB checkpoint.
4. Dừng broker nodes theo supported stop/backup procedure; xác nhận đã ngừng ghi.
5. Sao chép full data directory của từng node vào immutable backup set, hash/checksum.
6. Restore trên environment có **cùng nodenames** và supported versions; không tự đổi queue Raft identities.
7. Khởi động phối hợp đủ nodes để Khepri metadata majority và quorum queue/stream majority phục hồi.
8. Kiểm tra classic queue owners, quorum members/leader, stream records/offsets.
9. Đối soát event IDs với business journal/DB: snapshot có thể làm event đã commit tái xuất hiện.
10. Chỉ sau khi reconciliation và business SLO đạt, báo `DR_RESTORED`.

**Không** chụp live PVC snapshots rồi tự coi đó là RabbitMQ application-consistent backup. Một lệnh `tar`/`rsync` thành công không chứng minh restored queue logs đúng Raft checkpoint.

## 10. Runbook GameDay D — Truy cập sai quyền và chứng chỉ hết hạn

### 10.1. Kịch bản kết hợp

- Producer cũ vẫn dùng password cũ trên connection đã mở;
- Producer mới dùng secret được rotate nhưng thiếu `write` permission trên exchange;
- Broker TLS certificate được thay nhưng chưa clear PEM cache;
- Consumer có TLS truststore cũ, chưa trust CA mới;
- Pod health check TCP vẫn pass;
- Queue Ready tăng dù broker Node/Service có vẻ khỏe.

### 10.2. Dấu hiệu cần kiểm tra

```text
TLS:
  connection handshake fails / unknown CA / hostname SAN mismatch

AMQP authN:
  ACCESS_REFUSED during login, user disabled/deleted

AMQP authZ:
  ACCESS_REFUSED / NOT_ALLOWED when publish/consume/declare

RabbitMQ broker:
  listener 5671 accepts TCP, cluster healthy

Application:
  publisher confirm UNKNOWN on disconnect,
  consumer requeue/redelivery after reconnect,
  business success counter stalls
```

### 10.3. Quy trình test

1. Xác minh baseline TLS valid, app có authN/authZ đúng.
2. Tạo user/secret phiên bản mới, cấp quyền **hữu hạn** theo vhost.
3. Canary producer/consumer dùng identity mới, kiểm tra cả positive/negative tests.
4. Thay broker cert/key hoặc CA trong lab, áp dụng reload đúng tất cả nodes.
5. Buộc clients reconnect an toàn để kiểm tra new TLS handshakes.
6. Thu hồi old user/cert theo runbook, xác minh old connections không còn và old secret không thể login.
7. Ghi confirms/returns, redeliveries, outbox pending và business DB idempotency.
8. Tạo báo cáo lessons learned về blast radius và thứ tự rotate.

### 10.4. Tiêu chí đạt

- Target server certificate được trình bày và xác thực đúng CA/SAN.
- New client identity xác thực thành công nhưng chỉ được quyền cần thiết.
- Old identity **không** mở được connection mới hoặc duy trì connection trái phép.
- Message IDs không bị mất hoặc double-apply trong giai đoạn cutover.
- Có owner/incident rollback mà không rollback sang credential đã lộ.

## 11. Phân loại rotation: không có một lệnh chung cho mọi secret

### 11.1. Bốn lớp secret chính

| Lớp | Ví dụ | Điều kiện để rotation thành công |
| --- | --- | --- |
| **Application credential** | Internal user password, external OAuth token | New credentials hợp lệ, client reconnect đúng, old session bị revoke |
| **Transport identity** | TLS server cert, client mTLS cert/private key | New CA/SAN/EKU pass; trust overlap; PEM cache được nạp lại |
| **Cluster control-plane** | Erlang cookie, peer identity | Toàn bộ nodes và CLI có shared secret đồng nhất, không mất Khepri quorum |
| **Integration secret** | Dynamic Shovel/Federation URI, external broker auth | Cả source/destination services và links chuyển đồng bộ, tránh duplicate/loss |

**Đừng** chạy một script ghi Kubernetes Secret mới và coi tất cả consumers, publishers, RabbitMQ nodes và Shovel links đã nhận secret mới. Có thành phần đọc env vars **chỉ khi process start**, thành phần đọc file mount có trễ cập nhật, và có thành phần cache TLS PEM trong Erlang runtime.

### 11.2. Rotation phải có trước, trong và sau

**Trước:**

1. Inventory owner/identity/vhost/scope, nơi lưu và thời hạn secret;
2. Xác minh cluster/quorum/queue/stream health, Ready/Unacked và producer confirms;
3. Lấy backup/definitions có kiểm soát, lưu securely;
4. Kiểm tra client dependency map: Spring apps, monitoring, CLI, Shovel, Federation, plugins;
5. Xác định credential/new CA/role version **có được chấp nhận đồng thời** với bản cũ trong giai đoạn overlap hay không;
6. Xác định rollback credential có thể dùng được, trừ khi cũ đã compromise;
7. Đảm bảo metrics/event-ID reconciliation và người trực xử lý.

**Trong:**

8. Provision secret/cert mới theo policy, không ghi plaintext vào Git/CI logs;
9. Canary một consumer/producer hoặc một broker listener/node tương ứng;
10. Chuyển ứng dụng theo batches, theo dõi auth errors, reconnect, confirms UNKNOWN và redelivery;
11. Chỉ sau khi xác minh new connections, revoke old identity/credential/trust anchor;
12. Kiểm tra existing connections và stale Kubernetes pods/sidecars/long-lived Java clients.

**Sau:**

13. Negative test: old credential không còn đăng nhập được hoặc còn connection.
14. Positive test: new credential chỉ được phép publish/consume đúng scope.
15. Verify message IDs/DB commits, DLQ/outbox, alert baseline.
16. Update secret inventory, next rotation date, backup escrow và incident notes.
17. Thu hồi temp privileged user/permissions đã cấp cho change window.

### 11.3. Phân biệt “rotate completed” với “stored Secret updated”

```mermaid
flowchart LR
    A["Generate new secret"] --> B["Secret manager / Kubernetes update"]
    B --> C["Runtime nhận secret mới"]
    C --> D["Client tạo AMQP/TLS connection MỚI"]
    D --> E["AuthN + AuthZ pass / broker accepts"]
    E --> F["Old sessions/credential revoked"]
    F --> G["Publish confirms + consumer ACK + business SLO pass"]
```

Nếu chỉ có A/B, chưa thể tuyên bố rotation hoàn thành. Nếu D/E pass mà F fail, secret cũ có thể vẫn được sử dụng trên sessions lâu dài. Nếu F pass mà G fail, rotation đã tác động reliability của pipeline.

## 12. Rotation nội bộ: đổi mật khẩu của cùng một RabbitMQ user

### 12.1. Khi nào chọn thay password tại chỗ?

Đội muốn giữ nguyên username `orders.publisher`, không cần đổi ACL hoặc owner. RabbitMQ internal authentication backend lưu user/password hash trong metadata store.

RabbitMQ tài liệu hướng dẫn:

- Đổi password bằng `rabbitmqctl change_password` hoặc HTTP `PUT /api/users/{user}`;
- Chủ động đóng existing connections (ví dụ user-scoped connections) để buộc chúng xác thực lại;
- Đảm bảo applications discover credentials mới và reconnect/restart phù hợp.

**Quan trọng:** đổi password **không tự đóng** các kết nối AMQP đã được authenticated từ trước. Vì vậy, một connection cũ có thể tiếp tục publish/consume cho đến khi đóng, tùy thời gian sống và quyền đã cache. Cần phối hợp toàn bộ app fleet.

### 12.2. Mẫu runbook tại chỗ

**Preflight** (read-only):

```bash
rabbitmqctl list_users
rabbitmqctl list_user_permissions orders.publisher

# Xem các connections theo authenticated user:
rabbitmqctl list_connections name user state vhost
```

**Kế hoạch:**

1. Tạo mật khẩu mới bằng secret manager, đảm bảo độ dài/entropy theo policy.
2. Chuẩn bị new credential trong secret store; không log plaintext hoặc truyền qua ticket.
3. Lập change window để publisher/consumer có thể reconnect có kiểm soát.
4. Cập nhật internal user password bằng approved admin API/CLI, dùng cơ chế tránh secrets trong shell history/process arguments.
5. Bật/config new credentials trong apps và thực hiện rolling reconnect/restart theo cách từng app hỗ trợ.
6. Kiểm tra auth success của **new connections**, confirm/return callbacks và consumer reconnect.
7. Chủ động đóng những existing connections còn dùng identity/secret cũ sau khi new fleet đã sẵn.
8. Negative test old password; xác minh không còn client instance giữ old secret.
9. Ghi auth errors, reconnect duration, publish UNKNOWN, redelivery, DLQ và business counts.

**Cú pháp tham khảo, KHÔNG ghi secret thật trong script/log:**

```text
rabbitmqctl change_password <username> <new_password>
HTTP PUT /api/users/{username}  # tài liệu HTTP API

# Chú ý: CLI password argument có nguy cơ lộ qua shell history,
# logs hoặc process list. Dùng secret manager/API được kiểm soát.
```

Nếu change password và clients chưa kịp dùng secret mới, new connections sẽ fail. Nếu đồng thời đóng existing connections trước khi apps sẵn, có thể tạo outage. Vì vậy phương án tại chỗ phải có kế hoạch **chuyển client đồng bộ** hoặc chọn chiến lược blue-green dưới đây.

### 12.3. Đóng kết nối theo user, không đóng cả cluster

Theo RabbitMQ Management HTTP API, có thể đóng mọi kết nối AMQP đang authenticated bằng **một username**, ví dụ:

```bash
# Chỉ trong change window và sau khi xác minh đúng user.
# rabbitmqadmin v2 cần config HTTPS/admin credentials an toàn:
rabbitmqadmin close user_connections --username "orders.publisher.old"

# Tương đương group khác của rabbitmqadmin v2:
rabbitmqadmin connections close_of_user --username "orders.publisher.old"
```

Ở trường hợp **đổi mật khẩu cùng username**, closing all connections của username đó sẽ tác động cả new sessions đang chạy; cần tránh bằng cách thay đổi có thứ tự hoặc sử dụng new username để dễ phân biệt. Đừng chạy `rabbitmqctl close_all_connections --global` để rotate một account.

Nếu Management API không có mặt, có thể điều phối app restart/reconnect và dùng `rabbitmqctl close_connection` cho từng connection PID sau khi đã kiểm tra mapping user. Một số tài liệu có nhắc `rabbitmqctl close_all_user_connections` nhưng danh sách CLI commands hỗ trợ có thể khác theo release; **ưu tiên kiểm tra CLI version thực tế** và dùng user-scoped Management API khi được hỗ trợ.

### 12.4. Tại sao kiểm tra “password cũ login fail” vẫn chưa đủ?

- Một Java connection đã mở có thể không login lại khi password thay đổi;
- AuthZ checks có thể được cache per connection/channel;
- Một pod cũ dùng stale env var chỉ lỗi khi reconnect, chưa bị lộ ra ngay;
- RabbitMQ Management UI session/HTTP client có thể có token/cookie riêng theo backend;
- Shovel/Federation connections cũng có thể tồn tại với old credentials.

**Bằng chứng đúng:** old new-login fails **và** old connections đã bị đóng hoặc được phê duyệt kết thúc; app connections mới đang dùng version được cho phép và business traffic vẫn đúng.

## 13. Blue-green service accounts: giảm downtime và dễ thu hồi

### 13.1. Ý tưởng

Thay vì sửa password của `orders.publisher.v1` đang dùng trên hàng trăm pods, tạo `orders.publisher.v2` có permission giống hoặc **hẹp hơn**.

```mermaid
sequenceDiagram
    participant SEC as Secret manager / IAM
    participant MQ as RabbitMQ
    participant APP as Publisher fleet
    SEC->>MQ: Create orders.publisher.v2 + least-privilege ACL
    SEC-->>APP: Provision credential v2 (canary)
    APP->>MQ: New connection v2, publish E-1
    MQ-->>APP: Publisher confirm / return info
    Note over APP: Rollout thêm pods sang v2
    SEC->>MQ: Close v1 sessions sau verify cutover
    SEC->>MQ: Delete v1 user / revoke v1 rights
    Note over APP,MQ: Negative test old identity fails; business stable
```

Ưu điểm: dễ phân biệt old vs new connections theo username, có thời gian test ACL, giảm blast radius. Nhược điểm: có thời gian **hai identities cùng tồn tại**, cần giới hạn overlap và kiểm toán chính xác.

### 13.2. Ví dụ cấp quyền publisher hẹp

Giả sử platform đã provision exchange `shop.orders.events` và queue/bindings. Publisher chỉ cần publish tới exchange ấy.

```bash
# CHỈ LAB/được phê duyệt. Password được cấp qua kênh an toàn,
# không ghi vào ví dụ hay shell history.
# rabbitmqctl add_user orders.publisher.v2 <secure-password>

rabbitmqctl set_permissions -p /shop orders.publisher.v2 \
  '^$' '^shop\.orders\.events$' '^$'

rabbitmqctl list_user_permissions orders.publisher.v2
```

Ba regex theo thứ tự `configure write read`:

- `configure=^$`: không tự declare/delete queues/exchanges;
- `write=^shop\.orders\.events$`: được publish tới đúng exchange;
- `read=^$`: không subscribe queues.

Phần này có điều kiện: nếu publisher còn **dynamic topology declaration** hoặc sử dụng default exchange `amq.default`, permission requirements có thể khác. Nên provision topology trước bằng admin/IaC để runtime publisher không cần `configure=.*`.

### 13.3. Ví dụ cấp quyền consumer hẹp

```bash
# Consumer dùng pre-provisioned queue shop.orders.work.
rabbitmqctl set_permissions -p /shop orders.consumer.v2 \
  '^$' '^$' '^shop\.orders\.work$'

rabbitmqctl list_user_permissions orders.consumer.v2
```

Consumer chỉ `read` queue đã tồn tại; nếu app tự declare queue/binding, `configure` hoặc `write` bổ sung có thể cần cho chính operation đó. Ưu tiên **tách quyền provisioning** sang Job/IaC account, tránh cấp `.*` cho runtime worker.

### 13.4. Thứ tự blue-green thực tế

1. Inventory quyền cũ và security owner; không copy `.*` thiếu suy nghĩ.
2. Tạo new user, password/secret và permissions theo vhost.
3. Chạy canary publisher/consumer có both positive và negative access tests.
4. Rolling update apps, đảm bảo confirmations/ACK/retry/DLQ bình thường.
5. Kiểm tra user-specific connections v1 giảm dần.
6. Sau expiration/cutover deadline, đóng toàn bộ user v1 connections.
7. Xóa user v1; RabbitMQ docs nêu **deleting user** cũng đóng connections thuộc user.
8. Kiểm tra v1 không thể login, v2 không thể truy cập trái phép vhosts/queues khác.
9. Thu hồi old secrets từ vault/Kubernetes/CI, revoke temp tokens.
10. Ghi audit, next rotation và regression test.

**Nếu đang xử lý suspected compromise**, không giữ overlap dài để tiện triển khai. Ưu tiên cô lập/revoke user lộ và chấp nhận controlled interruption khi cần.

### 13.5. Chiến lược rollback

- **Routine rotation:** Nếu v2 canary lỗi vì permissions quá hẹp, tạm dừng rollout và sửa ACL v2 theo approved requirements; v1 có thể được giữ trong overlap ngắn khi chưa bị compromise.
- **Emergency leak:** Tuyệt đối **không rollback sang v1 đã lộ**. Cần cấp v3 mới, harden IAM, điều tra sessions.
- **Message safety:** Publisher confirm UNKNOWN cần outbox retry; consumer ACK loss có thể redeliver. Không hứa exactly-once chỉ từ username swap.

## 14. Emergency rotation khi nghi lộ credential

### 14.1. Khác routine rotation ở đâu?

Routine rotation tối ưu tính liên tục. Emergency rotation tối ưu **ngăn sử dụng trái phép** và bảo toàn bằng chứng incident. Trình tự tùy threat model, nhưng phải có owner Security và khả năng đóng/revoke ngay.

**Mẫu phản ứng:**

1. Xác định phạm vi lộ: internal RabbitMQ user, Management API admin, Shovel URI, cert private key hay Erlang cookie?
2. Thu thập audit logs, connection metadata (peer host, user, client properties, TLS details) nhưng tránh in secret value.
3. Với **user internal bị lộ**, tạo identity thay thế qua quy trình khẩn cấp hoặc revoke/deleting compromised user ngay, lưu rõ ảnh hưởng đến apps.
4. RabbitMQ docs: **delete_user** đóng các existing connections của user đó; `clear_permissions` không bảo đảm lập tức cắt sessions vì authZ cache.
5. Nếu identity có quyền admin, kiểm tra definitions drift, users mới, policies, exchanges, bindings, dynamic Shovel/Federation parameters và queue deletions.
6. Rotate mọi linked secret đã nằm trong definitions export/log/CI artifact bị lộ.
7. Khôi phục services theo outbox/consumer idempotency, điều tra unauthorized publish/consume/exfiltration.
8. Negative test compromised identity và thu hồi API tokens, credentials, certificates trong trust chain nếu bị lộ.
9. Ghi incident timeline, actions, owner, evidence và root cause.
10. Không public full definitions file/connection URLs/logs có credentials để nhờ debug.

### 14.2. Các trường hợp cần phân biệt

| Secret bị lộ | Biện pháp bổ sung |
| --- | --- |
| Producer password | Revoke user/close sessions, scan logs unauthorized publishes |
| Consumer password | Revoke sessions, audit unauthorized reads/data exposure |
| Management admin | Review toàn cluster definitions/users/tags/permissions, revoke privilege |
| TLS **server private key** | Issue new keypair, rotate cert, xét revoke previous cert |
| TLS **client key** | Revoke/deny client cert; theo dõi mTLS auth username mapping |
| CA **private key** | Chuyển trust root, revoke certificates issued bởi CA bị lộ |
| Erlang cookie | Coi là cluster control-plane compromise; dùng coordinated cluster security incident plan |
| Shovel/Federation URI | Rotate ở cả source/destination identities, scrub exported parameters |

Không xóa toàn bộ RabbitMQ metadata/queues để “reset quyền” khi đang xử lý leaked admin account. Điều này có thể phá hủy messages mà không khắc phục nguyên nhân token/phishing/secret distribution.

## 15. TLS server certificate/key rotation không nhất thiết restart

### 15.1. RabbitMQ TLS PEM cache

RabbitMQ documentation hướng dẫn:

1. **Thay certificate, private key và CA bundle files trên disk** bằng nội dung mới hợp lệ;
2. **Xóa TLS certificate/private key PEM cache trên từng node**.

Nếu không clear, TLS runtime có thể dùng key/cert cũ cho tới khi internal cache hết hạn. Lệnh official:

```bash
# CHANGE: đúng node đã cập nhật cert/key và có quyền CLI quản trị.
rabbitmqctl eval -n rabbit@node-a 'ssl:clear_pem_cache().'
rabbitmqctl eval -n rabbit@node-b 'ssl:clear_pem_cache().'
rabbitmqctl eval -n rabbit@node-c 'ssl:clear_pem_cache().'
```

Lệnh ở trên là cơ chế **nạp lại PEM cache**, không phải thay nội dung file cho bạn. Cần đảm bảo files được cập nhật tại đường dẫn broker đang dùng và PEM/cert-key pair hợp lệ. **Không chạy lệnh thay vì kiểm tra CA, SAN, file permissions và secret mounts.**

### 15.2. Kiểm tra certificate trước và sau

```bash
# Kiểm tra file X.509 public certificate không cần in private key:
openssl x509 -in /secure/certs/server.crt -noout \
  -subject -issuer -dates -ext subjectAltName

# Kiểm tra broker đang phục vụ certificate nào ở SNI/host:
openssl s_client -connect rabbit-a.internal:5671 \
  -servername rabbit-a.internal \
  -showcerts
```

`s_client` chỉ giúp xem handshake/cert; để xác minh **đầy đủ trust**, cần client configured trusted CA, peer hostname/SAN validation, EKU và AMQP authentication. Không tắt `verify_peer` hoặc bỏ hostname verification để “qua canary”.

**Đường đi chuẩn:** CA chain được trust → SAN chứa hostname client kết nối → server private key khớp certificate → time validity/EKU → AMQP login và vhost ACL đúng.

### 15.3. Existing connections có thay certificate ngay không?

Không. TLS server cert mới thường được dùng cho **handshakes mới** sau khi PEM cache được refresh; các existing TLS sessions đã established không thương lượng lại certificate tức thì.

Do vậy cần:

- Canary **new connection** trên từng broker node;
- Rolling client reconnect khi policy yêu cầu toàn bộ sessions dùng identity mới;
- Theo dõi certificate fingerprint/issuer/expiry từ live handshakes;
- Không restart brokers toàn cụm chỉ để thử certificate nếu docs hỗ trợ reload;
- Nếu **old certificate private key compromised**, cần plan revoke/cut sessions, không chỉ update file.

### 15.4. RabbitMQ Cluster Operator TLS Secret

Với Operator, broker TLS config có thể dùng:

```yaml
apiVersion: rabbitmq.com/v1beta1
kind: RabbitmqCluster
metadata:
  name: orders-rabbitmq
spec:
  tls:
    secretName: rabbitmq-server-tls
    caSecretName: rabbitmq-client-ca
    disableNonTLSListeners: true
```

Đây chỉ là phần CR minh họa, cần thêm resources/storage/security settings đúng môi trường.

RabbitMQ Cluster Operator docs: cập nhật TLS Secret chứa `tls.crt`/`tls.key`, mounted files sẽ được pod nhận sau một khoảng trễ; có thể gọi `ssl:clear_pem_cache()` trên **mọi node** để thúc đẩy refresh. Kết quả phụ thuộc cách mount secret, Operator version và node caching; phải kiểm tra end-to-end handshakes.

**Kubernetes Secret được dùng qua environment variables không tự cập nhật trong process đang chạy.** Nếu app dùng env var cho trust/password thì cần rolling restart/reinitialization thích hợp.

## 16. CA rollover và mTLS client certificate: hai chiều phải phối hợp

### 16.1. Vì sao đổi CA đột ngột gây outage?

Broker đổi certificate server được ký bởi CA-new, nhưng Java client chỉ trust CA-old ⇒ TLS hostname/cert chain verification fail, dù TCP readiness pass.

Ngược lại, nếu broker mTLS yêu cầu client cert do CA-old ký mà bạn thay broker trust bundle sang **chỉ** CA-new trước khi clients rotate ⇒ các client mTLS cũ bị từ chối.

### 16.2. Chiến lược CA overlap thường dùng

```mermaid
flowchart LR
   A["Phase 0: CA-old trusted"] --> B["Phase 1: Trust CA-old + CA-new"]
   B --> C["Phase 2: Issue server/client certs from CA-new"]
   C --> D["Phase 3: Verify fresh TLS handshakes"]
   D --> E["Phase 4: Revoke CA-old / remove old trust"]
```

1. Kiểm tra CA-private-key security, expiration và chain path.
2. Mở rộng trust bundles ở cả broker (nếu verify client certs) và clients (nếu verify server certs) để **tin cả hai CA** trong overlap.
3. Chỉ sau khi trust updates đã đến các nodes/pods cần thiết mới thay server/client certificates.
4. Clear PEM cache từng RabbitMQ node hoặc refresh mount theo supported mechanism.
5. Test server SAN, EKU, chain; test client cert identity extraction theo `EXTERNAL` nếu dùng.
6. Reconnect các clients có truststore/certificate snapshot cũ; xác minh per-node handshakes.
7. Sau khi không còn old certs được sử dụng, **loại bỏ CA-old** khỏi trust bundles theo change window.
8. Nếu CA-old đã compromise, không kéo dài overlap tiện lợi; follow incident PKI revocation plan.

**Rủi ro:** `ssl:clear_pem_cache()` reload server certificate/key/CA files phù hợp, nhưng không cập nhật **Java truststore đã nạp trong một JVM connection factory** hay secret từ env var. Client phải tự reload/restart tùy thư viện.

### 16.3. RabbitMQ mTLS `EXTERNAL` là authN, không phải tự động authZ

Ví dụ broker TLS + mTLS:

```ini
listeners.ssl.default = 5671
ssl_options.cacertfile = /etc/rabbitmq/certs/client-ca.pem
ssl_options.certfile = /etc/rabbitmq/certs/server.pem
ssl_options.keyfile = /etc/rabbitmq/certs/server-key.pem
ssl_options.verify = verify_peer
ssl_options.fail_if_no_peer_cert = true

# Khi plugin rabbitmq_auth_mechanism_ssl đã enable:
auth_mechanisms.1 = EXTERNAL

# Subject DN mapping mặc định; review yêu cầu client identity.
ssl_cert_login_from = distinguished_name
```

Cần enable đúng plugin **`rabbitmq_auth_mechanism_ssl`** cho `EXTERNAL`. Client cert được verify và identity mapping phải khớp RabbitMQ user/authorization backend tương ứng. **Thấy client cert hợp lệ không có nghĩa được publish tới mọi exchange**; vhost permissions/topic permissions vẫn phải đúng.

### 16.4. Negative tests cho mTLS

- No client cert khi `fail_if_no_peer_cert=true` ⇒ handshake reject.
- Cert issuer không được trust ⇒ reject.
- Cert expired/not-yet-valid ⇒ reject.
- Cert có SAN/EKU không phù hợp ⇒ fail theo verification policy.
- Client `EXTERNAL` username mapping sai ⇒ AMQP auth fails.
- Auth succeeds nhưng queue read permission bị chặn ⇒ consume fails.
- Cert v1 revoked nhưng TLS sessions v1 còn tồn tại ⇒ đánh giá session close/cache behavior.

RabbitMQ trust store plugin có whitelist refresh riêng; TLS session caching có thể cho phép session resume mà bỏ qua kiểm tra whitelist mới. Với yêu cầu revoke immediate, phải xem `ssl_options.reuse_sessions=false` hoặc các biện pháp được docs khuyến nghị.

## 17. Erlang cookie: không luân phiên như user password

### 17.1. Cookie dùng để làm gì?

Erlang cookie là shared secret cho **Erlang distribution**, giúp RabbitMQ nodes và CLI tools xác thực để kết nối inter-node. Nó **không** phải AMQP password của `orders-api`.

RabbitMQ yêu cầu cluster nodes dùng **cùng cookie**. Cookie thường nằm trong file `.erlang.cookie` có owner-only permissions (ví dụ `0600` trên Unix), hoặc được cung cấp qua phương án Operator/secrets tương ứng.

Nếu node A dùng cookie-new còn B/C dùng cookie-old, chúng có thể không xác thực được Erlang distribution; CLI checks cũng có thể fail khi cookie không khớp. Khi Khepri và queue groups yêu cầu majority, một thay đổi sai có thể khiến cả cluster kẹt.

### 17.2. Runbook có kiểm soát cho cookie

**Không áp dụng “đổi cookie từng Pod như đổi TLS cert”.** Kịch bản này có blast radius cao:

1. Định nghĩa lý do (routine vs suspected compromise) và kế hoạch security incident.
2. Kiểm kê toàn bộ cluster nodes, CLI hosts, backup scripts, Kubernetes Secrets và peer discovery config.
3. Xác nhận queue/stream majority, full cluster backup/inventory, khả năng replay và downtime window được phê duyệt.
4. Chuẩn bị shared cookie mới trong secret manager, bảo đảm cùng value được cấp cho **tất cả nodes và CLI runtime**.
5. Dùng **release-specific documented maintenance/restart sequence** (có thể cần coordinated stop) để tránh mixed cookies và mất cluster majority.
6. Test trong cluster cô lập trước; không tự sửa file cookie trên một node đang chạy rồi tin rằng cluster an toàn.
7. Sau restart, kiểm tra cluster membership, Khepri majority, quorum/stream leaders, publisher confirms và consumer ACK.
8. Thu hồi old cookie material khỏi secret stores, backup access paths, diagnostics artifacts theo policy.
9. Nếu cookie đã compromise, điều tra nguy cơ node/CLI access và privilege escalation, không chỉ tạo chuỗi mới.

**Không đưa một “one-liner thay Erlang cookie không downtime”** khi không có bảo đảm tương thích cho RabbitMQ/Erlang/Operator release cụ thể. Trong bài này yêu cầu dừng tại change approval và runbook đúng nền tảng.

## 18. Kubernetes Secrets và Spring Boot: cập nhật secret chưa đủ

### 18.1. Secret injection thường gặp

Một Spring Boot AMQP 0-9-1 app có thể nhận credentials qua environment variables:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-worker
spec:
  replicas: 2
  selector:
    matchLabels:
      app: orders-worker
  template:
    metadata:
      labels:
        app: orders-worker
    spec:
      containers:
        - name: worker
          image: registry.internal/orders-worker:release
          env:
            - name: SPRING_RABBITMQ_USERNAME
              valueFrom:
                secretKeyRef:
                  name: orders-amqp-credentials
                  key: username
            - name: SPRING_RABBITMQ_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: orders-amqp-credentials
                  key: password
```

YAML là fragment chỉ minh họa AMQP env binding; production phải thêm readiness, resources, volumes, Pod Security, TLS truststore, Secret RBAC và image digest.

**Quan trọng:**

- Kubernetes Secret ở **env vars** được snapshot khi container start. Thay Secret **không sửa các env vars** trong container đang chạy.
- Projected secret volume có cơ chế cập nhật file eventually, nhưng app/Java SSLContext/RabbitMQ connection factory có thể **không tự reload**.
- Spring `CachingConnectionFactory` giữ AMQP connections; đổi Kubernetes Secret không tự buộc AMQP reauthenticate.
- Thực hiện rolling restart/reconfiguration theo app contract, không làm toàn fleet disconnect cùng lúc.

### 18.2. Spring Boot kết nối RabbitMQ an toàn

```yaml
spring:
  rabbitmq:
    addresses: rabbit-a.internal:5671,rabbit-b.internal:5671,rabbit-c.internal:5671
    virtual-host: /shop
    ssl:
      enabled: true
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 16
        concurrency: 2
```

Credentials từ `SPRING_RABBITMQ_USERNAME`/`SPRING_RABBITMQ_PASSWORD` ở runtime. Đây là cấu hình Spring Rabbit AMQP 0-9-1; với **Spring Boot 4.x** phải dùng starter AMQP 0-9-1 phù hợp (`spring-boot-starter-rabbitmq`), tránh nhầm generic AMQP 1.0.

**Sau rotation, test:**

1. New pod tạo TLS/AMQP connection thành công với secret mới.
2. Publisher confirms OK, mandatory return xử lý unroutable.
3. Consumer nhận và ACK sau DB commit; idempotency skip khi redeliver.
4. Old pod đã drain/shutdown và old AMQP connections không còn.
5. Metrics Ready/Unacked, DLQ/outbox age không vượt baseline.
6. Auth failures và TLS failures quay về mức expected.

### 18.3. Operator và secret ownership

RabbitMQ Cluster Operator có cơ chế riêng để mount TLS Secret, tạo/manage credentials và reconcile resources. **Không chỉnh thủ công StatefulSet do Operator quản lý** để rotate; thông số cần đi qua `RabbitmqCluster` CR và cơ chế Secret/Operator docs đã xác minh.

- `spec.tls.secretName` và `spec.tls.caSecretName` là các Secret khác nhau về mục đích.
- Mặc định bật TLS có thể **không tắt plaintext listener**; dùng `spec.tls.disableNonTLSListeners=true` nếu policy yêu cầu.
- Server TLS Secret thay đổi có thể được pods pick up rồi clear PEM cache, nhưng cần test trên mỗi node.
- Nếu dùng cert-manager/CSI cho inter-node mTLS, rotation có lifecycle khác RabbitMQ client certificate.
- Nếu authN dựa external OAuth/LDAP, việc rotate không nằm hoàn toàn trong internal RabbitMQ user store.

## 19. Luân phiên secrets trong Shovel, Federation và quản lý definitions

### 19.1. Dynamic Shovel/Federation là client AMQP thực sự

RabbitMQ Shovel và Federation có thể tạo **outgoing AMQP connections** từ broker tới broker khác. Chúng không chỉ là metadata vô hại.

- Dynamic Shovel runtime parameter có thể chứa `src-uri` và `dest-uri` với username/password.
- Federation upstream parameters có thể chứa `uri` và nhiều endpoints.
- TLS CA/SAN trust phải đúng ở **cả link source và destination**.
- Khi rotate một side, link còn giữ connection cũ có thể tiếp tục chạy cho đến reconnect.
- Việc thay runtime parameter có thể làm connection restart, publish outcomes/ACK timing ảnh hưởng duplicates.
- `ack-mode=on-confirm` giúp source ACK sau destination confirm theo plugin semantics, nhưng không tạo exactly-once across brokers.

### 19.2. Runbook integration identity

1. Inventory link owner, vhost, source/destination URLs, protocol, TLS mode, queue/exchange permissions.
2. Không export unredacted definitions sang ticket; `parameters` có thể lộ URI secrets.
3. Tạo service identities mới ở **mỗi cluster đích** theo least privilege.
4. Positive test new identity source `read`/destination `write` phù hợp; negative test unauthorized queues.
5. Prepare runtime parameter/secret value mới; không để plaintext URI xuất hiện trong CLI history.
6. Chuyển một link canary với bounded traffic, giám sát `ack-mode`, link health, source Unacked, destination Ready và confirms.
7. Khi link mới ổn định, đóng/thu hồi sessions liên quan identity cũ ở từng cluster.
8. Xóa/revoke old users, old URI parameter values, Secret revisions không còn hợp lệ.
9. Theo dõi DLQ, returns, duplicate event IDs và business state sau cutover.
10. Lưu audit artifact **đã scrub**, không giữ full URI chứa password trong bài lab report.

### 19.3. Không dùng import definitions để “đổi secret hàng loạt”

RabbitMQ definitions export chứa schema (users, queues, exchanges, policies, dynamic parameters) và có thể chứa password hashes. Khi import full definitions sang môi trường khác:

- Không có message bodies được copy;
- Federation/Shovel link có thể được kích hoạt với **endpoint production cũ**, tạo dữ liệu chảy sai nơi;
- User hashes/cũ permissions có thể được mang theo ngoài ý muốn;
- Không thay Java secret truststores/CA files/Operator Secrets ở target.

Khi dựng DR target, dùng **scrubbed definitions** và secret manager độc lập. Rabbitmqadmin v2 hỗ trợ:

```bash
# Chỉ export trên môi trường được phép và vào vùng file bảo vệ.
rabbitmqadmin definitions export \
  --file /secure/review/topology-scrubbed.json \
  --transformations exclude_users,exclude_permissions,exclude_runtime_parameters
```

Transformation giúp giảm exposure, nhưng vẫn phải rà soát queue names, policies, hostnames, plugin metadata và thông tin nhạy cảm nằm ngoài các sections đó.

## 20. Access review: ba quyền `configure`, `write`, `read`

### 20.1. RabbitMQ permissions được gắn theo từng virtual host

RabbitMQ internal authorization sử dụng **ba regex** cho từng user trong **một vhost**:

| Permission | Thao tác tiêu biểu | Rủi ro nếu `.*` quá rộng |
| --- | --- | --- |
| `configure` | Declare/delete queue/exchange và resource config | App có thể tạo/xóa objects hoặc làm topology drift |
| `write` | Publish vào exchange, một số binding/queue operations | Gửi messages sang resource ngoài scope |
| `read` | Basic.consume/basic.get từ queue, một số binding/exchange operations | Đọc dữ liệu queues trái phép |

**Không nhầm `configure` với permission của filesystem hay Kubernetes.** Nó là quyền RabbitMQ đối với **tên resources trong vhost**.

`rabbitmqctl set_permissions -p /shop orders.publisher '^$' '^shop\.orders\.events$' '^$'` nghĩa là:

- Không được configure resources;
- Chỉ write vào exchange có tên khớp chính xác;
- Không được read bất kỳ queue resource nào.

### 20.2. Permission regex là regex, không phải glob

```text
Sai:
  shop.orders.*        # dấu "." khớp bất kỳ ký tự, "*" lặp kí tự trước

Đúng hơn để khớp một resource chính xác:
  ^shop\.orders\.events$

Đúng hơn để giới hạn một namespace đã được duyệt:
  ^shop\.orders\.[a-z0-9_-]+$

Không cấp quyền:
  .*                   # mọi resource trong vhost
trừ khi role được phê duyệt rõ ràng và audit định kỳ.
```

Ví dụ `^$` không khớp tên resources thông thường; RabbitMQ docs dùng nó để **chặn** quyền trên các resources. Cần xét riêng default exchange `amq.default`, server-generated queues `amq.gen...` và protocol/plugin semantics khi app sử dụng RPC/reply-to.

### 20.3. Vhost isolation và giới hạn

Vhost là namespace logic và ranh giới permission cho AMQP resources. Nhưng:

- Không phải CPU/disk quota isolation tuyệt đối; nhiều vhosts có thể cùng share cluster capacity.
- User có thể được cấp quyền ở **nhiều vhosts**; phải audit theo cả user→vhosts.
- Management administrator có quyền quản trị ngoài phạm vi AMQP resource regex, cần review riêng.
- Dynamic Shovel/Federation có liên kết nhiều vhosts/clusters, không chỉ quyền local.
- Nếu app bật default topology auto-declare, cần provisioning permission phù hợp; không “cho tạm `.*` mãi mãi”.

### 20.4. Topic permissions thêm một lớp xét routing key

Với **topic exchanges**, RabbitMQ có topic authorisation dựa trên routing keys, cấu hình theo vhost/user/exchange bằng `set_topic_permissions`.

```bash
# LAB: producer chỉ được publish routing keys orders.created.*.
rabbitmqctl set_topic_permissions -p /shop orders.publisher.v2 \
  shop.orders.events '^orders\.created\..+$' '^$'

rabbitmqctl list_topic_permissions -p /shop
rabbitmqctl list_user_topic_permissions orders.publisher.v2
```

Hai regex cuối lần lượt điều khiển topic **write/read** theo routing key. Topic authorization là lớp **bổ sung** khi được cấu hình, không thay vhost resource permission. Với các protocol khác (MQTT, STOMP) semantics có khác biệt; đọc docs đúng plugin khi audit.

**Kiểm thử cả hai chiều:**

- Publish `orders.created.eu` ⇒ allowed khi resource write + topic write đều pass.
- Publish `payments.refunded` ⇒ denied khi key không khớp.
- Publish vào exchange khác ⇒ denied theo resource permission.
- Consume queue khác ⇒ denied theo resource read permission.

### 20.5. User tags khác vhost permissions

RabbitMQ user tags như `administrator`, `monitoring`, `management` quyết định khả năng truy cập/những thao tác trong **Management UI/HTTP API**, không tự cấp resource `read/write/configure` trên AMQP vhost.

- Service producer/consumer thường **không cần management tags**.
- Monitoring users nên chỉ có tag/permissions cần để quan sát theo policy.
- Admin tags phải được quản lý như privileged identities, có approval/break-glass.
- Không coi user có tag `management` là được tự động publish mọi exchange, cũng không coi user không có tags là không thể publish.
- External authN/authZ plugins có thể map roles khác; audit theo backend thực.

Ví dụ xóa Management tags thừa (mutation chỉ trong lab/change được phê duyệt):

```bash
rabbitmqctl list_users

# Set zero tags cho service user:
rabbitmqctl set_user_tags orders.publisher.v2
```

## 21. Kiểm toán định kỳ bằng CLI và definitions diff

### 21.1. Thu thập baseline read-only

```bash
# Inventory cluster/user/vhosts:
rabbitmq-diagnostics cluster_status
rabbitmqctl list_users
rabbitmqctl list_vhosts

# Per-vhost grants:
rabbitmqctl list_permissions -p /shop

# Topic grants:
rabbitmqctl list_topic_permissions -p /shop

# Per-user grants trên các vhosts:
rabbitmqctl list_user_permissions orders.publisher.v2
rabbitmqctl list_user_topic_permissions orders.publisher.v2

# Dựa vào connection metadata để biết account còn được sử dụng:
rabbitmqctl list_connections name user vhost state peer_host
```

Các lệnh trên cần quyền CLI tương ứng. Output có thể chứa usernames/hostnames nên **không phát tán nguyên file** ra kênh không được cấp quyền. `list_connections` chỉ thể hiện sessions hiện tại; không chứng minh account không có scheduled client trong giờ khác.

### 21.2. Snapshot definitions và diff có kiểm soát

```bash
# File full definitions có thể chứa password hashes và URI credentials:
rabbitmqctl export_definitions /secure/audit/definitions-full.json

# Không được in toàn file ra terminal/ticket.
# Sau xử lý bằng tool được phê duyệt:
rabbitmqadmin definitions export \
  --file /secure/audit/definitions-scrubbed.json \
  --transformations exclude_users,exclude_permissions,exclude_runtime_parameters
```

**Hai loại snapshot phục vụ mục tiêu khác nhau:**

1. Full encrypted definitions dùng cho DR/security evidence, giới hạn người có quyền truy cập.
2. Sanitized topology diff dùng để review public-ish IaC (nhưng vẫn cần rà soát metadata nội bộ).

Nếu mục tiêu là **audit users/permissions**, đừng xóa hai sections này khỏi **bản kiểm toán nội bộ** rồi kết luận không có privilege drift. Có thể xuất một bản ACL report riêng đã che username nhạy cảm, nhưng phải giữ đủ mapping identity/permissions cho người phê duyệt.

### 21.3. Những câu hỏi audit phải trả lời

| Câu hỏi | Evidence | Finding mẫu |
| --- | --- | --- |
| Ai có `administrator` tag? | `list_users` + owner register | Service account không nên có admin tag |
| Ai có `configure=.*`? | `list_permissions` | Runtime worker được phép xóa queue |
| Ai có `read=.*` ngoài scope? | User/vhost matrix | Data exfiltration risk |
| Ai có wildcard `write=.*`? | Grant regex | Producer publish vào exchange bất kỳ |
| Có service user dùng chung nhiều apps? | Inventory + connection metadata | Không xác định blame/owner |
| Có account mồ côi? | Owner mapping, deployment configs, login events | Offboarding chưa xong |
| Có topic permissions bị bỏ qua? | `list_topic_permissions` | Topic exchange cho keys rộng |
| Có access tới vhost ngoài nghiệp vụ? | `list_user_permissions` | Cross-tenant risk |
| Có old credentials còn active sessions? | Connections theo user + rotation records | Rotation chưa kết thúc |
| Secrets có expiry/rotation date? | Secret manager metadata | Không có lịch rotate |
| App chứng thực qua LDAP/OAuth? | External backend config/IdP | Không thể audit chỉ từ RabbitMQ internal users |
| Shovel/Federation link nào dùng admin account? | Parameter inventory (scrubbed) | Excess privilege remote |
| Có lộ password hashes trong CI? | Backup artifact access logs | Backup secret leakage |
| TLS CA/cert sắp hết hạn? | PKI monitoring/handshake checks | Cert expiry outage risk |
| Erlang cookie được lưu ở đâu? | Platform secret inventory | Cookie lộ/readable rộng |
| Break-glass account còn được dùng sau incident? | Approved access records | Privileged session chưa revoke |

### 21.4. Cách so diff không gây false alarm

- Normalize JSON khi diff; order của arrays/maps có thể khác mà semantics không đổi.
- So sánh theo `(vhost,user,configure,write,read)` và `(vhost,user,exchange,topic_read,topic_write)`.
- Tách **expected changes** có change request khỏi unapproved drift.
- Policy change có thể làm TTL/DLX/delivery limit thay đổi mà user regex không đổi.
- Phân biệt LDAP/OAuth external access với internal RabbitMQ users.
- Đừng xóa account chỉ vì không thấy connection tại thời điểm chạy lệnh: có thể là scheduled batch/DR account.
- Mọi quyền thừa cần owner xác nhận, hạn chót revoke, có negative test và audit trail.

## 22. Phân chia identities theo nguyên tắc least privilege

### 22.1. Một ma trận vai trò minh họa

| Identity | Configure | Write | Read | Management tag | Ghi chú |
| --- | --- | --- | --- | --- | --- |
| `orders.publisher` | `^$` | `^shop\.orders\.events$` | `^$` | Không | Chỉ publish |
| `orders.consumer` | `^$` | `^$` | `^shop\.orders\.work$` | Không | Chỉ consume pre-provisioned queue |
| `orders.dlq.triage` | `^$` | Theo nhu cầu replay, có review | `^shop\.orders\.dlq$` | Không nếu API không cần | Không xoá/purge tùy tiện |
| `topology.provisioner` | Đúng tên patterns | Theo binding ops | Theo binding ops | Có thể cần privileged automation scope | Chạy IaC, ngắn hạn |
| `rabbit.observer` | `^$` | `^$` | `^$` | `monitoring` theo policy | Dashboard/metrics |
| `platform.admin` | Do policy quản trị | Do policy | Do policy | `administrator` | Break-glass/approval |
| `federation.source` | `^$` | Theo link direction | Theo queue/exchange | Không | Chỉ scope link |
| `shovel.destination` | `^$` | Destination exchange | `^$` | Không | Chỉ publish remote |

Lưu ý các binding-related operations đôi khi đòi cả `read` và `write` trên các resources; không áp dụng máy móc bảng trên cho một provisioning client tự tạo binding/exchange. Tách runtime identities khỏi topology owner giúp ít exceptions.

### 22.2. Tại sao không dùng một admin account cho mọi service?

Nếu 50 apps dùng chung `rabbit.admin`:

- Không biết app nào gửi message sai hoặc đọc queue trái phép;
- Rotate một password làm gián đoạn 50 services cùng lúc;
- Mất credential đồng nghĩa mất quyền toàn cluster;
- Không giới hạn được blast radius theo vhost;
- Không hỗ trợ audit owner/lifecycle rõ ràng;
- Federation/Shovel links có thể tái sử dụng admin trên broker khác.

**Nên:** một service identity cho một trust boundary/workload, có owner, vhost/regex hẹp, expiry policy và observable connection metadata.

### 22.3. Vhost permissions vẫn cần network/TLS controls

Least privilege hiệu quả khi có nhiều lớp:

1. AMQPS/TLS peer verification, không chấp nhận `verify_none` trong production.
2. Network segmentation/firewall/Kubernetes NetworkPolicy.
3. Identity mạnh, secrets trong manager, không hardcode `amqp://user:password@host` vào code/repo.
4. Vhost isolation + resource regex + topic permissions khi phù hợp.
5. Management tags tối thiểu, HTTP API/TLS được bảo vệ.
6. RabbitMQ operator policies/guardrails về queue capacity/backpressure theo yêu cầu vận hành.
7. Logs/audit và metrics để phát hiện bất thường.
8. Backup encryption/retention/offsite access.
9. Business idempotency và DR source of truth.

### 22.4. Không test quyền bằng cách “thử xóa queue production”

Negative test phải **an toàn**:

- Dùng app test user cố publish tới canary exchange ngoài scope ⇒ bị từ chối;
- Dùng test user cố basic.consume canary queue ngoài scope ⇒ bị từ chối;
- Dùng test user cố declare một canary queue ngoài pattern ⇒ bị từ chối;
- Dùng test account kiểm tra không thể truy cập Management admin endpoint;
- Không dùng prod business message/body, không delete real queues hoặc purge dữ liệu.

## 23. Chu kỳ kiểm toán và quy trình phê duyệt

### 23.1. Một lịch minh họa

| Chu kỳ | Hoạt động | Owner |
| --- | --- | --- |
| Hàng ngày | Alert auth failures, TLS expiry, pending outbox/DLQ, disk alarms | On-call |
| Hàng tuần | Kiểm tra accounts mới, failed logins, privileged sessions | Security/Platform |
| Hàng tháng | Canary recovery + test new/old credential reconnect, drift report | SRE + App |
| Hàng quý | Full ACL recertification theo vhost/user/topic, rotate routine secrets | IAM + System owner |
| Hàng quý/6 tháng | Full DR rehearsal trong cluster test, measure RPA/RTA | Platform/DR team |
| Sau upgrade | Re-run backup/restore, TLS/ACL regression tests | Release owner |
| Ngay sau compromise | Emergency revoke/rotate + investigation | Incident commander |

Các chu kỳ này chỉ là **ví dụ governance**. Chọn theo risk classification, compliance, service criticality, change frequency và incident history.

### 23.2. Bằng chứng audit có tính truy vết

Mỗi finding nên có:

- Mã finding và mức độ rủi ro (Critical/High/Medium/Low);
- Identity/role/vhost/resource regex bị ảnh hưởng (không lưu secret value);
- Thực trạng, expected policy, owner, reviewer;
- Link change request, approver, ngày hết hạn exception;
- Lệnh/automation thay đổi (đã che passwords) và timestamp;
- Trạng thái rollout từng app fleet;
- Positive/negative access tests;
- Bằng chứng old connections đóng và credential revoked;
- Result end-to-end business canary/DR checkpoint;
- Ngày audit lại và security sign-off.

### 23.3. Review không được chỉ dựa trên regex string

Một quyền `^foo.*` có thể phù hợp trong vhost chuyên biệt cho team foo nhưng quá rộng trong multi-tenant vhost. Phải đối chiếu:

- Resource inventory thực tế và names sắp được tạo;
- Exchange types, routing keys, policies/alternate exchanges;
- App topology declaration flows (Spring `RabbitAdmin` có quyền cần khi auto-declare);
- Default exchange và RPC reply patterns;
- Producer/consumer dead-letter/retry handling;
- Federation/Shovel cross-vhost links;
- Dynamic test queues `amq.gen...` và service account lifecycle.

Không giảm quyền trước change window mà thiếu test, làm toàn bộ consumers ngừng ACK rồi tiếp tục retry liên tục.

## 24. Metrics, logs và evidence: chứng minh thay đổi không làm mất message

### 24.1. Những dữ liệu nên thu trước và sau mỗi change

| Nhóm | Chỉ số/sự kiện |
| --- | --- |
| Cluster | Running nodes, Khepri majority, queue/stream leader/member health |
| Broker resource | Disk/memory alarms, CPU, network, disk IO, connection count |
| AMQP authentication | Login success/failure by user (mức log cho phép), TLS errors |
| AMQP authorization | Denied publish/consume/configure/HTTP operations |
| Client sessions | Connections by old/new usernames, reconnects, heartbeats |
| Publisher | Confirm ack/nack/UNKNOWN, returns (NO_ROUTE), outbox pending |
| Consumer | Deliveries, Unacked, redeliveries, ACKs, listener failures, DLQ |
| Business | Unique event IDs committed, duplicate skips, SLO event age |
| PKI | Certificate expiry, actual issuer/SAN, rejected client cert |
| ACL audit | New/deleted users, tag changes, per-vhost permission diffs |
| DR | Restore duration, source journal point, RPA/RTA, replay count |

### 24.2. Đừng biến metrics thành kênh lộ secret

Không gắn vào Prometheus labels:

- AMQP password, certificate private-key content hoặc full connection URI;
- Message/event ID động với cardinality cao;
- Raw payload, personal data/tenant credentials;
- Raw exception messages chứa secrets;
- Erlang cookie hoặc Kubernetes Secret value.

**Nên** gắn labels ổn định như `application`, `environment`, `vhost` (khi có governance), `listenerId`, outcome category. Với log/audit chứa username, host hoặc certificate fingerprint, áp dụng retention/RBAC/privacy policy.

### 24.3. Cảnh báo phải có hành động tiếp theo

| Cảnh báo | Chẩn đoán trước khi hành động |
| --- | --- |
| TLS certificate hết hạn trong N ngày | PKI owner, SAN/CA chain, reload/rollback window |
| New auth failures spike | Secrets stale? wrong vhost? LDAP/OAuth outage? |
| Old user còn connections sau rotation | Chưa rolled out app? zombie client? cần user-scoped close |
| Unauthorized resource access | Permission regex drift, stolen credential |
| Queue Ready/Unacked tăng sau rotation | Consumer disconnected, DB slow, redelivery |
| Publisher confirms UNKNOWN spike | Reconnect, cert rotation, broker alarms |
| DLQ tăng sau ACL change | Retry/recoverer không còn write/read permission? |
| Khepri metadata unavailable | Majority/nodes/network, không restart tùy tiện |
| Restore drill RTO fail | Replay quá chậm, backup incomplete, missing secrets |
| Privileged `administrator` tag xuất hiện không approval | Review account creation, revoke nếu không hợp lệ |

**Không gắn trực tiếp liveness probe vào failure của TLS client, disk alarm, queue backlog hoặc authZ errors.** Những điều đó cần alert/runbook, không tự kill RabbitMQ broker.

## 25. Ma trận kiểm thử toàn diện: recovery, rotation và access review

### 25.1. Phần A — Recovery drills

| ID | Failure injection / thao tác | Điều phải chứng minh |
| --- | --- | --- |
| REC-01 | One node fail trong quorum queue 3 members | Còn 2/3 majority, event IDs vẫn xử lý được |
| REC-02 | One node fail, clients reconnect | Publisher confirm UNKNOWN xử lý bằng outbox, không mất event |
| REC-03 | Consumer ACK thất lạc sau DB commit | Message có thể redeliver; idempotency không double-apply |
| REC-04 | Quorum queue mất 2/3 members | Queue unavailable; không restart peers khỏe để “sửa” |
| REC-05 | Classic queue owner mất PV | Không có message replica trên cluster peers |
| REC-06 | Export/import definitions lên cluster rỗng | Metadata có; queue Ready=0 và DLQ payload không có |
| REC-07 | Stream definition import | Stream history/offsets không tự có |
| REC-08 | Full cold restore cùng node names | Backups được đọc lại đúng với Khepri/quorum/stream health |
| REC-09 | Thử restore raw data vào node renamed | Unsupported; test phải chặn trước thao tác |
| REC-10 | Live PV snapshot không được phối hợp | Không tự gọi app-consistent backup |
| REC-11 | Replay từ retained outbox | Business event IDs đầy đủ sau DR |
| REC-12 | Outbox đã hết retention | Báo data gap và RPA/RTO trung thực |
| REC-13 | DLQ chứa poison message | Recover/replay không tạo hot retry loop |
| REC-14 | Full cluster startup Khepri thiếu majority | Khôi phục peers/state, không force_reset |
| REC-15 | N-1 capacity sau node loss | Consumer/publisher SLO vẫn trong budget |
| REC-16 | Restore data T0, DB vẫn ở T1 | Inbox tránh duplicate business transactions |

### 25.2. Phần B — User credential và TLS rotation

| ID | Kịch bản | Điều phải chứng minh |
| --- | --- | --- |
| SEC-01 | Đổi password internal user nhưng existing TCP vẫn mở | Phân biệt new-login invalid với session active |
| SEC-02 | New username v2 canary publish | Permission hẹp cho đúng exchange, confirms/returns pass |
| SEC-03 | New consumer v2 chỉ read một queue | Unauthorized queue consume denied |
| SEC-04 | Old user connections đóng | Old identity không còn sessions sau revoke |
| SEC-05 | Old password login sau rotation | Authentication fails |
| SEC-06 | Close all user connections v1 | Không đóng v2 sessions do username tách biệt |
| SEC-07 | Một app pod giữ env var secret cũ | Phát hiện stale creds khi reconnect, rolling restart |
| SEC-08 | Spring publisher bị disconnect giữa publish/confirm | Outbox ghi outcome UNKNOWN và retry an toàn |
| SEC-09 | Consumer disconnect giữa DB commit/ACK | Redelivery, idempotency pass |
| SEC-10 | Broker server cert/key mới nhưng PEM cache chưa clear | New handshake có thể còn thấy cert cũ |
| SEC-11 | PEM cache clear từng node | New handshake thấy cert mới trên tất cả nodes |
| SEC-12 | Server SAN không khớp SNI | Java client hostname verification fails |
| SEC-13 | CA-new chưa nằm trong client truststore | TLS fails; overlap trust giải quyết |
| SEC-14 | Broker mTLS bắt buộc, client không gửi cert | Reject handshake |
| SEC-15 | Client cert valid nhưng EXTERNAL username mapping sai | AMQP login fails |
| SEC-16 | Client cert valid, ACL không cho queue | AuthN pass, authZ denied |
| SEC-17 | Client old certificate bị revoke nhưng TLS session cached | Đánh giá session close/cache/whitelist |
| SEC-18 | Erlang cookie sai trên một node | Inter-node/CLI auth fails; không coi là app password |
| SEC-19 | Rotation OAuth/LDAP external user | Thay đổi tại IdP/backend, không chỉ internal RabbitMQ |
| SEC-20 | Shovel dest secret sai | Link lỗi; source/destination state + redelivery đo đúng |
| SEC-21 | Federation URI còn credential cũ trong definitions | Security scan phát hiện leak |
| SEC-22 | Emergency delete compromised user | Existing connections đóng và không thể đăng nhập lại |
| SEC-23 | Full definitions bị leak | Rotate liên quan user/URI creds, audit privileged actions |
| SEC-24 | CA cũ bị lộ private key | Incident revocation/CA rollover, không kéo dài trust vô hạn |

### 25.3. Phần C — Phân quyền và audit

| ID | Kịch bản | Điều phải chứng minh |
| --- | --- | --- |
| ACL-01 | Publisher có `configure=^$` | Không tự declare/delete queue |
| ACL-02 | Publisher chỉ write `shop.orders.events` | Publish tới exchange khác bị denied |
| ACL-03 | Consumer chỉ read `shop.orders.work` | Consume queue khác bị denied |
| ACL-04 | User có `administrator` tag nhưng vhost resource perms hẹp | Phân biệt management role và AMQP ACL |
| ACL-05 | Runtime service có `administrator` tag không cần thiết | Audit phát hiện và xóa qua approval |
| ACL-06 | Topic permission giới hạn `orders.created.*` | Routing key ngoài scope bị từ chối |
| ACL-07 | Permission `.*` trong shared vhost | Phát hiện excessive wildcard |
| ACL-08 | Quyền bị clear nhưng connection đang mở | AuthZ cache có thể giữ access cho tới reconnect |
| ACL-09 | User có access sang vhost khác | `list_user_permissions` phát hiện |
| ACL-10 | Account không có owner hiện tại | Finding/offboarding, chưa tự xóa chưa điều tra |
| ACL-11 | Break-glass admin session sau incident | Close/revoke account/temporary grants |
| ACL-12 | Audit JSON đã scrub all users | Không dùng file đó để kết luận zero privileged users |
| ACL-13 | Shovel/Federation remote account có wildcard rights | Reduce source read/destination write |
| ACL-14 | Management endpoint public nhưng AMQP ACL hẹp | Security failure vẫn tồn tại, cần network/TLS |
| ACL-15 | K8s secret có quyền đọc quá rộng | Review RBAC/service account/mount scope |
| ACL-16 | Negative test dùng production queue | Test phải bị chặn bởi safety gate |

### 25.4. Tiêu chí dừng thử nghiệm

Nếu một test bắt đầu tác động production dữ liệu thật, mất quorum, tạo outbox replay storm hoặc xuất hiện unauthorized access không kiểm soát được, **dừng fault injection và chuyển incident procedure**. Không vượt blast radius chỉ để có một pass/fail đẹp.

## 26. Bảy bài lab tự thực hành

### 26.1. Lab 1 — Inventory RabbitMQ và vẽ quyền theo workload

**Chuẩn bị:** cluster test và hai user `lab.publisher`/`lab.consumer`, vhost `/lab`, exchange `lab.events` và queue `lab.orders` đã provision.

**Các bước:**

1. Dùng `rabbitmqctl list_users`, `list_vhosts`, `list_permissions -p /lab`.
2. Với từng user, chạy `list_user_permissions` và nếu có topic exchange chạy `list_user_topic_permissions`.
3. Ghi current vs required patterns, owner, Management tags và identity age.
4. Tạo bảng publisher vs consumer vs topology admin responsibilities.
5. Thử publish bằng client canary, consume và verify ACK.
6. Thử một thao tác publish/consume ngoài scope và ghi authZ error.
7. Xác minh không có business event bị mất trong quá trình test.

**Đạt:** audit report giải thích được từng quyền theo resource name và vhost.

### 26.2. Lab 2 — Blue-green password rotation không lộ password

1. Tạo `lab.publisher.v1` và `lab.publisher.v2` với passwords do secret manager phát.
2. Chỉ cấp `write` tới `lab.events`; không cấp `read/configure`.
3. Publisher A dùng v1, publisher B canary dùng v2.
4. Gửi events E-01…E-20 có publisher confirms/mandatory returns.
5. Chuyển A sang v2, đảm bảo new connections sử dụng v2.
6. Dùng user-scoped Management API đóng v1 connections.
7. Xóa v1 sau cutover, negative-test old login.
8. Đối chiếu E-01…E-20 qua outbox/consumer inbox.
9. Ghi app reconnect count, confirm UNKNOWN, auth errors và audit trail.

**Đạt:** v2 hoạt động đúng ACL, v1 không login/connection còn tồn tại, không double business side effect.

### 26.3. Lab 3 — TLS server certificate và CA overlap

1. Tạo test CA-old, CA-new và broker server certificates hợp lệ, có SAN đúng hostnames.
2. Xác minh handshake vào AMQPS 5671 với CA-old.
3. Cập nhật client truststore để trust cả CA-old và CA-new.
4. Thay server cert/key bằng cert ký CA-new ở broker lab.
5. Clear PEM cache trên **từng node**, không dùng full cluster restart.
6. Tạo new TLS handshakes qua mỗi node, kiểm tra issuer/SAN/expiry.
7. Xóa CA-old khỏi truststore ở client test khi tất cả endpoints đã dùng CA-new.
8. Negative-test client chỉ trust CA-old không còn connect.
9. Nếu dùng mTLS, thêm chiều broker trust client cert và `EXTERNAL` username mapping.

**Đạt:** new cert được server trình bày, trust chain an toàn, không còn old certificate acceptance ngoài policy.

### 26.4. Lab 4 — Mô phỏng lộ credential của một service user

1. Dùng **một identity lab duy nhất**, không làm leak secret thật.
2. Cho v1 user có một connection đang mở và ACL giới hạn.
3. Xác minh khi đổi password, old existing session có thể vẫn hoạt động cho tới khi đóng.
4. Trong môi trường lab, execute user deletion/revocation theo documented workflow.
5. Quan sát old connection bị đóng và không thể login lại.
6. Tạo identity mới và restart/reconnect producer với outbox.
7. Đối chiếu confirms/consumer ACK và event IDs.
8. Ghi rõ authN vs authZ changes và độ trễ thu hồi.

**Đạt:** biết khi nào chỉ clear permission là chưa đủ cho emergency revoke.

### 26.5. Lab 5 — Phục hồi node/quorum và đối soát event IDs

1. Cluster test ba nodes, quorum queue 3 members, persistent events có unique event IDs.
2. Ghi preflight `check_if_node_is_quorum_critical`, `quorum_status`, DB/outbox checkpoint.
3. Chỉ dừng **một** node ở môi trường test khi còn majority.
4. Quan sát new leader, publisher confirm errors/UNKNOWN, consumer redelivery.
5. Khôi phục node cùng PVC/nodename và chờ follower catch-up.
6. Đối chiếu journal/outbox với consumer inbox/DB.
7. Ghi RPA/RTA, business SLO và duplicate skips.
8. Không dừng node thứ hai trước khi leader/followers healthy.

**Đạt:** chứng minh failover là khả năng duy trì xử lý, không chỉ Pod Ready.

### 26.6. Lab 6 — Definitions-only DR và replay

1. Trên source test tạo exchange, binding, quorum queue, DLQ và một stream.
2. Publish E-01…E-100 (có confirm); giữ ít nhất một phần Ready và một phần DLQ.
3. Export definitions và import sang target test rỗng.
4. Xác minh topology tồn tại nhưng queue/DLQ messages và stream records không theo sang.
5. Dùng outbox/test journal replay những events cần deliver.
6. Consumer xử lý idempotently, ACK sau commit, tránh duplicate.
7. Ghi RPO/RTO thực đạt và dữ liệu nào không thể replay nếu source journal hết retention.
8. Lưu evidence dưới dạng event IDs giả, không chứa PII.

**Đạt:** biết ranh giới definitions backup, data backup và business recovery.

### 26.7. Lab 7 — Audit topic permissions và Management tags

1. Tạo vhost `/lab` với topic exchange `lab.topic` và hai canary queues.
2. Tạo publisher chỉ có write exchange `lab.topic`.
3. Gắn topic permission cho routing keys `orders.created.*`.
4. Positive test `orders.created.eu`; negative test `billing.refund.eu`.
5. Tạo consumer chỉ read `lab.orders`; negative test `lab.other`.
6. Gỡ `administrator` tag khỏi service user (nếu test user được cấp tag sai).
7. Thử truy cập Management admin action bằng service user, kỳ vọng denied.
8. Đọc lại `list_users`, `list_permissions`, `list_topic_permissions`.
9. Ghi finding trước/sau, approver và retest evidence.

**Đạt:** chứng minh ACL theo vhost/resource và topic authorization theo routing key là hai lớp bổ sung; management tags không phải AMQP resource rights.

## 27. Decision tree khi recovery và rotation cùng xảy ra

### 27.1. Thứ tự ưu tiên khi đang có incident

```mermaid
flowchart TD
    S["Có sự cố RabbitMQ/secret/permission"] --> U{"Có dấu hiệu secret bị lộ hoặc truy cập trái phép?"}
    U -- Có --> SEC["Security containment: revoke user/old sessions, preserve evidence"]
    U -- Không --> B{"Business events đang được bảo vệ bởi outbox/journal?"}
    SEC --> B
    B -- Không rõ --> FREEZE["Giảm/đóng ingress có kiểm soát; bảo toàn journal/DB evidence"]
    B -- Có --> Q{"Khepri và queue/stream quorums còn majority?"}
    FREEZE --> Q
    Q -- Không --> RESTORE["Phục hồi đúng replica members/network/identity, giữ PVC"]
    Q -- Có --> AUTH{"Chỉ lỗi TLS/AuthN/AuthZ?"}
    AUTH -- Có --> CREDS["Khôi phục trust/identity/ACL, kiểm tra client reconnect"]
    AUTH -- Không --> APP["Kiểm tra topology/routing, DB, prefetch, DLQ/consumer"]
    RESTORE --> REPLAY["Reconcile outbox, confirmed IDs, consumer inbox"]
    CREDS --> REPLAY
    APP --> REPLAY
    REPLAY --> DONE["Business SLO + negative access tests + audit evidence"]
```

**Ưu tiên:** giữ event source, chặn hành động trái phép, giữ quorum/data identity, rồi khôi phục clients/routing/business. Restart toàn cluster không phải bước mặc định.

### 27.2. Trường hợp một TLS server certificate gần hết hạn nhưng broker khỏe

- Không reset/restart node vì một alarm certificate expiry.
- Chuẩn bị cert/key mới đúng SAN/chain và CA overlap.
- Thay files/Secret theo Operator/deployment support.
- Clear PEM cache từng node, canary new handshake qua từng endpoint.
- Reconnect clients nào còn truststore cũ, theo dõi confirms/ACK.
- Chỉ loại bỏ old CA sau khi tất cả clients được xác minh chuyển; nếu old CA compromised, dùng emergency procedure.

### 27.3. Trường hợp consumer không nhận message sau giảm quyền

- Kiểm tra đúng user/vhost và expected queue name.
- Xem `rabbitmqctl list_user_permissions`; xác minh `read` regex, không suy từ `management` tag.
- Nếu Spring `RabbitAdmin` tự declare queues/bindings, kiểm tra thực tế `configure`/`write` permissions cần thiết, ưu tiên tách provisioning.
- Xem login vs authZ errors: cả hai có thể biểu hiện `ACCESS_REFUSED` nhưng cần fix khác nhau.
- Kiểm tra Ready/Unacked/consumer registrations và retry/DLQ, không restart broker nếu app có thiếu quyền.
- Sau sửa ACL, buộc new connection/canary để kiểm chứng authorization cache không che trạng thái.

### 27.4. Trường hợp admin secret bị leak ngay trước DR

1. Cô lập/rotate admin identity và đóng old sessions trước khi tạo rộng thêm accounts.
2. Đối chiếu definitions/current topology với snapshot baseline để phát hiện policies/bindings/remote link bị thay đổi trái phép.
3. Xác minh secrets trong backup set có bị lộ cùng incident không; rotate linked source/destination URIs.
4. Nếu DR target import definitions, dùng version đã review/scrub và secret manager cho identity mới.
5. Không khôi phục admin password cũ từ bản backup đã compromise.
6. Reconcile events từ trusted journal/outbox, không coi message payloads là đáng tin nếu source producer bị chiếm quyền.
7. Ghi security/root-cause evidence và approval cho khôi phục dịch vụ.

## 28. Troubleshooting: triệu chứng, nguyên nhân và cách sửa

| Triệu chứng | Nguyên nhân thường gặp | Bước xác minh và xử lý |
| --- | --- | --- |
| Secret trong Vault đã đổi nhưng app vẫn login bằng password cũ | Env vars/connection pool chưa reload | Rolling restart/new connection, kiểm tra runtime version |
| Password cũ không login được nhưng user vẫn publish | Existing AMQP connection đã authenticated | User-specific connection listing và close/revoke |
| New password đúng nhưng AMQP connection bị reject | Vhost permission thiếu, backend khác, wrong Secret key | Kiểm tra authN/backend, vhost và logs |
| RabbitMQ user bị xóa nhưng app reconnect liên tục | Retry client giữ stale credentials | Stop/rollout app với new secret, giảm reconnect storm |
| New blue-green user có login nhưng không publish | `write` regex không khớp exchange | `list_user_permissions`, test routing canary |
| Consumer v2 login nhưng không consume | `read` regex sai hoặc queue khác | Kiểm tra queue names, consumer permissions |
| Spring app fail khi startup sau permission giảm | `RabbitAdmin` auto declare topology | Tách provisioning job hoặc cấp scope hẹp đúng operation |
| Topic routing key mới bị denied | Topic permission regex | Kiểm tra `set_topic_permissions`/`list_topic_permissions` |
| Admin UI không hiện queues | User Management tag khác quyền | Audit tags và UI role riêng với AMQP ACL |
| Old user connections vẫn còn sau rotation | Chưa user-scoped close, pods chưa rollout | Đóng v1 sessions và audit pod inventory |
| New TLS cert trên disk nhưng handshake vẫn trình cert cũ | PEM cache chưa refresh | `ssl:clear_pem_cache()` mỗi node, inspect new handshakes |
| TLS handshake fail sau CA switch | Clients chưa trust CA-new | Trust overlap, refresh Java SSLContext/truststore |
| TLS hostname mismatch | Server cert SAN không chứa host/SNI | Issue cert đúng SAN, không tắt verification |
| mTLS cert hợp lệ nhưng AMQP login fail | `EXTERNAL` plugin/username mapping sai | Review cert subject mapping + user existence |
| mTLS không yêu cầu client cert dù policy bắt buộc | `fail_if_no_peer_cert=false` hoặc listener config khác | Review broker TLS options, negative test |
| Client cert bị revoke nhưng resumed session còn chạy | Session cache/old open connections | Disable reuse_sessions nếu cần, close sessions, trust store refresh |
| CLI không kết nối sau đổi Erlang cookie | Cookie giữa CLI/nodes khác nhau | Kiểm tra secret/ownership và coordinated recovery |
| Một node không join cluster sau cookie rotate | Mixed cookies hoặc nodename/DNS | Khôi phục đồng nhất, đừng reset PVC |
| Shovel link ngừng hoạt động sau rotate | Source/destination credentials/URI/trust lỗi | Kiểm tra cả hai sides và link state |
| Federation link xuất hiện trên DR target nhưng không đúng nơi | Runtime params được import từ production | Disable/remap, rotate URIs, scrub definitions |
| Queue backlog tăng sau rotation | Consumers disconnect/DB hoặc retry storm | Ready/Unacked/consumer counts, app logs |
| Confirm UNKNOWN tăng mạnh | Connections bị đóng đúng lúc publish | Outbox retry, dedupe ở consumer |
| DR chỉ restore definitions, queues rỗng | Metadata không chứa message bodies | Replay từ journal hoặc cold data backup |
| Full data restore fail | Nodename/version/PVC mismatch | Giữ backup nguyên, match exact identity/upgrade path |
| Queue quorum mất majority | Mất replica members/network, không phải thiếu ACL | Phục hồi đúng members, check Khepri vs queue groups |
| Khepri majority mất sau full stop | Startup peers/OrderedReady/DNS | Đưa đủ nodes online, parallel startup theo runbook |
| RPO target fail dù queue Ready=0 | Events missing trước consumer commit, source hết retention | Đối chiếu event IDs/outbox/inbox |
| Privileged service user được tìm thấy trong audit | IAM drift/role inheritance | Owner review, remove privilege với canary negative tests |
| Audit nói “không có users” | Export đã `exclude_users` | Thu đúng internal ACL report, xem external IdP |
| TLS expiry metric báo OK nhưng client trust fail | Cert còn hạn nhưng CA/SAN không hợp lệ | Full chain/hostname check thay vì chỉ NotAfter |
| Pod Ready nhưng messaging end-to-end fail | TCP readiness chỉ đo listener, không đo business | Synthetic publish/consume + DB SLO |

### 28.1. Những điều không nên làm khi xử lý nhanh

- Không phát tán `definitions.json` full chứa password hashes hoặc Federation/Shovel URIs.
- Không dùng `.*` permissions tạm mà không expiry/owner.
- Không tắt TLS certificate verification/hostname checking để bypass lỗi rollout.
- Không xóa users ngẫu nhiên trong production trước khi inventory owner/app dependencies.
- Không rotate Erlang cookie bằng thay file từng Pod thiếu runbook cluster/quorum.
- Không dùng `rabbitmqctl close_all_connections --global` chỉ vì một service password đã đổi.
- Không xóa PVC, reset cluster hoặc purge DLQ khi DR chưa xác định nguồn dữ liệu.
- Không coi absence của lỗi auth trong 5 phút là bằng chứng mọi account cũ đã được thu hồi.
- Không đo business recovery chỉ bằng số connections hoặc Pod Ready.

## 29. Checklist nghiệm thu theo ba chủ đề

### 29.1. Recovery và tính toàn vẹn

- [ ] Có asset inventory đầy đủ (queue types, replica groups, owners, stream retention).
- [ ] RPO/RTO được định nghĩa theo business events và có dữ liệu đo RPA/RTA.
- [ ] Definitions export và backups có checksum, encryption, owner, retention.
- [ ] Phân biệt definitions-only với message data + app DB/outbox.
- [ ] Đã test node failover N-1 và majority check trước maintenance.
- [ ] Đã test cold restore hoặc journal replay trong môi trường cô lập.
- [ ] Raw data restore giữ đúng nodename/version/PVC mapping.
- [ ] Đã xác minh Khepri cluster majority và từng quorum/stream group majority.
- [ ] Classic queue owners/data directories có kế hoạch DR.
- [ ] Publisher có confirms/mandatory returns, xử lý UNKNOWN.
- [ ] Consumers ACK sau business DB commit và có idempotency.
- [ ] DLQ/retention/backlog không bị bỏ sót khi DR.
- [ ] Không có test nào phá dữ liệu production.
- [ ] Sau restore có synthetic canary và đối chiếu event IDs/business SLO.
- [ ] Có action items và ngày diễn tập lại.

### 29.2. Rotation và secrets

- [ ] Mỗi secret có owner, scope, expiry/rotation policy và cách revoke.
- [ ] Passwords/certs/CA/OAuth/Erlang cookie/Shovel URIs được phân loại riêng.
- [ ] Không có plaintext credentials trong Git, CI logs, terminal history, tickets.
- [ ] New user/cert được canary test trước khi cutover (trừ emergency containment).
- [ ] App có cơ chế nhận credentials mới: restart/reconfigure/reconnect.
- [ ] Existing old AMQP sessions được kiểm kê và đóng/revoke theo deadline.
- [ ] Negative test old user/password/old client cert sau revocation.
- [ ] TLS server cert/key nạp lại đúng nodes, new handshake thấy SAN/issuer mới.
- [ ] CA rollover có overlap và removal plan; không bỏ TLS peer verification.
- [ ] mTLS `EXTERNAL` identity mapping và vhost ACL pass.
- [ ] Erlang cookie không bị rotate độc lập thiếu quorum-safe procedure.
- [ ] Kubernetes Secret mount/env behavior đã kiểm chứng.
- [ ] Shovel/Federation source/destination identities được cập nhật và secrets đã scrub.
- [ ] Publisher/consumer outbox/retry/ACK không mất business event trong cutover.
- [ ] Backup secret material đã cũ được xử lý theo retention/security policy.
- [ ] Emergency rotation có evidence/security sign-off.

### 29.3. Rà soát quyền

- [ ] Có registry user→owner→service→vhosts→permissions→expiry.
- [ ] Không có service identity dùng admin tag không có lý do.
- [ ] Runtime publisher không có `configure` nếu topology được provision trước.
- [ ] Runtime consumer chỉ có `read` resource scope cần thiết.
- [ ] Topic permissions được review nơi topic exchange/protocol phù hợp.
- [ ] Regex anchors và escape được kiểm tra; không có `.*` wildcard ngoài approval.
- [ ] Dùng vhosts riêng cho trust boundaries hợp lý.
- [ ] External authN/authZ (LDAP/OAuth) được review ở nguồn thực.
- [ ] User permissions thay đổi có connection cache/reconnect plan.
- [ ] Old service accounts, abandoned privileges và break-glass sessions được revoke.
- [ ] Management HTTP API, TLS listeners và Prometheus endpoints có network access control.
- [ ] Kubernetes Secret RBAC không cho mọi pods/users đọc credential.
- [ ] Dynamic Shovel/Federation remote accounts không dùng cluster-wide admin.
- [ ] Positive và negative tests chứng minh new ACL đúng.
- [ ] Audit reports không chứa full passwords, private keys hoặc URI secrets.
- [ ] Findings có owner/approval/deadline và retest pass.
- [ ] Audit/DR regressions được chạy lại sau mỗi major upgrade.

## 30. Câu hỏi tự đánh giá có đáp án

1. **Definitions JSON có chứa messages Ready/Unacked không?** — Không; nó lưu schema/topology, không chứa queue payloads.
2. **Khepri lưu messages của quorum queues không?** — Không; Khepri lưu metadata, queue messages nằm ở storage/Raft groups riêng.
3. **Tại sao quorum replication chưa phải backup?** — Logical deletions/expiry và disaster toàn cluster có thể ảnh hưởng mọi replicas.
4. **Cold backup raw message data cần gì?** — Stop node/cluster phối hợp, same nodename, consistency/restore drill.
5. **RTO đo khi nào kết thúc?** — Khi business messaging SLO được khôi phục, không chỉ Pod Ready.
6. **RPO theo definitions export mỗi giờ có bảo vệ message không?** — Không; message RPO cần nguồn data/replay riêng.
7. **Publisher confirm UNKNOWN có nghĩa chắc chắn chưa được lưu không?** — Không, có thể confirm bị mất; outbox + idempotency.
8. **ACK consumer bị mất sau DB commit có thể redeliver không?** — Có, consumer cần dedupe.
9. **Đổi password có tự ngắt existing AMQP sessions không?** — Không; cần đóng/reconnect có kiểm soát.
10. **Lệnh/hành động đóng toàn bộ connections của một user qua rabbitmqadmin v2?** — `rabbitmqadmin close user_connections --username <user>`.
11. **Vì sao blue-green username dễ thu hồi hơn in-place?** — Tách old/new connections theo identity, cho phép canary và revoke riêng.
12. **Credential leak có nên giữ old password làm rollback lâu dài?** — Không; revoke/rotate ngay theo incident policy.
13. **Bản definitions full có thể chứa secrets gì?** — Password hashes và URI credentials trong runtime parameters.
14. **RabbitMQ server TLS cert thay mới có cần restart mọi node không?** — Không mặc định; có thể thay PEM files rồi clear cache theo docs.
15. **Lệnh refresh TLS PEM cache?** — `rabbitmqctl eval 'ssl:clear_pem_cache().'` trên từng node.
16. **Refresh broker PEM cache có tự update Java client truststore trong JVM không?** — Không.
17. **CA rollover cần giai đoạn overlap khi nào?** — Khi không có compromise, trước khi cả server/clients chuyển sang CA mới.
18. **TLS peer verification nên tắt để nhanh hết lỗi rollover không?** — Không.
19. **mTLS client certificate hợp lệ có tự cấp write permission mọi exchange không?** — Không; vẫn cần vhost ACL/topic authZ.
20. **`EXTERNAL` sử dụng gì để nhận diện client?** — X.509/client certificate mapping theo plugin/config.
21. **Erlang cookie khác password AMQP thế nào?** — Cookie xác thực Erlang node/CLI distribution, không phải app user login.
22. **Erlang cookie có thể đổi từng node độc lập an toàn không?** — Không, phải theo coordinated cluster procedure.
23. **Kubernetes Secret update có tự sửa env vars container đang chạy không?** — Không.
24. **Spring `CachingConnectionFactory` có tự reauth khi password đổi trong vault không?** — Không mặc định; cần runtime reconfigure/reconnect.
25. **Thứ tự của `set_permissions`?** — `configure`, `write`, `read` regex.
26. **Phân quyền theo vhost có ngăn CPU load từ các vhost khác không?** — Không; vhost là logical auth/resource namespace, không isolation tuyệt đối tài nguyên.
27. **`^$` trong resource permission nghĩa gì?** — Thực tế không khớp resource thông thường, dùng để chặn quyền.
28. **Topic permissions kiểm soát theo gì?** — Routing key trên topic exchange theo user/vhost/exchange.
29. **Management `administrator` tag tự cho phép basic.consume mọi queue không?** — Không, AMQP resource permissions cần riêng.
30. **Vì sao audit không chỉ dựa vào `list_users`?** — Cần per-vhost grants, topic permissions, external IdP và owner mapping.
31. **Tại sao clear_permissions không đủ khi cần revoke khẩn?** — Existing connections và authZ caches có thể vẫn giữ quyền tạm thời.
32. **Xóa user internal có ảnh hưởng connections của user không?** — RabbitMQ docs cho biết deletion sẽ đóng chúng.
33. **Shovel `on-confirm` có tạo immutable backup không?** — Không; nó di chuyển message, cần replay/idempotency.
34. **Sao phải test invalid permissions?** — Để chứng minh new service identity không truy cập tài nguyên ngoài scope.
35. **Một bài GameDay kết thúc chỉ nhờ queue depth=0 có đủ không?** — Không; cần event IDs, DB commit, DLQ và SLO.
36. **Sau certificate rotation còn old connections thì sao?** — Chúng có thể giữ TLS sessions cũ; tùy policy cần reconnect/close.
37. **Số lượng events trong restored queue bằng source có chứng minh đúng data không?** — Không; có thể thiếu/trùng IDs.
38. **Làm sao bảo vệ backup `definitions.json`?** — Encrypt, RBAC, retention, audit và không đưa secrets vào Git.
39. **Khi nào dùng external monitoring thay broker liveness?** — Với business synthetic checks, alarms, quorum/queue SLO.
40. **Một audit/rotation “pass” phải có gì?** — New credentials hoạt động đúng scope, old access revoked, message integrity và audit evidence.

## 31. Tổng kết và nguyên tắc hành động

Trong vận hành RabbitMQ production, **phục hồi**, **luân phiên bí mật** và **rà soát quyền** không nên là ba danh sách công việc tách biệt.

- Diễn tập phục hồi phải chứng minh được data/event recovery với **RPO/RTO thật**, không chỉ cluster có quorum hoặc definitions import thành công.
- Secret rotation phải đi hết đường từ secret manager đến **new authenticated connections**, đóng old sessions, kiểm tra publisher confirms/returns và consumer ACK/idempotency.
- TLS/certificate rotation cần xử lý **broker PEM cache, SAN/CA trust, Java client truststores và existing sessions**; Erlang cookie là control-plane secret đặc biệt.
- Least privilege là ma trận **user × vhost × configure/write/read × topic keys**, tách **Management tags** khỏi AMQP ACL, kiểm toán cả external IdP và integration links.
- Mọi thay đổi đều cần **positive + negative access tests**, monitoring không lộ secrets, backup/replay path và owner chịu trách nhiệm.
- Một thay đổi an toàn phải vừa **chặn quyền không cần thiết**, vừa giữ khả năng xử lý những event đã được broker xác nhận hoặc đã commit trong source journal.

**Thước đo cuối cùng:** sau một lần diễn tập hoặc luân phiên, hệ thống vẫn xử lý đúng event IDs, không double-apply business side effects, không có user/certificate cũ còn truy cập trái phép, và đội vận hành có đủ bằng chứng để kiểm toán cũng như phục hồi lại trong một sự cố thật.

## Tài liệu tham khảo

- [RabbitMQ — Backup and Restore](https://www.rabbitmq.com/docs/backup): definitions vs message data; cold backup, node identity, raw disk restore.
- [RabbitMQ — Schema Definition Export and Import](https://www.rabbitmq.com/docs/definitions): full exports, transformations, sensitive hashes/runtime parameters.
- [RabbitMQ — Metadata Store / Khepri](https://www.rabbitmq.com/docs/metadata-store): Khepri metadata vs queue/stream data.
- [RabbitMQ — Khepri Clustering](https://www.rabbitmq.com/docs/metadata-store/clustering): cluster metadata majority và startup/recovery.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): quorum membership, leader recovery, replicated queue durability.
- [RabbitMQ — Streams](https://www.rabbitmq.com/docs/streams): retention, replay, stream members.
- [RabbitMQ — Authentication and Access Control](https://www.rabbitmq.com/docs/access-control): internal users, permissions, topic authorization, revoking users, credential rotation.
- [RabbitMQ — rabbitmqctl Manual](https://www.rabbitmq.com/docs/man/rabbitmqctl.8): `list_users`, `list_permissions`, `set_permissions`, `set_topic_permissions` và connections.
- [RabbitMQ — rabbitmqadmin v2](https://www.rabbitmq.com/docs/management-cli): user-scoped close connections, CLI and HTTP API actions.
- [RabbitMQ — HTTP API Reference](https://www.rabbitmq.com/docs/http-api-reference): `/api/users/{user}`, `/api/connections/username/{username}`.
- [RabbitMQ — TLS Support](https://www.rabbitmq.com/docs/ssl): certificate/CA/mTLS, `EXTERNAL`, TLS PEM cache rotation, trust store.
- [RabbitMQ — Troubleshooting TLS](https://www.rabbitmq.com/docs/troubleshooting-ssl): certificate chain, SAN, PEM files/permissions.
- [RabbitMQ — Clustering](https://www.rabbitmq.com/docs/clustering): Erlang cookie, node name, network distribution.
- [RabbitMQ — Kubernetes Cluster Operator](https://www.rabbitmq.com/kubernetes/operator/using-operator): TLS Secret, reload cert, inter-node mTLS và Operator reconciliation.
- [RabbitMQ — Upgrading](https://www.rabbitmq.com/docs/upgrade): quorum-critical checks, graceful drain, maintenance/rolling changes.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): node health checks vs application/business monitoring.
- [RabbitMQ — Prometheus Monitoring](https://www.rabbitmq.com/docs/prometheus): broker metrics, queue backlog/Unacked/alarms và alerts.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): publish/ACK semantics and redelivery.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): reconnection, duplicates, idempotency/outcome uncertainty.
- [RabbitMQ — Shovel](https://www.rabbitmq.com/docs/shovel): cross-broker message movement and acknowledgements.
- [RabbitMQ — Federation](https://www.rabbitmq.com/docs/federation): upstream links, remote identity và data movement.
- [Spring AMQP — Reference](https://docs.spring.io/spring-amqp/reference/): RabbitTemplate confirms/returns, listener ACKs/reconnection.
- [Spring Boot — AMQP 0-9-1 Integration](https://docs.spring.io/spring-boot/reference/messaging/amqp.html): Spring RabbitMQ connection configuration.
- [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/): env vs mounted secret behavior và access controls.
- [Kubernetes — Good Practices for Secrets](https://kubernetes.io/docs/concepts/security/secrets-good-practices/): RBAC, encryption, least privilege.








