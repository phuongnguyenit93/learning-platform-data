# Đánh giá khi nên dùng hệ thống thông điệp chuyên dụng

## Mục tiêu và phạm vi

Redis có thể phục vụ nhiều nhu cầu xử lý thông điệp: List cho queue đơn giản, Pub/Sub cho tín hiệu trực tiếp và Streams cho luồng dữ liệu có vị trí đọc, consumer group và pending. Khi yêu cầu mở rộng, câu hỏi cần trả lời là: **giữ Redis có còn đáp ứng hợp đồng dữ liệu và chi phí vận hành hay nên bổ sung một hệ thống thông điệp chuyên dụng?**

Trong chương **Xử lý thông điệp**, bài này cung cấp cách đánh giá thay vì xếp hạng sản phẩm. Sau bài học, bạn có thể:

- Chuyển yêu cầu nghiệp vụ thành tiêu chí về mất dữ liệu, giao lại, thứ tự và lịch sử.
- Nhận ra thời điểm chi phí tự xây chức năng quanh Redis trở nên đáng kể.
- Phân biệt các hướng queue, event log và dịch vụ queue được quản lý.
- Tính backlog, thiết kế thử nghiệm và lập một quyết định có thể kiểm chứng.
- Lập kế hoạch chuyển đổi mà vẫn giữ định danh, chống trùng và khả năng đối soát.

RabbitMQ, Apache Kafka và Amazon SQS được dùng làm ví dụ cho các mô hình khác nhau. Sản phẩm, phiên bản, loại queue, chế độ consumer và gói dịch vụ có thể có khả năng khác nhau; cần đối chiếu đúng cấu hình sẽ triển khai. Bài không dùng một con số message/giây chung làm ranh giới bắt buộc chuyển công nghệ.

## 1. Viết hợp đồng thông điệp trước khi chọn sản phẩm

### 1.1. Phân biệt công việc, sự kiện và tín hiệu

| Loại thông điệp | Ý nghĩa | Ví dụ | Điều cần xác định |
|---|---|---|---|
| Command hoặc job | Yêu cầu một tác động được thực hiện | Tạo thumbnail, gửi báo cáo | Ai chịu trách nhiệm làm, khi nào thử lại? |
| Event | Ghi nhận một việc đã xảy ra | Đơn đã xác nhận | Những dịch vụ nào cần biết, có đọc lại không? |
| Notification | Tín hiệu có dữ liệu mới | Dashboard cần tải lại | Có được bỏ lỡ nếu sau đó đồng bộ lại được không? |

Một thông điệp có thể được nhiều dịch vụ sử dụng, nhưng mỗi cách sử dụng phải có hợp đồng rõ. “Cần real-time” chưa nói được có được mất message, cần giữ bao lâu hoặc consumer dừng một ngày thì chuyện gì xảy ra.

### 1.2. Hồ sơ yêu cầu tối thiểu

| Nhóm yêu cầu | Câu hỏi cụ thể |
|---|---|
| Mất dữ liệu | Sau khi producer thấy thành công, những lỗi nào được phép làm mất message? |
| Khôi phục | Consumer ngừng bao lâu vẫn phải xử lý được phần thiếu? |
| Đọc lại | Có cần chạy lại lịch sử để tạo projection hoặc thêm dịch vụ mới? |
| Phân phối | Một worker nhận job hay nhiều nhóm nhận cùng event? |
| Thứ tự | Cần toàn cục, theo partition hay theo `orderId`? |
| Retry | Có backoff, giới hạn thử, DLQ và quy trình replay không? |
| Tải | Tốc độ duy trì, đỉnh, kích thước payload và số nhóm đọc là bao nhiêu? |
| Vận hành | Ai trực sự cố, nâng cấp, phục hồi, quản lý dung lượng và quyền truy cập? |
| Tích hợp | Có connector, schema, nhiều ngôn ngữ hoặc nhiều nhóm phát triển không? |
| Chi phí | Chấp nhận chi phí hạ tầng, dịch vụ và thời gian phát triển ở mức nào? |

Tách điều kiện **bắt buộc** khỏi mục tiêu có thể thương lượng. Ví dụ “không bỏ sót sự kiện đã commit ở database nguồn” khác với “độ trễ thường dưới 200 ms”. Một phương án nhanh nhưng không có đường phục hồi sự kiện đã mất không đạt điều kiện đầu tiên.

### 1.3. Dùng tình huống lỗi để làm yêu cầu rõ hơn

Thay vì ghi “cần reliable”, hãy mô tả:

```text
Producer nhận phản hồi enqueue thành công.
Ngay sau đó một node lưu message bị mất.
Consumer đã dừng 2 giờ.
Khi hệ thống hồi phục, message có phải còn đọc được không?
```

Hoặc:

```text
Consumer đã gọi API tạo vận đơn thành công.
Consumer chết trước ack.
Một consumer khác nhận lại cùng message.
Có được tạo thêm vận đơn không?
```

Câu thứ nhất đánh giá lưu bền và phục hồi. Câu thứ hai đánh giá idempotency của tác động. Chọn broker khác có thể cải thiện cơ chế đầu tiên nhưng không tự giải quyết cơ chế thứ hai.

## 2. Khi Redis vẫn là lựa chọn phù hợp

### 2.1. Phạm vi nhỏ, hợp đồng rõ và có khả năng kiểm chứng

Có thể tiếp tục dùng Redis khi các điều kiện thực tế phù hợp, chẳng hạn:

- Queue hoặc Stream có dung lượng đã đo, thời gian giữ dữ liệu đủ ngắn và ngân sách bộ nhớ phù hợp.
- Số luồng, producer và nhóm consumer còn quản lý được.
- Đội phát triển hiểu và vận hành được pending, retry, claim, retention và idempotency.
- Cấu hình lưu bền, replication và khôi phục đã được thử theo lỗi cần hỗ trợ.
- Workload được cách ly hoặc giới hạn để không làm hỏng các chức năng khác đang dùng Redis.

Đây là kết luận dựa trên bằng chứng vận hành, không phải lý do “Redis đã có sẵn nên miễn phí”. Cụm Redis hiện tại vẫn cần tài nguyên, cảnh báo và trách nhiệm trực sự cố khi thêm messaging.

### 2.2. Chọn đúng cơ chế bên trong Redis

| Nhu cầu | Cơ chế Redis có thể phù hợp |
|---|---|
| Tín hiệu cho dashboard, có thể tải lại trạng thái khi reconnect | Pub/Sub |
| Công việc đơn giản, có nguồn tái tạo hoặc cơ chế processing List rõ ràng | List |
| Cần backlog, nhiều nhóm đọc và phục hồi việc chưa ack | Streams |

Pub/Sub có ngữ nghĩa at-most-once, không giữ message để subscriber quay lại đọc phần đã bỏ lỡ; xem [Redis Pub/Sub](https://redis.io/docs/latest/develop/pubsub/). Streams cung cấp nhật ký entry và cơ chế consumer group để xây xử lý có phục hồi; xem [Redis Streams](https://redis.io/docs/latest/develop/data-types/streams/).

Nếu đang dùng sai cơ chế, đổi từ Pub/Sub sang Streams có thể giải quyết yêu cầu trước mắt. Không phải mọi thiếu sót đều yêu cầu thêm một sản phẩm mới.

### 2.3. Cần biết phần nào ứng dụng đang tự gánh

Với các API Streams cơ bản, nhóm phát triển thường vẫn phải định nghĩa chính sách retry, backoff, xử lý message lỗi, reclaim, lưu dấu chống trùng, retention và cảnh báo. Các phiên bản mới có thể bổ sung cơ chế; đánh giá trên đúng bản đang chạy, không giả định tất cả phiên bản đều giống nhau.

Tổng chi phí của phương án Redis gồm cả mã, công cụ và runbook bao quanh các lệnh. Một prototype ngắn chưa chứng minh được chi phí vận hành dài hạn thấp.

## 3. Những dấu hiệu cần đánh giá hệ thống chuyên dụng

| Dấu hiệu quan sát được | Vì sao cần xem lại kiến trúc? |
|---|---|
| Backlog phải giữ nhiều ngày hoặc nhiều tuần | Dung lượng lưu dữ liệu trở thành thành phần chính của thiết kế |
| Nhiều dịch vụ cần đọc lại độc lập | Retention, vị trí đọc và chính sách truy cập cần được quản lý có hệ thống |
| Mã quanh queue ngày càng giống một broker tự xây | Đang tự gánh scheduling, routing, retry, DLQ và công cụ vận hành |
| Dung lượng queue cạnh tranh với cache/session | Sự cố messaging có thể lan sang đường phục vụ người dùng |
| Không chứng minh được mất dữ liệu sau failover | Hợp đồng lưu bền chưa phù hợp yêu cầu nghiệp vụ |
| Nhiều nhóm tự tạo cách enqueue, ack và đặt tên | Thiếu chuẩn liên dịch vụ, khó thay đổi và hỗ trợ |
| Cần routing, phân quyền hoặc quản trị nhiều tenant phức tạp | Có thể cần một lớp messaging chuyên biệt và công cụ tương ứng |
| Khôi phục hoặc replay thường xuyên cần thao tác thủ công | Rủi ro vận hành và chi phí nhân lực đang tăng |
| Một key nóng hoặc một phân vùng chậm giới hạn tăng trưởng | Cần đánh giá lại mô hình partition và phân phối |

Một dấu hiệu không tự quyết định phải chuyển. Nó kích hoạt việc đo và so sánh. Đôi khi tách Redis messaging khỏi Redis cache là đủ; đôi khi cần thay mô hình từ queue sang event log; đôi khi nên dùng dịch vụ được quản lý để giảm phần vận hành hạ tầng.

### Cache có thể tái tạo, công việc chưa xử lý có thể không

Redis thường phục vụ cache với chính sách eviction. Khi queue quan trọng dùng chung tài nguyên, việc loại một khóa có thể làm mất công việc chứ không chỉ giảm tỷ lệ cache hit. Với `noeviction`, ứng dụng lại phải xử lý lỗi ghi khi thiếu bộ nhớ. Xem [Redis key eviction](https://redis.io/docs/latest/develop/reference/eviction/).

Cần tính cả phạm vi ảnh hưởng của sự cố, không chỉ tốc độ enqueue lúc hệ thống nhàn.

## 4. Ba hướng thường được đem ra so sánh

Các nhóm dưới đây là cách nhìn theo workload, không phải ranh giới cứng của sản phẩm. RabbitMQ còn có Streams; Kafka có thêm các chế độ chia việc mới như share groups ở những phiên bản hỗ trợ. Chọn đúng loại dữ liệu và chế độ consumer quan trọng hơn chỉ chọn tên sản phẩm.

### 4.1. Queue và routing cho xử lý công việc

RabbitMQ là ví dụ thường dùng khi cần exchange, routing và queue. Producer publish tới exchange; binding và loại exchange quyết định message đi tới queue nào. Xem [RabbitMQ Exchanges](https://www.rabbitmq.com/docs/exchanges).

Những điểm đáng đánh giá cho workload job gồm:

- Consumer acknowledgement và khả năng giao lại phần chưa hoàn tất.
- Prefetch để kiểm soát số message đang giao nhưng chưa ack.
- Quy tắc routing giữa nhiều producer và các queue.
- Dead-lettering và cách quản trị message không xử lý được.
- Loại queue, cơ chế replication và ý nghĩa publisher confirm.

Consumer prefetch giúp giới hạn phần việc đang được giữ ở phía consumer; phải cấu hình theo năng lực xử lý, không tăng vô hạn. Xem [RabbitMQ Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch/).

**Quorum queue** cung cấp queue bền, replicated theo Raft. Cần dùng publisher confirms và consumer ack đúng cách để hưởng bảo đảm tương ứng; không chỉ khai báo một queue rồi suy rằng mọi message đều an toàn trong mọi tình huống. Xem [RabbitMQ Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues).

Dead-lettering cũng có chính sách và giới hạn an toàn riêng, phụ thuộc loại queue và cấu hình. Không mặc định chuyển qua DLQ là một thao tác không thể mất hoặc không thể trùng; xem [RabbitMQ Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx).

Lựa chọn này đáng thử khi trọng tâm là hoàn tất công việc, điều phối delivery và routing. Nếu yêu cầu chính là đọc lại một lịch sử lớn cho nhiều nhóm, cần đánh giá thêm mô hình log thay vì chỉ nhân bản nhiều queue.

### 4.2. Event log cho lịch sử, replay và nhiều nhóm đọc

Apache Kafka là ví dụ của nền tảng event streaming. Dữ liệu được tổ chức thành topic và partition; việc một consumer đã đọc không mặc định xóa record. Thời gian giữ được quyết định bằng chính sách retention. Xem [Apache Kafka Introduction](https://kafka.apache.org/intro/).

Mô hình này đáng đánh giá khi:

- Nhiều nhóm cần tiến độ đọc riêng trên cùng một nguồn sự kiện.
- Cần dựng lại projection, backfill hoặc thêm dịch vụ mới bằng dữ liệu còn giữ.
- Cần kết nối dữ liệu với hệ sinh thái xử lý luồng và connector.
- Cần thiết kế rõ partition để phân bố lưu trữ và đọc.

Trong consumer group truyền thống, partition là đơn vị phân công quan trọng. Thứ tự được xem trong phạm vi partition; thêm nhiều partition không tạo thứ tự toàn cục. Nếu ứng dụng xử lý bất đồng bộ rồi commit vị trí đọc vượt qua phần chưa xong, vẫn có thể bỏ sót tác động khi crash. Broker không tự hiểu sự hoàn tất của mọi future trong Java.

Kafka còn có share groups cho cách chia việc ở mức record trong những phiên bản hỗ trợ; đó là mô hình khác với consumer group truyền thống. Khi so sánh, phải ghi rõ API và chế độ đang chọn. Xem [Kafka Design](https://kafka.apache.org/44/design/design/).

Một log dài hạn vẫn cần quy tắc retention, dung lượng, schema và quyền replay. Log compaction giữ trạng thái theo key theo một semantics khác với giữ toàn bộ lịch sử; không coi hai mục tiêu là một.

### 4.3. Dịch vụ queue được quản lý

Amazon SQS là ví dụ cho hướng giao phần lớn vận hành broker cho nhà cung cấp. Ứng dụng vẫn phải quản lý hợp đồng message, retry, DLQ, quyền truy cập, quota, chi phí API và idempotency.

SQS Standard có at-least-once delivery, nên consumer phải chịu được giao lại; xem [SQS at-least-once delivery](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/standard-queues-at-least-once-delivery.html).

Visibility timeout tạm ẩn message sau khi nhận. Nếu consumer chưa xử lý và xóa trước thời hạn, message có thể được nhận lại. Đây không phải giao dịch với database nghiệp vụ hay cách hủy tác động của worker cũ. Xem [SQS visibility timeout](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/sqs-visibility-timeout.html).

SQS FIFO bổ sung thứ tự theo message group và cơ chế deduplication khi gửi trong cửa sổ quy định. Ví dụ, cùng deduplication ID trong khoảng 5 phút được xử lý theo quy tắc chống gửi trùng của dịch vụ. Điều đó không tự bảo đảm một lời gọi API bên ngoài chỉ xảy ra một lần nếu consumer chết sau tác động nhưng trước xóa message. Xem [SQS FIFO deduplication](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/FIFO-queues-exactly-once-processing.html).

Hướng managed service đáng cân nhắc khi muốn giảm phần vận hành cluster và môi trường triển khai phù hợp. Vẫn cần thử độ trễ, giới hạn, đường mạng, chi phí và khả năng phục hồi của ứng dụng.

## 5. So sánh bảo đảm bằng điểm xác nhận

### 5.1. “Publish thành công” có ý nghĩa khác nhau

| Phương án | Cần xác minh điều gì khi producer thấy thành công? |
|---|---|
| Redis | Dữ liệu đã được primary nhận, đã lưu bền thế nào, replication tới đâu? |
| RabbitMQ | Đã có publisher confirm chưa, message có route tới queue mong muốn không, loại queue gì? |
| Kafka | `acks`, replication và các điều kiện replica đồng bộ đang được cấu hình ra sao? |
| Queue được quản lý | API thành công mang bảo đảm gì, giới hạn và mô hình lỗi của dịch vụ là gì? |

Redis RDB/AOF có chính sách lưu khác nhau và cửa sổ mất dữ liệu khác nhau; xem [Redis persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/). Replication Redis mặc định bất đồng bộ, nên cần đánh giá failover riêng; xem [Redis replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/).

Trong RabbitMQ, publisher confirm khác consumer ack. Message không route tới queue nào vẫn có thể được confirm; nếu hợp đồng yêu cầu phát hiện việc không định tuyến được, phải xử lý cơ chế tương ứng như mandatory/return. Xem [RabbitMQ Publisher Confirms](https://www.rabbitmq.com/docs/confirms).

Với Kafka, `acks=all` chờ xác nhận của các replica đang in-sync theo quy tắc của hệ thống. Cần đánh giá cùng replication và `min.insync.replicas`, không đọc một cấu hình riêng lẻ rồi kết luận an toàn. Xem [Kafka Producer Configs](https://kafka.apache.org/44/configuration/producer-configs/) và [Kafka Topic Configs](https://kafka.apache.org/44/configuration/topic-configs/).

### 5.2. Ack không phải bằng chứng tự động của tác động ngoài broker

Cửa sổ lỗi này tồn tại ở nhiều công nghệ:

```text
nhận message
    -> cập nhật database hoặc gọi dịch vụ khác thành công
    -> consumer chết
    -> chưa ack / chưa commit vị trí đọc / chưa xóa message
    -> nhận lại
```

Cần thiết kế idempotency, inbox, ràng buộc duy nhất hoặc idempotency key ở nơi nhận tác động. Đổi broker không tự đóng được giao dịch giữa broker và mọi hệ thống bên ngoài.

Kafka có transactional processing trong phạm vi phù hợp, chẳng hạn đọc và ghi giữa các Kafka topic với cấu hình tương ứng. Đối với đích bên ngoài, cần sự phối hợp của đích; xem [Kafka message delivery semantics](https://kafka.apache.org/44/design/design/).

Khi gặp nhãn “exactly once”, hãy hỏi: một lần ở lớp nào, trong thời hạn nào, cho những lỗi nào, và có bao gồm tác động database/HTTP của ứng dụng không?

## 6. Tính backlog và chi phí giữ dữ liệu

### 6.1. Ước lượng từ tải duy trì

Đặt:

```text
lambda = số message vào mỗi giây
T      = thời gian consumer có thể ngừng, tính bằng giây
s      = kích thước payload trung bình
```

Ước lượng ban đầu:

```text
backlog_message = lambda × T
payload_bytes  = backlog_message × s
```

Ví dụ giả định tải duy trì 100 message/giây, payload trung bình 1 KiB và cần giữ 24 giờ:

```text
100 × 86.400 = 8.640.000 message
8.640.000 × 1.024 = 8.847.360.000 byte payload
```

Tức khoảng 8,85 GB thập phân chỉ riêng payload, chưa gồm metadata, chỉ mục, group, pending, bộ đệm, overhead lưu trữ, replication hoặc dự phòng. Đây không phải số RAM Redis thực tế và cũng không phải dung lượng đĩa chính xác của broker khác.

Cần đo với kích thước thật, phân bố thật, chính sách lưu thật và công nghệ thật. Nếu có fan-out thành nhiều queue vật lý, mô hình lưu trữ khác với nhiều nhóm đọc cùng một log. Không nhân dung lượng một cách máy móc theo số consumer mà chưa hiểu cách sản phẩm lưu dữ liệu.

### 6.2. Thời gian bắt kịp quan trọng ngang thời gian giữ

Giả sử consumer ngừng 2 giờ, producer tiếp tục gửi 500 message/giây:

```text
backlog = 500 × 7.200 = 3.600.000 message
```

Khi hồi phục, tổng tốc độ xử lý bền vững là 1.500 message/giây, còn producer vẫn vào 500 message/giây:

```text
tốc độ giảm backlog = 1.500 - 500 = 1.000 message/giây
thời gian bắt kịp   = 3.600.000 / 1.000 = 3.600 giây
```

Cần khoảng một giờ trong giả định ổn định này. Nếu tốc độ xử lý chỉ bằng tốc độ vào, backlog không giảm. Broker mạnh hơn không tự làm database đích xử lý nhanh hơn.

Retention phải tính cả gián đoạn, thời gian bắt kịp, retry và biên dự phòng. Chỉ giữ đúng hai giờ khi cho phép consumer dừng hai giờ có thể không đủ.

### 6.3. Tổng chi phí cần tính

| Thành phần | Ví dụ cần đo hoặc ước lượng |
|---|---|
| Hạ tầng | RAM, đĩa, network, replica và dự phòng |
| Dịch vụ managed | Request, lưu trữ, truyền dữ liệu, tùy chọn bảo mật và quota |
| Phát triển | Client, retry, reclaim, routing, công cụ replay và kiểm thử lỗi |
| Vận hành | On-call, nâng cấp, thay node, backup, phục hồi và dung lượng |
| Rủi ro | Thời gian mất dịch vụ, mất hoặc trùng tác động, đối soát thủ công |
| Chuyển đổi | Bridge, chạy song song, kiểm chứng và đào tạo |

Không cần dự đoán mọi chi phí tuyệt đối chính xác ngay từ đầu. Cần làm lộ giả định và so sánh cùng một hợp đồng. So Redis không bật lưu bền với một broker replicated nhiều node không phải phép so tương đương về mức an toàn dữ liệu.

## 7. Khung ra quyết định: điều kiện bắt buộc trước, điểm số sau

### 7.1. Bảng kiểm đạt hay chưa đạt

| Điều kiện bắt buộc | Redis hiện tại | Phương án B | Bằng chứng cần có |
|---|---|---|---|
| Giữ đủ dữ liệu sau gián đoạn quy định | PASS/FAIL/UNKNOWN | PASS/FAIL/UNKNOWN | Thử backlog và recovery |
| Đáp ứng mô hình mất node cần hỗ trợ | PASS/FAIL/UNKNOWN | PASS/FAIL/UNKNOWN | Thử lỗi và đối soát ID |
| Chống lặp tác động nghiệp vụ | PASS/FAIL/UNKNOWN | PASS/FAIL/UNKNOWN | Dừng consumer sau commit trước ack |
| Đúng thứ tự trong phạm vi yêu cầu | PASS/FAIL/UNKNOWN | PASS/FAIL/UNKNOWN | Thử song song, retry và chuyển quyền |
| Có người chịu trách nhiệm vận hành | PASS/FAIL/UNKNOWN | PASS/FAIL/UNKNOWN | Runbook, lịch trực và diễn tập |

`UNKNOWN` không được đổi thành PASS chỉ vì tài liệu quảng bá có từ “reliable”. Phương án không đạt điều kiện bắt buộc phải được sửa hoặc loại, dù điểm tốc độ hoặc chi phí cao.

### 7.2. Sau đó mới chấm mức phù hợp

Có thể chấm 1–5 với trọng số do nhóm thống nhất cho:

- Chi phí lưu backlog và replay.
- Độ phức tạp client Java và quy trình vận hành.
- Tích hợp với hệ thống hiện có.
- Khả năng mở rộng producer, consumer và nhóm phát triển.
- Mức phụ thuộc nhà cung cấp, giao thức và dịch vụ.
- Dễ kiểm tra, quan sát và sửa sai.

Điểm số là cách ghi lại đánh giá, không phải bằng chứng toán học rằng sản phẩm nào tốt hơn. Mỗi điểm nên có ghi chú hoặc kết quả thử nghiệm; không dùng một bảng tổng điểm để che một điều kiện bắt buộc đã FAIL.

### 7.3. Sơ đồ định hướng

```mermaid
flowchart TD
    A[Hợp đồng thông điệp đã rõ] --> B{Chỉ cần tín hiệu có thể bỏ lỡ?}
    B -->|Có| C[Đánh giá Pub/Sub và đồng bộ lại từ nguồn]
    B -->|Không| D{Redis đáp ứng lưu bền, backlog và phục hồi?}
    D -->|Có, có bằng chứng| E[So tổng chi phí giữ Redis với lựa chọn khác]
    D -->|Không hoặc chưa rõ| F{Nhu cầu chính là gì?}
    F -->|Job, routing, delivery| G[Thử mô hình queue chuyên dụng]
    F -->|Lịch sử, replay, nhiều nhóm| H[Thử mô hình event log]
    F -->|Giảm vận hành cluster| I[Thử dịch vụ managed phù hợp]
    G --> J[PoC cùng hợp đồng và thử lỗi]
    H --> J
    I --> J
    E --> J
```

Sơ đồ định hướng tập thử nghiệm, không thay thế việc kiểm tra phiên bản, loại queue hoặc mô hình consumer cụ thể.

## 8. Proof of concept phải thử điều gì?

### 8.1. Dùng cùng workload và cùng mức an toàn

Một PoC nên cố định hoặc công bố:

- Tốc độ duy trì, burst và thời gian chạy đủ dài.
- Phân bố kích thước payload, key nóng và số nhóm đọc.
- Retention, replication, cấu hình ack/confirm và durability.
- Thời gian xử lý nghiệp vụ, pool database và giới hạn phụ thuộc.
- Giới hạn batch, in-flight và hàng đợi trong JVM.
- Điều kiện network và loại tài nguyên sử dụng.

Đo riêng độ trễ publish được xác nhận, thời gian chờ, thời gian xử lý và thời gian từ tạo sự kiện tới tác động hoàn tất. Không lấy tốc độ enqueue trong vài giây làm toàn bộ tiêu chí.

### 8.2. Bộ thử lỗi có ý nghĩa

| Thử nghiệm | Câu hỏi cần được trả lời |
|---|---|
| Producer timeout sau khi gửi | Retry có tạo bản sao, định danh còn giữ ổn định không? |
| Consumer chết trước tác động | Message được nhận lại theo đường nào? |
| Consumer chết sau commit trước ack | Tác động có bị lặp không? |
| Một node lưu message bị mất | Message đã được xác nhận còn đọc được không theo hợp đồng? |
| Consumer dừng lâu | Backlog tăng tới đâu và bắt kịp trong bao lâu? |
| Phụ thuộc đích chậm | Có backpressure hay queue trong JVM tăng vô hạn? |
| Message luôn lỗi | Có retry vô hạn, chặn thứ tự hoặc mất dấu lỗi không? |
| Replay dữ liệu cũ | Có tạo lại tác động ra ngoài hoặc vượt thời gian giữ marker không? |

Các thử lỗi hạ tầng chỉ thực hiện trên môi trường thử nghiệm được phép. Kết quả cần đối soát bằng tập event ID và trạng thái nghiệp vụ, không chỉ bằng “không thấy exception”.

### 8.3. Phân biệt lỗi broker và lỗi consumer

Nếu database chỉ xử lý được 500 tác động/giây, đổi từ Redis sang một hệ thống có khả năng nhận hàng chục nghìn message/giây không làm backlog giảm khi producer gửi 1.000 message/giây.

Nếu consumer ack trước commit, broker tốt hơn vẫn có thể nhận một lời xác nhận sai. Nếu định danh thay đổi mỗi lần retry, consumer vẫn khó khử trùng. PoC phải kiểm tra cả ứng dụng, không chỉ cụm lưu message.

## 9. Ảnh hưởng tới ứng dụng Java

### 9.1. Các lệnh xác nhận không tương đương nhau

| Cơ chế | Điều consumer cần làm rõ |
|---|---|
| Redis Streams | Entry nào đã thành công để `XACK`, entry nào pending và ai reclaim? |
| RabbitMQ | Delivery nào được ack/nack trên ngữ cảnh channel phù hợp? |
| Kafka consumer group | Vị trí commit có vượt qua record chưa hoàn tất trong partition không? |
| SQS | Khi nào xóa message, quản lý visibility và thông tin delivery ra sao? |

Không viết một abstraction `ackAll()` chung rồi mặc định semantics giống nhau. Một batch có thể hoàn tất không theo thứ tự; checkpoint của log có ý nghĩa khác với ack từng entry. Khi dùng framework Java, cần đọc quy tắc retry, auto-ack/auto-commit, thread safety và lifecycle của đúng client.

### 9.2. Giữ hợp đồng message độc lập với transport

Một envelope có thể giữ các trường ổn định:

```json
{
  "eventId": "evt-1001",
  "eventType": "OrderConfirmed",
  "schemaVersion": 1,
  "aggregateId": "order-42",
  "aggregateVersion": 7,
  "occurredAt": "2026-11-29T09:00:00Z",
  "traceId": "trace-8a1c",
  "data": {}
}
```

Event ID phục vụ nhận diện nghiệp vụ qua retry và chuyển đổi. Stream ID, delivery tag, offset hoặc receipt là metadata vận chuyển với ý nghĩa riêng; không thay thế event ID bằng một giá trị mới mỗi khi chuyển broker.

Cần quy tắc tương thích schema và kế hoạch cho consumer cũ. Có schema registry hoặc connector trong một hệ sinh thái không tự khiến payload của ứng dụng tương thích; vẫn cần quản trị hợp đồng.

### 9.3. Giới hạn tài nguyên ở cả hai phía

Ứng dụng phải giới hạn số message nhận trước, tác vụ đang chạy, queue executor, thời gian chờ và kết nối database. Một broker giữ backlog an toàn không có nghĩa nên kéo toàn bộ backlog vào RAM JVM.

Khi dừng ứng dụng, ngừng nhận mới, cho phần đã nhận hoàn tất trong hạn và xác nhận đúng phần thành công. Phần chưa rõ kết quả cần được phục hồi với cùng event ID và logic idempotent.

## 10. Chuyển từ Redis sang hệ thống khác mà không tạo khoảng trống

### 10.1. Đừng bắt đầu bằng dual write thiếu điều phối

Cách đơn giản nhưng có lỗi:

```text
commit database
    -> gửi Redis
    -> gửi broker mới
```

Ứng dụng có thể chết giữa hai lần gửi, tạo dữ liệu chỉ có ở một nơi. Đảo thứ tự không xóa được cửa sổ đó.

Một mẫu thường đánh giá là transactional outbox trong database nguồn: thay đổi nghiệp vụ và bản ghi cần phát được commit cùng nhau, sau đó dispatcher chuyển tiếp với retry. Dispatcher vẫn có thể gửi trùng khi phản hồi publish bị mất; giữ event ID ổn định và consumer idempotent.

### 10.2. Bridge cần chuyển trách nhiệm rõ ràng

Nếu dùng bridge từ Redis Streams tới broker mới:

```text
đọc entry Redis
    -> publish sang đích và nhận xác nhận theo hợp đồng
    -> lưu checkpoint hoặc ack Redis theo thiết kế
```

Bridge chết sau publish nhưng trước ack có thể gửi lại sang đích. Đích và consumer phải chấp nhận bản sao cùng event ID. Ack nguồn trước khi đích nhận trách nhiệm lại có thể tạo khoảng trống nếu gửi thất bại.

Không có một transaction liên broker tự xuất hiện chỉ vì bridge viết bằng một hàm Java. Phải xác định ý nghĩa publish thành công, durability của checkpoint và chính sách khi nguồn sắp hết retention.

### 10.3. Lộ trình chuyển đổi tham khảo

1. Chốt hợp đồng message và định danh ổn định.
2. Xác định nguồn chuẩn cùng cơ chế phát hoặc bridge có thể phục hồi.
3. Tạo topology, quyền, retention và cảnh báo tại đích.
4. Chạy consumer đích ở chế độ kiểm chứng không tạo tác động ngoài hoặc trên dữ liệu mô phỏng.
5. Đối soát tập ID, payload, thứ tự cần giữ, lag và kết quả nghiệp vụ.
6. Chuyển một phạm vi có kiểm soát, chẳng hạn một loại sự kiện hoặc nhóm tenant.
7. Kiểm tra phần message đang chờ, pending, retry và DLQ trước khi mở rộng.
8. Giữ đường đối soát và quy tắc rollback cho đến khi trách nhiệm ở nguồn đã kết thúc.

“Chạy song song” không nên đồng nghĩa để hai consumer cùng gửi email hoặc cùng tạo vận đơn thật mà thiếu hàng rào chống trùng. Shadow consumer cần giới hạn tác động rõ ràng.

Nếu thay đổi partition hoặc key định tuyến, kiểm tra message cũ và mới có thể chạy đồng thời cho cùng aggregate. Khi rollback, không replay mù mọi message từ đầu; cần biết tác động nào đã commit ở đích.

## 11. Ba tình huống ra quyết định

### Tình huống A: tín hiệu cập nhật dashboard

Yêu cầu: client có thể offline, tải lại trạng thái khi reconnect; không cần lịch sử thông báo.

**Đánh giá:** Pub/Sub có thể phù hợp nếu bước đồng bộ lại được thiết kế đúng. Thêm một event platform chỉ để tránh bỏ lỡ tín hiệu mà ứng dụng vốn cho phép bỏ lỡ có thể tăng chi phí không cần thiết. Cần đo số reconnect và tính đúng của trạng thái sau đồng bộ.

### Tình huống B: queue xử lý tài liệu với nhiều quy tắc delivery

Yêu cầu giả định: nhiều loại job, routing theo tenant và loại tác vụ, giới hạn in-flight, retry có chính sách, message lỗi cần công cụ xử lý, có yêu cầu replicated queue.

**Đánh giá:** so Streams hiện tại cùng phần mã bổ sung với một queue chuyên dụng như cấu hình RabbitMQ phù hợp hoặc một managed queue. PoC tập trung vào confirm/ack, routing, dừng worker, message lỗi và công sức vận hành. Không kết luận chỉ bằng việc sản phẩm có chữ “queue”.

### Tình huống C: nguồn sự kiện cho nhiều nhóm dữ liệu

Yêu cầu giả định: nhiều dịch vụ có tiến độ riêng, giữ lịch sử để dựng lại projection và tích hợp dữ liệu sang nhiều hệ thống.

**Đánh giá:** mô hình event log như Kafka đáng được thử. So retention, partition, replay, connector, schema và đội ngũ vận hành với Streams đã được đo. Nếu tải nhỏ và retention ngắn, Streams vẫn có thể đạt hợp đồng; nếu lịch sử và hệ sinh thái tích hợp là phần lớn bài toán, cần tính chi phí tự xây tương ứng.

Ba tình huống là minh họa cách suy luận, không phải khuyến nghị triển khai cho một tổ chức chưa có dữ liệu workload cụ thể.

## 12. Ghi quyết định và điều kiện xem lại

Một bản ghi quyết định ngắn có thể theo mẫu:

```text
Bối cảnh:
  Loại message, producer, consumer và nguồn chuẩn.

Điều kiện bắt buộc:
  Mất dữ liệu cho phép, thời gian offline, replay, thứ tự và idempotency.

Các phương án đã thử:
  Redis hiện tại, Redis tách cụm, queue/log/dịch vụ phù hợp.

Bằng chứng:
  Tải duy trì, backlog, thời gian bắt kịp, thử lỗi và đối soát event ID.

Quyết định:
  Phương án, cấu hình quan trọng và lý do gắn với yêu cầu.

Chi phí và phần việc còn phải tự xây:
  Vận hành, retry, DLQ, schema, replay và công cụ hỗ trợ.

Điều kiện xem lại:
  Backlog, retention, số nhóm, chi phí hoặc mục tiêu phục hồi thay đổi.
```

Bài thực hành: chọn một luồng Redis đang giả định trong dự án học tập, điền mẫu trên và thiết kế ba thử lỗi quan trọng nhất. Với mỗi phương án, nêu ít nhất một điều kiện khiến phương án đó không còn phù hợp.

Một quyết định tốt phải chỉ ra được hợp đồng nào đang được đáp ứng, bằng chứng nào hỗ trợ kết luận và ai chịu trách nhiệm khi xảy ra lỗi. Tên công nghệ là kết quả của quá trình đó.