# Định tuyến theo tenant và giới hạn của việc tạo quá nhiều queue trong RabbitMQ

## 1. Bài toán multi-tenant: đúng người nhận nhưng không làm broker quá tải

Một nền tảng SaaS có hàng nghìn **tenant** (khách hàng/tổ chức) cùng sử dụng dịch vụ. Tenant `acme` gửi yêu cầu tạo đơn hàng, tenant `nova` phát sự kiện thanh toán, tenant `orbit` cần nhận thông báo. Publisher và consumer có thể cùng chạy trong một cụm RabbitMQ, nhưng phải giải quyết hai yêu cầu:

1. **Định tuyến đúng:** message thuộc tenant nào phải được đưa đến đúng luồng xử lý, tránh lộ hoặc xử lý nhầm dữ liệu của tenant khác.
2. **Mở rộng có kiểm soát:** số lượng exchange, queue, binding, consumer và replica không được tăng vô hạn theo lượng tenant.

Giải pháp tưởng như đơn giản là tạo **mỗi tenant một queue**. Với vài tenant, cách này trực quan. Khi có hàng chục nghìn tenant, nó có thể tạo quá nhiều tài nguyên topology và gây khó khăn cho việc khai báo, giám sát, phục hồi node và vận hành cluster.

Trong chương **Topology và định tuyến**, bài này hướng dẫn lựa chọn kiến trúc thay vì áp dụng một công thức duy nhất. Ví dụ tập trung vào RabbitMQ AMQP 0-9-1 cùng Java Client và Spring AMQP, rồi liên hệ đến publisher confirms, consumer acknowledgements, dead-letter/retry, quorum queue, bảo mật, giới hạn tải và vận hành.

### Mục tiêu học tập

- Phân biệt **tenant identity**, **routing key**, **binding**, **vhost** và **queue**.
- So sánh queue riêng cho từng tenant, queue dùng chung và **shard/bucket queues** cố định.
- Ước lượng số queue, binding, consumer, connection và quorum replica cần quản lý.
- Hiểu vì sao **routing không phải security boundary**, cách bảo vệ dữ liệu khi dùng chung queue.
- Xây dựng ví dụ publish/consume Java/Spring AMQP có tenant ID được xác thực.
- Thực hành, theo dõi và di chuyển topology an toàn khi lượng tenant tăng.

## 2. Những thành phần tham gia định tuyến theo tenant

Trong RabbitMQ, publisher không “gửi trực tiếp cho tenant” theo một API bảo mật riêng. Nó gửi message tới **exchange** với một **routing key**; exchange dùng binding để chọn queue. Tenant ID là dữ liệu nghiệp vụ mà ứng dụng phải xác thực và kiểm soát.

| Thành phần | Ví dụ | Trách nhiệm |
|---|---|---|
| Tenant identity | `acme` | Danh tính tổ chức do hệ thống xác thực/quản lý cấp, không tin dữ liệu client tự khai nếu chưa kiểm tra. |
| Vhost | `/saas` hoặc vhost riêng | Không gian tên topology và quyền truy cập của RabbitMQ. |
| Exchange | `saas.orders.events` | Điểm publisher gửi message; loại direct/topic/fanout quyết định quy tắc routing. |
| Routing key | `tenants.acme.orders.created` | Khóa do publisher đưa vào **mỗi lần publish**. |
| Binding | `tenants.acme.orders.*` | Quy tắc định tuyến từ exchange tới một queue trên topic exchange. |
| Queue | `saas.acme.orders.q` | Tài nguyên lưu và giao message cho consumer. |
| Message header/body | `tenantId=acme`, `eventId=...` | Dữ liệu để consumer kiểm chứng tính đúng và thực thi chính sách nghiệp vụ. |
| Consumer | Order processor | Nhận message từ queue, thực hiện nghiệp vụ, ack/nack. |

**Một tenant có thể có nhiều queue, và một queue có thể chứa message của nhiều tenant** nếu kiến trúc cho phép. Tên queue không tự xác lập quyền sở hữu tenant. Cùng tên queue ở hai vhost khác nhau là hai tài nguyên khác nhau, nhưng các vhost trên cùng cluster vẫn chia sẻ nhiều tài nguyên hạ tầng.

### 2.1. Quy ước routing key dễ bảo trì

Ví dụ dùng **topic exchange**:

```text
tenants.<tenantKey>.<domain>.<event>

tenants.acme.orders.created
tenants.acme.orders.cancelled
tenants.nova.orders.created
tenants.nova.billing.paid
```

Binding `tenants.acme.orders.*` khớp hai khóa `tenants.acme.orders.created` và `tenants.acme.orders.cancelled`, **không** khớp `tenants.nova.orders.created`.

Trong topic exchange, dấu `*` khớp **đúng một từ**, còn `#` khớp **không hoặc nhiều từ**, với dấu chấm là ký tự phân cách từ. Nếu tenant ID có dấu chấm, dấu cách, dấu `*` hoặc `#`, đừng nối trực tiếp dữ liệu đó thành routing key. Hãy chuyển tenant ID được xác thực sang **tenant key chuẩn hóa** có một segment ổn định; lưu mapping này ở hệ thống quản lý tenant.

```mermaid
flowchart LR
    P["Ứng dụng publisher<br/>Tenant đã xác thực"] -->|"tenants.acme.orders.created"| X{"Topic exchange<br/>saas.orders.events"}
    X -->|"tenants.acme.orders.*"| A[("saas.acme.orders.q")]
    X -->|"tenants.nova.orders.*"| N[("saas.nova.orders.q")]
    A --> AC["Acme consumer"]
    N --> NC["Nova consumer"]
```

Sơ đồ là **định tuyến**, chưa chứng minh ứng dụng hay người dùng bị ngăn đọc queue tenant khác. Bảo mật phải được thiết kế riêng ở lớp xác thực, phân quyền RabbitMQ, bảo vệ dữ liệu và xử lý nghiệp vụ.

### 2.2. Không nhầm tenant ID trong payload với routing key

Giả sử message có body:

```json
{
  "eventId": "evt-acme-001",
  "tenantId": "acme",
  "eventType": "OrderCreated",
  "orderId": "ORD-1001"
}
```

Nếu publisher gửi body này với routing key `tenants.nova.orders.created`, **RabbitMQ topic exchange vẫn route theo routing key của lệnh publish**, không tự đọc trường `tenantId` để sửa sai. Consumer hoặc middleware phải phát hiện sự không nhất quán; tốt hơn, publisher chỉ tạo key từ **tenant context đã xác thực** và kiểm tra tenant ID trong payload tương ứng.

## 3. Ba mô hình topology phổ biến

### 3.1. Mô hình A — Một hoặc nhiều queue riêng cho mỗi tenant

```text
Exchange: saas.orders.events (topic)
    tenants.acme.orders.*  -> saas.acme.orders.q
    tenants.nova.orders.*  -> saas.nova.orders.q
    tenants.orbit.orders.* -> saas.orbit.orders.q
```

**Ưu điểm:** backlog và consumer theo từng tenant dễ nhận diện; có thể đặt prefetch, queue length, TTL/DLX và tốc độ xử lý khác nhau; dễ cô lập retry và dọn tài nguyên của một tenant mà không tác động trực tiếp tới queue tenant khác.

**Nhược điểm:** số queue/binding tăng theo tenant; nếu mỗi queue có consumer riêng thì số consumer/channel cũng tăng. Quorum queue tạo thêm chi phí replica, disk và Raft; các thao tác declare, policy, theo dõi alarm, backup/restore và khôi phục node có thể phức tạp hơn khi topology cực lớn.

**Thích hợp:** ít tenant; tenant VIP có SLA riêng; tenant có lượng traffic đáng kể; hoặc bài toán cần tách backlog ở mức queue vì yêu cầu vận hành/tuân thủ rõ ràng.

### 3.2. Mô hình B — Queue dùng chung cho nhiều tenant

```text
Exchange: saas.orders.events (topic)
    tenants.*.orders.created -> saas.orders.shared.q
    tenants.*.orders.cancelled -> saas.orders.shared.q
```

Nhiều tenant gửi event vào một queue; consumer đọc message và dùng **tenantId đáng tin cậy** để gọi đúng cơ sở dữ liệu, schema, tenant context và chính sách nghiệp vụ.

**Ưu điểm:** ít queue và binding; dễ điều chỉnh quy mô một nhóm consumer theo tổng tải; đơn giản hóa topology cho hàng nghìn tenant ít traffic.

**Nhược điểm:** một tenant phát quá nhiều có thể gây **noisy neighbor**: chiếm phần lớn queue/consumer, tăng latency cho tenant khác. Queue-level TTL, max length, dead-letter và prefetch áp dụng cho **queue chung**, không tự tạo hạn mức công bằng cho từng tenant. Một thao tác purge/delete sai ảnh hưởng tất cả tenant có dữ liệu trong queue.

**Thích hợp:** nhiều tenant lưu lượng nhỏ hoặc trung bình, cùng chính sách giữ dữ liệu và xử lý; có thể chấp nhận chia sẻ backlog nhưng có **rate limiting, xác thực context và giám sát công bằng** ở ứng dụng.

### 3.3. Mô hình C — Chia tenant vào số shard queue cố định

Thay vì mỗi tenant một queue, ứng dụng ánh xạ tenant vào một trong **N shard**. Ví dụ N = 4:

```text
tenant acme  -> shard 0 -> saas.orders.shard.0.q
tenant nova  -> shard 3 -> saas.orders.shard.3.q
tenant orbit -> shard 1 -> saas.orders.shard.1.q
... 
```

```mermaid
flowchart LR
    P["Publisher<br/>tenant context"] --> H["Ánh xạ shard<br/>stable hash / registry"]
    H -->|"shard.0.orders"| X{"Direct exchange<br/>saas.orders.sharded"}
    H -->|"shard.1.orders"| X
    H -->|"shard.2.orders"| X
    H -->|"shard.3.orders"| X
    X --> S0[("shard.0.q")]
    X --> S1[("shard.1.q")]
    X --> S2[("shard.2.q")]
    X --> S3[("shard.3.q")]
```

Ở cách này, topology chỉ cần khoảng **N queue + N binding** cho một nhóm sự kiện nếu publisher chọn shard và xuất routing key `shard.<n>.orders`. Cần mang tenant ID được xác thực trong payload/header và consumer **luôn kiểm tra** tenant context trước khi xử lý. Shard queue vẫn có thể bị noisy neighbor nội bộ; nhưng nó hạn chế phạm vi ảnh hưởng so với **một queue cho mọi tenant**.

**Chú ý quan trọng:** không đổi tùy tiện N hoặc hàm hash khi đã có message tồn đọng. Cùng một tenant có thể bị đưa sang shard khác trong lúc migration, khiến **thứ tự xử lý theo tenant** thay đổi và buộc ứng dụng xử lý trùng. Dùng thuật toán mapping được phiên bản hóa, registry hoặc quy trình rebalancing có kế hoạch.

### 3.4. So sánh ba lựa chọn

| Tiêu chí | Queue/tenant | Một shared queue | N shard queues |
|---|---|---|---|
| Số queue khi có T tenant | T × số loại queue mỗi tenant | Gần như hằng số theo workload | N × số loại queue |
| Quan sát backlog từng tenant | Trực tiếp tại queue | Cần metric ở ứng dụng | Cần metric theo tenant trong mỗi shard |
| Cô lập consumer congestion | Tốt hơn ở mức queue | Thấp | Trung bình, mỗi shard cô lập với shard khác |
| Giới hạn queue length/TTL từng tenant | Có thể cấu hình riêng | Không có giới hạn tự nhiên từng tenant | Thường áp dụng theo shard |
| Chi phí tài nguyên broker | Lớn nếu tenant rất nhiều | Nhỏ nhất theo số queue | Có giới hạn theo N |
| Đọc lại history sau ack | Không | Không | Không |
| Rủi ro tenant sai khi lập trình | Vẫn cần kiểm soát | Cao nếu thiếu tenant validation | Vẫn cần tenant validation |
| Migration khi lượng tenant tăng | Di chuyển queue/consumer | Tách workload, thay routing | Rebalance mapping và xử lý in-flight |

Nếu cần **replay lịch sử** theo tenant sau khi consumer hoàn tất, hãy xem xét **stream** với retention/offset và thiết kế partition phù hợp; queue dùng chung hoặc queue theo tenant vẫn không biến thành event log có thể replay sau ack.

## 4. Vì sao tạo quá nhiều queue có thể trở thành vấn đề?

Queue không chỉ là một chuỗi tên trong RabbitMQ. Một queue có metadata, trạng thái ready/unacked, lịch sử lưu trữ, tiến trình quản lý và quan hệ binding; tùy loại queue, còn có leader, replica và replication log.

### 4.1. Ước lượng số lượng tài nguyên

Giả sử một nền tảng có **2.000 tenant**, mỗi tenant được tạo:

- 1 queue nhận event nghiệp vụ;
- 1 queue retry;
- 1 dead-letter queue.

Khi đó:

```text
Số queue ≈ 2.000 tenant × 3 queue/tenant = 6.000 queue
```

Nếu **mỗi queue chính** là quorum queue có 3 replica, riêng 2.000 queue chính đã tương ứng khoảng **6.000 vị trí replica** trên các node. Nếu tất cả 6.000 queue đều quorum 3 replica, mức ước lượng lý thuyết là **18.000 vị trí replica**, chưa tính exchange, binding, consumer, channel, index, metadata, tải Raft và dữ liệu message.

Con số replica không phải lượng tiến trình hay mức RAM chính xác; chi phí phụ thuộc RabbitMQ version, cấu hình, kiểu queue và workload. Nhưng nó cho thấy **queue count có thể trở thành yếu tố chi phối thiết kế** ngay cả khi mỗi tenant phát rất ít message.

### 4.2. Những nơi phát sinh chi phí

| Tài nguyên | Vì sao số lượng lớn gây tác động? | Hậu quả có thể quan sát |
|---|---|---|
| Queue metadata và runtime | Mỗi queue cần được quản lý trong broker | Tăng memory/CPU và độ phức tạp topology |
| Binding | Nhiều quy tắc cần lưu, quản lý và đối chiếu | Khó kiểm tra routing, thao tác declare/bind chậm hoặc tốn tài nguyên |
| Quorum queue members | Replication log, consensus, disk/network | Khôi phục node và cluster membership tốn thời gian hơn |
| Consumer, channel, connection | Listener/connection dùng broker resources và thread phía ứng dụng | Channel/consumer tăng mạnh, nhiều kết nối bị churn |
| Metrics và Management UI | Nhiều series/đối tượng cần thu thập, hiển thị | Dashboard chậm, cardinality cao, alert khó vận hành |
| Policy/permissions | Cấu hình và vòng đời nhiều tenant | Rủi ro nhầm tenant, xóa sai queue, cấp quyền quá rộng |
| Backlog và retry/DLQ | Tồn đọng phân tán trên rất nhiều queue | Khó đánh giá tổng nợ xử lý và lập kế hoạch capacity |

**Không có một ngưỡng “tối đa X queue” dùng chung cho mọi RabbitMQ cluster.** Số queue chịu được phụ thuộc loại queue, replica, message rate/size, số consumer, metrics, disk, CPU, node count và cấu hình. Cần đo bằng benchmark và vận hành thử với quy mô/traffic gần thực tế, không suy luận từ bài lab vài queue.

### 4.3. Lỗi thường gặp: mỗi tenant × mọi loại event × mọi phiên bản

Nếu tạo queue riêng cho từng **tenant**, **domain**, **event type** và **retry tier**, số queue có thể tăng theo tích các chiều. Ví dụ:

```text
T=5.000 tenants, D=4 domains, R=3 loại queue/đường xử lý
Q ≈ T × D × R = 60.000 queues
```

Thêm một queue lỗi/retry cho mỗi queue chính có thể làm số lượng tăng tiếp. Hãy kiểm tra liệu một tenant có thật sự cần **queue riêng cho từng event type** hay một queue theo domain kèm routing/filter hợp lệ đã đủ.

## 5. Định tuyến đúng không đồng nghĩa cô lập bảo mật

### 5.1. Routing key không phải quyền truy cập

Một consumer có quyền `read` trên queue chứa nhiều tenant có thể nhận message của **mọi tenant nằm trong queue ấy**. RabbitMQ không tự lọc message theo tenant ID của người đang dùng ứng dụng SaaS. Tương tự, nếu một publisher có quyền gửi vào một exchange chung và không bị giới hạn routing key, nó có thể thử gửi message mang key của tenant khác.

Không được dựa vào lập luận “queue này tên `acme` nên dữ liệu chỉ acme đọc được”. Phải trả lời:

- **Ai đã xác thực tenant?** API gateway/service lấy tenant identity từ token/session/claims đã kiểm chứng hay từ một chuỗi người dùng tùy ý?
- **Ai có quyền publish vào exchange?** Mỗi tenant có credential riêng hay chỉ có backend service tin cậy?
- **Ai có quyền read queue?** Ứng dụng xử lý chung có thể đọc dữ liệu của tất cả tenant hay mỗi tenant có consumer riêng?
- **Ai thực thi phân vùng dữ liệu downstream?** Sau khi lấy message, consumer có ngăn đọc/ghi nhầm database, bucket, schema hoặc endpoint của tenant khác không?

### 5.2. Ba mức ranh giới cô lập

| Thiết kế | Ranh giới thực tế | Điều vẫn cần bảo vệ |
|---|---|---|
| **Vhost riêng cho tenant** | Tách namespace exchange/queue/binding và quyền RabbitMQ theo vhost | Các vhost trên cùng node/cluster vẫn chia sẻ CPU/RAM/đĩa; cần phân quyền user và quản trị tốt |
| **Chung vhost, queue riêng** | Có thể cấp quyền tài nguyên theo tên/regex và tách backlog | Vhost vẫn chung; sai credential/regex hoặc publisher có quyền quá rộng vẫn nguy hiểm |
| **Chung vhost, shared/shard queue** | Cô lập chủ yếu ở ứng dụng và chính sách xử lý dữ liệu | Consumer chung đọc nhiều tenant; phải kiểm tra tenant context, rate limit, idempotency và bảo vệ dữ liệu |

Vhost **không phải một máy chủ vật lý riêng**. Nếu yêu cầu **cô lập tài nguyên nghiêm ngặt, phạm vi ảnh hưởng riêng hoặc tuân thủ đặc biệt**, có thể cần cụm/broker độc lập cho nhóm tenant thay vì chỉ tạo nhiều vhost.

### 5.3. Quyền RabbitMQ và topic permissions

RabbitMQ có các quyền `configure`, `write`, `read` theo vhost/tài nguyên. Với topic exchange, hệ thống còn có khả năng giới hạn **topic routing keys** thông qua topic permissions nếu được cấu hình đúng theo phiên bản và cơ chế xác thực. Nhưng không nên tự coi một binding key hoặc routing key là access-control list.

Một thiết kế có thể phân vai:

1. **Provisioning principal:** tạo exchange, queue, binding theo danh sách tenant được phép.
2. **Publisher principal:** gửi vào exchange cần thiết, có các giới hạn quyền/routing phù hợp.
3. **Consumer principal:** chỉ đọc queue được phân công, hoặc consumer xử lý chung có quyền đọc shard queues và bị ràng buộc bởi logic tenant trong ứng dụng.
4. **Operator principal:** quan sát và thay đổi policies theo quy trình kiểm soát, không dùng tài khoản ứng dụng để quản trị toàn cluster.

Nếu mỗi tenant trực tiếp kết nối RabbitMQ bằng credential của riêng họ, cần đặc biệt quan tâm việc phân tách quyền từng tenant. Nếu chỉ backend tin cậy kết nối, vẫn cần validate tenant identity từ yêu cầu đầu vào và bảo đảm **không ai gửi message với tenant key do client tự chọn**.

### 5.4. Luồng xác thực tenant an toàn

```mermaid
flowchart LR
    U["HTTP request<br/>tenant claim"] --> A["Authn/Authz<br/>verify token + membership"]
    A --> M["Resolve canonical tenantKey<br/>from trusted registry"]
    M --> P["Publisher computes shard/key"]
    P --> X{"RabbitMQ exchange"}
    X --> Q[("Tenant/shared/shard queue")]
    Q --> C["Consumer validates tenant context<br/>and enforces tenant isolation in DB"]
    C --> DB[("Tenant-scoped storage")]
```

Tenant context phải được rút ra từ **identity đã kiểm chứng**, không chỉ dựa trên `tenantId` trong JSON hay header của một nguồn không đáng tin. Header do service tin cậy đặt giúp hệ thống vận hành, nhưng bản thân header không tạo ra cơ chế chứng thực mật mã.

## 6. Thiết kế shard queues không tăng tuyến tính theo tenant

### 6.1. Ánh xạ tenant tới shard

Giả sử chọn `SHARD_COUNT=4`, sử dụng ánh xạ xác định:

```text
shardId = floorMod(stableHash(canonicalTenantKey), 4)
routingKey = "orders.shard." + shardId
```

Để minh họa trong Java có thể dùng `String.hashCode()`, kết hợp `Math.floorMod` nhằm tránh số âm. **Trong production phải cố định thuật toán và version mapping**, vì việc đổi số shard, đổi ngôn ngữ hoặc hàm hash có thể khiến một tenant chuyển sang shard khác. Khi cần rebalancing có kiểm soát, có thể lưu `tenantKey → shardId` trong registry thay vì tính lại toàn bộ theo phép modulo.

### 6.2. Topology cho bốn shard

```text
Exchange: saas.orders.sharded    type=direct, durable=true

Binding "orders.shard.0" -> saas.orders.shard.0.q
Binding "orders.shard.1" -> saas.orders.shard.1.q
Binding "orders.shard.2" -> saas.orders.shard.2.q
Binding "orders.shard.3" -> saas.orders.shard.3.q
```

Publisher phải gửi **routing key của shard**, còn `tenantId` được đưa vào payload/header sau khi xác thực. Mỗi shard queue chứa message của nhiều tenant. Consumer xử lý theo tenant ID, kiểm tra quyền và lưu dữ liệu vào không gian của đúng tenant.

Mô hình này khác cách `topic exchange` với **binding cho từng tenant** trỏ tới bucket queue. Cách đó có thể giữ queue count cố định nhưng **binding count vẫn tăng theo tenant**. Khi muốn hạn chế cả queue count **lẫn binding count**, publisher có thể chọn shard rồi gửi vào direct exchange với số binding cố định như ví dụ.

### 6.3. Không ngầm hứa hẹn phân phối công bằng

Hashing có thể phân bổ số tenant tương đối đều, nhưng **không bảo đảm traffic đều**. Một tenant có lưu lượng gấp 100 lần những tenant khác có thể làm shard chứa nó quá tải. Các biện pháp bổ sung:

- Ghi nhận số message/giây và backlog/latency **theo tenant**, không chỉ theo shard.
- Rate limit producer theo tenant hoặc gói dịch vụ.
- Giới hạn số công việc đang xử lý của từng tenant tại consumer/worker pool.
- Cô lập tenant có traffic rất cao bằng queue riêng hoặc một nhóm shard riêng nếu có căn cứ đo lường.
- Thực hiện rebalancing có kế hoạch khi số tenant hoặc phân bố tải thay đổi.

**Queue prefetch giới hạn delivery chưa ack theo consumer**, không tự cấp quota công bằng theo tenant. Tương tự, `x-max-length` và `overflow` áp dụng cho queue/shard, không tự nhận biết tenant nào đã vượt quota.

## 7. Ví dụ Java Client: publisher chọn shard từ tenant đã xác thực

Ví dụ dùng RabbitMQ Java Client (AMQP 0-9-1), Java 17+, môi trường `RABBITMQ_URI` trỏ đúng broker/vhost. Mã minh họa cách tạo topology bốn shard và publish một message; đây **không phải** mã xác thực tenant từ JWT. Biến `canonicalTenantKey` phải được **thành phần authentication/tenant registry** cấp trước khi gọi phương thức publish.

### 7.1. Khai báo topology cố định

```java
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.util.Map;

public class ShardTopology {
    static final String EXCHANGE = "saas.orders.sharded";
    static final int SHARD_COUNT = 4;

    public static void main(String[] args) throws Exception {
        String uri = System.getenv("RABBITMQ_URI");
        if (uri == null || uri.isBlank()) {
            throw new IllegalStateException("Thiếu RABBITMQ_URI");
        }
        ConnectionFactory factory = new ConnectionFactory();
        factory.setUri(uri);

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {
            channel.exchangeDeclare(
                EXCHANGE, BuiltinExchangeType.DIRECT, true
            );
            for (int shard = 0; shard < SHARD_COUNT; shard++) {
                String queue = "saas.orders.shard." + shard + ".q";
                String key = "orders.shard." + shard;
                channel.queueDeclare(
                    queue, true, false, false,
                    Map.of("x-queue-type", "classic")
                );
                channel.queueBind(queue, EXCHANGE, key);
            }
            System.out.println("Tạo 4 queues và 4 bindings");
        }
    }
}
```

Ví dụ khai báo **classic queue durable** để có thể chạy trên lab đơn giản. Nếu yêu cầu HA thì cần cân nhắc quorum queue, đủ node/replica và chi phí quorum tương ứng; không thể đổi loại của queue đã tồn tại chỉ bằng sửa `x-queue-type`.

### 7.2. Publish với shard key và tenant metadata

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import java.nio.charset.StandardCharsets;
import java.util.Map;

public final class TenantShardPublisher {
    private static final String EXCHANGE = "saas.orders.sharded";
    private static final int SHARDS = 4;

    // Chỉ nhận tenantKey đã được cấp từ trusted auth/tenant registry.
    private static int shardFor(String canonicalTenantKey) {
        if (canonicalTenantKey == null ||
            !canonicalTenantKey.matches("[a-z0-9-]{1,32}")) {
            throw new IllegalArgumentException("Tenant key không hợp lệ");
        }
        // Demo: giữ nguyên hash function và SHARDS giữa các lần chạy.
        return Math.floorMod(canonicalTenantKey.hashCode(), SHARDS);
    }

    public static void publish(
        Channel channel,
        String trustedTenantKey,
        String eventId
    ) throws Exception {
        int shard = shardFor(trustedTenantKey);
        String routingKey = "orders.shard." + shard;

        String json = """
            {"eventId":"%s","tenantId":"%s","eventType":"OrderCreated"}
            """.formatted(eventId, trustedTenantKey);

        AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
            .messageId(eventId)
            .contentType("application/json")
            .deliveryMode(2)
            .headers(Map.of("tenant-id", trustedTenantKey))
            .build();

        channel.confirmSelect(); // Demo một channel publisher
        channel.basicPublish(
            EXCHANGE, routingKey, true,
            props, json.getBytes(StandardCharsets.UTF_8)
        );
        channel.waitForConfirmsOrDie(5_000);
        // Production: xử lý basic.return để phát hiện unroutable.
    }
}
```

Lưu ý quan trọng:

1. Ví dụ không được gọi bằng `tenantId` lấy thẳng từ JSON của client; phải dùng tenant context đã xác thực.
2. `String.hashCode()` là phép ánh xạ minh họa; hàm hash và số shard phải được **phiên bản hóa** khi triển khai nhiều service/ngôn ngữ.
3. `mandatory=true` chỉ có ích để phát hiện unroutable nếu ứng dụng đăng ký **ReturnListener** và xử lý `basic.return`. Publisher confirm `ack` có thể xuất hiện dù message không route được.
4. `waitForConfirmsOrDie` đợi publisher confirms, **không** đợi consumer xử lý xong. Nếu mất confirm, retry có thể tạo bản trùng; dùng `eventId` và idempotency.
5. Đừng gọi `confirmSelect` cho mỗi message trong hệ thống throughput cao; bật một lần trên channel publisher đã quản lý phù hợp và pipeline confirms theo số thứ tự/correlation.

### 7.3. Consumer xử lý đúng tenant

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.LongString;
import java.nio.charset.StandardCharsets;
import java.util.Map;

channel.basicQos(20);
channel.basicConsume(
    "saas.orders.shard.0.q",
    false, // manual consumer acknowledgement
    (consumerTag, delivery) -> {
        long tag = delivery.getEnvelope().getDeliveryTag();
        try {
            Map<String, Object> headers =
                delivery.getProperties().getHeaders();
            Object tenantValue =
                headers == null ? null : headers.get("tenant-id");
            // AMQP field-table string có thể được client trả về LongString.
            String tenantKey;
            if (tenantValue instanceof LongString value) {
                tenantKey = value.toString();
            } else if (tenantValue instanceof String value) {
                tenantKey = value;
            } else {
                throw new IllegalArgumentException(
                    "Thiếu hoặc sai định dạng tenant-id header"
                );
            }
            if (!tenantKey.matches("[a-z0-9-]{1,32}")) {
                throw new IllegalArgumentException("Tenant key không hợp lệ");
            }
            String body = new String(
                delivery.getBody(), StandardCharsets.UTF_8
            );
            // Production: parse schema, đối chiếu tenantId trong body,
            // tenant registry, domain authorization và dedup eventId.
            // Thực hiện transaction ở storage đúng tenant, commit trước ack.
            processForTenant(tenantKey, body);
            channel.basicAck(tag, false);
        } catch (Exception error) {
            // Cần retry/DLX/DLQ rõ ràng cho lỗi tạm thời/vĩnh viễn.
            channel.basicNack(tag, false, false);
        }
    },
    consumerTag -> { }
);
```

`processForTenant(...)` là **hàm nghiệp vụ giả định** để chỉ rõ vị trí kiểm tra và xử lý; phải triển khai bằng hệ thống tenant registry/database và authorization của ứng dụng. Code không tự xác thực header từ producer độc hại: chỉ nên cho **publisher principal tin cậy** gửi vào exchange, đồng thời xác minh schema/tenant context tại consumer. Nếu không cấu hình DLX/binding, `basicNack(requeue=false)` có thể khiến message bị loại.

Consumer đã giao message cho một shard không bảo đảm công bằng theo tenant trong shard. Có thể tách executor hoặc đưa các công việc vào hàng đợi nội bộ có giới hạn theo tenant, nhưng đừng ack trước khi transaction thật hoàn tất.

## 8. Ví dụ Spring AMQP: topology chia shard và xử lý có tenant context

Spring AMQP quản lý các `DirectExchange`, `Queue` và `Binding` bằng bean `Declarables`, cùng `RabbitTemplate` và các listener container. Khi dùng Spring Boot, connection/vhost, publisher confirms và quyền có thể được quản lý bằng cấu hình triển khai.

### 8.1. Tạo bốn shard queues qua Declarables

```java
import java.util.ArrayList;
import java.util.List;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarable;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class TenantShardedTopologyConfig {
    public static final String EXCHANGE = "saas.orders.sharded";
    public static final int SHARDS = 4;

    @Bean
    public Declarables shardedTopology() {
        DirectExchange exchange = new DirectExchange(
            EXCHANGE, true, false
        );
        List<Declarable> objects = new ArrayList<>();
        objects.add(exchange);

        for (int shard = 0; shard < SHARDS; shard++) {
            Queue queue = QueueBuilder
                .durable("saas.orders.shard." + shard + ".q")
                .withArgument("x-queue-type", "classic")
                .build();
            objects.add(queue);
            objects.add(
                BindingBuilder.bind(queue)
                    .to(exchange)
                    .with("orders.shard." + shard)
            );
        }
        return new Declarables(objects);
    }
}
```

Ví dụ giả định `RabbitAdmin` phù hợp được cấu hình để auto-declare các đối tượng này. Trong môi trường production có thể tách quyền provisioning topology khỏi quyền publish/consume và quản lý topology qua quy trình triển khai. Một queue đã tồn tại với type hoặc arguments không tương đương có thể gây `PRECONDITION_FAILED`; việc thêm hoặc thay đổi shard cần kế hoạch thay vì xóa queue đang có message.

### 8.2. Publisher chỉ sử dụng tenant key đã xác thực

```java
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class TenantOrderPublisher {
    private final RabbitTemplate rabbitTemplate;

    public TenantOrderPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    // trustedTenantKey được resolve từ auth context đã kiểm chứng.
    public void publishOrderCreated(
        String trustedTenantKey, String eventId, String json
    ) {
        if (trustedTenantKey == null ||
            !trustedTenantKey.matches("[a-z0-9-]{1,32}")) {
            throw new IllegalArgumentException("Invalid tenant key");
        }
        int shard = Math.floorMod(
            trustedTenantKey.hashCode(),
            TenantShardedTopologyConfig.SHARDS
        );
        String routingKey = "orders.shard." + shard;

        rabbitTemplate.convertAndSend(
            TenantShardedTopologyConfig.EXCHANGE,
            routingKey,
            json,
            message -> {
                var props = message.getMessageProperties();
                props.setMessageId(eventId);
                props.setContentType("application/json");
                props.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
                props.setHeader("tenant-id", trustedTenantKey);
                return message;
            }
        );
    }
}
```

Ở đây, `json` phải được serialize/validate từ dữ liệu mà service kiểm soát và trường `tenantId` bên trong phải khớp **trustedTenantKey**. Nếu producer nhận nguyên JSON từ client mà không kiểm tra, việc tính shard từ trusted tenant vẫn chưa ngăn giả mạo tenant trong **body nghiệp vụ**.

Khi cần gửi tin cậy, cấu hình Spring Boot có thể bao gồm:

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
```

Bên cạnh đó cần thiết lập `mandatory` và xử lý confirms, returns, correlation/timeout ở `RabbitTemplate`; các cờ không tự bảo đảm rằng message đã vào queue hay consumer đã xử lý. Để nối transaction database và phát sự kiện tin cậy, có thể dùng **transactional outbox**.

### 8.3. Listener đọc shard queue

```java
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class ShardOrderListener {
    @RabbitListener(queues = {
        "saas.orders.shard.0.q",
        "saas.orders.shard.1.q",
        "saas.orders.shard.2.q",
        "saas.orders.shard.3.q"
    })
    public void handle(Message message) {
        Object header = message.getMessageProperties()
            .getHeaders().get("tenant-id");
        String tenantKey = header == null ? "" : header.toString();
        if (!tenantKey.matches("[a-z0-9-]{1,32}")) {
            throw new IllegalArgumentException("Invalid tenant context");
        }

        String json = new String(
            message.getBody(), StandardCharsets.UTF_8
        );
        // Production: đối chiếu body tenantId, kiểm tra tenant registry,
        // eventId/schema, quyền nghiệp vụ và transaction idempotent.
        processBusinessEvent(tenantKey, json);
    }

    private void processBusinessEvent(String tenantKey, String json) {
        // Điểm mở rộng: transaction/commit ở kho dữ liệu đúng tenant.
        // Ví dụ cố ý không thực hiện side effect thật.
        System.out.println("Received tenant=" + tenantKey);
    }
}
```

Đoạn listener chỉ minh họa vòng đời message. Trong Spring AMQP, `AcknowledgeMode.AUTO` thường để container ack sau khi method trả về thành công, **khác AMQP `autoAck=true`**. Nếu side effect nghiệp vụ cần commit database, phải commit rồi mới để listener hoàn tất/ack. Nếu listener throw exception, cấu hình reject/requeue, retry và DLQ phải được kiểm soát để tránh vòng lặp nóng.

**Không xem header `tenant-id` là bằng chứng xác thực độc lập:** RabbitMQ field-table header là metadata do publisher gửi; consumer cần chỉ nhận message từ nguồn tin cậy và kiểm tra body/tenant registry trước khi truy cập dữ liệu riêng của tenant.

### 8.4. So sánh với Spring topic routing cho từng tenant

Nếu chỉ có một số tenant cần queue riêng, Spring AMQP có thể khai báo:

```java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;

TopicExchange exchange = new TopicExchange(
    "saas.orders.events", true, false
);
Queue acme = QueueBuilder.durable("saas.acme.orders.q").build();
Queue nova = QueueBuilder.durable("saas.nova.orders.q").build();

Declarables topology = new Declarables(
    exchange, acme, nova,
    BindingBuilder.bind(acme).to(exchange)
        .with("tenants.acme.orders.*"),
    BindingBuilder.bind(nova).to(exchange)
        .with("tenants.nova.orders.*")
);
```

Đây là **đoạn cấu hình minh họa**, chưa phải `@Bean` hoàn chỉnh. Với tenant onboarding động, không tạo/bind tài nguyên theo mỗi yêu cầu HTTP: hãy dùng provisioning workflow có kiểm soát, xử lý trường hợp tạo trùng và thu hồi tài nguyên khi tenant rời hệ thống.

## 9. Chính sách vận hành để kiểm soát queue explosion

### 9.1. Tài nguyên không nên được tạo trong hot path

Một publisher thông thường **không nên `queueDeclare` và `queueBind` mỗi lần gửi message** theo tên tenant do request truyền vào. Làm vậy mở đường cho topology explosion, cấu hình race, quyền quá rộng và thậm chí tấn công làm cạn tài nguyên nếu kẻ gửi kiểm soát tenant ID.

Lựa chọn phù hợp:

1. **Provisioning có kiểm soát:** chỉ tạo queue/vhost sau khi tenant đã được cấp và có quota.
2. **Shared/sharded topology cố định:** deploy queue/binding một lần, sau đó publisher chỉ publish vào key shard đã định.
3. **Cấp riêng có điều kiện:** tenant nhiều traffic/SLA cao được chuyển sang queue riêng qua quy trình migration.
4. **Dọn tài nguyên:** khi tenant offboard, đối soát backlog, DLQ, message retention và yêu cầu pháp lý trước khi xóa.

Tránh xóa queue “không thấy traffic” chỉ dựa trên một lần quan sát. Queue có thể là nơi giữ tác vụ hiếm nhưng quan trọng, hoặc đang chờ consumer được lên lịch theo đợt.

### 9.2. Vhost limits, policies và quotas

RabbitMQ hỗ trợ cơ chế **vhost limits** cho một số loại tài nguyên (ví dụ số queue hoặc connection theo chức năng/phiên bản hỗ trợ), cùng policies/operator policies để giới hạn queue length, TTL, DLX và các thuộc tính được quản lý. Cần xác minh cú pháp, tính năng và phạm vi theo phiên bản RabbitMQ triển khai.

Điều quan trọng là **quota queue-level không tự là quota tenant-level**:

| Cơ chế | Kiểm soát được | Không tự kiểm soát được |
|---|---|---|
| Vhost queue/connection limit | Số tài nguyên thuộc vhost | Một tenant chiếm bao nhiêu traffic trong shared queue |
| `x-max-length`, `x-max-length-bytes` | Backlog của một queue | Lượng message riêng từng tenant trong queue đó |
| Publisher rate limit ở API/app | Số yêu cầu publish theo tenant | Độ trễ consumer nếu không giới hạn downstream |
| Consumer prefetch/concurrency | Số delivery chưa ack và mức xử lý song song | Công bằng tự động giữa mọi tenant |
| DLX/DLQ | Đường xử lý message thất bại/hết hạn theo cấu hình | Giới hạn vô điều kiện số retry hoặc xác thực tenant |
| Vhost riêng | Namespace và quyền RabbitMQ | Cô lập CPU/RAM/đĩa vật lý trên cùng broker |

Khi có strict SLO cho tenant VIP, có thể kết hợp queue riêng, worker pool riêng và quota publish/consume riêng; nếu yêu cầu phạm vi ảnh hưởng độc lập thực sự, xem xét cụm hoặc broker riêng.

### 9.3. Quorum queue: tính số bản sao trước khi nhân số queue

Với quorum queue, không nên chọn topology “mỗi tenant một quorum queue” chỉ vì mỗi tenant cần độ tin cậy. Có thể chọn **một số shard quorum queues** đáp ứng replication và majority, nhưng vẫn cần đánh giá **noisy neighbor, ordering, tenant privacy và DLQ**.

Số queue và số replica tăng sẽ tác động đến leader distribution, replication traffic, disk, khôi phục node và cả các thao tác quản trị. Nếu mỗi tenant cần một hàng đợi riêng có replication, phải chứng minh nhu cầu này và benchmark đúng quy mô dự kiến.

Đối với stream, tạo một stream riêng cho mọi tenant cũng có thể gây chi phí tương tự; một stream hoặc một số partition/super stream được chia sẻ có thể phù hợp hơn nếu workload cần replay. Chia partition/offset không tự cung cấp quyền riêng từng tenant hay thứ tự toàn cục qua mọi partition.

## 10. Backpressure, retry và dead-letter trong shared/shard queues

### 10.1. Noisy neighbor làm thay đổi latency của tenant khác

Giả sử một shard chứa 100 tenant, nhưng một tenant chiếm 80% số message đến. Các tenant còn lại có thể phải đợi lâu dù từng tenant chỉ gửi ít message. Tăng prefetch và concurrency không phải lúc nào cũng giúp: nếu consumer gọi chung một database pool đã bão hòa, tăng số worker càng làm thời gian chờ và memory tăng.

Thiết kế cần cân nhắc:

- **Rate limit khi nhận yêu cầu:** giới hạn số sự kiện/giây của từng tenant dựa trên gói dịch vụ và loại event.
- **Bounded in-flight work:** giới hạn số task mỗi tenant đang xử lý hoặc chờ downstream.
- **Fair scheduling:** nếu SLA yêu cầu, phân bổ worker slots theo tenant/nhóm tenant; RabbitMQ không tự có hàng đợi công bằng từng tenant trong shared queue.
- **Tenant VIP isolation:** chuyển tenant có traffic lớn sang queue hoặc worker pool riêng khi đo lường cho thấy lợi ích.
- **Backpressure tới publisher:** giảm tốc khi queue/shard backlog vượt ngưỡng và xử lý confirms bị chậm, tránh làm đầy heap và disk.

Lưu ý: đã đọc message khỏi queue nhưng đưa vào bộ nhớ ứng dụng chờ xử lý có thể làm mất tác dụng backpressure ở broker. Không nên ack rồi chỉ giữ công việc trong RAM mà không có lưu trữ phục hồi. Ưu tiên commit/ghi nhận nhiệm vụ an toàn trước khi ack.

### 10.2. Retry/DLQ trong môi trường nhiều tenant

Một event lỗi không hợp lệ của tenant `acme` không nên khiến toàn shard bị vòng lặp `nack(requeue=true)` nóng, liên tục chiếm tài nguyên và trì hoãn event hợp lệ của tenant `nova`.

Một quy trình xử lý thường gồm:

1. Phân loại lỗi **tạm thời** (downstream timeout) và **vĩnh viễn** (schema sai, tenant không có quyền).
2. Retry có **giới hạn và backoff**, cân nhắc một hoặc vài retry queues theo shard/nhóm workload.
3. Khi vượt giới hạn, đưa message vào **DLQ** với `eventId`, tenant identity đáng tin cậy, error category và metadata phục vụ điều tra, không in dữ liệu nhạy cảm tùy tiện.
4. Công cụ replay DLQ **phải kiểm tra tenant authorization**; không cho một tenant tự ý replay message của tenant khác.

Với **shared DLQ**, dù số queue ít hơn, quyền xem message và thao tác replay có thể tác động nhiều tenant. Với **DLQ riêng từng tenant**, cô lập dễ hơn nhưng số tài nguyên lại tăng. Có thể chọn DLQ theo shard và xây dashboard/replay tool phân quyền theo tenant.

### 10.3. Delivery guarantees vẫn độc lập với topology

```mermaid
sequenceDiagram
    participant P as Publisher
    participant B as RabbitMQ
    participant W as Shard consumer
    participant DB as Tenant-scoped DB
    P->>B: basic.publish(tenant context + routing key)
    B-->>P: publisher confirm
    B->>W: deliver(message)
    W->>W: validate tenant + eventId
    W->>DB: transaction idempotent trong tenant đúng
    DB-->>W: commit thành công
    W-->>B: basic.ack
```

Publisher confirm nói broker đã nhận trách nhiệm với message theo queue semantics, **không** có nghĩa consumer đã commit. Consumer ack bị mất sau commit có thể gây redelivery; confirm bị mất dù broker đã nhận message có thể khiến publisher retry tạo bản trùng. Đó là lý do cần `eventId` ổn định, idempotency theo **cặp (tenantId, eventId)** nếu ID không bảo đảm duy nhất toàn hệ thống và transactional outbox/inbox khi cần.

## 11. Migration từ queue-per-tenant sang shard queues

Giả sử ban đầu nền tảng có 300 tenant, mỗi tenant một queue. Khi mở rộng lên 5.000 tenant, broker phải quản lý quá nhiều queue và consumer. Đổi mọi publisher sang shard routing trong một lần triển khai có thể gây message mất, trùng hoặc sai thứ tự.

### 11.1. Kế hoạch từng bước

1. **Khảo sát:** xuất danh sách queue/binding/consumer **do đội vận hành quản lý**, số backlog, thông lượng và `Ready/Unacked` theo tenant; xác định tenant có SLA/retention đặc biệt.
2. **Tạo đích mới:** khai báo `saas.orders.sharded` cùng N shard queues/bindings cố định. Kiểm chứng queue type, durable, publisher confirm, DLX và permissions.
3. **Phiên bản hóa routing:** sử dụng `routingVersion` hoặc registry mapping tenant → shard, có kiểm soát rollout/cutover. Producer và consumer hiểu cả dữ liệu cũ lẫn mới trong giai đoạn chuyển tiếp.
4. **Thiết lập consumer mới:** worker đọc shard queues, validate tenant, dedup `eventId`, kiểm tra tenant-scoped DB và xử lý retry.
5. **Chuyển publisher có kiểm soát:** theo tenant/batch thay vì toàn bộ một lúc; giám sát số message publish/confirm/return, backlog và kết quả nghiệp vụ.
6. **Giải quyết in-flight:** đợi queue cũ drain hoặc dùng bridge được kiểm chứng. Nếu dual-publish, phải chấp nhận khả năng bản trùng và có đối soát; không giả định RabbitMQ tự chuyển message sang topology mới.
7. **Đối soát và dọn dẹp:** xác nhận không còn message chưa ack, retry/DLQ còn treo hoặc event bị bỏ sót; chỉ xóa queue cũ khi đã đạt tiêu chí nghiệm thu và yêu cầu retention.

### 11.2. Các rủi ro phải chấp nhận hoặc kiểm soát

| Rủi ro migration | Ví dụ | Giảm thiểu |
|---|---|---|
| Thay đổi thứ tự theo tenant | Event cũ còn ở queue riêng, event mới đi qua shard và được xử lý trước | Drain/đóng băng ngắn có kiểm soát hoặc sequence/version + ordering logic |
| Publish trùng | Event phát vào cả đường cũ và mới | Dedup bằng tenantId + eventId, outbox, đối soát |
| Mapping không nhất quán | Publisher A dùng 4 shard, publisher B dùng 8 shard | Registry/version routing chung, rollout phối hợp |
| Thiếu binding mới | Publisher confirm nhưng message không route đúng queue | `mandatory`/returns, routing integration tests |
| Tenant context sai | Header, body và auth mapping không khớp | Validate ở ingress, publisher và consumer; kiểm tra anomaly |
| Mất dữ liệu khi xóa queue cũ | Backlog, Unacked hoặc DLQ chưa xử lý | Không xóa trước khi drain/đối soát và ký nhận chuyển đổi |

**Giữ một tenant trên cùng shard không tự bảo đảm strict per-tenant ordering** nếu nhiều consumer của shard có thể xử lý đồng thời. Nếu yêu cầu xử lý tuần tự theo tenant/orderId, cần cơ chế serialize, partitioning hợp lý hoặc concurrency control ở downstream.

## 12. Bài thực hành: hai tenant, sau đó mở rộng bằng shard

### 12.1. Chuẩn bị RabbitMQ lab

Dùng broker/vhost **lab**, RabbitMQ Management UI (thường `http://localhost:15672` khi bật management plugin) và account có quyền tạo exchange/queue/binding, publish và đọc. Không thao tác trên queue production hoặc tài nguyên chứa dữ liệu thật.

Đặt hai tenant giả lập `acme` và `nova`. Không cần tạo user RabbitMQ thực cho từng tenant ở lab này; thay vào đó bài thực hành nhằm kiểm tra routing, rồi phân tích riêng yêu cầu security boundary.

### 12.2. Phần A — Queue riêng theo tenant

1. Trong **Exchanges**, tạo `saas.orders.events` với type **topic**, durable.
2. Trong **Queues and Streams/Queues**, tạo `saas.acme.orders.q` và `saas.nova.orders.q`, durable, cùng vhost.
3. Mở chi tiết exchange và tạo hai binding:

```text
source exchange: saas.orders.events (topic)
binding to saas.acme.orders.q: tenants.acme.orders.*
binding to saas.nova.orders.q: tenants.nova.orders.*
```

4. Publish message với routing key `tenants.acme.orders.created`:

```json
{
  "eventId": "evt-acme-lab-01",
  "tenantId": "acme",
  "eventType": "OrderCreated",
  "orderId": "ORD-A-01"
}
```

5. Publish message tương tự với `tenantId=nova`, eventId khác và routing key `tenants.nova.orders.created`.
6. Khi không có consumer, **mỗi queue** tương ứng nên tăng `Ready` một message. Đổi routing key thành `tenants.acme.orders.cancelled` để xác nhận queue acme nhận do `*` khớp đúng một segment sự kiện.

### 12.3. Phần B — Thử mismatch để hiểu giới hạn của broker

Trên **môi trường lab riêng**, publish với routing key `tenants.acme.orders.created` nhưng JSON payload chứa `"tenantId":"nova"`.

**Kết quả cần giải thích:** broker topic exchange vẫn route vào **queue acme** vì nó đối chiếu routing key, không đọc và xác thực `tenantId` trong JSON. Một consumer an toàn phải **từ chối hoặc cách ly** message không khớp tenant context, ghi nhận security event và không ghi vào database của tenant sai.

Đây không phải minh họa cách vượt quyền truy cập RabbitMQ: user ở lab đã được phép publish vào exchange. Trong production, cần giới hạn publisher credentials và dựng quy tắc xác thực/ủy quyền trước khi tạo routing key.

### 12.4. Phần C — Chuyển sang bốn shard cố định

1. Tạo exchange `saas.orders.sharded` loại **direct** và 4 queue `saas.orders.shard.0.q` đến `saas.orders.shard.3.q`.
2. Tạo bốn binding chính xác `orders.shard.0` đến `orders.shard.3`.
3. Trong code Java/Spring, lấy tenant key đã xác thực, tính shard bằng cùng một thuật toán rồi publish với routing key tương ứng; đặt tenant ID trong header/body.
4. Xem queue nào tăng `Ready`, so sánh với shard đã tính. Thử thêm 20 tenant giả lập: số queue vẫn là **4**, không tăng thành 20.
5. Quan sát giới hạn: nếu các tenant có traffic không đều, một shard vẫn có thể tích tụ backlog lớn hơn những shard khác.

**Kiểm chứng không phụ thuộc thứ tự UI:** nếu có consumer chạy hoặc chương trình Get messages sử dụng Ack mode tiêu thụ message, `Ready=0` có thể đúng ngay sau publish. Đọc kỹ chế độ requeue/ack và xem deliver/ack metrics.

### 12.5. Bảng ghi nhận

| Tiêu chí | Queue riêng (2 tenant) | Bốn shard queues |
|---|---|---|
| Số queue của lab | 2 | 4 |
| Tăng lên 1.000 tenant | Khoảng 1.000 queue nếu mỗi tenant một queue | Vẫn 4 queue cho cùng workload |
| Routing message acme | Qua topic binding acme | Publisher chọn shard của acme |
| Tenant context consumer phải kiểm tra? | Có | Có, đặc biệt quan trọng |
| Backlog từng tenant trên UI | Quan sát trực tiếp | Cần metrics ứng dụng theo tenant |
| Tenant gửi nhiều ảnh hưởng tenant khác | Ít hơn ở cấp queue | Có thể ảnh hưởng tenant cùng shard |

## 13. Quan sát, cảnh báo và chẩn đoán

### 13.1. Không chỉ đo tổng số queue

Cần theo dõi:

- Số **queue theo type** (classic/quorum/stream), vhost và nhóm workload; xu hướng tăng khi tenant onboarding.
- Số **bindings, consumers, channels, connections**, tốc độ declare/delete và các lỗi `PRECONDITION_FAILED`/`ACCESS_REFUSED`.
- **Ready/Unacked**, publish/confirm/return rate, redelivery, DLQ backlog, consumer latency và age của message.
- **CPU, memory, disk, leader/replica/quorum state**, replication traffic và thời gian phục hồi node.
- **Throughput, error rate, processing latency theo tenant**; thiết kế metric tránh cardinality quá lớn bằng cách dùng báo cáo top-N, aggregation hoặc sampling có kiểm soát.

Khi dùng shared/shard queues, metric queue đơn thuần **không cho biết tenant nào đang chiếm backlog**. Cần ghi nhận `tenantId` đã chuẩn hóa và `eventId` ở telemetry ứng dụng với quyền truy cập phù hợp, không làm lộ payload nhạy cảm.

### 13.2. Chẩn đoán theo triệu chứng

| Triệu chứng | Nguồn gốc có thể | Hướng xử lý |
|---|---|---|
| Message tenant acme vào queue nova | Routing key sai, binding quá rộng, provisioning lỗi | Kiểm tra exchange type, key, binding và auth tenant |
| Queue trống nhưng publisher confirm ack | Message unroutable hoặc consumer đã ack, TTL/limit | Xem `mandatory`/returns, metrics deliver/ack, policy |
| Số queue tăng theo mỗi request | Ứng dụng declare queue trong hot path hoặc ID tenant không được kiểm tra | Đưa provisioning ra khỏi hot path, quota và kiểm tra identity |
| CPU/RAM tăng dù traffic thấp | Quá nhiều queue/consumer/metadata, nhiều quorum replica | Kiểm tra topology inventory, replica và metric node |
| Một shard có backlog lớn | Tenant quá tải, hash skew, downstream chậm | Đo theo tenant, rate limit, cân bằng lại có kế hoạch |
| Nhiều event bị retry nóng | Nack requeue vòng lặp hoặc downstream lỗi | Retry có backoff/giới hạn, DLQ và circuit breaker |
| Chuyển shard xong có event trùng | Dual publish, retry khi confirm mất, consumer redelivery | Dedup tenantId + eventId, outbox/inbox và đối soát |
| Hai tenant nhìn thấy dữ liệu nhau | Quyền RabbitMQ quá rộng hoặc consumer không kiểm tra tenant-scoped DB | Phân quyền, audit authz, cách ly dữ liệu và xử lý sự cố bảo mật |
| Quorum queue mất khả năng ghi | Không còn majority/leader hoặc tài nguyên không đủ | Kiểm tra replica, node, network và disk trước khi retry |

### 13.3. Các lỗi thiết kế dễ gặp

1. **Một queue mỗi tenant mặc định:** hợp lý ở quy mô nhỏ nhưng có thể gây queue explosion khi tenant tăng nhanh.
2. **Một shared queue cho mọi dữ liệu bất kể SLA:** thiếu cách ly tải, giữ dữ liệu và retry giữa tenant có yêu cầu khác nhau.
3. **Định tuyến bằng tenant ID từ request chưa xác thực:** cho phép nhập key tùy ý và gây sai đích/khả năng lộ dữ liệu.
4. **Dùng binding wildcard quá rộng:** ví dụ `tenants.#` đẩy mọi tenant vào queue không dành cho toàn bộ hệ thống.
5. **Tin rằng queue riêng là bảo mật tuyệt đối:** RabbitMQ permissions, vhost, quản lý secret và tenant isolation trong ứng dụng vẫn cần thiết.
6. **Tăng số shard không có migration:** cùng tenant chuyển shard gây mất thứ tự hoặc duplicate trong giai đoạn cutover.
7. **Ack trước commit:** mất message khi worker crash sau ack nhưng trước side effect; cần acknowledgement và idempotency đúng.

## 14. Checklist lựa chọn kiến trúc và tổng kết

Trước khi quyết định topology multi-tenant, hãy trả lời:

- [ ] Có bao nhiêu tenant hiện tại và dự kiến sau 12–24 tháng? Mỗi tenant có bao nhiêu queue, DLQ, binding và consumer?
- [ ] Tenant ID được xác thực ở đâu, tenant key được chuẩn hóa ra sao và ai được phép publish/consume?
- [ ] Cần cô lập **dữ liệu, backlog, tài nguyên hay SLA** ở mức nào? Shared vhost/queue có đáp ứng không?
- [ ] Đã ước lượng số queue × replica và benchmark với queue types/traffic thật chưa?
- [ ] Nếu chọn shard, có mapping/version ổn định và quy trình rebalancing không?
- [ ] Có rate limit theo tenant, prefetch/concurrency phù hợp và cảnh báo noisy neighbor không?
- [ ] Publisher có confirms/returns; consumer có ack sau commit, idempotency và retry/DLQ có giới hạn không?
- [ ] Có phương án offboarding, dọn queue và lưu giữ dữ liệu theo yêu cầu nghiệp vụ/tuân thủ không?
- [ ] Tenant có yêu cầu đặc biệt có cần queue riêng, vhost riêng hoặc cluster riêng không?

### Một vài câu hỏi tự kiểm tra

1. Có 3.000 tenant, mỗi tenant ba queue. Tổng cộng khoảng bao nhiêu queue? Nếu cả ba loại đều là quorum ba replica thì có khoảng bao nhiêu vị trí replica?
2. Trong topic exchange, binding `tenants.acme.orders.*` có nhận `tenants.nova.orders.created` không?
3. Shared queue có tự bảo đảm consumer chỉ đọc được message của tenant mà người dùng HTTP được phép truy cập không?
4. Với bốn shard queues, thêm 500 tenant có nhất thiết phải thêm 500 queue không?
5. Vì sao tăng số shard từ 4 lên 8 mà không có migration có thể làm thứ tự xử lý theo tenant thay đổi?
6. Publisher confirm `ack` có chứng minh consumer đã xử lý event và dữ liệu tenant đã được commit không?

**Đáp án:** (1) khoảng 9.000 queue và 27.000 vị trí replica lý thuyết, chưa tính overhead; (2) không; (3) không, cần authz/validation và phân quyền; (4) không, nếu dùng topology shard cố định; (5) cùng tenant có thể bị ánh xạ sang shard khác trong lúc message cũ còn tồn; (6) không, consumer processing và acknowledgement là giai đoạn khác.

**Kết luận:** Routing theo tenant là một quyết định **topology + an toàn dữ liệu + khả năng mở rộng**, không chỉ là nối tenant ID vào tên queue. Queue riêng từng tenant cho mức cô lập backlog tốt hơn nhưng có nguy cơ tăng tài nguyên tuyến tính; shared queue giảm số lượng tài nguyên nhưng chia sẻ tải và yêu cầu xác thực tenant chặt chẽ; sharded queues cân bằng hai mục tiêu nhưng cần mapping ổn định, fairness và migration có kiểm soát. Bất kể chọn cách nào, hãy bảo vệ tenant context từ đầu đến cuối, đo chi phí queue/replica, xử lý publisher confirms, consumer acknowledgements, retry/DLQ và giám sát cluster theo yêu cầu hệ thống.
