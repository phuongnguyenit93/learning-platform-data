# Chọn phạm vi thử nghiệm theo nhóm consumer, loại thông điệp hoặc phân vùng

**Chương: Hàng đợi và tác vụ nền**

Bài học thuộc dịch vụ DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY. Khi phát hành phiên bản mới của một consumer hoặc worker, không phải lúc nào cũng có thể chia lưu lượng như request HTTP. Thông điệp nằm trong queue hoặc log, có offset/acknowledgement, thứ tự xử lý, retry và side effect. Chọn sai phạm vi thử nghiệm có thể làm hai phiên bản xử lý trùng một nghiệp vụ, phá vỡ thứ tự sự kiện hoặc khiến backlog tăng mà không nhận ra.

Có ba phạm vi thường dùng để giới hạn thử nghiệm: **consumer group**, **message type** và **partition**. Chúng giải quyết các bài toán khác nhau. Consumer group phù hợp để cô lập một subscriber hoặc pipeline; message type phù hợp khi muốn thử một lớp sự kiện cụ thể; partition phù hợp khi cần giữ các thông điệp liên quan cùng một luồng thứ tự hoặc một cohort dữ liệu. Cần hiểu semantics của broker trước khi chọn cách triển khai.

## 1. Vì sao rollout consumer khác rollout HTTP service?

Với HTTP, gateway có thể chọn backend cho từng request rồi trả response về client. Với queue/background job:

- Producer có thể tiếp tục ghi thông điệp trong khi consumer được nâng cấp.
- Consumer có thể xử lý bất đồng bộ và không có người dùng chờ response ngay lập tức.
- Một thông điệp có thể được giao lại khi worker crash hoặc ack/commit chưa hoàn tất.
- Thứ tự có thể chỉ được bảo đảm trong một partition hoặc message group.
- Retry, visibility timeout, dead-letter queue (DLQ) và offset commit ảnh hưởng đến trạng thái xử lý.
- Side effect có thể gồm cập nhật database, gửi thanh toán, phát event, gửi email hoặc gọi dịch vụ bên ngoài.
- Backlog có thể tiếp tục tăng dù consumer mới báo Pod Ready.

Vì vậy, rollout không chỉ đo tỷ lệ thông điệp đến version mới. Cần đo cả **ai sở hữu việc xử lý**, **thông điệp nào được xử lý**, **trạng thái offset/ack**, **thứ tự**, **side effect** và **khả năng quay lại consumer cũ**.

## 2. Phân biệt ba phạm vi thử nghiệm

| Phạm vi | Đơn vị lựa chọn | Cách giới hạn điển hình | Phù hợp khi |
|---|---|---|---|
| Consumer group | Một subscriber/pipeline độc lập | Tạo group hoặc subscription riêng cho version mới; điều phối group nhận thông điệp | Muốn thử một consumer như một hệ thống độc lập |
| Message type | Loại sự kiện hoặc routing key | Route một số loại message đến queue/topic/subscription riêng | Chỉ một nhóm nghiệp vụ cần thử nghiệm |
| Partition | Partition, shard hoặc message group | Chọn tập partition/key/cohort và phân công quyền xử lý | Cần giữ thứ tự cho các message cùng khóa hoặc một cohort |

Không có phạm vi nào luôn tốt nhất. Chọn dựa trên nơi có thể cô lập xử lý mà không phá vỡ invariant của nghiệp vụ.

Một nguyên tắc quan trọng: **đơn vị thử nghiệm phải bao phủ đơn vị có trạng thái hoặc thứ tự phụ thuộc**. Nếu mọi event của một đơn hàng phải được xử lý tuần tự, chia ngẫu nhiên từng message có thể khiến OrderCreated đi đến version cũ còn OrderPaid đi đến version mới.

## 3. Hiểu semantics của broker trước khi chia consumer

Tên gọi consumer group không có cùng semantics ở mọi hệ thống. Cần phân biệt ít nhất Kafka, RabbitMQ và Amazon SQS.

| Broker | Nhiều consumer cùng group/queue | Tạo group/queue/subscription riêng |
|---|---|---|
| Apache Kafka | Consumer trong cùng group chia nhau các partition; mỗi partition được gán cho tối đa một consumer trong group tại một thời điểm | Group ID khác có offset riêng và có thể đọc lại toàn bộ topic theo offset policy |
| RabbitMQ | Nhiều consumer cùng queue cạnh tranh nhận delivery; prefetch và ack ảnh hưởng phân phối | Queue riêng bind cùng exchange/routing key có thể nhận bản sao message độc lập |
| Amazon SQS Standard | Nhiều worker poll cùng queue cạnh tranh nhận message; visibility timeout và delete quyết định vòng đời delivery | Queue riêng, thường qua SNS/EventBridge fan-out, tạo luồng nhận độc lập |
| Amazon SQS FIFO | Worker cùng queue vẫn cạnh tranh, nhưng ordering được duy trì theo MessageGroupId; một group có thể giới hạn xử lý song song | Queue/subscription riêng cần giữ semantics MessageGroupId và deduplication phù hợp |

Với Kafka, hai group ID khác nhau không chia 50/50 cùng một tập message. Mỗi group có thể đọc toàn bộ topic độc lập, bắt đầu từ offset theo cấu hình auto.offset.reset hoặc offset đã lưu. Nếu dùng group mới để shadow, nó có thể đọc lại dữ liệu lịch sử hoặc tiêu thụ toàn bộ luồng; cần xác định start offset và retention.

Với RabbitMQ và SQS, hai worker cùng một queue không phải là broadcast. Chúng cạnh tranh lấy message. Muốn bản sao độc lập, cần queue/subscription khác hoặc cơ chế fan-out.

Không áp dụng hướng dẫn Kafka cho RabbitMQ/SQS chỉ vì cả ba đều có khái niệm consumer. Kiểm tra semantics thực tế của broker, client library và cấu hình acknowledgement.

## 4. Thử nghiệm theo consumer group

Consumer group là phạm vi phù hợp khi muốn đánh giá một subscriber/pipeline hoàn chỉnh với logic xử lý riêng.

### 4.1. Kafka: group ID riêng cho Candidate

Ví dụ:

~~~text
Stable consumer:
  topic = orders
  group.id = orders-processor-stable

Candidate shadow:
  topic = orders
  group.id = orders-processor-candidate-shadow
~~~

Hai group có offset độc lập. Stable tiếp tục xử lý nghiệp vụ chính; Candidate đọc luồng riêng để so sánh, nhưng nên ghi kết quả vào môi trường sandbox hoặc chỉ tạo telemetry nếu chưa được phép thực hiện side effect.

Lưu ý:

- Group mới không tự động bắt đầu từ vị trí hiện tại. Offset khởi tạo phụ thuộc cấu hình và thao tác tạo group.
- Nếu Candidate bắt đầu từ earliest, nó có thể xử lý lượng lớn dữ liệu lịch sử.
- Nếu bắt đầu từ latest, Candidate chỉ thấy message mới sau thời điểm group bắt đầu.
- Nếu cần cùng một cửa sổ so sánh, phải ghi rõ offset/time range và bảo đảm hai bên xử lý cùng tập dữ liệu.
- Candidate group độc lập không làm giảm tải của Stable; nó tạo thêm một lượt đọc và xử lý.

Để chuyển xử lý production thực sự, không thể chỉ tạo thêm group rồi cho cả hai cùng ghi. Cần quyết định group nào là owner của side effect, cách chuyển offset, và cách tránh hai group cùng xử lý nghiệp vụ.

### 4.2. RabbitMQ: queue riêng cho subscriber mới

Trong RabbitMQ, nhiều consumer trên cùng queue sẽ nhận các delivery khác nhau. Nếu đưa version mới vào cùng queue với version cũ, message được phân phối theo trạng thái consumer, prefetch và tốc độ ack; đây không phải cách chia cohort ổn định theo version hoặc loại message.

Muốn shadow độc lập, có thể tạo queue Candidate và bind cùng exchange/routing key:

~~~text
Exchange: orders.events
  |-- binding --> orders.stable.queue
  |-- binding --> orders.candidate.shadow.queue
~~~

Cả hai queue nhận bản sao delivery. Queue Candidate cần policy riêng về TTL, DLQ, retention và quyền truy cập. Candidate phải cách ly side effect để không tạo đơn hàng hoặc cập nhật trạng thái thật lần thứ hai.

### 4.3. SQS: subscription/queue riêng

Với SQS, nhiều worker poll cùng queue sẽ cạnh tranh message. Muốn một consumer Candidate nhận bản sao, thường dùng một queue riêng được fan-out từ SNS hoặc EventBridge, kèm filter policy nếu cần giới hạn event type.

Queue riêng có visibility timeout, redrive policy, DLQ và retention riêng. Cần theo dõi age of oldest message và queue depth vì Candidate có thể bị backlog dù queue chính vẫn khỏe.

### 4.4. Khi nào chọn phạm vi consumer group?

Chọn phạm vi này khi:

- Consumer mới thay đổi toàn bộ logic của một subscriber.
- Cần so sánh một pipeline độc lập trên cùng stream.
- Muốn giữ offset/queue state riêng để thử nghiệm và rollback.
- Các loại message trong subscriber liên kết chặt chẽ và nên được xử lý cùng nhau.
- Có thể cách ly database, queue downstream và side effect.

Không chọn chỉ vì tạo group ID mới dễ làm. Nếu group mới đọc lại toàn bộ topic và xử lý side effect production, nó có thể nhân đôi nghiệp vụ trên diện rộng.

## 5. Thử nghiệm theo message type

Message-type scope giới hạn thử nghiệm theo loại event, routing key, topic, header hoặc schema type.

Ví dụ luồng đơn hàng có:

- OrderCreated
- OrderPaid
- OrderCancelled
- InvoiceRequested
- ShipmentRequested

Nếu phiên bản mới chỉ thay đổi cách tạo hóa đơn, có thể giới hạn thử nghiệm ở InvoiceRequested thay vì chuyển toàn bộ event order.

### 5.1. Cách tách theo loại message

- Kafka: dùng topic riêng theo domain/event type, hoặc filter trong consumer. Filter ở consumer vẫn phải đọc record và có thể vẫn tiêu thụ network/CPU; topic riêng giúp routing và quyền sở hữu rõ hơn.
- RabbitMQ: dùng exchange và routing key để bind loại message đến queue Stable/Candidate.
- SQS: dùng queue riêng và filter policy ở SNS/EventBridge khi kiến trúc hỗ trợ; nếu không, consumer có thể phải đọc rồi lọc, làm tăng chi phí và độ trễ.

Ví dụ routing key:

~~~text
orders.created
orders.paid
orders.cancelled
billing.invoice-requested
shipping.shipment-requested
~~~

Có thể route riêng billing.invoice-requested đến Candidate trong khi các loại message khác tiếp tục đi Stable.

### 5.2. Bảo toàn chuỗi nghiệp vụ

Không phải event type nào cũng độc lập. Ví dụ:

~~~text
OrderCreated -> OrderPaid -> InvoiceRequested
~~~

Nếu chỉ InvoiceRequested đi đến Candidate nhưng Candidate phụ thuộc trạng thái được tạo bởi consumer Stable, cần bảo đảm Candidate đọc được state chuẩn và có quyền phù hợp. Nếu Candidate xử lý invoice rồi phát event mới, phải kiểm soát việc Stable có tiếp tục nhận event đó hay không.

Các câu hỏi cần trả lời:

- Message type có phụ thuộc event trước đó không?
- Có cần cùng một version xử lý toàn bộ event của một entity không?
- Có event compensation hoặc saga nào cần giữ cùng luồng không?
- Event có thể đến trễ hoặc out-of-order không?
- Producer có thể phát schema mới trước khi consumer Candidate sẵn sàng không?
- Các consumer khác có hiểu output do Candidate phát không?

Nếu một workflow gồm nhiều event liên quan, hãy cân nhắc route theo aggregate/entity key hoặc partition thay vì chỉ theo event type.

### 5.3. Khi nào chọn message-type scope?

Phù hợp khi:

- Thay đổi chỉ ảnh hưởng một domain event hoặc handler cụ thể.
- Có thể route event type rõ ràng tại broker.
- Event có schema version và contract test.
- Có thể tách side effect của loại message đó.
- Muốn thử một nghiệp vụ ít rủi ro trước khi mở rộng.

Không nên tách event type nếu làm mất thứ tự hoặc phá vỡ state machine của aggregate.

## 6. Thử nghiệm theo partition hoặc shard

Partition scope phù hợp với hệ thống cần thứ tự theo key hoặc muốn giới hạn rollout theo một tập dữ liệu.

Trong Kafka, message có cùng key thường được đưa vào cùng partition theo partitioner. Kafka đảm bảo thứ tự record trong một partition, không đảm bảo thứ tự toàn cục giữa mọi partition.

Ví dụ:

~~~text
key = customer-100 -> partition 2
key = customer-101 -> partition 5
key = customer-102 -> partition 2
~~~

Nếu chọn partition 2 cho Candidate, các message của customer-100 và customer-102 có thể đi cùng luồng xử lý Candidate; partition 5 tiếp tục Stable. Đây là cách giữ thứ tự partition, nhưng không nhất thiết là cohort nghiệp vụ cân bằng: một partition có thể chứa nhiều tenant hoặc key có tải khác nhau.

### 6.1. Kafka partition assignment

Trong một consumer group, mỗi partition được gán cho tối đa một consumer tại một thời điểm. Nếu thêm consumer version mới vào cùng group, group coordinator sẽ rebalance và phân phối partition theo assignor. Điều này thường không tạo tỷ lệ Canary theo từng message; mỗi consumer có thể nhận một tập partition.

Nếu cần kiểm soát partition cụ thể:

- Dùng custom assignor hoặc manual assignment nếu kiến trúc cho phép.
- Định nghĩa rõ partition nào thuộc Stable và partition nào thuộc Candidate.
- Tránh hai consumer trong cùng group cùng xử lý một partition.
- Theo dõi rebalance, offset commit và partition ownership.
- Xác minh key/ordering không bị thay đổi do tăng số partition hoặc đổi partitioner.

Một Candidate group riêng có thể đọc một tập partition để shadow, trong khi Stable group vẫn đọc tất cả partition. Khi đó, partition được chọn sẽ bị đọc hai lần bởi hai group; side effect của Candidate phải được cách ly.

Khi chuyển production ownership giữa hai group, phải dừng hoặc drain owner cũ, xác minh offset đã commit, chuyển quyền partition và bắt đầu owner mới từ vị trí đúng. Không để hai group cùng thực hiện side effect cho cùng partition trong thời gian overlap nếu chưa có cơ chế deduplication.

### 6.2. Partition skew và hot partition

Partition không luôn chứa lượng traffic bằng nhau. Một key nóng hoặc tenant lớn có thể làm một partition chiếm phần lớn CPU và throughput.

Theo dõi:

- Message count và bytes per partition.
- Consumer lag per partition.
- Processing duration và retry per partition.
- Key distribution và hot key.
- Số partition đang được assign.
- Rebalance frequency và thời gian partition không có owner.

Nếu chọn 10% partition cho Candidate, không thể mặc định Candidate nhận 10% CPU hoặc 10% message. Hãy đo cả số message, kích thước payload và chi phí xử lý.

### 6.3. Khi nào chọn partition scope?

Phù hợp khi:

- Cần giữ thứ tự theo key/partition.
- Muốn giới hạn thử nghiệm theo tenant/region nếu mapping key phù hợp.
- Consumer state được partition hóa.
- Có công cụ điều phối assignment và offset rõ ràng.
- Tải và phân bố key đã được đo.

Không chọn partition chỉ dựa trên số lượng partition. Nếu tenant của một khách hàng trải trên nhiều partition hoặc một workflow đi qua nhiều key, partition scope có thể không tương ứng với ranh giới nghiệp vụ.

## 7. So sánh ba phạm vi theo rủi ro và vận hành

| Tiêu chí | Consumer group | Message type | Partition |
|---|---|---|---|
| Blast radius | Toàn bộ stream của subscriber hoặc group | Một số loại event | Một tập partition/key |
| Cách cô lập | Group/queue/subscription riêng | Routing/filter theo event type | Partition assignment hoặc cohort key |
| Giữ thứ tự | Theo semantics của group/queue | Cần kiểm tra chuỗi event | Tốt trong phạm vi partition nếu assignment đúng |
| Offset/state | Thường độc lập khi group riêng | Phụ thuộc topic/queue và route | Phải quản lý offset theo partition |
| Tải thử nghiệm | Có thể đọc toàn bộ stream thêm lần nữa | Tùy loại message được route | Tùy phân bố partition và key |
| Độ phức tạp | Trung bình | Trung bình đến cao nếu event phụ thuộc nhau | Cao khi chuyển ownership |
| Phù hợp nhất | Thay đổi toàn subscriber | Thay đổi một domain handler | Thay đổi theo key/order hoặc cohort |
| Rủi ro chính | Duplicate side effect và replay backlog | Mất liên kết workflow hoặc schema mismatch | Rebalance, offset sai, skew và ownership overlap |

Một cách chọn nhanh:

- Thay đổi toàn bộ consumer pipeline: bắt đầu bằng consumer group riêng để shadow.
- Thay đổi một handler độc lập: cân nhắc message-type routing.
- Thay đổi logic cần giữ thứ tự theo entity: cân nhắc partition/key scope.
- Nếu không thể chứng minh side effect an toàn, chỉ chạy shadow/read-only trước khi chuyển quyền xử lý production.

## 8. Phân biệt shadow consumption và production canary

Hai consumer cùng đọc một luồng có thể dùng cho hai mục đích khác nhau:

**Shadow consumption:** Candidate đọc bản sao, ghi metrics hoặc kết quả sandbox, không thực hiện side effect production. Stable vẫn là owner duy nhất.

**Production canary:** Candidate thực sự sở hữu một phần message và thực hiện side effect. Stable không được xử lý cùng message đó, trừ khi có thiết kế idempotency/deduplication rõ ràng.

Ví dụ Kafka:

~~~text
Shadow:
  stable-group    -> topic orders -> production database
  candidate-group -> topic orders -> sandbox / compare-only

Production canary by partition:
  stable-group    -> partitions 0,1,2,3
  candidate-group -> partition 4
~~~

Sơ đồ trên là mô hình ownership khái niệm. Kafka consumer group chuẩn không tự chia ownership giữa hai group; cần orchestrator hoặc cơ chế assignment/routing rõ ràng. Nếu cả hai group đều subscribe toàn bộ topic, cả hai đều nhận toàn bộ record độc lập.

Không được coi response/result của shadow là bằng chứng candidate có thể safely commit dữ liệu production. Shadow chỉ kiểm tra phần hành vi đã thực sự chạy trong môi trường shadow.

## 9. Offset, acknowledgement và xử lý lặp

Queue consumer thường hoạt động theo at-least-once hoặc semantics gần tương đương. Nếu worker hoàn tất side effect nhưng crash trước khi ack/commit, message có thể được giao lại. Vì vậy, handler cần idempotent.

### 9.1. Kafka offset

- Offset được lưu theo consumer group và partition.
- Commit trước khi side effect hoàn tất có thể làm mất message nếu worker crash sau commit.
- Commit sau side effect có thể dẫn đến xử lý lặp nếu crash trước commit.
- Nhiều ứng dụng chọn at-least-once và thiết kế database write idempotent.
- Kafka transaction có thể hỗ trợ exactly-once trong phạm vi luồng Kafka được cấu hình phù hợp; nó không tự bảo đảm transaction nguyên tử với một database hoặc API bên ngoài.

### 9.2. RabbitMQ acknowledgement

- Consumer ack sau khi xử lý thành công để broker xóa delivery khỏi queue.
- Nếu worker crash trước ack, message có thể được requeue và giao lại.
- Requeue không giới hạn có thể tạo vòng lặp poison message; dùng retry policy và DLQ.
- Prefetch quá lớn có thể giữ nhiều message chưa ack trên một worker và làm chậm failover.

### 9.3. SQS visibility timeout

- Khi worker nhận message, message bị ẩn trong visibility timeout.
- Nếu xử lý xong, worker xóa message.
- Nếu worker không xóa trước khi timeout, message có thể được giao lại.
- Visibility timeout cần phù hợp với processing duration; long-running job có thể cần gia hạn.
- Standard queue có thể giao trùng; FIFO có deduplication window và ordering theo MessageGroupId nhưng vẫn cần idempotency cho side effect ngoài broker.

### 9.4. Idempotency cho nghiệp vụ

Dùng message ID hoặc business key để chống xử lý trùng:

~~~sql
BEGIN;

INSERT INTO processed_messages (consumer_name, message_id, processed_at)
VALUES ('invoice-worker-v2', :message_id, now())
ON CONFLICT (consumer_name, message_id) DO NOTHING;

-- Chỉ thực hiện cập nhật nghiệp vụ nếu insert mới thực sự được tạo.

COMMIT;
~~~

Đây là ví dụ khái niệm. Trong code thực tế cần kiểm tra kết quả insert trước khi thực hiện side effect và bảo đảm marker cùng transaction với thay đổi database. Với API ngoài hoặc email, cần idempotency key ở hệ thống đích hoặc transactional outbox.

Không dùng cùng một idempotency namespace cho hai consumer nếu mục tiêu là để cả hai xử lý độc lập trong shadow; nhưng cũng không cho cả hai thực hiện side effect thật. Cần tách sandbox và production boundary.

## 10. Ordering và message type compatibility

Một rollout consumer có thể xử lý message đúng schema nhưng sai thứ tự. Ví dụ:

~~~text
AccountCreated
BalanceCredited
BalanceDebited
AccountClosed
~~~

Nếu AccountClosed được xử lý trước BalanceDebited, trạng thái nghiệp vụ có thể sai dù từng handler đều trả success.

Các nguyên tắc:

- Xác định ordering key: account ID, order ID, customer ID hoặc MessageGroupId.
- Giữ các message cần tuần tự trong cùng partition/group.
- Không giả định thứ tự toàn cục giữa partition.
- Với RabbitMQ, nhiều consumer và prefetch có thể làm thứ tự hoàn tất khác thứ tự nhận.
- Với SQS Standard, không dựa vào FIFO; nếu cần ordering, cân nhắc FIFO và MessageGroupId.
- Version mới phải hiểu message cũ trong thời gian producer/consumer overlap.
- Không phát event schema mới trước khi mọi consumer bắt buộc đã tương thích.

Nếu message type có dependency theo workflow, có thể chọn scope theo aggregate key để mọi event của cùng một entity được xử lý bởi một version trong một giai đoạn.

## 11. Schema evolution và tương thích producer/consumer

Producer và consumer thường được deploy độc lập. Một producer mới có thể phát field mới trong khi consumer cũ vẫn chạy.

Áp dụng nguyên tắc additive:

- Thêm field optional, giữ field cũ trong cửa sổ tương thích.
- Consumer bỏ qua field chưa biết nếu schema format cho phép.
- Không đổi ý nghĩa field hiện tại.
- Dùng schema registry/contract test để kiểm tra backward/forward compatibility.
- Version hóa event khi có thay đổi breaking.
- Giữ DLQ và replay plan khi consumer không đọc được message.

Compatibility cần đánh giá theo mọi cặp producer/consumer còn hoạt động, không chỉ producer mới với consumer mới.

Ví dụ ma trận:

| Producer | Consumer v1 | Consumer v2 |
|---|---|---|
| Producer v1 | Hỗ trợ | Hỗ trợ nếu v2 backward compatible |
| Producer v2 additive | Hỗ trợ nếu v1 bỏ qua field mới | Hỗ trợ |
| Producer v2 breaking | Không hỗ trợ nếu không có adapter | Hỗ trợ theo contract mới |

Trong thời gian rollout, producer có thể cần tiếp tục phát format cũ cho đến khi consumer cũ được loại bỏ. Không bật dual-format hoặc dual-publish nếu chưa xác định cách chống xử lý trùng và ordering.

## 12. Metrics và guardrails theo phạm vi thử nghiệm

Không chỉ đo số message đã nhận. Một consumer mới có thể nhận đủ message nhưng xử lý chậm, retry nhiều hoặc tạo DLQ.

| Metric | Consumer group | Message type | Partition |
|---|---|---|---|
| Consumer lag / oldest age | Theo group và topic | Theo route/type nếu có | Theo partition |
| Throughput | Messages/s và bytes/s | Count/bytes theo event type | Count/bytes theo partition |
| Processing latency | p50/p95/p99 theo group/version | Theo handler/type | Theo partition |
| Error/retry | Theo version/group | Theo event type | Theo partition |
| DLQ rate | Theo subscriber | Theo loại message | Theo partition/key |
| Rebalance/ownership | Rebalance count và duration | Thay đổi route/binding | Assignment và unassigned time |
| Side effect | Số DB writes/API calls | Theo nghiệp vụ | Theo key/partition |
| Resource | CPU, memory, concurrency | Theo handler | Theo worker/partition |

Các guardrail nên gồm:

- Consumer lag không vượt SLO.
- Oldest message age không tăng liên tục.
- Error, retry và DLQ không tăng vượt ngưỡng.
- Throughput xử lý lớn hơn hoặc bằng tốc độ message đến trong cửa sổ cần thiết.
- Không có duplicate business operation.
- Không phá vỡ ordering invariant.
- Database/HTTP downstream không bị quá tải.
- Rebalance không kéo dài hoặc lặp liên tục.

Một queue depth thấp không luôn đồng nghĩa hệ thống khỏe; message có thể bị kẹt ở một partition hoặc một message group. Theo dõi lag và oldest age theo partition/type nếu broker hỗ trợ.

## 13. Quy trình rollout consumer theo từng bước

**Bước 1 – Khảo sát luồng message**

- Liệt kê topic, queue, exchange, routing key và subscription.
- Xác định producer, consumer, message schema và owner.
- Ghi ordering key, partitioning strategy, offset/ack semantics.
- Xác định mọi side effect và dependency downstream.

**Bước 2 – Chọn scope**

- Consumer group nếu thay đổi toàn subscriber.
- Message type nếu handler độc lập và có routing rõ.
- Partition/key nếu cần giữ thứ tự theo entity hoặc giới hạn cohort.
- Ghi lý do và blast radius của lựa chọn.

**Bước 3 – Chuẩn bị Candidate**

- Dùng image digest và release ID cố định.
- Tạo group/queue/subscription riêng nếu chạy shadow.
- Chọn start offset/time hoặc capture window.
- Cách ly database, output topic, email, payment và external API.
- Thiết lập DLQ/retry policy riêng.

**Bước 4 – Shadow hoặc canary nhỏ**

- Bắt đầu bằng loại message/partition ít rủi ro hoặc một cohort nhỏ.
- Nếu shadow, không commit side effect production.
- Nếu production canary, chuyển ownership rõ ràng để một message chỉ có một processor chịu trách nhiệm.
- Theo dõi lag, latency, errors, retry và output diff.

**Bước 5 – Mở rộng**

- Mở thêm message type, partition hoặc consumer cohort.
- Kiểm tra mỗi wave trước khi tiếp tục.
- Giữ ordering và idempotency.
- Kiểm tra capacity downstream và backlog.

**Bước 6 – Hoàn tất**

- Chuyển ownership của các scope còn lại.
- Xác minh Stable không còn xử lý message đã chuyển.
- Theo dõi DLQ, backlog và business invariants.
- Giữ version cũ trong rollback window phù hợp.

## 14. Rollback consumer an toàn

Rollback cần được thiết kế trước khi bắt đầu. Không đơn giản là scale version mới về 0 nếu nó đang sở hữu partition, giữ unacked message hoặc đã commit offset.

Trình tự tổng quát:

1. Dừng mở rộng scope và pause việc chuyển message mới đến Candidate.
2. Xác định partition/message type/group nào Candidate đang sở hữu.
3. Cho message đang xử lý hoàn tất hoặc dừng worker theo graceful shutdown.
4. Xác minh offset đã commit hoặc message đã ack/delete đúng cách.
5. Kiểm tra side effect đã ghi và idempotency marker.
6. Chuyển ownership về Stable hoặc khởi động Stable từ offset/queue state đúng.
7. Theo dõi duplicate, missing message, lag và DLQ.
8. Giữ log và checkpoint để điều tra.

Với Kafka, không reset offset về earliest một cách tùy tiện: có thể xử lý lại lượng lớn message và lặp side effect. Nếu Candidate dùng group riêng để shadow, offset của Stable không bị thay đổi bởi group đó; có thể dừng shadow group mà không phải sửa offset Stable.

Với RabbitMQ, nếu message đã được ack ở queue chính thì không thể đơn giản “đưa lại” bằng cách scale consumer cũ. Cần có cơ chế retry/replay hoặc lưu trữ message phù hợp. Với SQS, message đã bị delete không tự quay lại; cần DLQ, event archive hoặc nguồn phát lại nếu yêu cầu replay.

Rollback code không đảo ngược dữ liệu hoặc event mà Candidate đã phát. Nếu Candidate đã phát event mới, consumer cũ phải tương thích với event đó hoặc cần adapter/compensation. Không phát đồng thời cùng một business event từ Stable và Candidate nếu không có deduplication.

## 15. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách phòng tránh |
|---|---|---|
| Thêm version mới vào cùng Kafka group và nghĩ weight được chia theo message | Partition được phân công theo rebalance, không phải tỷ lệ request tùy ý | Hiểu partition assignment và dùng scope có thể kiểm soát |
| Tạo group Kafka mới rồi để ghi production | Hai group xử lý cùng stream và tạo side effect trùng | Shadow sandbox hoặc chuyển ownership có điều phối |
| Thêm worker mới vào cùng RabbitMQ/SQS queue để shadow | Worker cạnh tranh message, Stable không còn nhận message đó | Dùng queue/subscription riêng để fan-out |
| Chia message type nhưng bỏ qua workflow dependency | Event sau đến consumer không có state cần thiết | Giữ aggregate/order scope hoặc route cả chuỗi |
| Chọn 10% partition và giả định 10% tải | Partition skew làm tải lệch | Đo message count, bytes và processing cost |
| Commit offset trước side effect | Crash có thể làm mất nghiệp vụ | Commit sau xử lý hoặc dùng transaction phù hợp |
| Ack/delete trước khi ghi dữ liệu | Message bị mất khỏi queue nhưng nghiệp vụ chưa hoàn tất | Atomic DB transaction/inbox/outbox và ack sau commit |
| Retry vô hạn poison message | Backlog và chi phí tăng | Retry limit, backoff và DLQ |
| Không kiểm tra schema compatibility | Consumer mới hoặc cũ không đọc được event | Contract test và rollout producer/consumer theo thứ tự |
| Rollback mà reset offset tùy tiện | Duplicate hoặc bỏ sót message | Lưu checkpoint và lập kế hoạch ownership/offset |

## 16. Bài thực hành: chọn scope cho consumer xử lý đơn hàng

Thực hiện trong lab hoặc staging với broker thử nghiệm. Dùng một luồng đơn hàng gồm OrderCreated, OrderPaid, InvoiceRequested và ShipmentRequested. Không kết nối Candidate đến hệ thống thanh toán, email hoặc webhook production.

**Bước 1 – Khảo sát broker**

- Ghi broker type và version.
- Liệt kê topic/queue/exchange, partition và routing key.
- Xác định consumer group, ack/offset và retry/DLQ.
- Ghi ordering key và schema version.

**Bước 2 – Thử consumer group scope**

- Tạo Candidate group hoặc queue/subscription riêng.
- Xác định start offset/time.
- Đọc cùng tập message với Stable.
- Ghi output vào sandbox.
- So sánh business result và processing latency.
- Xác nhận Candidate không tạo side effect production.

**Bước 3 – Thử message-type scope**

- Chọn InvoiceRequested làm loại thử nghiệm.
- Route hoặc filter loại message này đến Candidate.
- Xác minh các event liên quan vẫn có state cần thiết.
- Theo dõi schema rejection, retry và DLQ.

**Bước 4 – Thử partition scope**

- Chọn partition hoặc key cohort cụ thể.
- Xác minh ordering trong partition.
- Đo message count, bytes, lag và processing time.
- Tạo một hot partition trong lab và quan sát tải lệch.
- Xác minh không có hai owner cùng xử lý side effect production.

**Bước 5 – Mô phỏng lỗi**

- Cho Candidate xử lý chậm hoặc crash trước commit/ack.
- Quan sát redelivery, duplicate và offset.
- Kiểm tra idempotency marker.
- Đưa message lỗi vào DLQ theo policy.

**Bước 6 – Rollback**

- Pause Candidate.
- Chuyển ownership về Stable theo scope đã chọn.
- Xác minh offset/ack và message đang in-flight.
- So sánh số message nhận, hoàn tất, retry và DLQ.
- Kiểm tra không thiếu hoặc lặp business operation.

### Phiếu ghi nhận

| Nội dung | Kết quả cần ghi |
|---|---|
| Broker | Kafka, RabbitMQ, SQS hoặc hệ thống khác |
| Scope | Consumer group / Message type / Partition |
| Routing | Group ID, topic/queue, routing key hoặc partition set |
| Ordering | Key, partition, MessageGroupId và invariant |
| Offset/ack | Commit, ack, visibility timeout và checkpoint |
| Candidate | Version, release ID và image digest |
| Isolation | DB, output topic, API và side effect |
| Throughput | Messages/s, bytes/s và processing duration |
| Backlog | Lag, oldest age, retry và DLQ |
| Rollback | Ownership, offset/ack và kết quả |
| Kết luận | Pass / Fail / Inconclusive và rủi ro còn lại |

## 17. Tiêu chí hoàn thành

Một consumer rollout có phạm vi thử nghiệm phù hợp khi nhóm vận hành chứng minh được:

- Semantics của broker và consumer group/queue/subscription đã được xác định.
- Đơn vị thử nghiệm phù hợp với ranh giới nghiệp vụ và thứ tự message.
- Consumer group, message type hoặc partition được chọn có lý do và blast radius rõ.
- Shadow consumption được tách khỏi production side effect.
- Production canary có ownership rõ ràng, không để hai version cùng xử lý một message ngoài thiết kế.
- Offset, ack, visibility timeout, retry và DLQ được quản lý.
- Idempotency bảo vệ side effect khi message được giao lại.
- Ordering key và schema compatibility được kiểm chứng.
- Lag, throughput, latency, error, retry và DLQ được quan sát theo đúng scope.
- Rollback có thể khôi phục ownership mà không reset offset tùy tiện hoặc làm mất message.
- Có bằng chứng cho quyết định tiếp tục, giữ nguyên hoặc rollback.

Chọn phạm vi thử nghiệm cho consumer là quyết định về ownership và tính nhất quán dữ liệu, không chỉ là chia một tỷ lệ lưu lượng. Consumer group giúp cô lập subscriber, message type giới hạn một lớp nghiệp vụ, còn partition giữ các luồng có thứ tự. Khi semantics broker, offset/ack, side effect và ordering được hiểu rõ, nhóm vận hành mới có thể mở rộng từng bước và rollback mà không làm mất hoặc xử lý trùng thông điệp.
