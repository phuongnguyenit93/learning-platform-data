# Quan sát consumer lag và độ trễ xử lý message đầu cuối

Trong bài thực hành này, bạn dùng Kafka lab và Datadog để quan sát message từ producer tới khi consumer hoàn tất nghiệp vụ. Bạn tạo tải có giới hạn, làm consumer chậm trong một khoảng, rồi kiểm tra backlog và thời gian phục hồi.

Mục tiêu là phân biệt ba câu hỏi: consumer cách broker bao xa theo offset, mỗi lần xử lý mất bao lâu và message mất bao lâu từ mốc nguồn tới kết quả. Lag bằng zero chưa đủ chứng minh nghiệp vụ được hoàn tất đúng hạn.

Bài dùng Kafka Consumer integration cùng metrics, logs và traces của ứng dụng. Data Streams Monitoring là nhánh bổ sung khi môi trường có sản phẩm và instrumentation hỗ trợ.

## 1. Kết quả và kiến trúc lab

Luồng tham chiếu:

~~~text
order-producer
  → Kafka topic lab.orders, 3 partitions
    → group fulfillment-lab
      → order-consumer
        → completion store lab
~~~

Danh tính:

| Đối tượng | Giá trị |
| --- | --- |
| env | lab |
| Producer service | order-producer |
| Consumer service | order-consumer |
| Topic | lab.orders |
| Consumer group | fulfillment-lab |
| Team | commerce |
| Cluster tag do lab quy định | kafka_cluster:lab-kafka |

Version theo bản code thực của mỗi service. Bắt đầu bằng một consumer xử lý tuần tự; sau đó mới thử tăng số consumer trong cùng group.

Bạn cần hoàn thành dashboard, định nghĩa các phép đo, bằng chứng ở từng lượt thử và báo cáo về dữ liệu hoàn tất/mất/trùng. Không chỉ chụp một đường lag tăng.

Completion store phải cho phép đối chiếu message ID và ghi kết quả idempotent. Một log “done” ghi trước khi side effect hoàn tất không được dùng thay kết quả nghiệp vụ.

## 2. Điều kiện chuẩn bị

Cần Kafka lab, quyền tạo topic/group thử, producer/consumer tương thích broker, Agent và đường gửi Datadog hoạt động. Xác minh Kafka Consumer check hoặc nguồn lag tương đương, cùng APM/log collection và custom metrics cần dùng.

Ghi phiên bản broker, client, SDK, Agent; số partitions/consumers; commit policy; isolation level; cách phân phối key; giới hạn tải và thời gian.

Nếu lab chỉ có một broker với replication factor 1, kết quả không chứng minh khả năng chịu lỗi production. Không dùng topic/group thật, reset offset nghiệp vụ hoặc xóa dữ liệu để tạo trạng thái lab.

Giữ manifest message tại nguồn hoặc store thử để đối chiếu. Không đặt bí mật trong payload và báo cáo.

## 3. Chọn mốc thời gian đúng nghĩa

~~~text
t_event: mốc nghiệp vụ nguồn được chọn làm đầu SLA
t_send: bắt đầu gửi
t_ack: producer nhận xác nhận theo cấu hình
t_start: consumer bắt đầu xử lý nghiệp vụ
t_done: kết quả nghiệp vụ đã hoàn tất theo hợp đồng
t_commit: commit offset thành công
~~~

Các phép đo:

~~~text
Processing = t_done - t_start
Pre-processing age = t_start - t_event
End-to-end = t_done - t_event
Commit delay = t_commit - t_done
~~~

Pre-processing age có thể gồm producer, network, broker và chờ consumer. Không tự gọi toàn bộ phần ấy là thời gian nằm trong broker.

Định nghĩa t_done cụ thể, chẳng hạn kết quả đã ghi thành công vào store. Nếu chỉ enqueue vào thread pool khác thì công việc chưa hoàn tất.

Timestamp của Kafka record và timestamp nghiệp vụ có thể có semantics khác nhau. Trong lab, dùng trường event_created_at rõ nghĩa, đơn vị và nguồn tạo; không coi mọi timestamp đều là thời điểm publish.

## 4. Hợp đồng message và đồng hồ

Template dữ liệu:

~~~json
{
  "message_id": "<ID-của-message-lab>",
  "event_type": "order.created",
  "event_created_at": "<UTC-thực-tế-tại-nguồn>",
  "test_case": "baseline",
  "payload": {
    "work_class": "normal"
  }
}
~~~

Thay placeholder bằng dữ liệu thực. Message ID phục vụ logs/store đối chứng, không trở thành metric tag.

Đo duration trong cùng process bằng clock đơn điệu phù hợp runtime. Với end-to-end qua máy khác nhau, kiểm tra lệch đồng hồ, timezone, đơn vị và parsing.

Nếu end-to-end âm, điều tra clock hoặc dữ liệu; không ép về zero để làm biểu đồ hợp lý.

Khi retry, giữ event_created_at gốc nếu mục tiêu là tổng thời gian nghiệp vụ phải chờ. Timestamp mới cho mỗi lần thử sẽ làm công việc cũ trông mới.

## 5. Hiểu nguồn lag trước khi tạo monitor

Kafka phân biệt position đã poll với committed position dùng khi khôi phục. Offset không luôn liên tiếp, nên khoảng cách offset không phải lúc nào cũng là số record nghiệp vụ chính xác. [KafkaConsumer API](https://kafka.apache.org/42/javadoc/org/apache/kafka/clients/consumer/KafkaConsumer.html)

Mô hình đơn giản của lab:

~~~text
E_p = mốc offset cuối mà nguồn đo sử dụng cho partition p
C_p = committed next offset của group
Lag_p = E_p - C_p
~~~

Nếu E=1.000 và C=900 thì khoảng cách là 100. Phải giữ cùng quy ước “next offset”; không trộn với last-record offset.

Với transactional/read_committed, mốc nhìn thấy được có thể khác high watermark. Ghi isolation và semantics nguồn đo thay vì dùng một công thức cho mọi pipeline.

Datadog Kafka Consumer check tính lag từ broker và consumer offsets; cần xác minh kafka.consumer_lag của đúng consumer_group và tránh nhiều check thu trùng. [Kafka Consumer Integration](https://docs.datadoghq.com/integrations/kafka-consumer/)

Client records-lag-max dựa trên current offset, không phải committed offset. Vì vậy nó có thể khác lag theo commit. [Kafka Monitoring](https://kafka.apache.org/41/operations/monitoring/)

Ba lớp cần đối chiếu:

| Lớp | Điều nó cho biết |
| --- | --- |
| Fetch/poll | Client đã nhận tới đâu |
| Commit | Group đã lưu tiến độ tới đâu |
| Completion | Nghiệp vụ thực hoàn tất tới đâu |

## 6. Thu lag theo scope lab

Mảnh cấu hình minh họa, cần ghép vào deployment Agent phù hợp phiên bản:

~~~yaml
init_config: {}

instances:
  - kafka_connect_str: "<broker-lab>:9092"
    consumer_groups:
      fulfillment-lab: {}
    tags:
      - env:lab
      - kafka_cluster:lab-kafka
~~~

Bổ sung TLS/SASL/ACL theo môi trường và sample của integration đang cài. Không chép credential vào bài nộp.

Kiểm tra status và tags thực nhận trước khi tạo query:

~~~text
sum:kafka.consumer_lag{env:lab,kafka_cluster:lab-kafka,consumer_group:fulfillment-lab} by {topic}

max:kafka.consumer_lag{env:lab,kafka_cluster:lab-kafka,consumer_group:fulfillment-lab} by {topic,partition}
~~~

Query tổng chỉ có nghĩa khi mỗi partition trong scope được thu một lần. Max không sửa việc thu trùng tại nguồn.

Lag là gauge tại thời điểm/cửa sổ, không cộng qua thời gian rồi gọi là backlog hiện tại. Kiểm tra freshness; metric không xuất hiện không có nghĩa lag bằng zero.

## 7. Instrument producer và consumer

Producer phải phân biệt tạo event, gọi send và nhận ack. Không tăng published_success ngay khi enqueue vào client buffer nếu thành công được định nghĩa là đã có ack.

~~~text
Tạo message_id và t_event
Inject context bằng SDK hỗ trợ
Gửi message
Khi có kết quả:
  ghi ack hoặc lỗi
  ghi topic/partition/offset nếu có
  tăng counter theo kết quả
Đợi kết quả trong giới hạn và đóng producer đúng cách
~~~

Consumer tham chiếu xử lý tuần tự, auto commit tắt:

~~~text
poll batch
cho từng record:
  extract/activate context
  ghi t_start
  xử lý công việc lab hữu hạn
  ghi kết quả idempotent vào completion store
  ghi t_done
  phát metrics/logs theo hợp đồng
  đóng scope

chỉ commit phần đã hoàn tất
ghi kết quả commit
~~~

Nếu xử lý lỗi, không commit vượt phần chưa hoàn tất. Mã giả không thay implementation đầy đủ về rebalance, ordering và failure.

Failure giữa side effect và commit có thể dẫn tới xử lý lại; thiết kế phải tính đến idempotency và bản lặp. [Kafka Design](https://kafka.apache.org/41/design/design/)

Nếu dùng framework, kiểm tra ack mode có hiệu lực. Không đưa công việc sang thread pool rồi commit ngay chỉ để lag nhìn nhỏ hơn.

## 8. Phát custom metrics đúng boundary

| Metric lab | Loại đại lượng | Ý nghĩa |
| --- | --- | --- |
| lab.orders.publish_success | Count | Gửi thành công theo hợp đồng ack |
| lab.orders.completed | Count | Kết quả nghiệp vụ hoàn tất |
| lab.orders.processing_seconds | Distribution | t_done - t_start |
| lab.orders.end_to_end_seconds | Distribution | t_done - t_event |
| lab.orders.in_flight | Gauge | Công việc đang xử lý |
| lab.orders.internal_queue_depth | Gauge | Queue nội bộ nếu có |
| lab.orders.failed_attempts | Count | Lần thử lỗi, khác message cuối cùng lỗi |

Tags gồm env, service, version, topic, consumer_group và outcome hữu hạn. Chỉ thêm partition khi có nhu cầu và hiểu số tổ hợp. Không thêm message_id, trace_id, offset hay key nghiệp vụ vào metric tags.

Ví dụ dùng seconds: nguồn phải chuyển đúng đơn vị trước khi gửi. Không gửi milliseconds dưới tên seconds.

Xác minh type/aggregation của counter và khả năng percentile của distribution trên đường gửi. Không mặc định mỗi điểm count là một event hoặc mọi percentile đã có sẵn.

## 9. Message chưa xong không có trong completed percentile

Distribution ghi tại t_done chỉ chứa message đã hoàn tất. Message đang chờ chưa đóng góp vào percentile.

Đặt cạnh latency:

- Publish success và completed unique.
- Offset lag cùng tiến độ.
- In-flight/queue nội bộ.
- Tuổi công việc chưa xong nếu có nguồn đối chứng.
- Failed attempts, retry và kết quả cuối.

Nếu consumer ngừng hoàn toàn, không có completion sample mới. Biểu đồ cũ hoặc trống không chứng minh độ trễ thấp.

Manifest nguồn và completion store lab giúp tìm message chưa xong, rồi tính tuổi tại thời điểm quan sát. Chỉ làm khi timestamps đủ tin cậy.

Monitor cần missing-data policy phù hợp. Không thay thiếu dữ liệu bằng zero cho một phép đo đáng lẽ phải tiếp tục báo.

## 10. Nối logs, traces và message

Với message mẫu, ghi message ID, topic/partition/offset, t_event/t_start/t_done, attempt/outcome và correlation IDs nếu có.

Kiểm tra producer span và consumer span có đúng danh tính, carrier được truyền và context active trong phần công việc. Quan hệ có thể là parent hoặc span link theo instrumentation, không chỉ dựa trên cùng message ID.

Log xử lý cần dùng ID từ context hiện tại. Một consumer span chỉ bao quanh poll chưa chắc đo phần handler/downstream.

Không mặc định một trace luôn chứa mọi batch/retry hoặc mọi chặng pipeline dài. Ghi mô hình hỗ trợ, thời gian và sampling/indexing.

Nếu message xử lý được nhưng trace tách, xem propagation trước. Nếu span mới thấy nhưng không tìm lại được, kiểm tra chế độ tìm kiếm và retention.

## 11. Data Streams Monitoring nếu môi trường hỗ trợ

DSM quan sát pipeline qua client instrumentation, gồm đường đi, throughput và latency. Nó có yêu cầu SDK/công nghệ; không mặc định upstream OpenTelemetry SDK tạo cùng dữ liệu DSM. [Data Streams Monitoring](https://docs.datadoghq.com/data_streams/)

Với đường Java được hỗ trợ, tài liệu hướng dẫn:

~~~text
DD_DATA_STREAMS_ENABLED=true
DD_TRACE_REMOVE_INTEGRATION_SERVICE_NAMES_ENABLED=true
~~~

Xác minh phiên bản library/SDK, đặc biệt giới hạn lag generation, rồi kiểm tra dữ liệu thực. [Setup DSM for Java](https://docs.datadoghq.com/data_streams/setup/language/java/)

Chọn đúng env/time, xem producer-topic-consumer và đối chiếu edge latency với phép đo lab. Khả năng Kafka phụ thuộc integration/phiên bản đang dùng. [DSM for Kafka](https://docs.datadoghq.com/data_streams/setup/technologies/kafka/)

Không ép số DSM bằng custom end-to-end nếu boundary khác. Một phép đo tới receive khác phép đo tới side effect nghiệp vụ hoàn tất. Nếu chưa có DSM, vẫn hoàn thành lab bằng lag, timestamps, metrics, logs và traces; ghi giới hạn.

## 12. Dashboard phục vụ điều tra

| Nhóm | Nội dung |
| --- | --- |
| Input | Publish success/error rate, message size |
| Offsets | Tổng lag, max lag, lag theo partition |
| Progress | Commit và completed progress |
| Processing | Duration, failed attempts, dependency latency |
| End-to-end | Distribution, pending age, completeness |
| Internal | Queue, in-flight, pool |
| Runtime | CPU, GC, memory, network |
| Events | Deploy, slow mode, restart, rebalance |

Kafka Broker integration cung cấp góc nhìn broker/JMX, khác check đọc consumer offsets; chọn integration phù hợp hosting. [Kafka Broker Integration](https://docs.datadoghq.com/integrations/kafka/)

Giữ panel tổng và panel phân rã. Không cộng lag của các group độc lập rồi gọi đó là backlog duy nhất của nghiệp vụ.

Mọi panel cần scope, đơn vị, cách tổng hợp và freshness. Bắt đầu từ tên/tag thực nhận, không dựng query theo tên đoán trước.

## 13. Lượt A: baseline

Chọn input thấp hơn năng lực consumer đã quan sát. Giữ message size cố định và phân phối key qua nhiều partition.

Ví dụ kế hoạch hữu hạn: 1.200 message ở khoảng 20 message/giây, nếu lab đủ tài nguyên. Ghi số ack thực thành công, không chỉ số vòng lặp producer.

Thu:

~~~text
Cửa sổ UTC và tập message
Số partitions/consumers, assignment và commit policy
Input/ack/completed/attempts
Lag tổng/max/partition
Processing/E2E/pending age
Missing/duplicate outcomes
~~~

Kỳ vọng lag dao động theo poll/commit rồi về mức nền. Không yêu cầu zero ở mọi điểm. Completion store cần khớp tập message được kỳ vọng sau đủ thời gian.

Kiểm tra clock và metric boundaries trước khi gây chậm. Nếu baseline chưa đúng, sửa quan sát trước.

## 14. Lượt B: consumer chậm

Thêm delay hữu hạn hoặc dependency thử chậm trong handler lab. Giữ producer theo kế hoạch và ghi đây là lỗi mô phỏng.

Chọn thời hạn, ví dụ 60 giây, cùng điều kiện dừng về lag, tài nguyên và ảnh hưởng ngoài scope.

Quan sát: processing tăng, completion có thể thấp hơn input, lag tăng, message chờ lâu và end-to-end tăng. Broker có thể vẫn khỏe nếu bottleneck ở handler.

Batch quá lâu có thể ảnh hưởng nhịp poll; đọc max.poll.interval.ms/max.poll.records theo client/group protocol thực tế thay vì tăng timeout để che không tiến triển. [Kafka Consumer Configs](https://kafka.apache.org/41/configuration/consumer-configs/)

Nếu gây rebalance ngoài mục tiêu, ghi hiệu ứng đó riêng. Đừng quy mọi thay đổi lag cho duration handler.

## 15. Ước lượng và kiểm tra thời gian bắt kịp

Mô hình giản lược:

~~~text
λ = tốc độ message mới
μ = tốc độ hoàn tất bền vững
dBacklog/dt ≈ λ - μ

Drain time ≈ Backlog / (μ_recovery - λ)
~~~

Cần μ_recovery > λ và tốc độ đủ ổn định. Chỉ dùng offset lag như số công việc khi tập dữ liệu/quy ước cho phép đối chiếu.

Ví dụ giả định:

~~~text
Input 20 message/giây
Completion lúc chậm 10 message/giây trong 60 giây
Backlog tăng ≈ (20 - 10) × 60 = 600 message

Sau khôi phục completion 50 message/giây, input vẫn 20
Xả ròng 30 message/giây
Thời gian lý tưởng ≈ 600 / 30 = 20 giây
~~~

Báo số thực. Batch, retry, partition skew và dependency có thể làm khác ước lượng.

Không lấy lag chia một input rate bất kỳ rồi gọi là latency chính xác. Đó là ước lượng có giả định; end-to-end cần boundary timestamp rõ.

## 16. Lượt C: phục hồi và đối chiếu dữ liệu

Bỏ slow mode. Ghi producer tiếp tục hay dừng ở mốc nào vì hai trường hợp xả khác nhau.

Kiểm tra ba mốc:

1. Xử lý message mới về thời gian bình thường.
2. Backlog và pending age về mức nền.
3. Tập message thử được đối chiếu.

Processing có thể bình thường trước khi E2E bình thường: message cũ đã chờ lâu vẫn ghi E2E lớn khi hoàn tất.

Đếm unique completion và attempts riêng. Xác minh side effect idempotent khi có retry. Không reset offsets lên cuối để làm lag zero; đó là bỏ qua công việc, không phải bắt kịp.

Nếu lag về zero nhưng completion store thiếu, xem commit policy, filter, lỗi và nguồn đo. Không đóng lab chỉ vì một panel xanh.

## 17. Lượt D: partition lệch tải

Giữ tổng input nhưng đổi keys trong phạm vi lab để phần lớn message về một partition. Xác minh phân bố thực, không chỉ giả định từ key.

So lag/rate theo partition, assignment, tải consumer và completion. Một partition nóng có thể chậm trong khi toàn nhóm còn CPU rảnh.

Trong group thông thường, một partition được giao một consumer tại một thời điểm; thêm consumer không tự chia việc của partition nóng. [KafkaConsumer API](https://kafka.apache.org/42/javadoc/org/apache/kafka/clients/consumer/KafkaConsumer.html)

Không đổi partitions/key của topic thật trong bài. Những thay đổi ấy liên quan ordering và phân phối cần kế hoạch riêng.

Kết luận phải chỉ rõ bottleneck là phân bố, năng lực xử lý partition hay dependency chung, không chỉ nói thiếu consumer.

## 18. Lượt E: lag thấp nhưng nghiệp vụ trễ

Mô phỏng trên giấy hoặc bằng biến thể lab riêng: consumer poll nhanh, enqueue vào queue nội bộ rồi commit trước khi task hoàn tất.

Có thể thấy:

~~~text
Fetch/commit lag thấp
Internal queue tăng
Completed rate thấp hơn input
Pending age và E2E tăng
~~~

Nếu crash sau commit trước side effect, tiến độ lưu không còn phản ánh kết quả nghiệp vụ theo thiết kế cần có.

Đây không phải cách tối ưu. Khôi phục policy đúng và kiểm soát queue/backpressure. Với xử lý song song, không commit vượt khoảng chưa hoàn tất chỉ vì record phía sau đã xong.

Thay commit interval có thể làm đường lag khác nhưng không tự làm người dùng nhận kết quả sớm hơn. So cả completed progress và E2E.

## 19. Retry, poison message và kết quả cuối

Tách message unique khỏi processing attempts. Ghi failed attempts, số retry, backoff, tuổi event gốc và outcome cuối.

Một message vào dead-letter không tự được tính là nghiệp vụ thành công. Nó là kết quả khác, cần owner và cách xử lý.

Không cập nhật event timestamp để giấu tuổi retry. Không dùng attempt ID vô hạn trong metric tags. Giữ thông tin chi tiết ở log/trace/store.

Trong lab, giới hạn retry và thời gian. Một poison message có thể giữ partition hoặc làm tải retry lớn hơn input; cần quan sát phần này trước khi thêm consumer.

## 20. Cảnh báo và runbook

| Tín hiệu | Hành động đầu |
| --- | --- |
| Lag cao kéo dài/không giảm | So input-completion và phân rã partition |
| E2E vượt mục tiêu | Chọn message/trace, tách chờ và xử lý |
| Publish còn nhưng không completed | Kiểm tra consumer/dependency/telemetry |
| Partition lệch | Xem key, assignment và handler |
| Retry/error tăng | Xác định failure class và policy |

Ngưỡng/cửa sổ theo workload lab, nhịp check và commit. Dùng tuyến notification thử đã thống nhất nếu kiểm tra cảnh báo.

Runbook:

1. Xác minh freshness, cluster/topic/group và semantics nguồn lag.
2. Xem input, message size/mix và deployment.
3. Tách theo partition, assignment/rebalance.
4. So fetched, committed, completed.
5. Xem queue, processing, dependency và retry.
6. Chọn message/trace mẫu.
7. Kiểm tra resource consumer/broker.
8. Thử thay đổi có phạm vi, giữ correctness.
9. Xác minh xả backlog, E2E và completeness.
10. Ghi nguyên nhân, timeline và việc tiếp tục.

Không restart tất cả hoặc tăng concurrency trước khi lưu bằng chứng và hiểu bottleneck.

## 21. Báo cáo nghiệm thu

~~~text
Kiến trúc và phiên bản broker/client/SDK/Agent
Topic/group/partitions/consumers
Tags, assignment, commit policy, isolation level
Định nghĩa t_event/t_start/t_done/t_commit
Nguồn lag và quy ước offset
Clock/đơn vị, workload, keys, message size
Cửa sổ UTC của từng lượt

Baseline / slow / recovery / skew / commit mô phỏng
Input/ack/completed/attempts
Lag tổng/max/partition
Processing/E2E/pending age
Trace/log mẫu
DSM nếu có và boundary
Missing/duplicate outcomes
Ước lượng và thời gian xả thực
Nguyên nhân, biện pháp và giới hạn
Cấu hình tạm đã kết thúc
~~~

Không biến số dự báo thành kết quả đo. Nếu thiếu DSM hoặc metric không hỗ trợ, ghi nguồn đối chứng và giới hạn.

Bài đạt khi bạn giải thích được nguồn lag, đo đúng thời gian, chứng minh đợt backlog và phục hồi mà không bỏ qua công việc. Topic/group và tags phải đúng; retry/unique outcomes được phân biệt; tải thử và slow mode đã kết thúc.

## 22. Tự kiểm tra

1. Vì sao fetch lag và committed lag khác nhau?
2. Vì sao offset lag không luôn bằng số record nghiệp vụ?
3. Processing bình thường nhưng E2E cao xảy ra thế nào?
4. Lag zero nhưng queue lớn cho biết điều gì?
5. Completed percentile bỏ sót message chưa xong ra sao?
6. Khi nào thêm consumer không giúp partition nóng?
7. Vì sao reset offset không chứng minh phục hồi?
8. Dead-letter có được tính success không?
9. Tăng commit frequency có bảo đảm giảm E2E không?
10. Cần giả định gì để ước lượng thời gian xả?

Quan sát một luồng message cần cả tiến độ broker, trạng thái xử lý và kết quả đầu cuối. Đặt ba lớp này cạnh logs/traces và tài nguyên giúp tìm bottleneck, chọn biện pháp đúng và kiểm chứng kết quả nghiệp vụ thực sự đến sớm hơn.
