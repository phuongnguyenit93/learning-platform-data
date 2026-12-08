# Exporter queue, wait_for_result và thời điểm trả phản hồi

Trong pipeline Jaeger v2, exporter có thể ghi trace trực tiếp vào storage hoặc đưa dữ liệu vào một hàng đợi để worker gửi đi sau. Khi queue được bật, tùy chọn wait_for_result quyết định lời gọi export có chờ kết quả xử lý của phần tử trong queue hay trả về ngay sau khi enqueue thành công. Sự khác biệt này ảnh hưởng đến thời điểm caller nhận phản hồi, cách lỗi truyền ngược về receiver và mức backpressure mà pipeline tạo ra.

Một phản hồi success vì vậy cần được diễn giải theo ranh giới xác nhận. Nó có thể chỉ có nghĩa dữ liệu đã được nhận vào queue; hoặc có nghĩa exporter đã hoàn tất thao tác gửi đến backend theo contract của component. Nó cũng chưa chắc đồng nghĩa trace đã có thể tìm kiếm ngay trong Jaeger UI, vì backend có thể cần refresh hoặc hoàn tất xử lý nội bộ. Muốn đánh giá độ bền dữ liệu, phải biết chính xác queue nằm ở đâu, queue lưu trong memory hay storage bền vững, và response được trả ở thời điểm nào.

## 1. Exporter queue nằm ở đâu trong pipeline?

Jaeger v2 sử dụng kiến trúc dựa trên OpenTelemetry Collector. Ứng dụng gửi span qua OTLP đến receiver; dữ liệu đi qua processor rồi đến exporter ghi vào trace storage hoặc chuyển tiếp đến hệ thống khác.

Khi exporter có sending queue, luồng xử lý khái quát như sau:

~~~text
Ứng dụng / OTLP client
          |
          v
Jaeger v2 receiver
          |
       processors
          |
          v
     Exporter API
          |
       enqueue
          |
          v
    Sending queue
          |
     worker consumers
          |
          v
  Backend exporter request
          |
          v
 OpenSearch / Elasticsearch /
 storage backend khác
~~~

Queue tách tốc độ tiếp nhận dữ liệu khỏi tốc độ gửi đến backend. Khi backend chậm, exporter có thể tiếp tục nhận thêm công việc cho đến khi queue đạt giới hạn. Worker đọc phần tử trong queue, thực hiện export và xử lý retry theo cấu hình.

Queue có thể là in-memory hoặc sử dụng storage extension để lưu bền vững. Cách cấu hình và component hỗ trợ phụ thuộc OpenTelemetry Collector components được đóng gói trong Jaeger v2 distribution đang chạy. Không phải mọi exporter hoặc binary đều hỗ trợ cùng các trường queue.

## 2. Phân biệt enqueue acknowledgment và export completion

Khi sending queue được bật, có hai mốc thường cần phân biệt:

- **Enqueue acknowledgment:** exporter đã nhận phần tử và đưa nó vào queue.
- **Export completion:** worker đã gửi dữ liệu và nhận kết quả từ backend theo contract của exporter.

Nếu wait_for_result là false, lời gọi export có thể trả về sau khi enqueue thành công. Caller không cần chờ worker hoàn tất. Nếu wait_for_result là true, lời gọi export chờ kết quả của phần tử đã enqueue; thành công hoặc lỗi từ quá trình gửi có thể được truyền ngược về caller.

| Trạng thái | wait_for_result=false | wait_for_result=true |
|---|---|---|
| Queue nhận dữ liệu | Caller có thể nhận success sau enqueue | Caller tiếp tục chờ |
| Worker gửi backend | Có thể vẫn đang xử lý sau khi caller đã nhận success | Caller chờ kết quả xử lý |
| Backend trả lỗi | Thường được xử lý ở worker; không thể quay lại response đã trả | Có thể được trả về qua lời gọi export nếu component hỗ trợ truyền kết quả |
| Latency caller | Thường thấp hơn, gần thời gian enqueue | Bao gồm queue wait và thời gian export/retry |
| Backpressure | Có thể ít truyền ngược hơn cho đến khi queue đầy | Có thể truyền ngược rõ hơn do caller chờ |

Đây là semantics tổng quát của queue exporter dựa trên exporter helper có hỗ trợ wait_for_result. Cần xác nhận field và hành vi cụ thể trong component/version đang dùng. Một exporter tự triển khai queue riêng có thể có contract khác.

## 3. wait_for_result=false: trả về sau khi enqueue

Với wait_for_result=false, exporter thường xác nhận lời gọi sau khi dữ liệu đã được đưa vào queue thành công. Worker có thể chưa bắt đầu gửi backend tại thời điểm response được trả về.

Ví dụ:

1. Receiver nhận một batch OTLP.
2. Processor chuyển batch đến exporter.
3. Exporter thêm batch vào queue.
4. Exporter trả success cho caller.
5. Worker lấy batch khỏi queue.
6. Worker gửi batch đến OpenSearch/Elasticsearch.
7. Backend trả kết quả ghi; nếu lỗi retryable, exporter có thể retry theo policy.

Trong trường hợp này, success ở bước 4 chỉ xác nhận enqueue. Nếu worker gặp lỗi sau đó, response ở bước 4 không thể thay đổi thành failure. Lỗi phải được quan sát qua retry metrics, exporter logs, queue state hoặc các tín hiệu khác.

Ưu điểm là giảm thời gian chờ ở caller và giúp pipeline hấp thụ burst ngắn. Rủi ro là upstream có thể đã nhận success trong khi dữ liệu vẫn đang chờ xử lý. Nếu queue chỉ nằm trong memory và tiến trình dừng đột ngột, các phần tử chưa được gửi có thể mất.

Không nên dùng response enqueue success làm bằng chứng rằng trace đã được lưu bền vững trong storage.

## 4. wait_for_result=true: chờ kết quả của phần tử trong queue

Với wait_for_result=true, lời gọi export chờ cho đến khi worker xử lý phần tử tương ứng và trả kết quả. Thời gian response có thể bao gồm:

- Thời gian chờ một vị trí trong queue.
- Thời gian worker nhận và xử lý batch.
- Thời gian gửi request đến backend.
- Thời gian retry nếu gặp lỗi tạm thời.
- Thời gian chờ backend phản hồi cuối cùng.

Nếu backend khỏe và queue ngắn, thời gian chờ có thể gần với latency ghi backend cộng một phần queue overhead. Nếu backend chậm hoặc queue backlog lớn, response có thể kéo dài đáng kể.

Khi exporter trả lỗi cuối cùng, caller có thể nhận lỗi đó và pipeline phía trước có cơ hội retry hoặc báo lỗi về upstream. Điều này chỉ đúng nếu các lớp receiver/processor phía trước giữ và truyền acknowledgment đồng bộ; một processor bất đồng bộ hoặc một ranh giới queue khác có thể làm thay đổi nơi lỗi được quan sát.

wait_for_result=true không tự làm queue trở nên bền vững. Nó điều khiển việc caller có chờ kết quả xử lý hay không; durability phụ thuộc storage queue, backend và các cơ chế ghi khác.

## 5. Thời điểm phản hồi đi ngược qua pipeline

Trong Collector pipeline, receiver thường gọi downstream consumer và nhận kết quả khi phần xử lý downstream trả về. Nếu exporter trả success ngay sau enqueue, success đó có thể lan ngược về receiver dù backend write còn đang chờ. Nếu exporter chờ kết quả, lỗi backend có thể truyền ngược qua các lớp đồng bộ.

Sơ đồ thời điểm:

~~~text
wait_for_result=false

Receiver -> Processor -> Exporter enqueue -> return success
                                |
                                +---- Worker -> Backend write sau đó


wait_for_result=true

Receiver -> Processor -> Exporter enqueue -> chờ worker
                                               |
                                               v
                                         Backend write
                                               |
                                  success/error trả ngược
                                               |
                                               v
                                      Receiver response
~~~

Đường truyền lỗi thực tế còn phụ thuộc batch processor, retry processor, receiver protocol và cách component triển khai acknowledgment. Không nên suy ra response của OTLP client chỉ từ một field exporter nếu chưa kiểm tra toàn pipeline.

Một trace có thể đi qua nhiều queue: SDK batch processor, Collector exporter queue, Kafka và queue nội bộ của storage backend. Mỗi queue tạo một ranh giới nhận dữ liệu riêng. Cần ghi rõ response nào xác nhận dữ liệu ở ranh giới nào.

## 6. Queue trong memory và persistent queue

wait_for_result và queue durability là hai khái niệm độc lập.

| Loại queue | Dữ liệu tồn tại ở đâu | Hành vi khi process restart |
|---|---|---|
| In-memory queue | RAM của process | Phần tử chưa xử lý có thể mất khi process dừng |
| Persistent queue | Storage extension hoặc cơ chế lưu bền vững được cấu hình | Có thể khôi phục phần tử sau restart nếu storage và checkpoint hoạt động đúng |

Persistent queue thường dùng storage extension như file-backed storage nếu component và distribution hỗ trợ. Cần kiểm tra cách queue ghi dữ liệu, flush, checkpoint, recovery và giới hạn disk. Không nên giả định persistent queue bảo đảm dữ liệu trước mọi loại lỗi: disk có thể hỏng, filesystem đầy, volume không được mount lại hoặc dữ liệu queue bị corrupt.

Một cấu hình wait_for_result=true với in-memory queue vẫn có thể mất các phần tử đang chờ nếu process bị kill sau khi response đã được trả ở một ranh giới khác. Ngược lại, persistent queue với wait_for_result=false có thể giữ dữ liệu qua restart nhưng caller vẫn nhận success trước khi backend ghi xong. Hai tùy chọn giải quyết hai vấn đề khác nhau.

## 7. Ví dụ cấu hình sending queue

Ví dụ sau minh họa các ý tưởng cấu hình thường gặp trong exporter helper:

~~~yaml
exporters:
  otlp:
    endpoint: trace-backend:4317
    sending_queue:
      enabled: true
      num_consumers: 8
      queue_size: 5000
      wait_for_result: true
      storage: file_storage
    retry_on_failure:
      enabled: true
      initial_interval: 1s
      max_interval: 30s
      max_elapsed_time: 5m

extensions:
  file_storage:
    directory: /var/lib/otelcol/queue
~~~

Đây là ví dụ khái niệm, không phải cấu hình có thể áp dụng nguyên trạng cho mọi Jaeger v2 exporter. Tên exporter, storage extension, vị trí của field, đơn vị queue_size và hỗ trợ wait_for_result phụ thuộc component/version. Một số Jaeger storage exporter có thể không sử dụng exporter helper hoặc không expose các trường giống ví dụ.

Trước khi triển khai:

1. Xác định Jaeger v2 version và distribution.
2. Xác nhận exporter đang dùng có sending queue.
3. Kiểm tra schema có field wait_for_result và giá trị mặc định của phiên bản đó.
4. Xác nhận storage extension được hỗ trợ và được khai báo trong service extensions.
5. Xác định queue_size đếm requests, items hay bytes.
6. Kiểm tra quyền ghi, dung lượng và persistence của volume.
7. Chạy thử để xác nhận thời điểm response và cách lỗi được trả về.

## 8. Queue capacity và thời gian chờ

Queue cần đủ lớn để hấp thụ burst nhưng không nên được xem là giải pháp cho tình trạng backend thiếu throughput kéo dài. Nếu tốc độ enqueue cao hơn tốc độ worker xử lý, backlog sẽ tăng.

Gọi:

- Q là số lượng phần tử đang chờ.
- C là tốc độ xử lý tổng của các worker, tính bằng phần tử/giây.
- I là tốc độ enqueue mới, tính bằng phần tử/giây.

Nếu C lớn hơn I, backlog có thể giảm. Nếu C bằng hoặc nhỏ hơn I trong thời gian dài, queue không thể tự thoát backlog.

Thời gian chờ gần đúng do queue có thể ước lượng bằng:

\[
W_q \approx \frac{Q}{C}
\]

Đây là mô hình đơn giản; kích thước batch, phân phối thời gian xử lý và số worker ảnh hưởng kết quả. Nếu queue có 4.000 batch chờ và worker xử lý tổng cộng 200 batch/giây, thời gian chờ ước tính khoảng 20 giây, chưa tính thời gian ghi batch hiện tại và retry.

Với wait_for_result=true, queue wait có thể trở thành một phần latency caller. Với wait_for_result=false, caller có thể không chờ khoảng thời gian này nhưng backlog vẫn tồn tại và có nguy cơ chạm capacity.

## 9. Queue size không phải lúc nào cũng là số span

Queue size có thể đo theo requests, items hoặc bytes tùy exporter helper và phiên bản. Một queue có 1.000 requests không có nghĩa chỉ chứa 1.000 span; mỗi request có thể chứa một batch với số span rất khác nhau.

Khi tính capacity, cần biết:

- Queue sizer đang dùng.
- Số span trung bình và phân vị cao trong mỗi batch.
- Kích thước serialized của batch.
- Memory overhead của object và encoding.
- Số consumer và concurrency.
- Tốc độ ingest burst và thời gian backend có thể chậm.
- Dung lượng disk nếu dùng persistent queue.

Nếu queue đo theo requests nhưng batch size tăng gấp 10, memory/disk cần thiết có thể tăng mạnh dù queue utilization theo request không đổi. Theo dõi cả queue occupancy và process memory/disk để tránh đánh giá thiếu tải.

## 10. Backpressure và hành vi khi queue đầy

Khi queue đầy, exporter không thể nhận thêm công việc theo cách thông thường. Hành vi phụ thuộc cấu hình và implementation: có thể block caller, trả lỗi, hoặc áp dụng overflow policy riêng.

Một số exporter helper có tùy chọn block_on_overflow để quyết định việc enqueue chờ chỗ trống hay thất bại khi queue đầy. Tên field và semantics phải được xác minh theo phiên bản. Nếu queue không block và trả lỗi, receiver có thể nhận lỗi export nếu acknowledgment còn đồng bộ. Nếu queue block, latency caller có thể tăng và backpressure truyền ngược đến upstream.

Backpressure có lợi khi nó ngăn hệ thống nhận dữ liệu vượt capacity. Tuy nhiên, nếu upstream không có retry hoặc buffer riêng, backpressure có thể khiến ứng dụng/SDK drop telemetry. Vì vậy, cần theo dõi từ đầu đến cuối:

- Receiver accepted/refused requests.
- Exporter enqueue failures.
- Queue utilization và queue-full events.
- Upstream retry và dropped telemetry.
- Worker throughput và backend rejection.

Không nên tăng queue size vô hạn để tránh lỗi queue-full. Điều đó có thể làm process hết RAM hoặc disk và khiến sự cố nghiêm trọng hơn.

## 11. Retry và ý nghĩa lỗi cuối cùng

Exporter thường retry các lỗi được phân loại là tạm thời. Ví dụ backend quá tải hoặc network timeout có thể phục hồi sau backoff. Lỗi cấu hình hoặc dữ liệu không hợp lệ như mapping conflict có thể không thể giải quyết bằng retry.

Một policy retry thường có các thành phần:

- initial_interval: thời gian chờ trước lần retry đầu.
- max_interval: giới hạn khoảng chờ giữa các lần retry.
- max_elapsed_time: tổng thời gian retry tối đa.
- Exponential backoff và jitter để tránh retry đồng loạt.
- Phân loại retryable/non-retryable theo component.

Với wait_for_result=true, lời gọi có thể chờ toàn bộ khoảng retry cho phần tử đó trước khi nhận kết quả cuối, tùy implementation. Điều này có thể làm response rất lâu nếu max_elapsed_time lớn. Với wait_for_result=false, caller có thể đã nhận success từ enqueue trong khi worker tiếp tục retry; lỗi cuối cùng cần được phát hiện qua telemetry và logs.

Khi retry hết hạn, phần tử có thể bị loại khỏi queue và ghi nhận lỗi. Cần xác định chính sách sau retry exhaustion: drop, dead-letter nếu có hỗ trợ, hay chuyển lỗi sang thành phần khác. Không nên giả định queue sẽ giữ vĩnh viễn phần tử thất bại.

## 12. Queue, retry và duplicate data

Nếu worker gửi batch đến backend và backend ghi thành công nhưng response bị mất trên mạng, exporter có thể không biết kết quả và retry. Điều này tạo khả năng gửi lại dữ liệu đã được backend nhận.

Tác động duplicate phụ thuộc cách storage exporter tạo document ID và backend xử lý thao tác index. Nếu ID ổn định và thao tác idempotent, retry có thể ghi đè cùng document; nếu ID mới được tạo mỗi lần, có thể xuất hiện bản ghi trùng. Cần xác minh adapter cụ thể thay vì giả định mọi trace storage có cùng semantics.

wait_for_result không loại bỏ duplicate. Nó chỉ điều khiển việc caller chờ kết quả xử lý queue. Để kiểm soát duplicate, cần xem retry semantics, document identity, offset commit nếu có Kafka và cách backend xử lý ghi lặp.

## 13. Thời điểm response và các ranh giới durability

Một pipeline có thể có nhiều mốc success:

| Mốc | Điều được xác nhận | Điều chưa chắc đã được xác nhận |
|---|---|---|
| SDK batch nhận span | SDK đã nhận span vào batch processor | OTLP export đã đến receiver |
| OTLP receiver success | Receiver/pipeline trả success theo downstream contract | Backend trace đã lưu bền vững |
| Exporter enqueue success | Queue đã nhận phần tử | Worker đã gửi backend |
| Export completion | Exporter nhận kết quả thành công từ backend | Document đã searchable ngay |
| Backend write acknowledgment | Backend xác nhận thao tác ghi theo contract | Search refresh đã hoàn tất |
| Search visibility | Trace có thể tìm thấy qua query | Backup/replication dài hạn đáp ứng mọi yêu cầu |

Không phải mọi deployment có đủ các mốc riêng biệt hoặc expose metric cho từng mốc. Bảng này là mô hình tư duy để xác định câu hỏi cần kiểm tra. Hãy ghi rõ response success nào được dùng làm acknowledgment cho upstream.

Đối với yêu cầu độ bền cao, cần xác định mức xác nhận tối thiểu mà upstream cần: enqueue, persistent queue write hay backend write completion. Cũng cần tính tác động latency và backpressure khi chọn wait_for_result.

## 14. Monitoring exporter queue

Một dashboard queue nên thể hiện cả trạng thái queue và kết quả gửi backend:

| Nhóm | Chỉ số cần theo dõi | Ý nghĩa |
|---|---|---|
| Queue occupancy | Queue size và capacity | Mức sử dụng buffer |
| Enqueue | Enqueued requests, enqueue failures | Khả năng tiếp nhận |
| Worker | Active consumers, processing throughput | Năng lực xử lý |
| Queue delay | Queue wait/processing duration nếu component expose | Thời gian dữ liệu chờ |
| Export | Export duration, backend errors | Sức khỏe storage write |
| Retry | Retry count, retry exhaustion | Backend/network đang lỗi tạm thời hay kéo dài |
| Drop | Failed/dropped items | Dữ liệu không được chuyển tiếp |
| Runtime | Memory, disk, restart count | Rủi ro queue làm cạn tài nguyên |

Tên metric cụ thể khác nhau theo phiên bản Collector, exporter và Jaeger distribution. Dùng metrics endpoint/log thực tế để xác định tên và đơn vị; không copy dashboard từ component khác mà chưa xác minh.

Cảnh báo hữu ích:

- Queue utilization cao kéo dài.
- Queue tăng liên tục trong khi worker throughput không tăng.
- Enqueue failure hoặc dropped spans khác 0.
- Retry exhaustion tăng.
- Export duration hoặc backend rejection vượt ngưỡng.
- Persistent queue disk gần đầy.
- Process restart khi queue còn backlog.

## 15. Kiểm thử wait_for_result trong staging

Có thể kiểm chứng semantics bằng trace fixture có trace ID đã biết:

1. Gửi một batch nhỏ khi backend khỏe, ghi thời gian export request và thời gian trace xuất hiện trong storage.
2. Bật wait_for_result=false, tạo độ trễ backend có kiểm soát và so sánh thời điểm caller nhận success với thời điểm backend ghi.
3. Lặp lại với wait_for_result=true và đo caller latency.
4. Làm queue đầy trong môi trường thử nghiệm để quan sát block hoặc enqueue error.
5. Tạo lỗi backend retryable và quan sát retry, queue occupancy cùng response.
6. Tạo lỗi permanent như mapping mismatch trong index thử nghiệm để xác minh retry exhaustion.
7. Restart process khi queue còn backlog; so sánh in-memory queue với persistent queue nếu component hỗ trợ.
8. Truy vấn trace theo ID và so sánh span count, attributes và duplicate.
9. Ghi nhận mốc response ở SDK/receiver/exporter/backend để xác định acknowledgment boundary.

Không gây lỗi hoặc làm đầy queue production để thử nghiệm. Dùng storage/index thử nghiệm, tải giới hạn và trace ID riêng. Kết quả cần được đối chiếu với đúng phiên bản Jaeger v2 và exporter đang chạy.

## 16. Lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Caller nhận success nhưng trace không có trong Jaeger | wait_for_result=false chỉ xác nhận enqueue; worker/backend lỗi sau đó | Kiểm tra queue, retry, worker logs và backend |
| wait_for_result=true làm OTLP response chậm | Queue backlog, backend latency hoặc retry kéo dài | Đo queue wait/export duration và xem lại timeout |
| Restart làm mất trace đang chờ | Queue chỉ nằm trong memory | Dùng persistent queue được hỗ trợ và kiểm thử recovery |
| Queue đầy dù backend đã phục hồi | Consumer throughput thấp hơn ingest | Tăng capacity worker/storage hoặc giảm ingest có kiểm soát |
| Exporter báo success nhưng một số span thiếu | Partial failure hoặc batch/item-level error bị bỏ qua | Kiểm tra contract và kết quả từng item của exporter |
| Retry tăng liên tục | Backend overload, network hoặc lỗi permanent | Phân loại lỗi, kiểm tra backend và retry policy |
| Trace xuất hiện trễ trong UI | Backend refresh hoặc query visibility delay | Phân biệt write acknowledgment với search visibility |
| Memory tăng nhanh | Queue sizer theo request nhưng batch lớn hoặc queue capacity quá cao | Đo bytes/batch, memory và điều chỉnh capacity |
| Dữ liệu trùng sau retry | Backend ghi thành công nhưng response bị mất; retry gửi lại | Kiểm tra document ID và idempotency của adapter |
| Queue không phục hồi sau restart | Persistent storage không mount hoặc queue state lỗi | Kiểm tra storage extension, volume và recovery logs |

## 17. Thực hành tốt

- Xác định rõ success response ở tầng enqueue hay export completion.
- Kiểm tra wait_for_result có được component/version hỗ trợ và giá trị mặc định là gì.
- Tách biệt wait_for_result với queue durability; chọn persistent storage nếu cần phục hồi backlog qua restart.
- Đo queue size theo đúng sizer: requests, items hay bytes.
- Chọn queue capacity dựa trên burst, memory/disk và thời gian outage dự kiến.
- Theo dõi queue occupancy, worker throughput, enqueue failures, retry exhaustion và dropped spans.
- Phân loại lỗi retryable và permanent; dùng backoff có giới hạn.
- Kiểm tra overflow behavior và cách backpressure truyền về receiver/SDK.
- Xác minh bulk/item-level errors nếu backend ghi theo batch.
- Phân biệt backend write acknowledgment với refresh/search visibility.
- Kiểm thử restart, backend outage, queue full và retry exhaustion trong staging.
- Giữ trace ID fixture để xác nhận dữ liệu thực sự được lưu và truy vấn được.
- Xác minh schema, component và semantics trong Jaeger v2 distribution đang triển khai.

## 18. Tóm tắt

Exporter queue tách việc tiếp nhận dữ liệu khỏi việc gửi đến backend. Khi wait_for_result=false, caller có thể nhận success ngay sau khi enqueue, trong khi worker vẫn đang ghi hoặc retry. Khi wait_for_result=true, caller chờ kết quả xử lý phần tử trong queue và có thể nhận lỗi export cuối cùng, nhưng latency và backpressure cũng tăng theo queue wait cùng thời gian backend.

wait_for_result không quyết định queue có bền vững hay không. In-memory queue có thể mất phần tử đang chờ khi process dừng; persistent queue có thể phục hồi nếu storage extension, volume và checkpoint hoạt động đúng. Trong Jaeger v2, hãy xác minh contract của exporter thực tế, đo queue/worker/retry, phân biệt enqueue acknowledgment với backend write và search visibility, rồi kiểm thử outage cùng restart trong staging. Chỉ khi hiểu rõ các ranh giới xác nhận mới có thể diễn giải đúng response success và đánh giá độ bền của trace pipeline.
