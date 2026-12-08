# Đánh đổi giữa độ bền, độ trễ, thông lượng và chi phí tài nguyên

Một hệ thống truy vết chỉ hữu ích khi trace có thể được tìm lại đúng lúc cần điều tra. Tuy nhiên, mỗi lần tăng mức bảo vệ dữ liệu đều tiêu tốn một phần tài nguyên hoặc thời gian xử lý: xác nhận ghi bền vững làm tăng latency, sao chép dữ liệu tăng disk và network, batch lớn tăng throughput nhưng kéo dài thời gian chờ, còn queue lớn hấp thụ được burst nhưng cần thêm RAM hoặc persistent volume. Vì vậy, vận hành Jaeger v2 cần chọn điểm cân bằng dựa trên giá trị của trace, mục tiêu phục hồi và năng lực của storage.

Trong Jaeger v2, ứng dụng gửi span qua OpenTelemetry/OTLP tới Collector pipeline. Processor có thể batch, filter hoặc sampling; exporter chuyển dữ liệu tới storage. Jaeger Query đọc dữ liệu từ backend để phục vụ tìm kiếm. Một số kiến trúc đặt Kafka giữa các Collector để tách ingestion khỏi storage. Mỗi tầng có cơ chế xác nhận, buffer và lỗi riêng, nên độ bền end-to-end phụ thuộc vào toàn bộ chuỗi chứ không chỉ một thiết lập của backend.

## 1. Hiểu bốn đại lượng cần cân bằng

**Độ bền (durability)** là khả năng giữ dữ liệu sau lỗi tiến trình, node, mạng hoặc cả vùng hạ tầng. Độ bền thường được mô tả bằng RPO (mức dữ liệu tối đa có thể mất) và RTO (thời gian mục tiêu để khôi phục dịch vụ). Một hệ thống có replica nhưng không có backup vẫn có thể mất dữ liệu do xóa nhầm hoặc lỗi logic được nhân bản.

**Độ trễ (latency)** là thời gian từ khi ứng dụng tạo span tới khi span được chấp nhận hoặc có thể truy vấn trong Jaeger. Hai mốc này khác nhau: Collector có thể ACK sau khi đưa dữ liệu vào queue, trong khi storage chỉ index và cho phép Query tìm thấy sau đó. Cần xác định đang đo latency của OTLP ACK, exporter write hay thời gian trace xuất hiện trong UI.

**Thông lượng (throughput)** là lượng span hoặc byte có thể tiếp nhận và ghi trong một đơn vị thời gian. Thông lượng phải được đo ở từng tầng: ứng dụng, Collector, Kafka nếu có, storage exporter và backend. Một tầng có thể nhận nhanh nhưng đẩy backlog sang tầng tiếp theo.

**Chi phí tài nguyên** gồm CPU, RAM/heap, disk, network, IOPS, số node, replica, vận hành backup và thời gian của đội trực. Buffer lớn có thể giảm mất dữ liệu trong burst nhưng làm tăng bộ nhớ hoặc disk; replica tăng độ sẵn sàng nhưng làm tăng chi phí lưu trữ và ghi.

| Mục tiêu tăng | Lợi ích | Chi phí hoặc đánh đổi thường gặp |
|---|---|---|
| Độ bền | Ít mất span khi có sự cố | Thêm replica, queue bền vững, fsync hoặc xác nhận đồng bộ làm tăng I/O và latency |
| Độ trễ thấp | Trace xuất hiện nhanh hơn | Batch nhỏ, refresh thường xuyên và ít buffer làm tăng request overhead |
| Thông lượng cao | Xử lý được nhiều span hơn | Batch lớn, concurrency và buffer cao tiêu thụ RAM, CPU và disk |
| Chi phí thấp | Giảm hạ tầng và vận hành | Ít replica, retention ngắn hoặc sampling mạnh làm giảm khả năng phục hồi/điều tra |

Không có cấu hình tối ưu cho mọi môi trường. Trace phục vụ kiểm toán hoặc giao dịch quan trọng có thể cần độ bền cao hơn trace debug ngắn hạn. Mục tiêu cần được xác định theo từng nhóm dữ liệu và thời hạn lưu trữ.

## 2. Độ bền là thuộc tính xuyên suốt pipeline

Luồng dữ liệu minh họa:

```mermaid
flowchart LR
    A["Ứng dụng / SDK"] --> B["OTLP receiver"]
    B --> C["Collector processors"]
    C --> D["Sending queue / Kafka"]
    D --> E["Storage exporter"]
    E --> F["Storage backend"]
    F --> G["Index và Query"]
```

Ở mỗi chặng có một cửa sổ mất dữ liệu:
- SDK có thể giữ span trong batch processor hoặc exporter queue; tiến trình crash trước khi export có thể làm mất dữ liệu còn trong RAM.
- Collector có thể ACK request sau khi nhận dữ liệu, nhưng nếu chưa ghi vào persistent queue thì crash vẫn có thể làm mất batch.
- Kafka có thể lưu message bền vững theo replication và acknowledgement policy, nhưng message vẫn hết hạn theo retention hoặc bị xóa do thao tác quản trị.
- Storage exporter có thể nhận timeout sau khi backend đã ghi một phần hoặc toàn bộ batch; retry có thể tạo lần ghi lặp.
- Backend có thể ACK trước khi dữ liệu được refresh để tìm kiếm; khả năng truy vấn ngay không đồng nghĩa với độ bền sau mất điện.
- Snapshot/backup bảo vệ trước một số lỗi logic và xóa nhầm, nhưng có RPO và RTO riêng.

Vì vậy, cần vẽ rõ điểm ACK ở từng tầng. Nếu upstream coi OTLP request thành công là dữ liệu đã an toàn, nhưng Collector chỉ giữ trong RAM, RPO thực tế vẫn có thể lớn hơn mục tiêu. Tương tự, Kafka ACK không chứng minh trace đã được ghi vào storage Jaeger.

## 3. Chọn RPO và RTO theo giá trị của trace

RPO trả lời câu hỏi “có thể mất tối đa bao nhiêu dữ liệu khi xảy ra sự cố?”. RTO trả lời “cần bao lâu để khôi phục khả năng tiếp nhận hoặc truy vấn?”. Hai mục tiêu có thể khác nhau giữa live ingestion và truy vấn lịch sử.

Ví dụ phân loại chính sách:

| Nhóm telemetry | RPO tham khảo | RTO tham khảo | Thiết kế thường cân nhắc |
|---|---|---|---|
| Trace debug ngắn hạn | Có thể chấp nhận mất một phần nhỏ | Phục hồi nhanh, không cần archive dài | Sampling, queue giới hạn, retention ngắn |
| Trace production dùng điều tra sự cố | Thấp hơn, cần giảm mất span khi node restart | Khôi phục ingestion trong thời gian xác định | Persistent queue, Kafka replication, storage replica |
| Trace phục vụ kiểm toán hoặc yêu cầu lưu giữ | Theo chính sách dữ liệu và quy định | Có quy trình restore đã kiểm thử | Replication, snapshot ngoài cluster, kiểm soát truy cập và audit |

Các mốc trong bảng chỉ là ví dụ để tổ chức thảo luận, không phải giá trị mặc định của Jaeger. Xác định RPO/RTO bằng yêu cầu nghiệp vụ, khối lượng dữ liệu, thời gian phục hồi backend và khả năng chi trả.

RPO bằng không trên toàn pipeline thường đòi hỏi giao thức xác nhận đồng bộ ở mọi ranh giới, không chỉ bật replica. Với hệ thống telemetry, chi phí này có thể rất cao. Nhiều tổ chức chọn at-least-once với persistent queue và sink idempotent để giảm mất dữ liệu mà vẫn chấp nhận khả năng replay.

## 4. Batch size và thời gian chờ

Batching gom nhiều span thành một lần gửi. Batch lớn thường tăng hiệu quả network và giảm số request, nhờ đó tăng throughput. Đổi lại, span đầu tiên trong batch phải chờ các span sau hoặc hết thời gian flush; batch lớn cũng tiêu thụ bộ nhớ và làm payload nặng hơn.

Batch nhỏ có lợi khi:
- Cần giảm thời gian từ lúc tạo span đến lúc gửi.
- Lưu lượng thấp và không muốn chờ đủ batch.
- Backend giới hạn kích thước request hoặc có latency thấp.

Batch lớn có lợi khi:
- Lưu lượng cao và chi phí mỗi request đáng kể.
- Backend xử lý bulk hiệu quả.
- Mạng có overhead cao và payload có thể nén tốt.

Không chỉ chỉnh số span tối đa trong batch. Cần xem cả timeout flush, giới hạn byte, số batch đồng thời và kích thước span. Một trace chứa attributes hoặc events lớn có thể làm batch vượt giới hạn dù số span không cao. Nếu exporter chỉ flush khi batch đầy, traffic thấp có thể làm tăng đáng kể thời gian chờ.

Ví dụ cấu hình batch processor OpenTelemetry Collector mang tính minh họa:

```yaml
processors:
  batch:
    timeout: 2s
    send_batch_size: 2048
    send_batch_max_size: 4096
```

Các trường và ý nghĩa chính xác cần kiểm tra theo phiên bản Collector. Đây là ví dụ cho processor batch trong Collector pipeline, không phải cấu hình riêng của Jaeger storage exporter. Thử nghiệm với lưu lượng thực tế và đo cả throughput lẫn p50/p95 của thời gian export.

## 5. Queue trong RAM và persistent queue

Queue hấp thụ chênh lệch tạm thời giữa tốc độ nhận và tốc độ ghi. Queue trong RAM có độ trễ thấp và đơn giản, nhưng dữ liệu có thể mất khi tiến trình restart, OOM hoặc node bị lỗi. Persistent queue ghi dữ liệu xuống disk để có thể tiếp tục sau restart, nhưng làm tăng I/O, dung lượng volume và độ trễ xác nhận.

| Loại queue | Điểm mạnh | Rủi ro/chi phí |
|---|---|---|
| RAM queue | Nhanh, ít cấu hình, độ trễ thấp | Mất dữ liệu khi tiến trình hoặc node dừng; cạnh tranh heap với pipeline |
| Persistent queue | Có thể phục hồi sau restart; hấp thụ gián đoạn dài hơn | Disk I/O, volume, giới hạn dung lượng, quản lý corruption và replay |
| Kafka buffer | Tách producer/consumer, lưu theo partition, có retention và replication | Vận hành cluster, network hop, lag, duplicate khi replay và chi phí broker |

Queue không làm tăng throughput bền vững nếu tốc độ ghi trung bình thấp hơn tốc độ nhận trung bình. Nó chỉ trì hoãn thời điểm đầy. Nếu ingestion nhận 20.000 span/giây nhưng storage chỉ ghi 15.000 span/giây trong thời gian dài, backlog sẽ tiếp tục tăng. Cần tăng năng lực sink, giảm tải có chủ đích hoặc điều chỉnh sampling.

Ước lượng thời gian queue có thể hấp thụ burst:

```text
Thời gian đệm ≈ dung lượng queue khả dụng / (tốc độ nhận - tốc độ ghi)
```

Công thức chỉ áp dụng khi tốc độ nhận lớn hơn tốc độ ghi và dùng cùng đơn vị dữ liệu. Trong thực tế, cần tính overhead, kích thước span thay đổi, giới hạn byte, tốc độ drain sau sự cố và khoảng trống dự phòng.

## 6. Kafka replication và xác nhận ghi

Khi dùng Kafka làm buffer, độ bền phụ thuộc replication factor, số replica đang đồng bộ (ISR), producer acknowledgement, cấu hình broker và nơi đặt các broker. Replication factor cao hơn có thể chịu lỗi nhiều broker hơn, nhưng tăng disk, network replication và chi phí vận hành.

Ví dụ các thuộc tính producer thường được xem xét:

```properties
acks=all
enable.idempotence=true
compression.type=zstd
```

`acks=all` yêu cầu broker xác nhận theo tập replica trong ISR theo semantics của Kafka; nó cần được kết hợp với replication factor và `min.insync.replicas` phù hợp. Nếu ISR không đủ, producer có thể nhận lỗi thay vì ghi với mức bền vững yêu cầu. Producer idempotence giảm duplicate do một số lần retry của producer, nhưng không chống duplicate do consumer replay hoặc ghi storage nhiều lần.

Không chọn replication factor chỉ theo số broker. Bố trí broker trên các node và availability zone độc lập; nếu mọi replica nằm trong cùng failure domain, sự cố vùng có thể làm mất tất cả bản sao. Cân nhắc thời gian retention và dung lượng để giữ backlog đủ lâu trong khi storage được phục hồi.

Kafka ACK chỉ xác nhận message ở Kafka theo cấu hình, không xác nhận trace đã được lưu vào Jaeger storage. Consumer có thể crash sau khi storage ghi nhưng trước khi commit offset, khiến message được đọc lại. Sink nên có semantics ghi lặp lại an toàn hoặc cơ chế phát hiện duplicate.

## 7. Replica, refresh và độ bền của storage backend

Với OpenSearch/Elasticsearch, primary shard và replica shard phân phối dữ liệu trên cluster. Replica tăng khả năng chịu lỗi node và có thể phục vụ truy vấn đọc, nhưng tăng dung lượng disk và chi phí ghi. Đặt replica ở node hoặc zone khác primary tương ứng để tránh một lỗi hạ tầng làm mất cả hai bản.

Refresh interval ảnh hưởng tới thời điểm document có thể được tìm kiếm. Refresh thường xuyên giúp trace xuất hiện sớm trong Jaeger Query nhưng tạo thêm segment và công việc I/O. Refresh thưa hơn có thể tăng hiệu quả ghi nhưng làm chậm khả năng tìm thấy trace mới. Refresh không giống fsync hay snapshot; không dùng refresh interval như chỉ báo duy nhất về durability.

Backend có thể ACK bulk request trong khi document chưa xuất hiện ngay trong search do refresh. Ngoài ra, bulk response có thể thành công ở cấp HTTP nhưng một số item vẫn lỗi. Exporter và consumer cần kiểm tra trạng thái từng item hoặc semantics lỗi của storage client trước khi xác nhận batch hoàn tất.

Để bảo vệ dữ liệu:
- Dùng replica theo yêu cầu availability và phân bố qua failure domain.
- Theo dõi cluster health, unassigned shard, disk watermark và indexing rejection.
- Cấu hình snapshot repository ngoài cluster để bảo vệ trước xóa nhầm hoặc lỗi logic.
- Kiểm thử restore và xác minh Jaeger Query đọc được trace sau phục hồi.
- Thiết lập retention phù hợp để tránh disk đầy và backend chuyển sang read-only.

Replica bảo vệ trước một số lỗi node; snapshot bảo vệ trước một số lỗi dữ liệu hoặc thao tác. Hai cơ chế bổ sung cho nhau và không thể thay thế lẫn nhau.

## 8. Sampling là đánh đổi giữa chi phí và khả năng quan sát

Giảm sampling rate thường giảm số span phải truyền, xử lý và lưu. Điều đó làm giảm CPU, network, disk và chi phí backend, nhưng cũng giảm khả năng tìm thấy một request cụ thể. Sampling ở SDK (head sampling) có thể loại trace ngay khi bắt đầu. Tail sampling ở Collector có thể giữ trace theo trạng thái hoặc latency nhưng cần buffer và chờ đủ dữ liệu trước khi quyết định.

Khi dùng tail sampling, bộ nhớ và độ trễ phụ thuộc số trace đang chờ quyết định, thời gian chờ và kích thước span. Nếu Collector thiếu RAM hoặc policy giữ trace quá lâu, processor có thể từ chối hoặc loại dữ liệu. Nếu các span của cùng trace bị phân tán qua nhiều tail sampler, quyết định có thể dựa trên dữ liệu không đầy đủ.

Không giảm sampling chỉ để giải quyết backend quá tải mà không xem xét giá trị điều tra. Có thể ưu tiên trace lỗi, trace chậm hoặc nhóm service quan trọng bằng policy phù hợp, nhưng tập trace còn lại sẽ có thiên lệch. Không dùng số trace đã sample làm mẫu số trực tiếp để tính request rate hoặc error rate nếu không hiệu chỉnh.

## 9. Backpressure và hành vi khi queue đầy

Backpressure giúp báo hiệu cho tầng trước rằng hệ thống không thể tiếp nhận thêm dữ liệu với tốc độ hiện tại. Nếu mọi tầng cứ ACK nhanh và đẩy backlog sang queue tiếp theo, sự cố chỉ bị che giấu cho tới khi RAM hoặc disk đầy.

Khi queue gần đầy, cần xác định hành vi được thiết kế:
- Tạm dừng hoặc giảm tốc độ đọc từ Kafka.
- Trả lỗi để upstream retry theo backoff.
- Giảm concurrency hoặc batch rate.
- Chuyển dữ liệu lỗi sang DLQ nếu lỗi thuộc loại không thể xử lý ở luồng chính.
- Drop theo chính sách rõ ràng khi bảo vệ hệ thống quan trọng hơn việc giữ toàn bộ telemetry.

Không để queue overflow âm thầm. Theo dõi queue utilization, oldest item age, retry count, dropped spans và thời gian drain. Khi storage phục hồi, tốc độ drain cần cao hơn ingestion hiện tại để backlog giảm; nếu không, queue sẽ không bao giờ trở về mức bình thường.

## 10. Chi phí tài nguyên và cách ước lượng

Chi phí không chỉ là dung lượng trace. Một cấu hình độ bền cao có thể cần nhiều thành phần:

| Thành phần | Tài nguyên tăng theo | Tác động chính |
|---|---|---|
| Collector batch/queue | Số span chờ, kích thước payload, concurrency | RAM hoặc disk, CPU encode/decode |
| Kafka | Ingestion rate, retention, replication factor, partition count | Disk, network, broker CPU và heap |
| OpenSearch/Elasticsearch | Span/ngày, mapping, shard, replica, retention | Disk, heap, CPU, IOPS và snapshot |
| Persistent volume | Queue backlog và thời gian gián đoạn cần chịu | Dung lượng, IOPS, chi phí storage class |
| Backup/snapshot | Dữ liệu cần bảo vệ và số bản giữ lại | Dung lượng archive, network và thời gian restore |

Ước lượng dung lượng lưu trace sơ bộ:

```text
Primary data/day = spans/day × kích thước trung bình sau index
Primary retention = primary data/day × số ngày giữ
Physical storage ≈ primary retention × (1 + số replica) + overhead + reserve
```

Đây là ước lượng ban đầu. Cần đo kích thước thực tế từ index, bao gồm mapping, segment, compression và metadata. Dự phòng disk cho merge, shard relocation, recovery và burst. Snapshot có thể dùng cơ chế nén và lưu trữ khác, nên tính riêng.

Đối với queue, ước lượng theo byte thay vì chỉ số span vì span có thể có số lượng attributes/events rất khác nhau. Persistent queue cần dung lượng cho backlog trong thời gian storage gián đoạn cộng thêm khoảng trống an toàn. Không cấp volume đúng bằng mức trung bình dự tính.

## 11. Thiết kế chính sách theo từng tầng

Một thiết kế cân bằng có thể phân chia trách nhiệm:

1. **SDK:** dùng batch processor và exporter timeout hợp lý; không giữ batch trong RAM quá lâu.
2. **Collector gateway:** dùng queue giới hạn, retry có backoff và metric về accepted/refused/exported spans.
3. **Kafka nếu có:** cấu hình replication, ISR, retention và producer ACK theo RPO; theo dõi consumer lag.
4. **Storage exporter:** kiểm tra partial bulk failure, retry và queue semantics; tránh retry vô hạn lỗi mapping hoặc quyền.
5. **Backend:** dùng replica phù hợp, index/shard sizing, refresh interval và retention theo workload.
6. **Backup:** snapshot định kỳ, lưu ngoài failure domain và kiểm thử restore.
7. **Query:** theo dõi thời gian từ export tới khi trace có thể tìm kiếm, tách khỏi thời gian ACK của receiver.

Không phải mọi Jaeger v2 distribution đều đóng gói cùng extension/exporter. Tên component và trường cấu hình phụ thuộc bản build. Xác minh schema của phiên bản đang triển khai; không sao chép nguyên một cấu hình Collector hoặc Kafka exporter từ ví dụ khác rồi giả định nó được hỗ trợ.

## 12. Ví dụ chọn cấu hình cho ba mức yêu cầu

| Mức sử dụng | Thiết kế tham khảo | Điều cần chấp nhận |
|---|---|---|
| Development | Sampling cao hoặc không sampling trong test ngắn; queue RAM nhỏ; storage đơn node | Có thể mất trace khi restart; không dùng làm bằng chứng production |
| Production thông thường | Collector queue giới hạn; retry có backoff; Kafka hoặc persistent queue nếu cần; storage replica; snapshot | Có thể có replay/duplicate; cần theo dõi lag và retention |
| Trace có yêu cầu lưu giữ cao | Persistent buffering; Kafka replication/ACK phù hợp; sink idempotent; storage replica đa zone; snapshot ngoài cluster và restore test | Chi phí disk/network cao hơn, latency ACK và vận hành phức tạp hơn |

Đây là các mẫu kiến trúc, không phải cấu hình cố định. Nếu mục tiêu latency rất thấp, có thể tách đường ingest khỏi truy vấn: ACK sau khi ghi vào buffer bền vững, còn index và search diễn ra bất đồng bộ. Khi đó, cần công bố rõ độ trễ xuất hiện trong UI và đảm bảo buffer có dung lượng, retention cùng cảnh báo phù hợp.

## 13. Kiểm chứng trade-off bằng thử nghiệm tải và lỗi

Không chọn batch size, queue size hoặc replica chỉ dựa trên suy đoán. Tạo một workload đại diện với số span/giây, kích thước attributes, trace fan-out và phân bố duration gần production. Đo baseline rồi thay đổi từng yếu tố.

Các phép thử hữu ích:
- Tăng dần ingestion rate để xác định throughput ổn định và điểm bắt đầu tăng queue.
- Tắt hoặc cô lập một storage node để kiểm tra replica và thời gian phục hồi.
- Ngắt kết nối backend trong một khoảng xác định để kiểm tra queue, retry và RPO.
- Restart Collector khi queue có dữ liệu để xác minh dữ liệu RAM hay persistent được bảo toàn.
- Restart Kafka consumer sau khi backend đã ghi nhưng trước khi offset commit để kiểm tra duplicate.
- Tăng refresh interval để đo ảnh hưởng tới thời điểm trace xuất hiện trong Query.
- Thử restore snapshot trên môi trường tách biệt để đo RTO.

Ghi lại các chỉ số ở cùng một cửa sổ thời gian:

| Nhóm đo | Chỉ số | Câu hỏi cần trả lời |
|---|---|---|
| Ingestion | OTLP accepted/refused, span rate | Có mất dữ liệu ở đầu vào không? |
| Queue | Utilization, oldest item age, drain rate | Buffer chịu được gián đoạn bao lâu? |
| Export | Retry, timeout, bulk failure | Sink có theo kịp không? |
| Storage | Indexing latency, rejection, heap, disk, shard health | Backend bị giới hạn bởi tài nguyên nào? |
| Query | Trace availability delay, search latency | Dữ liệu xuất hiện nhanh tới mức nào? |
| Durability | Số trace thử nghiệm còn lại sau lỗi/restart/restore | RPO thực tế là bao nhiêu? |

Định danh trace kiểm thử trước khi chạy. Sau sự cố, tìm theo trace ID để xác nhận span nào còn, span nào mất hoặc trùng. So sánh số liệu theo từng tầng để tìm cửa sổ mất dữ liệu; đừng chỉ dựa trên tổng số trace hiển thị trong UI vì sampling và query limit có thể làm lệch kết quả.

## 14. Vận hành và cảnh báo

Dashboard nên tách ingestion, buffering, export, backend và Query. Một metric tổng thể “collector healthy” không đủ để biết storage có backlog hay trace đã được index.

Các cảnh báo thường cần có:
- Queue utilization cao hoặc tăng liên tục.
- Tuổi message/span cũ nhất vượt mục tiêu RPO/RTO.
- Retry, refused spans hoặc dropped spans tăng đột biến.
- Kafka consumer lag không giảm sau khi backend phục hồi.
- Bulk rejection, indexing pressure hoặc disk watermark vượt ngưỡng.
- Replica shard unassigned hoặc snapshot thất bại.
- Thời gian từ OTLP ACK tới khi trace tìm kiếm được tăng cao.

Alert phải có runbook: xác định tầng lỗi, kiểm tra backlog, giảm tốc độ hoặc concurrency, xác minh dung lượng còn lại, phục hồi backend và theo dõi drain. Không tăng queue size nếu chưa biết sink có thể xử lý backlog trong thời gian hợp lý hay không.

## 15. Checklist quyết định cấu hình

- Xác định trace thuộc nhóm dữ liệu nào và giá trị điều tra của nó.
- Đặt RPO, RTO và thời hạn retention rõ ràng.
- Ghi lại điểm ACK ở SDK, Collector, Kafka và storage.
- Chọn batch size, timeout và concurrency dựa trên latency cùng throughput đo được.
- Dùng persistent queue hoặc Kafka khi cần vượt qua restart/gián đoạn; tính dung lượng theo byte.
- Chọn replication và ACK theo failure domain và RPO.
- Phân biệt replica, refresh và snapshot; không coi chúng thay thế nhau.
- Đặt backpressure và hành vi queue-full rõ ràng.
- Kiểm soát sampling để cân bằng chi phí với khả năng quan sát.
- Theo dõi retry, lag, drop, bulk rejection, disk, heap và Query availability delay.
- Thử nghiệm lỗi node, restart, mất kết nối và restore trước production.
- Kiểm tra duplicate và khả năng replay sau các cửa sổ crash.

Độ bền, độ trễ, thông lượng và chi phí tài nguyên liên hệ trực tiếp trong từng tầng của Jaeger v2. Batch và queue giúp tăng hiệu quả nhưng cần kiểm soát thời gian chờ và backlog; Kafka replication cùng storage replica giảm nguy cơ mất dữ liệu nhưng tăng disk và network; refresh nhanh làm trace xuất hiện sớm hơn nhưng tăng I/O; snapshot bổ sung khả năng phục hồi nhưng cần dung lượng và thời gian restore. Khi xác định RPO/RTO, đo tải thực tế và thử các tình huống lỗi, đội vận hành có thể chọn cấu hình phù hợp với giá trị của trace thay vì tối ưu một chỉ số riêng lẻ.
