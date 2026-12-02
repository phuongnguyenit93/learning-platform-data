# Thiết kế tên queue và quyền sở hữu giữa các dịch vụ trong RabbitMQ

## 1. Mục tiêu bài học

Trong chương **Hàng đợi**, một câu hỏi kiến trúc quan trọng là: khi nhiều dịch vụ cùng sử dụng RabbitMQ, **ai có quyền đặt tên, tạo, cấu hình, đọc và xóa một queue?** Nếu ứng dụng gửi và ứng dụng nhận cùng phụ thuộc vào tên queue, việc đổi tên hoặc thêm consumer dễ kéo theo nhiều lần triển khai đồng thời. Nếu tất cả dịch vụ đều tự tạo cùng một queue nhưng với tham số khác nhau, RabbitMQ có thể đóng channel bằng lỗi `PRECONDITION_FAILED`.

Bài này tập trung vào **quy ước tên queue** và **quyền sở hữu về mặt thiết kế/vận hành**. Nó nằm trong module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`, phục vụ xây dựng hệ thống nhắn tin bất đồng bộ với exchange, queue, binding, routing và Java/Spring AMQP; các quyết định về queue còn liên quan publisher confirms, consumer acknowledgements, retry, dead-letter, quorum queue, giới hạn tải, bảo mật và vận hành cụm.

Sau bài học, bạn có thể:

1. Đề xuất tên queue ổn định, dễ tìm, phù hợp quy tắc tên tài nguyên RabbitMQ.
2. Phân biệt **dịch vụ sở hữu queue**, **dịch vụ phát sự kiện** và **bên thực thi việc khai báo**.
3. Thiết kế mỗi nhóm consumer độc lập có queue riêng; các instance cùng nhóm cùng đọc một queue để chia tải.
4. Tách tên queue khỏi hợp đồng publish bằng exchange và routing key có ý nghĩa nghiệp vụ.
5. Thiết lập phân quyền `configure`, `write`, `read` theo vhost và trách nhiệm.
6. Triển khai ví dụ với RabbitMQ Java client, Spring AMQP và quyết định cấu hình topology.
7. Lập phương án đổi tên, chia/tách queue, thay queue type mà vẫn quản lý backlog và thông điệp đang xử lý.

**Tình huống xuyên suốt:** `Order Service` công bố sự kiện `orders.created`. `Billing Service` cần tạo hóa đơn, `Shipping Service` cần lên kế hoạch giao hàng, còn `Audit Service` cần lưu lịch sử. Ba dịch vụ có tốc độ và vòng đời triển khai độc lập.

> **Phạm vi:** Mô hình được giải thích theo AMQP 0-9-1 và RabbitMQ. Các tên như `billing.order-created.q` là **quy ước gợi ý của ứng dụng**, không phải cú pháp bắt buộc của broker.

## 2. “Sở hữu queue” có ba nghĩa khác nhau

Từ **owner** dễ gây nhầm. Hãy tách ba khái niệm:

| Khái niệm | Ý nghĩa | Trong ví dụ Order → Billing |
| --- | --- | --- |
| **Chủ sở hữu logic/nghiệp vụ (logical owner)** | Nhóm dịch vụ chịu trách nhiệm hợp đồng tiêu thụ, chất lượng xử lý, backlog, retry, DLQ và vòng đời queue | **Billing Service/team** |
| **Bên khai báo/cấp phát (declarer/provisioner)** | Thành phần chạy `queue.declare`, Spring `RabbitAdmin`, Terraform/IaC, HTTP API hoặc script vận hành | Có thể là **Billing deployment** hoặc **platform team** |
| **Chủ sở hữu connection của exclusive queue** | Quy tắc giao thức: với `exclusive=true`, queue thuộc connection khai báo và bị xóa khi connection đó mất | **Không dùng** cho queue công việc Billing lâu dài |

**RabbitMQ không có trường “business owner = Billing Team” trên queue theo nghĩa mặc định của giao thức.** “Owner” trong tài liệu thiết kế là một thỏa thuận tổ chức: ai quyết định tên, tính chất queue, quyền và kế hoạch thay đổi.

Một queue **non-exclusive** có thể được nhiều connection sử dụng nếu quyền cho phép; người tạo đầu tiên **không tự độc quyền** queue đó. Vì vậy không dựa vào chuyện “Order Service gọi `queueDeclare` trước” để kết luận Order Service là owner.

### Quy tắc nền tảng

**Dịch vụ tiêu thụ một luồng công việc thường sở hữu queue và binding phục vụ nó. Dịch vụ phát sự kiện sở hữu hợp đồng sự kiện và exchange/routing key công bố.** Việc tạo tài nguyên vật lý có thể do một pipeline IaC thực hiện chung, nhưng quyết định thay đổi phải có owner rõ ràng.

Điều này giảm phụ thuộc: nếu Billing đổi số instance, retry policy hoặc tên queue nội bộ, Order Service không cần sửa code miễn là vẫn publish đúng hợp đồng trao đổi.

## 3. Thiết kế topology cho nhiều dịch vụ độc lập

### 3.1. Mỗi subscriber độc lập có queue của riêng mình

```mermaid
flowchart LR
    O["Order Service<br/>publisher"] -->|"orders.created"| E["orders.events<br/>topic exchange"]
    E -->|"orders.created"| B["billing.order-created.q"]
    E -->|"orders.created"| S["shipping.order-created.q"]
    E -->|"orders.created"| A["audit.order-created.q"]
    B --> B1["Billing replica 1"]
    B --> B2["Billing replica 2"]
    S --> S1["Shipping Service"]
    A --> A1["Audit Service"]
```

Trong ví dụ trên:

- **Order Service** phát **một lần** tới exchange `orders.events` với routing key `orders.created`.
- **Billing Service** sở hữu `billing.order-created.q` và binding của nó vào `orders.events`.
- **Shipping Service** sở hữu `shipping.order-created.q`.
- **Audit Service** sở hữu `audit.order-created.q`.
- Hai replica Billing **chia sẻ cùng queue**: mỗi lần giao một message sẽ tới một consumer trong nhóm cạnh tranh, và message có thể được giao lại sau lỗi.

Một message publish có thể được route đến **ba queue**, mỗi queue có bản riêng để xử lý theo tiến độ của dịch vụ đó. Nếu cả Billing và Audit cùng consume **một queue**, chúng đang **chia tải**, không tự động mỗi bên đều nhận mọi sự kiện.

### 3.2. Exchange và routing key là giao diện hợp đồng; queue là chi tiết của subscriber

| Thành phần | Ví dụ | Ai thường quyết định? | Có nên để publisher biết? |
| --- | --- | --- | --- |
| Exchange công bố sự kiện | `orders.events` | Đội phát sự kiện và quản trị nền tảng | **Có** |
| Routing key | `orders.created` | Đội phát sự kiện theo hợp đồng công khai | **Có** |
| Event schema/type | `order.created.v1` | Đội phát sự kiện, phối hợp consumer khi đổi không tương thích | **Có** |
| Queue nhận của Billing | `billing.order-created.q` | **Billing Service/team** | **Không cần** |
| Binding của Billing | `orders.events` + `orders.created` → queue Billing | **Billing Service/team** hoặc IaC theo owner | **Không cần** |
| Retry/DLQ của Billing | `billing.order-created.dlq` | **Billing Service/team** phối hợp platform | **Không cần** |

Một hệ thống tích hợp tốt cho phép publisher **không cần biết các subscriber hiện có**. Khi Shipping cần nhận thêm sự kiện, Shipping chỉ cần tạo queue và binding của mình; Order Service vẫn dùng exchange và routing key cũ.

### 3.3. Khi nào gửi thẳng theo tên queue?

Default exchange tên `""` có binding tự động tới mỗi queue theo **chính tên queue**:

```java
channel.basicPublish("", "billing.order-created.q", properties, body);
```

Điều này hợp lý cho demo, một lệnh gửi tới queue được chỉ định rõ hoặc cơ chế phản hồi sử dụng `replyTo`. Tuy nhiên, với **event công khai giữa nhiều dịch vụ**, publisher biết trực tiếp tên queue sẽ tạo liên kết chặt: rename queue đòi sửa publisher, subscriber mới cần biết đường nhận riêng.

Với sự kiện như `orders.created`, ưu tiên **named exchange + routing key nghiệp vụ + binding do consumer sở hữu**.

## 4. Quy tắc kỹ thuật đặt tên queue

Theo RabbitMQ:

- Tên queue là chuỗi UTF-8, giới hạn **255 byte** (không nhất thiết là 255 ký tự với ký tự đa byte).
- Tên bắt đầu bằng **`amq.`** được RabbitMQ dành cho tài nguyên nội bộ. Ứng dụng tự khai báo queue với tên thuộc dải này có thể nhận lỗi `ACCESS_REFUSED (403)`.
- Queue có thể dùng tên do ứng dụng chọn hoặc **tên do broker sinh** khi `queueDeclare("", ...)`.
- Các queue là tài nguyên nằm trong **vhost**; cùng một tên ở hai vhost trỏ tới hai queue khác nhau.

### 4.1. Quy ước đề xuất cho queue lâu dài

Một mẫu dễ quản lý:

```text
<consumer-domain>.<capability-or-event>.<purpose>[.vN].q
```

Các phần có ý nghĩa:

| Phần | Mục đích | Ví dụ |
| --- | --- | --- |
| `consumer-domain` | Nhận diện đơn vị tiêu thụ chịu trách nhiệm | `billing`, `shipping`, `audit` |
| `capability-or-event` | Sự kiện/nhóm công việc được xử lý | `order-created`, `payment-settled` |
| `purpose` | Phân biệt tuyến xử lý | `worker`, `notifications`, `reconciliation`; có thể lược khi tên đã rõ |
| `vN` | Phân biệt topology khi thực sự cần thay đổi không tương thích | `v2` |
| `.q` | Dấu hiệu dễ nhận diện khi quan sát | `.q`; tùy quy ước tổ chức |

Các ví dụ hợp lý:

```text
billing.order-created.q
shipping.order-created.q
audit.order-created.q
billing.order-created.dlq
billing.order-created.retry.q
billing.payment-settled.reconciliation.q
```

**Không nên xem tên queue là sự thay thế event schema version.** Thay đổi event từ `order.created.v1` sang `order.created.v2` có thể được consumer xử lý trong cùng queue nếu schema tương thích theo hợp đồng. Chỉ tạo queue có suffix `.v2` khi cần **vòng đời, cấu hình, khả năng xử lý hoặc migration riêng**.

### 4.2. Các tiêu chí giúp tên vận hành tốt

1. **Chỉ rõ nhóm consumer chịu trách nhiệm** trong tên hoặc thông qua registry có owner rõ.
2. **Phản ánh mục đích**, tránh `queue1`, `messageQueue`, `rabbitmqQueue` hoặc `temp` cho tài nguyên production lâu dài.
3. **Đồng nhất cách viết**: chữ thường ASCII, dấu chấm phân cấp, gạch nối trong cụm từ; tránh ký tự khó gõ, khoảng trắng và phân biệt hoa/thường.
4. **Ổn định giữa các lần deploy**; không đưa pod ID, hostname hoặc build number vào tên của queue nghiệp vụ chung.
5. **Không cho tên chứa secret/PII**, email cá nhân, session token hoặc ID người dùng nhạy cảm.
6. **Hỗ trợ quan sát và policy**: tên đủ rõ để áp regex cho TTL, DLX, queue limit hoặc phân quyền.
7. **Giữ ngắn** và bảo đảm không trùng với namespace khác trong cùng vhost.
8. **Có định nghĩa ownership ngoài tên**: tên gợi ý owner, nhưng tài liệu/IaC/repository và quyền mới xác định ai chịu trách nhiệm.

Một tên dễ phân tích còn giảm lỗi khi sử dụng log, alert, dashboard và RabbitMQ Management UI.

### 4.3. Những tên dễ gây hiểu nhầm

| Tên | Vấn đề | Thay bằng |
| --- | --- | --- |
| `orders.created.q` | Không cho biết dịch vụ nào là subscriber, dễ bị nhiều nhóm giành chung | `billing.order-created.q`, `audit.order-created.q` |
| `order-service-to-billing` | Gắn publisher cụ thể vào tên, khó thay đổi nguồn phát | `billing.order-created.q` |
| `billing-queue-2026-11-28-01` | Dễ sinh queue mới mỗi lần triển khai, backlog cũ bị bỏ quên | `billing.order-created.q` |
| `billing.order-created.pod-7c4` | Tạo queue theo instance dù mục tiêu là competing consumers | Một queue shared `billing.order-created.q` |
| `amq.billing.queue` | Tiền tố `amq.` được dành riêng | `billing.order-created.q` |
| `all-services.orders.q` | Nhiều service dùng cùng queue sẽ tranh message | Queue riêng cho mỗi subscriber logic |
| `prod.billing.order-created.q` trong vhost `/prod` | Lặp thông tin môi trường, dễ dài tên | `billing.order-created.q` trong vhost môi trường |

Đưa `prod` vào tên không sai về mặt giao thức, nhưng cần **một** chiến lược phân tách rõ ràng. Khi đã có vhost riêng cho từng môi trường, thường không cần thêm tiền tố môi trường trong mỗi tên queue.

## 5. Tách biệt bằng vhost, không trông chờ vào tiền tố tên

Một vhost RabbitMQ là **không gian logic riêng** cho exchange, queue, binding và permissions. Ví dụ:

```text
vhost: /shop-dev
  orders.events
  billing.order-created.q
  audit.order-created.q

vhost: /shop-prod
  orders.events
  billing.order-created.q
  audit.order-created.q
```

Tên `billing.order-created.q` hợp lệ ở cả hai vhost và chỉ hai tài nguyên khác nhau. Connection được thiết lập tới **một** vhost; không thể mặc nhiên route message trực tiếp từ queue ở `/shop-dev` sang queue cùng tên ở `/shop-prod`.

**Tách vhost giúp cách ly tên và quyền**, nhưng không tạo cách ly vật lý tuyệt đối về CPU, RAM và ổ đĩa nếu hai vhost cùng dùng một broker node/cụm. Với môi trường có yêu cầu độc lập về tài nguyên hoặc an toàn cao, cần thiết kế thêm cụm, quota và chính sách vận hành.

Điều cần ghi trong hợp đồng triển khai là cặp **`(vhost, queueName)`**, kèm exchange/routing key, loại queue và owner. Khi debug lỗi “queue không tồn tại” hoặc “không nhận message”, hãy kiểm tra vhost đầu tiên.

## 6. Ma trận trách nhiệm: ai được thay đổi điều gì?

Dưới đây là **mô hình ownership đề xuất**, không phải quy tắc bắt buộc của broker:

| Tác vụ | Order Service (publisher) | Billing Service (consumer) | Platform/IaC |
| --- | --- | --- | --- |
| Định nghĩa schema `order.created.v1` | **Chịu trách nhiệm chính**, phối hợp thay đổi | Đánh giá tương thích | Hỗ trợ registry |
| Định nghĩa exchange `orders.events` | Đề xuất/hợp đồng phát hành | Dùng đúng contract | Khai báo và quản trị theo thỏa thuận |
| Định nghĩa `billing.order-created.q` | Không quyết định | **Chịu trách nhiệm chính** | Có thể tạo qua IaC |
| Quyết định binding `orders.created` → Billing queue | Thông báo contract định tuyến | **Chịu trách nhiệm chính** | Có thể triển khai |
| Điều chỉnh concurrency/prefetch Billing | Không tự đổi | **Chịu trách nhiệm chính** | Đặt guardrail tài nguyên |
| Thiết lập Billing retry/DLQ | Không sở hữu mặc định | **Chịu trách nhiệm chính** | Áp policy, vận hành DLX |
| Theo dõi message Ready/Unacked Billing | Cần xem tổng thể khi sự cố end-to-end | **Trực tiếp chịu trách nhiệm** | Hạ tầng cảnh báo |
| Đổi/xóa Billing queue | Tham gia nếu ảnh hưởng SLA/hợp đồng | **Đề xuất, bảo đảm migration** | Kiểm soát thay đổi |
| Quản lý vhost, credentials, TLS, policies | Sử dụng credentials được cấp | Sử dụng credentials được cấp | **Chịu trách nhiệm chính** |

### Một owner, nhiều bên tham gia

Nếu topology được khai báo qua Terraform, Helm chart, deployment manifest hoặc một dự án "messaging-infrastructure", **file cấu hình thuộc một repo chung không làm platform team tự động chịu trách nhiệm xử lý backlog Billing**. Owner nghiệp vụ vẫn là nhóm Billing; platform là bên thực thi thay đổi và bảo vệ hạ tầng.

Ngược lại, nếu Billing tự khai báo queue trong Spring Boot bằng `@Bean Queue`, Billing vẫn phải đồng thuận với platform về quota, policies và cách thay đổi không gây downtime.

**Nên ghi rõ trong tài liệu vận hành:** queue name, vhost, owner team, subscriber service, exchange/binding, queue type, durable/exclusive/auto-delete, DLX/retry, retention/TTL, consumer concurrency, alert route và quy trình xóa/migration.

### Thứ tự cấp phát để tránh mất event khi mới triển khai

Trong một lần triển khai đầu tiên, nên **tạo vhost/quyền, exchange, queue và binding trước khi bật luồng publish quan trọng**. Exchange tồn tại chưa có nghĩa đã có subscriber queue nhận message. Một publisher có thể được broker confirm dù thông điệp không được định tuyến tới queue nào; dùng `mandatory`/returns, giám sát unroutable và kiểm tra topology trước khi mở traffic.

Nếu một subscriber mới được thêm vào **sau** khi Order đã phát hàng triệu sự kiện, queue mới chỉ nhận các sự kiện được route tới nó **kể từ khi binding có hiệu lực**. RabbitMQ không tự phát lại lịch sử từ exchange; nếu cần backfill, phải có nguồn dữ liệu lịch sử hoặc quy trình replay riêng được thiết kế trước.

## 7. Bảo mật: phân biệt ownership logic với quyền AMQP thật

RabbitMQ kiểm soát truy cập theo **vhost** và bộ ba regex permission: **`configure`**, **`write`**, **`read`**. Tên queue có tiền tố `billing.` **không tự biến Billing thành owner bảo mật**; quyền được broker cấp cho user/service account mới quyết định thao tác được phép.

### 7.1. Các phép kiểm tra quyền theo AMQP 0-9-1

| Thao tác | Quyền RabbitMQ yêu cầu |
| --- | --- |
| `exchange.declare` | `configure` trên exchange |
| `queue.declare` | `configure` trên queue |
| `basic.publish` | `write` trên exchange |
| `basic.consume`, `basic.get` | `read` trên queue |
| `queue.bind` | `write` trên queue đích **và** `read` trên exchange nguồn |
| `queue.unbind` | `write` trên queue đích **và** `read` trên exchange nguồn |
| `queue.purge` | `read` trên queue |
| `queue.delete` | `configure` trên queue |
| Khai báo queue kèm DLX | Có thêm yêu cầu `read` trên queue và `write` trên DLX tại thời điểm khai báo |

Các quyền này có thể ngược với trực giác ban đầu: **bind queue cần write trên queue và read trên exchange**, chứ không chỉ configure queue.

**Passive declaration** có ngữ nghĩa kiểm tra quyền riêng, phụ thuộc phiên bản RabbitMQ: ở RabbitMQ 4.3.1 trở lên, passive declare cần **ít nhất một** quyền trên tài nguyên đích. Đừng xem `queueDeclarePassive` là cách vượt phân quyền.

### 7.2. Ví dụ cấp quyền có phạm vi rõ

Giả sử vhost `/shop-prod` đã được tạo và có hai service accounts:

- `orders-publisher` chỉ được publish vào `orders.events`.
- `billing-consumer` được thao tác các queue `billing.*` và bind vào exchange `orders.events`.

**Ví dụ minh họa** chạy bởi quản trị viên trên máy/container có RabbitMQ CLI:

```bash
# orders-publisher: chỉ write lên exchange orders.events
rabbitmqctl set_permissions -p /shop-prod orders-publisher \
  '^$' '^orders\.events$' '^$'

# billing-consumer: configure các queue billing.*, write lên queue để bind,
# read queue để consume và read exchange orders.events để bind.
rabbitmqctl set_permissions -p /shop-prod billing-consumer \
  '^billing\..*\.q$' '^billing\..*\.q$' \
  '^(billing\..*\.q|orders\.events)$'
```

Bảng regex trên chỉ là **mẫu tối giản**. Trong một hệ thống thực tế:

- Nếu dùng `billing.order-created.dlq` cùng chính sách DLX, cần bổ sung quyền thích hợp cho DLX hoặc để pipeline quản trị cấu hình queue/policy.
- Nếu Billing phải tự tạo queue với `x-dead-letter-exchange`, broker còn yêu cầu `read` queue và `write` trên DLX khi khai báo.
- Nếu application `RabbitAdmin` cố khai báo cả `orders.events`, tài khoản Billing không có `configure` exchange sẽ bị từ chối; khi đó **provision exchange trước** hoặc cấp quyền có chủ đích thay vì mở rộng `.*` bừa bãi.
- Quyền regex theo **tên tài nguyên trong từng vhost**. Các regex `^` và `$` giúp tránh cấp nhầm tài nguyên có tên chứa chuỗi tương tự.

**Không dùng account chung toàn quyền cho tất cả microservice**. Khi cùng user có quyền `configure=.*`, bất kỳ service nào cũng có thể xóa/đổi tài nguyên do service khác dùng, làm mất tính độc lập về vận hành.

## 8. Chọn thuộc tính queue theo trách nhiệm dữ liệu

Tên tốt giúp nhận diện, nhưng owner còn phải chọn đúng thuộc tính kỹ thuật:

| Nhu cầu | Queue type / vòng đời gợi ý | Trách nhiệm owner |
| --- | --- | --- |
| Công việc Billing không được mất khi instance restart | `durable=true`, `exclusive=false`, `autoDelete=false`; classic hoặc quorum phù hợp | Độ bền message, confirms, consumer acks, monitoring |
| Công việc cần nhân bản và chịu lỗi node theo quorum | **Quorum queue** (durable, non-exclusive) | Chọn số thành viên/quorum, giới hạn tải và chiến lược xử lý lại |
| Reply queue tạm theo một requester | Server-named `queueDeclare("", false, true, true, null)` | Timeout RPC, late reply, mất kết quả khi disconnect |
| Queue phục vụ consumer instance riêng và chỉ sống trong phiên | `exclusive` hoặc `autoDelete` theo hợp đồng | Không lưu dữ liệu bắt buộc phải xử lý sau disconnect |
| Retry hoặc dead-letter | Queue riêng có tên rõ ràng và DLX/routing phù hợp | Quan sát, giới hạn retry, chính sách xử lý poison messages |

### 8.1. Tên queue không quyết định queue type

Có queue `billing.order-created.q` tên giống hệt trong hai vhost nhưng một nơi dùng **classic**, nơi khác dùng **quorum**, là điều có thể xảy ra. **Queue type là thuộc tính khi khai báo**, thường điều khiển bằng `x-queue-type` hoặc default queue type của vhost, không được suy ra từ suffix `.q`.

Đổi từ classic sang quorum **không thể chỉ redeclare cùng queue với type khác**. Phải thiết kế queue mới và migration có kiểm chứng. Khi một producer hoặc consumer lỡ khai báo lại queue đang có với thuộc tính không tương thích, broker thường báo `PRECONDITION_FAILED (406)` và đóng channel.

### 8.2. Dùng policy cho các thuộc tính vận hành có thể thay đổi

Các thiết lập như dead-letter exchange, message TTL, maximum length thường nên được quản lý bằng **policy**, tránh hardcode `x-arguments` vào mọi ứng dụng. Điều này giúp platform điều chỉnh mà không phải sửa code và redeploy các service, trong phạm vi tham số RabbitMQ hỗ trợ cập nhật động.

Ví dụ:

```text
Queue:       billing.order-created.q
Retry queue: billing.order-created.retry.q
DLQ:         billing.order-created.dlq

Exchange:    orders.events
Routing key: orders.created

DLX:         billing.errors
DL routing:  order-created.failed
```

Tên `billing.order-created.dlq` cho thấy DLQ phục vụ **consumer Billing**, không phải một “global order DLQ” gom mọi lỗi khác nhau. Tên giúp truy vết, còn policy/binding thực tế mới quyết định message lỗi đi đâu.

### 8.3. Không đánh đồng binding với quyền sở hữu event

Billing có thể tạo binding nhận `orders.created`, nhưng **không vì thế mà được tự thay đổi contract do Order công bố**. Khi Order nâng schema hoặc thay routing key, hai đội cần chính sách tương thích/chuyển đổi. Khi Billing muốn thay queue hoặc retry, Billing có thể làm độc lập nếu hợp đồng exchange/routing key vẫn được giữ.

## 9. Ví dụ Java: publisher chỉ biết exchange, consumer sở hữu queue

Ví dụ giả định RabbitMQ chạy ở `localhost:5672` và **exchange `orders.events` đã được cấp phát trước** bởi pipeline topology hoặc tài khoản quản trị. Publisher và consumer có thể dùng **hai credentials khác nhau**, mỗi tài khoản đúng quyền. Ví dụ Java dùng dependency `com.rabbitmq:amqp-client`.

### 9.1. Consumer/provisioner khai báo queue và binding

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

public class BillingTopology {
    static final String EXCHANGE = "orders.events";
    static final String ROUTING_KEY = "orders.created";
    static final String QUEUE = "billing.order-created.q";

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setVirtualHost("/shop-prod");
        factory.setUsername(System.getenv("BILLING_RMQ_USER"));
        factory.setPassword(System.getenv("BILLING_RMQ_PASSWORD"));

        try (Connection connection = factory.newConnection("billing-topology");
             Channel channel = connection.createChannel()) {

            // Exchange đã được quản trị viên khai báo sẵn.
            // Billing tạo queue của mình, không sửa exchange của Order.
            channel.queueDeclare(
                    QUEUE,
                    true,   // durable
                    false,  // non-exclusive
                    false,  // non-auto-delete
                    null    // dùng default queue type của vhost
            );

            channel.queueBind(QUEUE, EXCHANGE, ROUTING_KEY);

            System.out.println("Billing queue and binding ready: " + QUEUE);
        }
    }
}
```

Khi dùng `channel.queueDeclare(...)`, tài khoản cần `configure` trên queue. Khi `queueBind(...)`, nó cần `write` trên queue và `read` trên exchange. Code minh họa để triển khai một lần hoặc khai báo lại đúng thuộc tính; đừng để nhiều dịch vụ cùng khai báo queue này với thông số không nhất quán.

Nếu chính sách yêu cầu **quorum queue**, hãy thiết kế ngay từ đầu và thống nhất cách khai báo (ví dụ `x-queue-type=quorum` hoặc default queue type trong vhost), chứ không thay đổi lén trên queue đã tồn tại.

### 9.2. Publisher chỉ gửi tới hợp đồng công khai

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.MessageProperties;

import java.nio.charset.StandardCharsets;

public class OrderPublisher {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setVirtualHost("/shop-prod");
        factory.setUsername(System.getenv("ORDER_RMQ_USER"));
        factory.setPassword(System.getenv("ORDER_RMQ_PASSWORD"));

        try (Connection connection = factory.newConnection("orders-publisher");
             Channel channel = connection.createChannel()) {

            channel.confirmSelect();

            byte[] payload = """
                    {"eventId":"evt-1001","orderId":"ORD-1001",
                     "occurredAt":"2026-11-28T04:00:00Z"}
                    """.getBytes(StandardCharsets.UTF_8);

            // Chỉ biết exchange và routing key nghiệp vụ.
            channel.basicPublish(
                    "orders.events",
                    "orders.created",
                    true, // mandatory: theo dõi return nếu không có tuyến
                    MessageProperties.PERSISTENT_TEXT_PLAIN,
                    payload
            );

            channel.waitForConfirmsOrDie(5_000);
            System.out.println("Broker confirmed publish");
        }
    }
}
```

**Điểm quan trọng:** Publisher không nhắc tên `billing.order-created.q`. Khi Audit hoặc Shipping tạo queue/binding riêng, **không cần sửa `OrderPublisher`**.

Trong code production, khi dùng `mandatory=true` phải đăng ký **return listener** để biết một publish không route tới queue nào. **Publisher confirm ACK không thay thế mandatory return** và không chứng minh consumer đã xử lý nghiệp vụ.

### 9.3. Consumer nhận và xác nhận sau khi xử lý

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;

public class BillingConsumer {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setVirtualHost("/shop-prod");
        factory.setUsername(System.getenv("BILLING_RMQ_USER"));
        factory.setPassword(System.getenv("BILLING_RMQ_PASSWORD"));

        Connection connection = factory.newConnection("billing-consumer");
        Channel channel = connection.createChannel();
        channel.basicQos(10);

        // Không redeclare queue ở đây nếu tài khoản runtime chỉ có read.
        channel.basicConsume(
                "billing.order-created.q",
                false, // manual ack
                (tag, delivery) -> {
                    long deliveryTag = delivery.getEnvelope().getDeliveryTag();
                    try {
                        String json = new String(
                                delivery.getBody(), StandardCharsets.UTF_8);

                        // Cần: validate, idempotency và commit DB thật.
                        System.out.println("Billing received: " + json);
                        channel.basicAck(deliveryTag, false);
                    } catch (Exception failure) {
                        // Demo: không requeue vô hạn; cần DLX nếu muốn dead-letter.
                        channel.basicNack(deliveryTag, false, false);
                    }
                },
                tag -> System.out.println("Consumer canceled: " + tag)
        );

        System.out.println("Billing consuming...");
        // Để service host giữ tiến trình sống và đóng connection khi shutdown.
    }
}
```

Khi có hai instance Billing cùng chạy đoạn listener này trên **hai connection** khác nhau, cả hai có thể consume `billing.order-created.q` vì queue non-exclusive. Mỗi delivery được phân cho một instance ở một thời điểm; consumer cần **idempotency** vì sau lỗi mạng broker có thể giao lại.

> Ví dụ publisher dùng `PERSISTENT_TEXT_PLAIN` để minh họa delivery mode persistent; nếu payload thực sự là JSON, nên tạo `BasicProperties` với `contentType("application/json")` và schema metadata phù hợp. Không xem `System.out.println` là một transaction nghiệp vụ thật.

## 10. Spring AMQP: tách cấu hình queue với logic phát sự kiện

Với `spring-boot-starter-amqp`, một service consumer có thể khai báo topology của mình bằng bean. Ví dụ nếu Billing được phép khai báo exchange (trong lab), cấu hình đầy đủ:

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class BillingMessagingTopology {
    @Bean
    TopicExchange ordersEvents() {
        return new TopicExchange("orders.events", true, false);
    }

    @Bean
    Queue billingOrderCreatedQueue() {
        return new Queue("billing.order-created.q", true, false, false);
    }

    @Bean
    Binding billingBinding(Queue billingOrderCreatedQueue,
                           TopicExchange ordersEvents) {
        return BindingBuilder.bind(billingOrderCreatedQueue)
                .to(ordersEvents)
                .with("orders.created");
    }
}
```

`RabbitAdmin` có thể khai báo các bean này khi ứng dụng kết nối, nếu được bật và có quyền. **Trong kiến trúc phân quyền chặt**, nếu chỉ platform được tạo `orders.events` thì Billing **không nên khai báo bean exchange này qua RabbitAdmin**. Khi đó chuyển exchange declaration sang IaC và dùng một `Binding` khai báo tường minh với tên exchange đã có, hoặc để IaC quản lý cả queue/binding. Owner nghiệp vụ Billing vẫn được ghi rõ.

Publisher Spring chỉ cần:

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderEventPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrderEventPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void created(String jsonEvent) {
        rabbitTemplate.convertAndSend(
                "orders.events", "orders.created", jsonEvent);
    }
}
```

Listener Billing:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class BillingOrderListener {
    @RabbitListener(queues = "billing.order-created.q")
    void onOrderCreated(String jsonEvent) {
        // Validate, idempotency, commit DB.
        System.out.println("Handle: " + jsonEvent);
    }
}
```

Khi ack mode là **`AUTO` của Spring listener container**, container thường ack sau khi listener hoàn thành thành công theo cấu hình; không nhầm với **AMQP autoAck** gửi message mà không đợi consumer ack. Nếu cần tự điều khiển ack/nack, cấu hình `MANUAL` và xử lý trên channel giao delivery.

### Một lưu ý khi có nhiều đội

Nếu Order Service cũng khai báo `billing.order-created.q` thành bean “để bảo đảm queue tồn tại”, Order và Billing có thể khai báo khác `durable`, `x-queue-type`, DLX hoặc TTL, dẫn đến lỗi `PRECONDITION_FAILED`. Publisher nên chỉ dựa vào hợp đồng **exchange/routing key**, còn consumer/platform đảm nhiệm queue/binding theo thỏa thuận.

## 11. Đổi tên queue, chuyển owner hoặc thay queue type an toàn

Một queue **không có thao tác rename tại chỗ** theo AMQP. Đổi `billing.order-created.q` thành `billing.orders.v2.q` là tạo **queue mới**, có trạng thái và backlog riêng. Không đơn giản đổi tên trong code rồi xóa queue cũ ngay.

### 11.1. Quy trình migration mẫu

```mermaid
flowchart TD
    A["Queue cũ billing.order-created.q<br/>đang có backlog"] --> B["Tạo queue mới billing.orders.v2.q<br/>và binding đã kiểm thử"]
    B --> C["Chọn chiến lược cutover<br/>tránh xử lý trùng / mất"]
    C --> D["Theo dõi cả hai queue<br/>Ready, Unacked, Ack, DLQ"]
    D --> E{"Queue cũ đã drain<br/>và không còn publisher/consumer phụ thuộc?"}
    E -->|"Chưa"| D
    E -->|"Rồi"| F["Gỡ binding và xóa queue cũ<br/>theo quy trình đã phê duyệt"]
```

Một kế hoạch thực tế:

1. **Ghi lại contract hiện tại:** vhost, exchange, routing keys, queue type, durable, arguments/policies, bindings, số message Ready/Unacked, consumer count và owner.
2. **Tạo queue mới** với tên rõ, thuộc tính mong muốn, DLQ/retry/monitoring tương ứng. Test quyền và tuyến ở môi trường thử nghiệm.
3. **Chọn cutover phù hợp.** Nếu đồng thời bind cả hai queue vào cùng event exchange, **mỗi publish mới có thể tới cả hai queue**, làm xử lý nghiệp vụ trùng nếu hai nhóm consumer cùng tác động vào database. Đây là vấn đề cần thiết kế rõ, không phải một bước “tự động an toàn”.
4. **Đảm bảo trạng thái nghiệp vụ**: dùng consumer idempotent, checkpoint/correlation ID, tạm dừng producer theo lịch hoặc chuyển binding có kiểm soát. Nếu cần chuyển backlog cũ, dùng ứng dụng chuyển tiếp có xác nhận (consume-then-republish) và kế hoạch chống trùng.
5. **Theo dõi** message Ready/Unacked, publisher returns/confirms, consumer error, DLQ và các sự kiện thất bại trong khi chuyển đổi.
6. **Drain queue cũ**, xác nhận không còn backlog quan trọng và không còn consumer/producer nào phụ thuộc vào tên cũ.
7. **Chỉ sau xác minh**, gỡ binding, thu hồi permissions/policies cũ và xóa queue cũ theo quy trình thay đổi.

**Lưu ý về thứ tự:** Chuyển message bằng một worker tiêu thụ queue cũ rồi publish vào queue mới tạo ra hai thao tác khác nhau. Nếu worker publish thành công nhưng crash trước khi ack queue cũ, có thể phát sinh message trùng. Cần **publisher confirms + manual ack + idempotency**. Không thể hứa hẹn “exactly once” chỉ bằng việc đổi tên.

### 11.2. Khi nào cần queue mới?

| Thay đổi | Thường có cần queue mới? | Lý do |
| --- | --- | --- |
| Đổi số replica consumer Billing | **Không** | Các replica cùng consume queue hiện có |
| Tăng prefetch/concurrency | **Không** | Đây là cấu hình consumer, không phải queue identity |
| Thay đổi event schema tương thích | **Không nhất thiết** | Có thể xử lý bằng schema/version contract |
| Thêm subscriber Audit độc lập | **Có, queue của Audit** | Audit cần nhận mọi event riêng, không tranh delivery với Billing |
| Đổi classic queue thành quorum queue | **Có kế hoạch tạo queue mới** | Queue type không đổi tại chỗ |
| Đổi `durable`/`exclusive`/`autoDelete` theo cách không tương thích | **Thường cần migration** | Redeclare cùng tên có thể lỗi 406 |
| Thay TTL/DLX qua policy | **Thường không** | Policy cho phép đổi động các thuộc tính được hỗ trợ |
| Tách một consumer thành hai pipeline có SLA khác nhau | **Có thể** | Queue mới giúp tách backlog, retry và hạn mức |

## 12. Các lỗi điển hình liên quan tên và ownership

| Triệu chứng | Nguyên nhân hay gặp | Cách xử lý |
| --- | --- | --- |
| Publisher gửi thành công nhưng Billing không có message | Sai vhost, exchange/routing key, thiếu binding hoặc consumer đã ack | Đối chiếu (vhost, exchange, routing key), returns, queue Ready/Unacked |
| Hai dịch vụ tiêu thụ một queue và mỗi bên chỉ nhận một phần event | Đã vô tình dùng cùng queue làm competing consumers | Tạo queue riêng cho từng subscriber logic |
| `PRECONDITION_FAILED (406)` khi start app | Hai ứng dụng redeclare cùng queue với thuộc tính khác nhau | Chỉ định owner/declarer, chuẩn hóa arguments, xử lý migration |
| Queue mới sau deploy nhưng backlog cũ không giảm | Đã đổi tên trong code, queue cũ vẫn còn message | Theo dõi, drain và chuyển backlog có kiểm soát |
| `RESOURCE_LOCKED (405)` | Queue exclusive do connection khác sở hữu | Dùng đúng owner connection hoặc đổi sang non-exclusive/shared queue |
| `ACCESS_REFUSED (403)` khi khai báo `amq.*` | Tên dành riêng cho RabbitMQ | Đổi sang tên ứng dụng không có tiền tố `amq.` |
| `ACCESS_REFUSED` khi `queueBind` | Thiếu `write` trên queue hoặc `read` trên exchange | Kiểm tra permissions trong đúng vhost |
| Spring `RabbitAdmin` start lỗi | Runtime app đang khai báo exchange/queue ngoài phạm vi quyền | Tách phần provisioning sang IaC hoặc cấp quyền đúng |
| Queue chứa nhiều message Ready, rất ít consumer | Consumer của owner đang lỗi, thiếu instance hoặc prefetch/backpressure không phù hợp | Owner xem logs/metrics, scaling, retry và giới hạn tải |
| DLQ không nhận message lỗi | DLX hoặc binding sai, quyền thiếu lúc khai báo, queue đích không tồn tại | Kiểm tra policy, DLX/routing và đường dead-letter |
| Cùng tên queue nhưng khác kết quả giữa dev/prod | Hai vhost có queue type, policy hoặc binding khác | So sánh topology thực tế và default queue type của vhost |
| Auto-delete queue bất ngờ biến mất | Queue tạm gắn consumer cuối cùng/connection | Dùng durable non-exclusive queue cho workload lâu dài |

### Bộ câu hỏi chẩn đoán nhanh

Khi một service báo không nhận đúng thông điệp, hãy kiểm tra theo thứ tự:

1. **Vhost nào?** Publisher và consumer có nằm trong không gian topology được kỳ vọng không?
2. **Exchange và routing key nào?** Publisher dùng hợp đồng nào, có bật mandatory returns khi phù hợp không?
3. **Queue nào?** Queue có đúng tên và loại/thuộc tính không; ai là owner/declarer?
4. **Binding nào?** Exchange có thực sự route đến queue đó không?
5. **Ai đang consume?** Có service khác đang cạnh tranh trên cùng queue không?
6. **Message ở trạng thái nào?** Ready, Unacked, ack, redelivery hay đã vào DLQ?
7. **Tài nguyên có vấn đề không?** Queue backlog, disk/memory alarms, prefetch, channel count, quyền access.
8. **Có migration đang diễn ra không?** Binding mới/cũ có đồng thời hoạt động hoặc một queue bị bỏ lại không?

## 13. Quan sát và tài liệu ownership

Trên node có công cụ RabbitMQ và quyền quản trị, bạn có thể kiểm tra:

```bash
# Liệt kê queue và các thuộc tính trọng yếu trong một vhost.
rabbitmqctl list_queues -p /shop-prod name type durable auto_delete \
  messages_ready messages_unacknowledged consumers

# Liệt kê binding giữa exchange và queue.
rabbitmqctl list_bindings -p /shop-prod source_name \
  destination_name destination_kind routing_key

# Kiểm tra ACL hiện tại theo vhost.
rabbitmqctl list_permissions -p /shop-prod
```

Trường hiển thị của CLI có thể thay đổi theo phiên bản RabbitMQ. Nếu một cột không được hỗ trợ, dùng `rabbitmqctl help list_queues` hoặc Management UI tương ứng; đừng kết luận queue thiếu chỉ vì CLI báo cột không hợp lệ.

**Mẫu bản ghi ownership** cho tài liệu/IaC:

```yaml
# Ví dụ tài liệu kiến trúc, không phải cấu hình RabbitMQ được nạp trực tiếp.
vhost: /shop-prod
queue: billing.order-created.q
logicalOwner: billing-team
consumerService: billing-service
exchange: orders.events
bindingKeys:
  - orders.created
queueType: quorum
durable: true
exclusive: false
autoDelete: false
deadLetterQueue: billing.order-created.dlq
runbook: billing-messaging-operations
alertOwner: billing-oncall
```

Trong thực tế, queue metadata kiểu này có thể nằm trong service catalog/IaC hoặc một hợp đồng kiến trúc dùng chung. **Không viết tùy ý vào file RabbitMQ hay mong broker tự đọc cấu trúc YAML trên.** Mục tiêu là giúp các nhóm biết ai chịu trách nhiệm khi có sự cố và khi thay đổi topology.

## 14. Bài tập tình huống có đáp án

**Câu 1 — Hai dịch vụ cùng queue.** Billing và Audit đều đăng ký `basicConsume("orders.created.q")`. Khi một event mới đến, cả hai có nhận cùng một bản không?

**Đáp án:** Không bảo đảm; hai consumer đang cạnh tranh trên **cùng queue**. Muốn cả hai dịch vụ nhận độc lập, tạo hai queue do từng nhóm sở hữu và bind chúng với cùng exchange/routing key.

**Câu 2 — Không cần đổi publisher.** Billing muốn đổi tên `billing.order-created.q` thành `billing.orders.v2.q`. Order đang publish vào `orders.events` với routing key `orders.created`. Có nhất thiết sửa Order không?

**Đáp án:** Không nếu Order chỉ biết hợp đồng exchange/routing key và Billing quản lý binding của mình. Tuy vậy Billing phải thiết kế migration/backlog cũ và tránh xử lý trùng.

**Câu 3 — Hai declarer bất đồng.** Billing tạo queue durable, nhưng một tool của Order lại `queueDeclare` cùng tên với `durable=false`. Hậu quả?

**Đáp án:** Khai báo không tương thích có thể bị từ chối bằng `PRECONDITION_FAILED (406)`, đóng channel. Cần một owner/declarer chịu trách nhiệm properties thống nhất.

**Câu 4 — Quyền bind.** User Billing có `configure` trên queue và `read` trên queue, nhưng không có `write` trên queue hoặc `read` trên exchange nguồn. `queueBind` có thành công không?

**Đáp án:** Không. RabbitMQ yêu cầu `write` trên queue đích **và** `read` trên exchange nguồn để bind queue.

**Câu 5 — Queue của mỗi replica.** Billing chạy bốn pod, mỗi pod tạo queue riêng tên chứa pod ID và cùng bind `orders.created`. Sự khác biệt so với bốn pod cùng đọc một queue?

**Đáp án:** Mỗi queue riêng nhận **một bản event cho mỗi pod** (nếu binding đều khớp), có nguy cơ tạo bốn hóa đơn. Bốn pod cùng consume **một queue** sẽ chia tải; mỗi lần delivery được xử lý bởi một consumer tại một thời điểm và có thể được redeliver nếu lỗi.

**Câu 6 — Đặt tên với tiền tố `amq.`.** Nhóm Billing muốn tạo `amq.billing.requests` để dễ nhận biết đây là queue AMQP. Có hợp lệ không?

**Đáp án:** Không nên; tiền tố `amq.` được broker dành riêng và việc declare tên đó có thể bị từ chối. Dùng `billing.requests.q` hoặc quy ước khác không thuộc tên dành riêng.

**Câu 7 — Classic sang quorum.** Owner muốn thay queue type nhưng giữ nguyên tên và messages, chỉ đổi `x-queue-type` trong code. Có được không?

**Đáp án:** Không. Queue type là thuộc tính không thay đổi tại chỗ. Cần queue mới và chiến lược cutover/backlog, publisher confirms, consumer acks, idempotency.

**Câu 8 — Ai xử lý DLQ?** Order công bố event đúng contract; một message của Billing liên tục lỗi và được chuyển vào `billing.order-created.dlq`. Nhóm nào nhận cảnh báo chính?

**Đáp án:** **Billing** là owner xử lý nghiệp vụ và DLQ của mình. Nếu lỗi do schema không tương thích hoặc publisher vi phạm hợp đồng, Billing phối hợp Order để xử lý nguyên nhân.

**Câu 9 — Vhost khác nhau.** Cùng tên `billing.order-created.q` tồn tại ở `/shop-dev` và `/shop-prod`. Publisher `/shop-dev` có gửi tới queue production chỉ vì trùng tên không?

**Đáp án:** Không. Vhost là namespace riêng; connection chỉ thao tác trong vhost được chọn. Cần triển khai chuyển dữ liệu qua ứng dụng/shovel nếu có nhu cầu rõ ràng.

**Câu 10 — Đổi owner khi tách microservice.** Billing chia thành Billing-Invoice và Billing-Reconciliation. Cả hai bắt đầu consume queue cũ và kỳ vọng đều nhận mọi event. Điều gì cần thiết kế lại?

**Đáp án:** Xác định hai luồng cần **competing consumers** hay **subscriber độc lập**. Nếu là hai nghiệp vụ khác nhau đều cần event, mỗi nhóm nên có queue/binding và owner riêng; migration phải tính đến dữ liệu tồn và tránh chạy song song gây tác động trùng.

## 15. Checklist trước khi đưa queue vào production

- **Đã định danh owner logic:** đội/service nào chịu trách nhiệm message tồn, thất bại và việc xóa queue?
- **Đã tách hợp đồng publisher:** publisher biết exchange/routing key và schema; queue/binding thuộc subscriber?
- **Tên queue thống nhất:** có namespace consumer, mục đích rõ, không dùng tên `amq.*` và không chứa bí mật?
- **Đã kiểm tra vhost:** dev/staging/prod tách đúng, quyền theo vhost phù hợp?
- **Thuộc tính đúng workload:** durable/non-exclusive với work queue; classic/quorum theo yêu cầu; không redeclare mâu thuẫn?
- **Binding kiểm tra được:** một publish tới mọi subscriber độc lập cần thiết; các replica cùng nhóm consume chung queue?
- **Có chiến lược xác nhận:** publisher confirms/returns, manual ack hoặc Spring listener ack mode phù hợp; idempotency sau redelivery?
- **Có cơ chế lỗi:** retry giới hạn, DLQ có owner, TTL/length policy và cảnh báo message Ready/Unacked?
- **Có phân quyền tối thiểu:** configure/write/read đúng tài nguyên; tài khoản runtime không sở hữu toàn bộ vhost?
- **Có kế hoạch migration:** ai approve đổi tên/queue type, làm sao drain backlog, không xóa queue khi còn message cần xử lý?
- **Có runbook và dashboard:** queue name, owner, vhost, exchange/binding, consumer count, backlog, quota và on-call?

## 16. Ghi nhớ

**Queue phục vụ một nhóm subscriber nên có owner logic rõ ràng, còn producer nên chỉ phụ thuộc vào hợp đồng exchange và routing key.** Một nhóm consumer có nhiều replica thì thường dùng **một queue chung** để chia tải; các subscriber độc lập cần **queue riêng** nếu mỗi bên phải nhận mọi sự kiện.

Tên queue nên ổn định, dễ truy vết theo dịch vụ nhận, không mang ID instance, môi trường lặp lại hay dữ liệu nhạy cảm. Quyền sở hữu tổ chức **khác** cờ AMQP `exclusive`; RabbitMQ áp dụng permissions thực bằng `configure`, `write`, `read` trong từng vhost. Khi đổi tên hoặc thuộc tính queue, cần migration quản lý backlog, publisher confirms, consumer acknowledgements và idempotency.

### Tài liệu tham khảo

- [RabbitMQ — Queues: Names, Properties and Declaration](https://www.rabbitmq.com/docs/queues)
- [RabbitMQ — AMQP 0-9-1 Model Explained](https://www.rabbitmq.com/tutorials/amqp-concepts)
- [RabbitMQ — Virtual Hosts](https://www.rabbitmq.com/docs/vhosts)
- [RabbitMQ — Authentication, Authorisation and Access Control](https://www.rabbitmq.com/docs/access-control)
- [RabbitMQ — Policies](https://www.rabbitmq.com/docs/policies)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [Spring AMQP — Configuring the Broker](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html)
- [Spring AMQP — Consumer Acknowledgements](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/enable.html)
