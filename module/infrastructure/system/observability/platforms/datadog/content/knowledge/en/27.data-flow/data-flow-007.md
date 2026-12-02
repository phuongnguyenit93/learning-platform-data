# Liên kết Kafka, RabbitMQ, SQS với ứng dụng và đội sở hữu

Một cảnh báo “hàng đợi tăng” chỉ hữu ích khi người trực biết hàng đợi nào, ứng dụng nào đang gửi hoặc nhận, đội nào chịu trách nhiệm và cần mở dữ liệu gì để điều tra. Nếu chỉ có tên queue mà thiếu tài khoản, cluster, môi trường hoặc consumer group, người xử lý có thể xem nhầm hệ thống hoặc chuyển sự cố qua nhiều đội.

Bài học thuộc chương Luồng dữ liệu của module Datadog. Mục tiêu là xây dựng đường liên kết có thể sử dụng khi vận hành: từ metrics của Kafka, RabbitMQ hoặc SQS đến ứng dụng, logs, APM traces, tài liệu vận hành và đội sở hữu. Bài sử dụng một pipeline giả định; tên dịch vụ, tài nguyên, đội và URL minh họa cần được thay bằng giá trị thực khi thực hành.

## 1. Kết quả cần đạt: từ triệu chứng đến người có thể xử lý

Xét luồng xử lý giao hàng:

```mermaid
flowchart LR
    A[orders-api] --> K[Kafka: orders.created]
    K --> B[order-router]
    B --> X[RabbitMQ exchange: orders.events]
    X --> Q[RabbitMQ queue: shipping.jobs]
    Q --> C[shipping-worker]
    C --> S[SQS: mail-dispatch-lab]
    S --> D[mail-worker]
```

Trong sơ đồ này, ứng dụng `order-router` là cầu nối Kafka và RabbitMQ; `shipping-worker` là cầu nối RabbitMQ và SQS. Không có đường chuyển tiếp tự phát giữa các công nghệ: ứng dụng hoặc connector thực hiện việc đọc, biến đổi và phát tiếp dữ liệu.

Khi `shipping.jobs` tăng backlog, người trực nên trả lời được:

1. Queue nằm trong cluster và virtual host nào?
2. Dịch vụ nào đang publish vào exchange dẫn đến queue?
3. Dịch vụ nào tiêu thụ queue, và có còn chạy không?
4. Queue tăng vì lượng vào tăng, xử lý chậm hay lỗi hệ thống đích?
5. Đội sở hữu consumer, hợp đồng dữ liệu và hạ tầng là ai?
6. Runbook, repository, dashboard và tuyến trực nào liên quan?

Một liên kết hoàn chỉnh không chỉ là đường kẻ trên bản đồ. Nó gồm định danh đúng, bằng chứng quan hệ thực tế và thông tin trách nhiệm được duy trì.

Datadog Data Streams Monitoring (DSM) hỗ trợ quan sát topology của producer, consumer và queue, đồng thời chuyển sang dữ liệu ứng dụng liên quan. Catalog bổ sung bối cảnh sở hữu và liên hệ cho các thành phần được khai báo. Hai nguồn dữ liệu này phục vụ hai nhu cầu khác nhau và cần được đối chiếu. [Tổng quan Data Streams Monitoring](https://docs.datadoghq.com/data_streams/), [Datadog Catalog](https://docs.datadoghq.com/internal_developer_portal/software_catalog/).

## 2. Tách ba lớp liên kết để tránh nhầm lẫn

| Lớp | Ví dụ | Bằng chứng phù hợp | Điều không tự suy ra |
| --- | --- | --- | --- |
| Tài nguyên vận hành | Topic Kafka trong cluster cụ thể; queue RabbitMQ trong vhost; SQS ARN | Broker/cloud integration, cấu hình triển khai, định danh tài nguyên | Ứng dụng nào thực sự đang sử dụng |
| Luồng thực tế | `orders-api` publish, `order-router` consume | DSM, instrumentation client, logs/traces và quan sát hoạt động | Đội sở hữu chính thức hoặc cam kết hỗ trợ |
| Trách nhiệm | `shipping-worker` thuộc đội fulfillment | Catalog, Datadog Teams, runbook và quy trình trực | Quyền truy cập hạ tầng hoặc cấu hình gửi cảnh báo |

Ba lớp có thể chưa đầy đủ cùng lúc. Một queue có metrics nhưng thiếu consumer đã instrument. Một service có owner trong Catalog nhưng không phát dữ liệu ở cửa sổ đang xem. Một sơ đồ tài liệu có quan hệ đúng về thiết kế nhưng chưa chứng minh ứng dụng đang dùng nó trong production.

Khi báo cáo sự cố, nên nói rõ nguồn kết luận:

- “Quan sát thấy service publish vào topic trong 30 phút gần nhất.”
- “Quan hệ này được khai báo trong Catalog, chưa có telemetry xác nhận.”
- “Đội fulfillment là owner của service theo metadata hiện hành.”
- “Chưa xác định owner nghiệp vụ của queue; đã có owner hạ tầng.”

Các câu này giữ được mức tin cậy của bằng chứng và cho biết phần cần bổ sung.

## 3. Lập bảng định danh trước khi gắn owner

### 3.1. Một tên ngắn hiếm khi đủ

| Công nghệ | Khóa định danh cần lưu trong ví dụ | Chiều bổ sung để điều tra |
| --- | --- | --- |
| Kafka | Môi trường, cluster, topic | Consumer group, partition, service, vai trò produce/consume |
| RabbitMQ | Môi trường, cluster, vhost, queue hoặc exchange | Binding/routing, consumer service, node/connection khi cần |
| Amazon SQS | AWS account, region, queue ARN hoặc URL | Tên queue, loại queue, DLQ, producer/consumer service |

SQS quy định tên queue duy nhất trong phạm vi tài khoản và region; queue URL xác định queue dùng trong các thao tác API. Vì vậy, chỉ dùng tên `mail-dispatch` có thể trộn các queue ở nhiều tài khoản hoặc region. [Amazon SQS: Queue and message identifiers](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/sqs-queue-message-identifiers.html).

Với RabbitMQ, exchange thuộc một virtual host và chuyển bản tin theo cơ chế routing/binding. Ghi mỗi tên queue mà bỏ vhost hoặc đường routing có thể làm mất bối cảnh producer. [RabbitMQ: Exchanges](https://www.rabbitmq.com/docs/exchanges).

Ví dụ bảng kiểm kê của lab:

| Tài nguyên | Định danh trong lab | Ứng dụng liên quan |
| --- | --- | --- |
| Kafka topic | Cluster `commerce-lab`, topic `orders.created` | `orders-api`, `order-router` |
| Kafka consumer group | Cluster trên, group `shipping-router` | `order-router` |
| RabbitMQ exchange | Cluster `delivery-lab`, vhost `/commerce`, exchange `orders.events` | `order-router` |
| RabbitMQ queue | Cluster trên, vhost trên, queue `shipping.jobs` | `shipping-worker` |
| SQS queue | `arn:aws:sqs:ap-southeast-1:111122223333:mail-dispatch-lab` | `shipping-worker`, `mail-worker` |

ARN và các định danh trên là dữ liệu giả định. Trong hệ thống thật, lấy định danh từ nguồn quản lý tài nguyên đã được xác nhận, tránh gõ lại từ trí nhớ.

### 3.2. Phân biệt tên ứng dụng với định danh client

Một service có thể chạy nhiều replica, mở nhiều connection hoặc dùng nhiều client ID. Ngược lại, một tiến trình có thể consume nhiều topic hoặc publish nhiều queue.

Không đồng nhất các giá trị sau:

```text
service name
consumer group
client ID
pod name
connection name
queue name
team handle
```

Ví dụ:

```text
Service:        order-router
Consumer group: shipping-router
Pod:            order-router-7f9c8b6d5-x2abc
Team:           commerce
```

Pod đổi sau deploy nhưng danh tính service vẫn ổn định. Consumer group có thể giữ nguyên để tiếp tục cùng nghĩa vụ đọc. Đội sở hữu được quản lý bằng metadata, không nên suy bằng cách cắt chuỗi từ tên pod.

Một bảng ánh xạ nhỏ nhưng chính xác hữu ích hơn việc gắn mọi đối tượng cùng tên “orders” rồi coi chúng đã được liên kết.

## 4. Chuẩn hóa danh tính ứng dụng qua metrics, logs và traces

Unified Service Tagging của Datadog sử dụng `env`, `service` và `version` để tạo bối cảnh nhất quán giữa các loại telemetry. Đối với ứng dụng dùng Datadog tracer, các biến thường dùng là `DD_ENV`, `DD_SERVICE` và `DD_VERSION`; cách cấu hình phụ thuộc môi trường chạy. [Unified Service Tagging](https://docs.datadoghq.com/getting_started/tagging/unified_service_tagging/).

Ví dụ cho `shipping-worker`:

```text
DD_ENV=lab
DD_SERVICE=shipping-worker
DD_VERSION=lab-2026-11-29
```

Các nguyên tắc đặt tên trong bài thực hành:

- Giữ tên service phản ánh đơn vị ứng dụng, chẳng hạn `shipping-worker`.
- Tách môi trường bằng `env` thay vì đặt mọi service thành các tên tùy hứng.
- Dùng `version` để đối chiếu thay đổi mã giữa các lần triển khai.
- Giữ tên service trong Catalog khớp danh tính telemetry của ứng dụng cần gắn.
- Không đặt mọi worker thành `kafka`, `rabbitmq` hoặc `sqs`; đó là công nghệ phụ thuộc, không đủ để phân biệt ứng dụng.

Nếu dùng Kubernetes, đặt nhãn chuẩn ở workload và pod template theo hướng dẫn Unified Service Tagging; chỉ đặt biến trong container Agent không bảo đảm ứng dụng đã có cùng danh tính. [Cấu hình tag trong Kubernetes](https://docs.datadoghq.com/getting_started/tagging/unified_service_tagging/).

### 4.1. Tag tài nguyên và tag ứng dụng có vai trò khác nhau

Các tag tùy quy ước có thể gồm:

```text
team:fulfillment
pipeline:order-delivery
messaging_cluster:delivery-lab
domain:commerce
```

Đây là ví dụ quy ước của tổ chức, không phải bộ tag được mọi integration tự sinh. Cần kiểm tra nơi phát tag và những metric nào thực sự nhận nó.

Không gắn `service:shipping-worker` cho toàn bộ metric của một RabbitMQ cluster có nhiều ứng dụng dùng chung. Cách đó có thể làm mọi lỗi hạ tầng trông như thuộc về một worker. Hãy giữ danh tính hạ tầng riêng, rồi liên kết đến các service sử dụng bằng định danh tài nguyên và quan hệ quan sát được.

Tương tự, tag `team:fulfillment` trong một log chỉ là metadata của log đó. Nó không tự tạo một Datadog Team, cập nhật owner trong Catalog hoặc thiết lập người nhận của tất cả monitor.

### 4.2. Catalog metadata không thay thế cấu hình telemetry

Một entity có `metadata.owner: fulfillment` không có nghĩa mọi metrics của ứng dụng tự được thêm tag `team:fulfillment`. Cần quản lý cả hai đầu:

```text
Cấu hình ứng dụng/Agent/cloud tags → danh tính và tag telemetry
Catalog definition                → metadata và quan hệ được khai báo
Teams                             → nhóm người và thông tin liên hệ
Monitor routing                   → người nhận thông báo
```

Kiểm tra từng liên kết bằng dữ liệu thật. Nếu bộ lọc team thấy service trong Catalog nhưng không thấy log, đừng kết luận hệ thống thiếu logs trước khi kiểm tra tag và query.

## 5. Liên kết Kafka với producer, consumer và owner

### 5.1. Thu metrics và quan sát quan hệ là hai bước

Kafka Consumer integration thu offset và lag theo consumer group; việc này cung cấp tiến triển đọc nhưng không thay thế toàn bộ instrumentation ứng dụng. Cần biết service nào sử dụng group và topic nào thuộc phạm vi. [Kafka Consumer integration](https://docs.datadoghq.com/integrations/kafka-consumer/).

Đối với lab:

```text
orders-api
  produce → commerce-lab / orders.created

order-router
  consume → commerce-lab / orders.created
  group   → shipping-router
```

Sau khi có dữ liệu, xác nhận cùng cluster, topic và group trong biểu đồ lag. Nếu tên group tình cờ giống tên service, vẫn lưu ánh xạ đó theo cấu hình triển khai; không biến sự giống tên thành quy tắc toàn hệ thống.

Có thể nhiều group đọc cùng topic:

| Group | Service | Owner ứng dụng | Ý nghĩa |
| --- | --- | --- | --- |
| `shipping-router` | `order-router` | commerce | Chuyển đơn hàng sang xử lý giao hàng |
| `sales-reporting` | `report-worker` | analytics | Cập nhật báo cáo |
| `fraud-screening` | `risk-worker` | risk | Kiểm tra rủi ro |

Một cảnh báo lag của `sales-reporting` nên bắt đầu ở đội analytics. Đội quản trị broker vẫn có vai trò khi bằng chứng cho thấy lỗi nền tảng chung. Cùng topic không đồng nghĩa cùng trách nhiệm xử lý cho mọi group.

### 5.2. Dùng DSM hoặc Kafka Console khi phù hợp

DSM instrument client produce/consume để quan sát luồng dữ liệu. Với Kafka, context được truyền qua header và khả năng hỗ trợ phụ thuộc SDK/thư viện. Kiểm tra ma trận thực tế trước khi kỳ vọng topology và metrics đầy đủ. [DSM cho Kafka](https://docs.datadoghq.com/data_streams/setup/technologies/kafka/).

Kafka Console có phần Producers và Consumers trên từng topic; thông tin service có thể hiển thị owner, repository, người trực và kênh liên hệ lấy từ Catalog. Đây là một đường đi hữu ích từ topic có vấn đề đến đội ứng dụng. [Kafka Console](https://docs.datadoghq.com/data_streams/kafka/).

Một lần kiểm chứng liên kết nên đi theo thứ tự:

1. Mở đúng cluster/topic.
2. Chọn thời gian có lưu lượng đã biết.
3. Xác nhận service producer và consumer phù hợp.
4. Đối chiếu group trong metrics với cấu hình của consumer.
5. Mở service tương ứng trong Catalog.
6. Kiểm tra owner và runbook.
7. Mở logs/traces ở cùng khoảng thời gian để điều tra.

Nếu một service chưa xuất hiện, kiểm tra instrumentation trước khi sửa metadata owner. Owner đúng không sinh ra một hoạt động consume chưa được quan sát.

### 5.3. Tách quyền quan sát khỏi thao tác dữ liệu

Quan sát offset, metrics và metadata khác với đọc payload, tạo hoặc xóa topic. Không mở thêm quyền thao tác chỉ để làm đường liên kết owner hoạt động. Kafka Console có các khả năng quản lý riêng; áp dụng đúng yêu cầu và quyền cho phần sử dụng. [Thiết lập Kafka Console](https://docs.datadoghq.com/data_streams/kafka/setup/).

Trong lab của bài học, chỉ cần xác nhận topic, service và owner. Không cần đọc toàn bộ bản tin hoặc thực hiện reset offset để chứng minh đã liên kết thành công.

## 6. Liên kết RabbitMQ theo exchange, queue và virtual host

### 6.1. Producer publish vào exchange, consumer nhận từ queue

Trong AMQP 0-9-1, exchange định tuyến bản tin theo loại exchange và binding. Vì thế, khi tìm producer của queue, có thể cần đi qua exchange và quy tắc routing thay vì tìm ứng dụng gọi trực tiếp tên queue. [RabbitMQ: Exchanges](https://www.rabbitmq.com/docs/exchanges).

Ví dụ lab:

```text
Publisher service: order-router
Cluster:           delivery-lab
Virtual host:      /commerce
Exchange:          orders.events
Routing key:       order.ship

Binding đích:      shipping.jobs
Consumer service:  shipping-worker
```

Nếu queue không nhận bản tin, các câu hỏi gồm: ứng dụng còn publish không, exchange/vhost có đúng không, binding có khớp không và có lỗi publish không? Chỉ nhìn số consumer của queue chưa đủ để kiểm tra đường producer.

Nếu một exchange fanout phát sang nhiều queue, cần giữ từng nhánh và owner riêng. Độ trễ của nhánh gửi báo cáo không nhất thiết đại diện cho nhánh xử lý giao hàng.

### 6.2. Bổ sung metric queue chi tiết khi cần

Datadog RabbitMQ integration hỗ trợ thu metrics qua Prometheus plugin hoặc Management plugin. Tập metric và cấu hình phụ thuộc phương thức được chọn; kiểm tra nguồn và tag trước khi ghép với dữ liệu ứng dụng. [RabbitMQ integration](https://docs.datadoghq.com/integrations/rabbitmq/).

Ví dụ cấu hình Prometheus cho lab đã bật và cấp đường truy cập endpoint:

```yaml
# conf.d/rabbitmq.d/conf.yaml
init_config: {}

instances:
  - prometheus_plugin:
      url: http://rabbitmq-1.lab.internal:15692
      unaggregated_endpoint: detailed?family=queue_coarse_metrics&family=queue_consumer_count&family=channel_exchange_metrics&family=channel_queue_exchange_metrics&family=node_coarse_metrics
    tags:
      - env:lab
      - messaging_cluster:delivery-lab
```

Datadog đề xuất các family này cho việc hiển thị chi tiết queue/exchange với DSM. Đây là mẫu lab, không thay thế cấu hình TLS, xác thực hoặc giới hạn mạng của môi trường thực. [DSM cho RabbitMQ](https://docs.datadoghq.com/data_streams/setup/technologies/rabbitmq/).

Khi thu thập, chỉ mở phạm vi cần thiết. Một endpoint chi tiết có thể tạo nhiều dữ liệu hơn endpoint tổng hợp; cần theo dõi tài nguyên collector và số series sau khi bật.

### 6.3. Đọc ready, unacknowledged và consumer trong bối cảnh ứng dụng

| Quan sát | Giả thuyết ban đầu | Liên kết cần mở |
| --- | --- | --- |
| Queue có dữ liệu chờ, không có consumer mong đợi | Worker không hoạt động hoặc kết nối sai đích | Service, deployment, lỗi kết nối và owner |
| Dữ liệu chưa ack tăng | Consumer nhận dữ liệu nhưng chưa hoàn tất/ack | Trace/log xử lý, downstream và chính sách ack |
| Một nhánh không nhận dữ liệu sau deploy router | Routing hoặc nội dung publish thay đổi | Producer service, exchange/binding và thay đổi phiên bản |
| Nhiều queue cùng bị ảnh hưởng, node có lỗi | Khả năng nền tảng chung | Đội messaging platform và metrics node |

RabbitMQ phân biệt hoạt động nhận dữ liệu với acknowledgement; cách consumer xử lý và giới hạn delivery ảnh hưởng ý nghĩa số liệu. Đừng dùng một connection name làm bằng chứng duy nhất về owner của mọi tác vụ. [RabbitMQ: Consumers](https://www.rabbitmq.com/docs/consumers).

Để điều tra đúng, gắn tên service ứng dụng bằng instrumentation hoặc metadata có kiểm soát, rồi đối chiếu với vhost và queue thực tế. Trên broker dùng chung, tên người dùng kết nối có thể là tài khoản kỹ thuật chung, không phải tên đội nghiệp vụ.

## 7. Liên kết Amazon SQS theo tài khoản, region và queue

### 7.1. Cloud integration cung cấp góc nhìn tài nguyên

Tích hợp Amazon SQS của Datadog sử dụng AWS integration và cần bật SQS trong phạm vi thu metric. Quyền đọc tag tài nguyên cũng cần được cấu hình để lấy custom tags của queue. [Amazon SQS integration](https://docs.datadoghq.com/integrations/amazon_sqs/).

Queue có thể mang các tag AWS do tổ chức quản lý, ví dụ:

```text
env=lab
team=engagement
pipeline=order-delivery
```

AWS hỗ trợ tag để nhận diện mục đích, môi trường và owner của SQS queue. Khi đưa sang Datadog, kiểm tra dữ liệu tag đã được thu và giá trị có khớp quy ước hay không. [Amazon SQS queue tags](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/sqs-queue-tags.html).

Tag tài nguyên mô tả queue. Nó không chứng minh mọi service cùng đội đó đang sử dụng queue, cũng không suy ra danh tính producer từ một metric tổng hợp.

Ví dụ:

```text
Queue:    mail-dispatch-lab
Account:  111122223333
Region:   ap-southeast-1
Producer: shipping-worker
Consumer: mail-worker
Owner:    engagement
```

Trong ví dụ này, producer thuộc đội fulfillment nhưng queue và consumer thuộc engagement. Nếu đặt mọi queue tag theo đội của producer, trách nhiệm của đội xử lý email sẽ bị che khuất.

### 7.2. Metrics SQS không phải danh sách ứng dụng

Các metric như số bản tin visible, not visible và tuổi bản tin cũ nhất mô tả trạng thái queue. Nhiều giá trị SQS mang tính xấp xỉ; chúng không tự liệt kê service đang gửi/nhận hay chứng minh công việc nghiệp vụ đã thành công. [CloudWatch metrics cho SQS](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/sqs-available-cloudwatch-metrics.html).

Để liên kết đến ứng dụng:

1. Đối chiếu queue ARN/URL trong cấu hình triển khai với queue đang có metrics.
2. Instrument SDK client hoặc đường xử lý được hỗ trợ.
3. Kiểm tra service producer và consumer trong DSM/traces.
4. Lưu owner, runbook và nghĩa vụ xử lý DLQ trong Catalog hoặc nguồn quản lý metadata.
5. Xác minh người trực đi từ queue đến đúng service được.

Một IAM role có quyền `SendMessage` là bằng chứng quyền, chưa chứng minh ứng dụng thực sự gửi trong khoảng thời gian đang xem. Cấu hình có endpoint cũng chưa chứng minh code path đó đang được chạy.

### 7.3. Context SQS và DLQ cần có chủ đích

DSM dùng một message attribute để truyền context qua SQS. Tài liệu hiện yêu cầu dành chỗ trong giới hạn attribute của bản tin; kiểm tra tương thích SDK và đường Lambda riêng nếu có. [DSM cho SQS](https://docs.datadoghq.com/data_streams/setup/technologies/sqs/).

Khi một bridge đọc RabbitMQ rồi phát sang SQS, việc tạo bản tin mới cần giữ liên kết context theo instrumentation được hỗ trợ. Không mặc định sao chép payload là đã truyền đầy đủ thông tin luồng.

DLQ cần được ghi như một tài nguyên có trách nhiệm xử lý cụ thể:

| Câu hỏi | Ví dụ trả lời của lab |
| --- | --- |
| Queue nguồn nào có thể chuyển sang DLQ? | `mail-dispatch-lab` |
| Đội nhận cảnh báo DLQ? | engagement |
| Ai quyết định replay? | Owner ứng dụng sau khi phân loại lỗi |
| Đội hạ tầng hỗ trợ gì? | Quyền, cấu hình tài nguyên và thu thập metrics |
| Kết quả cần kiểm chứng sau replay? | Không còn lỗi cũ và không tạo kết quả trùng ngoài chính sách |

Đừng chuyển toàn bộ trách nhiệm DLQ cho đội cloud chỉ vì tài nguyên chạy trên AWS. Nguyên nhân có thể là nội dung dữ liệu hoặc logic consumer.

## 8. Bật DSM cho các service trong luồng

### 8.1. Chọn phiên bản theo ngôn ngữ và thư viện

Trước khi triển khai, lập ma trận nhỏ:

| Service | Vai trò | Thư viện messaging | Cần kiểm tra |
| --- | --- | --- | --- |
| `orders-api` | Kafka producer | Kafka client thực tế | Hỗ trợ produce và context |
| `order-router` | Kafka consumer, RabbitMQ producer | Hai thư viện client | Cả hai đầu và xử lý giữa chúng |
| `shipping-worker` | RabbitMQ consumer, SQS producer | AMQP và AWS SDK | Quan hệ consume→produce |
| `mail-worker` | SQS consumer | AWS SDK hoặc runtime Lambda | Đường xử lý được hỗ trợ |

Một service có nhiều công nghệ phải đáp ứng yêu cầu của từng thư viện. “Ứng dụng dùng Java” hoặc “đã thấy APM” chưa đủ để kết luận mọi đường messaging đều được tự động instrument.

Ví dụ một dịch vụ Java chạy thường trực trong lab, đã có Agent khả dụng và tracer tương thích:

```bash
export DD_ENV=lab
export DD_SERVICE=order-router
export DD_VERSION=lab-01
export DD_DATA_STREAMS_ENABLED=true
export DD_TRACE_REMOVE_INTEGRATION_SERVICE_NAMES_ENABLED=true

java -javaagent:/opt/datadog/dd-java-agent.jar -jar order-router.jar
```

Lặp lại với danh tính riêng cho các service còn lại. Tài liệu DSM cho Java mô tả hai cờ bật DSM và ma trận thư viện; kiểm tra phiên bản thực tế trước khi áp dụng. [Thiết lập DSM cho Java](https://docs.datadoghq.com/data_streams/setup/language/java/).

Không chép mẫu chạy JVM này vào Lambda hoặc runtime khác rồi kỳ vọng tương đương. Dùng hướng dẫn đúng môi trường; việc hỗ trợ producer/consumer trong tiến trình thường trực không tự bao hàm mọi đường serverless.

### 8.2. Context phải đi qua cầu nối

Đối với `order-router`, cần kiểm tra:

```text
Kafka consume
    → context xử lý của order-router
    → RabbitMQ produce
```

Nếu ứng dụng chuyển công việc sang một thread pool hoặc lưu vào bảng trung gian rồi một tiến trình khác phát tiếp, quan hệ tự động có thể thiếu. Khi đó cần kiểm tra hỗ trợ của framework và manual instrumentation nếu được yêu cầu; không tự đặt một trace ID mới rồi gọi đó là cùng một pathway.

DSM có thể hiển thị đường đi không đầy đủ khi một phía chưa được instrument; phạm vi `partial_edge` khác với đường đầy đủ. Vì thế, một cạnh có mặt trên topology không đồng nghĩa đã đo được toàn bộ chuỗi đến kết quả cuối. [DSM metrics và pathway tags](https://docs.datadoghq.com/data_streams/metrics_and_tags/).

Một APM trace riêng lẻ cũng không phải bản ghi kiểm toán mọi bản tin. Khi thiếu trace, tiếp tục đối chiếu metrics, logs và dữ liệu nghiệp vụ; cần biết chính sách thu thập và lưu giữ đang áp dụng.

### 8.3. Xác minh bằng hoạt động có kiểm soát

Tạo một ít dữ liệu thử hợp lệ trong lab, rồi kiểm tra mỗi chặng:

| Chặng | Bằng chứng tối thiểu |
| --- | --- |
| API → Kafka | Producer service đúng, topic/cluster đúng, lưu lượng xuất hiện |
| Kafka → router | Consumer service và group đúng, có hoạt động xử lý |
| Router → RabbitMQ | Exchange/vhost đúng, nhánh đích nhận bản tin |
| RabbitMQ → worker | Queue đúng, consumer xử lý và tạo kết quả |
| Worker → SQS | Account/region/queue đúng, có send hoạt động |
| SQS → mail worker | Consumer nhận và hoàn tất theo tiêu chí lab |

Nếu đoạn nào thiếu, ghi rõ đoạn thiếu thay vì vẽ thêm cạnh cho sơ đồ trông hoàn chỉnh. Dữ liệu thực nghiệm phải là căn cứ cho quan hệ “đang hoạt động”.

## 9. Khai báo ownership trong Catalog

### 9.1. Chọn đội theo trách nhiệm có thể thực hiện

Trong ví dụ:

| Thành phần | Owner ứng dụng/dữ liệu | Đội hỗ trợ nền tảng |
| --- | --- | --- |
| `orders-api`, hợp đồng sự kiện đơn hàng | commerce | application-platform |
| `order-router` | commerce | application-platform |
| Kafka cluster | streaming-platform | cloud-platform |
| RabbitMQ queue `shipping.jobs`, `shipping-worker` | fulfillment | messaging-platform |
| SQS `mail-dispatch-lab`, `mail-worker` | engagement | cloud-platform |

Owner là đội có trách nhiệm quyết định và phối hợp xử lý cho phạm vi đó. Đội nền tảng không thay thế owner logic nghiệp vụ; owner ứng dụng cũng không phải người duy nhất chịu trách nhiệm cho mọi lỗi phần cứng hoặc quyền cloud.

Datadog khuyến nghị liên kết entity với Teams đã tồn tại, dùng một owner chính và thêm owner bổ sung khi cần. Team handle trong metadata phải khớp nhóm thực. [Định nghĩa ownership cho Catalog](https://docs.datadoghq.com/internal_developer_portal/catalog/set_up/ownership/).

### 9.2. Ví dụ Catalog v3 cho service và queue

Catalog v3 hỗ trợ các entity như service, queue và system cùng quan hệ khai báo. Mẫu dưới dùng schema v3; không trộn các field v2 như `dd-service` và `schema-version` vào cùng một definition. Kiểm tra khả năng hỗ trợ schema trên Datadog site đang dùng. [Catalog Entity Model](https://docs.datadoghq.com/internal_developer_portal/catalog/entity_model/).

Ví dụ tài liệu định nghĩa, minh họa để người học nhập vào luồng quản lý metadata đã chọn:

```yaml
apiVersion: v3
kind: service
metadata:
  name: shipping-worker
  description: Xu ly giao hang va phat yeu cau thong bao
  owner: fulfillment
  additionalOwners:
    - name: application-platform
      type: operator
  links:
    - name: Runbook shipping worker
      type: runbook
      url: https://runbooks.example.com/shipping-worker
    - name: Source repository
      type: repo
      url: https://git.example.com/fulfillment/shipping-worker
spec:
  lifecycle: production
  languages:
    - java
  dependsOn:
    - queue:shipping-jobs-delivery
    - queue:mail-dispatch-sqs
---
apiVersion: v3
kind: queue
metadata:
  name: shipping-jobs-delivery
  description: RabbitMQ shipping.jobs trong delivery-lab va vhost /commerce
  owner: fulfillment
  additionalOwners:
    - name: messaging-platform
      type: operator
spec:
  type: rabbitmq
---
apiVersion: v3
kind: queue
metadata:
  name: mail-dispatch-sqs
  description: SQS mail-dispatch-lab trong tai khoan va region cua lab
  owner: engagement
  additionalOwners:
    - name: cloud-platform
      type: operator
spec:
  type: sqs
```

Các đội và URL trên là ví dụ; không phải liên hệ có thật. Mẫu metadata dùng `owner`, `additionalOwners` và `links` theo schema; `dependsOn` tham chiếu entity mà service phụ thuộc. [Schema metadata](https://raw.githubusercontent.com/DataDog/schema/main/service-catalog/v3/metadata.schema.json), [Schema service](https://raw.githubusercontent.com/DataDog/schema/main/service-catalog/v3/service.schema.json), [Schema queue](https://raw.githubusercontent.com/DataDog/schema/main/service-catalog/v3/queue.schema.json).

Trong ví dụ, `shipping-worker` phụ thuộc cả queue đầu vào và queue đầu ra. `dependsOn` biểu thị quan hệ phụ thuộc, không phải mũi tên chiều bản tin. Vai trò produce/consume vẫn phải đọc từ telemetry hoặc tài liệu quan hệ được mô tả rõ.

Tên entity `shipping-jobs-delivery` là định danh logic trong Catalog, còn `shipping.jobs` là tên tài nguyên RabbitMQ. Việc khai báo tên logic không tự tạo cơ chế ghép với mọi metric của queue. Cần giữ đường liên kết đến định danh thật và kiểm chứng khả năng association của sản phẩm đang dùng.

### 9.3. Tạo và quản lý metadata từ một nguồn rõ ràng

Có thể tạo entity qua UI hoặc quản lý definition qua tích hợp mã nguồn/API thích hợp. Khi dùng v3, chọn luồng và API dành cho Catalog tương ứng; không lấy ví dụ API v2 rồi gửi nguyên cấu trúc v3. [Tạo Catalog entities](https://docs.datadoghq.com/internal_developer_portal/software_catalog/set_up/create_entities/).

Một cách tổ chức thực hành:

1. Xác nhận các Datadog Teams đã tồn tại.
2. Tạo definition đúng schema.
3. Nhập bằng nguồn quản lý đã được chọn.
4. Mở entity, kiểm tra cảnh báo validation nếu có.
5. Đối chiếu tên service với dữ liệu APM.
6. Kiểm tra owner, liên hệ, repository và runbook.
7. Kiểm tra quan hệ queue đã khai báo và quan hệ runtime.

Nếu metadata được quản lý từ repository, cập nhật theo nguồn đó để tránh lần đồng bộ sau ghi đè thay đổi UI. Đừng để hai hệ thống cùng cập nhật một entity mà không có quy tắc nguồn ưu tiên.

### 9.4. Metadata tùy biến không tự tạo tính năng liên kết

Khi tổ chức cần lưu resource ARN hoặc cluster/topic trong một phần mở rộng, phải phân biệt dữ liệu ghi chú với field sản phẩm dùng để association. Schema base mô tả `extensions` là dữ liệu tùy biến và không tự ảnh hưởng tính năng Datadog. [Catalog base entity schema](https://raw.githubusercontent.com/DataDog/schema/main/service-catalog/v3/entity.schema.json).

Ví dụ một field tự đặt `extensions.queueArn` chỉ nên được coi là metadata của tổ chức cho đến khi có một cơ chế được hỗ trợ đọc nó. Không dùng tên field nghe hợp lý để khẳng định Datadog sẽ tự nối metrics, owner và topology.

## 10. Từ queue đến logs và APM traces

### 10.1. Dùng bối cảnh chung trước, rồi tìm sự kiện cụ thể

Một đường điều tra tốt:

```text
Queue hoặc topic có dấu hiệu bất thường
  → chọn service liên quan trong cùng time range
  → xem deployment/version và lỗi
  → mở logs hoặc traces
  → kiểm tra downstream
  → mở owner/runbook để phối hợp
```

Giữ nguyên time range và môi trường khi chuyển màn hình. Nếu chuyển sang Log Explorer với phạm vi rộng toàn tổ chức, một lỗi có cùng tên queue ở staging có thể bị hiểu nhầm là lỗi production.

Ví dụ log ứng dụng tự thiết kế cho lab:

```json
{
  "service": "shipping-worker",
  "env": "lab",
  "version": "lab-01",
  "message": "Shipping task failed before completion",
  "messaging": {
    "system": "rabbitmq",
    "cluster": "delivery-lab",
    "vhost": "/commerce",
    "destination": "shipping.jobs",
    "operation": "process"
  },
  "error": {
    "type": "DownstreamTimeout"
  }
}
```

Đây là cấu trúc log minh họa, không phải cam kết mọi tracer đều sinh các attribute đúng tên này. Nên thống nhất tên trường với hệ thống logs đang dùng và có chính sách nội dung phù hợp.

### 10.2. Truy vấn theo attribute và service

Với log đã parse như ví dụ trên:

```text
service:shipping-worker env:lab
@messaging.system:rabbitmq
@messaging.cluster:delivery-lab
@messaging.destination:shipping.jobs
```

`service` là thuộc tính dành riêng, còn attribute tùy chỉnh được tìm bằng tiền tố `@`. Các query minh họa cần khớp tên attribute đã parse thực tế. [Log Search Syntax](https://docs.datadoghq.com/logs/explorer/search_syntax/).

Nếu muốn đi từ log đến trace, cấu hình thu logs và correlation ID theo tracer/logger được hỗ trợ. Java tracer có hướng dẫn riêng cho log injection; có ID trong một dòng log cũng chưa bảo đảm trace tương ứng còn được giữ và tìm thấy. [Liên kết Java logs và traces](https://docs.datadoghq.com/tracing/other_telemetry/connect_logs_and_traces/java/).

Không lấy ID message làm `service` hoặc tag metric để tìm nhanh. ID dùng cho điều tra sự kiện nên ở trường phù hợp trong logs/traces hoặc dữ liệu nghiệp vụ, với phạm vi lưu giữ đã xác định.

### 10.3. Chỉ kết luận trong phạm vi đã đo

Một trace cho thấy `shipping-worker` gọi SQS thành công chứng minh hoạt động gửi trong phạm vi trace đó. Nó chưa chứng minh `mail-worker` đã xử lý thành công hoặc người dùng đã nhận thông báo.

Tương tự, owner hiển thị ở service `shipping-worker` cho biết người sở hữu ứng dụng gửi. Nếu lỗi xảy ra khi consumer email xử lý nội dung, cần mở owner `mail-worker` và hợp đồng dữ liệu liên quan thay vì chuyển toàn bộ sự cố về phía gửi.

## 11. Ownership phải đi cùng tuyến thông báo cụ thể

### 11.1. Phân biệt bốn khái niệm

| Khái niệm | Mục đích |
| --- | --- |
| Tag telemetry | Lọc và đối chiếu dữ liệu |
| Owner trong Catalog | Ghi nhận trách nhiệm của entity |
| Datadog Team | Tổ chức thành viên, liên hệ và tài nguyên của đội |
| Người nhận/rule của monitor | Quy định thông báo đi đâu khi điều kiện xảy ra |

Team handle chỉ phát huy đầy đủ liên kết khi có Team tương ứng được định nghĩa trong Datadog. Một chuỗi tag cùng tên chưa bảo đảm có nhóm người và cấu hình liên hệ hoàn chỉnh. [Datadog Teams](https://docs.datadoghq.com/account_management/teams/).

Không coi thông tin ownership là sự cấp quyền truy cập cloud, quyền đọc payload hoặc quyền sửa broker. Các quyền đó thuộc cơ chế quản lý truy cập tương ứng.

### 11.2. Route theo loại sự cố

Đối với pipeline lab:

| Sự cố | Đội nhận chính | Đội phối hợp khi có bằng chứng |
| --- | --- | --- |
| Kafka broker/partition mất khả dụng | streaming-platform | cloud-platform, các service bị ảnh hưởng |
| Lag group `shipping-router` kéo dài | commerce | streaming-platform hoặc downstream |
| RabbitMQ `shipping.jobs` chờ lâu | fulfillment | messaging-platform, commerce |
| SQS email tồn và consumer lỗi | engagement | cloud-platform, fulfillment |
| Lỗi dữ liệu bắt đầu sau thay đổi producer | Owner consumer phối hợp owner hợp đồng | commerce và các bên liên quan |
| Thu thập metrics bị gián đoạn | Đội vận hành collector/integration | Owner tài nguyên |

Đây là chính sách ví dụ, không phải quy tắc cố định của Datadog. Tổ chức cần thống nhất người nhận đầu tiên và điều kiện chuyển/escalate trước khi áp dụng.

### 11.3. Nội dung cảnh báo phải đủ để hành động

Một thông báo có ích nên chứa:

```text
Môi trường: lab
Tài nguyên: delivery-lab / vhost /commerce / queue shipping.jobs
Triệu chứng: backlog tăng và thời gian chờ vượt mục tiêu đã định nghĩa
Consumer liên quan: shipping-worker
Owner ứng dụng: fulfillment
Owner hạ tầng: messaging-platform
Bước đầu: kiểm tra worker, lỗi downstream và lưu lượng vào
Liên kết: dashboard, Catalog entity, runbook
```

Đây là mẫu nội dung; thay số đo, điều kiện và URL bằng dữ liệu monitor thực tế. Không ghi “consumer chết” nếu điều kiện chỉ kiểm tra số bản tin chờ.

Datadog hỗ trợ người nhận trực tiếp và notification rules dựa trên điều kiện/tag của thông báo monitor. Owner trong Catalog cần được nối với cấu hình nhận thông báo đã kiểm tra; không mặc định mọi cảnh báo sẽ tự route đúng sau khi thêm owner. [Monitor notifications](https://docs.datadoghq.com/monitors/notify/).

Thử gửi thông báo trong môi trường được phép để xác minh tuyến nhận. Việc gửi thử chỉ kiểm tra đường thông báo; vẫn cần kiểm tra query, scope và điều kiện đánh giá monitor riêng.

## 12. Bài thực hành: hoàn thiện một đường liên kết cho mỗi công nghệ

### 12.1. Phạm vi lab

Sử dụng các tài nguyên lab đã được chuẩn bị hoặc chọn ba nhánh độc lập nếu không có toàn bộ chuỗi. Không bắt buộc dựng Kafka, RabbitMQ và SQS chỉ để tạo một sơ đồ lớn; mục tiêu là chứng minh liên kết cho từng công nghệ có sẵn.

Với mỗi nhánh, ghi lại:

| Trường | Nội dung phải có |
| --- | --- |
| Định danh tài nguyên | Cluster/vhost hoặc account/region/ARN |
| Môi trường | Lab cụ thể |
| Producer | Tên service và bằng chứng |
| Consumer | Tên service; Kafka thêm group |
| Owner chính | Team thực tế |
| Hạ tầng hỗ trợ | Đội quản lý nền tảng |
| Tài liệu | Runbook và repository cần thiết |
| Dữ liệu điều tra | Metrics, logs/traces sẵn có |
| Thời gian xác minh | Khoảng thời gian có hoạt động thử |
| Khoảng trống | Phần chưa instrument hoặc chưa xác nhận |

### 12.2. Thực hành với Kafka

1. Chọn một topic và group đã có hoạt động.
2. Mở metrics hoặc Kafka Console đúng cluster.
3. Đối chiếu group với service consumer trong cấu hình lab.
4. Xác minh producer/consumer trên DSM nếu đã được hỗ trợ và bật.
5. Mở service trong Catalog; kiểm tra owner và runbook.
6. Ghi một bằng chứng hoạt động và một liên kết đến tài liệu xử lý.

Kết quả mong đợi: từ lag của một group có thể tìm được service chịu trách nhiệm và đội xử lý, không cần đoán theo tên topic.

### 12.3. Thực hành với RabbitMQ

1. Chọn một queue trong một vhost cụ thể.
2. Xác định exchange và binding đưa dữ liệu tới queue.
3. Đối chiếu publisher service và consumer service.
4. Xem một khoảng có lưu lượng thử để xác minh quan hệ.
5. Mở owner consumer và owner hạ tầng.
6. Ghi việc dữ liệu đã nhận, đã ack và đã tạo kết quả theo tiêu chí lab.

Kết quả mong đợi: có thể phân biệt lỗi đường publish/routing với lỗi worker xử lý mà vẫn biết đội cần liên hệ.

### 12.4. Thực hành với SQS

1. Xác nhận account, region và queue ARN/URL.
2. Kiểm tra queue đúng phạm vi AWS integration và dữ liệu tag đã có.
3. Đối chiếu producer/consumer bằng cấu hình và hoạt động thử.
4. Kiểm tra DSM hoặc trace/log phù hợp nếu có.
5. Xác định owner queue, consumer và DLQ.
6. Kiểm tra runbook có nói rõ khi nào replay và ai quyết định.

Kết quả mong đợi: một queue cùng tên ở region khác không bị trộn vào điều tra, và người trực không nhầm owner ứng dụng với đội cloud.

### 12.5. Kiểm thử đường vận hành

Trong một nhánh lab được phép, tạm dừng hoặc làm chậm consumer bằng cơ chế chuẩn của môi trường. Quan sát sự thay đổi metrics rồi thực hiện đường đi:

```text
Triệu chứng → đúng tài nguyên → consumer service
           → logs/traces → owner → runbook
```

Ghi thời gian cần để tìm đúng đội. Nếu phải hỏi một cá nhân nhớ cấu hình, bổ sung metadata hoặc tài liệu để lần trực sau có thể tự tìm.

Sau thử nghiệm, khôi phục consumer, dừng tải thử và kiểm tra backlog cùng kết quả thực. Không purge queue hoặc reset offset để làm sạch cảnh báo khi chưa có quy trình xử lý dữ liệu tương ứng.

## 13. Chẩn đoán khi liên kết thiếu hoặc sai

| Hiện tượng | Khả năng cần kiểm tra | Cách kiểm chứng |
| --- | --- | --- |
| Có queue metrics nhưng không có service | Chưa instrument hoặc thư viện không được hỗ trợ | Kiểm tra SDK, biến cấu hình và hoạt động client |
| Service xuất hiện nhưng thiếu owner | Thiếu definition hoặc tên không khớp | Đối chiếu danh tính telemetry với Catalog |
| Owner hiển thị như một tag rời | Team handle chưa khớp nhóm tồn tại | Kiểm tra Datadog Teams |
| Hai queue cùng tên bị trộn | Thiếu cluster/vhost hoặc account/region | Mở tag và định danh đầy đủ |
| Kafka group có lag nhưng không rõ ứng dụng | Chưa quản lý ánh xạ group-service | Đối chiếu cấu hình deployment và telemetry |
| RabbitMQ producer không nối tới queue mong đợi | Exchange/binding khác hoặc context bị đứt | Kiểm tra đường routing và instrumentation |
| SQS có backlog nhưng không có consumer edge | Chưa có dữ liệu consume hoặc runtime chưa được hỗ trợ | Kiểm tra hoạt động, SDK và cửa sổ thời gian |
| Metadata sửa xong rồi bị quay về | Nguồn đồng bộ khác ghi đè | Kiểm tra nguồn quản lý definition |
| Alert đến đội sai dù Catalog đúng | Rule/người nhận monitor khác owner | Kiểm tra cấu hình thông báo và gửi thử |
| Topology có cạnh nhưng kết quả chưa hoàn tất | Điểm đo dừng trước bước cuối | Đối chiếu ranh giới đo và kết quả nghiệp vụ |

Một quy trình tìm lỗi thực dụng gồm bốn phép đối chiếu:

**Định danh:** dữ liệu có đúng môi trường và tài nguyên không?

**Hoạt động:** service có thật sự produce/consume trong khoảng đang xem không?

**Metadata:** entity và Team có khớp tên, nguồn quản lý và trách nhiệm hiện tại không?

**Vận hành:** người trực có truy cập được dashboard/runbook và nhận đúng thông báo không?

Không sửa đồng thời mọi tag, tên service và definition khi chưa biết lớp lỗi. Đổi một danh tính service có thể làm tách lịch sử telemetry; sửa owner chỉ giải quyết phần metadata.

## 14. Duy trì ownership khi hệ thống thay đổi

### 14.1. Khi thêm một consumer mới

Cập nhật cả quan hệ và trách nhiệm:

- Topic/queue và môi trường consumer dùng.
- Tên service, group và repository.
- Đội sở hữu, on-call và runbook.
- Nhu cầu metrics/logs/traces.
- Mục tiêu thời gian xử lý và chính sách lỗi.
- Người nhận cảnh báo phù hợp.

Một topic có owner rõ không loại bỏ nhu cầu khai báo owner cho consumer mới. Mỗi consumer có thể phục vụ nghiệp vụ khác và có mức độ khẩn cấp khác nhau.

### 14.2. Khi chuyển quyền sở hữu

Ví dụ `mail-worker` chuyển từ engagement sang messaging-apps:

1. Cập nhật definition ở nguồn quản lý chính.
2. Xác nhận Team mới tồn tại và có liên hệ đúng.
3. Cập nhật runbook, dashboard ownership và tuyến thông báo.
4. Kiểm tra metric/log tag nào còn dùng team cũ.
5. Thử đường điều tra từ queue đến đội mới.
6. Ghi thời điểm chuyển giao và trách nhiệm với backlog/DLQ hiện có.

Chỉ đổi tên đội trong một tài liệu không hoàn tất chuyển giao. Ngược lại, đổi tag telemetry không tự chuyển trách nhiệm và lịch trực.

### 14.3. Khi ngừng một queue hoặc service

Đối chiếu quan hệ khai báo với hoạt động thực trước khi kết luận không còn ai dùng. Một consumer chạy theo lịch hoặc replay có thể im lặng trong cửa sổ ngắn.

Sau khi xác nhận ngừng theo quy trình hệ thống, cập nhật lifecycle và các liên kết, ngừng cảnh báo không còn cần thiết, ghi cách xử lý dữ liệu tồn. Không xóa owner trước khi xử lý xong trách nhiệm với backlog hoặc DLQ.

Có thể theo dõi các chỉ số quản trị đơn giản:

```text
Tỷ lệ service có owner hợp lệ
Tỷ lệ queue quan trọng có consumer được xác định
Tỷ lệ entity có runbook dùng được
Số cảnh báo bị chuyển nhầm đội
Thời gian tìm được đội chịu trách nhiệm
```

Các chỉ số này là đề xuất quản trị của bài học. Chúng đánh giá khả năng hành động của thông tin sở hữu, không thay thế metrics sức khỏe của pipeline.

## 15. Giữ phạm vi thu thập và chi phí phù hợp

Một topology nhiều queue có thể tạo lượng lớn series, traces và logs. Bắt đầu từ các luồng quan trọng, xác nhận giá trị điều tra rồi mở rộng có kiểm soát.

| Dữ liệu | Cách kiểm soát |
| --- | --- |
| Metric theo topic/queue/partition | Chọn phạm vi và độ chi tiết cần cho vận hành |
| Tag tùy chỉnh | Dùng giá trị ổn định, hữu hạn và có chủ sở hữu |
| Logs ứng dụng | Ghi lỗi và bối cảnh cần thiết, tránh sao chép toàn bộ payload |
| Traces | Kiểm tra chính sách thu/lưu và nhu cầu điều tra |
| Metadata Catalog | Giữ định danh, owner và tài liệu chính xác |
| Tích hợp nâng cao | Xác nhận hỗ trợ theo site, phiên bản và quyền sử dụng |

ID từng message, connection tạm thời hoặc tên queue sinh vô hạn không nên được đưa tùy tiện vào custom metric tag. Một ID có ích cho tìm sự kiện riêng có thể làm tăng số tổ hợp series rất lớn khi dùng làm chiều metric.

Cũng cần phân biệt khả năng xem metadata với khả năng đọc nội dung dữ liệu. Để tìm owner, thường chỉ cần định danh tài nguyên và ứng dụng; không cần cấp cho mọi người trực quyền xem mọi payload.

Các quyết định chi phí nên gắn câu hỏi cụ thể: thêm chi tiết này có giúp tìm đúng ứng dụng hoặc rút ngắn điều tra không? Nếu chỉ tạo thêm một bản sao của cùng dữ liệu mà không có người sử dụng, hãy xem lại phạm vi thu.

## 16. Tự kiểm tra cách hiểu

1. **Một topic có tag `team:commerce` có chứng minh tất cả consumer thuộc commerce không?**  
   Không. Mỗi consumer group/service cần ánh xạ và owner riêng.

2. **Có metrics RabbitMQ queue thì đã biết producer chưa?**  
   Chưa. Cần đối chiếu service publish, exchange, binding và vhost.

3. **Có SQS queue name thì đã đủ định danh chưa?**  
   Chưa. Cần account và region, tốt nhất giữ ARN hoặc URL phù hợp.

4. **Thêm owner trong Catalog có tự bật DSM và tạo logs không?**  
   Không. Instrumentation, thu thập telemetry và metadata là các phần cấu hình riêng.

5. **`dependsOn` trong Catalog có biểu thị chiều bản tin không?**  
   Nó mô tả phụ thuộc. Vai trò produce/consume cần bằng chứng hoặc mô tả riêng.

6. **Có owner đúng nhưng alert đến đội sai thì kiểm tra đâu?**  
   Kiểm tra người nhận, notification rules và scope của monitor.

7. **Một service không xuất hiện trong topology có chứng minh nó không dùng queue không?**  
   Chưa. Cần kiểm tra cửa sổ thời gian, hoạt động thực tế và mức hỗ trợ instrumentation.

8. **Đường liên kết hoàn tất khi nào?**  
   Khi người trực đi được từ đúng tài nguyên đến ứng dụng liên quan, dữ liệu điều tra và đội có trách nhiệm, đồng thời biết giới hạn của bằng chứng đang có.

Với Kafka, RabbitMQ và SQS, định danh tài nguyên chính xác giúp xem đúng dữ liệu; instrumentation giúp biết ứng dụng thực sự tương tác ra sao; Catalog và Teams giúp tìm người chịu trách nhiệm. Duy trì cả ba phần và kiểm chứng đường đi khi có thay đổi sẽ làm cảnh báo trở thành điểm bắt đầu cho hành động cụ thể.
