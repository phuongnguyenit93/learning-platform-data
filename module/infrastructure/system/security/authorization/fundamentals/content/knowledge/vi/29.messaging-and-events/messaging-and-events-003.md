# Topic authorization — Phân quyền truy cập topic trong hệ thống message và event

## Mục tiêu học tập

Trong mô-đun **SECURITY_AUTHORIZATION_FUNDAMENTALS**, một quyết định phân quyền dựa trên **principal, action, resource và context**; cần phân biệt xác thực với cấp quyền, thực hành RBAC, ABAC, phân quyền theo đối tượng và tenant, đồng thời thực thi ở server. Ở chương **Message và event**, tài nguyên còn bao gồm **topic, queue, subscription, consumer group, stream và những thao tác quản trị broker**.

Bài **Topic authorization** giúp người học:

1. Phân biệt **publish/write/send**, **read/consume/subscribe**, **describe/list** và các thao tác quản trị topic.
2. Thiết kế **deny by default**, least privilege cho workload/service principal và giới hạn theo tenant, cluster, environment, namespace.
3. Nhận diện nguy cơ **wildcard/prefix, shared topics, group permissions, replay/offset reset, DLQ/retry, bridge/mirror**.
4. Giải thích ranh giới **broker-level authorization** so với **message-level/business authorization**; không coi message header hay topic name là bằng chứng quyền.
5. Kết hợp broker PEP, policy/PDP/PIP/PAP, identity, cloud IAM, kiểm toán, mã hóa và khả năng thu hồi.
6. Vận dụng TypeScript, SQL, sơ đồ, ma trận kiểm thử âm tính và tình huống thực tế đa tenant.

## 1. Topic authorization là gì?

Trong hệ thống hướng sự kiện, producer ghi thông điệp vào topic; broker nhận và lưu/chuyển thông điệp; consumer đăng ký đọc rồi thực hiện xử lý.

~~~mermaid
flowchart LR
  P["Producer"] -->|"Publish"| B["Broker / Topic orders.events"]
  B -->|"Read"| C["Billing consumer"]
  B -->|"Read"| A["Analytics consumer"]
  C -->|"Publish"| O["Topic payments.events"]
~~~

**Topic authorization** trả lời:

- **Principal nào** được phép publish hoặc consume một topic cụ thể?
- Ai được **describe, list, create, delete, alter** topic hoặc quản lý ACL?
- Quyền có giới hạn ở **tenant, môi trường, namespace, cluster, subscription, consumer group** nào không?
- Với wildcard/prefix, quyền có áp dụng cho **topic sẽ được tạo trong tương lai** không?
- Có điều kiện bổ sung về identity, thời hạn, workload, classification, approval hoặc policy version không?
- Một action nghiệp vụ như **refund.issue** có được phép chỉ vì producer có quyền publish không?

**Tên topic là một identifier, không phải chứng cứ PERMIT.** Tên khó đoán hay dễ đoán đều không làm thay đổi ranh giới quyền.

### 1.1. Ví dụ đa tenant

Giả sử SaaS có hai tenant **north** và **south**:

~~~text
tenant.north.orders.events
tenant.south.orders.events
tenant.north.payments.events
tenant.south.payments.events
~~~

Các workload:

~~~text
svc-order-north:
  publish tenant.north.orders.events

svc-billing-north:
  consume tenant.north.orders.events
  publish tenant.north.payments.events

svc-analytics-south:
  consume tenant.south.orders.events
~~~

Chính sách phải ngăn **svc-order-north** giả event của south, **svc-billing-north** đọc dữ liệu south, hoặc **svc-analytics-south** quản lý ACL/retention/delete topic của north.

### 1.2. Topic, queue và subscription không đồng nghĩa

| Resource | Ý nghĩa | Authorization thường phải xét |
| --- | --- | --- |
| **Topic / stream** | Đường sự kiện với một tên hoặc nhiều partition | Publish/write, consume/read, describe, manage |
| **Queue** | Message chờ một hoặc nhiều worker xử lý | Send, receive, ack/delete, purge, configure |
| **Subscription** | Quan hệ đăng ký nhận sự kiện | Subscribe, manage, receive |
| **Consumer group** | Điều phối consumer và trạng thái offset | Group join/read, commit/reset/describe tùy broker |
| **Exchange / subject / routing key** | Định tuyến trong RabbitMQ/NATS và hệ khác | Publish/subscribe/bind và pattern |
| **DLQ / retry topic** | Lưu thông điệp lỗi hoặc chờ chạy lại | Write, read, replay, manage |
| **Schema registry / KMS key** | Mô tả hoặc giải mã payload | Schema access, decrypt riêng |

Broker khác nhau có tên action, ngữ nghĩa resource và cấp quyền khác nhau. **Không bê nguyên Kafka ACL sang RabbitMQ, NATS hay SNS/SQS**; cần đọc security model thực tế của hệ được sử dụng.

## 2. Authentication không phải authorization

Một kết nối có thể được xác thực bằng **mTLS workload certificates**, SASL, OAuth/OIDC, IAM/cloud workload identity hoặc một gateway được ủy quyền.

Authentication trả lời **workload nào kết nối**. Authorization mới trả lời **workload đó được làm gì trên resource nào**.

~~~text
Authenticated as svc-order-north
  != PERMIT publish any topic
  != PERMIT read all historic messages
  != PERMIT create/delete topics
  != PERMIT grant new broker permissions
~~~

TLS, VPC, VPN, private network hoặc firewall không thay identity-based authorization. Một workload trong mạng nội bộ vẫn có thể bị compromise hoặc gửi nhầm destination.

### 2.1. Actor người dùng khác principal của producer

~~~text
User An
  -> API order.create
  -> service identity svc-order-north
  -> publish tenant.north.orders.events
~~~

Cần **hai lớp cấp quyền độc lập**:

1. **API authorization:** An có được tạo order đó trong tenant north không?
2. **Broker authorization:** svc-order-north có được publish vào topic orders của north không?

Một PERMIT từ broker cho publish **không chứng minh** An được thực hiện action nghiệp vụ. Trường **initiatedByUserId** trong event phải được server tạo từ identity có thẩm quyền, không dùng header do caller tự khai.

### 2.2. Rủi ro service principal dùng chung

Nếu nhiều app dùng **svc-backend-all** có quyền **read/write/manage mọi topic**, compromise một app có thể dẫn đến đọc event nhạy cảm, giả payment/role-change events, mở subscription lấy dữ liệu lâu dài hoặc xóa topic.

Dùng **identity theo workload và permission/topic scope tối thiểu**, credential riêng theo environment và audit riêng. Không cấp ALL chỉ để xử lý một lỗi authorization ban đầu.

## 3. Các nhóm action cần tách biệt

**Data plane** truyền/nhận message; **control plane** tạo, cấu hình và quản trị broker.

| Nhóm | Action khái niệm | Rủi ro khi cấp rộng |
| --- | --- | --- |
| Publish | topic.publish / write / send | Giả event, kích hoạt workflow ngoài ý định |
| Consume | topic.read / receive | Đọc event cũ, dữ liệu PII/tài chính |
| Subscribe | subscription.create / bind | Mở luồng nhận dữ liệu lâu dài |
| Describe | topic.describe / metadata | Tiết lộ tên, topology, partitions và volume |
| List | topic.list | Liệt kê tenant, hệ thống, data domains |
| Create | topic.create | Chiếm namespace, tạo resource có quyền kế thừa |
| Delete / Purge | topic.delete / queue.purge | Mất dữ liệu và gián đoạn pipeline |
| Alter | topic.alter_config | Đổi retention, cleanup, routing, visibility |
| Manage ACL | policy.grant / policy.revoke | Leo thang quyền |
| Group operation | consumer_group.join / offsets.manage | Tranh chấp group, replay, làm gián đoạn tiến độ |
| Transaction | transactional_id.use | Can thiệp luồng producer theo semantics broker |
| Replay / DLQ | message.replay / dlq.read | Tái thực thi tác vụ và đọc dữ liệu thất bại |
| Schema / decrypt | schema.read/alter, kms.decrypt | Giải mã payload hoặc phá tương thích |

Tên action chỉ là **mô hình giảng dạy**, không phải DSL của một broker cụ thể. ACL cần ánh xạ sang operation thật trong sản phẩm/phiên bản được triển khai.

### 3.1. Read và metadata đều đáng bảo vệ

Một consumer có quyền **Read** có thể đọc dữ liệu còn trong retention, kể cả message từ trước khi service được cấp quyền, nếu mô hình broker và offset cho phép. Nó cũng có thể xuất file/cache và giữ dữ liệu sau khi mất quyền broker.

Quyền **Describe/List** có thể lộ tên tenant, loại dữ liệu, sự tồn tại của payments topic, mức sử dụng hoặc cấu trúc hạ tầng. Cần cân nhắc **discovery permission** riêng khi metadata nhạy cảm.

### 3.2. Publish không mặc nhiên cần consume

Producer chuyên ghi **order.created** không nên mặc nhiên có Read/Subscribe. Consumer analytics chỉ đọc events có thể không cần Write/Delete/Alter. Khi app báo permission denied, tìm **operation chính xác còn thiếu**, không cấp toàn bộ nhóm quyền.

## 4. Tài nguyên, tenant và context

Một quyết định trừu tượng:

~~~json
{
  "principal": "service:svc-billing-north",
  "action": "topic.consume",
  "resource": {
    "environment": "production",
    "cluster": "prod-messaging",
    "namespace": "saas",
    "tenantId": "north",
    "topic": "tenant.north.orders.events",
    "classification": "internal"
  },
  "context": {
    "workloadIdentityVerified": true,
    "policyVersion": "v7"
  }
}
~~~

Chỉ PERMIT nếu:

1. **Principal** được broker/gateway xác thực, không lấy từ message header.
2. **Action** đến từ operation thực, không do client nói mình đang “chỉ đọc”.
3. **Resource** có cluster/topic/tenant mapping đáng tin.
4. **Scope** được xác minh cho environment/tenant/namespace.
5. **Grant** còn hiệu lực, điều kiện ABAC thỏa và mandatory DENY không áp dụng.
6. Kết quả PDP rõ ràng là PERMIT; unknown/INDETERMINATE không được coi ALLOW.

### 4.1. Cô lập môi trường

Quyền publish ở **staging** không tự tạo quyền publish ở **production**. Tách clusters/namespaces hoặc credentials theo policy; không tái sử dụng cùng service secret với wildcard across environments.

### 4.2. Tên topic không chứng minh tenant thật

Client có thể gửi:

~~~json
{
  "topic": "tenant.south.orders.events",
  "tenantId": "north",
  "isAuthorized": true
}
~~~

Broker/gateway phải kiểm tra **resource mapping tin cậy**, không tin tenantId hoặc isAuthorized từ payload. Topic name là locator; trong shared topic, tenant còn nằm bên trong event nên **broker topic ACL có thể không bảo vệ được từng tenant**.

### 4.3. Shared topic không tạo tenant isolation

Một thiết kế:

~~~text
topic: orders.events
headers: x-tenant-id=north
payload: event...
~~~

nếu consumer north được broker cấp **Read** trên topic chung, consumer thường nhận được message của south trước khi client filter theo tenant header.

**Client-side filtering không phải security boundary.** Thay thế có thể gồm:

- Topic hoặc subscription tách theo tenant nếu broker enforce được.
- Trusted router/fan-out đọc shared topic, xác minh provenance và phân phối đến destination tách tenant có ACL.
- Message-level encryption với key riêng tenant như một lớp bổ trợ; vẫn cần bảo vệ metadata và key access.
- Chính sách chia sẻ rõ ràng nếu business chủ ý cho nhiều tenant đọc cùng luồng.

## 5. Least privilege với publisher, subscriber và admin

| Principal | Quyền cần | Quyền không cần |
| --- | --- | --- |
| svc-orders-north | Publish orders của north | Read payments, Alter/Delete, ACL admin |
| svc-billing-north | Consume orders north; Publish payments north | Read topics south, ACL admin |
| svc-analytics-north | Consume topic analytics đã được lọc dữ liệu | Đọc toàn bộ payments raw nếu không cần |
| svc-topic-provisioner | Create/Configure theo request đã duyệt | Không mặc nhiên Read/Write business data |
| svc-dlq-reprocessor-north | Consume DLQ north; replay destination được duyệt | Replay mọi topic hoặc tenant |
| svc-security-audit | Xem audit/metadata hợp lệ | Không tự có quyền đọc raw events |

Quyền mới, action chưa phân loại hoặc topic chưa có policy phải **DENY mặc định**.

### 5.1. Nguy cơ wildcard/prefix

Rule quá rộng:

~~~text
principal=svc-orders-north
resource=topic:tenant.*
operations=ALL
~~~

có thể cấp cả quyền của south, payments, security events, DLQ hoặc topic tương lai.

Rule hẹp hơn:

~~~text
principal=svc-orders-north
resource=topic:tenant.north.orders.events
operation=PUBLISH
~~~

Một **prefix grant** có thể cần cho auto-provisioning, nhưng phải xem nó có áp dụng cho topic tương lai, loại dữ liệu nhạy cảm, tenant khác hoặc environment khác không.

### 5.2. Prefix boundary và canonicalization

Ví dụ thiếu an toàn:

~~~typescript
// SAI: vẫn khớp tên tenant.northwest.orders.events.
if (topic.startsWith("tenant.north")) {
  return "PERMIT";
}
~~~

Nếu buộc dùng prefix, phải xác minh **ranh giới segment**, canonicalization, tenant mapping và naming policy. Không tự giả định URL encoding, Unicode variants, case sensitivity hay separator của broker giống nhau.

### 5.3. Create permission và namespace squatting

Một principal được **Create topic** có thể tạo topic mới trùng pattern mà một consumer khác có quyền read. Nếu broker có **auto-create topics**, việc chỉ gửi yêu cầu có tên mới cũng có thể có tác động control-plane.

Cần xét:

- **Ai** được tạo trong namespace/prefix nào?
- Topic mới có **ACL mặc định** gì?
- Có thể đặt tên giống resource business/tenant khác không?
- Producer có thể lợi dụng auto-create để bơm event đến consumer đặc quyền không?
- Có policy phê duyệt tên, owner, data classification và retention không?

## 6. Broker PEP và ứng dụng PEP có vai trò khác nhau

~~~mermaid
flowchart TD
    A["Business request"] --> B["Application PEP: user/action/object"]
    B --> C{"Business PERMIT?"}
    C -->|"Không"| X["DENY, no business side effect"]
    C -->|"Có"| D["Authenticated producer workload"]
    D --> E["Broker PEP: publish/topic permissions"]
    E --> F{"Broker PERMIT?"}
    F -->|"Không/unknown"| X
    F -->|"Có"| G["Durable event"]
    G --> H["Consumer: authenticated workload"]
    H --> I["Broker PEP: topic + group permissions"]
    I --> J{"Broker PERMIT?"}
    J -->|"Không/unknown"| X
    J -->|"Có"| K["Validate event provenance/schema/business action"]
    K --> L["Process + audit"]
~~~

| Thành phần | Trách nhiệm |
| --- | --- |
| Broker PEP | Chặn publish/read/manage dựa trên authenticated principal |
| Broker PDP/ACL evaluator | Tính effective grants theo topic, group, cluster và operations |
| PIP | Workload identity, topic/tenant mapping, ACL sources, policy context |
| PAP | Quản trị grants, namespace, policy versions và approval |
| Application PEP/PDP | Xác minh quyền business action của user và resource |
| Consumer handler | Kiểm tra event provenance, payload integrity, workflow state và idempotency |
| Audit | Ghi authorization/enforcement/execution tách biệt |

Broker có thể triển khai ACL nội bộ không gọi PDP mạng từng message; mô hình **PEP/PDP/PIP** chỉ mô tả trách nhiệm, không bắt buộc kiến trúc microservice.

### 6.1. Không biến quyền publish thành quyền tài chính

Một event:

~~~json
{
  "eventType": "payment.refund.requested",
  "tenantId": "north",
  "paymentId": "pay-81",
  "requestedByUserId": "usr-an",
  "amountMinorUnits": 99000
}
~~~

Nếu consumer thấy event được publish vào topic “được bảo vệ” rồi tự động refund, nó có thể bị **confused deputy**. Broker chỉ biết publisher có quyền Write trên topic; không chứng minh **usr-an có refund.issue**, payment-81 thuộc north hoặc workflow hợp lệ.

Consumer phải xác minh **producer identity/provenance**, schema, tenant/resource và business authorization qua nguồn có thẩm quyền trước khi tạo side effect.

## 7. Kafka: topic ACL không phải toàn bộ security model

**Apache Kafka** là ví dụ hữu ích vì quyền thao tác thường liên quan **nhiều resource types**: topic, group, cluster và transactional ID. Các operation được broker hỗ trợ tùy phiên bản, cơ chế authorizer và nền tảng Kafka được quản lý.

### 7.1. Producer và consumer thường cần nhiều hơn một ACL

Một producer muốn ghi có thể cần quyền **Write trên topic**, cùng những quyền phụ thuộc cho một số chế độ như idempotent/transactional producer hoặc metadata access. Consumer thường cần **Read trên topic** và **Read trên consumer group**, cũng như metadata operations tương ứng.

**Không coi bảng này là lệnh cấu hình universal.** Kiểm tra permission matrix của Kafka distribution/version đang chạy; nhiều operation có quan hệ ngầm (ví dụ Read/Write có thể bao hàm Describe trong semantics ACL Kafka), còn transaction/group operation có điều kiện riêng.

| Nhu cầu | Resource phải xét | Rủi ro |
| --- | --- | --- |
| Produce đơn giản | Topic và quyền metadata cần thiết | Không ghi được hoặc mở Write sai topic |
| Produce với transactions | Topic và TransactionalId/cluster permissions tương ứng | Producer khác có thể mạo danh transactional workflow nếu cấp quá rộng |
| Consume theo group | Topic + Group, đôi khi metadata operation | Đọc đúng topic nhưng join group trái phép |
| Describe/list | Topic/cluster metadata theo broker | Liệt kê topic nhạy cảm |
| Create topic | Topic/cluster control-plane authorization | Tự tạo topic thuộc namespace khác |
| Alter/Delete | Topic config/lifecycle | Hủy retention hoặc phá dữ liệu |
| ACL management | Cluster/topic security administration | Leo thang quyền, mở Read mọi topic |
| Offset administration | Group/topic operations theo API cụ thể | Rewind/replay hoặc thay tiến độ xử lý |

**Người có quyền Topic Read chưa chắc có quyền tham gia mọi Group**; ngược lại, Group permission cũng không thay Read trên topic. Phải kiểm tra đủ tài nguyên mà operation thật tác động.

### 7.2. Consumer group là một ranh giới phụ

Ví dụ:

~~~text
Topic = tenant.north.orders.events
Group = billing-north-v1
Principal = svc-billing-north
~~~

Một consumer có thể cần quyền trên **cả topic và group**, nên quản trị group phải giới hạn theo workload/tenant. Dùng group chung cho nhiều application có thể gây:

- Tranh chấp membership/rebalance làm chậm xử lý.
- Consumer có quyền không phù hợp tham gia group.
- Offset commit làm thay đổi vị trí xử lý của ứng dụng khác.
- Nhiễu dữ liệu khi các ứng dụng dùng chung group sai kiến trúc.

**Group ID không phải tenant ID được xác minh.** Không dùng convention tên group do client tùy chọn làm ranh giới nếu broker grant wildcard.

### 7.3. Replay và reset offset

Kafka retention có thể còn nhiều sự kiện lịch sử. Nếu service vừa có quyền topic Read vừa được phép dùng một group mới/offset thích hợp, nó có thể đọc lại **những thông điệp cũ** vẫn đang lưu.

Cần xem xét **read from beginning** như một năng lực có hậu quả dữ liệu:

~~~text
Fresh consumer group
  -> choose earliest retained offset
  -> consume events từ nhiều ngày trước
  -> có thể thu thập dữ liệu không còn cần cho mục đích hiện tại
~~~

Quyền Read theo broker thường không tự giới hạn “chỉ message mới kể từ lúc cấp grant” trừ khi hệ thống xây thêm cơ chế tương ứng. Nếu điều kiện dữ liệu đòi giới hạn thời gian, có thể cần **topic tách, TTL/retention riêng, trusted replay service hoặc scoped data sharing**.

Đổi offset/reset tiến độ còn là **hành động vận hành** có thể gây trùng lặp và kích hoạt lại side effects; không coi nó chỉ là thao tác đọc vô hại.

### 7.4. Auto-create, wildcard principal và deny rule

Kafka có thể được cấu hình auto-create topics trong một số trường hợp. Khi producer tham chiếu một topic chưa tồn tại, phải xét nó có thể **tạo topic** hoặc gây provisioning theo quyền hiện hành không.

Rủi ro với cấu hình quá rộng:

~~~text
Principal=*      Topic=*      Operation=ALL
~~~

hoặc một broker có principal với quyền super-user bypass ACLs.

**Sự vắng mặt của ACL** không nhất thiết tương đương DENY trong mọi cấu hình broker: phải kiểm tra mặc định authorizer, tùy chọn về principals được phép khi không có ACL và danh sách super users ở môi trường đang dùng. Hợp đồng mong muốn ở mức hệ thống là **không mở quyền ngoài ý định khi chưa có allow hợp lệ**.

### 7.5. Broker authentication và network không thay nhau

Kafka client có SASL hoặc mTLS phù hợp không có nghĩa topic ACL đã được bật và kiểm chứng. Ngược lại, ACL hoàn hảo không bảo vệ transport nếu credentials hoặc data bị gửi không mã hóa.

Khi triển khai cần kiểm tra đồng thời: **broker listener, identity mapping, authorization plugin, default policy, cluster separation, permissions, secrets rotation, audit và test từ một principal không có quyền**.

## 8. Các broker khác: nguyên tắc chung, cơ chế khác

### 8.1. RabbitMQ

RabbitMQ thường áp dụng permissions trên **virtual host**, với các nhóm **configure, write, read** và regex patterns cho tài nguyên. Exchange, queue, routing và binding có thể dẫn đến quyền bổ sung theo thao tác cụ thể.

Cần kiểm tra:

- Virtual host có tách tenant/environment không.
- Regex cho write/read/configure có quá rộng không.
- User được publish vào **exchange** nào, binding có làm event tới queue không thuộc quyền mong muốn không.
- Người tạo queue/binding có thể tự mở subscription tới luồng nhạy cảm không.
- Management API và role quyền quản trị có khác data-plane permissions không.

**Regex tên queue hoặc exchange không có khả năng hiểu tenant của payload.** Topic routing key không thay business authorization.

### 8.2. NATS

NATS có mô hình quyền **publish/subscribe theo subject patterns**; JetStream còn có streams, consumers và API subjects quản trị cần kiểm soát. Wildcards có thể khớp nhiều cấp subject.

Cần xem xét **subject permissions, request/reply inbox subjects, JetStream API access, message import/export hoặc account boundaries**, không chỉ quyền publish vào một subject duy nhất.

Một consumer được subscribe pattern quá rộng có thể nhận events nhiều tenant. Một principal có quyền gửi lệnh quản trị JetStream qua API subjects có thể có quyền cao hơn nhiều so với chỉ publish business events.

### 8.3. Amazon SNS/SQS và các dịch vụ managed

SNS topic publish/subscribe và SQS queue send/receive/delete có thể dùng **IAM identity policies, resource policies** và điều kiện khác; cross-account subscription cần xét tài nguyên ở **cả phía nguồn và đích**.

Cần kiểm tra:

- Principal/role được cấp đúng topic/queue ARN, không Resource wildcard toàn tài khoản.
- Policy nguồn có cho principal ngoài account/tenant subscribe không.
- Subscription endpoint là queue/Lambda/HTTP bên nào và có thể chuyển dữ liệu tới nơi ngoài ý định không.
- Queue có chính sách cho SNS service principal gửi đúng source topic ARN không.
- DLQ/redrive policies và kms decrypt có đúng scope không.
- Cloud admin role có quyền chỉnh resource policy, subscription, encryption hoặc data retention không.

Không tự cho rằng cloud IAM role có quyền Publish sẽ có cả Read, hay quyền AWS console nhìn thấy topic tương đương quyền subscribe dữ liệu.

### 8.4. Tóm tắt điểm tương đồng

| Vấn đề | Kafka | RabbitMQ | NATS/JetStream | Managed SNS/SQS |
| --- | --- | --- | --- | --- |
| Resource phân quyền | Topic, Group, Cluster, TransactionalId | vhost, exchange, queue | Account, subject, stream/consumer | Topic, queue, IAM/resource policy |
| Subscribe/read | Topic/Group operations | Read/consume từ queue | Subscribe subject/consumer | SQS ReceiveMessage, subscription controls |
| Publish | Topic Write | Exchange publish/write | Publish subject | SNS Publish/SQS SendMessage |
| Wildcards | Literal/prefixed ACL patterns tùy authorizer | Regex resource permissions | Subject wildcards | IAM ARNs/actions/conditions |
| Admin | Broker ACL/controller/admin ops | Configure/management users | JetStream API/admin | IAM and service control plane |
| Tenant isolation | ACL/namespaces/topics/clusters | vhosts/regex/groups | accounts/subjects | accounts/ARNs/resource policies |

Bảng chỉ giúp **đặt câu hỏi kiểm tra**, không phải cấu hình hoàn chỉnh. Phải test bằng principal thật của từng broker.

## 9. Topic naming và policy-as-code

Đặt tên rõ ràng giúp quản trị nhưng **không tạo quyền**. Ví dụ naming standard:

~~~text
<environment>.<domain>.<tenant>.<resource>.<event-class>
prod.commerce.north.orders.public-events
prod.finance.north.payments.restricted-events
prod.finance.north.payments.dlq
~~~

Một tổ chức có thể dùng order khác cho các segment. Điều quan trọng là các trường phải được quản lý từ **trusted metadata** và policy engine biết mapping đúng.

### 9.1. Manifest khai báo topic có owner và classification

~~~yaml
# YAML minh họa về inventory; không thuộc một broker DSL cụ thể.
topics:
  - id: prod.commerce.north.orders.public-events
    environment: production
    tenantId: north
    domain: commerce
    classification: internal
    ownerTeam: order-platform
    retentionDays: 7
    canPublish:
      - svc-orders-north
    canConsume:
      - svc-billing-north
      - svc-analytics-north
    canManage:
      - svc-topic-provisioner
    dlq: prod.commerce.north.orders.dlq

  - id: prod.finance.north.payments.restricted-events
    environment: production
    tenantId: north
    classification: restricted
    ownerTeam: finance-platform
    canPublish:
      - svc-billing-north
    canConsume:
      - svc-ledger-north
~~~

Đây là mô hình inventory để **generate/review ACL**. Không coi file YAML được đặt trong repository là security boundary nếu broker vẫn cho mọi principal Read/Write.

### 9.2. Mapping business action sang broker operation

Ứng dụng có thể khai báo:

~~~text
Business:
  order.create    -> authorized producer emits order.created
  payment.approve -> authorized producer emits payment.approved

Broker:
  svc-order-north may PUBLISH orders.events
  svc-billing-north may CONSUME orders.events
  svc-billing-north may PUBLISH payments.events
~~~

Không dùng topic authorization để thay hoàn toàn RBAC/ABAC/SoD của action nghiệp vụ. Nếu service publish sự kiện payment.approved dù actor chưa được quyền approve payment, broker ACL chưa đủ để phát hiện.

## 10. Kiểm tra effective permissions và privilege inheritance

Một principal có thể có permission qua:

- Direct topic ACL.
- Workload role hoặc group.
- IAM identity policy kết hợp resource policy.
- Namespace/cluster-level grant.
- Prefix/pattern ACL.
- Superuser/broker admin bypass.
- Temporary credentials/role assumption.
- Delegation từ gateway.

Vì vậy xem một bảng direct ACL riêng có thể bỏ sót **effective rights**.

### 10.1. Mô hình đánh giá

~~~text
effectivePermission =
  resolveAuthenticatedPrincipal
  + all direct and inherited grants
  + resource/prefix/namespace patterns
  + policy conditions and explicit denies
  + trusted environment/tenant metadata
  + privileged exceptions if explicitly approved
~~~

**DENY hoặc missing permission** phải được xử lý theo combining rules của broker/IAM thực. Không khẳng định một thuật toán deny-overrides chung cho mọi broker nếu thực tế có superuser, policy order, permit-overrides hoặc resource policy semantics khác.

### 10.2. Kiểm toán quyền publish và read tách biệt

Một report định kỳ có thể tìm:

- Workload có **Read** trên payment topics nhưng không có business reason.
- Producer được **Write** vào security/admin events.
- Role có **Read + Write + Delete + Alter** trên cùng wildcard.
- Consumer group grants quá rộng hoặc dùng chung.
- DLQ permission mở cho nhiều teams.
- Topic không còn owner/classification/retention policy.
- Credential của staging được dùng ở prod.
- Service account inactive nhưng grants chưa revoke.
- Grant mới tự áp vào topics được tạo về sau.
- Superuser principal hoặc managed policy thay đổi mà không có review.

Không tự động gỡ mọi quyền sau khi finding xuất hiện; cần xác minh nguồn grant, impact và cách sửa theo policy để tránh gây outage ngoài ý định.

## 11. DLQ, retry và replay là các topic cần phân quyền riêng

**Dead-letter topic/queue** thường chứa các message mà consumer không xử lý được. Chúng có thể chứa:

- Payload nhạy cảm mà business consumer ban đầu có quyền xem.
- PII hoặc dữ liệu tài chính ở định dạng raw.
- Error context, stack fragment hoặc schema metadata.
- Event chưa được xác thực/invalid, có khả năng chứa attacker-controlled input.

Do vậy **DLQ không phải nơi công khai cho tất cả developer để debug**.

### 11.1. Phân tách quyền DLQ

| Principal | Quyền cần trên DLQ | Không nên có |
| --- | --- | --- |
| Consumer lỗi có cơ chế DLQ | Write vào DLQ của đúng tenant | Read DLQ mọi tenant |
| On-call được phê duyệt | Read sanitized diagnostic hoặc scoped DLQ access | Global Read không thời hạn |
| Replay worker | Read DLQ, Write destination theo approved replay plan | Bất kỳ destination nào |
| Topic admin | Quản lý cấu hình/retention có kiểm soát | Không mặc định xem payload |
| Security audit | Metadata và event logs | Không tự có KMS decrypt mọi payload |

### 11.2. Replay không chỉ là đọc

Một người có thể đọc message cũ rồi gửi lại vào topic đầu vào. Hậu quả có thể là:

~~~text
payment.refund.requested từ 3 ngày trước
  -> replay vào current topic
  -> refund handler thực hiện lại nếu thiếu idempotency
~~~

Replay phải kiểm tra **nguồn thông điệp, destination, action, tenant, duplicate IDs, business state, permissions tại thời điểm replay**, transaction/idempotency và audit.

**Quyền đọc DLQ không tự bao gồm quyền replay**. Nên có approval cho replay nhạy cảm, phạm vi nhỏ, quota/rate limit và hậu kiểm.

### 11.3. Retry queues và poison messages

Một message thất bại liên tục có thể bị đẩy qua nhiều retry topics. Mỗi topic cần quyền riêng. Không cho rằng retry là “nội bộ nên không cần ACL”; retry workers thường có khả năng gây side effect đáng kể.

Giới hạn retry count/backoff, phát hiện poison messages và không log raw payload bí mật. Nếu pipeline phát tán lỗi qua Slack/email, diagnostic phải được **sanitized** trước khi ra ngoài.

## 12. Retention, lịch sử dữ liệu và quyền sau khi revoke

Nếu broker vẫn giữ event 30 ngày, cấp **Read** hôm nay có thể cho đọc nhiều event của tuần trước nếu consumer có thể chọn offset hoặc subscription tương ứng.

Điều này có nghĩa:

- Quyền Read cần đánh giá theo **toàn bộ loại dữ liệu tồn tại trong retention**, không chỉ sự kiện “sắp tới”.
- Thay đổi classification của topic có thể yêu cầu thay grants và xử lý dữ liệu cũ.
- Thu hồi Read **không xóa bản sao** consumer đã tải hoặc export.
- Cần policy retention, encryption, consumer access và data lifecycle nhất quán.
- Tenant offboarding/merge có thể yêu cầu lưu giữ theo luật/hợp đồng nhưng không tiếp tục cấp quyền ngoài tenant.

### 12.1. Mã hóa không thay authorization

Mã hóa transport (TLS), at-rest và message-level encryption đều hữu ích, nhưng bảo vệ các lớp khác nhau:

| Bảo vệ | Giúp gì | Không thay được |
| --- | --- | --- |
| TLS | Bảo vệ kết nối producer/broker/consumer | Topic ACL và business authorization |
| At-rest encryption | Bảo vệ lưu trữ vật lý | Không chặn Read bởi principal đã được cấp quyền |
| Message-level encryption | Bảo vệ nội dung payload khỏi consumer không có key | Không che toàn bộ metadata/timing/topic access |
| KMS IAM | Kiểm soát key decrypt | Không tự chặn publish giả event |
| Data minimization | Giảm sự kiện chứa PII không cần thiết | Broker principal authorization |
| Retention policy | Giới hạn lịch sử còn được lưu | Không thu hồi bản copy đã đọc |

Nếu payload được mã hóa theo tenant, phải bảo vệ **kms.decrypt** theo tenant/workload, rotation, audit và data residency; một consumer có quyền broker Read vẫn có thể xem event metadata và encrypted blob.

## 13. TypeScript: gateway publish có authorization ở hai lớp

Ví dụ sau là **mã minh họa theo hợp đồng**, không sử dụng trực tiếp Kafka SDK hay một broker cụ thể. Hệ thống có API nhận yêu cầu tạo order, ghi thay đổi bằng transaction, sau đó xuất event qua outbox.

### 13.1. Các kiểu dữ liệu

~~~typescript
type Decision =
  | "PERMIT" | "DENY" | "NOT_APPLICABLE" | "INDETERMINATE";

type VerifiedUser = {
  id: string;
  tenantId: string;
  active: boolean;
};

type VerifiedWorkload = {
  principalId: string;
  environment: "production" | "staging";
  active: boolean;
};

type TopicResource = {
  name: string;
  tenantId: string;
  cluster: string;
  classification: "internal" | "restricted";
};

type CreateOrder = {
  itemIds: readonly string[];
  deliveryAddressId: string;
};

type Order = {
  id: string;
  tenantId: string;
  createdByUserId: string;
  version: number;
};

interface TrustedOrderPDP {
  authorizeBusinessAction(
    user: VerifiedUser,
    action: "order.create",
    tenantId: string
  ): Promise<Decision>;
}

interface TrustedTopicPDP {
  authorizeBrokerAction(
    workload: VerifiedWorkload,
    action: "topic.publish",
    topic: TopicResource
  ): Promise<Decision>;
}

interface TrustedTopicRegistry {
  getOrdersTopicForTenant(
    tenantId: string
  ): Promise<TopicResource | null>;
}

interface OrderTransaction {
  createOrder(args: {
    tenantId: string;
    createdByUserId: string;
    itemIds: readonly string[];
    deliveryAddressId: string;
  }): Promise<Order>;

  addOutboxEvent(event: {
    eventId: string;
    topicName: string;
    tenantId: string;
    orderId: string;
    createdByUserId: string;
    eventType: "order.created";
  }): Promise<void>;
}

interface OrderDatabase {
  transaction<T>(
    fn: (tx: OrderTransaction) => Promise<T>
  ): Promise<T>;
}
~~~

Đây là các **interfaces cho dependencies đáng tin**. Một TypeScript type không đảm bảo input thực sự đã xác thực. Identity/session adapter, topic registry và PDP phải được triển khai đúng.

### 13.2. Một lệnh tạo order và chuẩn bị event

~~~typescript
async function createOrderAndQueueEvent(
  user: VerifiedUser,
  producerWorkload: VerifiedWorkload,
  payload: CreateOrder,
  businessPdp: TrustedOrderPDP,
  topicPdp: TrustedTopicPDP,
  topics: TrustedTopicRegistry,
  db: OrderDatabase,
  newEventId: () => string
): Promise<
  | { state: "committed"; orderId: string }
  | { state: "denied" }
  | { state: "unavailable" }
> {
  if (!user.active || !producerWorkload.active) {
    return { state: "denied" };
  }

  if (producerWorkload.environment !== "production") {
    return { state: "denied" };
  }

  if (payload.itemIds.length < 1 ||
      payload.itemIds.length > 100 ||
      !payload.deliveryAddressId) {
    return { state: "denied" };
  }

  const businessDecision =
    await businessPdp.authorizeBusinessAction(
      user, "order.create", user.tenantId
    );
  if (businessDecision === "INDETERMINATE") {
    return { state: "unavailable" };
  }
  if (businessDecision !== "PERMIT") {
    return { state: "denied" };
  }

  // Topic mapping do registry phía server cung cấp,
  // không nhận topicName từ request body của user.
  const topic = await topics.getOrdersTopicForTenant(
    user.tenantId
  );
  if (!topic || topic.tenantId !== user.tenantId
      || topic.cluster !== "prod-messaging") {
    return { state: "denied" };
  }

  const topicDecision = await topicPdp.authorizeBrokerAction(
    producerWorkload, "topic.publish", topic
  );
  if (topicDecision === "INDETERMINATE") {
    return { state: "unavailable" };
  }
  if (topicDecision !== "PERMIT") {
    return { state: "denied" };
  }

  const eventId = newEventId(); // Server-generated, unique.
  const order = await db.transaction(async tx => {
    const created = await tx.createOrder({
      tenantId: user.tenantId,
      createdByUserId: user.id,
      itemIds: payload.itemIds,
      deliveryAddressId: payload.deliveryAddressId
    });

    await tx.addOutboxEvent({
      eventId,
      topicName: topic.name,
      tenantId: created.tenantId,
      orderId: created.id,
      createdByUserId: user.id,
      eventType: "order.created"
    });
    return created;
  });

  return { state: "committed", orderId: order.id };
}
~~~

**Chú ý: trạng thái committed ở ví dụ là order + outbox đã commit trong database, không phải event đã được broker phát.** Một relay được xác thực phải đọc outbox, publish đúng topic theo IAM/ACL hiện hành và ghi nhận kết quả gửi sau đó.

### 13.3. Vì sao vẫn cần broker ACL thực?

**topicPdp** trong ứng dụng là một **pre-check**; nó không đủ để bảo vệ broker nếu credential producer thực tế có quyền **Write ALL**. Relay/producer kết nối tới broker phải dùng identity riêng và chính broker phải **enforce ACL** tại operation publish.

Ngược lại, nếu broker chỉ biết service principal **svc-orders-north** được publish, nó không biết liệu user An có được **order.create** hay không. Phải giữ cả hai lớp.

### 13.4. Các giới hạn và điều kiện production

1. **user** và **producerWorkload** phải đến từ identity layer có thẩm quyền. Client không được tự gửi principalId/tenantId rồi được tin.
2. **Topic registry** phải khẳng định tenant, cluster, namespace và classification, không cho user tự chọn destination có thể gửi sang south.
3. Business authorization trong ví dụ chỉ xét tenant; production cần kiểm tra **itemIds, deliveryAddressId, quota, order scope và action** cụ thể.
4. Transaction phải đảm bảo atomicity giữa **order row và outbox row**; không tuyên bố atomic với Kafka transaction nếu chỉ dùng database transaction.
5. Nếu business grant/tenant membership đổi giữa pre-check và commit, cần **authorization freshness/consistency** theo SLA; transaction của order DB không tự khóa IAM.
6. **eventId** phải có uniqueness/idempotency và schema version; relay cần xử lý retry/dedup.
7. Broker publish có thể lỗi sau commit: outbox relay phải retry và không nói event đã gửi khi chưa có broker acknowledgment theo contract.
8. Trạng thái **unavailable** cần được map thành API error an toàn; không fallback ALLOW hoặc gửi message khi PDP không thể xác minh.
9. **TopicPdp** chỉ kiểm mô hình logic; broker ACL và credentials thực mới bảo vệ đường Write.
10. **Outbox relay** không được tự cho phép topicName bất kỳ trong record do actor không đáng tin ghi. Dữ liệu outbox phải do ứng dụng đáng tin tạo và có policy đối chiếu destination khi relay.
11. Cần audit actor, action, resource, topic, policy, commit/outbox/publish outcome; không log raw dữ liệu nhạy cảm.
12. Với tài nguyên thuộc cùng tenant nhưng **classification restricted**, action nghiệp vụ có thể yêu cầu field/consent/step-up khác; không mặc định tenant match là PERMIT.

## 14. TypeScript: một consumer không chỉ tin event header

Một consumer đọc **orders.events** bằng workload identity đã được broker cho phép **Read**, rồi cập nhật ledger nội bộ.

Event có thể chứa tenantId, orderId, actorUserId. Các trường này **không phải nguồn ủy quyền độc lập**, vì producer có thể bug/compromised hoặc schema có thể bị giả nếu nhiều producer dùng chung topic.

### 14.1. Trusted event envelope

~~~typescript
type EventEnvelope = {
  eventId: string;
  type: string;
  schemaVersion: number;
  tenantId: string;
  aggregateId: string;
  occurredAt: string;
  payload: unknown;
  producerPrincipalId: string;
};

type VerifiedBrokerRecord = {
  topic: string;
  partition: number;
  offset: string;
  // Broker adapter đã xác minh topic/connection,
  // nhưng không mặc nhiên chứng minh producer bên trong payload.
  body: unknown;
};

interface EventSecurity {
  resolveTopic(topic: string): Promise<TopicResource | null>;

  verifyEventEnvelope(
    record: VerifiedBrokerRecord,
    expectedProducer: string
  ): Promise<EventEnvelope | null>;

  authorizeConsumerBusinessAction(
    action: "ledger.apply_order",
    tenantId: string,
    aggregateId: string,
    producerPrincipalId: string
  ): Promise<Decision>;
}

interface LedgerTx {
  eventAlreadyApplied(eventId: string): Promise<boolean>;
  applyAuthorizedOrderEvent(event: EventEnvelope): Promise<void>;
  markEventApplied(eventId: string): Promise<void>;
}

interface LedgerDb {
  transaction<T>(fn: (tx: LedgerTx) => Promise<T>): Promise<T>;
}
~~~

Nếu broker không cung cấp thông tin producer trên từng record một cách đáng tin, **verifyEventEnvelope** phải dựa vào một cơ chế end-to-end đã thiết kế như **signed envelope, trusted ingress, topic-per-producer hoặc integrity/provenance metadata**. Không được coi **producerPrincipalId** trong JSON là đã xác thực chỉ vì nó có dạng ID hợp lệ.

### 14.2. Handler có kiểm tra nguồn, tenant và idempotency

~~~typescript
async function processOrderEvent(
  record: VerifiedBrokerRecord,
  expectedTenantId: string,
  security: EventSecurity,
  db: LedgerDb
): Promise<"applied" | "duplicate" | "rejected"> {
  const topic = await security.resolveTopic(record.topic);
  if (!topic || topic.tenantId !== expectedTenantId) {
    return "rejected";
  }

  const event = await security.verifyEventEnvelope(
    record, "svc-orders-" + expectedTenantId
  );
  if (!event) return "rejected";

  if (event.tenantId !== expectedTenantId ||
      event.type !== "order.created" ||
      event.schemaVersion !== 1 ||
      event.producerPrincipalId !==
        "svc-orders-" + expectedTenantId) {
    return "rejected";
  }

  const decision =
    await security.authorizeConsumerBusinessAction(
      "ledger.apply_order",
      event.tenantId,
      event.aggregateId,
      event.producerPrincipalId
    );
  if (decision !== "PERMIT") return "rejected";

  return db.transaction(async tx => {
    if (await tx.eventAlreadyApplied(event.eventId)) {
      return "duplicate";
    }

    // Adapter phải kiểm tra aggregate hiện hành,
    // schema của payload và các invariant nghiệp vụ.
    await tx.applyAuthorizedOrderEvent(event);
    await tx.markEventApplied(event.eventId);
    return "applied";
  });
}
~~~

### 14.3. Những gì ví dụ chưa tự giải quyết

- **Broker subscription authorization** phải được cưỡng chế ngoài handler; code này không thể cứu dữ liệu mà broker đã cho principal không đúng đọc trước đó.
- **verifyEventEnvelope** cần integrity/provenance thật; so string producer ID từ payload đơn lẻ là không an toàn.
- **eventId** phải unique trong miền phù hợp, chống replay/idempotency theo transaction; nếu attacker kiểm soát eventId có thể gây collision cần thiết kế key.
- **Business resource state** có thể đổi sau khi event được tạo; consumer phải kiểm tra source-of-truth, đặc biệt cho event nhạy cảm như payment/role change.
- **Schema version** chỉ là dấu hiệu contract; cần validate payload theo schema, giới hạn kích thước và chống untrusted fields.
- **Error/retry classification** phải có đường DLQ, audit và backoff; không bỏ message âm thầm nếu action đáng lẽ cần được điều tra.
- **Actor user provenance** muốn sử dụng phải đến từ nguồn đã được xác minh ở producer, không từ header tự khai.
- **Out-of-order messages** có thể yêu cầu aggregate version và kiểm tra transition theo thứ tự; idempotency chỉ chống duplicate, không tự giải quyết ordering.
- **Service privilege** chỉ cho phép đọc topic và chạy handler, không tự cho phép sửa bất kỳ ledger row.
- **PDP outage** phải được xử lý fail closed và retry có giới hạn nếu là lỗi tạm, tránh retry lặp side effects.
- **Ack/offset commit** cần xảy ra phù hợp với transaction outcome; không ack trước khi xử lý bền vững khi yêu cầu at-least-once semantics.
- Nếu broker/read permissions bị revoke trong khi consumer vẫn xử lý batch đã nhận, hệ thống phải định nghĩa consistency/revocation SLA và xử lý dữ liệu đã vào memory.

## 15. SQL: phát hiện grants quá rộng trong một inventory

Giả sử hệ thống quản lý snapshot logical ACL:

~~~text
topic_inventory(
  topic_id, environment, tenant_id,
  classification, owner_team
)
topic_grants(
  principal_id, environment, action,
  resource_pattern, pattern_kind,
  active, expires_at
)
~~~

Bảng grants này **không phải cấu trúc nội bộ của Kafka hay AWS IAM**. Nó là inventory/normalized policy của tổ chức; muốn kết luận effective permissions phải tính cả grants từ groups, IAM/resource policies, superusers và điều kiện broker thật.

### 15.1. Tìm direct wildcard grants đang hoạt động

~~~sql
SELECT
    principal_id,
    environment,
    action,
    resource_pattern,
    pattern_kind
FROM topic_grants
WHERE active = TRUE
  AND (expires_at IS NULL OR expires_at > CURRENT_TIMESTAMP)
  AND (
    resource_pattern = '*'
    OR pattern_kind = 'prefix'
    OR action IN ('ALL', 'MANAGE_ACL', 'DELETE', 'ALTER_CONFIG')
  )
ORDER BY environment, principal_id, action;
~~~

Đây là **report finding**, không tự chứng minh mọi prefix là không hợp lệ. Một topic provisioner có thể cần prefix create trong scope được duyệt; principal finance publisher thì không nên có ALL trên mọi topic.

### 15.2. Tìm grants tĩnh của north cho topic south

Nếu inventory có ACL **literal**:

~~~sql
SELECT
    g.principal_id,
    g.action,
    i.topic_id,
    i.tenant_id
FROM topic_grants AS g
JOIN topic_inventory AS i
  ON g.environment = i.environment
 AND g.pattern_kind = 'literal'
 AND g.resource_pattern = i.topic_id
WHERE g.active = TRUE
  AND g.principal_id LIKE 'svc-%-north'
  AND i.tenant_id <> 'north';
~~~

**Chỉ là heuristic naming**: tên principal chứa north không phải bằng chứng tenant thật. Một detector production phải join **workload registry xác minh principal–tenant mapping**, policy cross-tenant sharing và effective grants, không lấy suffix string làm ranh giới quyền.

### 15.3. SQL không thay broker enforcement

Ngay cả khi inventory sạch, một Kafka superuser hoặc IAM role có wildcard ngoài inventory vẫn có thể được PERMIT. Cần:

- Thu thập effective permissions từ **nguồn broker/IAM thực**.
- So policy inventory với config đang chạy, nhận diện drift.
- Dùng **negative tests bằng principal không được cấp quyền** để xác minh.
- Theo dõi cache/propagation lag sau revoke.
- Đối chiếu ACL trên **topic, consumer group, transactional ID và cluster/resource policies** khi thao tác cần.

### 15.4. Tách management query khỏi payload quyền riêng tư

Người làm security review có thể cần xem **metadata ACL** để phát hiện overgrant nhưng không cần đọc **payload payment**. Dùng service principal và RBAC riêng cho audit/management; không yêu cầu READ ALL business topics chỉ để xuất một bảng permission.

## 16. Thay đổi ACL: nhất quán, cache và thời điểm thu hồi

Một quyền được cấp/thu hồi có thể không hiệu lực đồng thời tại mọi broker node, gateway, producer connection hoặc token cache.

Ví dụ:

~~~text
t0  svc-analytics-north có READ topic north.orders.
t1  Admin thu hồi grant.
t2  Broker/gateway cache cũ vẫn cho một số fetch.
t3  Consumer nhận thêm dữ liệu trước khi hết phiên/reconnect.
~~~

Phải định nghĩa **revoke SLA** theo broker và thực tế triển khai. Không mặc định “gỡ ACL xong tức thì thu hồi mọi dữ liệu đã nằm trong buffer”.

Các lựa chọn:

- Kiểm tra phiên bản policy/ACL epoch nếu broker/gateway hỗ trợ.
- Giảm TTL của authorization cache theo mức rủi ro.
- Chủ động ngắt kết nối/sessions khi revoke nếu cần và công nghệ hỗ trợ.
- Event invalidation, retries, reconciliation và kiểm tra propagation.
- Rotation/revoke workload credentials khi service rời scope hoặc bị compromise.
- Giảm retention hoặc tách topic nhạy cảm nếu không chấp nhận việc consumer đọc lịch sử quá rộng.

### 16.1. TOCTOU khi thay tenant/topic mapping

Ví dụ service được phép Write vào topic north; resource mapping chuyển sang south sau khi application pre-check nhưng trước khi broker publish. Application check không đủ nếu broker ACL chỉ cấp wildcard.

Cần bảo đảm **topic registry revisions**, broker enforcement và policy về cấp quyền trong quá trình di chuyển tenant/topic. Với cross-cluster mirroring hoặc dual-write, phải xét cả destination topic/cluster, không tự dùng PERMIT ở nguồn.

### 16.2. Quản trị ACL không thể tự được phép từ đường dữ liệu

Một principal chỉ có Publish không được tự gọi **grant ACL cho chính mình** hoặc đổi namespace/retention để mở Read. Control-plane operations phải có quy trình approval/audit riêng, có thể áp dụng Separation of Duties đối với **policy author, reviewer và publisher**.

## 17. Audit quyết định, broker enforcement và kết quả nghiệp vụ

Một broker connection có thể xác thực thành công nhưng bị DENY khi publish. Một producer được phép Write vẫn có thể gặp network timeout. Một consumer được phép Read vẫn có thể bị business policy từ chối tạo side effect.

Audit phải phân biệt:

| Lớp | Câu hỏi |
| --- | --- |
| **Authentication** | Ai/workload nào kết nối bằng credential được xác minh? |
| **Authorization decision** | Principal có được operation trên topic/group/cluster không? |
| **Broker enforcement outcome** | Broker đã chặn hay cho operation chạy? |
| **Delivery outcome** | Message có durable acknowledgement, được fetch/ack không? |
| **Business authorization** | Event có được phép dẫn tới action nghiệp vụ không? |
| **Business execution outcome** | Database transaction đã commit, rollback hay conflict? |
| **Revocation state** | ACL/policy revision nào có hiệu lực lúc quyết định? |

### 17.1. Audit mẫu: producer cross-tenant bị chặn

~~~json
{
  "eventId": "audit-topic-771",
  "requestId": "req-417",
  "timestamp": "2026-11-28T10:20:00Z",
  "principalId": "svc-orders-north",
  "operation": "topic.publish",
  "resourceType": "topic",
  "topic": "tenant.south.orders.events",
  "principalTenantId": "north",
  "resourceTenantId": "south",
  "cluster": "prod-messaging",
  "policyVersion": "topic-policy-v7",
  "decision": "DENY",
  "reasonCode": "TENANT_SCOPE_MISMATCH",
  "enforcementOutcome": "blocked",
  "deliveryOutcome": "not_attempted"
}
~~~

Ví dụ audit chứa topic/tenant metadata, nên quyền xem audit phải được giới hạn. Người dùng bình thường không mặc nhiên được biết một topic payments ở tenant khác có tồn tại.

### 17.2. Audit trạng thái outbox khác trạng thái publish

~~~json
{
  "eventId": "order-event-991",
  "actorUserReference": "usr-an",
  "producerPrincipalId": "svc-orders-north",
  "businessAction": "order.create",
  "businessResourceId": "order-81",
  "topic": "tenant.north.orders.events",
  "tenantId": "north",
  "businessAuthorization": "PERMIT",
  "businessTransaction": "committed",
  "outboxState": "persisted",
  "brokerPublishState": "pending"
}
~~~

**Outbox persisted không có nghĩa broker đã accepted/persisted message.** Relay phải ghi kết quả sau khi có acknowledgment thích hợp; retry cần deduplication/idempotency theo model đang dùng.

### 17.3. Đừng log secret

Không ghi **SASL passwords, OAuth access tokens, private keys, decrypted KMS data keys, raw payment PII** vào log chỉ để debug permission. Các headers/message bodies có thể chứa thông tin nhạy cảm hoặc input có ý đồ log injection. Ưu tiên structured audit với principal, action, topic/tenant reference, policy version, decision, safe reason code và outcome.

### 17.4. Monitoring và drift

| Metric | Ý nghĩa |
| --- | --- |
| broker_topic_publish_denied_total | Producer bị chặn ghi |
| broker_topic_read_denied_total | Consumer bị chặn đọc |
| broker_topic_manage_denied_total | Attempt control-plane ngoài quyền |
| broker_topic_cross_tenant_denied_total | Access ngoài tenant |
| broker_topic_wildcard_grants_total | Wildcard/prefix grants cần review |
| broker_topic_acl_drift_total | Inventory policy khác broker config |
| broker_topic_unowned_total | Topic thiếu owner/classification |
| broker_topic_authz_indeterminate_total | Identity/PDP/PIP không đủ để quyết định |
| broker_acl_propagation_lag_seconds | Độ trễ thu hồi ACL |
| broker_group_access_denied_total | Group join/offset access bị chặn |
| broker_dlq_replay_denied_total | Replay ngoài phạm vi |
| broker_unexpected_subscription_total | Subscription không dự kiến |
| consumer_event_provenance_invalid_total | Event nguồn không đáng tin |
| consumer_business_authz_denied_total | Message Read được nhưng business action DENY |
| consumer_duplicate_event_total | Event duplicate |
| broker_enforcement_mismatch_total | Decision DENY nhưng operation vẫn thành công |

Không đưa từng principalId, eventId hoặc topicId vào metric labels có cardinality quá cao. Chi tiết nên nằm ở audit có quyền truy cập chặt.

## 18. Những đường thường bỏ sót topic authorization

### 18.1. Connectors, CDC và sink

Một Kafka Connect/CDC/bridge có thể đọc database rồi publish topic, hoặc consume topic để đẩy tới object storage, warehouse, HTTP endpoint.

~~~text
Source:
  connector có Read/Write đúng topic/source không?
Destination:
  connector có quyền gửi sang cluster, tenant,
  bucket hoặc endpoint đích đó không?
~~~

Nếu source topic Read ACL chặt nhưng connector có quyền export sang bucket public, dữ liệu vẫn có thể bị rò. Cần **destination IAM, approved routing, connector config permissions, secret handling và audit**, không chỉ source ACL.

### 18.2. Mirror và multi-region

Khi mirror từ cluster A sang B, quyền Read của destination có thể khác. Cần xem:

- Identity/permissions của replication worker ở cả nguồn và đích.
- Mapping topic, tenant, environment và classification.
- ACL/policy propagation hoặc translation, không tự tin chúng tự giống nhau.
- Retention, encryption, KMS, data residency và quyền xem lịch sử.
- Negative tests ở destination sau mirroring.

Một broker nguồn có ACL đúng không bù được destination ACL wildcard.

### 18.3. Schema registry, metadata và decryption

**Topic Read, schema.read và kms.decrypt** là các quyền khác nhau. Một consumer có quyền broker Read nhưng thiếu key có thể không xem plaintext, nhưng vẫn nhìn thấy metadata/message sizes/timestamps. Ngược lại, có KMS decrypt không tự tạo quyền Subscribe.

Schema registry access có thể tiết lộ field names hoặc event types nhạy cảm. Quyền sửa schema cũng có thể gây compatibility break hoặc ảnh hưởng cách consumer xử lý payload.

### 18.4. Request–reply subjects

Trong request–reply, caller có thể cung cấp **reply-to destination**. Nếu worker gửi thông tin nhạy cảm đến bất kỳ reply topic mà caller chọn, attacker có thể tạo subscription rồi nhận dữ liệu ngoài scope.

Cần xác minh **reply destination, actor, tenant, correlation ID, allowed subjects/queues và payload classification**. Không tin reply-to header từ nguồn không được xác thực.

### 18.5. Bulk publish và tooling

Một admin script dùng superuser để replay nhiều messages có thể vượt ACL của principal thường. Một batch publisher chỉ kiểm topic đầu tiên rồi gửi các message còn lại tới topic khác có thể tạo cross-tenant publish.

Mỗi destination/action cần có authorization hoặc một scoped manifest được phê duyệt toàn bộ. Có quota, idempotency, approval, thời hạn và audit cho migration/replay production.

### 18.6. Đừng tin role hay tenant từ event header

~~~json
{
  "headers": {
    "tenantId": "north",
    "actorRole": "finance_admin",
    "authorized": "true"
  },
  "body": {
    "paymentId": "pay-81",
    "action": "payment.release"
  }
}
~~~

Một compromised producer có thể điền các trường này. Consumer không được dùng **authorized=true** hoặc **actorRole=finance_admin** như kết quả PDP.

Nếu event mang **authorization evidence**, bằng chứng phải có issuer/integrity, scope action-resource-tenant, thời hạn, khả năng revoke và ý nghĩa rõ. Với workflow nhạy cảm, consumer có thể phải **reauthorize** bằng dữ liệu hiện hành.

## 19. Xử lý DENY, lỗi broker và retry an toàn

| Trạng thái | Ý nghĩa | Xử lý |
| --- | --- | --- |
| Không có credential hợp lệ | Authentication failure | Không kết nối/execute |
| Producer thiếu Topic Write | Authorization DENY | Không publish |
| Consumer thiếu Topic Read hoặc Group right | Authorization DENY | Không trả payload |
| Topic không tồn tại | Missing | Không auto-create nếu thiếu Create |
| PIP/identity mapping lỗi | INDETERMINATE | Fail closed |
| Authorization plugin outage | Dependency unavailable | Không tự mở quyền; alert |
| Credential hết hạn/revoke | Invalid identity/session | Không dùng cached privilege quá SLA |
| Topic/tenant mapping mismatch | Scope violation | DENY |
| Event không đúng schema/provenance | Untrusted input | Không thực hiện side effect |
| Duplicate event | Đã xử lý | Không lặp business mutation |
| Publish timeout | Delivery unknown | Retry cẩn trọng, giữ event ID |
| Outbox commit nhưng relay pending | Delivery pending | Không báo broker publish đã thành công |

**Fail closed không có nghĩa bỏ message khỏi hàng đợi ngay lập tức**. Consumer có thể retry có giới hạn, giữ offset/unacked hoặc đưa vào DLQ bảo vệ đúng policy. Mục tiêu là không thực thi action bị từ chối và không tạo side effects trùng lặp.

### 19.1. Không làm lộ topology qua lỗi

Một lỗi public như sau là không phù hợp nếu caller không được biết topic:

~~~text
DENY: payments.restricted exists in tenant south,
owner finance-team, missing role decrypt-supervisor.
~~~

Broker có thể có mã lỗi riêng theo protocol. Ở gateway/API cho caller bên ngoài, cần dùng **sanitized error contract** và requestId; để reason chi tiết trong audit bảo vệ.

### 19.2. Publish timeout không chứng minh message chưa được ghi

Một producer có thể gửi thành công nhưng không nhận ack do network timeout. Retry có thể tạo duplicate. Sử dụng **producer configuration, eventId, outbox và idempotent consumer** đúng mô hình; không nhầm broker transaction là bảo đảm exactly-once business side effects qua nhiều database.

Khi ACL bị revoke, không retry bằng credential khác có quyền rộng để “cho chạy qua” mà không có policy migration/delegation hợp lệ.

## 20. Ma trận kiểm thử topic authorization

Dữ liệu giả lập:

- Cluster **prod-messaging** và **staging-messaging**.
- Tenant **north** và **south**, mỗi tenant có topic orders, payments và DLQ riêng.
- **svc-orders-north** chỉ được Publish orders north.
- **svc-billing-north** được Read orders north qua group tương ứng và Publish payments north.
- **svc-analytics-south** chỉ Read analytics của south.
- **svc-topic-provisioner** chỉ được Create/Configure theo manifest được duyệt.
- **svc-dlq-reprocessor-north** được phép Read DLQ north và replay sang destination đã phê duyệt.
- Có shared topic thử nghiệm, connector, broker ACL inventory, access token/cert và audit.

### 20.1. Principal và quyền data plane

| Trường hợp | Kết quả mong đợi |
| --- | --- |
| svc-orders-north Publish đúng topic orders north | Có thể PERMIT |
| svc-orders-north Read chính topic orders khi không có grant | DENY |
| svc-orders-north Publish payments north khi không được cấp | DENY |
| svc-orders-north Publish orders south | DENY |
| svc-orders-north gắn x-tenant-id=north khi ghi topic south | Không tạo quyền |
| Client giả producerPrincipalId trong payload | Không thay broker identity |
| Client authentication thành công nhưng không có topic grant | DENY |
| Client trong mạng nội bộ nhưng sai principal | Không PERMIT chỉ vì private network |
| Credential của staging được dùng ở production | DENY theo environment |
| Workload inactive nhưng token chưa hết hạn | Xử lý theo revocation SLA, không mở grant ngoài ý định |
| Producer ghi topic tồn tại với ACL deny | Broker chặn dù app pre-check đã PASS |
| Consumer có Topic Read nhưng không có group permissions cần thiết | Không hoàn tất operation dùng group trái quyền |
| Consumer có Group permission nhưng không có Topic Read | Không trả payload |
| Consumer đổi group ID sang group của service khác | Chặn bằng group ACL |
| Consumer cố reset/commit offset của group khác | DENY nếu operation cần quyền mà caller thiếu |
| Consumer Read và tạo group mới để đọc earliest | Phát hiện khả năng replay dữ liệu retention, theo disclosure policy |
| Consumer analytics được Read raw payments không cần thiết | Security review báo overgrant |
| Consumer được Describe nhưng không Read | Không trả payload |
| Consumer thiếu list/describe cố enumerate topic nhạy cảm | Không tiết lộ metadata ngoài quyền |

### 20.2. Tenant, wildcard và policy lifecycle

| Trường hợp | Kết quả mong đợi |
| --- | --- |
| Principal ở north có literal Read grant topic south | Detect cross-tenant và DENY theo policy |
| Prefix tenant.north vô tình match tenant.northwest | Negative test phát hiện sai segment boundary |
| Wildcard resource tenant.* được cấp Write ALL | Review finding và chặn nếu ngoài policy |
| Cấp grant cho topic mới tạo trong prefix | Rà soát inheritance, classification và scope |
| User tạo topic với tên trùng namespace tenant khác | DENY bằng provisioning/naming policy |
| Producer thiếu Create nhưng broker auto-create bật | Không được tự tạo topic ngoài quyền |
| Workload có Create nhưng không có Read | Không tự đọc raw payload |
| Workload có Configure nhưng không có Delete | DENY Delete theo broker permissions |
| Admin chỉ quản lý north ACL cố cấp Read south | DENY |
| Policy thiếu explicit ACL nhưng authorizer cấu hình allow | Negative test phát hiện default fail-open |
| Principal thuộc group/role có quyền Read gián tiếp | Effective grants tính đầy đủ |
| Principal broker superuser bypass ACL | Giới hạn, giám sát và kiểm thử exception |
| Broker actual ACL khác manifest | Detect drift |
| Topic không còn owner/classification trong registry | Cảnh báo và review |
| Permission revocation trong khi consumer còn kết nối | Đo độ trễ hiệu lực và chặn access sau SLA |
| Tên topic có ký tự/separator/case khác chuẩn | Không suy sai mapping/tenant |
| Consumer north Read shared orders có records south | Nhận diện broker topic ACL không đủ isolation |
| Client filter bỏ records south sau khi broker deliver | Không coi filter là ranh giới bảo mật |
| Trusted router chia shared messages sang topic per tenant | Chặn raw cross-tenant delivery |

### 20.3. Consumer business authorization và DLQ

| Trường hợp | Kết quả mong đợi |
| --- | --- |
| Event ghi tenantId giả trong body | Consumer xác minh provenance và resource tenant |
| Event có authorized=true trong headers | Không coi đó là PDP PERMIT |
| Event có requestedByUserId=finance_admin giả | Không tạo permission nghiệp vụ |
| Producer broker-allowed phát event payment.release trái nghiệp vụ | Application guard/consumer workflow DENY |
| Consumer nhận event từ producer không được tin | Từ chối xử lý, audit |
| Consumer nhận schema version chưa được hỗ trợ | Không xử lý payload không hiểu |
| Event duplicate tới consumer hai lần | Không lặp side effect |
| Event đảo thứ tự phiên bản aggregate | Không ghi đè trạng thái mới bằng trạng thái cũ |
| Consumer Read DLQ north cố Read DLQ south | DENY |
| Support debug Read DLQ chứa PII nhưng thiếu data grant | DENY hoặc chỉ xem sanitized diagnostic |
| Replay worker được Read DLQ nhưng không được Write destination | Không replay |
| Replay worker được Write nhưng không có approval cần thiết | DENY theo workflow |
| Replay payment event cũ sau khi trạng thái đã đổi | Không lặp tiền; validate workflow/idempotency |
| Retry pipeline đưa message vào topic không đúng tenant | Chặn bởi destination policy |
| Consumer có Read encrypted topic nhưng thiếu kms.decrypt | Không giải mã payload |
| Principal có schema.read nhưng thiếu broker Read | Không tự consume event |
| Principal có broker Read nhưng không có schema.read cần thiết | Không tự nâng quyền schema |
| DLQ có lỗi stack chứa secret trong diagnostic | Data sanitization test phát hiện |
| Có Read topic nhưng không có quyền replay lịch sử theo policy | Thiết kế topic/router riêng; không tuyên bố broker Read tự hạn chế thời gian |

### 20.4. Nhiều broker, connectors và operation phụ

| Trường hợp | Kết quả mong đợi |
| --- | --- |
| RabbitMQ regex write match queue/exchange ngoài scope | Negative test phát hiện |
| NATS subject wildcard subscribe nhiều tenant | Negative test phát hiện |
| NATS request/reply destination do attacker chỉ định | Chặn reply target trái quyền |
| SNS cross-account subscription không được phê duyệt | DENY qua IAM/resource policy |
| SQS queue policy cho mọi SNS source gửi | Detect source restriction quá rộng |
| Connector Read topic north rồi sink vào bucket public | Chặn bởi sink IAM/config approval |
| Mirroring từ cluster bảo vệ sang cluster ACL wildcard | Phát hiện và chặn destination misconfiguration |
| Replication worker credential Write trên cluster khác | Chỉ cho resource đích đã duyệt |
| Mirror vi phạm policy data residency | Chặn theo governance và tenant constraints |
| API batch publish kiểm tra topic đầu nhưng topic sau khác | Negative test phát hiện thiếu per-resource check |
| Legacy admin script dùng superuser để bypass ACL | Review, approval và audit bắt buộc |
| Control-plane API ẩn nút Delete nhưng broker principal có Delete | Negative test phát hiện thiếu enforcement |
| Principal có quyền Write topic nhưng cố Alter retention | DENY |
| Principal có Write topic nhưng tự cấp ACL Read cho chính mình | DENY |
| Topic dùng tên UUID ngẫu nhiên nhưng broker chưa bật ACL | Không coi ID khó đoán là permission |

### 20.5. Failure, cache và audit

| Trường hợp | Kết quả mong đợi |
| --- | --- |
| Broker/PDP không lấy được principal mapping | INDETERMINATE, không PERMIT |
| Authorization plugin timeout | Fail closed, không Write/Read được bảo vệ |
| Broker publish timeout sau khi đã persist message | Không báo chắc chắn failed; retry idempotent |
| Outbox commit thành công nhưng relay chưa publish | Trạng thái pending, retry có audit |
| Broker PERMIT nhưng API business DENY | Không tạo event nghiệp vụ |
| App pre-check PERMIT nhưng broker DENY | Broker chặn thật |
| Worker có global broker credential xử lý event của user | Không bypass business authorization |
| ACL vừa revoke nhưng cache vẫn ALLOW quá SLA | Test phát hiện stale permission |
| Audit ghi DENY nhưng broker Write accepted | Enforcement mismatch, điều tra |
| Audit có raw SASL password hoặc raw PII | Test phát hiện rò secrets |
| Unauthorized consumer nhận payload rồi tự filter | Test phát hiện broker boundary sai |
| Event được broker nhận nhưng không có producer provenance | Consumer không tự tin business action |
| Topic mới mở qua prefix ACL sau policy change | Reconcile và negative tests |

**Bộ kiểm thử phải dùng workload credentials thật**, chạy ở broker data plane lẫn control plane và kiểm tra cả **message delivery, denial, metadata, trạng thái consumer group, business side effects và audit**. Unit test của một hàm kiểm tra tên topic chưa đủ.

### 20.6. Kiểm tra bằng cách thay một biến

Giữ ba biến cố định và thay một:

~~~text
principal = svc-billing-north
action = topic.consume
resource = tenant.north.orders.events
context = prod-messaging

1. Đổi principal sang svc-analytics-south -> DENY.
2. Đổi action sang topic.delete -> DENY.
3. Đổi resource sang tenant.south.orders.events -> DENY.
4. Đổi cluster thành staging hoặc namespace khác -> DENY.
5. Giữ topic nhưng đổi group ID sang group của admin -> DENY.
~~~

Với business event:

~~~text
producer broker identity vẫn hợp lệ,
nhưng actorUserId, target paymentId hoặc tenant không hợp lệ
  -> business consumer/PEP vẫn phải DENY side effect.
~~~

## 21. Bài tập tình huống: đọc topic của tenant khác qua một consumer mới

**Bối cảnh:** Một SaaS xử lý đơn hàng và thanh toán cho tenant **atlas** và **nova**.

- **svc-order-atlas** Publish vào **prod.orders.atlas.events**.
- **svc-billing-atlas** Consume orders atlas và Publish payments atlas.
- **svc-analytics-atlas** đáng lẽ chỉ Consume dữ liệu đã rút gọn từ **prod.analytics.atlas.events**.
- **svc-order-nova** và **svc-billing-nova** có topic tương ứng của nova.
- Một admin cấp nhầm prefix Read permission **prod.orders.** cho svc-analytics-atlas để sửa lỗi consumer.
- Analytics có thể tạo consumer group mới và chọn **earliest offset**; broker giữ orders events 14 ngày.
- Một số events chứa địa chỉ khách hàng và metadata đơn hàng nhạy cảm.
- Hệ thống dùng thêm shared topic **prod.orders.all.events**, có field **tenantId** ở message header.
- Client analytics chỉ filter **tenantId == atlas** sau khi nhận event.
- Một DLQ chứa bản sao message lỗi của cả hai tenant; quyền DLQ đang mở cho mọi developer.
- Một connector mirror orders events sang cluster thử nghiệm, nơi ACL chưa được rà soát.
- Một producer có quyền Write vào **prod.payments.atlas.events** nhưng API business chưa kiểm tra actor có **payment.approve** hay không.
- Worker xử lý payment events tin vào **actorRole=admin** do producer đưa trong payload.
- Topic manager đang dùng credential có quyền **ALL trên prod.* topics**.
- Doanh nghiệp muốn cải thiện debug mà không dừng toàn bộ processing.

**Câu hỏi:**

1. Prefix Read **prod.orders.** cấp quyền gì ngoài dự kiến cho svc-analytics-atlas?
2. Nếu analytics biết tên topic nova, việc tên topic có UUID khó đoán có giải quyết không?
3. Vì sao tạo consumer group mới và chọn earliest offset tăng rủi ro?
4. Client filter theo tenantId trong header có bảo vệ được event của nova không?
5. Một trusted fan-out/router nên kiểm tra những gì trước khi publish sang analytics-atlas?
6. Vì sao analytics Read trên raw orders có thể thừa dù vẫn có nhu cầu báo cáo?
7. DLQ chứa message của hai tenant cần tổ chức lại quyền như thế nào?
8. Mirror sang cluster thử nghiệm đòi kiểm tra quyền nào ở nguồn và đích?
9. Topic manager có cần ALL để tạo topic mới không? Cần phân tách các action nào?
10. Broker PERMIT Write payments có chứng minh user đủ quyền payment.approve không?
11. Consumer có nên tin actorRole=admin hoặc tenantId từ payload không?
12. Khi thu hồi prefix Read, có thể bảo đảm consumer đã mất mọi dữ liệu nhận được trước đó không?
13. Tại sao việc gỡ ACL có thể chưa chặn mọi connection ngay lập tức?
14. Audit và metrics nào cần để đánh giá sự cố cross-tenant read?
15. Những negative tests nào chứng minh bản sửa không chỉ xử lý UI mà chặn ở broker?
16. Có cần phân biệt quyền xem metadata topic với quyền đọc payload?
17. Nếu analytics chỉ cần số lượng order, có nên đưa nguyên PII của khách hàng vào event analytics không?
18. Nếu replay một payment event đã được xử lý, cần ràng buộc gì để không tác động tài chính lần nữa?

**Gợi ý lời giải:**

1. Prefix có thể bao phủ **prod.orders.nova.events** và topic tương lai cùng prefix; cấp quyền Read vượt tenant atlas.
2. **Không.** Topic name là locator; biết topic hợp lệ vẫn cần broker ACL, và sự khó đoán không sửa ACL wildcard.
3. Read có thể cho truy cập sự kiện 14 ngày còn trong retention; group mới không buộc bắt đầu từ thời điểm cấp quyền.
4. **Không.** Consumer đã nhận raw messages trước khi filter, nên data leak xảy ra ngay ở broker boundary.
5. Xác minh **nguồn producer, topic/tenant mapping, event schema và data classification**, rồi xuất **payload đã tối thiểu hóa** vào topic analytics-atlas có ACL riêng.
6. Analytics chỉ cần event summary, không cần địa chỉ/PII hoặc nhiều trường vận hành. Nên có topic projection/sanitization.
7. Tách DLQ theo tenant/classification hoặc dùng trusted support service với quyền inspect hẹp; replay phải qua approval, destination check và audit.
8. Read/connector permissions ở nguồn, Write/ACL/retention/key ở đích, tenant/region policy, data residency và negative tests ở cluster thử nghiệm.
9. Không mặc định cần ALL; **Create/Configure/Read/Write/Delete/Manage ACL** là những năng lực khác nhau cần tách scope/approval.
10. **Không.** Broker bảo vệ service principal và topic; API/consumer vẫn phải kiểm tra user/action/resource/context, SoD và workflow.
11. **Không.** Header/payload có thể bị forge; cần producer provenance, actor identity và business authorization evidence có integrity.
12. **Không.** Thu hồi ACL không thu hồi bản copy đã đọc/export trước đó; cần data handling, retention và incident response riêng.
13. Authorization cache, sessions/connection reuse hoặc eventual propagation có thể tạo độ trễ; phải đo SLA và khi cần revoke credentials/close connections.
14. Principal, operation, topic, tenant, policy version, Read/Subscribe events, group access, broker enforcement, DLQ và mirror activity; không log raw PII.
15. Dùng credential svc-analytics-atlas thử Read nova và shared raw topic, tạo group mới, dùng wildcard group, cố Subscribe/Replay DLQ, thử CLI/API trực tiếp và xác minh DENY thật.
16. **Có thể cần.** Describe/List vẫn lộ topic names, classification/volume; người audit metadata không tự có quyền consume payload.
17. **Không nếu không cần.** Data minimization qua projection loại PII trước khi analytics consumer được nhận.
18. Kiểm tra event ID, idempotency, payment state hiện hành, actor/workflow authorization, transaction và replay approval.

## 22. Checklist thiết kế topic authorization

- [ ] Liệt kê broker topics, queues, subscriptions, groups, DLQ, schemas và key access thuộc hệ thống.
- [ ] Phân biệt identity producer, consumer, gateway, broker admin và business actor.
- [ ] Broker xác thực workload và thực thi topic ACL/IAM, không chỉ tin mạng nội bộ.
- [ ] Data-plane Read/Write/Subscribe và control-plane Create/Alter/Delete/Manage ACL được tách quyền.
- [ ] Không mặc định consumer cần Write hoặc producer cần Read.
- [ ] Tài nguyên group, transactional ID, namespace, stream, schema registry và KMS được kiểm tra khi operation liên quan.
- [ ] Tên topic/tenant/env được ánh xạ từ nguồn có thẩm quyền; không tin tenantId từ message header.
- [ ] Cấu hình deny by default/authorizer/superusers của broker được kiểm chứng bằng negative tests.
- [ ] Principal/service identity có grants hẹp theo topic, tenant, environment và thời hạn.
- [ ] Wildcard/prefix/regex patterns được review về ranh giới segment và quyền topic tương lai.
- [ ] Topic create/auto-create và naming được kiểm soát để ngăn namespace squatting.
- [ ] Shared topic giữa tenants không dùng client-side filter làm security boundary.
- [ ] Phân loại event data; tách topic/stream, trusted router và projection khi cần bảo vệ tenant.
- [ ] Data minimization trước khi analytics/support nhận message, nhất là PII và dữ liệu tài chính.
- [ ] API authorize business action của user trước khi tạo business event.
- [ ] Consumer không coi event header/payload authorized=true, role hoặc tenant tự khai là chứng cứ cấp quyền.
- [ ] Event provenance/integrity, schema, business state và idempotency được kiểm tra trước side effect.
- [ ] Outbox/publish/consume/business commit được theo dõi bằng outcomes riêng.
- [ ] DLQ, retry và replay có ACL, destination scope, audit và workflow phê duyệt riêng.
- [ ] Replay/offset reset và consumer group được bảo vệ trước việc đọc lịch sử hoặc phá tiến độ xử lý.
- [ ] Connector, CDC, cross-account subscriptions, mirror và sinks được kiểm tra cả nguồn và đích.
- [ ] Mã hóa transport, at-rest và message-level cùng KMS quyền tối thiểu được áp dụng theo nhu cầu.
- [ ] Retention và revocation SLA phù hợp classification, không hứa thu hồi những bản copy đã nhận.
- [ ] ACL inventory được đối soát với broker/IAM effective permissions, gồm grants qua nhóm và superuser.
- [ ] Policy administration có review/approval, không cho principal tự cấp ACL ngoài phạm vi.
- [ ] DENY/INDETERMINATE/PDP outage không dẫn đến publish/read/management fail-open.
- [ ] Audit ghi principal, action, resource, tenant, policy version, decision, enforcement và execution outcome.
- [ ] Tests dùng workload credential thật, thử Read/Write trái topic, group, DLQ, namespace, cross-tenant và cache stale.
- [ ] Rate limit/monitoring bổ sung nhưng không thay authorization.

## Ghi nhớ

**Topic authorization là phân quyền theo principal–action–resource–context tại broker hoặc ranh giới trusted gateway**, không phải chỉ kiểm tra một tên topic đẹp hoặc khó đoán. Producer cần đúng quyền **publish**, consumer cần đúng quyền **read/subscribe và các resource phụ thuộc**, còn **create/delete/alter/ACL management** phải được giới hạn riêng. **Wildcard, shared topics, group offsets, DLQ, replay, connector và mirroring** có thể mở rộng khả năng đọc hoặc ghi vượt tenant khi policy không được thiết kế đầy đủ. Quan trọng hơn, **broker PERMIT không thay business authorization của user và resource**: consumer phải kiểm tra nguồn event, tenant, schema, quyền nghiệp vụ và transaction trước side effect. Dùng **deny by default/fail closed, workload identities riêng, policy-as-code có rà soát, data minimization, audit và kiểm thử negative trên broker thật** để bảo vệ mọi đường message và event.








