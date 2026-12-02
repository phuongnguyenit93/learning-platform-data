# Phân biệt broker metrics, consumer lag và độ trễ đầu cuối

Một pipeline có broker hoạt động bình thường vẫn có thể giao dữ liệu chậm. Consumer lag giảm về gần 0 cũng chưa chứng minh hóa đơn đã được ghi thành công hoặc khách hàng đã nhận được thông báo. Ba tín hiệu này quan sát ba phần khác nhau của hệ thống: khả năng phục vụ của nền tảng truyền tin, vị trí tiến triển của consumer và thời gian dữ liệu đi đến một đích đã định nghĩa.

Trong chương Luồng dữ liệu của module Datadog, bài học này dùng Kafka làm ví dụ chính để xây dựng cách đọc metrics, liên kết logs và APM traces, chọn biểu đồ và đặt cảnh báo. Các phép tính, tên dịch vụ, ngưỡng và dữ liệu tình huống dưới đây là ví dụ học tập; cần thay bằng phạm vi và mục tiêu thực tế khi áp dụng.

## 1. Ba câu hỏi cần trả lời riêng

Giả sử hệ thống xử lý đơn hàng có luồng:

```mermaid
flowchart LR
    A[orders-api] --> B[Kafka: orders.created]
    B --> C[billing-worker]
    C --> D[Cơ sở dữ liệu hóa đơn]
    C --> E[Kafka: invoices.created]
    E --> F[notification-worker]
    F --> G[Nhà cung cấp thông báo]
```

Với pipeline này:

| Nhóm tín hiệu | Câu hỏi vận hành | Ví dụ kết luận có thể rút ra | Điều cần đo thêm |
| --- | --- | --- | --- |
| Broker metrics | Kafka có nhận, lưu, sao chép và phục vụ dữ liệu ổn định không? | Một broker thiếu dung lượng hoặc một partition mất khả năng phục vụ | Consumer bị ảnh hưởng nào và dữ liệu đến đích chậm bao lâu |
| Consumer lag | Consumer group đang ở cách mốc tham chiếu của partition bao xa? | Group tạo hóa đơn đang tụt lại ở partition 2 | Tác vụ đã hoàn thành nghiệp vụ chưa và nguyên nhân tụt lại |
| Độ trễ đầu cuối | Một sự kiện mất bao lâu để đến điểm kết thúc được chọn? | Đơn hàng cần 90 giây để có kết quả ghi hóa đơn | Thời gian nằm ở hàng đợi, xử lý, retry hay hệ thống đích |

Hãy đặt một tiêu đề đo lường cụ thể: “Từ lúc API chấp nhận đơn hàng đến lúc hóa đơn được lưu bền vững”. Nếu bảng điều khiển chỉ ghi “latency”, người trực có thể hiểu nhầm độ trễ xử lý trong một hàm thành thời gian của toàn bộ chuỗi.

Ví dụ phản chứng hữu ích: producer bị lỗi trước khi gửi Kafka. Broker không quá tải, lag có thể bằng 0, nhưng không có đơn hàng mới đến worker. Vì vậy, trạng thái tốt của nền tảng và hàng đợi cần đi cùng bằng chứng rằng nguồn đang tạo dữ liệu và đích đang tạo kết quả.

## 2. Broker metrics mô tả sức khỏe của nền tảng truyền tin

Với Kafka tự quản lý, Datadog Kafka Broker integration lấy dữ liệu JMX qua JMXFetch; kiểm tra `kafka` xuất hiện trong phần JMXFetch của Agent status. Tích hợp này và Kafka Consumer integration có mục đích thu thập khác nhau. Với Amazon MSK, sử dụng tích hợp MSK phù hợp thay vì áp nguyên cấu hình Kafka Broker. [Tài liệu Kafka Broker](https://docs.datadoghq.com/integrations/kafka/).

### 2.1. Đọc theo năng lực, lỗi và khả năng phục vụ

Có thể tổ chức phần broker thành bốn cụm:

| Cụm quan sát | Bằng chứng nên đặt cạnh nhau | Câu hỏi điều tra |
| --- | --- | --- |
| Lưu lượng | Bản tin vào, byte vào/ra, thay đổi theo topic | Có đợt tăng tải, producer im lặng hay thay đổi kích thước payload không? |
| Độ bền và khả dụng | Partition offline, tình trạng replica, broker thay đổi trạng thái | Đọc/ghi có bị gián đoạn hoặc khả năng chịu lỗi có suy giảm không? |
| Năng lực tài nguyên | Dung lượng đĩa, I/O, CPU, bộ nhớ và GC | Tài nguyên nào đã gần giới hạn trước khi độ trễ tăng? |
| Thực thi yêu cầu | Độ trễ, hàng đợi yêu cầu, lỗi và throttling | Broker phục vụ chậm hay phía ứng dụng gửi/nhận chậm? |

Datadog có các metric như `kafka.messages_in.rate`, `kafka.net.bytes_in.rate` và `kafka.log.partition.size`; kiểm tra đơn vị và các tag thực tế trước khi ghép biểu đồ. Apache Kafka công bố riêng nhóm metric broker và client; tên MBean có chữ consumer không đồng nghĩa metric đó được broker xuất ra. [Danh mục metric Kafka Broker](https://docs.datadoghq.com/integrations/kafka/), [Apache Kafka: Monitoring](https://kafka.apache.org/41/operations/monitoring/).

Trong tình huống học tập, broker nhận 15.000 bản tin/giây, tài nguyên bình thường và không có lỗi phục vụ. Một consumer group chỉ tiến triển khoảng 10.000 offset/giây. Dữ liệu này gợi ý kiểm tra group và hệ thống đích trước khi tăng cấu hình broker. Đây là giả thuyết điều tra; cần kiểm tra thêm tốc độ theo partition và ý nghĩa của tiến triển offset.

Ở tình huống khác, nhiều group cùng tăng lag ngay sau một đợt lỗi đĩa trên broker. Bằng chứng liên nhóm khiến giả thuyết lỗi nền tảng mạnh hơn. Dù vậy, cần đối chiếu các partition do broker đó phục vụ thay vì kết luận toàn cluster bị lỗi từ một biểu đồ CPU.

### 2.2. Những phép suy luận dễ sai

- CPU broker thấp không chứng minh mọi thao tác đọc/ghi đều nhanh; cần xem I/O, mạng, lỗi và độ trễ yêu cầu.
- Lưu lượng vào giảm không tự chứng minh nhu cầu người dùng giảm; producer hoặc tuyến thu thập metrics có thể ngừng hoạt động.
- Số bản tin đang được giữ trong topic không bằng số bản tin chưa xử lý của một consumer group.
- Replica lag và consumer lag thuộc hai quan hệ khác nhau: sao chép giữa các replica và tiến triển của ứng dụng tiêu thụ.
- Thay đổi metadata của KRaft không phải phép đo thời gian hoàn thành đơn hàng.

Vận dụng: khi biểu đồ broker có một đường tên chứa `lag`, phải mở mô tả metric, nguồn phát và tag trước khi đặt nó vào ô “đơn hàng đang chờ”.

## 3. Consumer lag cần có mốc offset và consumer group

### 3.1. Công thức phải thống nhất quy ước

Đối với ví dụ Kafka đơn giản, dùng:

```text
H(p)    = offset tham chiếu phía broker của partition p
C(g,p)  = committed offset của group g tại partition p
L(g,p)  = H(p) - C(g,p)
```

Ở đây `H` và `C` cùng dùng quy ước vị trí tiếp theo, không lấy một bên là offset bản tin cuối rồi trừ một bên là vị trí tiếp theo. Datadog Kafka Consumer check đọc offset consumer được lưu và high-water offset phía broker để tính `kafka.consumer_lag`; đây là gauge, không phải một counter tăng mãi. [Tài liệu Kafka Consumer](https://docs.datadoghq.com/integrations/kafka-consumer/).

Ví dụ một partition có các bản tin liên tiếp từ offset 0 đến 999:

```text
H = 1.000
C = 920

Lag theo committed offset = 1.000 - 920 = 80 offset
```

Nếu quy trình chỉ commit sau khi xử lý xong, mốc 920 biểu thị lần phục hồi sẽ bắt đầu ở 920. Không được hiểu rằng “đã xử lý xong bản tin 920” rồi tính thêm hoặc bớt một bản tin tùy ý.

Apache Kafka phân biệt `position`, tự tiến khi `poll()` trả dữ liệu, và committed position dùng khi khôi phục. Offset cũng có thể không liên tiếp, chẳng hạn do compaction hoặc transaction. Vì vậy, chênh lệch offset không phải lúc nào cũng là số bản tin nghiệp vụ đang tồn. [KafkaConsumer: Offsets and Consumer Position](https://kafka.apache.org/41/javadoc/org/apache/kafka/clients/consumer/KafkaConsumer.html).

### 3.2. Vị trí đã đọc khác với vị trí đã commit

Bổ sung `P(g,p)`: vị trí đọc hiện tại của client.

```text
H = 1.000
P = 990
C = 920

Khoảng cách theo vị trí đọc     = 10
Khoảng cách theo committed mốc  = 80
```

Hai con số đều có thể hợp lệ. Nếu consumer đã lấy dữ liệu vào bộ nhớ nhưng chưa hoàn thành batch, khoảng cách theo vị trí đọc nhỏ hơn khoảng cách theo commit.

Chỉ số client Kafka `records-lag-max` dựa trên current offset, không phải committed offset. Khi đối chiếu chỉ số này với một phép đo bên ngoài dựa trên commit, cần ghi rõ khác biệt mốc đo. [Apache Kafka: Consumer monitoring](https://kafka.apache.org/41/operations/monitoring/).

Từ ví dụ trên có ba khả năng cần phân biệt:

1. Worker đã xử lý tốt 70 bản tin nhưng đang chờ lịch commit; kết quả nghiệp vụ có thể đã xong.
2. Worker mới đọc 70 bản tin và đang chờ ghi database; công việc còn nằm trong ứng dụng.
3. Worker commit sớm rồi chuyển sang một hàng đợi nội bộ; lag theo commit giảm trong khi backlog nghiệp vụ vẫn tăng.

Do đó, một dashboard có thể cần cả offset lag, số tác vụ đang xử lý và số kết quả được lưu thành công. Không có một cách đọc chung cho mọi framework nếu chưa biết thời điểm commit của ứng dụng.

### 3.3. Topic không có một lag duy nhất cho mọi người dùng

Một topic có thể phục vụ group `billing`, `analytics` và `fraud-check`. Mỗi group có tiến triển riêng; group analytics chậm không tự chứng minh group billing chậm.

Trong mô hình consumer group thông thường, các partition được phân công cho thành viên trong cùng group. Vì thế, thêm consumer chưa chắc giúp một partition nóng xử lý nhanh hơn; cần hiểu cơ chế xử lý và phân phối khóa. [KafkaConsumer: Consumer Groups](https://kafka.apache.org/41/javadoc/org/apache/kafka/clients/consumer/KafkaConsumer.html).

Bộ khóa điều tra hữu ích cho ví dụ này là:

```text
môi trường + cluster + topic + consumer_group + partition
```

Nếu hai cluster cùng có topic `orders.created`, chỉ lọc theo topic có thể làm trộn hai sự cố khác nhau. Tag định danh cluster cần thống nhất giữa biểu đồ broker, lag và runbook.

## 4. Tổng lag, partition chậm nhất và tốc độ thay đổi

### 4.1. Một trung bình có thể che partition nóng

Giả sử group `billing` có dữ liệu:

| Partition | Offset tham chiếu | Committed offset | Lag |
| --- | ---: | ---: | ---: |
| 0 | 100.000 | 99.990 | 10 |
| 1 | 100.000 | 99.990 | 10 |
| 2 | 500.000 | 410.000 | 90.000 |
| 3 | 100.000 | 99.990 | 10 |

Các giá trị dẫn xuất:

```text
Tổng lag          = 90.030 offset
Lag partition max = 90.000 offset
Lag trung bình    = 22.507,5 offset
```

Nếu hệ thống có thêm 96 partition gần như không lag, trung bình trên 100 partition chỉ còn khoảng 900 offset. Một partition vẫn mắc kẹt với 90.000 offset. Vì vậy, nên nhìn đồng thời tổng group và partition lớn nhất.

Tổng theo các partition trong cùng group diễn tả khối lượng vị trí còn cách mốc tham chiếu. Tổng qua nhiều group diễn tả nhiều nghĩa vụ đọc riêng; nó có thể đếm cùng một bản tin nhiều lần. Hãy đặt nhãn “tổng lag của các group đã chọn” nếu thật sự cần tổng đó.

Đừng cộng lag gauge qua từng thời điểm để gọi là “số bản tin lỗi trong ngày”. Một bản tin chờ 10 phút sẽ xuất hiện lặp lại qua nhiều lần lấy mẫu. Diện tích dưới đường backlog có thể có ý nghĩa nghiên cứu riêng, nhưng đơn vị là offset nhân thời gian, không phải số bản tin duy nhất.

### 4.2. Lag tăng hay giảm quan trọng hơn một ảnh chụp

Với cùng phạm vi partition/group và một khoảng ổn định:

```text
Độ dốc lag gần đúng
  = tốc độ tăng mốc broker - tốc độ tăng mốc consumer
```

Ví dụ:

```text
Tốc độ vào           = 6.000 offset/giây
Tốc độ commit        = 5.000 offset/giây
Lag tăng gần đúng    = 1.000 offset/giây

Sau 60 giây, lag tăng khoảng 60.000 offset
```

Đây là mô hình đơn giản cho dữ liệu liên tiếp, không reset hoặc tái tạo topic. Tốc độ tăng commit là tốc độ tiến triển mốc, chưa tự động bằng số kết quả nghiệp vụ thành công. Đợt commit theo batch cũng có thể làm đường lag có hình răng cưa.

Nếu luồng vào dừng, một worker ngừng tiến triển có thể giữ lag cố định thay vì lag tiếp tục tăng. Cảnh báo chỉ dựa trên độ dốc dương sẽ bỏ sót trường hợp này. Cần quan sát cả mức tồn, tuổi dữ liệu và dấu hiệu tiến triển của consumer.

### 4.3. Thời gian dọn backlog cần công suất dư

Giả sử lag là 120.000 offset và dữ liệu liên tiếp:

```text
Tốc độ vào                    = 6.000 offset/giây
Tốc độ xử lý có thể duy trì    = 8.000 offset/giây
Công suất dư                  = 2.000 offset/giây

Thời gian dọn backlog gần đúng
  = 120.000 / 2.000
  = 60 giây
```

Phép chia `120.000 / 8.000 = 15 giây` bỏ qua dữ liệu mới tiếp tục đến. Nếu tốc độ vào bằng hoặc lớn hơn tốc độ xử lý, công thức công suất dư không cho một thời gian hồi phục hữu hạn.

Để dùng ước lượng này trong điều tra, ghi lại giả thiết: cấu hình không đổi, tốc độ đủ ổn định, partition không lệch tải nghiêm trọng, không có retry tạo thêm công việc và hệ thống đích chịu được tốc độ đó. Một con số dự báo không có giả thiết dễ khiến nhóm vận hành chờ đợi một sự hồi phục sẽ không xảy ra.

## 5. Lag theo offset không tự đổi thành độ trễ theo giây

### 5.1. Cùng số lượng nhưng tuổi dữ liệu khác nhau

Hai group đều chậm 10.000 offset:

| Tình huống giả định | Đặc điểm luồng | Cách đọc |
| --- | --- | --- |
| Luồng A | Vừa nhận burst 20.000 sự kiện trong một giây | Backlog có thể rất mới |
| Luồng B | Nhận một sự kiện mỗi giây trong nhiều giờ | Một phần backlog có thể rất cũ |
| Luồng C | Một bản tin gặp lỗi khiến partition không tiến | Số lượng nhỏ vẫn có thể làm trễ một khách hàng lâu |
| Luồng D | Consumer đã đọc, còn hàng nghìn tác vụ nội bộ | Offset lag có thể thấp dù công việc chưa xong |

Phép chia `lag / tốc độ vào` chỉ cho một ước lượng dựa trên giả thiết, không khôi phục lịch sử timestamp của từng bản tin. Khi tốc độ vào bằng 0, phép chia không có nghĩa; cũng không thể lấy kết quả đó làm p95 hay tuổi bản tin cũ nhất.

Ví dụ: 6.000 bản tin xuất hiện trong 2 giây rồi producer dừng 10 phút. Nếu chỉ lấy tốc độ vào của phút gần nhất, mẫu số bằng 0. Backlog vẫn có thật và tiếp tục già đi.

### 5.2. Phân biệt ba đại lượng thời gian

- **Tuổi bản tin chưa hoàn tất:** thời gian hiện tại trừ thời điểm bắt đầu đã chọn của một sự kiện còn chờ.
- **Độ trễ của bản tin đã đến điểm đo:** thời điểm ghi nhận tại điểm đo trừ thời điểm bắt đầu của chính bản tin đó.
- **Thời gian dự kiến dọn backlog:** dự báo từ khối lượng còn lại và công suất xử lý dư.

Ba đại lượng trả lời ba câu hỏi khác nhau: dữ liệu đang chờ cũ đến đâu, dữ liệu đã đi qua chậm bao lâu và khi nào hệ thống có thể bắt kịp.

Datadog công bố `kafka.estimated_consumer_lag` theo giây qua Data Streams Monitoring. Họ metric `data_streams.kafka.lag_seconds` và `data_streams.kafka.lag_messages` mô tả khoảng cách giữa hoạt động produce/consume được theo dõi. Không ghép các họ metric thành một đường mà chưa kiểm tra nguồn và mốc đo. [Kafka Consumer metrics](https://docs.datadoghq.com/integrations/kafka-consumer/), [DSM Metrics and Tags](https://docs.datadoghq.com/data_streams/metrics_and_tags/).

Đặt tên widget có đơn vị và nguồn rõ ràng, chẳng hạn “Lag đã commit — offset” và “Lag thời gian — DSM”. Tránh đổi nhãn offset thành giây chỉ bằng cách thay định dạng trục.

## 6. Độ trễ đầu cuối phải gắn với điểm bắt đầu và kết thúc

### 6.1. Lập hợp đồng đo trước khi chọn metric

Đối với bài toán hóa đơn, có thể định nghĩa các mốc:

```text
t0: API chấp nhận yêu cầu hợp lệ
t1: producer bắt đầu gửi sự kiện
t2: consumer nhận sự kiện
t3: kết quả hóa đơn được ghi bền vững
t4: thông báo được nhà cung cấp xác nhận tiếp nhận
```

Từ đó:

```text
Trễ từ gửi đến nhận       = t2 - t1
Thời gian xử lý hóa đơn   = t3 - t2
Trễ nghiệp vụ hóa đơn     = t3 - t0
Trễ đến bên nhận thông báo = t4 - t0
```

Một phép đo dừng ở `t2` không bao gồm thời gian ghi database. Một xác nhận ở `t4` cũng chưa chắc là thời điểm người dùng đọc được thông báo. Ranh giới phải phản ánh đúng điều hệ thống quan sát được.

“Hợp đồng đo” tối thiểu nên ghi:

| Thuộc tính | Ví dụ của bài học |
| --- | --- |
| Tập sự kiện | Đơn hàng được API chấp nhận và yêu cầu tạo hóa đơn |
| Bắt đầu | Thời điểm API xác nhận chấp nhận |
| Kết thúc thành công | Kết quả hóa đơn được lưu bền vững |
| Đơn vị | Giây |
| Lần xử lý | Một kết quả cuối cùng cho mỗi sự kiện logic |
| Retry | Giữ thời điểm bắt đầu gốc để đo tổng thời gian chờ |
| Replay | Phân loại riêng với luồng trực tuyến |
| Thất bại/chưa xong | Có số lượng và tuổi chờ bổ sung |

Các định nghĩa trên là lựa chọn thiết kế của ví dụ, không phải các tag hoặc ranh giới tự có của mọi tích hợp.

### 6.2. DSM đo đoạn đường được theo dõi

Trong `data_streams.latency`, `pathway_type:full` đo từ nguồn dữ liệu đến điểm cuối được theo dõi; `edge` mô tả đoạn giữa hai dịch vụ; `partial_edge` có một phía chưa được biết; `internal` mô tả khoảng consume đến produce tiếp theo trong dịch vụ. Hai tag `start` và `end` xác định phạm vi. [DSM Metrics and Tags](https://docs.datadoghq.com/data_streams/metrics_and_tags/).

Nếu một pathway kết thúc khi `billing-worker` nhận bản tin, không nên đặt nhãn “hóa đơn đã lưu”. Với yêu cầu nghiệp vụ ở `t3`, cần đối chiếu checkpoint thực tế và có thể bổ sung metric ứng dụng tại chỗ xác nhận ghi thành công.

Data Streams Monitoring dùng instrumentation tại client và có yêu cầu SDK tương thích; chỉ có broker metrics không tạo đủ phép đo xuyên pipeline. Tài liệu DSM cũng lưu ý một số luồng xử lý đa luồng cần manual instrumentation để đo chính xác. [Tổng quan và giới hạn DSM](https://docs.datadoghq.com/data_streams/).

Một span APM của truy vấn database giúp giải thích đoạn xử lý chậm, nhưng độ dài span đó không tự bao gồm thời gian bản tin nằm chờ trước khi consumer nhận. Khi điều tra, dùng trace để xác định đoạn tiêu tốn thời gian trong phạm vi đã instrument, rồi đối chiếu với metrics hàng đợi và pathway.

### 6.3. Đồng hồ, retry và nhánh xử lý có thể đổi ý nghĩa phép đo

Nếu tự đo bằng timestamp truyền qua nhiều máy, các đồng hồ cần đồng bộ. Phép trừ wall-clock giữa hai máy lệch giờ có thể cho giá trị sai, thậm chí âm. Đồng hồ đơn điệu phù hợp để đo một khoảng trong cùng tiến trình nhưng không thể gửi giá trị đơn điệu của máy A sang máy B rồi trừ trực tiếp.

Không mặc định timestamp của record Kafka là thời điểm phát sinh nghiệp vụ. Cần biết trường nào biểu thị tạo sự kiện, trường nào biểu thị phát lại hoặc thời điểm hệ thống lưu nhận. Kafka có cấu hình kiểu timestamp của bản tin; kiểm tra cấu hình topic thay vì suy từ tên trường. [Apache Kafka: Topic configuration](https://kafka.apache.org/41/configuration/topic-configs/).

Với retry, nếu mỗi lần thử lại đặt lại thời điểm bắt đầu, biểu đồ có thể chỉ còn thời gian của lần thử cuối. Ví dụ đơn hàng chờ 10 phút trước lần retry thành công trong 100 ms: khách hàng đã chờ hơn 10 phút, dù metric theo lần thử chỉ báo 100 ms.

Với một sự kiện tách sang hai nhánh, định nghĩa rõ kết thúc là nhánh nào hoặc khi cả hai nhánh hoàn tất. Nếu chỉ đo nhánh email nhanh, không thể dùng kết quả để cam kết nhánh ghi sổ kế toán.

## 7. Percentile cần đi cùng tiến triển và số lượng

### 7.1. Một kết quả nhanh không đại diện cho bản tin mắc kẹt

Giả sử trong một phút:

```text
9.900 sự kiện hoàn tất trong 0,2 giây
100 sự kiện vẫn đang chờ, đã quá 5 phút
```

Nếu chỉ phát metric khi hoàn tất, 100 sự kiện chưa xong chưa đóng góp mẫu độ trễ cuối cùng. p95 của tập hoàn tất có thể vẫn rất tốt. Đây là hệ quả của cách chọn mẫu đo, không chứng minh 100 sự kiện kia đáp ứng mục tiêu.

Vì vậy, một phần theo dõi độ trễ nên đi cùng:

- Số sự kiện được chấp nhận tại nguồn.
- Số kết quả hoàn tất thành công.
- Số lỗi cuối cùng hoặc bản tin chuyển sang luồng xử lý lỗi.
- Khối lượng chưa hoàn tất và tuổi chờ, nếu ứng dụng đo được.
- Tình trạng instrumentation và sự hiện diện của dữ liệu quan sát.

Đối chiếu các số đếm cần cùng tập sự kiện và chính sách chống trùng. Trong một hệ thống có lọc, gộp hoặc tách sự kiện, số bản tin vào và số bản tin ra không nhất thiết phải bằng nhau. Cần viết quan hệ kỳ vọng trước khi dùng chênh lệch đó làm cảnh báo.

### 7.2. Đừng cộng hoặc lấy trung bình các p95

Ví dụ hai đoạn liên tiếp A và B. Những sự kiện chậm nhất ở A chưa chắc cũng chậm nhất ở B. Vì vậy:

```text
p95(A + B) không suy ra bằng p95(A) + p95(B)
```

Tương tự, lấy trung bình p95 của từng worker không cho p95 của toàn bộ tập sự kiện. Một worker xử lý 10 mẫu và một worker xử lý 100.000 mẫu không có trọng số bằng nhau.

Datadog distribution hỗ trợ tính percentile trên các mẫu được tổng hợp, và tính năng percentile cần được bật cho metric phù hợp. Với metric tự tạo, nên gửi mẫu độ trễ dưới dạng distribution thay vì gửi “p95 đã tính sẵn” rồi tiếp tục lấy trung bình ở dashboard. [Distribution metrics](https://docs.datadoghq.com/metrics/distributions/).

Đối với mục tiêu “99% đơn hàng được tạo hóa đơn dưới 30 giây”, p99 độ trễ là một góc nhìn. Để đánh giá đầy đủ, phải định nghĩa cả sự kiện thất bại, sự kiện chưa hoàn tất quá hạn và mẫu số của mục tiêu; một percentile của tập thành công không tự chứa các trường hợp đó.

## 8. Thu thập ba lớp tín hiệu trong Datadog

### 8.1. Cấu hình lag có phạm vi hẹp cho bài thực hành

Ví dụ cấu hình cho môi trường Kafka lab đã có Datadog Agent:

```yaml
# conf.d/kafka_consumer.d/conf.yaml
init_config: {}

instances:
  - kafka_connect_str:
      - kafka-1.lab.internal:9092
      - kafka-2.lab.internal:9092
    consumer_groups:
      billing:
        orders.created: []
    tags:
      - env:lab
      - kafka_cluster:orders-lab
      - team:commerce
```

Đây là ví dụ lab dùng listener đã được chuẩn bị, chưa chứa cấu hình SASL/TLS. `kafka_cluster` ở đây là tag tự quy ước, không phải cam kết mọi nguồn đều xuất tag này. Khi triển khai trong môi trường có bảo mật, bổ sung cơ chế xác thực tương thích và quyền quan sát đúng phạm vi; không hạ bảo mật để làm ví dụ chạy.

Trong cấu hình mẫu chính thức, danh sách partition rỗng cho phép lấy các partition của topic được chọn; `tags` gắn tag lên dữ liệu instance. Đối chiếu file mẫu theo phiên bản integration đang cài. [Cấu hình Kafka Consumer chính thức](https://raw.githubusercontent.com/DataDog/integrations-core/master/kafka_consumer/datadog_checks/kafka_consumer/data/conf.yaml.example).

Sau khi nạp cấu hình theo cách vận hành Agent hiện có, kiểm tra:

```bash
sudo datadog-agent status
```

Tìm `kafka_consumer`, xem lỗi kết nối/quyền và xác nhận `kafka.consumer_lag` xuất hiện cho đúng group. Tránh cho nhiều Agent cùng thu một cấu hình group không có chủ đích; ở Kubernetes, có thể tổ chức cluster check theo kiến trúc triển khai. [Xác minh Kafka Consumer integration](https://docs.datadoghq.com/integrations/kafka-consumer/).

Bài thực hành chỉ cần chọn một đầu mối thu lag cho phạm vi này. Nếu hai collector phát cùng số đo với hai host tag khác nhau, một phép `sum` có thể đếm hai lần. Không chữa hiện tượng trùng bằng cách đổi tùy tiện mọi biểu đồ sang `max`; cần xác định chủ sở hữu thu thập trước.

### 8.2. Instrument producer và consumer nếu cần DSM

Ví dụ dịch vụ Java đã có tracer được quản lý và Agent khả dụng:

```bash
export DD_SERVICE=billing-worker
export DD_ENV=lab
export DD_VERSION=lab-01
export DD_DATA_STREAMS_ENABLED=true
export DD_TRACE_REMOVE_INTEGRATION_SERVICE_NAMES_ENABLED=true

java -javaagent:/opt/datadog/dd-java-agent.jar -jar billing-worker.jar
```

Bật ở các dịch vụ produce/consume cần quan sát, không chỉ broker. Đây là mẫu khởi chạy trong môi trường lab; đường dẫn JAR và cách truyền biến phụ thuộc nền tảng. Tài liệu Java liệt kê Agent, tracer và thư viện tối thiểu cho từng công nghệ. [Thiết lập DSM cho Java](https://docs.datadoghq.com/data_streams/setup/language/java/).

Với Kafka, DSM truyền context qua header. Tài liệu hiện ghi nhận `kafka-clients` 3.7.x có giới hạn sinh lag; Kafka Streams Java cũng chỉ được hỗ trợ một phần. Do đó, “đã có trace” không đủ để kết luận mọi metric DSM đều phải xuất hiện. Kiểm tra ma trận theo thư viện và phiên bản thực tế. [DSM cho Kafka](https://docs.datadoghq.com/data_streams/setup/technologies/kafka/).

Nếu ứng dụng tạo bản tin mới nhưng bỏ các header cần thiết hoặc chuyển xử lý qua cấu trúc bất đồng bộ không được hỗ trợ, hãy xác minh continuity của pathway. Dữ liệu chỉ xuất hiện ở một đoạn nên được gắn nhãn theo đoạn đó.

Kafka Console là một khả năng bổ sung với yêu cầu triển khai riêng; không lấy việc bật cờ console làm bằng chứng ứng dụng đã được instrument cho độ trễ xuyên luồng. Tham khảo yêu cầu hiện hành trước khi bật trong môi trường thực. [Kafka Console setup](https://docs.datadoghq.com/data_streams/kafka/setup/).

### 8.3. Bổ sung phép đo nghiệp vụ khi ranh giới cần xa hơn

Nếu mục tiêu kết thúc tại database, có thể thiết kế metric ứng dụng:

```text
Tên: commerce.invoice.completion_latency_seconds
Loại: distribution
Mẫu: durable_completion_time - original_accepted_time
Tag hữu hạn: env, service, pipeline, outcome
```

Chỉ phát mẫu sau tín hiệu hoàn tất phù hợp với cơ chế lưu dữ liệu của ứng dụng. Đặt `original_accepted_time` theo hợp đồng đo; replay và timestamp không hợp lệ cần được phân loại, không âm thầm đặt thành 0.

Một datagram DogStatsD minh họa cách gửi mẫu distribution:

```text
commerce.invoice.completion_latency_seconds:12.4|d|#env:lab,service:billing-worker,pipeline:orders-to-invoice,outcome:success
```

`d` là kiểu distribution trong giao thức DogStatsD. Ví dụ chỉ minh họa payload; ứng dụng thực nên dùng client phù hợp và kiểm tra đường gửi tới Agent. [DogStatsD datagram format](https://docs.datadoghq.com/extend/dogstatsd/datagram_shell/).

Không gửi ID từng đơn hàng thành tag metric. ID có ích để tìm một sự kiện cụ thể trong logs/traces hoặc hệ thống nghiệp vụ; metric tổng hợp nên dùng các chiều ổn định, có số lượng giá trị kiểm soát được.

## 9. Truy vấn phải giữ đúng phạm vi và phép tổng hợp

Các truy vấn sau dùng tag lab đã khai báo ở trên. Cần kiểm tra tag đang có trong Metrics Explorer; không giả định một metric từ DSM, cloud integration và Agent đều mang cùng bộ tag.

### 9.1. Tổng lag trong một group

```text
sum:kafka.consumer_lag{env:lab,kafka_cluster:orders-lab,consumer_group:billing} by {topic}
```

Mục đích: quan sát tổng lag theo topic của group đã chọn, với điều kiện không thu trùng. Kết quả giữ đơn vị offset/message lag theo nguồn metric, không phải tổng số đơn hàng duy nhất.

### 9.2. Partition chậm nhất

```text
max:kafka.consumer_lag{env:lab,kafka_cluster:orders-lab,consumer_group:billing} by {topic}
```

Mục đích: thấy lag lớn nhất giữa các partition trong từng topic. Để tìm thủ phạm, mở thêm biểu đồ:

```text
max:kafka.consumer_lag{env:lab,kafka_cluster:orders-lab,consumer_group:billing} by {topic,partition}
```

Biểu đồ đầu gọn để trực vận hành; biểu đồ thứ hai phục vụ khoanh vùng. Nếu đổi group hoặc cluster trong bộ lọc, phải kiểm tra phạm vi tất cả widget liên quan.

### 9.3. Độ trễ theo pathway

Nếu metric đã có và percentile được hỗ trợ/bật cho phạm vi đang dùng:

```text
p95:data_streams.latency{env:lab,start:orders-api,end:billing-worker,pathway_type:full}
```

Ví dụ này đo đoạn được DSM ghi nhận đến `billing-worker`. Chú thích widget phải ghi đúng điểm kết thúc. Nếu `orders-api` không thực sự là nguồn của pathway được instrument, truy vấn có thể không có dữ liệu; không đổi bộ lọc cho đến khi có một đường xanh mà bỏ qua ý nghĩa.

Để quan sát metric nghiệp vụ tự tạo ở phần trước:

```text
p95:commerce.invoice.completion_latency_seconds{env:lab,pipeline:orders-to-invoice,outcome:success}
```

Hai đường có thể khác nhau vì khác ranh giới và tập mẫu. Không lấy hiệu hai percentile để khẳng định “thời gian database”; cần phép đo trực tiếp hoặc trace phù hợp cho đoạn đó.

### 9.4. Hai phép tổng hợp cần đọc riêng

Trong một metric monitor, việc tổng hợp giữa các series và việc tổng hợp qua cửa sổ thời gian là hai lựa chọn khác nhau. Chọn `max by partition` rồi `avg over last 5 minutes` không có nghĩa “mọi điểm trong 5 phút đều vượt ngưỡng”. [Metric monitor](https://docs.datadoghq.com/monitors/types/metric/).

Ví dụ năm giá trị mỗi phút là `0, 0, 0, 0, 100.000`. Trung bình là 20.000, còn lớn nhất là 100.000. Cả hai đều đúng, nhưng một cái nhấn vào mức duy trì, cái kia nhấn vào đỉnh.

Không dùng `rate()` hoặc `as_rate()` để biến mọi lag gauge thành tốc độ xử lý. Muốn nghiên cứu độ dốc backlog, phải hiểu phép biến đổi, thời gian lấy mẫu, reset và nhiễu do commit; nhãn kết quả cũng phải là thay đổi lag theo thời gian.

## 10. Dashboard và cảnh báo theo mục đích vận hành

### 10.1. Một bố cục đủ để điều tra

| Khu vực | Nội dung | Cách sử dụng |
| --- | --- | --- |
| Tác động | Độ trễ đến đích nghiệp vụ, số hoàn tất, số lỗi, tuổi chờ | Xác định khách hàng hoặc dữ liệu bị ảnh hưởng |
| Tiến triển | Tổng lag group, partition max, tốc độ vào và tiến triển consumer | Phân biệt backlog mới, backlog tồn lâu và lệch partition |
| Nền tảng | Tài nguyên broker, khả dụng partition, replica và lỗi | Tìm giới hạn nền tảng có thể giải thích sự cố |
| Ứng dụng | Worker, GC, pool, gọi database/API, retry | Tìm đoạn xử lý gây chậm |
| Bối cảnh | Triển khai phiên bản, rebalance, thay đổi schema/cấu hình | Xác định sự kiện trùng thời gian cần kiểm chứng |

Để các biểu đồ có cùng mốc thời gian và múi giờ. Ghi cả đơn vị `ms` hoặc `s`; 5.000 ms và 5 s bằng nhau, nhưng một ngưỡng nhập sai đơn vị có thể lệch 1.000 lần.

Trong dashboard lab, có thể đặt ví dụ mục tiêu hóa đơn hoàn tất dưới 30 giây. Ngưỡng lag theo offset cần dựa trên tốc độ và phân bố thực tế; không có phép quy đổi cố định “1.000 offset luôn bằng 30 giây”.

### 10.2. Dùng nhiều loại cảnh báo có chủ đích

| Mục tiêu cảnh báo | Điều kiện minh họa | Nhóm xử lý chính |
| --- | --- | --- |
| Suy giảm khả dụng broker | Partition không phục vụ được | Đội nền tảng Kafka |
| Tụt tiến triển group | Lag lớn kéo dài hoặc một partition không tiến | Đội sở hữu consumer |
| Tác động nghiệp vụ | Độ trễ đến đích vượt mục tiêu | Đội sở hữu pipeline |
| Mắc kẹt ít bản tin | Tuổi chờ vượt hạn dù tổng lag nhỏ | Đội ứng dụng/nghiệp vụ |
| Mất nguồn quan sát | Metric kỳ vọng dừng xuất hiện | Đội thu thập và dịch vụ liên quan |
| Mất lưu lượng nguồn | Không có sự kiện khi lịch nghiệp vụ kỳ vọng có | Đội producer |

Datadog có template cho consumer lag theo thời gian, partition offline và nguy cơ lag gần retention. Xem template như điểm bắt đầu, rồi xác định cửa sổ, scope và người nhận theo hệ thống của mình. [Kafka monitors and automation](https://docs.datadoghq.com/data_streams/kafka/monitors_and_automation/).

Khi lag gần giới hạn lưu giữ, cần đánh giá khả năng mất dữ liệu chưa đọc, không chỉ vi phạm độ trễ. Không reset offset hoặc xóa backlog để làm biểu đồ giảm; các hành động đó đổi nghĩa dữ liệu và có thể bỏ công việc cần xử lý.

### 10.3. Missing data phải được hiểu riêng

Có thể xảy ra ba tình huống:

1. Producer hợp lệ không tạo sự kiện vì ngoài giờ nghiệp vụ.
2. Consumer không còn xuất dữ liệu vì tiến trình hoặc instrumentation bị lỗi.
3. Agent hoặc tuyến gửi telemetry bị gián đoạn.

Chúng có thể đều tạo khoảng trống trên một biểu đồ nhưng cần phản ứng khác nhau. Với metric luôn được kỳ vọng tồn tại, cấu hình missing-data behavior rõ ràng. Datadog lưu ý một monitor chưa từng thấy dữ liệu cho scope mới không tự phát hiện đầy đủ mọi nguồn chưa xuất hiện. [Cấu hình No data](https://docs.datadoghq.com/monitors/configuration/).

Không đặt missing latency thành 0 để thể hiện “không có bản tin chậm”. Khi không có mẫu hoàn tất, cần xem lưu lượng, tiến triển và health trước khi kết luận. Cũng không áp cảnh báo mất lưu lượng 24/7 cho một topic chỉ dùng theo lịch hằng ngày mà chưa xét lịch đó.

## 11. Bài thực hành: tạo ba kiểu chậm trong môi trường lab

Mục tiêu thực hành là đọc các tín hiệu và giải thích khác biệt, không tối ưu broker hoặc thay đổi dữ liệu sản xuất.

### 11.1. Chuẩn bị

Sử dụng pipeline lab có:

- Một topic `orders.created` và group `billing`.
- Producer tạo tải có kiểm soát, ví dụ 100 bản tin/giây.
- Consumer có thể điều chỉnh thời gian xử lý trong cấu hình lab.
- Điểm kết thúc hóa đơn được định nghĩa rõ.
- Datadog thu broker metrics, lag và phép đo độ trễ phù hợp.
- Logs có mã liên kết sự kiện ở dạng đã được phép sử dụng.

Ghi lại trước thử nghiệm: số partition, số worker, chính sách commit, nguồn timestamp, phiên bản ứng dụng và thời gian thu thập metrics. Không cần đọc nội dung nhạy cảm của bản tin để so sánh backlog.

Một bảng ghi kết quả:

| Thử nghiệm | Broker | Lag group/partition | Độ trễ đến đích | Số hoàn tất | Giải thích |
| --- | --- | --- | --- | --- | --- |
| Bình thường | Ghi giá trị | Ghi giá trị | Ghi giá trị | Ghi giá trị | Ghi giả thiết |
| Tạm dừng consumer | Ghi giá trị | Ghi giá trị | Ghi giá trị | Ghi giá trị | Ghi giả thiết |
| Làm chậm xử lý | Ghi giá trị | Ghi giá trị | Ghi giá trị | Ghi giá trị | Ghi giả thiết |
| Chậm sau điểm đọc | Ghi giá trị | Ghi giá trị | Ghi giá trị | Ghi giá trị | Ghi giả thiết |

### 11.2. Thử nghiệm A: dừng consumer, giữ producer

Tạm dừng consumer bằng cơ chế quản lý môi trường lab. Giữ producer gửi 100 bản tin/giây trong 60 giây, nếu môi trường đủ tài nguyên và không phát sinh lỗi.

Kỳ vọng trong mô hình đơn giản: lag tăng khoảng 6.000 offset trên tổng các partition được theo dõi. Broker có thể vẫn bình thường. Metric hoàn tất giảm hoặc dừng, còn percentile của tập hoàn tất có thể không có mẫu mới.

Bật lại consumer, quan sát lag và tốc độ hoàn tất. Nếu consumer xử lý 150 bản tin/giây trong khi producer vẫn tạo 100, công suất dư là 50; dự kiến cần khoảng 120 giây để dọn 6.000 bản tin, với các giả thiết đã nêu.

Ghi cả khác biệt giữa kỳ vọng và đo được: commit theo batch, thời gian khởi động, rebalance, lệch partition hoặc độ trễ telemetry có thể làm đường thực tế khác mô hình.

### 11.3. Thử nghiệm B: tăng thời gian xử lý phía consumer

Ở cấu hình lab, thêm một khoảng chờ có kiểm soát trước khi ghi kết quả. Giữ nguyên tốc độ producer.

Nếu commit nằm sau hoàn tất, lag theo commit có thể tăng. Nếu consumer đã đọc trước nhiều dữ liệu, lag theo vị trí đọc có thể thấp hơn. Broker metrics chưa nhất thiết đổi đáng kể.

Mở APM trace hoặc logs đã có để xác định thời gian nằm ở đoạn worker nào. Nếu chỉ nhìn broker, ta khó giải thích vì sao thời gian hoàn tất tăng.

Kết thúc thử nghiệm, trả thời gian xử lý về mức ban đầu. Xác nhận backlog đang giảm và kết quả nghiệp vụ tiếp tục được tạo, không chỉ tiến trình đã khởi động lại.

### 11.4. Thử nghiệm C: công việc tiếp tục sau mốc đọc/commit

Dùng một chế độ lab đã được thiết kế sẵn: worker đọc và chuyển công việc vào một bước bất đồng bộ nội bộ; bước ghi kết quả bị làm chậm. Không sửa chính sách commit sản xuất để tạo thử nghiệm này.

Quan sát ba nhóm:

```text
Broker: có thể bình thường
Offset lag: có thể nhỏ
Công việc nội bộ và độ trễ đến đích: tăng
```

Giải thích điểm đo nào đã bị vượt qua và điểm nào chưa. Nếu DSM pathway chỉ dừng tại thao tác nhận bản tin, kết quả đó không bao gồm toàn bộ bước ghi phía sau. Đối chiếu với metric hoàn tất nghiệp vụ.

Bài thực hành đạt mục tiêu khi người học có thể giải thích sự khác nhau bằng ranh giới đo, không coi một bộ metrics là sai chỉ vì nó khác bộ còn lại.

### 11.5. Kết thúc thực hành

Dừng tải thử, khôi phục cấu hình lab và kiểm tra tiến triển của group. Ghi lượng kết quả thành công, lỗi, bản tin còn tồn và thời điểm hoàn tất. Đánh dấu các replay hoặc dữ liệu thử để lần xem dashboard sau không hiểu đó là lưu lượng thực.

Sản phẩm học tập là một ảnh chụp hoặc ghi chép có phạm vi, thời gian, đơn vị và giả thiết, kèm kết luận như: “Broker không cho thấy giới hạn rõ ràng; partition 2 của group billing không tiến, trong khi worker đang chờ database”. Kết luận này cho biết bước điều tra tiếp theo mà không khẳng định quá mức dữ liệu.

## 12. Một quy trình điều tra ngắn khi có cảnh báo

### Bước 1: Xác nhận dữ liệu quan sát đáng tin

Kiểm tra time range, scope, đơn vị, thời điểm dữ liệu mới nhất và việc thay đổi tag sau deploy. Một đường biến mất ngay khi đổi `service` có thể là đổi định danh, không phải hồi phục.

### Bước 2: Xác định tác động và ranh giới

Hỏi dữ liệu bị trễ đến đâu: chưa đọc khỏi Kafka, đã đọc nhưng chưa lưu, hay đã lưu nhưng chưa chuyển sang hệ thống kế tiếp? Đối chiếu số kết quả và tuổi chờ với mục tiêu đã định nghĩa.

### Bước 3: Khoanh group và partition

So tổng lag, partition max và xu hướng. Kiểm tra phân công worker, rebalance, lỗi lặp lại và thay đổi phân phối khóa. Nếu một partition nóng, thêm replica không mặc nhiên giải quyết được.

### Bước 4: Đối chiếu broker, ứng dụng và hệ thống đích

| Mẫu bằng chứng | Giả thuyết cần kiểm chứng | Kiểm tra tiếp theo |
| --- | --- | --- |
| Nhiều group cùng trễ, broker có lỗi phục vụ | Sự cố nền tảng hoặc tuyến mạng chung | Partition/broker bị ảnh hưởng, logs lỗi và tài nguyên |
| Một group trễ, broker ổn định | Worker hoặc hệ thống đích của group | Pool, GC, truy vấn/API và retry |
| Một partition trễ rõ rệt | Lệch khóa hoặc bản tin gây chặn | Phân bố dữ liệu, logs lỗi theo partition |
| Lag thấp, độ trễ nghiệp vụ cao | Công việc sau mốc đọc/commit | Hàng đợi nội bộ và bước hoàn tất |
| Lag giảm rất nhanh sau đổi cấu hình | Bắt kịp hoặc thay đổi offset/scope | Kết quả thực, lịch sử thay đổi và mốc offset |
| Độ trễ tốt nhưng không còn kết quả mới | Tập mẫu không phản ánh dữ liệu đang chờ | Lưu lượng nguồn, backlog và health thu thập |

### Bước 5: Chọn hành động có bằng chứng

Có thể cần sửa truy vấn chậm, điều chỉnh giới hạn downstream, thay đổi phân phối khóa hoặc tăng công suất worker. Đánh giá ảnh hưởng lên hệ thống đích: nhiều worker hơn có thể làm database quá tải.

Không dùng reset offset như một thao tác “xóa cảnh báo”. Nếu cần bỏ qua hoặc phát lại dữ liệu, đó là quyết định về xử lý dữ liệu với phạm vi, người chịu trách nhiệm và cách đối chiếu kết quả riêng.

### Bước 6: Xác nhận hồi phục ở cả ba lớp

Một hồi phục có cơ sở cần cho thấy nền tảng phục vụ ổn định, group tiếp tục tiến và kết quả đến đích đúng mục tiêu. Nếu lag giảm vì producer ngừng mà không còn đơn hàng mới được chấp nhận, pipeline chưa đáp ứng chức năng mong muốn.

## 13. Tag, khối lượng thu thập và chi phí

Dùng những chiều thật sự phục vụ câu hỏi vận hành:

| Chiều | Cách dùng |
| --- | --- |
| `env` | Tách lab, staging và production |
| Định danh cluster | Tránh trộn các topic cùng tên ở nhiều cluster |
| `topic`, `consumer_group` | Tìm nghĩa vụ tiêu thụ và đội sở hữu |
| `partition` | Điều tra lệch tải và điểm mắc kẹt |
| `service`, `version` | Đối chiếu thay đổi ứng dụng trong dữ liệu có các tag này |
| `pipeline` | Nhãn hữu hạn cho metric nghiệp vụ tự thiết kế |

Chọn một topic, một group và tập partition cần thiết trước khi mở tự động khám phá toàn bộ. Giữ biểu đồ tổng hợp gọn cho người trực, còn chi tiết partition phục vụ khoanh vùng.

Custom metric được định danh bằng tên và tổ hợp giá trị tag, bao gồm host. Vì vậy, đưa `order_id`, `message_id` hoặc timestamp độc nhất vào tag có thể làm số series tăng rất nhanh. [Custom metrics](https://docs.datadoghq.com/metrics/custom_metrics/).

Ví dụ một metric có 2 môi trường, 3 pipeline và 2 outcome có tối đa 12 tổ hợp nếu các chiều độc lập và đều phát sinh. Thêm một tag có hàng triệu ID sẽ đổi quy mô hoàn toàn. Con số thực còn phụ thuộc tag bổ sung và cách thu thập; dùng phép tính này để dự kiến, không làm hóa đơn chi phí.

Đối với logs, ưu tiên dữ liệu chẩn đoán cần thiết: tên group, topic, partition, kiểu lỗi, thời gian xử lý và mã liên kết được phép dùng. Không ghi mọi payload chỉ để có thể tìm một bản tin; xác định chính sách nội dung và thời gian giữ theo nhu cầu điều tra.

Các khả năng DSM và Kafka Console có điều kiện sản phẩm và triển khai riêng. Khi mở rộng, kiểm tra quyền sử dụng, nguồn metric, phạm vi được hỗ trợ và mức dữ liệu mới tạo ra; không suy rằng mọi metric nâng cao đều nằm sẵn trong cấu hình Agent cơ bản.

## 14. Tự kiểm tra cách hiểu

1. **Broker CPU thấp và lag tăng có mâu thuẫn không?**  
   Không. Consumer hoặc downstream có thể xử lý chậm; cần xem thêm phạm vi partition và bằng chứng ứng dụng.

2. **Hai biểu đồ báo lag 10 và lag 80 có thể cùng đúng không?**  
   Có, nếu chúng dùng mốc đọc và mốc commit khác nhau. Cũng phải kiểm tra scope và thời điểm lấy mẫu.

3. **10.000 offset lag tương ứng bao nhiêu giây?**  
   Chưa đủ dữ liệu để biết. Cần timestamp hoặc phép đo thời gian phù hợp; ước lượng từ tốc độ phải có giả thiết.

4. **Lag bằng 0 có chứng minh hóa đơn đã lưu không?**  
   Chỉ khi mốc tiến triển và cơ chế ứng dụng cho phép kết luận đó, đồng thời có bằng chứng kết quả. Việc đọc/commit tự nó chưa mô tả mọi bước phía sau.

5. **p95 của các sự kiện hoàn tất tốt có chứng minh không có sự kiện mắc kẹt không?**  
   Không. Sự kiện chưa hoàn tất có thể chưa tạo mẫu; phải xem tiến triển, số lượng và tuổi chờ.

6. **Có nên cộng p95 của từng đoạn thành p95 toàn pipeline không?**  
   Không. Cần đo hoặc tổng hợp trên dữ liệu phù hợp với toàn bộ đường đi và tập sự kiện.

7. **Sau khi scale worker, lag giảm nhưng database lỗi tăng thì đã hồi phục chưa?**  
   Chưa. Hồi phục phải bao gồm kết quả đến đích và sự ổn định của các thành phần liên quan.

Khi sử dụng Datadog cho luồng dữ liệu, hãy giữ ba câu hỏi song song: broker có phục vụ được không, consumer đã tiến đến đâu và dữ liệu đã tới đích đúng hạn chưa. Câu trả lời trở nên có ích khi mỗi đường biểu đồ đều ghi rõ nguồn, phạm vi, đơn vị và ranh giới đo.
