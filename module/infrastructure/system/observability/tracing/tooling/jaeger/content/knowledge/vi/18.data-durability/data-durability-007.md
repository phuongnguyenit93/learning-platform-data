# Áp lực ngược, giới hạn hàng đợi và lựa chọn chờ hoặc từ chối

Pipeline truy vết của Jaeger v2 có thể nhận span nhanh hơn tốc độ xử lý hoặc ghi storage. Nếu collector tiếp tục nhận dữ liệu mà downstream không theo kịp, hàng đợi sẽ tăng, bộ nhớ bị chiếm dụng, retry kéo dài và cuối cùng có thể làm process bị OOM hoặc dữ liệu bị từ chối. Vì vậy, một pipeline bền vững cần có áp lực ngược (backpressure), giới hạn hàng đợi rõ ràng và chính sách xử lý khi hết dung lượng.

Trong luồng OpenTelemetry/OTLP, ứng dụng gửi span đến receiver; processors có thể lọc, giới hạn bộ nhớ hoặc gom batch; exporter gửi dữ liệu đến storage hoặc thành phần trung gian. Mỗi chặng cần xác định ai giữ dữ liệu, khi nào request được xác nhận, khi nào retry và điều gì xảy ra nếu không còn chỗ chứa.

Khi hàng đợi đầy, hệ thống thường phải chọn giữa **chờ để tạo áp lực ngược** và **từ chối dữ liệu để bảo vệ tài nguyên**. Chờ có thể giữ dữ liệu nếu upstream giảm tốc và timeout đủ dài, nhưng làm tăng latency và giữ kết nối/tài nguyên. Từ chối giải phóng tài nguyên nhanh hơn, nhưng chỉ an toàn khi upstream nhận được lỗi rõ ràng và có retry/backoff phù hợp. Không lựa chọn nào tự bảo đảm không mất trace nếu các thành phần không phối hợp về delivery semantics.

## 1. Backpressure là gì?

Backpressure là cơ chế báo cho thành phần phía trước rằng thành phần phía sau đang quá tải, để tốc độ gửi giảm xuống hoặc dữ liệu bị từ chối có kiểm soát. Nó giúp tốc độ ingest không vượt quá khả năng xử lý bền vững của pipeline.

~~~text
Ứng dụng / OpenTelemetry SDK
          |
          | OTLP spans
          v
Collector receiver
          |
          v
Memory limiter -> Batch
          |
          v
Exporter sending queue -> Retry
          |
          v
Storage exporter
          |
          v
Jaeger trace storage
~~~

Nếu storage chậm, exporter queue giữ dữ liệu trong giới hạn. Khi queue gần đầy, collector có thể chậm nhận thêm dữ liệu hoặc từ chối batch tùy cơ chế receiver/exporter và cấu hình. Nếu queue đầy mà không có backpressure, dữ liệu có thể bị drop hoặc process tiêu thụ hết bộ nhớ.

Queue chỉ hấp thụ chênh lệch tốc độ trong một khoảng thời gian; nó không làm storage xử lý nhanh hơn. Nếu tốc độ đến luôn cao hơn tốc độ xử lý, mọi queue hữu hạn cuối cùng đều đầy.

## 2. Nhận diện các điểm có thể nghẽn

Một pipeline Jaeger v2 có thể tích lũy dữ liệu ở nhiều nơi:

| Vị trí | Dữ liệu được giữ | Nguyên nhân tăng backlog |
|---|---|---|
| SDK/exporter ứng dụng | Batch và retry trong process ứng dụng | Collector không nhận kịp hoặc kết nối lỗi |
| Collector receiver/processors | Request đang xử lý, batch và dữ liệu trong RAM | Ingest rate cao hoặc processor chậm |
| Exporter sending queue | Batch chờ gửi downstream | Storage chậm, lỗi mạng hoặc exporter retry |
| Persistent queue | Batch ghi vào disk để chờ gửi | Downstream ngừng lâu hoặc disk không đủ |
| Kafka/broker trung gian | Message chờ ingester đọc | Consumer lag tăng hoặc ingester dừng |
| Ingester pipeline | Batch sau khi consume | Storage exporter chậm |
| Storage backend | Write buffer, bulk request, indexing queue | CPU, disk, shard, network hoặc cluster capacity |

Không nên nhìn một queue đơn lẻ rồi kết luận đã tìm được bottleneck. Exporter queue thấp có thể do receiver đang từ chối sớm; queue thấp nhưng storage write latency cao có thể do exporter không bật queue. Cần quan sát tốc độ vào, tốc độ ra, số request bị từ chối và lỗi ở từng chặng.

### Phân biệt queue với batch

Batch processor gom nhiều span vào một đơn vị gửi để giảm overhead. Queue giữ các batch hoặc request đang chờ xử lý. Batch lớn có thể tăng hiệu suất nhưng làm payload lớn và tăng thời gian chờ; queue lớn kéo dài thời gian hấp thụ burst nhưng tăng bộ nhớ hoặc disk cần thiết.

Batch size và queue capacity là hai tham số khác nhau. Tăng batch size không đồng nghĩa tăng khả năng hấp thụ outage; tăng queue size cũng không làm giảm chi phí xử lý từng span.

## 3. Vì sao hàng đợi phải có giới hạn?

Hàng đợi không giới hạn chỉ trì hoãn sự cố. Nếu consumer xử lý chậm hơn producer đủ lâu, backlog tăng cho đến khi RAM hoặc disk cạn.

Một queue cần giới hạn để:

- Bảo vệ memory và disk của collector/ingester.
- Giữ thời gian phục hồi có thể dự đoán.
- Ngăn một downstream chậm làm sụp các pipeline khác.
- Tạo tín hiệu rõ ràng khi năng lực xử lý không đủ.
- Giới hạn lượng dữ liệu có thể bị mất trong một lần lỗi.
- Cho phép sizing và lập kế hoạch capacity.

Queue phải được thiết kế theo đơn vị component thực sự đếm. Một số queue đếm request, một số đếm batch, một số dùng sizer theo item hoặc byte. Không mặc định `queue_size: 10000` nghĩa là 10.000 span. Hãy kiểm tra tài liệu component và đo kích thước request thực tế.

Queue đầy khác với storage hết dung lượng. Queue đầy nghĩa là thành phần đệm không còn chỗ nhận thêm dữ liệu; storage hết dung lượng nghĩa là backend đích không thể tiếp tục ghi. Tăng queue khi storage đã hết disk chỉ dời lỗi sang thành phần khác và có thể làm collector hết RAM/disk theo sau.

## 4. Ước lượng queue capacity

Queue cần đủ lớn để hấp thụ burst hoặc outage ngắn đã xác định, đồng thời nằm trong giới hạn tài nguyên. Nếu tốc độ dữ liệu đến là \(\lambda\) đơn vị/giây và tốc độ xử lý là \(\mu\) đơn vị/giây:

\[
\text{backlog growth} = \max(0,\lambda-\mu)
\]

Khi \(\lambda > \mu\), thời gian gần đúng để queue đầy là:

\[
\text{time to full} =
\frac{\text{free queue capacity}}{\lambda-\mu}
\]

Khi downstream phục hồi và \(\mu > \lambda\), thời gian để xả backlog xấp xỉ:

\[
\text{drain time} =
\frac{\text{backlog}}{\mu-\lambda}
\]

Các công thức giả định tốc độ ổn định. Trong thực tế, payload size, batching, retry, partition skew và storage latency làm tốc độ biến động. Dùng chúng để ước lượng ban đầu rồi xác minh bằng benchmark và metric.

### Ví dụ tính thời gian đầy

Giả sử collector nhận 12.000 span/s, storage chỉ ghi được 8.000 span/s trong giai đoạn quá tải. Backlog tăng 4.000 span/s. Nếu queue còn sức chứa tương đương 2,4 triệu span:

~~~text
time_to_full = 2.400.000 / (12.000 - 8.000)
             = 600 giây
             = 10 phút
~~~

Con số này chỉ có ý nghĩa nếu queue thực sự đo bằng span. Nếu queue đếm batch hoặc request, cần chuyển đổi từ kích thước batch trung bình và phân bố thực tế. Cùng số request có thể tiêu thụ dung lượng rất khác nhau khi số span, events và attributes thay đổi.

### Ước lượng bộ nhớ

Nếu queue lưu request trong RAM, ước lượng sơ bộ:

\[
\text{queue memory} \approx
\text{queued items} \times \text{average in-memory item size}
\]

Phải cộng thêm memory của receiver, batch processor, retry, runtime, exporter và các pipeline khác. Kích thước payload đã serialize không đủ để suy ra kích thước object trong RAM; representation nội bộ có thể lớn hơn.

Để sizing đáng tin cậy, đo item size trung bình và phân vị cao, số item trong queue ở peak, RSS/heap khi queue tăng, rồi đặt giới hạn thấp hơn ngưỡng OOM của container và dành headroom cho runtime.

## 5. Chờ hay từ chối khi queue đầy?

Hai chiến lược có trade-off khác nhau. Cách xử lý cụ thể phụ thuộc receiver, exporter helper, protocol và cấu hình component.

| Chiến lược | Hành vi | Lợi ích | Rủi ro |
|---|---|---|---|
| Chờ (blocking/backpressure) | Giữ xử lý đến khi có chỗ hoặc upstream giảm tốc | Có thể giữ dữ liệu nếu upstream còn chờ và retry đúng | Tăng latency, giữ connection/goroutine và có thể tạo timeout dây chuyền |
| Từ chối (reject) | Trả lỗi khi không thể nhận thêm dữ liệu | Bảo vệ tài nguyên, lỗi xuất hiện sớm | Dữ liệu mất nếu upstream không retry hoặc retry hết hạn |
| Drop có chủ đích | Bỏ dữ liệu theo policy | Bảo vệ hệ thống khi quá tải nghiêm trọng | Trace không đầy đủ; cần metric và policy rõ |
| Spill to disk | Ghi queue xuống disk để chờ gửi | Hấp thụ outage dài hơn RAM queue | Cần disk capacity, I/O và quản lý file |

Không phải mọi component đều cho phép chọn trực tiếp giữa blocking và reject. Một số queue trả lỗi khi đầy; một số receiver propagate backpressure qua request; một số processor từ chối telemetry và dựa vào caller retry. Xác minh semantics của phiên bản đang dùng thay vì suy ra từ tên cấu hình.

### Khi nên chờ?

Chờ phù hợp khi downstream chỉ chậm trong thời gian ngắn, upstream có khả năng giữ request và xử lý lỗi retryable, timeout đủ dài, số kết nối/worker được giới hạn, và backlog có thể được xả nhanh hơn tốc độ dữ liệu mới đến sau khi downstream phục hồi.

Chờ không phù hợp nếu giữ request quá lâu làm thread pool, connection pool hoặc memory cạn. Request cũng có thể hết deadline ở SDK, gateway hoặc load balancer trước khi collector xử lý xong.

### Khi nên từ chối?

Từ chối phù hợp khi cần bảo vệ availability, upstream có retry với exponential backoff và jitter, caller có thể xử lý lỗi tạm thời hoặc có durable queue riêng, và hệ thống có metric/alert cho số span bị từ chối.

Từ chối mà không có retry hoặc cảnh báo chỉ biến quá tải thành mất dữ liệu âm thầm. Response status cụ thể phụ thuộc giao thức và implementation; hãy kiểm tra OTLP exporter/client và log thực tế.

## 6. Backpressure qua OTLP và OpenTelemetry SDK

Trong luồng OTLP, ứng dụng gửi batch đến collector. Khi collector không thể nhận dữ liệu, receiver có thể trả lỗi hoặc giữ request chưa hoàn tất tùy tình huống. SDK exporter có thể retry lỗi được phân loại là retryable trong giới hạn cấu hình.

Một số điểm phải thống nhất:

- Retry chỉ xảy ra khi SDK nhận được lỗi mà nó coi là tạm thời.
- Retry có giới hạn thời gian hoặc số lần; hết giới hạn có thể làm batch bị drop.
- Exponential backoff và jitter giúp nhiều ứng dụng không retry đồng loạt.
- Deadline của RPC và timeout của gateway có thể ngắn hơn retry window.
- Nếu collector trả thành công trước khi dữ liệu được ghi bền vững ở downstream, caller có thể không còn cơ hội retry khi lỗi xảy ra phía sau.

ACK từ OTLP receiver thường chỉ xác nhận receiver/pipeline đã chấp nhận request theo semantics của implementation. Không tự động hiểu ACK đó là trace đã được ghi bền vững vào backend. Nếu cần durability qua nhiều chặng, kiểm tra queue, exporter, persistent storage và thời điểm xác nhận của từng component.

### Retry phải có giới hạn

Retry vô hạn có thể giữ batch mãi trong memory, tăng queue và làm hệ thống không thoát quá tải. Retry nên có initial interval, exponential backoff, maximum interval, maximum elapsed time, jitter và metric cho số lần retry/thời gian retry/batch hết hạn. Giá trị cụ thể dựa trên SLA, timeout upstream và khả năng phục hồi storage.

## 7. Giới hạn bộ nhớ bằng memory limiter

OpenTelemetry Collector có processor memory limiter trong nhiều distribution. Processor này giúp bảo vệ process khi memory tiến gần giới hạn bằng cách từ chối dữ liệu tạm thời để receiver/upstream có cơ hội retry, đồng thời có thể kích hoạt garbage collection theo implementation.

Ví dụ cấu hình minh họa:

~~~yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1536
    spike_limit_mib: 256

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
~~~

Tên field và hành vi phải được xác minh theo phiên bản Collector/Jaeger v2 distribution. Memory limiter thường được đặt sớm để kiểm tra dữ liệu trước khi các processor khác tạo thêm allocation lớn.

Memory limiter không phải queue bền vững và không thay thế giới hạn container. Nó chỉ giúp giữ process trong ngân sách bộ nhớ và báo từ chối theo semantics của component. Nếu SDK không retry hoặc retry hết hạn, trace vẫn có thể mất.

Nếu Kubernetes container có memory limit 2 GiB, không đặt memory limiter bằng đúng 2 GiB vì runtime, Go heap, exporter, queue và allocation khác cũng cần bộ nhớ. Cần để headroom và theo dõi RSS, heap, GC pause cùng OOM events.

## 8. Cấu hình exporter queue và retry

Exporter helper của OpenTelemetry Collector có thể cung cấp sending queue và retry configuration. Ví dụ sau minh họa ý tưởng:

~~~yaml
exporters:
  otlp/backend:
    endpoint: jaeger-ingester.observability.svc:4317
    sending_queue:
      enabled: true
      num_consumers: 10
      queue_size: 5000
    retry_on_failure:
      enabled: true
      initial_interval: 1s
      max_interval: 30s
      max_elapsed_time: 5m
~~~

Đây là ví dụ khái niệm. Tên exporter, field, đơn vị `queue_size`, mặc định và cách kết hợp queue với persistent storage phụ thuộc component/version. Không sao chép nguyên trạng nếu Jaeger v2 image không chứa exporter hoặc schema đó.

### Queue size không phải luôn là số span

Nếu queue sizer đếm request, `queue_size: 5000` là 5.000 request/batch theo cách component định nghĩa. Nếu sizer đếm item hoặc byte, ý nghĩa khác. Hãy kiểm tra queue sizer, một item tương ứng request hay batch, kích thước batch và queue nằm trong RAM hay persistent storage.

Tăng `num_consumers` có thể tăng song song khi downstream có đủ capacity. Nhưng quá nhiều consumer tạo nhiều request đồng thời, làm storage quá tải hơn. Tăng dần và quan sát exporter throughput, storage write latency, queue depth và error rate.

Queue không tự bảo đảm thứ tự span. Với trace cần tail sampling hoặc xử lý theo trace, cần kiểm tra routing và semantics riêng.

## 9. Persistent queue: giữ dữ liệu qua restart

Queue trong RAM mất khi process bị restart hoặc node gặp sự cố. Một số Collector exporter hỗ trợ persistent queue thông qua storage extension, chẳng hạn extension lưu dữ liệu xuống file. Điều này có thể giữ batch chờ gửi qua một lần restart có kiểm soát.

Ví dụ khái niệm:

~~~yaml
extensions:
  file_storage/queue:
    directory: /var/lib/otelcol/queue

exporters:
  otlp/backend:
    endpoint: jaeger-ingester.observability.svc:4317
    sending_queue:
      enabled: true
      storage: file_storage/queue

service:
  extensions: [file_storage/queue]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
~~~

Ví dụ phụ thuộc exporter helper và file storage extension có trong distribution. Cần xác minh schema và khả năng tương thích với phiên bản đang chạy.

Persistent queue cần persistent volume có dung lượng dự phòng, filesystem có IOPS phù hợp, quyền ghi đúng, monitoring dung lượng/lỗi disk, chính sách dọn dữ liệu và kiểm thử phục hồi sau pod restart.

Persistent queue không đồng nghĩa exactly-once. Nếu process crash giữa lúc downstream đã ghi thành công và queue ghi nhận completion, batch có thể được gửi lại. Nếu disk/volume mất hoặc đầy, dữ liệu vẫn có thể mất.

## 10. Chọn queue memory, persistent disk hay broker

| Cơ chế | Chịu restart | Thời gian hấp thụ | Chi phí và giới hạn |
|---|---|---|---|
| Queue trong RAM | Thường không | Ngắn, phụ thuộc memory | Nhanh nhưng cạnh tranh RAM với pipeline |
| Persistent queue trên disk | Có thể qua process restart nếu volume còn | Dài hơn RAM theo disk capacity | I/O, volume, recovery và duplicate |
| Kafka/broker | Có, theo replication và retention | Có thể dài theo topic retention | Thêm cluster, partition, ACL và consumer lag |
| Storage backend trực tiếp | Dữ liệu đã ghi phụ thuộc durability backend | Không phải queue upstream | Không hấp thụ tốt mọi burst nếu write path nghẽn |

Chọn theo thời gian outage cần chịu đựng, mục tiêu RPO, throughput, ngân sách và năng lực vận hành. Queue bền vững vẫn cần giới hạn dung lượng; disk và Kafka topic cũng có thể đầy.

## 11. Tính thời gian phục hồi và xả backlog

Khi downstream phục hồi, tốc độ xử lý phải cao hơn tốc độ dữ liệu mới đến để backlog giảm. Giả sử collector tiếp tục nhận 8.000 span/s; storage sau phục hồi xử lý được 20.000 span/s; backlog còn 12 triệu span:

~~~text
net_drain_rate = 20.000 - 8.000
               = 12.000 span/s

drain_time = 12.000.000 / 12.000
           = 1.000 giây
           ≈ 16 phút 40 giây
~~~

Nếu storage chỉ xử lý bằng hoặc thấp hơn tốc độ ingest mới, backlog không giảm. Cần giảm ingest có kiểm soát, tăng capacity downstream hoặc từ chối một phần dữ liệu theo policy.

Không replay toàn bộ backlog với tốc độ tối đa nếu storage vừa phục hồi. Replay có thể tạo đợt tải thứ hai và làm backend quá tải trở lại. Có thể giới hạn consumer throughput hoặc tăng dần số worker theo metric.

## 12. Khi nên giảm tải bằng sampling?

Sampling là chính sách chọn trace nào được giữ, không phải thay thế backpressure. Head sampling giảm dữ liệu từ sớm; tail sampling có thể giữ trace dựa trên lỗi, latency hoặc thuộc tính sau khi collector nhận đủ span.

Khi hệ thống quá tải, thay đổi sampling có thể giảm ingest rate nhưng cần cân nhắc:

- Sampling quá thấp có thể loại mất trace của lỗi hiếm.
- Head sampling không biết kết quả cuối của request khi đưa ra quyết định ban đầu.
- Tail sampling cần buffer, memory và routing nhất quán theo trace.
- Thay sampling rate giữa sự cố có thể làm dữ liệu quan sát không đồng nhất.
- Sampling không giải quyết storage backend bị cấu hình sai hoặc mất kết nối.

Nếu cần giảm tải khẩn cấp, dùng policy được phê duyệt, ưu tiên giữ dữ liệu quan trọng khi có thể, ghi lại thời điểm thay đổi và theo dõi tác động. Không âm thầm drop trace mà không có metric hoặc cảnh báo.

## 13. Quan sát backpressure và queue saturation

Các metric quan trọng gồm:

| Nhóm | Số liệu cần theo dõi | Ý nghĩa |
|---|---|---|
| Receiver | Accepted/refused spans, request rate | Collector có nhận được dữ liệu không |
| Memory | RSS, heap, GC, limiter refusals, OOM | Process có gần giới hạn tài nguyên không |
| Queue | Queue size, capacity, enqueue failures | Còn bao nhiêu chỗ để hấp thụ dữ liệu |
| Exporter | Sent/failed requests, retries, send latency | Downstream có nhận được dữ liệu không |
| Storage | Write latency, rejected writes, disk/index pressure | Backend có xử lý kịp không |
| Broker (nếu có) | Consumer lag, bytes in/out, under-replicated partitions | Buffer trung gian có bị nghẽn không |
| End-to-end | Thời gian từ tạo span đến query được | Trace có xuất hiện đủ nhanh không |

Tên metric cụ thể thay đổi theo Collector version, exporter helper, Jaeger distribution và backend. Xác minh metric được expose trong môi trường thực tế trước khi tạo alert.

Các tín hiệu cảnh báo hữu ích:

- Queue depth tăng liên tục trong nhiều cửa sổ đo.
- Queue utilization vượt ngưỡng cảnh báo.
- Export failure hoặc retry tăng nhanh.
- Receiver refused spans tăng.
- Memory RSS tiến gần container limit.
- Storage write latency và rejected writes tăng.
- Persistent volume hoặc Kafka topic gần đầy.
- End-to-end trace availability delay vượt mục tiêu.

Alert queue depth cao trong một thời điểm ngắn có thể chỉ là burst bình thường. Alert nên kết hợp xu hướng tăng, thời gian duy trì và tốc độ drain để tránh cảnh báo giả.

## 14. Chẩn đoán queue đầy

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Queue tăng nhưng storage khỏe | Exporter concurrency thấp, batch hoặc retry không phù hợp | Đo send latency, consumer count và queue throughput |
| Queue tăng cùng storage write latency | Backend quá tải hoặc shard/volume nghẽn | Kiểm tra storage CPU, disk, rejected writes và indexing |
| Queue đầy sau broker outage | Retry kéo dài hơn queue capacity | Kiểm tra broker health, retry window và queue size |
| Memory tăng nhanh | Queue RAM lớn hoặc item size tăng | Đo item size, RSS và batch size |
| Receiver từ chối telemetry | Memory limiter hoặc downstream backpressure | Đối chiếu receiver response, limiter metric và SDK retry |
| Persistent queue đầy | Outage dài, disk nhỏ hoặc consumer không drain | Kiểm tra disk, queue age, exporter errors và storage |
| Tăng replica không giúp | Bottleneck ở partition, storage hoặc network | Kiểm tra consumer assignment và downstream throughput |
| Trace mất sau timeout | Retry hết hạn hoặc ACK xảy ra trước durable write | Kiểm tra protocol, ACK semantics và từng chặng |

### Runbook điều tra

1. Xác định thời điểm queue bắt đầu tăng và service/pipeline bị ảnh hưởng.
2. So sánh rate dữ liệu vào và rate exporter gửi thành công.
3. Kiểm tra downstream latency, error và health.
4. Kiểm tra queue capacity, item size và memory/disk headroom.
5. Xác minh retry còn hoạt động và thời gian retry còn lại.
6. Kiểm tra receiver refused spans và lỗi trả về SDK.
7. Nếu có broker, kiểm tra consumer lag và topic retention.
8. Ước lượng thời gian queue đầy và thời gian drain nếu giữ tải hiện tại.
9. Chọn hành động: giảm tải, tăng consumer/downstream capacity, chờ có kiểm soát hoặc reject theo policy.
10. Sau phục hồi, xác minh trace ID mẫu có thể truy vấn và kiểm tra số liệu dropped/refused.

Không chỉ xóa queue để làm metric trở về bình thường. Xóa queue có thể loại bỏ bằng chứng đang chờ gửi và khiến sự cố mất trace khó điều tra hơn.

## 15. Ví dụ cấu hình policy khi quá tải

Một pipeline production có thể dùng memory limiter, batch, exporter queue và retry có giới hạn. Đây là cấu trúc minh họa:

~~~yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1536
    spike_limit_mib: 256
  batch:
    timeout: 2s
    send_batch_size: 1024

exporters:
  otlp/backend:
    endpoint: jaeger-ingester.observability.svc:4317
    sending_queue:
      enabled: true
      num_consumers: 8
      queue_size: 4000
    retry_on_failure:
      enabled: true
      initial_interval: 1s
      max_interval: 20s
      max_elapsed_time: 3m

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
~~~

Các giá trị trên chỉ là điểm bắt đầu để thảo luận. Cần điều chỉnh theo container limit, kích thước batch, queue sizer, throughput storage, retry SLA và phiên bản component. Nếu queue đầy, hành vi thực tế phải được kiểm tra bằng test tải; không suy ra rằng cấu hình tự động block hay reject theo ý muốn.

Trong môi trường test, gửi trace với rate tăng dần, làm downstream chậm để tạo backlog, quan sát queue/memory/retry/refused spans, khôi phục storage và đo tốc độ drain. Nếu bật persistent queue, dừng collector khi queue có dữ liệu rồi xác minh khả năng phục hồi sau restart. So sánh trace ID đã gửi với trace ID truy vấn được.

Test phải dùng workload tổng hợp và môi trường tách biệt. Không tạo quá tải trên production chỉ để kiểm tra overflow behavior.

## 16. Kubernetes: giới hạn tài nguyên và graceful shutdown

Trong Kubernetes, queue RAM nằm trong memory limit của container; persistent queue nằm trên volume được mount vào Pod. Cần đồng bộ queue sizing với resource requests/limits.

Các điểm cần thiết:

- Đặt memory request/limit dựa trên peak RSS khi queue tăng.
- Đặt ephemeral-storage limit nếu dùng disk tạm; ưu tiên PVC cho persistent queue cần qua restart.
- Mount volume vào đúng path và cấp quyền ghi cho process.
- Cấu hình termination grace period đủ cho exporter flush/drain theo khả năng.
- Dùng preStop hoặc shutdown lifecycle phù hợp nếu component hỗ trợ.
- Tránh scale down hàng loạt collector/ingester khi queue đang lớn.
- Theo dõi Pod eviction, OOMKilled và volume pressure.
- Dùng PodDisruptionBudget để giới hạn gián đoạn đồng thời.

Graceful shutdown có thể giúp exporter flush queue trước khi process thoát, nhưng không bảo đảm flush hoàn tất nếu downstream vẫn lỗi hoặc termination deadline quá ngắn. Persistent queue hỗ trợ phục hồi sau restart nếu volume còn nguyên và dữ liệu đã được ghi bền vững xuống disk.

Autoscaling chỉ dựa trên CPU có thể phản ứng chậm khi bottleneck là network hoặc storage. Kết hợp queue depth, consumer lag và downstream throughput; đồng thời tránh scale collector quá nhanh làm tăng tải lên storage.

## 17. Chính sách chờ/từ chối theo mức độ ưu tiên

Không phải mọi trace đều có cùng giá trị nghiệp vụ, nhưng mọi policy drop/priority phải được thiết kế trước và có thể quan sát.

| Loại dữ liệu | Mục tiêu | Hướng xử lý có thể cân nhắc |
|---|---|---|
| Trace lỗi hoặc request quan trọng | Giữ bằng chứng điều tra | Sampling policy ưu tiên phù hợp và buffer có headroom |
| Trace bình thường | Quan sát xu hướng | Sampling rate theo mục tiêu và giới hạn tải |
| Telemetry thử nghiệm/dev | Không ảnh hưởng production | Topic, pipeline hoặc quota riêng |
| Dữ liệu vượt quota tenant | Bảo vệ fairness | Reject/quota theo tenant và cảnh báo owner |

Không giả định exporter queue tự biết trace nào quan trọng. Nếu cần ưu tiên, phải phân loại trước bằng routing/pipeline hoặc policy sampling có thiết kế. Tail sampling có thể giữ trace lỗi/chậm nhưng cần đủ dữ liệu, bộ nhớ và routing theo trace ID.

## 18. Phân biệt lỗi tạm thời và lỗi không thể retry

Retry chỉ hữu ích khi lỗi có khả năng tự phục hồi. Network timeout, broker tạm thời unavailable hoặc storage quá tải có thể là transient. Sai credential, topic không tồn tại, schema không tương thích hoặc cấu hình sai thường không tự hết nếu retry mãi.

Hãy phân loại:

- **Transient:** thử lại với backoff, giới hạn thời gian và theo dõi.
- **Permanent/configuration:** báo lỗi sớm, sửa cấu hình/credential/schema.
- **Overload:** giảm tốc, chờ có giới hạn hoặc reject theo policy.
- **Data invalid:** cách ly/ghi nhận lỗi theo khả năng component; không retry vô hạn một payload không thể xử lý.

Retry một lỗi cấu hình trong nhiều giờ chỉ làm đầy queue và trì hoãn phát hiện. Cần alert cho lỗi permanent và phân biệt chúng với lỗi transient trong log/metric.

## 19. Các sai lầm thường gặp

| Sai lầm | Hậu quả | Cách tránh |
|---|---|---|
| Dùng queue không giới hạn | OOM hoặc disk full | Đặt capacity hữu hạn và alert |
| Tăng queue mà không tăng downstream throughput | Chỉ kéo dài thời gian trước khi đầy | Đo arrival rate và service rate |
| Retry vô hạn | Batch giữ tài nguyên và queue không thoát nghẽn | Giới hạn retry window và phân loại lỗi |
| Coi ACK OTLP là durable storage write | Có thể mất dữ liệu ở chặng sau ACK | Xác minh ACK semantics và queue bền vững |
| Coi queue size là số span | Sizing sai do queue đếm batch/request | Kiểm tra sizer và đo item size |
| Chờ không giới hạn | Giữ connection/goroutine đến timeout hoặc cạn tài nguyên | Đặt deadline và giới hạn concurrency |
| Reject nhưng SDK không retry | Mất trace âm thầm | Kiểm tra client retry và alert refused spans |
| Dùng persistent queue trên disk tạm | Mất queue khi Pod bị thay thế | Dùng volume phù hợp và test restart |
| Tăng consumer vượt khả năng storage | Làm backend quá tải hơn | Scale theo throughput toàn đường |
| Xóa queue để hết cảnh báo | Mất dữ liệu đang chờ gửi | Điều tra và xử lý backlog có kiểm soát |

## 20. Checklist thiết kế backpressure

Trước khi đưa pipeline vào production, xác nhận:

- Đã đo arrival rate và processing rate ở peak.
- Mỗi queue có giới hạn và đơn vị rõ ràng.
- Queue capacity đáp ứng outage mục tiêu nhưng không vượt memory/disk budget.
- Có headroom cho batch, retry và runtime allocations.
- Chính sách queue full là wait, reject hay drop và đã được kiểm thử.
- SDK/client retry đúng lỗi transient với backoff và deadline phù hợp.
- Retry có maximum elapsed time hoặc giới hạn tương đương.
- Memory limiter được đặt và sizing theo container limit.
- Persistent queue dùng volume bền vững và có monitoring dung lượng.
- Kafka retention/consumer lag được tính nếu có broker trung gian.
- Storage throughput có khả năng xả backlog sau outage.
- Có metric cho queue depth, enqueue failure, retry, refused spans và storage latency.
- Có alert trước khi queue/disk/memory chạm giới hạn.
- Graceful shutdown và restart đã được thử trong môi trường test.
- Runbook chỉ rõ cách giảm tải, scale, replay và xác minh trace.

## 21. Nguyên tắc cần nhớ

- Backpressure giúp tốc độ ingest thích nghi với năng lực downstream; queue chỉ hấp thụ chênh lệch trong thời gian hữu hạn.
- Mọi queue phải có giới hạn, đơn vị đo và chính sách overflow rõ ràng.
- Chờ có thể giữ dữ liệu nếu upstream còn chờ và retry; chờ quá lâu có thể làm cạn connection, goroutine và memory.
- Từ chối bảo vệ tài nguyên nhưng cần response rõ, retry/backoff đúng và metric cảnh báo.
- Memory limiter, batch, exporter queue và persistent queue giải quyết các vấn đề khác nhau; không thay thế lẫn nhau.
- Queue size không mặc nhiên là số span; kiểm tra queue sizer và kích thước batch.
- Persistent queue giúp qua process restart khi volume còn nguyên, nhưng không bảo đảm exactly-once.
- Retry vô hạn có thể làm queue đầy; phân biệt transient, permanent và overload.
- Sampling có thể giảm tải nhưng là chính sách chọn dữ liệu, không phải cơ chế backpressure.
- Theo dõi tốc độ vào/ra, queue depth, refused spans, retry, memory/disk và storage latency.
- Sau khi downstream phục hồi, phải bảo đảm tốc độ drain cao hơn tốc độ ingest mới.
- Xác minh ACK, retry và durability semantics theo đúng Jaeger v2 distribution và component versions.

Một pipeline Jaeger v2 bền vững cần biết rõ dữ liệu đang được giữ ở đâu, queue còn bao nhiêu chỗ và điều gì xảy ra khi downstream không theo kịp. Hãy sizing queue theo tốc độ và thời gian outage mục tiêu, giới hạn memory/disk, cấu hình retry có điểm dừng, rồi kiểm thử cả hành vi chờ lẫn từ chối. Khi metric cho thấy backlog, retry và dữ liệu bị từ chối ở từng chặng, nhóm vận hành có thể bảo vệ collector và storage mà vẫn hiểu rõ trace nào đã được nhận, trace nào còn chờ và trace nào không được lưu.
