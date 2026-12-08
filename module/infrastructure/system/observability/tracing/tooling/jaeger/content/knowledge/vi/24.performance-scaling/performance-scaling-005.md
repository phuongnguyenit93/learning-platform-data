# Điều chỉnh kích thước lô, mức độ ghi đồng thời và hàng đợi

Jaeger v2 nhận trace qua OpenTelemetry/OTLP, xử lý span trong Collector pipeline rồi chuyển dữ liệu tới storage. Hiệu năng của đường ghi phụ thuộc nhiều vào cách gom span thành lô (batch), số request được gửi đồng thời và lượng dữ liệu được giữ trong hàng đợi khi storage chậm. Batch quá nhỏ tạo nhiều request và overhead; batch quá lớn làm tăng bộ nhớ, thời gian chờ và kích thước bulk; concurrency quá thấp không tận dụng được backend, còn quá cao có thể gây indexing rejection, timeout và tranh chấp tài nguyên. Queue giúp hấp thụ chênh lệch tải trong thời gian hữu hạn, nhưng không thể sửa một hệ thống có tốc độ ghi trung bình thấp hơn tốc độ nhận trung bình.

Bài viết trình bày cách điều chỉnh ba yếu tố này theo quan hệ với nhau. Trọng tâm là phân biệt batch processor với exporter sending queue, ước lượng dung lượng queue, chọn số consumer ghi đồng thời, kiểm soát retry/backpressure và xây dựng quy trình tuning có số liệu. Các ví dụ cấu hình dùng OpenTelemetry Collector conventions; cần đối chiếu component và phiên bản thực tế trong Jaeger v2 distribution trước khi áp dụng.

## 1. Đường ghi trace và vị trí của batch, concurrency, queue

Luồng đơn giản gồm receiver OTLP, processor, exporter và storage backend. Receiver nhận spans từ ứng dụng. Batch processor gom span thành request có kích thước phù hợp. Exporter gửi request tới storage hoặc một gateway tiếp theo. Queue có thể nằm bên trong exporter để giữ các request đang chờ consumer gửi đi.

```mermaid
flowchart LR
    A["Ứng dụng / OTLP"] --> B["OTLP receiver"]
    B --> C["Memory limiter"]
    C --> D["Batch processor"]
    D --> E["Exporter sending queue"]
    E --> F["Exporter consumers"]
    F --> G["Storage / gateway"]
    G --> H["Jaeger Query"]
```

Ba khái niệm thường bị nhầm:
- **Batch processor:** gom nhiều span thành một batch trước khi chuyển cho exporter. Nó điều khiển kích thước và thời gian gom dữ liệu.
- **Sending queue:** giữ các request/batch đang chờ exporter consumer xử lý. Nó hấp thụ burst và tách tốc độ pipeline khỏi tốc độ gửi.
- **Concurrency:** số consumer hoặc request ghi có thể hoạt động đồng thời. Nó quyết định mức song song ở exporter và áp lực gửi tới backend.

Batch processor không phải queue bền vững. Sending queue trong RAM cũng không phải kho lưu trữ lâu dài. Muốn chịu được restart, cần persistent queue hoặc message broker được component hỗ trợ và cấu hình riêng.

## 2. Kích thước batch ảnh hưởng đến request và latency

Batch lớn thường giảm số request trên cùng một lượng span. Backend có thể xử lý bulk hiệu quả hơn vì amortize chi phí HTTP, serialization, routing và lập kế hoạch index. Tuy nhiên, batch cần thời gian để gom đủ dữ liệu; khi lưu lượng thấp, timeout flush trở thành phần lớn latency. Batch lớn cũng cần bộ nhớ cho payload, có thể vượt giới hạn request của proxy hoặc backend.

Batch nhỏ có thể phù hợp khi:
- Yêu cầu trace xuất hiện nhanh trong Query.
- Lưu lượng thấp hoặc không đều.
- Span có payload lớn và dễ vượt giới hạn byte.
- Backend xử lý request nhỏ hiệu quả hơn request bulk rất lớn.

Batch lớn có thể phù hợp khi:
- Ingestion ổn định và cao.
- Chi phí mỗi request hoặc network round-trip đáng kể.
- Backend có bulk API và đủ CPU, heap, disk I/O để xử lý.
- Queue và memory budget đủ cho nhiều batch đang chờ.

Không chọn batch chỉ bằng số span. Một span ít attributes có thể nhỏ hơn nhiều so với span chứa stack trace, event và nhiều tags. Nên đo cả số span mỗi batch và kích thước byte thực tế, đặc biệt ở p95/p99.

## 3. Phân biệt send_batch_size và send_batch_max_size

Trong batch processor của OpenTelemetry Collector, `send_batch_size` thường là ngưỡng kích hoạt việc gửi batch khi đạt số lượng mục tiêu; nó không nhất thiết là giới hạn cứng. `send_batch_max_size` là giới hạn trên để cắt batch nếu cấu hình và phiên bản hỗ trợ trường này. `timeout` quyết định thời gian tối đa chờ trước khi flush batch chưa đủ kích thước.

Ví dụ minh họa:

```yaml
processors:
  batch:
    timeout: 1s
    send_batch_size: 1024
    send_batch_max_size: 2048
```

Với cấu hình này, processor có thể gửi batch khi đạt ngưỡng 1024 spans, flush theo timeout nếu chưa đủ, và giới hạn batch tối đa ở 2048 spans. Đây là cách hiểu khái quát; semantics chi tiết, đơn vị item và hỗ trợ field phải được xác nhận theo Collector version.

Giới hạn theo số span chưa đủ để bảo vệ request khỏi payload quá lớn. Nếu component hỗ trợ batch theo metadata hoặc giới hạn byte ở exporter, cần xem xét thêm. Nếu không, theo dõi kích thước bulk thực tế và lỗi 413/request too large từ backend hoặc proxy.

## 4. Batch theo số lượng và batch theo byte

Khi span có kích thước khác nhau, hai batch cùng 1000 spans có thể tạo request 2 MB hoặc 20 MB. Vì vậy, batch sizing nên xem xét cả:
- Số span trong mỗi batch.
- Số byte sau serialization hoặc kích thước request trên wire.
- Số event và attribute trung bình trên span.
- Tỷ lệ span lớn bất thường.
- Giới hạn payload ở proxy, load balancer và storage.

Nếu exporter hoặc receiver có giới hạn byte, đặt mục tiêu batch thấp hơn giới hạn đó để dành chỗ cho metadata và biến động payload. Không đặt batch sát giới hạn tối đa vì compression, encoding và envelope có thể khiến request thực tế lớn hơn dự kiến.

Khi không có metric kích thước batch, có thể đo trong staging bằng telemetry exporter, proxy access log hoặc thống kê request body ở gateway an toàn. Tránh log toàn bộ payload trace trong production vì có thể làm lộ dữ liệu nhạy cảm và tạo thêm tải.

## 5. Timeout flush và độ trễ đầu-cuối

Batch timeout là một phần của latency. Khi traffic cao, batch thường đầy trước timeout. Khi traffic thấp, span có thể chờ gần hết timeout mới được gửi. Đặt timeout quá dài làm trace mới xuất hiện chậm; đặt quá ngắn khiến batch nhỏ và tăng số request.

Độ trễ tới Jaeger Query còn gồm:

```text
Latency end-to-end ≈ batch wait + queue wait + export time + storage indexing/refresh + query visibility
```

Đây là mô hình phân tích, không phải phép cộng chính xác cho mọi request. Các giai đoạn có thể chồng lấp và queue wait phụ thuộc tải. Đo riêng p50/p95/p99 từ thời điểm span được tạo tới khi Query tìm thấy trace, thay vì chỉ đo thời gian OTLP request được ACK.

Nếu yêu cầu trace xuất hiện trong vài giây, hãy đặt timeout và queue policy tương ứng rồi kiểm tra storage refresh/indexing delay. Giảm batch timeout không giải quyết được backend refresh chậm hoặc consumer lag cao.

## 6. Concurrency của exporter và áp lực storage

Concurrency là số batch/request exporter có thể xử lý song song. Tăng concurrency giúp tận dụng CPU, network và backend khi một request không sử dụng hết tài nguyên. Nhưng mỗi request đồng thời tiêu thụ bộ nhớ, connection, worker thread và năng lực indexing. Nếu vượt điểm bão hòa, latency tăng, backend trả 429/5xx hoặc timeout và retry làm tải nặng hơn.

Các dấu hiệu concurrency quá thấp:
- Queue tăng trong khi backend còn dư CPU, disk và indexing capacity.
- Exporter có ít request hoạt động và throughput thấp.
- Một request hoàn tất nhanh nhưng tổng lưu lượng không đạt mục tiêu.

Các dấu hiệu concurrency quá cao:
- Backend bulk rejection hoặc thread pool queue tăng.
- P95/p99 write latency tăng mạnh khi thêm consumer.
- Heap pressure, GC, disk I/O hoặc network saturation tăng.
- Timeout và retry tăng cùng lúc với queue backlog.
- Live query chậm do indexing tranh chấp tài nguyên.

Concurrency nên được tăng từng bước. Điểm tốt nhất thường nằm trước khi throughput bắt đầu đi ngang trong khi latency và rejection tăng nhanh.

## 7. Số consumer và cách ước lượng ban đầu

Với exporter dùng sending queue, trường `num_consumers` thường xác định số consumer worker xử lý request trong queue. Cách đặt tên và khả năng cấu hình phụ thuộc exporter helper/version. Không phải mọi exporter trong mọi Jaeger v2 build đều expose cùng một tập trường.

Ước lượng ban đầu có thể dựa trên tốc độ xử lý của một consumer:

```text
Consumers cần thiết ≈ throughput mục tiêu / throughput đo được của một consumer
```

Ví dụ, nếu một consumer ổn định ghi được 250 batch/giây trong thử nghiệm đại diện và mục tiêu là 1000 batch/giây, phép chia cho ra 4 consumer làm điểm bắt đầu thử nghiệm. Kết quả thực tế có thể thấp hơn do contention, kích thước batch, backend và network. Không nhân tuyến tính số consumer nếu chưa đo.

Thử 1, 2, 4, 6 hoặc 8 consumer tùy quy mô; mỗi bước ghi lại throughput, queue utilization, p95 write latency, rejection và CPU/heap của backend. Dừng tăng khi throughput không còn cải thiện hoặc lỗi/latency vượt ngưỡng.

## 8. Sending queue hấp thụ burst như thế nào?

Queue giữ batch khi exporter consumer chưa gửi xong hoặc backend tạm thời chậm. Khi tốc độ nhận batch cao hơn tốc độ xử lý, số phần tử chờ tăng. Khi backend nhanh trở lại, consumer drain queue. Queue hữu ích cho burst ngắn hoặc gián đoạn tạm thời, miễn là còn đủ dung lượng và thời gian retry.

Ví dụ cấu hình khái niệm cho exporter có hỗ trợ exporter helper:

```yaml
exporters:
  otlp/next-hop:
    endpoint: otel-gateway.observability.svc:4317
    sending_queue:
      enabled: true
      num_consumers: 8
      queue_size: 2000
    retry_on_failure:
      enabled: true
      initial_interval: 1s
      max_interval: 30s
      max_elapsed_time: 5m
```

Đây là ví dụ cho một OTLP exporter chuyển tiếp tới gateway, không phải cấu hình mặc định của mọi storage exporter trong Jaeger v2. Chỉ dùng các trường mà exporter và Collector distribution thực tế hỗ trợ. Một số phiên bản cho phép cấu hình queue storage, sizer hoặc overflow behavior; kiểm tra schema theo release trước khi triển khai.

Trong cấu hình exporter helper truyền thống, queue size thường đếm số request/batch đang chờ, không phải số span. Một số phiên bản/component hỗ trợ cách đo theo items hoặc bytes. Không suy ra queue 2000 có nghĩa chứa đúng 2000 spans; batch size và payload có thể khác nhau đáng kể.

## 9. Ước lượng queue capacity theo burst và thời gian phục hồi

Đặt queue size theo câu hỏi: hệ thống cần hấp thụ burst lớn hơn tốc độ ghi trong bao lâu? Nếu tốc độ đến là A batch/giây và tốc độ xử lý là S batch/giây, với A lớn hơn S, backlog tăng gần A trừ S batch mỗi giây.

```text
Backlog tăng mỗi giây ≈ max(0, arrival_rate - service_rate)
Thời gian tới khi đầy ≈ queue_capacity / backlog_growth_rate
```

Ví dụ: 500 batch/giây đến, storage chỉ xử lý 350 batch/giây, queue tăng khoảng 150 batch/giây. Queue trống 3000 slot có thể đầy sau khoảng 20 giây nếu các tốc độ giữ nguyên. Đây là ước lượng lý tưởng; retry, batch size thay đổi và nhiều exporter consumer sẽ làm diễn biến thực tế khác.

Khi storage ngừng hoàn toàn, service rate gần bằng 0. Queue 3000 slot với arrival 500 batch/giây chỉ giữ được khoảng 6 giây. Muốn chịu gián đoạn vài phút cần queue lớn hơn nhiều hoặc persistent buffering như Kafka, đồng thời phải có dung lượng và chính sách retention tương ứng.

Không tăng queue vô hạn. Queue lớn làm tăng bộ nhớ/disk, kéo dài tuổi dữ liệu và thời gian drain sau phục hồi. Nếu tốc độ ghi sau sự cố chỉ bằng tốc độ nhận hiện tại, backlog không giảm. Cần capacity dư để drain queue trong thời hạn vận hành chấp nhận được.

## 10. Tính bộ nhớ cho batch và queue

Batch processor, exporter queue và các request đang được gửi đều dùng bộ nhớ. Ước lượng sơ bộ:

```text
Memory for queued data ≈ queued batches × average serialized batch size × overhead factor
Memory for active writes ≈ concurrent requests × average in-flight request memory
```

Overhead factor phụ thuộc representation trong RAM, encoding, compression và cách component copy dữ liệu. Kích thước serialized không bằng chính xác kích thước object trong bộ nhớ. Dùng phép tính để đặt giới hạn ban đầu, sau đó đo RSS/heap trong load test.

Đừng cấp queue dựa trên tổng RAM pod mà quên memory limiter, batch processor, runtime và các request đang hoạt động. Nếu queue chiếm gần hết memory limit, pod có thể OOM trước khi exporter có cơ hội drain. Đặt memory limiter theo tổng budget và giữ headroom cho spike, GC và metadata.

Với persistent queue, dung lượng chính chuyển sang disk nhưng vẫn có RAM cho metadata, buffer và batch đang xử lý. Cần giám sát cả volume usage, IOPS, write latency, inode và tình trạng queue sau restart.

## 11. Retry phối hợp với queue

Retry hữu ích với lỗi tạm thời như timeout, connection reset, 429 hoặc 5xx. Exponential backoff và jitter giúp tránh nhiều consumer retry đồng thời. Tuy nhiên, retry không sửa lỗi mapping, schema, authentication hoặc permission. Retry vô hạn có thể giữ batch cũ trong queue, chặn chỗ cho dữ liệu mới và che giấu lỗi vĩnh viễn.

Chính sách retry cần xác định:
- Nhóm lỗi được retry và lỗi phải fail ngay.
- Initial interval, max interval và jitter.
- Tổng thời gian retry hoặc số lần thử.
- Hành vi khi hết retry: trả lỗi, chuyển DLQ nếu được hỗ trợ hoặc drop theo policy.
- Cách theo dõi batch cũ nhất và queue age.

Khi bulk API trả partial success, cần hiểu exporter xử lý item lỗi như thế nào. Nếu retry cả batch, item đã ghi thành công có thể được gửi lại. Sink cần có semantics ghi an toàn khi lặp hoặc exporter phải xử lý item-level result phù hợp. Không coi HTTP 2xx là bằng chứng tất cả span trong bulk đã được lưu.

## 12. Backpressure và queue overflow

Khi queue đầy, exporter không còn khả năng nhận thêm batch. Hành vi phụ thuộc component: có thể block caller, trả lỗi, từ chối dữ liệu hoặc dùng policy overflow cụ thể. Phải xác định hành vi thực tế thay vì giả định queue luôn tự mở rộng.

Backpressure có thể truyền ngược về receiver và upstream. Điều này tốt hơn việc ACK dữ liệu rồi âm thầm loại bỏ, nhưng có thể làm ứng dụng hoặc SDK nhận lỗi export. Cần đảm bảo upstream có timeout, retry hoặc queue phù hợp; nếu tất cả tầng cùng retry vô hạn, hệ thống có thể tạo retry storm.

Khi queue đạt ngưỡng:
1. Kiểm tra backend health, indexing rejection, disk và write latency.
2. Kiểm tra queue age, arrival rate và drain rate.
3. Giảm concurrency nếu backend quá tải; tăng chỉ khi backend còn headroom.
4. Giảm batch hoặc ingestion rate nếu payload quá lớn hoặc backend bị áp lực.
5. Tạm dừng replay/bulk backfill nếu đang cạnh tranh với live traces.
6. Mở rộng storage hoặc thêm buffer bền vững nếu đây là giới hạn năng lực dài hạn.
7. Cảnh báo khi queue gần đầy và khi có refused/dropped spans.

Không tăng queue size chỉ để xóa alert. Nếu arrival rate lớn hơn service rate kéo dài, queue cuối cùng vẫn đầy; thay đổi chỉ kéo dài thời gian trước khi sự cố xuất hiện.

## 13. Persistent queue và Kafka khi cần buffer lâu hơn

Queue trong RAM phù hợp với burst ngắn nhưng không chịu được restart hoặc node failure. Persistent queue có thể giữ dữ liệu trên volume qua restart nếu component hỗ trợ và dữ liệu được flush theo semantics tương ứng. Kafka phù hợp khi cần tách producer/consumer, retention dài hơn và replay theo partition.

Các lựa chọn có đánh đổi:

| Cơ chế | Lợi ích | Giới hạn |
|---|---|---|
| RAM queue | Nhanh, ít vận hành | Mất dữ liệu khi process/node dừng; giới hạn bởi memory |
| Persistent exporter queue | Phục hồi queue sau restart theo khả năng component | Disk I/O, volume, corruption/recovery và giới hạn dung lượng |
| Kafka | Tách tải, replication, retention và replay | Broker, partition, ACL, consumer lag và duplicate khi xử lý lại |

Không thêm Kafka chỉ để tăng số queue. Nếu storage có throughput đủ và chỉ cần hấp thụ burst ngắn, exporter queue có thể đơn giản hơn. Nếu cần buffer qua gián đoạn dài, replay độc lập hoặc nhiều consumer, Kafka có thể phù hợp hơn nhưng phải vận hành như một hệ thống lưu trữ dữ liệu trung gian.

## 14. Quan hệ giữa batch size và concurrency

Batch size và concurrency cần được tuning cùng nhau. Batch lớn hơn làm giảm số request cần thiết nhưng mỗi request chiếm nhiều bộ nhớ và có thể kéo dài thời gian xử lý. Concurrency cao hơn làm nhiều batch cùng hoạt động, nhân số request in-flight và bộ nhớ sử dụng.

Ví dụ, tăng batch từ 500 lên 2000 spans có thể giảm khoảng bốn lần số request nếu tổng lượng span và overhead không đổi. Nhưng nếu đồng thời tăng consumer từ 4 lên 16, lượng payload in-flight có thể tăng rất lớn. Backend có thể không xử lý nhanh hơn nếu bị giới hạn bởi disk hoặc indexing thread pool.

Nên thay đổi theo ma trận có kiểm soát:

| Thử nghiệm | Batch | Consumers | Mục tiêu quan sát |
|---|---:|---:|---|
| Baseline | Nhỏ/vừa | Thấp | Đo latency và throughput gốc |
| A | Tăng một bước | Giữ nguyên | Xem request rate và batch latency |
| B | Giữ batch tốt nhất | Tăng một bước | Xem throughput và backend saturation |
| C | Giảm batch | Giữ concurrency | Xem p95 latency và memory |
| D | Giữ cấu hình tốt nhất | Tăng tiếp có kiểm soát | Xác định điểm bão hòa |

Không thay đồng thời batch, concurrency, queue và retry vì sẽ khó xác định yếu tố gây cải thiện hoặc suy giảm.

## 15. Metrics cần theo dõi

Các metric cụ thể phụ thuộc phiên bản Collector, exporter và storage backend. Nên theo dõi ít nhất các nhóm sau:

| Nhóm | Chỉ số | Câu hỏi cần trả lời |
|---|---|---|
| Batch | Số span/batch, batch bytes, flush timeout | Batch đầy hay flush vì timeout? |
| Queue | Queue size, capacity, utilization, oldest age | Có backlog và còn bao lâu trước khi đầy? |
| Export | Requests, duration, failures, retries, timeouts | Exporter có ghi ổn định không? |
| Concurrency | Active consumers, in-flight requests | Có đủ song song hay đang quá tải? |
| Collector | Accepted/refused/dropped spans, memory, CPU | Collector có nhận và giữ được dữ liệu không? |
| Storage | Bulk rejection, indexing latency, heap, disk, IOPS | Backend có còn headroom không? |
| Query | Search latency, trace visibility delay | Việc ghi có ảnh hưởng tới truy vấn không? |

Đặt alert theo xu hướng, không chỉ một snapshot. Queue utilization tăng liên tục, oldest item age cao và drain rate thấp là dấu hiệu nghiêm trọng hơn queue tăng ngắn trong một burst rồi giảm. Theo dõi cả refused/dropped spans để phát hiện mất dữ liệu.

## 16. Quy trình tuning thực tế

1. **Lập baseline:** đo spans/giây, kích thước span, batch bytes, export latency, queue utilization và storage resource usage.
2. **Xác định bottleneck:** receiver, processor CPU, serialization, network, exporter consumer hay backend indexing.
3. **Chọn batch ban đầu:** dùng batch vừa phải, timeout ngắn phù hợp yêu cầu visibility; giới hạn kích thước nếu component hỗ trợ.
4. **Tăng batch từng bước:** quan sát request rate, throughput, memory và latency.
5. **Tăng concurrency:** chỉ tăng khi backend còn CPU, disk và indexing headroom.
6. **Đặt queue capacity:** dựa trên burst dự kiến, chênh lệch arrival/service rate và thời gian phục hồi cần chịu.
7. **Đặt retry/backoff:** retry lỗi tạm thời, giới hạn thời gian và xác định hành vi overflow.
8. **Thử backend chậm hoặc mất kết nối:** đo queue growth, refused spans và khả năng drain sau phục hồi.
9. **Thử restart:** xác minh queue RAM/persistent có giữ dữ liệu theo thiết kế.
10. **Chốt cấu hình:** lưu giá trị, workload, phiên bản component và kết quả đo để có thể tái lập.

Thử nghiệm phải dùng dữ liệu đại diện: số span mỗi trace, attributes/events, burst, phân bố service và truy vấn đồng thời. Một bài benchmark chỉ gửi span nhỏ, đồng đều có thể cho kết quả tốt nhưng không phản ánh production.

## 17. Ví dụ chẩn đoán theo triệu chứng

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Queue tăng nhưng backend còn nhàn | Concurrency thấp, batch flush chậm hoặc network bottleneck | Đo active consumers, tăng concurrency từng bước, kiểm tra batch timeout |
| Request rate cao, throughput thấp | Batch quá nhỏ | Tăng batch size và đo lại payload/latency |
| 413 hoặc request quá lớn | Batch byte quá lớn | Giảm batch, giới hạn payload hoặc kiểm tra proxy limit |
| 429 và bulk rejection tăng | Backend quá tải hoặc concurrency quá cao | Giảm concurrency, backoff, xem indexing pressure |
| Timeout và retry tăng cùng queue | Backend/network chậm; retry storm | Backoff/jitter, giới hạn retry, điều tra sink |
| Pod OOM khi queue tăng | Queue/batch/in-flight vượt memory budget | Giảm queue hoặc concurrency, thêm memory headroom, dùng persistent queue nếu phù hợp |
| Trace xuất hiện chậm nhưng không mất | Batch timeout, queue wait hoặc storage refresh | Đo từng giai đoạn latency, không chỉ giảm batch ngay |
| Queue đầy sau storage outage | Capacity không đủ cho thời gian gián đoạn | Tính lại backlog, phục hồi sink, dùng buffer bền vững nếu cần |
| Queue không drain sau phục hồi | Service rate không vượt arrival rate | Tăng năng lực sink hoặc giảm live/replay load |
| Duplicate sau retry/restart | At-least-once và ghi sink không idempotent | Kiểm tra exporter/storage semantics và định danh span |

Khi backend trả 429, tăng consumer thường làm tình hình xấu hơn. Khi queue tăng mà backend còn nhàn, tăng consumer có thể giúp. Hai tình huống nhìn giống nhau ở biểu đồ queue nhưng cần hành động ngược nhau; phải đọc backend metrics trước khi thay concurrency.

## 18. Checklist trước production

- Đã đo kích thước span trung bình và p95/p99 theo byte.
- Batch timeout đáp ứng mục tiêu trace visibility.
- send_batch_size được hiểu là ngưỡng gửi, không nhầm với hard maximum.
- Có giới hạn batch tối đa hoặc biện pháp bảo vệ payload theo khả năng component.
- Concurrency được chọn qua load test, không chỉ theo số CPU.
- Queue size được hiểu đúng đơn vị của exporter/version.
- Có memory budget cho batch, queue và request in-flight.
- Queue có capacity đủ cho burst dự kiến nhưng không chiếm hết RAM/disk.
- Retry có backoff, jitter và giới hạn thời gian.
- Queue-full behavior và backpressure đã được kiểm chứng.
- Persistent queue/Kafka được dùng khi yêu cầu durability vượt quá RAM queue.
- Có metric queue age, utilization, export failures, retries và refused spans.
- Backend còn headroom ở throughput mục tiêu và trong lúc drain backlog.
- Đã thử storage outage, restart, replay và recovery.
- Đã lưu baseline cùng cấu hình và phiên bản component.

Điều chỉnh batch size, mức độ ghi đồng thời và hàng đợi là một bài toán cân bằng giữa overhead, latency, throughput, bộ nhớ và khả năng chịu gián đoạn. Batch processor quyết định cách gom span; exporter queue giữ các batch đang chờ; concurrency quyết định mức song song; storage backend đặt giới hạn cuối cùng cho tốc độ ghi. Hãy đo kích thước payload, queue growth, write latency và tài nguyên backend, sau đó thay đổi từng yếu tố có kiểm soát. Queue chỉ hấp thụ burst hữu hạn, còn throughput bền vững phải được giải quyết bằng năng lực xử lý thực tế và backpressure rõ ràng.
