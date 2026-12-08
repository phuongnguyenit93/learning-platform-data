# Memory limiter và cơ chế tạo áp lực ngược khi thiếu bộ nhớ

Jaeger v2 tiếp nhận trace qua pipeline dựa trên OpenTelemetry Collector. Khi lưu lượng tăng đột biến, trace có nhiều span hoặc storage phản hồi chậm, Collector phải giữ dữ liệu trong bộ nhớ lâu hơn. Nếu lượng dữ liệu tiếp tục tăng, tiến trình có thể vượt giới hạn bộ nhớ của container, bị hệ điều hành kết thúc hoặc phải loại bỏ span. Processor memory_limiter giúp bảo vệ Collector bằng cách theo dõi mức sử dụng bộ nhớ và từ chối tạm thời dữ liệu khi tiến trình tiến gần ngưỡng cấu hình.

Cơ chế này tạo áp lực ngược (backpressure): thay vì tiếp tục nhận dữ liệu vượt khả năng xử lý, Collector báo lỗi có thể retry cho thành phần gửi ở phía trước. Nếu sender hỗ trợ retry và có hàng đợi phù hợp, dữ liệu có thể được gửi lại khi bộ nhớ giảm. Nếu đường truyền không hỗ trợ retry hoặc hàng đợi cũng đầy, span vẫn có thể bị mất. Vì vậy, memory_limiter là một phần của chiến lược bảo vệ và điều tiết tải, không phải một kho đệm bền vững.

## 1. Vì sao Collector cần giới hạn bộ nhớ?

Một trace có thể gồm nhiều span từ nhiều service. Collector nhận các batch OTLP, chuyển qua processor rồi xuất đến Jaeger storage. Trong điều kiện bình thường, dữ liệu đi qua nhanh và bộ nhớ được giải phóng liên tục. Khi một mắt xích chậm hơn tốc độ đầu vào, dữ liệu bắt đầu tích tụ.

Các tình huống thường làm tăng bộ nhớ:

- Lưu lượng trace tăng đột ngột do traffic spike hoặc một đợt retry lớn.
- Storage chậm, mất kết nối hoặc từ chối ghi khiến exporter giữ dữ liệu để retry.
- Tail sampling phải giữ nhiều trace trong bộ nhớ để chờ đủ span và ra quyết định.
- Batch quá lớn hoặc timeout dài làm dữ liệu ở lại trong pipeline lâu hơn.
- Span chứa nhiều attributes, events hoặc stack trace làm kích thước mỗi bản ghi tăng.
- Collector nhận nhiều kết nối đồng thời hoặc có quá nhiều pipeline/component hoạt động.

Nếu Collector không có giới hạn phù hợp, mức sử dụng bộ nhớ có thể tăng cho đến khi container bị OOMKilled. Khi tiến trình bị dừng đột ngột, dữ liệu chỉ nằm trong bộ nhớ có thể mất; Collector cũng cần khởi động lại và tái lập kết nối với upstream/downstream.

## 2. Memory limiter hoạt động như thế nào?

Memory limiter là processor của OpenTelemetry Collector. Nó định kỳ kiểm tra mức sử dụng bộ nhớ của tiến trình và so sánh với các ngưỡng đã cấu hình. Khi bộ nhớ vượt ngưỡng mềm, processor có thể từ chối dữ liệu mới bằng lỗi không vĩnh viễn để tạo backpressure. Khi áp lực vượt ngưỡng cứng, processor có thể yêu cầu garbage collection và tiếp tục từ chối dữ liệu nếu bộ nhớ vẫn cao.

Hai tham số thường gặp:

- limit_mib: ngưỡng bộ nhớ tối đa mà processor dùng làm giới hạn cứng.
- spike_limit_mib: phần dự phòng để phân biệt ngưỡng mềm với ngưỡng cứng.

Ngưỡng mềm được tính khái quát:

```text
soft_limit = limit_mib - spike_limit_mib
hard_limit = limit_mib
```

Ví dụ, nếu limit_mib là 1536 MiB và spike_limit_mib là 256 MiB, ngưỡng mềm là 1280 MiB. Khi bộ nhớ vượt ngưỡng mềm, processor bắt đầu tạo áp lực ngược; phần dự phòng giúp Collector có khoảng thời gian phản ứng trước khi chạm ngưỡng cứng.

Các tham số quan trọng khác:

| Tham số | Ý nghĩa | Cách cân nhắc |
|---|---|---|
| check_interval | Chu kỳ kiểm tra bộ nhớ | Chu kỳ ngắn phản ứng nhanh hơn nhưng kiểm tra thường xuyên hơn |
| limit_mib | Giới hạn bộ nhớ tuyệt đối | Đặt thấp hơn giới hạn container để chừa chỗ cho runtime và native memory |
| spike_limit_mib | Khoảng dự phòng giữa ngưỡng mềm và cứng | Chọn theo mức biến động bộ nhớ và tốc độ tăng tải |
| limit_percentage | Giới hạn theo phần trăm tổng bộ nhớ khả dụng | Hữu ích khi môi trường có giới hạn bộ nhớ được nhận diện đúng |
| spike_limit_percentage | Khoảng dự phòng theo phần trăm | Dùng cùng chế độ percentage theo schema của phiên bản |

Không nên cấu hình đồng thời các biến thể tuyệt đối và phần trăm nếu component phiên bản đang dùng quy định chúng loại trừ nhau. Kiểm tra schema của memory_limiter trong đúng distribution Collector/Jaeger v2 trước khi triển khai.

## 3. Đặt memory_limiter ở đầu pipeline

Memory limiter thường được đặt làm processor đầu tiên để bảo vệ các bước phía sau. Khi processor này từ chối dữ liệu, Collector tránh tiếp tục cấp thêm bộ nhớ cho batch, transform, tail sampling hoặc exporter.

Ví dụ cấu hình:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1536
    spike_limit_mib: 256

  batch:
    timeout: 1s
    send_batch_size: 512

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [jaeger_storage_exporter]
```

Đây là ví dụ về thứ tự và tham số, không phải cấu hình Jaeger v2 hoàn chỉnh. Exporter và storage extension cần được khai báo theo backend thực tế; bản dựng phải chứa receiver, processor và exporter tương ứng.

Không nên đặt batch hoặc processor tiêu tốn bộ nhớ trước memory_limiter nếu mục tiêu là bảo vệ toàn bộ pipeline. Thứ tự trong danh sách processors quyết định thứ tự thực thi; việc khai báo memory_limiter ở đầu khối YAML nhưng tham chiếu nó sau batch trong pipeline sẽ không tạo ra thứ tự mong muốn.

## 4. Backpressure truyền ngược về phía gửi ra sao?

Memory limiter không tự điều khiển tốc độ request ở ứng dụng. Nó từ chối dữ liệu tại Collector bằng lỗi có thể retry; các lớp phía trước quyết định có retry, giữ queue hay loại bỏ dữ liệu.

Luồng khái quát:

```mermaid
flowchart LR
    A[Ứng dụng và SDK] --> B[OTLP receiver]
    B --> C[Memory limiter]
    C -->|Bộ nhớ còn đủ| D[Processor tiếp theo]
    C -->|Vượt ngưỡng mềm| E[Từ chối tạm thời]
    E --> F[Sender nhận lỗi]
    F --> G{Có retry và queue?}
    G -->|Có| H[Chờ backoff rồi gửi lại]
    H --> B
    G -->|Không hoặc queue đầy| I[Nguy cơ mất span]
    D --> J[Storage exporter]
```

Với OTLP/gRPC hoặc OTLP/HTTP, receiver có thể trả trạng thái lỗi để client biết request chưa được xử lý như mong muốn. SDK exporter có thể retry các lỗi được xem là retryable theo chính sách và giới hạn của nó. Khi Collector nhận trace từ một Collector khác, exporter/queue phía trước cũng có thể retry nếu cấu hình và component hỗ trợ.

Cần phân biệt ba tình huống:

1. **Retry thành công:** sender giữ batch, chờ backoff rồi gửi lại khi Collector nhận được dữ liệu.
2. **Retry kéo dài:** sender giữ dữ liệu trong queue; queue có thể tăng đến giới hạn và tạo thêm áp lực bộ nhớ ở phía sender.
3. **Không thể retry:** giao thức hoặc client không có cơ chế lưu lại dữ liệu; request bị từ chối có thể dẫn đến span bị mất.

UDP không có cơ chế xác nhận và retry ở tầng transport, nên không thể dựa vào memory_limiter để tạo backpressure tin cậy cho nguồn gửi UDP. Với các luồng cần độ bền cao, ưu tiên OTLP/HTTP hoặc OTLP/gRPC qua Collector và cấu hình retry/queue phù hợp.

## 5. Chọn ngưỡng theo giới hạn bộ nhớ của container

Trong Kubernetes, giới hạn bộ nhớ của container là ranh giới cuối cùng. Nếu memory_limiter đặt bằng hoặc cao hơn giới hạn container, tiến trình có thể bị OOMKilled trước khi processor kịp từ chối dữ liệu. Cần chừa phần bộ nhớ cho heap/runtime, goroutine, network buffers, thư viện native và các component khác.

Ví dụ container có memory limit 2 GiB không có nghĩa nên đặt limit_mib bằng 2048. Có thể bắt đầu với một ngưỡng thấp hơn, sau đó đo bộ nhớ thực tế khi tải bình thường và tải đỉnh để điều chỉnh. Mức cụ thể phụ thuộc cấu hình Go runtime, kích thước batch, số trace tail sampling giữ lại và exporter queue.

Một quy trình chọn ngưỡng:

1. Xác định memory request/limit của Pod hoặc container.
2. Đo mức dùng bộ nhớ khi tải bình thường và khi tăng tải.
3. Ước lượng phần dành cho runtime, native allocations, network và các component ngoài pipeline.
4. Đặt limit_mib dưới giới hạn container với khoảng dự phòng đủ lớn.
5. Chọn spike_limit_mib để tạo ngưỡng mềm đủ sớm trước khi chạm ngưỡng cứng.
6. Theo dõi refused spans, memory usage, GC, queue và OOM events trong thử nghiệm tải.
7. Điều chỉnh theo số liệu thực tế, không chỉ theo một giá trị mặc định.

Nếu Collector chạy trong môi trường không có giới hạn bộ nhớ rõ ràng, cấu hình theo MiB tuyệt đối có thể dễ dự đoán hơn. Nếu dùng percentage, xác minh runtime và container memory limit được nhận diện đúng.

## 6. Kết hợp memory_limiter với batch và tail sampling

Các processor khác nhau có đặc tính sử dụng bộ nhớ khác nhau:

- Batch giữ dữ liệu cho đến khi đạt ngưỡng kích thước hoặc timeout.
- Tail sampling giữ span của nhiều trace trong thời gian chờ quyết định.
- Transform và attributes có thể tạo bản sao hoặc thay đổi kích thước dữ liệu tùy thao tác.
- Exporter queue có thể giữ dữ liệu khi storage chậm hoặc không sẵn sàng.

Vì vậy, memory_limiter thường đứng đầu, trước những processor có thể làm tăng bộ nhớ. Ví dụ pipeline có tail sampling:

```yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 2048
    spike_limit_mib: 256

  tail_sampling:
    decision_wait: 10s
    num_traces: 30000
    expected_new_traces_per_sec: 500
    policies:
      - name: retain-errors
        type: status_code
        status_code:
          status_codes: [ERROR]

  batch:
    timeout: 1s
    send_batch_size: 512

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, tail_sampling, batch]
      exporters: [jaeger_storage_exporter]
```

Các giá trị chỉ minh họa. Tail sampling cần đủ bộ nhớ để giữ trace trong decision_wait; nếu giới hạn quá thấp, memory_limiter có thể từ chối dữ liệu trước khi sampler thu thập đủ span. Nếu tăng num_traces hoặc decision_wait, cần tính lại memory budget. Khi triển khai nhiều replica, định tuyến span cùng trace đến cùng sampler vẫn là yêu cầu quan trọng.

Memory limiter bảo vệ tiến trình nhưng không thay thế việc thiết kế capacity cho tail sampling. Nếu hệ thống thường xuyên chạm ngưỡng, cần giảm số trace giữ đồng thời, rút ngắn thời gian chờ nếu phù hợp, phân phối tải hoặc tăng tài nguyên.

## 7. Memory limiter không phải hàng đợi bền vững

Memory limiter chỉ kiểm soát việc nhận và xử lý dữ liệu theo áp lực bộ nhớ. Nó không lưu span xuống đĩa và không bảo đảm dữ liệu bị từ chối sẽ tự quay lại. Độ bền phụ thuộc vào thành phần gửi và queue ở trước Collector.

Một số biện pháp bổ sung:

- Cấu hình retry/backoff ở SDK hoặc exporter nếu component hỗ trợ.
- Dùng sending queue có giới hạn để hấp thụ gián đoạn ngắn ở phía exporter.
- Cân nhắc persistent queue dùng file storage khi cần giữ dữ liệu qua lần restart, nếu exporter và distribution hỗ trợ.
- Dùng Kafka làm lớp đệm khi cần tách producer và consumer, đồng thời đặt retention/replication phù hợp.
- Theo dõi queue utilization và thời gian retry để tránh queue đầy kéo dài.
- Kiểm thử hành vi khi Collector bị dừng, storage mất kết nối và queue đạt giới hạn.

Không phải mọi exporter của Jaeger v2 đều có cùng khả năng queue hoặc persistent storage. Xác minh component cụ thể trước khi dựa vào một tùy chọn. Queue trên đĩa cũng cần dung lượng, quyền ghi, chính sách dọn dẹp và giám sát filesystem.

## 8. Phản ứng khi thiếu bộ nhớ trong Kubernetes

Khi Collector chạy trong Kubernetes, memory_limiter và giới hạn container cần được cấu hình cùng nhau. Ví dụ deployment có thể đặt resource requests/limits:

```yaml
resources:
  requests:
    cpu: 500m
    memory: 1Gi
  limits:
    cpu: "2"
    memory: 2Gi
```

Đây chỉ là ví dụ tài nguyên; không phải giá trị mặc định cho mọi workload. Processor limit cần thấp hơn memory limit của container để có khoảng dự phòng.

Khi vận hành, theo dõi:

- Container working set và RSS.
- Số lần memory limiter từ chối dữ liệu hoặc báo áp lực bộ nhớ.
- GC frequency và thời gian pause.
- Queue size, queue utilization và exporter retry.
- Số span accepted/refused/dropped.
- Pod restart count và OOMKilled events.
- Storage write latency và error rate.

Nếu một Pod liên tục chạm memory limit trong khi các Pod khác nhàn rỗi, kiểm tra phân phối tải và routing. Với tail sampling, việc tăng replica mà không định tuyến theo trace ID có thể khiến một trace bị chia giữa các sampler. Với pipeline stateless, tăng replica thường có thể tăng năng lực nhận, nhưng cần xác minh load balancing và storage capacity.

HPA dựa trên CPU hoặc memory có thể giúp mở rộng Collector, nhưng scale-out không xử lý tức thời một đợt spike và không giải quyết storage đang nghẽn. Nên kết hợp tín hiệu queue/lag, throughput và lỗi export khi nền tảng hỗ trợ custom metrics.

## 9. Chẩn đoán khi memory_limiter từ chối trace

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Collector báo memory limit exceeded | Ngưỡng mềm/cứng quá thấp hoặc tải tăng | Kiểm tra memory limit, spike limit, working set và tốc độ span |
| Refused spans tăng | Processor từ chối dữ liệu khi bộ nhớ cao | Kiểm tra retry ở upstream, queue và khả năng xử lý của Collector |
| SDK báo export timeout hoặc retry | Collector đang quá tải hoặc mạng bị nghẽn | Đối chiếu exporter logs, receiver errors, backoff và queue |
| Pod bị OOMKilled dù đã bật limiter | Ngưỡng limiter cao hơn giới hạn container hoặc spike tăng quá nhanh | Hạ limit_mib, tăng khoảng dự phòng và đo memory spike |
| Tail sampling mất trace hoặc thiếu span | Sampler giữ quá nhiều trace, span đến trễ hoặc bị từ chối | Kiểm tra num_traces, decision_wait, routing và refused spans |
| Queue đầy khi storage chậm | Tốc độ export thấp hơn tốc độ ingest | Kiểm tra storage latency, queue capacity, retry và throughput |
| Trace biến mất khi Collector restart | Dữ liệu chỉ nằm trong bộ nhớ hoặc queue không persistent | Xem xét persistent queue/Kafka và kiểm thử phục hồi |
| Memory tăng theo thời gian | Tải vượt capacity, queue tăng hoặc component giữ trạng thái lâu | Kiểm tra xu hướng queue, tail sampling, batch và exporter |

Quy trình điều tra:

1. Xác định Pod/instance nào chạm ngưỡng và thời điểm bắt đầu.
2. Đối chiếu working set/RSS với limit_mib, spike_limit_mib và container memory limit.
3. Kiểm tra log memory_limiter và metric accepted/refused spans.
4. Xác định processor nào giữ nhiều dữ liệu: tail sampling, batch, transform hay queue.
5. Kiểm tra storage latency và exporter retry để tìm điểm nghẽn downstream.
6. Kiểm tra sender có retry hay không; xác nhận queue có đầy hoặc hết thời gian lưu.
7. Điều chỉnh một tham số mỗi lần và chạy lại tải thử để đo kết quả.

## 10. Kiểm thử backpressure có kiểm soát

Trước khi đưa cấu hình vào production, hãy thử trong môi trường có giới hạn tài nguyên tương tự:

1. Gửi trace ở tốc độ bình thường và ghi nhận memory baseline.
2. Tăng dần số request/span để quan sát thời điểm memory limiter bắt đầu từ chối dữ liệu.
3. Làm chậm hoặc tạm dừng storage exporter để tạo áp lực từ downstream.
4. Xác nhận sender nhận lỗi retryable và thử gửi lại khi Collector phục hồi.
5. Làm đầy queue có kiểm soát để xác định hành vi khi hết capacity.
6. Khởi động lại Collector để kiểm tra phần dữ liệu nào còn tồn tại.
7. Đối chiếu số span đã gửi, accepted, refused, retried và tìm thấy trong Jaeger.

Không nên kiểm thử bằng cách tạo tải không giới hạn trên môi trường production. Dùng trace ID thử nghiệm riêng để đo số span và xác nhận dữ liệu không bị nhầm với traffic thật.

## 11. Thực hành tốt

- Đặt memory_limiter ở đầu mỗi pipeline traces cần bảo vệ.
- Đặt limit_mib thấp hơn container memory limit và chừa chỗ cho runtime/native memory.
- Chọn spike_limit_mib đủ để Collector phản ứng trước khi bị OOMKilled.
- Theo dõi refused spans, memory usage, GC, queue, exporter retries và OOM events.
- Cấu hình retry/backoff ở upstream và hiểu giới hạn của SDK/receiver.
- Dùng persistent queue hoặc Kafka khi cần buffer bền vững; không xem memory_limiter là nơi lưu dữ liệu.
- Tính riêng bộ nhớ cho tail sampling theo số trace đồng thời và decision_wait.
- Đặt batch hợp lý; tránh batch quá lớn khiến bộ nhớ tăng và export chậm.
- Scale Collector theo throughput và bottleneck thực tế; bảo đảm storage đủ năng lực.
- Kiểm thử storage outage, restart, queue full và burst traffic trước khi triển khai rộng.
- Xác minh tên field và khả năng của memory_limiter theo phiên bản Collector/Jaeger v2 đang dùng.

## 12. Tóm tắt

Memory limiter bảo vệ Jaeger v2 Collector khỏi sử dụng bộ nhớ vượt khả năng bằng cách theo dõi bộ nhớ và từ chối tạm thời dữ liệu khi vượt ngưỡng. limit_mib đặt giới hạn cứng; spike_limit_mib tạo khoảng dự phòng và xác định ngưỡng mềm. Đặt processor ở đầu pipeline giúp bảo vệ các bước xử lý phía sau.

Khi bị từ chối, dữ liệu chỉ được giữ lại nếu thành phần gửi có retry và queue đủ capacity. Vì vậy, backpressure phải được thiết kế xuyên suốt từ SDK/Collector upstream đến Jaeger v2; memory limiter không phải persistent queue. Trong Kubernetes, đặt ngưỡng dưới memory limit của container, theo dõi refused spans/queue/OOM và kiểm thử khi storage chậm hoặc Collector restart.
