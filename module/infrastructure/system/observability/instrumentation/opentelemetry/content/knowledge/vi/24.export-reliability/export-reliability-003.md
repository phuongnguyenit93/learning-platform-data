# Sending queue của exporter tại Collector

OpenTelemetry Collector thường nhận telemetry nhanh hơn hoặc chậm hơn tùy thời điểm; backend đích cũng có thể chậm, giới hạn tốc độ hoặc tạm thời mất kết nối. Nếu exporter gửi đồng bộ mà không có hàng đợi phù hợp, một sự cố ngắn ở backend có thể làm pipeline bị nghẽn hoặc khiến dữ liệu bị từ chối. **Sending queue** của exporter tạo vùng đệm giữa pipeline xử lý và các lần gửi ra ngoài, giúp Collector hấp thụ burst và giữ các request đang chờ retry.

Queue không tự làm backend nhanh hơn và cũng không bảo đảm lưu trữ bền vững. Queue trong bộ nhớ có thể mất dữ liệu khi Collector restart hoặc bị OOMKilled. Nếu cần dữ liệu tồn tại qua restart, có thể cấu hình queue dùng storage extension như `file_storage`, đồng thời cấp persistent volume và theo dõi dung lượng đĩa. Độ tin cậy cuối cùng phụ thuộc queue capacity, retry policy, storage, shutdown và khả năng phục hồi của backend.

## Sending queue nằm ở đâu trong pipeline?

Trong Collector, exporter nhận dữ liệu sau các processor của pipeline và gửi tới backend. Với exporter hỗ trợ exporter-helper sending queue, dữ liệu được đưa vào queue trước khi worker thực hiện export:

```mermaid
flowchart LR
    A[OTLP Receiver] --> B[Processors]
    B --> C[Exporter sending queue]
    C --> D[Export consumers]
    D --> E[Backend]
    E -. transient failure .-> D
    D -. retry with backoff .-> E
```

Queue thuộc cấu hình của từng exporter. Nó nằm sau receiver và processor của pipeline, trước các lần gửi mạng tới backend. Nếu pipeline có nhiều exporter, mỗi exporter có thể có queue, retry và storage riêng. Ví dụ traces có thể được gửi tới tracing backend qua một exporter, còn metrics được gửi tới metrics backend qua exporter khác; hai queue này không tự chia sẻ capacity.

Sending queue có thể giúp:

- Hấp thụ burst ngắn khi tốc độ ingest tạm thời cao hơn tốc độ export.
- Giữ các request đang chờ worker gửi.
- Cho phép retry lỗi tạm thời mà không bắt pipeline tạo lại dữ liệu ngay lập tức.
- Tách tốc độ xử lý trong Collector khỏi tốc độ tiếp nhận của backend trong giới hạn queue.
- Dùng storage extension để duy trì queue qua một số lần restart nếu cấu hình và storage phù hợp.

Queue không thay thế `memory_limiter`, `batch` processor hoặc retry policy. Các thành phần này giải quyết những vấn đề khác nhau và cần được sizing cùng nhau.

## Cấu hình sending queue và retry

Ví dụ cấu hình một OTLP exporter với queue trong bộ nhớ và retry cho lỗi tạm thời:

```yaml
exporters:
  otlp/traces:
    endpoint: traces-backend:4317
    tls:
      insecure: true
    sending_queue:
      enabled: true
      num_consumers: 10
      queue_size: 1000
    retry_on_failure:
      enabled: true
      initial_interval: 5s
      max_interval: 30s
      max_elapsed_time: 300s

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/traces]
```

`queue_size` là số slot request mà exporter queue có thể giữ, không phải số span, metric data point hay log record. Một request có thể chứa một batch gồm nhiều telemetry item; vì vậy, kích thước bộ nhớ thực tế còn phụ thuộc batch size và payload. `num_consumers` điều khiển số worker đồng thời lấy request khỏi queue để export. Tăng số consumer có thể tăng throughput nhưng cũng tăng tải đồng thời lên backend và mức sử dụng tài nguyên.

Các giá trị trong ví dụ chỉ là điểm bắt đầu để thử nghiệm. `queue_size: 1000` không có nghĩa queue luôn chỉ dùng một lượng bộ nhớ cố định; 1.000 request nhỏ và 1.000 request lớn có thể có mức tiêu thụ rất khác nhau.

`retry_on_failure` điều khiển retry cho lỗi tạm thời. `initial_interval` là thời gian chờ ban đầu, `max_interval` giới hạn khoảng chờ giữa các lần retry và `max_elapsed_time` giới hạn tổng thời gian retry. Cần kiểm tra tài liệu của exporter và Collector version đang chạy vì không phải exporter nào cũng dùng cùng exporter-helper hoặc hỗ trợ mọi tùy chọn.

## Queue trong bộ nhớ và persistent queue

### Queue trong bộ nhớ

Nếu không cấu hình `sending_queue.storage`, queue thường nằm trong bộ nhớ của Collector process. Cách này đơn giản và có độ trễ thấp, nhưng dữ liệu đang chờ có thể mất khi tiến trình bị restart, crash hoặc OOMKilled.

Queue trong bộ nhớ phù hợp khi:

- Backend outage dự kiến ngắn và có thể chấp nhận mất một phần telemetry.
- Collector có thể được restart mà không cần giữ queue qua lần khởi động.
- Muốn cấu hình đơn giản, không cần quản lý volume và dung lượng đĩa.
- Có nguồn telemetry khác hoặc khả năng sampling/aggregation để kiểm soát tải.

### Persistent queue với file_storage

Để giữ queue qua restart, exporter có thể dùng storage extension như `file_storage`. Extension ghi dữ liệu queue xuống filesystem; thư mục lưu trữ cần tồn tại, có quyền ghi và nên được mount trên persistent volume nếu chạy trong container/Kubernetes.

```yaml
extensions:
  file_storage/queue:
    directory: /var/lib/otelcol/queue

exporters:
  otlp/traces:
    endpoint: traces-backend:4317
    sending_queue:
      enabled: true
      storage: file_storage/queue
      queue_size: 10000
      num_consumers: 10
    retry_on_failure:
      enabled: true
      initial_interval: 5s
      max_interval: 30s
      max_elapsed_time: 300s

service:
  extensions: [file_storage/queue]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/traces]
```

Exporter tham chiếu đúng extension ID ở `sending_queue.storage`; extension cũng phải được bật trong `service.extensions`. Nếu Collector chạy trong container, `/var/lib/otelcol/queue` cần được mount vào volume bền vững. Nếu thư mục chỉ nằm trên filesystem tạm của container, queue vẫn có thể mất khi pod bị thay thế.

Persistent queue giảm nguy cơ mất dữ liệu khi process restart, nhưng không phải bảo đảm tuyệt đối. Hỏng đĩa, hết dung lượng, quyền file sai, volume detach, lỗi filesystem hoặc dữ liệu queue không tương thích sau nâng cấp vẫn có thể làm mất khả năng phục hồi. Cần backup/retention phù hợp, theo dõi disk usage và kiểm tra quy trình phục hồi trong staging.

## Phân biệt queue, retry và batch

Ba cơ chế thường đi cùng nhau nhưng có mục tiêu khác nhau:

| Cơ chế | Vai trò | Điều không giải quyết |
| --- | --- | --- |
| Batch processor | Gom telemetry thành request lớn hơn trước khi export. | Không giữ dữ liệu bền vững qua restart và không tự retry backend failure. |
| Sending queue | Giữ các request chờ exporter consumer xử lý. | Không tự sửa lỗi backend và không bảo đảm dữ liệu tồn tại nếu queue chỉ ở RAM. |
| Retry on failure | Thử lại request khi gặp lỗi tạm thời. | Không giúp vô hạn nếu queue đầy hoặc hết thời gian retry. |
| Persistent storage | Lưu queue xuống đĩa để có thể phục hồi sau restart. | Không bảo đảm exactly-once hoặc chống được mọi lỗi storage. |

Một pipeline điển hình dùng `memory_limiter` sớm để kiểm soát bộ nhớ, `batch` để gom dữ liệu và exporter sending queue để tách worker export khỏi luồng pipeline. Retry xử lý lỗi tạm thời ở chặng exporter-to-backend. Các cơ chế này cần được cấu hình đồng bộ để không biến queue thành nơi tích lũy dữ liệu vô hạn.

## Queue đầy và hành vi khi overflow

Khi tốc độ đưa request vào queue cao hơn tốc độ consumer export trong thời gian đủ dài, queue sẽ tăng cho tới capacity. Nếu queue đầy, Collector không thể tiếp tục giữ mọi request trong queue. Tùy cấu hình và phiên bản, exporter-helper có thể từ chối/dừng enqueue hoặc áp dụng hành vi block khi overflow nếu component hỗ trợ tùy chọn đó.

Không nên giả định queue đầy sẽ luôn tạo backpressure xuyên suốt tới ứng dụng Java. Hành vi thực tế phụ thuộc exporter, receiver, pipeline và cấu hình `block_on_overflow` nếu có. Khi cần dùng tùy chọn này, kiểm tra tài liệu component và thử nghiệm tác động tới request handling; việc block có thể truyền áp lực ngược nhưng cũng có thể làm tăng độ trễ hoặc giữ tài nguyên ở các tầng trước.

Khi queue đầy hoặc enqueue thất bại, telemetry có thể bị drop. Persistent queue cũng có capacity; lưu xuống đĩa không có nghĩa dung lượng là vô hạn. Hãy đặt cảnh báo trước khi queue đạt 100% và xác định hành động vận hành khi queue tăng liên tục.

## Sizing queue theo tốc độ và thời gian outage

Queue nên được sizing dựa trên tốc độ request export, thời gian backend có thể gián đoạn và khả năng xử lý sau khi backend phục hồi. Vì `queue_size` đo request slot, cần ước lượng số request export mỗi giây chứ không chỉ đếm số span.

Một ước lượng đơn giản:

\[
\text{queue slots} \approx \text{export requests/second} \times \text{outage seconds} \times \text{safety factor}
\]

Ví dụ, Collector tạo trung bình 20 export request/giây và cần chịu được outage 60 giây. Nếu dùng safety factor 1,5:

\[
20 \times 60 \times 1.5 = 1800\text{ queue slots}
\]

Đây là ước lượng ban đầu. Cần đo batch size, payload bytes/request, throughput consumer và dung lượng RAM/disk. Nếu mỗi request mang nhiều spans hoặc log records, queue 1.800 slot có thể chiếm nhiều bộ nhớ hoặc đĩa hơn dự kiến.

Khi backend phục hồi, throughput export phải cao hơn tốc độ request mới tiếp tục được tạo thì queue mới giảm. Nếu tốc độ mới bằng hoặc lớn hơn throughput backend, queue sẽ không bao giờ drain hoàn toàn dù backend đã hoạt động lại.

## Điều chỉnh num_consumers và batch size

`num_consumers` điều khiển số worker gửi request đồng thời. Tăng số consumer có thể tăng tốc độ drain queue, nhưng cũng làm backend nhận nhiều request song song hơn. Nếu backend đã quá tải, tăng consumer có thể làm tình trạng nặng hơn.

Batch processor quyết định số telemetry item gom vào một export request. Batch lớn hơn thường giảm số request nhưng tăng payload size và bộ nhớ cho mỗi queue slot. Batch nhỏ hơn tạo nhiều request hơn, làm tăng overhead và số slot tiêu thụ với cùng lượng telemetry.

Khi tinh chỉnh:

- Theo dõi request rate và payload bytes/request.
- Tăng consumer từng bước và quan sát backend latency/error.
- Điều chỉnh batch size theo khả năng nhận của backend.
- Tính memory/disk budget cho queue ở capacity tối đa.
- Tránh cấu hình queue lớn hơn nhiều so với thời gian outage thực sự cần chịu đựng.
- Kiểm tra thời gian drain sau khi backend phục hồi.

## Retry policy và thời gian giữ request

Retry giúp xử lý lỗi tạm thời như network reset, HTTP 429/503 hoặc gRPC `UNAVAILABLE` theo quy tắc exporter/protocol. Exponential backoff tăng dần thời gian chờ giữa các lần thử để tránh retry storm. `max_elapsed_time` giới hạn khoảng thời gian một request tiếp tục được retry; sau khi hết giới hạn, request có thể bị loại khỏi pipeline.

Không phải lỗi nào cũng retry được. Lỗi xác thực 401/403, endpoint sai, payload không hợp lệ hoặc partial success cần được điều tra theo phản hồi. Gửi lại vô hạn cùng payload không sửa được cấu hình hoặc dữ liệu sai.

Queue và retry kết hợp như sau:

1. Request được đưa vào queue.
2. Consumer lấy request và gọi exporter.
3. Nếu thành công, request được loại khỏi queue.
4. Nếu lỗi transient, retry policy chờ backoff rồi thử lại trong giới hạn.
5. Nếu retry hết thời gian hoặc queue đầy, dữ liệu có thể bị drop và cần được quan sát qua internal telemetry/logs.

Retry không bảo đảm exactly-once. Nếu backend đã nhận request nhưng phản hồi bị mất, client có thể thử lại và backend có thể nhìn thấy dữ liệu trùng. Không xây dựng giả định nghiệp vụ dựa trên OTLP exporter như một giao thức giao nhận exactly-once.

## Theo dõi sending queue bằng internal telemetry

Collector phát internal metrics để theo dõi trạng thái exporter queue và kết quả export. Tùy phiên bản/distribution, các metric thường gặp có thể gồm:

- `otelcol_exporter_queue_size`: số request đang chờ trong queue.
- `otelcol_exporter_queue_capacity`: capacity được cấu hình cho queue.
- `otelcol_exporter_enqueue_failed_spans`, `otelcol_exporter_enqueue_failed_metric_points`, `otelcol_exporter_enqueue_failed_log_records`: số telemetry bị từ chối khi enqueue theo signal.
- `otelcol_exporter_send_failed_spans` và các metric send-failed tương ứng: số lần gửi thất bại.
- Các metric sent/accepted theo signal để so sánh throughput vào và ra.

Tên metric và suffix có thể thay đổi theo phiên bản Collector hoặc cấu hình internal telemetry. Hãy xác minh metric thực tế của binary đang chạy trước khi viết dashboard/alert.

Các tín hiệu nên cảnh báo:

- Queue size tăng liên tục hoặc duy trì gần capacity.
- Enqueue failure/dropped telemetry lớn hơn 0 hoặc tăng đột biến.
- Export failure và retry tăng cùng backend latency.
- Persistent queue disk usage gần giới hạn volume.
- Queue không giảm sau khi backend phục hồi.
- Collector memory, CPU hoặc restart tăng khi queue lớn.

Không chỉ cảnh báo khi queue đạt 100%. Nên cảnh báo theo tỷ lệ capacity và tốc độ tăng để có thời gian xử lý trước khi enqueue bắt đầu thất bại.

## Persistent queue trong Kubernetes

Nếu dùng `file_storage` trong Kubernetes, mount PersistentVolume vào thư mục storage của Collector. Mỗi replica cần có vùng storage riêng, trừ khi component/storage backend được thiết kế rõ ràng để chia sẻ an toàn. Không mount cùng một thư mục queue vào nhiều Collector replica nếu chưa có bảo đảm về concurrency và file locking.

Ví dụ fragment Pod volume:

```yaml
volumeMounts:
  - name: collector-queue
    mountPath: /var/lib/otelcol/queue

volumes:
  - name: collector-queue
    persistentVolumeClaim:
      claimName: otel-collector-queue
```

Trong triển khai thật, PVC và pod lifecycle phải được thiết kế để queue được gắn lại đúng Collector replica khi restart/reschedule. StatefulSet thường dễ quản lý identity và volume riêng cho mỗi replica hơn Deployment khi cần persistent local queue; lựa chọn cuối cùng phụ thuộc storage class, topology và cách vận hành.

Theo dõi disk usage, inode, IOPS, latency và tình trạng volume. Nếu volume đầy, Collector có thể không ghi được queue mới dù RAM còn trống. Cần đặt quota/alert và có runbook xử lý disk pressure.

## Shutdown, restart và nâng cấp Collector

Khi Collector dừng, queue trong RAM mất các request chưa export. Persistent queue có thể được phục hồi sau restart nếu volume và storage metadata còn nguyên, component được cấu hình đúng và phiên bản mới tương thích với dữ liệu đã ghi.

Trước khi nâng cấp:

1. Kiểm tra queue size và tình trạng drain; tránh nâng cấp khi queue đang gần đầy nếu có thể.
2. Đọc release notes về thay đổi exporter-helper và storage extension.
3. Xác minh phiên bản mới có thể đọc dữ liệu persistent queue đã tạo bởi phiên bản cũ.
4. Sao lưu hoặc giữ lại volume theo chính sách phù hợp.
5. Thử restart/upgrade trong staging với queue có dữ liệu.
6. Xác nhận queue được phục hồi và request tiếp tục export.

Không giả định persistent queue có thể chuyển đổi tự động giữa mọi phiên bản. Cũng không xóa thư mục storage để “làm sạch” queue khi chưa đánh giá dữ liệu đang chờ; hành động đó có thể xóa telemetry chưa được gửi.

## Phân biệt queue của agent và gateway

Trong kiến trúc agent-to-gateway, mỗi tầng có queue riêng:

```text
Spring Boot app
   |
   v
Collector agent queue
   |
   | OTLP
   v
Collector gateway queue
   |
   | OTLP
   v
Backend
```

Queue ở agent bảo vệ chặng agent-to-gateway; queue ở gateway bảo vệ chặng gateway-to-backend. Nếu gateway mất kết nối backend, queue của gateway có thể tăng dù agent vẫn gửi thành công. Nếu agent không kết nối được gateway, queue agent có thể tăng trong khi queue gateway không đổi.

Đặt dashboard và alert riêng cho từng tầng để xác định nơi tích tụ dữ liệu. Không cộng hai queue như thể chúng là cùng một vùng lưu trữ; mỗi tầng có capacity, payload, retry và storage khác nhau.

## Kiểm thử queue và khả năng phục hồi

Trong staging, kiểm tra các tình huống sau:

1. Backend hoạt động bình thường: đo queue baseline, export throughput và payload size.
2. Làm backend tạm thời không sẵn sàng: xác nhận queue tăng và retry bắt đầu.
3. Khôi phục backend: xác nhận queue giảm và throughput đủ lớn để drain.
4. Tạo burst lớn hơn capacity: xác nhận hành vi overflow và enqueue failure được quan sát.
5. Restart Collector khi dùng queue trong bộ nhớ: xác nhận dữ liệu chờ bị mất theo thiết kế.
6. Restart Collector khi dùng `file_storage`: xác nhận queue được phục hồi từ volume.
7. Làm volume đầy hoặc không ghi được trong môi trường kiểm thử: xác nhận alert và hành vi lỗi.
8. Nâng cấp Collector trong staging khi queue còn dữ liệu: xác nhận storage compatibility.

Ghi lại queue size, capacity, enqueue failures, send failures, retry duration, disk usage, memory usage và thời gian drain. Không mô phỏng outage hoặc làm đầy storage trên production để kiểm tra.

## Chẩn đoán lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Queue tăng nhưng backend vẫn healthy | Consumer quá ít, batch/payload lớn hoặc exporter throughput thấp. | Đo request latency, tăng consumer có kiểm soát và xem lại batch. |
| Queue chạm capacity | Backend outage, rate limit hoặc throughput thấp hơn ingest. | Kiểm tra backend, retry, scale exporter/gateway và điều chỉnh capacity. |
| Enqueue failure tăng | Queue đầy, storage lỗi hoặc overflow policy từ chối dữ liệu. | Kiểm tra queue metrics, disk và cấu hình block/overflow. |
| Queue mất sau restart | Queue chỉ ở RAM hoặc volume không persistent/không mount đúng. | Cấu hình `file_storage`, PVC và `service.extensions`. |
| Persistent queue không ghi được | Disk đầy, quyền thư mục sai hoặc volume lỗi. | Kiểm tra filesystem, permissions, capacity và mount. |
| Queue không drain sau khi backend phục hồi | Backend throughput không vượt ingest hoặc retry còn chờ. | Giảm ingest, tăng capacity xử lý backend và theo dõi retry. |
| Backend nhận dữ liệu trùng | Response bị mất sau khi server đã nhận, client retry lại. | Không giả định exactly-once; dùng khả năng deduplicate phù hợp nếu cần. |

## Checklist cấu hình production

- Xác minh exporter đang dùng hỗ trợ `sending_queue` và retry options.
- Bật queue cho từng exporter cần chịu được burst/outage.
- Chọn `queue_size` theo export request rate, outage duration và payload size.
- Chọn `num_consumers` theo throughput và khả năng chịu tải backend.
- Cấu hình retry với backoff và giới hạn thời gian phù hợp.
- Dùng `file_storage` cùng persistent volume khi cần giữ queue qua restart.
- Theo dõi queue size/capacity, enqueue failure, send failure và disk usage.
- Sizing `memory_limiter`, batch và exporter queue như một ngân sách tổng thể.
- Kiểm thử queue overflow, backend outage, recovery, restart và upgrade.
- Không coi queue/retry là bảo đảm exactly-once hoặc lưu trữ vô hạn.

Sending queue giúp Collector tách luồng xử lý telemetry khỏi tốc độ phản hồi của backend và hấp thụ gián đoạn ngắn. Với Java/Spring Boot gửi OTLP qua Collector, hãy cấu hình queue theo từng exporter, kết hợp retry có giới hạn và chọn in-memory hay persistent storage theo yêu cầu phục hồi. Sizing queue theo request rate, outage duration và payload; theo dõi capacity, enqueue failures, send failures và disk usage. Khi agent/gateway có nhiều tầng, giám sát queue riêng từng chặng để biết dữ liệu đang tích tụ ở đâu và phục hồi đúng thành phần.
