# Retention của Kafka và thời gian hấp thụ gián đoạn kho dữ liệu

Kafka có thể đứng giữa pipeline tiếp nhận trace và Jaeger v2 để hấp thụ lưu lượng khi kho dữ liệu OpenSearch, Elasticsearch hoặc backend trace tạm thời chậm hay không khả dụng. Trong mô hình này, Collector phía trước ghi trace vào Kafka; Collector/Jaeger v2 phía sau đọc message và ghi vào storage. Kafka giữ message trong một khoảng thời gian theo retention policy, giúp consumer có cơ hội xử lý lại sau khi backend phục hồi.

Retention không phải là dung lượng vô hạn và cũng không bảo đảm mọi message chưa được đọc sẽ được giữ cho đến khi consumer hoạt động trở lại. Kafka có thể xóa segment theo giới hạn thời gian hoặc dung lượng, kể cả khi consumer group còn lag. Vì vậy, thời gian hấp thụ gián đoạn phải được tính từ tốc độ ingest, dung lượng khả dụng, replication factor, retention.ms, retention.bytes và tốc độ xử lý backlog sau khi storage phục hồi.

## 1. Kafka làm buffer ở đâu trong kiến trúc Jaeger v2?

Một kiến trúc buffering phổ biến tách thành phần nhận trace khỏi thành phần ghi storage:

~~~text
Ứng dụng / OpenTelemetry SDK
             |
             | OTLP
             v
Collector phía trước
             |
        Kafka exporter
             |
             v
      Kafka topic
             |
       Kafka receiver
             |
       Jaeger v2 pipeline
             |
      storage exporter
             |
             v
       Trace storage
  (OpenSearch/Elasticsearch/...)
~~~

Collector phía trước đóng vai trò producer, chuyển trace thành message Kafka. Kafka lưu message trên các partition và consumer phía sau đọc theo offset. Consumer có thể là một pipeline Collector/Jaeger v2 có Kafka receiver, sau đó chuyển span đến storage exporter.

Jaeger v2 dựa trên kiến trúc OpenTelemetry Collector, nhưng không phải mọi binary đều đóng gói cùng một tập component. Kafka exporter/receiver phải có trong distribution hoặc custom build đang triển khai. Cần xác minh component, encoding và schema cấu hình của đúng bản dựng; không giả định một tên receiver hoặc exporter có sẵn trong mọi gói Jaeger.

Kafka tạo một lớp đệm giữa ingest và storage. Khi storage ngừng hoạt động, consumer có thể dừng hoặc retry, trong khi producer tiếp tục ghi vào Kafka nếu cluster Kafka còn khỏe và đủ dung lượng. Khi storage phục hồi, consumer đọc phần backlog còn trong retention và tiếp tục ghi.

## 2. Retention của Kafka là gì?

Retention là chính sách xác định Kafka giữ log record trong topic bao lâu hoặc đến giới hạn dung lượng nào. Với topic dùng cleanup policy delete, Kafka xóa các log segment cũ khi chúng đủ điều kiện theo retention policy.

Hai cấu hình quan trọng:

- retention.ms: thời gian tối đa mà segment được giữ trước khi đủ điều kiện xóa do tuổi dữ liệu.
- retention.bytes: giới hạn dung lượng log cho mỗi partition; khi vượt giới hạn, các segment cũ có thể bị xóa để giải phóng chỗ.

Retention theo thời gian và dung lượng có thể cùng được cấu hình. Điều kiện nào khiến segment đủ điều kiện xóa trước sẽ giới hạn thời gian buffer thực tế. Nếu retention.ms đặt 48 giờ nhưng retention.bytes bị chạm sau 5 giờ ingest, dữ liệu cũ có thể bị xóa sớm hơn 48 giờ.

Kafka xóa theo segment, không xóa từng record ngay tại thời điểm chính xác. Vì vậy, thời điểm giải phóng disk có thể trễ so với ngưỡng retention do segment rolling và chu kỳ kiểm tra. Không nên dựa vào độ trễ dọn segment như một phần capacity dự phòng.

## 3. Retention không phụ thuộc consumer đã đọc hay chưa

Một điểm quan trọng khi dùng Kafka làm buffer: retention policy của topic có thể xóa segment cũ dù consumer group chưa xử lý hết. Consumer offset và topic retention là hai cơ chế khác nhau.

Ví dụ:

- Topic giữ message tối đa 24 giờ.
- Storage ngừng hoạt động 30 giờ.
- Consumer group không thể ghi dữ liệu và lag tăng.
- Khi storage phục hồi, message đã quá hạn có thể đã bị Kafka xóa.

Trong trường hợp đó, consumer không thể đọc lại dữ liệu đã bị retention xóa. Consumer lag không tự động ngăn Kafka xóa segment. Vì vậy, retention phải lớn hơn tổng thời gian cần thiết để phát hiện sự cố, khôi phục storage và xử lý hết backlog.

Không nên coi Kafka là hàng đợi chỉ xóa message sau khi consumer xác nhận từng record như một số message broker khác. Kafka giữ log theo retention và consumer theo dõi vị trí đọc bằng offset.

## 4. Phân biệt retention.ms và retention.bytes

| Thuộc tính | Đơn vị/phạm vi | Tác động |
|---|---|---|
| retention.ms | Thời gian, áp dụng cho topic/partition log | Giới hạn tuổi dữ liệu được giữ |
| retention.bytes | Byte trên mỗi partition | Giới hạn dung lượng log và có thể xóa segment cũ khi chạm ngưỡng |
| segment.bytes | Kích thước segment | Ảnh hưởng thời điểm log segment được roll và có thể đủ điều kiện dọn |
| cleanup.policy | delete, compact hoặc kết hợp tùy cấu hình | Xác định cách dọn dữ liệu trong topic |

Với topic chứa trace events, thường cần giữ từng message trong thời gian buffer để consumer đọc đầy đủ. cleanup.policy=delete là lựa chọn phổ biến cho log sự kiện có retention. Không nên bật compaction một cách tùy tiện với key là trace ID: compaction có thể chỉ giữ record mới nhất cho một key sau khi chạy, làm mất các span record trước đó nếu mỗi span được gửi thành một message cùng key.

retention.bytes thường được hiểu theo từng partition, không phải tổng dung lượng toàn topic. Nếu topic có nhiều partition, tổng dung lượng logic có thể gần bằng số partition nhân giới hạn mỗi partition, nhưng phân phối record và dung lượng thực tế còn phụ thuộc key, compression và broker placement. Cần theo dõi disk từng broker, không chỉ tính tổng dung lượng lý thuyết.

## 5. Tính thời gian hấp thụ gián đoạn từ tốc độ ingest

Để ước lượng Kafka có thể hấp thụ storage outage trong bao lâu, trước hết đo tốc độ dữ liệu ghi vào topic. Có thể dùng byte/giây thay vì chỉ message/giây vì kích thước mỗi trace message thay đổi theo số span và attributes.

Nếu:

- I là tốc độ ingest logic vào Kafka, tính bằng byte/giây.
- B là dung lượng logic còn khả dụng cho backlog.
- H_size là thời gian buffer bị giới hạn bởi dung lượng.

Ta có:

\[
H_{size} = \frac{B}{I}
\]

Thời gian buffer hiệu dụng bị giới hạn bởi cả thời gian retention và dung lượng:

\[
H_{effective} \approx \min(retention\_ms,\ H_{size})
\]

Đây là ước lượng đơn giản. Trong thực tế, cần tính theo từng partition, giới hạn retention.bytes, disk broker, replication, compression và headroom vận hành.

Ví dụ, producer ghi trung bình 12 MiB/s. Nếu dành 300 GiB dung lượng logic cho backlog, thời gian hấp thụ theo dung lượng xấp xỉ:

\[
300 \times 1024 / 12 = 25{,}600 \text{ giây} \approx 7.1 \text{ giờ}
\]

Nếu retention thời gian chỉ là 6 giờ, retention thời gian sẽ trở thành giới hạn trước. Nếu dung lượng chỉ đủ 3 giờ, capacity sẽ giới hạn trước dù retention đặt 24 giờ.

## 6. Tính dung lượng cho một lần storage outage

Giả sử muốn hấp thụ outage trong T giây với tốc độ ingest trung bình I byte/giây. Dung lượng logic tối thiểu:

\[
B_{required} = I \times T
\]

Nên cộng headroom cho burst, kích thước span tăng, thời gian phát hiện và dao động tải:

\[
B_{planned} = I \times T \times (1 + margin)
\]

Ví dụ:

- Ingest trung bình: 12 MiB/s.
- Storage outage mục tiêu: 6 giờ.
- Headroom: 30%.
- Replication factor: 3.

Dung lượng logic cần cho backlog:

\[
12 \times 6 \times 3600 = 259{,}200 \text{ MiB}
\]

Tương đương khoảng 253 GiB. Có 30% headroom thì cần khoảng 329 GiB dung lượng logic. Với replication factor 3, tổng dung lượng vật lý trên cluster xấp xỉ 987 GiB, chưa tính filesystem overhead, index metadata, segment slack và các topic khác.

Đây là phép tính capacity sơ bộ. Kafka phân phối partition replica lên broker, nên phải xác minh mỗi broker có đủ disk và phân bố replica cân bằng. Không thể chỉ nhìn tổng disk toàn cluster rồi kết luận topic có thể ghi an toàn.

## 7. Retention phải bao gồm cả thời gian phục hồi backlog

Chỉ đặt retention bằng thời gian outage là chưa đủ. Sau khi storage phục hồi, consumer cần thời gian đọc backlog và ghi hết dữ liệu tồn đọng. Nếu retention hết trước khi consumer bắt kịp, message cũ vẫn có thể bị xóa.

Một ngân sách thời gian nên gồm:

\[
T_{required} =
T_{detect} + T_{repair} + T_{catchup} + T_{margin}
\]

Trong đó:

- T_detect: thời gian phát hiện storage/consumer không hoạt động.
- T_repair: thời gian phục hồi backend hoặc pipeline.
- T_catchup: thời gian consumer xử lý backlog.
- T_margin: dự phòng cho sự cố lặp lại hoặc tốc độ xử lý thấp hơn dự kiến.

Chọn retention.ms lớn hơn T_required theo mức dự phòng phù hợp. Đồng thời, dung lượng retention.bytes và disk broker phải đủ cho lượng message tích lũy trong suốt thời gian đó. Tăng retention.ms mà không tăng disk capacity không giải quyết được giới hạn dung lượng.

## 8. Consumer cần nhanh hơn ingest để xóa backlog

Sau khi storage phục hồi, consumer phải vừa xử lý message mới vừa tiêu thụ backlog. Gọi:

- I: tốc độ producer tiếp tục ghi mới.
- C: tốc độ consumer có thể xử lý và ghi thành công vào storage.
- Q: lượng backlog đang tồn tại.

Nếu C lớn hơn I, backlog giảm với tốc độ gần bằng C - I. Thời gian catch-up ước lượng:

\[
T_{catchup} = \frac{Q}{C-I}, \quad C>I
\]

Ví dụ backlog là 259.200 MiB, producer tiếp tục ghi 12 MiB/s và consumer ghi được 30 MiB/s. Tốc độ giảm backlog là 18 MiB/s:

\[
259{,}200 / (30-12) = 14{,}400 \text{ giây} = 4 \text{ giờ}
\]

Nếu consumer chỉ ghi được 12 MiB/s trong khi ingest vẫn 12 MiB/s, backlog không giảm. Nếu consumer thấp hơn ingest, lag tiếp tục tăng dù storage đã phục hồi. Khi đó cần tăng throughput storage/consumer, phân phối partition phù hợp hoặc giảm ingest có kiểm soát.

Tốc độ consumer thực tế bị giới hạn bởi số partition, số consumer trong group, khả năng ghi backend, batch size, network và CPU. Thêm consumer vượt số partition không nhất thiết tăng throughput.

## 9. Ví dụ cấu hình retention cho topic trace

Ví dụ dưới đây minh họa topic trace có retention 48 giờ và giới hạn dung lượng 10 GiB mỗi partition:

~~~properties
cleanup.policy=delete
retention.ms=172800000
retention.bytes=10737418240
segment.bytes=1073741824
~~~

Các giá trị này chỉ minh họa. Trước khi áp dụng cần tính tốc độ ingest, số partition, replication factor, disk khả dụng và thời gian phục hồi backlog. retention.bytes là giới hạn theo partition; với nhiều partition, tổng dung lượng logic có thể lớn hơn đáng kể.

Khi tạo topic, cần chọn replication factor phù hợp với số broker và yêu cầu chịu lỗi. Ví dụ replication factor 3 cần ít nhất ba broker có thể phân phối replica. Không dùng cấu hình mẫu mà chưa kiểm tra capacity của cluster.

Đối với topic trace dạng event stream, cleanup.policy=delete thường phù hợp hơn compaction-only. Nếu cần compact một topic khác để lưu trạng thái hoặc metadata, hãy tách topic đó khỏi stream span để không vô tình loại các record span cũ.

## 10. Durability của producer và replication

Retention chỉ hữu ích nếu Kafka đã nhận và lưu message. Producer cần cấu hình độ bền phù hợp:

- acks=all yêu cầu leader chờ các replica trong ISR theo semantics Kafka trước khi xác nhận write.
- enable.idempotence=true giúp giảm duplicate do retry ở producer trong phạm vi semantics được hỗ trợ.
- replication.factor xác định số bản sao của partition.
- min.insync.replicas đặt số replica tối thiểu cần có trong ISR để chấp nhận write khi dùng acks=all.
- Retry/backoff cần đủ để xử lý lỗi tạm thời nhưng có giới hạn và được quan sát.

Ví dụ replication factor 3 và min.insync.replicas=2 cho phép ghi khi có ít nhất hai replica trong ISR. Nếu số replica trong ISR thấp hơn ngưỡng, producer có thể nhận lỗi thay vì xác nhận một write không đạt mức durability mong muốn. Điều này có thể làm upstream Collector phải retry hoặc queue dữ liệu.

Replication không phải backup. Replication giúp chịu lỗi broker/replica trong phạm vi cấu hình, nhưng không ngăn retention xóa message cũ và không bảo vệ khỏi mọi thao tác xóa nhầm hoặc lỗi logic. Với yêu cầu bảo tồn dài hạn, cần backup/replication phù hợp và quy trình phục hồi riêng.

## 11. Consumer offset và nguy cơ mất hoặc ghi trùng trace

Kafka consumer theo dõi tiến độ bằng offset. Khi consumer đọc message và ghi trace vào storage, thời điểm commit offset ảnh hưởng đến semantics giao nhận.

Hai tình huống cần hiểu:

- Nếu offset được commit trước khi storage xác nhận ghi thành công, consumer có thể bỏ qua message khi restart dù trace chưa được lưu.
- Nếu storage đã ghi thành công nhưng consumer dừng trước khi commit offset, message có thể được đọc lại và ghi lần nữa.

Vì vậy, nhiều pipeline thực tế chấp nhận semantics at-least-once và cần xử lý khả năng duplicate. Không nên tuyên bố exactly-once end-to-end chỉ vì Kafka producer bật idempotence; idempotence producer không tự bảo đảm giao dịch nguyên tử giữa Kafka offset và Jaeger storage.

Với Kafka receiver/consumer trong OpenTelemetry Collector hoặc Jaeger v2, cần xác minh chính xác khi nào offset được commit và downstream failure có làm message được retry hay không. Cách triển khai có thể khác theo component/version. Kiểm thử restart ở các thời điểm giữa consume, storage write và offset commit để xác nhận không có cửa sổ mất dữ liệu ngoài dự kiến.

## 12. Kết hợp Kafka buffering với Jaeger v2

Một pipeline triển khai có thể dùng Collector upstream để export OTLP traces vào Kafka, sau đó Jaeger v2 đọc topic và ghi storage. Tùy distribution, Kafka receiver/exporter có thể cần custom Collector build hoặc bản dựng chứa component tương ứng.

Các điểm cần xác minh:

1. Kafka exporter phía trước hỗ trợ encoding mà receiver phía sau hiểu.
2. Topic, partition key và partition count phù hợp với lưu lượng.
3. Consumer group có tên ổn định để tiếp tục offset sau restart.
4. Consumer chỉ xác nhận offset theo semantics đã kiểm thử.
5. Jaeger v2 storage exporter xử lý được throughput backlog sau outage.
6. Queue/batch trong Collector không làm tăng memory vượt giới hạn.
7. Nếu có tail sampling, cách partition/routing phải bảo đảm các span cùng trace đến đúng sampler theo thiết kế.
8. Retention và dung lượng topic đủ cho outage lẫn catch-up.

Không nên giả định Kafka thay thế primary trace storage. Kafka là buffer/log trung gian; Jaeger storage vẫn là nơi phục vụ truy vấn trace. Khi consumer ghi xong và message hết retention, trace vẫn cần còn trong primary storage theo retention riêng của backend.

## 13. Theo dõi consumer lag và tuổi message

Consumer lag cho biết consumer đang chậm bao nhiêu so với log end offset. Tuy nhiên, lag theo số message không phản ánh chính xác thời gian buffer còn lại nếu kích thước message thay đổi nhiều.

Nên theo dõi đồng thời:

- Lag theo record của từng partition.
- Tốc độ producer theo record/s và bytes/s.
- Tốc độ consumer theo record/s và bytes/s.
- Tuổi của message cũ nhất chưa được xử lý.
- Dung lượng log từng partition và disk từng broker.
- Thời gian còn lại trước khi chạm retention.ms hoặc retention.bytes.
- Under-replicated partitions, ISR shrink và broker offline.
- Consumer errors, rebalances, commit failures và storage write failures.
- Thời gian catch-up ước lượng sau khi backend phục hồi.

Cảnh báo cần phát ra trước khi dữ liệu cũ nhất gần hết retention. Nếu chỉ cảnh báo khi disk đầy hoặc message đã bị xóa, nhóm vận hành có thể không còn đủ thời gian để khôi phục dữ liệu.

## 14. Kiểm thử khả năng hấp thụ outage

Trước khi dùng Kafka làm buffer production, nên kiểm thử trong staging với workload gần thực tế:

1. Ghi nhận ingest rate trung bình và burst theo bytes/s.
2. Tạm dừng consumer hoặc làm storage exporter thất bại có kiểm soát.
3. Duy trì producer trong thời gian outage mô phỏng.
4. Theo dõi topic size, partition growth, broker disk và consumer lag.
5. Khôi phục storage và bật lại consumer.
6. Đo consumer throughput và thời gian catch-up.
7. Xác minh trace ID, span count và attributes của dữ liệu đã phát.
8. Lặp lại với restart consumer/broker trong môi trường thử nghiệm.
9. Kiểm tra trường hợp outage dài hơn retention để xác nhận cảnh báo và hành vi mất dữ liệu.

Dùng trace ID và span ID đã biết trong fixture để đối chiếu số lượng record đã gửi, đã tiêu thụ và truy vấn được trong Jaeger. Không tạo outage hoặc làm đầy disk trên cluster production để thử nghiệm.

## 15. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Trace mất sau outage dài | Message đã quá retention.ms hoặc retention.bytes | Tính lại outage budget và dung lượng theo partition |
| Consumer phục hồi nhưng không bắt kịp | Consumer throughput không lớn hơn ingest | Tăng capacity consumer/storage hoặc giảm ingest có kiểm soát |
| Lag thấp nhưng disk tăng nhanh | Message lớn, replication hoặc topic khác chiếm disk | Theo dõi bytes/s và disk theo broker, không chỉ record lag |
| Topic xóa message dù consumer chưa đọc | Retention không phụ thuộc consumer offset | Đặt retention và size đủ lớn, cảnh báo message age |
| Producer bị từ chối ghi | ISR thấp hơn min.insync.replicas hoặc broker lỗi | Kiểm tra replication, broker health và retry |
| Consumer đọc lại trace đã ghi | Crash sau storage write nhưng trước offset commit | Chấp nhận at-least-once, kiểm tra duplicate handling |
| Async queue upstream đầy khi Kafka lỗi | Kafka cluster hoặc producer không nhận được message | Theo dõi queue upstream, broker availability và retry |
| Một partition lag lớn hơn hẳn | Key skew hoặc partition không cân bằng | Kiểm tra partition key và phân phối tải |
| Disk broker đầy trước dự kiến | Dung lượng tính thiếu replication, segment hoặc topic khác | Tính physical storage và headroom theo broker |

## 16. Thực hành tốt

- Đo ingest theo bytes/s và record/s trước khi chọn retention.
- Tính outage window gồm phát hiện, sửa lỗi, catch-up và headroom.
- Đặt cả retention.ms và retention.bytes theo cùng một ngân sách dữ liệu.
- Nhớ retention.bytes áp dụng theo partition và retention có thể xóa message chưa được consumer đọc.
- Dùng topic event stream với cleanup policy phù hợp; tránh compaction làm mất span records.
- Chọn replication factor, acks và min.insync.replicas theo yêu cầu durability.
- Theo dõi lag, oldest message age, topic bytes, broker disk và ISR.
- Bảo đảm consumer throughput sau phục hồi lớn hơn ingest để backlog thực sự giảm.
- Xác minh offset commit semantics và chấp nhận/kiểm thử duplicate theo delivery guarantee thực tế.
- Kiểm tra Kafka receiver/exporter có trong Jaeger v2 distribution; xác minh encoding và component schema.
- Kiểm thử outage, restart, storage slowdown và catch-up trong staging.
- Giữ Kafka là buffer trung gian; đặt retention trace storage và archive theo mục tiêu truy vấn riêng.

## 17. Tóm tắt

Retention của Kafka xác định message trace được giữ theo thời gian và dung lượng. Khi dùng Kafka làm buffer giữa Collector và Jaeger v2 storage, thời gian hấp thụ outage bị giới hạn bởi điều kiện nhỏ hơn giữa retention thời gian và dung lượng khả dụng. Cần tính tốc độ ingest, replication factor, dung lượng từng partition/broker và headroom để tránh message bị xóa trước khi consumer xử lý.

Sau khi storage phục hồi, consumer phải có throughput cao hơn ingest để giảm backlog. Retention cần bao phủ cả thời gian phát hiện, khắc phục và catch-up. Theo dõi consumer lag, tuổi message cũ nhất, disk, ISR, retry và storage errors giúp phát hiện sớm nguy cơ mất trace. Kafka tăng khả năng hấp thụ gián đoạn, nhưng chỉ hoạt động đáng tin cậy khi retention, durability, offset commit và capacity được thiết kế và kiểm thử cùng nhau.
